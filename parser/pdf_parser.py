"""
PDF 解析器
==========
基于 PyMuPDF (fitz) 提取纯文本，含页眉页脚自动剔除逻辑。
"""

import fitz
import re
from typing import List, Dict


def parse_pdf(file_path: str) -> Dict:
    """
    解析 PDF 文件，返回纯文本和元数据。

    Returns:
        {"text": str, "metadata": {...}}
    """
    doc = fitz.open(file_path)
    pages_text: List[str] = []
    page_offsets: Dict[int, int] = {}  # 累计字符位置 → 页码

    total_chars = 0
    # 收集所有页面的页眉页脚候选，用于后续去重
    header_footer_candidates = _collect_header_footer_candidates(doc)

    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text()
        text = _remove_header_footer(text, header_footer_candidates, page_num)
        text = _clean_pdf_text(text)

        pages_text.append(text)
        page_offsets[total_chars] = page_num + 1
        total_chars += len(text)

    full_text = "\n".join(pages_text)

    return {
        "text": full_text,
        "metadata": {
            "filename": file_path.split("/")[-1].split("\\")[-1],
            "pages": len(doc),
            "page_offsets": page_offsets,
        },
    }


def _collect_header_footer_candidates(doc) -> Dict[str, int]:
    """
    扫描全文档，统计各行出现频率。
    出现在 >= 80% 页面的行被认为是页眉/页脚。
    """
    total_pages = len(doc)
    if total_pages < 3:
        return {}

    line_count: Dict[str, int] = {}
    for pn in range(total_pages):
        text = doc[pn].get_text()
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        # 只取首行和末行作为候选
        if lines:
            line_count[lines[0]] = line_count.get(lines[0], 0) + 1
        if len(lines) > 2:
            line_count[lines[-1]] = line_count.get(lines[-1], 0) + 1

    threshold = int(total_pages * 0.8)
    return {line: count for line, count in line_count.items() if count >= threshold}


def _remove_header_footer(text: str, candidates: Dict[str, int], page_num: int) -> str:
    """从页面文本中移除页眉页脚"""
    if not candidates:
        return text

    lines = text.split("\n")
    filtered = []
    for line in lines:
        stripped = line.strip()
        if stripped in candidates:
            continue
        filtered.append(line)
    return "\n".join(filtered)


def _clean_pdf_text(text: str) -> str:
    """PDF 提取文本的专项清洗"""
    # 移除孤立的页码行（纯数字或 "第 X 页"）
    text = re.sub(r"^\s*\d+\s*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"第\s*\d+\s*页\s*/?\s*共\s*\d+\s*页", "", text)
    text = re.sub(r"-\s*\n\s*", "", text)  # 连字符断行连接
    return text
