"""
检索封装
========
提供更上层的检索接口，包含结果格式化和过滤。
"""

from typing import List, Dict

from vector.chroma_client import query_chunks
from config import RETRIEVAL_TOP_K, SIMILARITY_THRESHOLD


def retrieve(collection, query_emb, top_k: int = RETRIEVAL_TOP_K,
             threshold: float = SIMILARITY_THRESHOLD) -> List[Dict]:
    """
    检索 + 格式化，返回可直接拼接上下文的片段列表。

    返回:
        [{"source": "文件名(chunk索引)", "text": str, "score": float}, ...]
    """
    hits = query_chunks(collection, query_emb, top_k, threshold)

    formatted = []
    for h in hits:
        meta = h["metadata"]
        doc_name = meta.get("doc_name", "未知文档")
        chunk_idx = meta.get("chunk_index", "?")
        formatted.append({
            "source": f"{doc_name}(chunk{chunk_idx})",
            "text": h["text"],
            "score": h["score"],
        })

    return formatted


def build_context(formatted_hits: List[Dict]) -> str:
    """将检索结果拼接为 LLM 可用的上下文文本"""
    parts = []
    for hit in formatted_hits:
        parts.append(f"[来源：{hit['source']}]\n{hit['text']}")

    return "\n\n---\n\n".join(parts)
