"""
将 Excel 文件导入到 MySQL 数据库
"""
from pathlib import Path
from dotenv import load_dotenv
import os
import pandas as pd
from typing import List, Dict, Any
import re
from loguru import logger

# 加载环境变量
load_dotenv()

# 导入MySQL模块
from ai_yinji import MySQLDatabase

# loguru 已默认配置，可以直接使用 logger.info(), logger.error() 等方法


def get_mysql_type(pandas_type: str) -> str:
    """
    将 pandas 数据类型转换为 MySQL 数据类型
    
    Args:
        pandas_type: pandas 数据类型
        
    Returns:
        MySQL 数据类型
    """
    pandas_type = str(pandas_type).lower()
    
    if 'int' in pandas_type:
        return 'INT'
    elif 'float' in pandas_type or 'double' in pandas_type:
        return 'DOUBLE'
    elif 'bool' in pandas_type:
        return 'BOOLEAN'
    elif 'datetime' in pandas_type:
        return 'DATETIME'
    elif 'date' in pandas_type:
        return 'DATE'
    elif 'time' in pandas_type:
        return 'TIME'
    else:
        # 默认为 VARCHAR，长度根据实际情况调整
        return 'TEXT'


def get_column_type(df: pd.DataFrame, column: str) -> str:
    """
    根据列的数据推断 MySQL 数据类型
    
    Args:
        df: DataFrame
        column: 列名
        
    Returns:
        MySQL 数据类型字符串
    """
    # 检查列的数据
    sample = df[column].dropna()
    
    if len(sample) == 0:
        return 'TEXT'
    
    # 检查是否是整数
    if sample.dtype in ['int64', 'int32']:
        # 检查值范围
        try:
            max_val = sample.max()
            min_val = sample.min()
            
            # 如果值很大，直接使用 BIGINT
            if abs(max_val) > 2147483647 or abs(min_val) > 2147483647:
                return 'BIGINT'
            elif abs(max_val) > 32767 or abs(min_val) > 32767:
                return 'INT'
            elif abs(max_val) > 127 or abs(min_val) > 127:
                return 'SMALLINT'
            else:
                return 'TINYINT'
        except:
            return 'BIGINT'
    
    # 检查是否是浮点数
    elif sample.dtype in ['float64', 'float32']:
        return 'DOUBLE'
    
    # 检查是否是布尔值
    elif sample.dtype == 'bool':
        return 'BOOLEAN'
    
    # 检查是否是日期时间
    elif 'datetime' in str(sample.dtype):
        return 'DATETIME'
    
    # 检查是否是时间
    elif 'timedelta' in str(sample.dtype):
        return 'TIME'
    
    # 字符串类型
    else:
        # 获取所有数据的最大长度（不只是前100行）
        try:
            max_len = df[column].astype(str).str.len().max()
        except:
            max_len = 65535
        
        # 使用更宽松的长度限制
        if max_len <= 255:
            return f'VARCHAR(500)'  # 增加缓冲
        elif max_len <= 500:
            return f'VARCHAR({int(max_len * 2)})'  # 增加缓冲
        elif max_len <= 65535:
            return 'TEXT'
        elif max_len <= 16777215:
            return 'MEDIUMTEXT'
        else:
            return 'LONGTEXT'


def create_table_from_excel(
    db: MySQLDatabase,
    table_name: str,
    df: pd.DataFrame
) -> bool:
    """
    根据 DataFrame 创建 MySQL 表
    
    Args:
        db: MySQL 数据库连接
        table_name: 表名
        df: DataFrame
        
    Returns:
        是否成功
    """
    try:
        # 检查表是否已存在
        try:
            existing_tables = db.get_tables()
            if table_name in existing_tables:
                logger.warning(f"表 '{table_name}' 已存在，跳过创建")
                return True
        except:
            pass
        
        # 生成 CREATE TABLE 语句
        columns = []
        for col in df.columns:
            col_type = get_column_type(df, col)
            # MySQL 中的列名需要用反引号包裹，以避免关键字冲突
            col_name = f"`{col}`"
            columns.append(f"{col_name} {col_type}")
        
        create_sql = f"CREATE TABLE IF NOT EXISTS `{table_name}` (\n"
        create_sql += ",\n".join(columns)
        create_sql += "\n) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;"
        
        logger.info(f"\n正在创建表 '{table_name}'...")
        logger.debug(f"SQL: {create_sql}")
        
        # 执行创建表语句
        db.execute_update(create_sql)
        
        logger.info(f"✓ 成功创建表 '{table_name}'")
        return True
        
    except Exception as e:
        logger.error(f"创建表 '{table_name}' 失败: {e}")
        return False


