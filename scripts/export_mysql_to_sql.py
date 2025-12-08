"""
MySQL数据库导出脚本
导出所有表的结构、注释和数据为SQL文件
"""
import os
import sys
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional
import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv
from loguru import logger

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

load_dotenv()


class MySQLExporter:
    """MySQL数据库导出类"""
    
    def __init__(
        self,
        host: str = None,
        port: int = None,
        database: str = None,
        user: str = None,
        password: str = None,
        target_version: str = None
    ):
        """
        初始化MySQL导出器
        
        Args:
            host: 数据库主机地址
            port: 数据库端口
            database: 数据库名称
            user: 用户名
            password: 密码
            target_version: 目标MySQL版本 ('5.7' 或 '8.0')，用于兼容性处理
        """
        self.config = {
            'host': host or os.getenv('MYSQL_HOST', 'localhost'),
            'port': port or int(os.getenv('MYSQL_PORT', '3306')),
            'database': database or os.getenv('MYSQL_DATABASE', ''),
            'user': user or os.getenv('MYSQL_USER', 'root'),
            'password': password or os.getenv('MYSQL_PASSWORD', ''),
            'charset': 'utf8mb4'
        }
        self.connection = None
        self.target_version = target_version  # '5.7' 或 '8.0'
        self.source_version = None  # 源数据库版本
    
    def connect(self):
        """连接数据库"""
        try:
            self.connection = mysql.connector.connect(**self.config)
            logger.info(f"成功连接到数据库: {self.config['database']}")
            
            # 获取MySQL版本
            cursor = self.connection.cursor()
            cursor.execute("SELECT VERSION()")
            version_str = cursor.fetchone()[0]
            cursor.close()
            
            # 解析版本号
            version_parts = version_str.split('.')
            if len(version_parts) >= 2:
                self.source_version = f"{version_parts[0]}.{version_parts[1]}"
                logger.info(f"检测到MySQL版本: {version_str} (主版本: {self.source_version})")
            
        except Error as e:
            logger.error(f"数据库连接失败: {e}")
            raise
    
    def close(self):
        """关闭数据库连接"""
        if self.connection and self.connection.is_connected():
            self.connection.close()
            logger.info("数据库连接已关闭")
    
    def get_tables(self) -> List[str]:
        """
        获取数据库中的所有表名
        
        Returns:
            表名列表
        """
        cursor = self.connection.cursor()
        cursor.execute("SHOW TABLES")
        table_column = f"Tables_in_{self.config['database']}"
        tables = [row[0] for row in cursor.fetchall()]
        cursor.close()
        logger.info(f"找到 {len(tables)} 个表")
        return tables
    
    def get_create_table_sql(self, table_name: str) -> str:
        """
        获取表的CREATE TABLE语句（包括表注释）
        并进行版本兼容性处理
        
        Args:
            table_name: 表名
            
        Returns:
            CREATE TABLE SQL语句
        """
        cursor = self.connection.cursor()
        cursor.execute(f"SHOW CREATE TABLE `{table_name}`")
        result = cursor.fetchone()
        cursor.close()
        
        if result:
            create_sql = result[1]
            import re
            
            # 根据目标版本调整字符集和排序规则
            if self.target_version == '5.7':
                # MySQL 5.7 兼容：使用 utf8mb4_unicode_ci
                target_collate = 'utf8mb4_unicode_ci'
            elif self.target_version == '8.0':
                # MySQL 8.0 兼容：使用 utf8mb4_0900_ai_ci（MySQL 8默认）或 utf8mb4_unicode_ci（向后兼容）
                target_collate = 'utf8mb4_unicode_ci'  # 使用向后兼容的排序规则
            else:
                # 未指定目标版本，保持原样或使用兼容性最好的
                target_collate = 'utf8mb4_unicode_ci'
            
            # 确保使用utf8mb4字符集
            if 'CHARSET=' not in create_sql.upper():
                create_sql = create_sql.rstrip(';') + f' DEFAULT CHARSET=utf8mb4 COLLATE={target_collate};'
            else:
                # 替换字符集为utf8mb4
                create_sql = re.sub(r'CHARSET=\w+', 'CHARSET=utf8mb4', create_sql, flags=re.IGNORECASE)
                
                # 替换排序规则（如果存在）
                if 'COLLATE=' in create_sql.upper():
                    create_sql = re.sub(
                        r'COLLATE=\w+', 
                        f'COLLATE={target_collate}', 
                        create_sql, 
                        flags=re.IGNORECASE
                    )
                else:
                    # 如果没有COLLATE，在CHARSET后添加
                    create_sql = re.sub(
                        r'(CHARSET=utf8mb4)(\s|;|$)',
                        rf'\1 COLLATE={target_collate}\2',
                        create_sql,
                        flags=re.IGNORECASE
                    )
            
            # MySQL 5.7 兼容性处理：移除MySQL 8特有的语法
            if self.target_version == '5.7':
                # 移除 MySQL 8 特有的 CHECK 约束语法（如果存在）
                # MySQL 5.7 不支持 CHECK 约束，但通常SHOW CREATE TABLE不会包含
                pass
            
            # 确保CREATE TABLE语句格式正确
            # 移除所有末尾空白，然后确保以分号结尾
            create_sql = create_sql.rstrip()
            if not create_sql.endswith(';'):
                create_sql += ';'
            
            return create_sql
        return ""
    
    def get_table_comment(self, table_name: str) -> Optional[str]:
        """
        获取表的注释
        
        Args:
            table_name: 表名
            
        Returns:
            表注释
        """
        cursor = self.connection.cursor()
        query = """
            SELECT TABLE_COMMENT 
            FROM information_schema.TABLES 
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
        """
        cursor.execute(query, (self.config['database'], table_name))
        result = cursor.fetchone()
        cursor.close()
        
        if result and result[0]:
            return result[0]
        return None
    
    def get_column_comments(self, table_name: str) -> Dict[str, str]:
        """
        获取表中所有列的注释
        
        Args:
            table_name: 表名
            
        Returns:
            列名到注释的字典
        """
        cursor = self.connection.cursor()
        query = """
            SELECT COLUMN_NAME, COLUMN_COMMENT 
            FROM information_schema.COLUMNS 
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
        """
        cursor.execute(query, (self.config['database'], table_name))
        results = cursor.fetchall()
        cursor.close()
        
        return {row[0]: row[1] for row in results if row[1]}
    
    def get_table_data(self, table_name: str) -> List[tuple]:
        """
        获取表的所有数据
        
        Args:
            table_name: 表名
            
        Returns:
            数据行列表
        """
        cursor = self.connection.cursor()
        cursor.execute(f"SELECT * FROM `{table_name}`")
        data = cursor.fetchall()
        column_names = [desc[0] for desc in cursor.description]
        cursor.close()
        
        return data, column_names
    
    def escape_value(self, value: Any) -> str:
        """
        转义SQL值
        
        Args:
            value: 要转义的值
            
        Returns:
            转义后的字符串
        """
        if value is None:
            return 'NULL'
        elif isinstance(value, bool):
            return '1' if value else '0'
        elif isinstance(value, (int, float)):
            return str(value)
        elif isinstance(value, bytes):
            # 二进制数据转换为十六进制
            return f"0x{value.hex()}"
        else:
            # 字符串需要转义
            value_str = str(value)
            # 转义单引号和反斜杠
            value_str = value_str.replace('\\', '\\\\')
            value_str = value_str.replace("'", "\\'")
            value_str = value_str.replace('\n', '\\n')
            value_str = value_str.replace('\r', '\\r')
            value_str = value_str.replace('\t', '\\t')
            return f"'{value_str}'"
    
    def generate_insert_statements(self, table_name: str, data: List[tuple], column_names: List[str]) -> List[str]:
        """
        生成INSERT语句
        
        Args:
            table_name: 表名
            data: 数据行列表
            column_names: 列名列表
            
        Returns:
            INSERT语句列表
        """
        if not data:
            return []
        
        insert_statements = []
        columns_str = ', '.join([f"`{col}`" for col in column_names])
        
        # 批量生成INSERT语句，每1000条一个批次
        batch_size = 1000
        for i in range(0, len(data), batch_size):
            batch = data[i:i + batch_size]
            values_list = []
            
            for row in batch:
                values = ', '.join([self.escape_value(val) for val in row])
                values_list.append(f"({values})")
            
            values_str = ',\n    '.join(values_list)
            insert_sql = f"INSERT INTO `{table_name}` ({columns_str}) VALUES\n    {values_str};"
            insert_statements.append(insert_sql)
        
        return insert_statements
    
    
    def export_table(self, table_name: str) -> str:
        """
        导出单个表的SQL语句
        
        Args:
            table_name: 表名
            
        Returns:
            表的SQL语句字符串
        """
        logger.info(f"正在导出表: {table_name}")
        
        sql_parts = []
        
        # 0. 添加DROP TABLE IF EXISTS（用于重新导入）
        sql_parts.append(f"DROP TABLE IF EXISTS `{table_name}`;")
        
        # 1. 添加表注释（如果有）
        table_comment = self.get_table_comment(table_name)
        if table_comment:
            sql_parts.append(f"-- 表注释: {table_comment}")
        
        # 2. 获取CREATE TABLE语句（已包含表注释和列注释）
        create_sql = self.get_create_table_sql(table_name)
        
        sql_parts.append(f"-- 表结构: {table_name}")
        # create_sql已经包含了分号和换行符，直接添加
        sql_parts.append(create_sql.rstrip())  # 移除末尾多余的换行，由join统一处理
        
        # 3. 获取表数据并生成INSERT语句
        try:
            data, column_names = self.get_table_data(table_name)
            if data:
                sql_parts.append("")  # CREATE TABLE和INSERT之间添加空行
                sql_parts.append(f"-- 表数据: {table_name} (共 {len(data)} 条记录)")
                insert_statements = self.generate_insert_statements(table_name, data, column_names)
                sql_parts.extend(insert_statements)
            else:
                sql_parts.append("")  # 即使无数据也添加空行
                sql_parts.append(f"-- 表数据: {table_name} (无数据)")
        except Error as e:
            logger.warning(f"导出表 {table_name} 的数据时出错: {e}")
            sql_parts.append("")  # 即使出错也添加空行
            sql_parts.append(f"-- 表数据: {table_name} (导出失败: {e})")
        
        # 确保最后有空行分隔（表之间）
        sql_parts.append("")
        
        return '\n'.join(sql_parts)
    
    def export_all_tables(self, output_file: Optional[str] = None) -> str:
        """
        导出所有表的SQL语句
        
        Args:
            output_file: 输出文件路径（可选）
            
        Returns:
            生成的SQL文件路径
        """
        if not self.connection or not self.connection.is_connected():
            self.connect()
        
        try:
            # 获取所有表
            tables = self.get_tables()
            
            if not tables:
                logger.warning("数据库中没有找到任何表")
                return ""
            
            # 生成SQL内容
            sql_content = []
            sql_content.append("-- MySQL数据库导出SQL文件")
            sql_content.append(f"-- 数据库: {self.config['database']}")
            sql_content.append(f"-- 源MySQL版本: {self.source_version or '未知'}")
            if self.target_version:
                sql_content.append(f"-- 目标MySQL版本: {self.target_version} (兼容性处理)")
            sql_content.append(f"-- 导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            sql_content.append(f"-- 表数量: {len(tables)}")
            sql_content.append("")
            
            # 设置SQL模式以确保兼容性
            sql_content.append("-- 设置SQL模式以确保兼容性")
            if self.target_version == '5.7':
                # MySQL 5.7 兼容的SQL模式
                sql_content.append("SET sql_mode = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_AUTO_CREATE_USER,NO_ENGINE_SUBSTITUTION';")
            elif self.target_version == '8.0':
                # MySQL 8.0 兼容的SQL模式（向后兼容）
                # 注意：MySQL 8.0 移除了 NO_AUTO_CREATE_USER
                sql_content.append("SET sql_mode = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';")
            else:
                # 默认：使用兼容性最好的设置
                sql_content.append("SET sql_mode = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';")
            
            sql_content.append("SET NAMES utf8mb4;")
            sql_content.append("SET FOREIGN_KEY_CHECKS = 0;")
            sql_content.append("")
            
            # 导出每个表
            for i, table in enumerate(tables, 1):
                logger.info(f"正在导出表 [{i}/{len(tables)}]: {table}")
                table_sql = self.export_table(table)
                sql_content.append(table_sql)
                sql_content.append("")  # 表之间添加空行
            
            sql_content.append("SET FOREIGN_KEY_CHECKS = 1;")
            
            # 生成完整SQL
            full_sql = '\n'.join(sql_content)
            
            # 保存到文件
            if output_file is None:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                output_file = f"export_{self.config['database']}_{timestamp}.sql"
            
            output_path = Path(output_file)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(full_sql)
            
            logger.info(f"SQL文件已保存到: {output_path.absolute()}")
            logger.info(f"文件大小: {output_path.stat().st_size / 1024 / 1024:.2f} MB")
            
            return str(output_path.absolute())
            
        finally:
            self.close()


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='导出MySQL数据库所有表为SQL文件')
    parser.add_argument('--host', type=str, help='数据库主机地址')
    parser.add_argument('--port', type=int, help='数据库端口')
    parser.add_argument('--database', type=str, help='数据库名称')
    parser.add_argument('--user', type=str, help='用户名')
    parser.add_argument('--password', type=str, help='密码')
    parser.add_argument('--output', type=str, help='输出文件路径')
    parser.add_argument('--target-version', type=str, choices=['5.7', '8.0'], 
                       help='目标MySQL版本 (5.7 或 8.0)，用于兼容性处理。默认：自动检测并生成兼容SQL')
    
    args = parser.parse_args()
    
    # 创建导出器
    exporter = MySQLExporter(
        host=args.host,
        port=args.port,
        database=args.database,
        user=args.user,
        password=args.password,
        target_version=args.target_version
    )
    
    try:
        # 执行导出
        output_file = exporter.export_all_tables(output_file=args.output)
        if output_file:
            print(f"\n✓ 导出成功！")
            print(f"文件路径: {output_file}")
        else:
            print("\n✗ 导出失败或数据库为空")
    except Exception as e:
        logger.error(f"导出过程中出错: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()

