"""
Configuration management
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()


class Config:
    """配置类"""
    
    # API 配置
    OPENAI_API_BASE = os.getenv("OPENAI_API_BASE", "https://api.siliconflow.cn/v1")
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    
    # 模型配置
    LLM_MODEL = os.getenv("LLM_MODEL")
    EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "Qwen/Qwen3-Embedding-8B")
    
    # 路径配置
    DATA_DIR = Path("data")
    MD_FILES_DIR = DATA_DIR / "md_files"
    EXCEL_FILES_DIR = DATA_DIR / "excel_files"
    QUESTION_FILE = DATA_DIR / "question.csv"
    OUTPUT_DIR = DATA_DIR / "output_answer"
    CHROMA_DB_PATH = Path("chroma_db")
    
    # Chroma配置
    COLLECTION_NAME = "documents"
    
    # Query Engine 默认配置
    DEFAULT_SIMILARITY_TOP_K = 10
    DEFAULT_RESPONSE_MODE = "tree_summarize"
    DEFAULT_SIMILARITY_CUTOFF = 0.7
    
    # MySQL 配置
    MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
    MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
    MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "ai_yingji")
    MYSQL_USER = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
    MYSQL_POOL_SIZE = int(os.getenv("MYSQL_POOL_SIZE", "5"))

