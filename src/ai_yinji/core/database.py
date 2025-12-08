"""
MySQL数据库连接模块
"""
from typing import Optional, List, Dict, Any
import mysql.connector
from mysql.connector import Error, pooling
from loguru import logger


class MySQLDatabase:
    """MySQL数据库连接管理类"""
    
    def __init__(
        self,
        host: str = "localhost",
        port: int = 3306,
        database: str = "",
        user: str = "root",
        password: str = "",
        pool_size: int = 5
    ):
        """
        初始化MySQL数据库连接
        
        Args:
            host: 数据库主机地址
            port: 数据库端口
            database: 数据库名称
            user: 用户名
            password: 密码
            pool_size: 连接池大小
        """
        self.config = {
            'host': host,
            'port': port,
            'database': database,
            'user': user,
            'password': password,
            'charset': 'utf8mb4',
            'autocommit': True
        }
        self.pool_size = pool_size
        self.pool = None
        self._create_pool()
    
    def _create_pool(self):
        """创建连接池"""
        try:
            pool_config = self.config.copy()
            self.pool = mysql.connector.pooling.MySQLConnectionPool(
                pool_name="ai_yinji_pool",
                pool_size=self.pool_size,
                pool_reset_session=True,
                **pool_config
            )
            logger.info("MySQL连接池创建成功")
        except Error as e:
            logger.error(f"创建MySQL连接池失败: {e}")
            raise
    
    def get_connection(self):
        """
        从连接池获取连接
        
        Returns:
            Connection对象
        """
        try:
            if self.pool:
                connection = self.pool.get_connection()
                logger.debug("成功获取数据库连接")
                return connection
            else:
                raise Exception("连接池未初始化")
        except Error as e:
            logger.error(f"获取数据库连接失败: {e}")
            raise
    
    def execute_query(
        self,
        query: str,
        params: Optional[tuple] = None
    ) -> List[Dict[str, Any]]:
        """
        执行SELECT查询
        
        Args:
            query: SQL查询语句
            params: 查询参数
            
        Returns:
            查询结果列表
        """
        connection = None
        cursor = None
        try:
            connection = self.get_connection()
            cursor = connection.cursor(dictionary=True)
            
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            results = cursor.fetchall()
            logger.debug(f"查询执行成功，返回 {len(results)} 条记录")
            return results
        
        except Error as e:
            logger.error(f"执行查询失败: {e}")
            raise
        
        finally:
            if cursor:
                cursor.close()
            if connection:
                connection.close()
    
    def execute_update(
        self,
        query: str,
        params: Optional[tuple] = None
    ) -> int:
        """
        执行UPDATE/INSERT/DELETE操作
        
        Args:
            query: SQL语句
            params: 参数
            
        Returns:
            受影响的行数
        """
        connection = None
        cursor = None
        try:
            connection = self.get_connection()
            cursor = connection.cursor()
            
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            
            row_count = cursor.rowcount
            connection.commit()
            logger.debug(f"更新操作成功，影响 {row_count} 行")
            return row_count
        
        except Error as e:
            if connection:
                connection.rollback()
            logger.error(f"执行更新失败: {e}")
            raise
        
        finally:
            if cursor:
                cursor.close()
            if connection:
                connection.close()
    
    def execute_batch(
        self,
        query: str,
        params_list: List[tuple]
    ) -> int:
        """
        批量执行SQL语句
        
        Args:
            query: SQL语句
            params_list: 参数列表
            
        Returns:
            受影响的总行数
        """
        connection = None
        cursor = None
        try:
            connection = self.get_connection()
            cursor = connection.cursor()
            
            cursor.executemany(query, params_list)
            row_count = cursor.rowcount
            connection.commit()
            logger.info(f"批量操作成功，影响 {row_count} 行")
            return row_count
        
        except Error as e:
            if connection:
                connection.rollback()
            logger.error(f"批量操作失败: {e}")
            raise
        
        finally:
            if cursor:
                cursor.close()
            if connection:
                connection.close()
    
    def get_tables(self) -> List[str]:
        """
        获取数据库中的所有表名
        
        Returns:
            表名列表
        """
        query = "SHOW TABLES"
        results = self.execute_query(query)
        table_column = f"Tables_in_{self.config['database']}"
        return [row[table_column] for row in results]
    
    def get_table_schema(self, table_name: str) -> List[Dict[str, Any]]:
        """
        获取表结构
        
        Args:
            table_name: 表名
            
        Returns:
            表结构信息列表
        """
        query = f"DESCRIBE {table_name}"
        return self.execute_query(query)
    
    def test_connection(self) -> bool:
        """
        测试数据库连接
        
        Returns:
            连接是否成功
        """
        try:
            connection = self.get_connection()
            if connection.is_connected():
                logger.info("数据库连接测试成功")
                return True
            else:
                logger.error("数据库连接失败")
                return False
        except Error as e:
            logger.error(f"数据库连接测试失败: {e}")
            return False


def create_mysql_connection_from_env():
    """
    从环境变量创建MySQL连接
    
    环境变量:
        MYSQL_HOST: 数据库主机
        MYSQL_PORT: 数据库端口
        MYSQL_DATABASE: 数据库名称
        MYSQL_USER: 用户名
        MYSQL_PASSWORD: 密码
        MYSQL_POOL_SIZE: 连接池大小
        
    Returns:
        MySQLDatabase实例
    """
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    
    config = {
        'host': os.getenv('MYSQL_HOST', 'localhost'),
        'port': int(os.getenv('MYSQL_PORT', '3306')),
        'database': os.getenv('MYSQL_DATABASE', ''),
        'user': os.getenv('MYSQL_USER', 'root'),
        'password': os.getenv('MYSQL_PASSWORD', ''),
        'pool_size': int(os.getenv('MYSQL_POOL_SIZE', '5'))
    }
    
    return MySQLDatabase(**config)
