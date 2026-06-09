"""
轻量化企业知识库 - 全局配置
===========================
所有可调参数集中在此，部署后只需修改本文件即可适配环境。
"""

import os
import json

# ==================== 文件路径 ====================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
CHROMA_PERSIST_DIR = os.path.join(BASE_DIR, "chroma_db")
DB_PATH = os.path.join(BASE_DIR, "data.db")
SETTINGS_PATH = os.path.join(BASE_DIR, "settings.json")

# ==================== 文件上传 ====================
MAX_FILE_SIZE = 50 * 1024 * 1024        # 单文件最大 50MB
CHUNK_SIZE_LIMIT = 5 * 1024 * 1024      # 分片上传每片 5MB
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".xlsx", ".xls", ".csv", ".txt", ".md"}

# ==================== 向量库配置 ====================
COLLECTION_NAME = "enterprise_knowledge"

# ==================== Embedding 配置（阿里云 DashScope API） ====================
# ★ 请填写你的阿里云 DashScope API Key ★
# 获取地址: https://bailian.console.aliyun.com/  →  API-KEY 管理
EMBED_API_KEY = "sk-5233d1d8149c48e3bc81e9476e60ddf3"
EMBED_MODEL = "text-embedding-v4"           # text-embedding-v3 或 text-embedding-v2
EMBED_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
EMBED_DIM = 1024                             # v3 支持 768~2048 自定义维度
EMBED_BATCH_SIZE = 10                        # API 批量上限 25 条/次

# ==================== 检索配置 ====================
RETRIEVAL_TOP_K = 5
SIMILARITY_THRESHOLD = 0.60              # 余弦相似度阈值，低于此不召回

# ==================== LLM 配置默认值（界面可修改） ====================
# 运行时这些值会被 settings.json 覆盖，首次启动使用以下默认值
LLM_API_KEY = "sk-0b58bdeb0e8b4496a05ed04f64969eeb"
LLM_BASE_URL = "https://api.deepseek.com"
LLM_MODEL = "deepseek-v4-flash"
LLM_TEMPERATURE = 0.3
LLM_MAX_TOKENS = 4096

# ==================== LLM 供应商预设 ====================
LLM_PRESETS = {
    "deepseek": {
        "label": "DeepSeek API",
        "base_url": "https://api.deepseek.com",
        "models": ["deepseek-chat", "deepseek-reasoner", "deepseek-v4-flash"],
        "default_model": "deepseek-chat",
    },
    "ollama": {
        "label": "Ollama (本地)",
        "base_url": "http://localhost:11434",
        "models": ["qwen2.5:7b", "qwen2.5:3b", "gemma:2b", "llama3:8b"],
        "default_model": "qwen2.5:7b",
    },
    "openai": {
        "label": "OpenAI 兼容",
        "base_url": "https://api.openai.com/v1",
        "models": ["gpt-4o", "gpt-4o-mini", "gpt-4", "gpt-3.5-turbo"],
        "default_model": "gpt-4o-mini",
    },
    "dashscope": {
        "label": "阿里云 DashScope",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "models": ["qwen-max", "qwen-plus", "qwen-turbo", "qwen2.5-72b-instruct"],
        "default_model": "qwen-plus",
    },
}

# ==================== 分块参数 ====================
# 格式: (块字符数, overlap 字符数)
CHUNK_CONFIG = {
    "contract":   (768,  128),    # 合同 / 协议
    "regulation": (512,   64),    # 规章制度
    "manual":     (1024, 128),    # 技术手册 / 说明书
    "report":     (768,   96),    # 报告 / 论文
    "excel":      (256,   32),    # 表格数据
    "default":    (512,   64),    # 通用默认
}

# 文档类型关键词识别（文件名包含以下关键词时自动匹配类型）
DOC_TYPE_KEYWORDS = {
    "contract":   ["合同", "协议", "契约", "合约", "agreement", "contract"],
    "regulation": ["制度", "规定", "办法", "条例", "细则", "章程", "规范"],
    "manual":     ["手册", "指南", "说明", "教程", "操作", "维护", "安装",
                    "manual", "guide", "tutorial"],
    "report":     ["报告", "汇报", "总结", "年报", "report", "summary"],
}
