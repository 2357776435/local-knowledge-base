"""
文本清洗工具
============
通用的文档文本后处理：去空白、去乱码、去不可见字符。
"""

import re
import unicodedata


def clean_text(text: str) -> str:
    """
    文本清洗流水线：
    1. 移除控制字符和不可见字符
    2. 合并连续空白行
    3. 去除首尾空白
    """
    if not text:
        return ""

    # 1. 移除控制字符（保留 \t \n 和常规空格）
    cleaned = []
    for ch in text:
        cat = unicodedata.category(ch)
        if cat.startswith("C") and ch not in ("\t", "\n"):
            continue
        cleaned.append(ch)
    text = "".join(cleaned)

    # 2. 将不同换行风格统一为 \n
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # 3. 合并连续空白行（3个以上换行 → 2个）
    text = re.sub(r"\n{3,}", "\n\n", text)

    # 4. 移除行首行尾的孤立空白字符
    text = re.sub(r"[ \t]+\n", "\n", text)

    # 5. 移除全角空格等特殊空白
    text = re.sub(r"[　\xa0]", " ", text)

    # 6. 每行trim
    lines = [line.strip() for line in text.split("\n")]
    text = "\n".join(line for line in lines if line)

    return text.strip()
