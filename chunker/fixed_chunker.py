"""
固定字符分块策略
================
按字符数切分，优先在段落边界切割，支持 overlap 重叠。
"""

from typing import List


def fixed_size_chunk(text: str, chunk_size: int, overlap: int = 0) -> List[str]:
    """
    固定字符长度分块 + 智能边界检测。

    参数:
        text: 输入文本
        chunk_size: 每块目标字符数
        overlap: 相邻块重叠字符数

    返回:
        [chunk_text, ...]
    """
    if not text:
        return []

    chunks: List[str] = []
    start = 0
    text_len = len(text)

    while start < text_len:
        end = start + chunk_size
        if end >= text_len:
            chunks.append(text[start:])
            break

        # --- 智能边界切割（优先保护段落和句子） ---
        # 在 [end-80, end+80] 范围内找最佳切割点
        search_start = max(0, end - 80)
        search_end = min(text_len, end + 80)
        search_window = text[search_start:search_end]

        cut_pos = _find_best_cut(search_window, end - search_start)

        if cut_pos is not None:
            end = search_start + cut_pos

        chunks.append(text[start:end])

        # 下一块的起始位置 = end - overlap
        next_start = end - overlap if overlap > 0 else end
        # 防止死循环：如果 overlap 导致 next_start <= start
        if next_start <= start:
            next_start = end
        start = next_start

    return chunks


def _find_best_cut(window: str, preferred_pos: int) -> int | None:
    """
    在窗口中寻找最佳切割位置，优先级:
    1. 段落边界 (\n\n) — 邻近 preferred_pos 最近的
    2. 换行符 (\n)
    3. 句号 (。！？)
    4. 逗号/分号 (,；)
    5. 回退到 preferred_pos
    """
    length = len(window)
    if length == 0:
        return None

    # 在 preferred_pos 前后各 50 字符范围内搜索
    search_radius = 50
    low = max(0, preferred_pos - search_radius)
    high = min(length, preferred_pos + search_radius)

    for pattern in [r"\n\n", r"\n", r"[。！？]", r"[，；,;]"]:
        import re
        best = None
        best_dist = search_radius + 1
        for m in re.finditer(pattern, window):
            pos = m.end()
            if low <= pos <= high:
                dist = abs(pos - preferred_pos)
                if dist < best_dist:
                    best_dist = dist
                    best = pos
        if best is not None:
            return best

    # 没有找到合适的边界，返回 preferred_pos
    return preferred_pos