def import_data_to_table(
    db: MySQLDatabase,
    table_name: str,
    df: pd.DataFrame,
    batch_size: int = 1000
) -> int:
    """
    将 DataFrame 数据导入到 MySQL 表
    
    Args:
        db: MySQL 数据库连接
        table_name: 表名
        df: DataFrame
        batch_size: 批处理大小
        
    Returns:
        导入的行数
    """
    try:
        # 处理 NaN 值，替换为 None
        # 首先处理字符串 'nan'（忽略大小写）
        df = df.replace(['nan', 'NaN', 'NAN'], None)
        # 然后处理 pandas NA 和空字符串
        df = df.replace({pd.NA: None, '': None})
        # 最后确保所有 NaN 值都被替换
        df = df.where(pd.notnull(df), None)

        # 获取列名
        columns = df.columns.tolist()

        # 生成 INSERT 语句
        col_names = ', '.join([f"`{col}`" for col in columns])
        placeholders = ', '.join(['%s' for _ in columns])
        insert_sql = f"INSERT INTO `{table_name}` ({col_names}) VALUES ({placeholders})"

        # 准备数据，将 DataFrame 转换为列表
        # 使用 to_dict('records') 方法可以更好地处理 NaN 值
        records = []
        for _, row in df.iterrows():
            # 将行转换为字典，然后确保所有值都不是 NaN
            record_dict = row.to_dict()
            # 检查并替换任何残留的 NaN 值
            cleaned_record = []
            for key, value in record_dict.items():
                # 处理各种 NaN 情况
                if pd.isna(value) or value == 'nan' or value == 'NaN' or value == 'NAN':
                    cleaned_record.append(None)
                else:
                    cleaned_record.append(value)
            records.append(tuple(cleaned_record))
        
        # 分批插入
        total_rows = len(records)
        imported = 0
        
        logger.info(f"正在导入数据到表 '{table_name}'（共 {total_rows} 行）...")
        
        for i in range(0, total_rows, batch_size):
            batch = records[i:i+batch_size]
            try:
                db.execute_batch(insert_sql, batch)
                imported += len(batch)
                logger.info(f"  已导入 {imported}/{total_rows} 行")
            except Exception as e:
                logger.error(f"  导入批次 {i//batch_size + 1} 失败: {e}")
                # 继续导入下一批
        
        logger.info(f"✓ 成功导入 {imported} 行数据到表 '{table_name}'")
        return imported
        
    except Exception as e:
        logger.error(f"导入数据到表 '{table_name}' 失败: {e}")
        return 0


def clean_table_name(filename: str) -> str:
    """
    清理文件名，使其适合作为 MySQL 表名
    
    Args:
        filename: 文件名
        
    Returns:
        清理后的表名
    """
    # 去除扩展名
    name = Path(filename).stem
    
    # 替换不合适的字符为下划线
    name = re.sub(r'[^a-zA-Z0-9_]+', '_', name)
    
    # 确保不以数字开头
    if name and name[0].isdigit():
        name = 't_' + name
    
    # 转换为小写
    name = name.lower()
    
    return name


def clean_existing_tables(db: MySQLDatabase, table_names: List[str]):
    """
    清理已存在的表
    
    Args:
        db: MySQL 数据库连接
        table_names: 要清理的表名列表
    """
    try:
        existing_tables = db.get_tables()
        for table_name in table_names:
            if table_name in existing_tables:
                logger.info(f"删除表: {table_name}")
                db.execute_update(f"DROP TABLE IF EXISTS `{table_name}`")
                logger.info(f"✓ 已删除表: {table_name}")
    except Exception as e:
        logger.error(f"清理表失败: {e}")


def import_excel_files_to_mysql(clean_existing: bool = True):
    """
    导入所有 Excel 文件到 MySQL 数据库
    
    Args:
        clean_existing: 是否清理已存在的表
    """
    try:
        # 获取数据库连接信息
        host = os.getenv('MYSQL_HOST', 'localhost')
        port = int(os.getenv('MYSQL_PORT', '3306'))
        database = os.getenv('MYSQL_DATABASE', 'ai_yingji')
        user = os.getenv('MYSQL_USER', 'root')
        password = os.getenv('MYSQL_PASSWORD', '')
        
        # 创建数据库连接
        logger.info("=" * 70)
        logger.info("开始导入 Excel 文件到 MySQL 数据库")
        logger.info("=" * 70)
        logger.info(f"\n数据库: {database}")
        logger.info(f"Host: {host}:{port}")
        
        db = MySQLDatabase(
            host=host,
            port=port,
            database=database,
            user=user,
            password=password
        )
        
        # 测试连接
        if not db.test_connection():
            logger.error("数据库连接失败！")
            return
        
        # 获取所有 Excel 文件
        excel_dir = Path("data/excel_files")
        excel_files = list(excel_dir.glob("*.xlsx"))
        
        if not excel_files:
            logger.error("未找到 Excel 文件！")
            return
        
        logger.info(f"\n找到 {len(excel_files)} 个 Excel 文件")
        
        # 如果需要清理，先删除已存在的表
        if clean_existing:
            table_names = [clean_table_name(f.name) for f in excel_files]
            clean_existing_tables(db, table_names)
        
        # 处理每个文件
        success_count = 0
        for excel_file in excel_files:
            try:
                # 获取表名（去除扩展名）
                table_name = clean_table_name(excel_file.name)
                
                logger.info("\n" + "=" * 70)
                logger.info(f"处理文件: {excel_file.name}")
                logger.info(f"表名: {table_name}")
                logger.info("=" * 70)
                
                # 读取 Excel 文件
                logger.info("正在读取 Excel 文件...")
                df = pd.read_excel(excel_file)
                logger.info(f"  读取成功，共 {len(df)} 行，{len(df.columns)} 列")
                
                # 创建表
                if not create_table_from_excel(db, table_name, df):
                    logger.error(f"创建表 '{table_name}' 失败")
                    continue
                
                # 导入数据
                imported_rows = import_data_to_table(db, table_name, df)
                
                if imported_rows > 0:
                    success_count += 1
                    logger.info(f"✓ 文件 '{excel_file.name}' 处理完成")
                else:
                    logger.error(f"✗ 文件 '{excel_file.name}' 导入失败")
                    
            except Exception as e:
                logger.error(f"处理文件 '{excel_file.name}' 时出错: {e}")
                import traceback
                logger.error(traceback.format_exc())
        
        # 总结
        logger.info("\n" + "=" * 70)
        logger.info(f"导入完成！成功处理 {success_count}/{len(excel_files)} 个文件")
        logger.info("=" * 70)
        
    except Exception as e:
        logger.error(f"导入过程出错: {e}")
        import traceback
        logger.error(traceback.format_exc())


if __name__ == "__main__":
    import_excel_files_to_mysql()
