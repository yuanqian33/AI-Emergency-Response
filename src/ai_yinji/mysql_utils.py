"""
MySQL 数据库工具函数模块
提供 MySQL 数据库连接、表信息查询等基础工具函数
"""
from typing import List, Optional, Set, Tuple, TypedDict
from urllib.parse import quote_plus
from sqlalchemy import create_engine, Engine, inspect, event
from llama_index.core import SQLDatabase
from loguru import logger


# ==================== 类型定义 ====================

class DatabaseConfig(TypedDict):
    """数据库配置类型"""
    host: str
    port: int
    database: str
    user: str
    password: str


# ==================== 常量定义 ====================

# 删除状态字段的可能名称
DELETE_STATUS_FIELDS: Set[str] = {
    'delete_status', 'delete_mark'
}

# 审核状态字段的可能名称
CHECK_STATUS_FIELDS: Set[str] = {
    'check_status', 'audit_status', 'approve_status'
}

# 企业基础表
ENTERPRISE_BASE_TABLE: str = 'base_t_enterprise_draft'
ENTERPRISE_PROMISE_TABLE: str = 'enterprise_promise'

# 数据库连接池配置
DB_POOL_SIZE: int = 5
DB_MAX_OVERFLOW: int = 10


# ==================== 数据库连接函数 ====================

def build_db_url(
    user: str, 
    password: str, 
    host: str, 
    port: int, 
    database: str
) -> str:
    """
    构建数据库连接URL
    
    Args:
        user: 用户名
        password: 密码
        host: 主机地址
        port: 端口
        database: 数据库名
        
    Returns:
        数据库连接URL
    """
    # 对用户名和密码进行URL编码，防止特殊字符导致连接失败
    user_encoded = quote_plus(user)
    password_encoded = quote_plus(password)
    
    # 构建基础URL（不包含额外参数，参数通过connect_args传递）
    return f"mysql+mysqlconnector://{user_encoded}:{password_encoded}@{host}:{port}/{database}"


def get_db_config_from_params_or_env(
    host: Optional[str] = None,
    port: Optional[int] = None,
    database: Optional[str] = None,
    user: Optional[str] = None,
    password: Optional[str] = None
) -> DatabaseConfig:
    """
    从参数或环境变量获取数据库配置
    
    Args:
        host: 数据库主机（可选）
        port: 数据库端口（可选）
        database: 数据库名（可选）
        user: 用户名（可选）
        password: 密码（可选）
    
    Returns:
        数据库配置字典
    """
    from ai_yinji.utils.config import Config
    
    return DatabaseConfig(
        host=host if host is not None else Config.MYSQL_HOST,
        port=port if port is not None else Config.MYSQL_PORT,
        database=database if database is not None else Config.MYSQL_DATABASE,
        user=user if user is not None else Config.MYSQL_USER,
        password=password if password is not None else Config.MYSQL_PASSWORD,
    )


def create_db_engine(
    db_config: DatabaseConfig,
    read_only: bool = True
) -> Engine:
    """
    创建数据库引擎（针对只读SELECT查询优化）
    
    注意：对于只读连接，此函数会在底层MySQL连接上启用autocommit模式。
    这避免了SQLAlchemy事务管理与MySQL connector之间的冲突导致的
    "Commands out of sync"错误。虽然底层连接处于autocommit模式，
    SQLAlchemy仍然可以正常工作，但不会主动管理事务。
    
    Args:
        db_config: 数据库配置
        read_only: 是否为只读连接（默认True，适用于SELECT查询）
        
    Returns:
        SQLAlchemy引擎
    """
    db_url = build_db_url(**db_config)
    
    # 只读连接的引擎优化配置
    engine_kwargs = {
        "pool_size": DB_POOL_SIZE,
        "max_overflow": DB_MAX_OVERFLOW,
        "pool_pre_ping": True,  # 连接前检查连接有效性
        "pool_recycle": 3600,  # 1小时后回收连接，防止连接过期
        "echo": False,  # 设为 True 可查看生成的 SQL
    }
    
    # MySQL connector 连接参数
    # 注意：timeout等参数必须通过connect_args传递，不能放在URL中
    # 因为MySQL connector期望这些参数是整数类型，而URL参数都是字符串
    connect_args = {
        "charset": "utf8mb4",
    }
    
    # 针对只读操作的额外优化
    if read_only:
        # 只读连接优化配置
        engine_kwargs.update({
            "isolation_level": "READ COMMITTED",  # 读取已提交，适合只读查询
            # 对于只读连接且启用autocommit模式时，连接返回池时不需要重置操作
            # 因为autocommit模式下没有事务状态需要清理
            "pool_reset_on_return": None,
        })
        # 只读连接的超时设置（通过connect_args传递，确保类型正确）
        connect_args.update({
            "read_timeout": 30,  # 读取超时时间（秒）
            "connect_timeout": 10,  # 连接超时时间（秒）
        })
    
    engine_kwargs["connect_args"] = connect_args
    
    engine = create_engine(db_url, **engine_kwargs)
    
    # 为只读连接设置事件监听器，在连接建立时启用autocommit模式
    if read_only:
        @event.listens_for(engine, "connect")
        def set_autocommit(dbapi_conn, connection_record):
            """
            连接建立时设置为 autocommit 模式
            
            这可以避免 MySQL connector 在执行查询后尝试 commit/rollback 时
            与 SQLAlchemy 事务管理机制冲突导致的 "Commands out of sync" 错误。
            在 autocommit 模式下，每个查询都是自动提交的，不需要显式的事务管理。
            """
            try:
                dbapi_conn.autocommit = True
            except Exception as e:
                logger.warning(f"设置 autocommit 失败: {e}")
    
    return engine


