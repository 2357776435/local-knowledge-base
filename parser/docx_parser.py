"""
DOCX 解析器
===========
基于 python-docx 提取正文段落 & 表格文本，跳过页眉页脚。
"""

from docx import Document
from typing import Dict, List


def parse_docx(file_path: str) -> Dict:
    """
    解析 .docx 文件。

    Returns:
        {"text": str, "metadata": {...}}
    """
    doc = Document(file_path)

    # 提取正文段落（跳过页眉页脚样式）
    paragraphs: List[str] = []
    for p in doc.paragraphs:
        text = p.text.strip()
        # python-docx 中页眉页脚有单独样式名
        if text and p.style and p.style.name not in ("Header", "Footer"):
            paragraphs.append(text)

    # 提取表格内容
    tables_text: List[str] = []
    for table_idx, table in enumerate(doc.tables):
        rows = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            row_text = " | ".join(cells)
            if row_text.strip(" |"):
                rows.append(row_text)
        if rows:
            tables_text.append(f"[表格 {table_idx + 1}]\n" + "\n".join(rows))

    full_text = "\n".join(paragraphs)
    if tables_text:
        full_text += "\n\n--- 表格内容 ---\n" + "\n\n".join(tables_text)

    return {
        "text": full_text,
        "metadata": {
            "filename": file_path.split("/")[-1].split("\\")[-1],
            "paragraphs": len(paragraphs),
            "tables": len(tables_text),
        },
    }
