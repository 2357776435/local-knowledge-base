"""
Excel 解析器
============
基于 openpyxl 读取 .xlsx，提取所有 sheet 中非空单元格文本。
"""

from openpyxl import load_workbook
from typing import Dict, List


def parse_excel(file_path: str) -> Dict:
    """
    解析 .xlsx 文件，每个 sheet 转为文本描述。

    Returns:
        {"text": str, "metadata": {...}}
    """
    wb = load_workbook(file_path, read_only=True, data_only=True)
    all_text: List[str] = []

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows_text: List[str] = []
        max_row = ws.max_row or 0
        max_col = ws.max_column or 0

        for row in ws.iter_rows(min_row=1, max_row=max_row,
                                max_col=min(max_col, 50), values_only=True):
            # 过滤全空行
            cells = [str(c).strip() for c in row if c is not None]
            if not cells:
                continue
            rows_text.append(" | ".join(cells))

        if rows_text:
            all_text.append(f"【Sheet: {sheet_name}】")
            all_text.extend(rows_text)

    wb.close()

    full_text = "\n".join(all_text)
    return {
        "text": full_text,
        "metadata": {
            "filename": file_path.split("/")[-1].split("\\")[-1],
            "sheets": wb.sheetnames if hasattr(wb, "sheetnames") else [],
        },
    }


def parse_csv(file_path: str) -> Dict:
    """
    解析 .csv 文件（标准库实现，不依赖 pandas）。
    """
    import csv

    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
        reader = csv.reader(f)
        rows = [" | ".join(row) for row in reader if any(cell.strip() for cell in row)]

    return {
        "text": "\n".join(rows),
        "metadata": {
            "filename": file_path.split("/")[-1].split("\\")[-1],
            "rows": len(rows),
        },
    }