def create_sql_database(
    host: Optional[str] = None,
    port: Optional[int] = None,
    database: Optional[str] = None,
    user: Optional[str] = None,
    password: Optional[str] = None,
    tables: Optional[List[str]] = None,
    sample_rows_in_table_info: int = 3,
    read_only: bool = True
) -> Tuple[SQLDatabase, List[str]]:
    """
    从环境变量或参数创建 SQLAlchemy 数据库连接（针对SELECT查询优化）
    
    注意：
    - 此函数专门为只读SELECT查询优化，所有操作均为查询操作
    - 底层MySQL连接启用autocommit模式，避免事务管理冲突
    - SQLDatabase默认只执行SELECT查询，符合只读需求
    
    Args:
        host: 数据库主机地址
        port: 数据库端口
        database: 数据库名称
        user: 用户名
        password: 密码
        tables: 要包含的表列表，None 表示所有表
        sample_rows_in_table_info: 表信息中包含的样本行数
        read_only: 是否为只读连接（默认True，适用于SELECT查询）
        
    Returns:
        SQLDatabase 实例和表列表
        
    Raises:
        ValueError: 当数据库连接失败时
    """
    # 从配置获取参数
    db_config = get_db_config_from_params_or_env(
        host=host, port=port, database=database, user=user, password=password
    )
    
    try:
        # 创建 SQLAlchemy 引擎（已针对只读查询优化）
        engine = create_db_engine(db_config, read_only=read_only)
        mode_str = "只读模式" if read_only else "读写模式"
        logger.info(f"已连接到 MySQL 数据库: {db_config['database']} ({mode_str})")
        
        # 如果没有指定表，获取所有表
        if tables is None:
            inspector = inspect(engine)
            tables = inspector.get_table_names()
            table_preview = ', '.join(tables[:5])
            suffix = '...' if len(tables) > 5 else ''
            logger.info(f"发现 {len(tables)} 张表: {table_preview}{suffix}")
        
        # 创建 SQLDatabase 实例
        # 注意：SQLDatabase 默认只执行 SELECT 查询，符合只读需求
        sql_database = SQLDatabase(
            engine, 
            include_tables=tables,
            sample_rows_in_table_info=sample_rows_in_table_info
        )
        
        return sql_database, tables
        
    except Exception as e:
        logger.error(f"创建数据库连接失败: {e}")
        raise ValueError(f"无法连接到数据库 {db_config['database']}: {e}") from e


# ==================== 表信息查询函数 ====================

def get_table_columns(engine: Engine, table_name: str) -> List[str]:
    """
    获取表的所有列名
    
    Args:
        engine: SQLAlchemy引擎
        table_name: 表名
        
    Returns:
        列名列表
    """
    try:
        inspector = inspect(engine)
        columns = inspector.get_columns(table_name)
        return [col['name'] for col in columns]
    except Exception as e:
        logger.error(f"获取表 {table_name} 列信息失败: {e}")
        return []


def detect_tables_with_org_code(engine: Engine, tables: List[str]) -> List[str]:
    """
    检测包含org_code字段的表
    
    Args:
        engine: SQLAlchemy引擎
        tables: 表名列表
        
    Returns:
        包含org_code字段的表名列表
    """
    return [
        table_name for table_name in tables
        if 'org_code' in get_table_columns(engine, table_name)
    ]


def detect_status_fields(
    engine: Engine, 
    table_name: str
) -> Tuple[Optional[str], Optional[str]]:
    """
    检测表中的删除状态和审核状态字段名
    
    Args:
        engine: SQLAlchemy引擎
        table_name: 表名
        
    Returns:
        (删除状态字段名, 审核状态字段名)
    """
    columns = get_table_columns(engine, table_name)
    columns_lower = {col.lower(): col for col in columns}
    
    # 检测删除状态字段
    delete_field = next(
        (columns_lower[field] for field in DELETE_STATUS_FIELDS 
         if field in columns_lower),
        None
    )
    
    # 检测审核状态字段
    check_field = next(
        (columns_lower[field] for field in CHECK_STATUS_FIELDS 
         if field in columns_lower),
        None
    )
    
    return delete_field, check_field


def extract_engine_from_sqldatabase(db_reader: SQLDatabase) -> Optional[Engine]:
    """
    从SQLDatabase实例中提取底层引擎
    
    Args:
        db_reader: SQLDatabase实例
        
    Returns:
        SQLAlchemy引擎，如果无法提取则返回None
    """
    if hasattr(db_reader, 'engine'):
        return db_reader.engine
    elif hasattr(db_reader, '_engine'):
        return db_reader._engine
    logger.warning("无法从 SQLDatabase 中提取引擎")
    return None


def get_all_tables(
    host: Optional[str] = None,
    port: Optional[int] = None,
    database: Optional[str] = None,
    user: Optional[str] = None,
    password: Optional[str] = None,
    read_only: bool = True
) -> List[str]:
    """
    获取数据库中的所有表名（只读查询操作）
    
    Args:
        host: 数据库主机
        port: 数据库端口
        database: 数据库名称
        user: 用户名
        password: 密码
        read_only: 是否为只读连接（默认True）
        
    Returns:
        表名列表
    """
    db_config = get_db_config_from_params_or_env(
        host=host, port=port, database=database, user=user, password=password
    )
    engine = create_db_engine(db_config, read_only=read_only)
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    logger.info(f"数据库中共有 {len(tables)} 张表")
    return tables

