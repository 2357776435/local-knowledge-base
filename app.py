"""
轻量化企业知识库系统 - Flask 主入口
====================================
支持文档上传、解析、分块入库、RAG 问答。
"""

import os
import re
import json
import hashlib
import sqlite3
from datetime import datetime
from typing import Optional

from flask import (
    Flask, request, jsonify, render_template,
    Response, send_from_directory
)
from werkzeug.utils import secure_filename

from config import (
    UPLOAD_DIR, ALLOWED_EXTENSIONS, MAX_FILE_SIZE,
    CHUNK_CONFIG, DOC_TYPE_KEYWORDS,
    LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, LLM_TEMPERATURE,
    LLM_MAX_TOKENS, LLM_PRESETS, SETTINGS_PATH,
    RETRIEVAL_TOP_K, SIMILARITY_THRESHOLD,
    DB_PATH, COLLECTION_NAME,
)
from parser.pdf_parser import parse_pdf
from parser.docx_parser import parse_docx
from parser.excel_parser import parse_excel, parse_csv
from parser.text_cleaner import clean_text
from chunker.fixed_chunker import fixed_size_chunk
from chunker.semantic_chunker import semantic_chunk
from vector.embedder import LocalEmbedder
from vector.chroma_client import init_chroma, reset_collection, batch_add_chunks
from vector.retriever import retrieve, build_context

# ==================== Flask 初始化 ====================
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE

os.makedirs(UPLOAD_DIR, exist_ok=True)

# ==================== 全局组件 ====================
print("[启动] 加载 Embedding 模型中...")
embedder = LocalEmbedder()
print(f"[启动] Embedding 就绪，模型: {embedder.model_name}, 维度: {embedder.dim}")

chroma_client, collection = init_chroma()
print(f"[启动] Chroma 向量库就绪，集合: {COLLECTION_NAME}")

# ==================== 运行时 LLM 配置（支持界面修改） ====================
# 从 settings.json 加载，不存在则使用 config.py 默认值
llm_config = {
    "provider": "deepseek",
    "base_url": LLM_BASE_URL,
    "api_key": LLM_API_KEY,
    "model": LLM_MODEL,
    "temperature": LLM_TEMPERATURE,
    "max_tokens": LLM_MAX_TOKENS,
}

def _load_settings():
    global llm_config
    try:
        if os.path.exists(SETTINGS_PATH):
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                saved = json.load(f)
            llm_config.update(saved)
            print(f"[启动] 已加载 settings.json")
    except Exception as e:
        print(f"[启动] settings.json 读取失败，使用默认值: {e}")

def _save_settings(data: dict) -> dict:
    """保存设置到 settings.json 并更新运行时配置"""
    global llm_config
    llm_config.update(data)
    # 写入文件持久化
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(llm_config, f, ensure_ascii=False, indent=2)
    return llm_config

_load_settings()


