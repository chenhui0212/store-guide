"""配置中心
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from dotenv import load_dotenv

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 加载配置文件
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# 避免 MinerU 加载版面模型时，Transformers 并行读取 safetensors 权重发生死锁
os.environ.setdefault("HF_DEACTIVATE_ASYNC_LOAD", "1")


def _int(key: str, default: int) -> int:
    """从环境读整数"""
    return int(os.getenv(key, str(default)))


def _float(key: str, default: float) -> float:
    """从环境读浮点数"""
    return float(os.getenv(key, str(default)))


def _bool(key: str, default: str) -> bool:
    """从环境读布尔值"""
    return os.getenv(key, default).strip().lower() in {"1", "true", "yes", "on"}


def _csv(key: str, default: str = "") -> tuple[str, ...]:
    """读取逗号分隔的环境变量"""
    return tuple(
        item.strip()
        for item in os.getenv(key, default).split(",")
        if item.strip()
    )


def _size(key: str, default: str) -> int:
    value = os.getenv(key, default)
    if value is None:
        raise ValueError(f"缺少配置项：{key}")

    match = re.fullmatch(r"\s*(\d+)\s*(B|KB|MB|GB)?\s*", value, re.IGNORECASE)
    if not match:
        raise ValueError(f"{key} 格式无效：{value!r}，示例：10MB")

    number = int(match.group(1))
    unit = (match.group(2) or "B").upper()
    multiplier = {"B": 1, "KB": 1024, "MB": 1024 ** 2, "GB": 1024 ** 3}[unit]
    return number * multiplier


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# LLM
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
CHAT_MODEL = os.getenv("CHAT_MODEL", "deepseek-v4-pro")

DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "")
DASHSCOPE_API_BASE = os.getenv("DASHSCOPE_API_BASE", "")
DASHSCOPE_VLM_MODEL = os.getenv("DASHSCOPE_VLM_MODEL", "qwen3-vl-plus")

# Embedding
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3")
EMBEDDING_BATCH_SIZE = _int("EMBEDDING_BATCH_SIZE", 8)
EMBEDDING_DEVICE = os.getenv("EMBEDDING_DEVICE", "cpu")
EMBEDDING_USE_FP16 = _bool("EMBEDDING_USE_FP16", "False")

# Reranker
RERANK_MODEL = os.getenv("RERANK_MODEL", "BAAI/bge-reranker-large")
RERANK_BATCH_SIZE = _int("RERANK_BATCH_SIZE", 8)
RERANK_DEVICE = os.getenv("RERANK_DEVICE", "cpu")
RERANK_USE_FP16 = _bool("RERANK_USE_FP16", "False")

# Tavily
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "").strip()
TAVILY_SEARCH_LIMIT = _int("TAVILY_SEARCH_LIMIT", 5)
TAVILY_SEARCH_TIMEOUT = _float("TAVILY_SEARCH_TIMEOUT", 5.0)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据层连接
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Milvus
MILVUS_URI = os.getenv("MILVUS_URI", "http://localhost:19530")
MILVUS_DATABASE = os.getenv("MILVUS_DATABASE", "store_guide")
MILVUS_ITEM_NAME_COLLECTION = os.getenv("MILVUS_ITEM_NAME_COLLECTION", "kb_item_names")
MILVUS_CHUNK_COLLECTION = os.getenv("MILVUS_CHUNK_COLLECTION", "kb_chunks")

# MinIO
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "localhost:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minioadmin")
MINIO_BUCKET = os.getenv("MINIO_BUCKET", "store-guide")
MINIO_SECURE = _bool("MINIO_SECURE", "False")

# Neo4j
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USERNAME = os.getenv("NEO4J_USERNAME", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "neo4j-dev")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "store-guide")

# PostgreSQL
POSTGRES_URI = os.getenv("POSTGRES_URI", "postgresql://postgres:postgres@localhost:5432/store-guide")

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 业务参数
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 文本处理参数
SUPPORTED_EXTENSIONS = frozenset(
    f".{item.lower().lstrip('.')}"
    for item in _csv("SUPPORTED_EXTENSIONS", ".pdf,.docx,.md")
)
MAX_FILE_SIZE = _size("MAX_FILE_SIZE", "10MB")

# Markdown 切分参数（按字符计数）
CHUNK_SIZE = _int("CHUNK_SIZE", 1000)
CHUNK_OVERLAP = _int("CHUNK_OVERLAP", 0)

# 导入任务并发和总数上限
MAX_WORKERS = _int("MAX_WORKERS", 2)
MAX_IN_FLIGHT_TASKS = _int("MAX_IN_FLIGHT_TASKS", 10)

# 产品名识别输入范围
ITEM_NAME_MAX_CHUNKS = _int("ITEM_NAME_MAX_CHUNKS", 5)
ITEM_NAME_MAX_CONTEXT_CHARS = _int("ITEM_NAME_MAX_CONTEXT_CHARS", 3000)

# 商品查询
ITEM_SEARCH_LIMIT = _int("ITEM_SEARCH_LIMIT", 5)
ITEM_OPTION_LIMIT = _int("ITEM_OPTION_LIMIT", 3)
ITEM_OPTION_MIN_SCORE = _float("ITEM_OPTION_MIN_SCORE", 0.62)
ITEM_CONFIRM_MIN_SCORE = _float("ITEM_CONFIRM_MIN_SCORE", 0.72)
ITEM_CONFIRM_MIN_GAP = _float("ITEM_CONFIRM_MIN_GAP", 0.05)
CHAT_HISTORY_TURNS = _int("CHAT_HISTORY_TURNS", 6)

# 文档块检索
CHUNK_SEARCH_LIMIT = _int("CHUNK_SEARCH_LIMIT", 5)

# RRF 文档块融合
RRF_K = _int("RRF_K", 60)
RRF_HYBRID_WEIGHT = _float("RRF_HYBRID_WEIGHT", 1.0)
RRF_HYDE_WEIGHT = _float("RRF_HYDE_WEIGHT", 1.0)

# 文档块重排
RERANK_MIN_CHUNKS = _int("RERANK_MIN_CHUNKS", 2)
RERANK_MAX_CHUNKS = _int("RERANK_MAX_CHUNKS", 4)
RERANK_SCORE_GAP = _float("RERANK_SCORE_GAP", 0.12)
