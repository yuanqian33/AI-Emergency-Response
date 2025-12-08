"""
AI Yingji - 基于向量数据库的智能问答系统
"""

__version__ = "0.1.0"

# 导出核心模块
from .core.vector_store import load_vector_index, create_index_from_nodes
from .core.query_engine import (
    create_query_engine,  
    query_with_scores
)
from .core.database import MySQLDatabase, create_mysql_connection_from_env
from .core.sql_query_engine import (
    create_sql_database,
    create_sql_query_engine,
    query_mysql_with_nl
)
from .mysql_utils import get_all_tables
from .core.hybrid_query_engine import (
    HybridQueryEngine
)
from .loaders.markdown_loader import load_markdown_documents, parse_markdown_nodes
from .loaders.excel_loader import load_excel_documents, parse_excel_nodes
from .models.model_loader import get_model_loaders

# 从services模块导出
from .services.batch_query_services import process_from_hybrid

__all__ = [
    "load_vector_index",
    "create_index_from_nodes",
    "create_query_engine", 
    "query_with_scores",
    "MySQLDatabase",
    "create_mysql_connection_from_env",
    "create_sql_database",
    "create_sql_query_engine",
    "query_mysql_with_nl",
    "get_all_tables",
    "HybridQueryEngine",
    "load_markdown_documents",
    "parse_markdown_nodes",
    "load_excel_documents",
    "parse_excel_nodes",
    "get_model_loaders",
    "process_from_hybrid",
]

