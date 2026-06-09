"""
语义智能分块
============
基于文档结构标记（标题、章节、条款）递归分割，
保留自然语义边界，优于纯字符截断。
"""

import re
from typing import List, Dict

# 各文档类型的分隔符（按优先级降序排列）
SEPARATORS: Dict[str, List[str]] = {
    "contract": [
        r"(?=第[一二三四五六七八九十百千]+[章节条])",   # 第X章/节/条
        r"(?=\d+\.\d+\s)",                                # 1.1 小节
        r"(?=(?:第\s*)?[A-Z]+\.?\s)",                     # A. / 第一条
        r"\n\s*\n",                                        # 空行段落
    ],
    "regulation": [
        r"(?=第[一二三四五六七八九十百千]+[章节条])",
        r"(?=第\s*\d+\s*[章节条])",                        # 第 1 条
        r"\n\s*\n",
    ],
    "manual": [
        r"(?=#{1,4}\s)",                                   # Markdown 标题
        r"(?=步骤[一二三四五六七八九十])",
        r"(?=(?:注|注意|说明|警告|提示)[：:])",
        r"(?=\d+[\.、]\s*.+)",                             # 1.  2.  3.
        r"\n\s*\n",
    ],
    "default": [
        r"\n\s*\n",
        r"(?=[。！？])",                                    # 句尾边界
    ],
}


def semantic_chunk(text: str, doc_type: str = "default",
                   max_chunk_size: int = 1024) -> List[str]:
    """
    语义分块：按文档结构分层切分，最终回退到固定字符截断。

    参数:
        text: 输入文本
        doc_type: 文档类型（contract / regulation / manual / default）
        max_chunk_size: 单块最大字符数

    返回:
        [chunk_text, ...]
    """
    if not text.strip():
        return []

    separators = SEPARATORS.get(doc_type, SEPARATORS["default"])
    chunks = _recursive_split(text, separators, max_chunk_size)
    return [c for c in chunks if c.strip()]


def _recursive_split(text: str, separators: List[str],
                     max_size: int, sep_index: int = 0) -> List[str]:
    """
    递归分割：从语义最强的分隔符开始尝试。
    - 如果能分割且各部分 <= max_size → 直接返回
    - 如果某部分 > max_size → 降级到下一级分隔符递归
    - 如果已无分隔符可用 → 强制固定字符截断
    """
    if len(text) <= max_size:
        return [text]

    # 已无可用分隔符 → 强制截断（附带 overlap 保护）
    if sep_index >= len(separators):
        return _force_split(text, max_size)

    sep = separators[sep_index]
    parts = re.split(sep, text)

    # 分隔符未生效（只有 1 段）→ 降级
    if len(parts) <= 1:
        return _recursive_split(text, separators, max_size, sep_index + 1)

    result = []
    buffer = ""

    for part in parts:
        if not part.strip():
            continue

        candidate = buffer + part if buffer else part

        if len(candidate) <= max_size:
            buffer = candidate
        else:
            if buffer:
                result.append(buffer)
            # 当前 part 仍然过大 → 递归处理
            if len(part) > max_size:
                sub = _recursive_split(part, separators, max_size, sep_index + 1)
                result.extend(sub)
            else:
                buffer = part

    if buffer:
        result.append(buffer)

    return result


def _force_split(text: str, max_size: int) -> List[str]:
    """兜底：固定字符截断，加少量 overlap（32 字符）保持连贯"""
    from .fixed_chunker import fixed_size_chunk
    return fixed_size_chunk(text, max_size, overlap=32)
