"""
检查表的注释信息
"""
from dotenv import load_dotenv
import os
from loguru import logger

# 加载环境变量
load_dotenv()

from ai_yinji import MySQLDatabase

# loguru 已默认配置，可以直接使用 logger.info(), logger.error() 等方法

def check_table_comments():
    """检查表的注释"""
    try:
        host = os.getenv('MYSQL_HOST', 'localhost')
        port = int(os.getenv('MYSQL_PORT', '3306'))
        database = os.getenv('MYSQL_DATABASE', 'ai_yingji')
        user = os.getenv('MYSQL_USER', 'root')
        password = os.getenv('MYSQL_PASSWORD', '')
        
        db = MySQLDatabase(host=host, port=port, database=database, user=user, password=password)
        
        logger.info("=" * 70)
        logger.info("检查表的注释信息")
        logger.info("=" * 70)
        
        # 获取所有表
        tables = db.get_tables()
        logger.info(f"\n数据库中共有 {len(tables)} 个表\n")
        
        # 检查每个表的注释
        for table_name in sorted(tables):
            logger.info(f"\n表: {table_name}")
            logger.info("-" * 70)
            
            # 查询表注释
            query = f"""
            SELECT table_comment
            FROM information_schema.tables
            WHERE table_schema = '{database}' AND table_name = '{table_name}'
            """
            result = db.execute_query(query)
            # 兼容大小写不同的键名（mysql-connector 可能返回大写或小写）
            if result and (result[0].get('table_comment') or result[0].get('TABLE_COMMENT')):
                comment = result[0].get('table_comment') or result[0].get('TABLE_COMMENT', '')
                logger.info(f"表注释: {comment}")
            else:
                logger.info("表注释: 无")
            
            # 查询字段注释
            query = f"""
            SELECT column_name, column_comment, column_type
            FROM information_schema.columns 
            WHERE table_schema = '{database}' AND table_name = '{table_name}'
            AND column_comment IS NOT NULL AND column_comment != ''
            ORDER BY ordinal_position
            """
            columns = db.execute_query(query)
            
            if columns:
                logger.info(f"\n有注释的字段 ({len(columns)} 个):")
                for col in columns:
                    # 兼容大小写不同的键名（mysql-connector 可能返回大写或小写）
                    col_name = col.get('column_name') or col.get('COLUMN_NAME', 'N/A')
                    col_type = col.get('column_type') or col.get('COLUMN_TYPE', 'N/A')
                    col_comment = col.get('column_comment') or col.get('COLUMN_COMMENT', '')
                    logger.info(f"  - {col_name:30} ({col_type:20}) : {col_comment}")
            else:
                logger.info("\n无注释字段")
        
        logger.info("\n" + "=" * 70)
        logger.info("检查完成")
        logger.info("=" * 70)
        
    except Exception as e:
        logger.error(f"检查失败: {e}")
        import traceback
        logger.error(traceback.format_exc())

if __name__ == "__main__":
    check_table_comments()
