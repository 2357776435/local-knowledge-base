# 📚 轻量化企业知识库系统

> 私有部署 · 文档智能解析 · RAG 问答 · 多供应商 LLM 支持

基于 **Flask + ChromaDB + RAG** 架构的企业级知识库系统。上传文档后自动解析、分块、向量化，结合大语言模型实现智能问答。

---

## ✨ 功能特性

| 功能 | 说明 |
|------|------|
| **📄 多格式文档解析** | 支持 PDF、DOCX、Excel（xlsx/xls）、CSV、TXT、Markdown |
| **🔪 智能分块** | 固定大小分块 + 语义分块两种策略，按文档类型自适应参数 |
| **🔢 向量化存储** | 基于 ChromaDB 向量数据库，支持阿里云 DashScope Embedding API |
| **💬 RAG 问答** | 检索增强生成，基于知识库内容 + LLM 给出带来源引用的回答 |
| **🤖 多 LLM 供应商** | DeepSeek / OpenAI / Ollama(本地) / 阿里云 DashScope，界面可切换 |
| **⚙️ 运行时配置** | Web 界面直接修改 LLM 参数，无需重启服务 |
| **📤 拖拽上传** | 支持拖拽多文件、MD5 去重、分片上传 |
| **🔄 全量重建索引** | 一键重新向量化所有文档 |

## 🏗️ 系统架构

```
用户上传文档
    │
    ▼
┌─────────────┐    ┌──────────────┐    ┌─────────────┐
│  文档解析器   │───▶│  文本清洗 &   │───▶│  向量化存储  │
│ PDF/DOCX/... │    │  智能分块     │    │  ChromaDB   │
└─────────────┘    └──────────────┘    └─────────────┘
                                              │
用户提问 ──▶ 向量检索 ──▶ 构建上下文 ──▶ LLM 回答
                                              │
                                         ┌──────┐
                                         │ Web UI│
                                         └──────┘
```

## 🚀 快速开始

### 环境要求

- Python 3.9+
- （可选）Ollama 本地部署，或任意 OpenAI 兼容 API

### 安装

```bash
# 1. 克隆仓库
git clone https://github.com/2357776435/local-knowledge-base.git
cd local-knowledge-base

# 2. 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows

# 3. 安装依赖
pip install -r requirements.txt
```

### 配置

编辑 `config.py`，填写必要的 API Key：

```python
# ★ 必填：阿里云 DashScope API Key（用于文本向量化）
EMBED_API_KEY = "sk-你的DashScope-API-Key"

# LLM API Key（默认使用 DeepSeek）
LLM_API_KEY = "sk-你的DeepSeek-API-Key"
```

LLM 提供商可在启动后在 Web 界面中切换和修改。

### 启动

```bash
python app.py
```

访问 **http://localhost:5000** 即可使用。

```bash
# 也可指定端口
python app.py 8080
```

## 📖 使用指南

### 1. 上传文档
- 拖拽文件到上传区域，或点击「选择文件」
- 支持 PDF、DOCX、Excel、CSV、TXT、MD 格式
- 系统自动识别文档类型（合同/制度/手册/报告）并选择最佳分块参数

### 2. 知识库问答
- 在输入框输入问题
- 系统从向量库检索相关片段，交由 LLM 生成回答
- 回答附带来源引用

### 3. LLM 设置
- 点击右上角 ⚙️ 图标
- 支持 DeepSeek、OpenAI、Ollama、阿里云 DashScope
- 修改后即时生效，无需重启

## 🧩 项目结构

```
├── app.py                  # Flask 主入口 + API 路由
├── config.py               # 全局配置（路径、API Key、参数）
├── requirements.txt        # Python 依赖
├── static/
│   └── style.css           # 前端样式
├── templates/
│   └── index.html          # 单页 Web 界面
├── parser/                 # 文档解析模块
│   ├── pdf_parser.py       # PDF 解析（PyMuPDF）
│   ├── docx_parser.py      # DOCX 解析（python-docx）
│   ├── excel_parser.py     # Excel/CSV 解析（openpyxl）
│   └── text_cleaner.py     # 文本清洗
├── chunker/                # 文本分块模块
│   ├── fixed_chunker.py    # 固定大小分块
│   └── semantic_chunker.py # 语义分块
├── vector/                 # 向量化与检索
│   ├── embedder.py         # Embedding 模型封装
│   ├── chroma_client.py    # ChromaDB 操作
│   └── retriever.py        # 向量检索 + 上下文构建
└── uploads/                # 上传文件存储（运行时自动创建）
```

## ⚙️ 技术栈

| 组件 | 技术 |
|------|------|
| Web 框架 | Flask 3.0+ |
| 向量数据库 | ChromaDB |
| Embedding | 阿里云 DashScope text-embedding-v4 |
| LLM 接口 | OpenAI 兼容 API（DeepSeek / Ollama / 阿里云） |
| 文档解析 | PyMuPDF, python-docx, openpyxl |
| 前端 | 原生 HTML/CSS/JS，无框架依赖 |

## 📝 许可

本项目仅供学习和内部使用。