# ==================== 数据库 ====================
def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""CREATE TABLE IF NOT EXISTS documents (
        doc_id      TEXT PRIMARY KEY,
        filename    TEXT NOT NULL,
        file_size   INTEGER DEFAULT 0,
        doc_type    TEXT DEFAULT 'default',
        chunk_count INTEGER DEFAULT 0,
        created_at  TEXT DEFAULT (datetime('now','localtime')),
        status      TEXT DEFAULT 'ready'
    )""")
    conn.commit()
    conn.close()

init_db()


def db_get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ==================== 工具函数 ====================

def classify_doc_type(filename: str) -> str:
    """根据文件名关键词判断文档类型"""
    name_lower = filename.lower()
    for doc_type, keywords in DOC_TYPE_KEYWORDS.items():
        for kw in keywords:
            if kw.lower() in name_lower:
                return doc_type
    return "default"


def allowed_file(filename: str) -> bool:
    ext = os.path.splitext(filename)[1].lower()
    return ext in ALLOWED_EXTENSIONS


def parse_document(file_path: str, filename: str) -> Optional[dict]:
    """路由到对应的文档解析器"""
    ext = os.path.splitext(filename)[1].lower()
    try:
        if ext == ".pdf":
            return parse_pdf(file_path)
        elif ext == ".docx":
            return parse_docx(file_path)
        elif ext in (".xlsx", ".xls"):
            return parse_excel(file_path)
        elif ext == ".csv":
            return parse_csv(file_path)
        else:  # .txt .md
            for enc in ("utf-8", "gbk", "latin-1"):
                try:
                    with open(file_path, "r", encoding=enc, errors="replace") as f:
                        text = f.read()
                    break
                except UnicodeDecodeError:
                    continue
            return {
                "text": text,
                "metadata": {"filename": filename},
            }
    except Exception as e:
        print(f"[解析失败] {filename}: {e}")
        return None


def process_and_index(file_path: str, filename: str, strategy: str = "fixed"):
    """
    完整处理流水线：解析 → 清洗 → 分块 → 向量化 → 入库
    """
    doc_type = classify_doc_type(filename)
    parsed = parse_document(file_path, filename)
    if parsed is None:
        raise RuntimeError(f"文档解析失败: {filename}")

    # 1. 清洗
    clean = clean_text(parsed["text"])
    if not clean.strip():
        raise RuntimeError(f"文档内容为空（清洗后无有效文本）: {filename}")

    # 2. 分块
    chunk_size, overlap = CHUNK_CONFIG.get(doc_type, CHUNK_CONFIG["default"])

    if strategy == "semantic":
        raw_chunks = semantic_chunk(clean, doc_type, max_chunk_size=chunk_size)
    else:
        raw_chunks = fixed_size_chunk(clean, chunk_size, overlap)

    if not raw_chunks:
        raise RuntimeError(f"分块结果为空: {filename}")

    # 3. 构建带元数据的分块
    doc_id = hashlib.md5(filename.encode() + str(os.path.getsize(file_path)).encode()).hexdigest()
    chunks = []
    for i, text in enumerate(raw_chunks):
        chunks.append({
            "id": f"{doc_id}_{i:04d}",
            "text": text,
            "metadata": {
                "doc_id": doc_id,
                "doc_name": filename,
                "chunk_index": i,
                "total_chunks": len(raw_chunks),
                "doc_type": doc_type,
                "strategy": strategy,
            },
        })

    # 4. 批量向量化
    texts = [c["text"] for c in chunks]
    embs = embedder.encode(texts)

    # 5. 入库
    batch_add_chunks(collection, chunks, embs)

    # 6. 记录元数据
    conn = db_get_conn()
    conn.execute(
        "INSERT OR REPLACE INTO documents (doc_id, filename, file_size, doc_type, chunk_count, status) "
        "VALUES (?, ?, ?, ?, ?, 'ready')",
        (doc_id, filename, os.path.getsize(file_path), doc_type, len(chunks)),
    )
    conn.commit()
    conn.close()

    return {
        "doc_id": doc_id,
        "filename": filename,
        "doc_type": doc_type,
        "chunks": len(raw_chunks),
        "strategy": strategy,
    }


# ==================== 路由 ====================

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/upload", methods=["POST"])
def upload_file():
    """上传单文件（支持分片合并）"""
    if "file" not in request.files:
        return jsonify({"error": "未选择文件"}), 400

    file = request.files["file"]
    original_name = secure_filename(file.filename or "untitled")

    if not allowed_file(original_name):
        return jsonify({"error": f"不支持的文件格式: {os.path.splitext(original_name)[1]}"}), 400

    # MD5 去重
    file_bytes = file.read()
    md5 = hashlib.md5(file_bytes).hexdigest()
    file.seek(0)

    conn = db_get_conn()
    existing = conn.execute(
        "SELECT doc_id FROM documents WHERE doc_id=?", (md5,)
    ).fetchone()
    conn.close()

    if existing:
        return jsonify({
            "error": "文件已存在（MD5 重复）",
            "doc_id": md5,
        }), 409

    # 保存文件
    save_name = f"{md5}_{original_name}"
    save_path = os.path.join(UPLOAD_DIR, save_name)
    file.save(save_path)

    # 处理 + 入库
    try:
        result = process_and_index(save_path, original_name)
        return jsonify({"status": "ok", **result})
    except Exception as e:
        # 出错时清理已保存的文件
        if os.path.exists(save_path):
            os.remove(save_path)
        return jsonify({"error": str(e)}), 500


@app.route("/api/documents", methods=["GET"])
def list_documents():
    """文档列表"""
    conn = db_get_conn()
    rows = conn.execute(
        "SELECT doc_id, filename, file_size, doc_type, chunk_count, created_at, status "
        "FROM documents ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/document/<doc_id>", methods=["DELETE"])
def delete_document(doc_id: str):
    """删除文档及对应向量"""
    # 删除向量
    collection.delete(where={"doc_id": doc_id})

    # 删除元数据
    conn = db_get_conn()
    row = conn.execute("SELECT filename FROM documents WHERE doc_id=?", (doc_id,)).fetchone()
    conn.execute("DELETE FROM documents WHERE doc_id=?", (doc_id,))
    conn.commit()
    conn.close()

    # 删除文件
    if row:
        for f in os.listdir(UPLOAD_DIR):
            if f.startswith(doc_id):
                os.remove(os.path.join(UPLOAD_DIR, f))

    return jsonify({"status": "ok"})


@app.route("/api/chunks/<doc_id>", methods=["GET"])
def get_chunks(doc_id: str):
    """查看指定文档的分块列表"""
    results = collection.get(
        where={"doc_id": doc_id},
        include=["documents", "metadatas"],
    )

    chunks = []
    for i in range(len(results["ids"])):
        meta = results["metadatas"][i]
        text = results["documents"][i]
        chunks.append({
            "id": results["ids"][i],
            "text": text[:300] + ("..." if len(text) > 300 else ""),
            "index": meta.get("chunk_index", 0),
            "total": meta.get("total_chunks", 0),
        })

    # 按 index 排序
    chunks.sort(key=lambda x: x["index"])
    return jsonify(chunks)


@app.route("/api/reindex", methods=["POST"])
def reindex_all():
    """全量重建向量索引"""
    # 清空向量库
    global collection
    chroma_client.delete_collection(COLLECTION_NAME)
    collection = chroma_client.create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    conn = db_get_conn()
    rows = conn.execute("SELECT doc_id, filename FROM documents").fetchall()
    conn.close()

    results = []
    for row in rows:
        for f in os.listdir(UPLOAD_DIR):
            if f.startswith(row["doc_id"]):
                file_path = os.path.join(UPLOAD_DIR, f)
                try:
                    r = process_and_index(file_path, row["filename"])
                    results.append(r)
                except Exception as e:
                    print(f"[重建失败] {row['filename']}: {e}")
                break

    return jsonify({
        "status": "ok",
        "total": len(results),
        "documents": results,
    })


@app.route("/api/ask", methods=["POST"])
def ask():
    """
    RAG 问答接口。
    接收 JSON: {"query": str, "top_k": int, "history": [{"q":str, "a":str}]}
    返回 SSE 流式响应。
    """
    data = request.json
    query = (data.get("query") or "").strip()
    top_k = data.get("top_k", RETRIEVAL_TOP_K)
    history = data.get("history", [])

    if not query:
        return jsonify({"error": "问题不能为空"}), 400

    # 1. 向量化查询
    query_emb = embedder.encode_query(query)

    # 2. 检索
    hits = retrieve(collection, query_emb, top_k=top_k, threshold=SIMILARITY_THRESHOLD)

    if not hits:
        return jsonify({
            "answer": "未在知识库中找到与问题相关的信息。",
            "sources": [],
        })

    context = build_context(hits)
    sources = [h["source"] for h in hits]

    # 3. 构建 messages（OpenAI 格式）
    messages = [
        {
            "role": "system",
            "content": (
                "你是一个企业知识库助手。请基于以下参考文档回答用户的问题。\n"
                "如果你无法从参考文档中找到答案，请诚实地说"
                '"未在知识库中找到相关信息"。\n'
                "回答时尽量引用文档来源。"
            ),
        },
        {
            "role": "user",
            "content": f"参考文档：\n{context}\n\n---\n\n"
                       + ("".join(
                           f"用户：{h['q']}\n助手：{h['a']}\n"
                           for h in history[-5:]
                       ) if history else "")
                       + f"用户问题：{query}\n\n请回答：",
        },
    ]

    # 4. 调用 LLM API（流式）
    def generate():
        yield f"data: {json.dumps({'type': 'sources', 'sources': sources})}\n\n"
        try:
            for token in _stream_llm(messages):
                yield f"data: {json.dumps({'type': 'token', 'token': token})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'error': str(e)})}\n\n"
        yield "data: [DONE]\n\n"

    return Response(generate(), mimetype="text/event-stream")


@app.route("/api/chat", methods=["POST"])
def chat():
    """纯聊天接口（不检索知识库，直接对话 LLM）"""
    data = request.json
    query = (data.get("query") or "").strip()

    if not query:
        return jsonify({"error": "问题不能为空"}), 400

    messages = [{"role": "user", "content": query}]

    def generate():
        try:
            for token in _stream_llm(messages):
                yield f"data: {json.dumps({'type': 'token', 'token': token})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'error': str(e)})}\n\n"
        yield "data: [DONE]\n\n"

    return Response(generate(), mimetype="text/event-stream")


# ==================== LLM 调用通用函数 ====================

import requests as http_req

def _stream_llm(messages: list) -> str:
    """
    调用任意 OpenAI 兼容 API 的流式接口（DeepSeek/Ollama/OpenAI/阿里云）。
    使用运行时的 llm_config（可在界面修改）。
    以生成器方式逐个 yield 返回文本 token。
    """
    cfg = llm_config
    api_key = cfg.get("api_key", "")
    base_url = cfg.get("base_url", "").rstrip("/")
    model = cfg.get("model", "deepseek-chat")

    if not api_key:
        raise RuntimeError("LLM API Key 未配置，请在设置中填写")

    # Ollama 的 API 兼容模式稍有不同：不需 Authorization header
    headers = {"Content-Type": "application/json"}
    if not base_url.endswith("11434"):  # 非 Ollama 加认证头
        headers["Authorization"] = f"Bearer {api_key}"

    payload = {
        "model": model,
        "messages": messages,
        "stream": True,
        "temperature": cfg.get("temperature", 0.3),
        "max_tokens": cfg.get("max_tokens", 4096),
    }

    resp = http_req.post(
        f"{base_url}/chat/completions",
        headers=headers,
        json=payload,
        stream=True,
        timeout=120,
    )

    if resp.status_code != 200:
        error_detail = resp.text[:500]
        raise RuntimeError(
            f"LLM API 返回错误 (HTTP {resp.status_code}): {error_detail}"
        )

    for line in resp.iter_lines():
        if not line:
            continue
        line_str = line.decode("utf-8").strip()
        if not line_str.startswith("data: "):
            # Ollama 流式格式可能不同，回退
            continue
        payload = line_str[6:]
        if payload == "[DONE]":
            break
        try:
            chunk = json.loads(payload)
            delta = chunk.get("choices", [{}])[0].get("delta", {})
            content = delta.get("content", "")
            if content:
                yield content
        except json.JSONDecodeError:
            continue


@app.route("/api/stats", methods=["GET"])
def stats():
    """系统状态概览"""
    conn = db_get_conn()
    doc_count = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    total_chunks = conn.execute("SELECT COALESCE(SUM(chunk_count), 0) FROM documents").fetchone()[0]
    conn.close()

    cfg = llm_config
    return jsonify({
        "documents": doc_count,
        "chunks": total_chunks,
        "embedding_model": embedder.model_name,
        "embedding_dim": embedder.dim,
        "collection": COLLECTION_NAME,
        "llm_provider": cfg.get("provider", ""),
        "llm_model": cfg.get("model", ""),
        "llm_base_url": cfg.get("base_url", ""),
        "status": "running",
    })


@app.route("/api/settings", methods=["GET"])
def get_settings():
    """返回当前 LLM 配置 + 所有供应商预设"""
    return jsonify({
        "config": llm_config,
        "presets": LLM_PRESETS,
    })


@app.route("/api/settings", methods=["POST"])
def post_settings():
    """更新 LLM 配置，保存到 settings.json"""
    data = request.json
    if not data:
        return jsonify({"error": "参数为空"}), 400

    allowed_keys = {"provider", "base_url", "api_key", "model", "temperature", "max_tokens"}
    update = {k: v for k, v in data.items() if k in allowed_keys}

    if not update:
        return jsonify({"error": "没有可更新的字段"}), 400

    # 校验数字
    if "temperature" in update:
        try:
            update["temperature"] = float(update["temperature"])
        except (ValueError, TypeError):
            return jsonify({"error": "temperature 必须为数字"}), 400

    if "max_tokens" in update:
        try:
            update["max_tokens"] = int(update["max_tokens"])
        except (ValueError, TypeError):
            return jsonify({"error": "max_tokens 必须为整数"}), 400

    _save_settings(update)
    return jsonify({"status": "ok", "config": llm_config})


@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(UPLOAD_DIR, filename)


# ==================== 启动 ====================

if __name__ == "__main__":
    import sys
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
    cfg = llm_config
    print(f"\n{'='*50}")
    print(f"  轻量化企业知识库系统")
    print(f"  http://localhost:{port}")
    print(f"  LLM: {cfg['model']} @ {cfg['base_url']}")
    print(f"  Embedding: {embedder.model_name}")
    print(f"{'='*50}\n")
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)
