"""
Embedding 封装
==============
基于阿里云 DashScope API 的 Embedding，无需本地模型下载。
"""

import numpy as np
import requests as http_req
from typing import List

from config import EMBED_API_KEY, EMBED_MODEL, EMBED_BASE_URL, EMBED_DIM, EMBED_BATCH_SIZE


class LocalEmbedder:
    """云端 Embedding（阿里云 DashScope）"""

    def __init__(self, model_name: str = EMBED_MODEL,
                 api_key: str = EMBED_API_KEY,
                 base_url: str = EMBED_BASE_URL,
                 dim: int = EMBED_DIM):
        self.model_name = model_name
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.dim = dim

        if not api_key or api_key == "sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx":
            print("[警告] EMBED_API_KEY 未配置，请在 config.py 中填写阿里云 DashScope API Key")

    # ------------------------------------------------------------------
    # 内部调用
    # ------------------------------------------------------------------

    def _call_api(self, texts: List[str]) -> np.ndarray:
        """调用 DashScope 兼容接口生成向量"""
        # 清洗：去空、去控制字符、去纯空白
        cleaned = []
        for t in texts:
            if not t or not t.strip():
                continue
            # 移除控制字符和空字节（DashScope 不接受）
            t = "".join(ch for ch in t if ch >= " " or ch in "\n\r\t")
            t = t.strip()
            if t:
                cleaned.append(t)
        texts = cleaned

        if not texts:
            return np.array([], dtype=np.float32)

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model_name,
            "input": texts,
            "parameters": {"dimension": self.dim},
        }

        try:
            resp = http_req.post(
                f"{self.base_url}/embeddings",
                headers=headers,
                json=payload,
                timeout=30,
            )
        except http_req.ConnectionError:
            raise RuntimeError(
                f"无法连接到 DashScope API ({self.base_url})，"
                "请检查网络连接和 EMBED_BASE_URL 配置"
            )

        if resp.status_code != 200:
            raise RuntimeError(
                f"DashScope API 返回错误 (HTTP {resp.status_code}): {resp.text}"
            )

        data = resp.json()
        if "data" not in data:
            raise RuntimeError(f"DashScope 返回格式异常: {resp.text}")

        # 按 index 排序后提取向量
        items = sorted(data["data"], key=lambda x: x["index"])
        vectors = np.array([item["embedding"] for item in items], dtype=np.float32)

        # 归一化（保证余弦距离计算正确）
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms[norms == 0] = 1
        vectors = vectors / norms

        return vectors

    # ------------------------------------------------------------------
    # 公开接口
    # ------------------------------------------------------------------

    def encode(self, texts: List[str],
               batch_size: int = EMBED_BATCH_SIZE) -> np.ndarray:
        """
        批量编码文本为向量。
        自动过滤空文本（返回零向量占位），超过 batch_size 时自动分批。
        """
        if not texts:
            return np.array([], dtype=np.float32)

        # 标记空文本位置 → 用零向量填充
        non_empty = [i for i, t in enumerate(texts) if t and t.strip()]
        if not non_empty:
            return np.zeros((len(texts), self.dim), dtype=np.float32)

        # 只对非空文本调用 API
        valid_texts = [texts[i] for i in non_empty]
        all_vectors = []

        for i in range(0, len(valid_texts), batch_size):
            batch = valid_texts[i:i + batch_size]
            vecs = self._call_api(batch)
            all_vectors.append(vecs)

        valid_embs = np.vstack(all_vectors) if len(all_vectors) > 1 else all_vectors[0]

        # 放回原始位置（空文本位置填零向量）
        result = np.zeros((len(texts), self.dim), dtype=np.float32)
        for idx, emb in zip(non_empty, valid_embs):
            result[idx] = emb

        return result

    def encode_query(self, query: str) -> np.ndarray:
        """
        编码单条用户查询。
        DashScope 的 text-embedding-v3 无需特殊前缀。
        """
        vec = self._call_api([query])
        return vec[0]

    @property
    def device(self) -> str:
        return "api (dashscope)"
