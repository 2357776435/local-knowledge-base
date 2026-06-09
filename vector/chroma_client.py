"""
Chroma 向量库初始化与管理
=========================
"""

import chromadb
from chromadb.config import Settings
from chromadb import Collection
from typing import List, Dict, Tuple

from config import CHROMA_PERSIST_DIR, COLLECTION_NAME


def init_chroma() -> Tuple[chromadb.Client, Collection]:
    """
    初始化 Chroma 客户端（嵌入模式，无独立服务进程）。
    如果集合已存在则直接返回，否则创建。

    Returns:
        (client, collection)
    """
    client = chromadb.Client(Settings(
        persist_directory=CHROMA_PERSIST_DIR,
        anonymized_telemetry=False,
        allow_reset=False,
    ))

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    return client, collection


def reset_collection(client: chromadb.Client) -> Collection:
    """删除并重建集合（全量知识库重建时使用）"""
    try:
        client.delete_collection(COLLECTION_NAME)
    except ValueError:
        pass
    return client.create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def batch_add_chunks(collection: Collection,
                     chunks: List[Dict],
                     embeddings) -> None:
    """
    批量将分块数据写入 Chroma。

    参数:
        collection: Chroma Collection
        chunks: [{id, text, metadata}, ...]
        embeddings: numpy.ndarray, shape (n, dim)
    """
    collection.add(
        ids=[c["id"] for c in chunks],
        documents=[c["text"] for c in chunks],
        embeddings=embeddings.tolist() if hasattr(embeddings, "tolist") else embeddings,
        metadatas=[c["metadata"] for c in chunks],
    )


def query_chunks(collection: Collection, query_emb, top_k: int = 5,
                 threshold: float = 0.60) -> List[Dict]:
    """
    向量检索 top_k 相似分块。

    参数:
        collection: Chroma Collection
        query_emb: 查询向量，numpy.ndarray shape (dim,)
        top_k: 返回 top N
        threshold: 余弦距离阈值（cosine distance, 越低越相似）

    返回:
        [{"id": str, "text": str, "metadata": dict, "score": float}, ...]
    """
    results = collection.query(
        query_embeddings=query_emb.reshape(1, -1).tolist(),
        n_results=top_k,
        include=["documents", "metadatas", "distances"],
    )

    hits = []
    for i in range(len(results["ids"][0])):
        distance = results["distances"][0][i]  # cosine distance (0~2)
        # 转为 cosine similarity: 1 - distance/2
        similarity = 1.0 - distance / 2.0
        if similarity < threshold:
            continue
        hits.append({
            "id": results["ids"][0][i],
            "text": results["documents"][0][i],
            "metadata": results["metadatas"][0][i],
            "score": round(similarity, 4),
        })

    # 按相似度降序排列
    hits.sort(key=lambda x: x["score"], reverse=True)
    return hits
