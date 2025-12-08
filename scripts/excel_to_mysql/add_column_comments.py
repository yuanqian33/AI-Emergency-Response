"""
根据文档为MySQL表的字段添加注释（COMMENT）
"""
from pathlib import Path
from dotenv import load_dotenv
import os
from docx import Document
import re
from loguru import logger

# 加载环境变量
load_dotenv()

# 导入MySQL模块
from ai_yinji import MySQLDatabase

# loguru 已默认配置，可以直接使用 logger.info(), logger.error() 等方法


# 表格索引到表名的映射（按顺序）
TABLE_INDEX_TO_NAME = [
    "base_t_enterprise_draft",
    "base_t_warehouse_draft",
    "enterprise_promise",
    "t_dhzy",
    "t_dlzy",
    "t_dtzy",
    "t_dzzy",
    "t_gczy",
    "t_lsydzy",
    "t_mbcdzy",
    "t_sxkjzy",
    "v_sds",
    "v_process",
    "v_work_warning",
    "v_work",
    "base_device_draft",
    "sys_trouble",
]


def parse_field_structure_from_doc():
    """
    从文档中解析字段结构
    
    Returns:
        dict: {table_name: {field_name: description}}
    """
    fields_info = {}
    
    try:
        doc_path = Path("data/excel_files/数据库危化数据表结构.docx")
        if not doc_path.exists():
            logger.error(f"文件不存在: {doc_path}")
            return fields_info
        
        doc = Document(doc_path)
        logger.info(f"读取文档: {doc_path}")
        logger.info(f"文档包含 {len(doc.tables)} 个表格")
        
        # 处理每个表格
        for i, table in enumerate(doc.tables):
            if i >= len(TABLE_INDEX_TO_NAME):
                logger.warning(f"表格 {i+1} 超出预期")
                continue
            
            table_name = TABLE_INDEX_TO_NAME[i]
            rows = table.rows
            
            if len(rows) < 2:
                continue
            
            logger.debug(f"\n处理表格 {i+1}: {table_name}")
            
            # 解析字段信息
            # 第一行可能是标题或表头，从第二行开始读取
            field_dict = {}
            
            # 查找真正的字段数据起始行
            data_start_row = 1
            if len(rows) > 1:
                first_data_row = [cell.text.strip() for cell in rows[1].cells]
                # 如果第二行是表头（包含"列名"、"字段名"、"id"等关键词）
                if len(first_data_row) > 0 and first_data_row[0].lower() in ['列名', '字段名', 'id']:
                    data_start_row = 2
            
            # 从数据行开始读取
            for row_idx, row in enumerate(rows[data_start_row:], start=data_start_row+1):
                cells = [cell.text.strip() for cell in row.cells]
                
                if len(cells) >= 2:
                    field_name = cells[0]
                    field_desc = cells[1] if len(cells) > 1 else ''
                    
                    # 跳过空行或非字段行
                    if not field_name or field_name.lower() in ['列名', '字段名', 'id']:
                        continue
                    
                    # 跳过包含中文括号的标题行（如"base_t_enterprise_draft"）
                    if '（' in field_name or '(' in field_name:
                        continue
                    
                    if field_name and field_name not in field_dict:
                        # 清理描述文本
                        field_desc = re.sub(r'\s+', ' ', field_desc).strip()
                        # 移除末尾的逗号和多余字符
                        field_desc = re.sub(r'[,，\']+$', '', field_desc).strip()
                        field_dict[field_name] = field_desc
            
            if field_dict:
                fields_info[table_name] = field_dict
                logger.info(f"  提取到 {len(field_dict)} 个字段")
        
        logger.info(f"\n成功解析 {len(fields_info)} 个表的字段信息")
        
        # 打印每个表的字段数量
        for table_name, fields in fields_info.items():
            logger.info(f"  {table_name}: {len(fields)} 个字段")
        
    except Exception as e:
        logger.error(f"解析文档失败: {e}")
        import traceback
        logger.error(traceback.format_exc())
    
    return fields_info


def add_column_comments():
    """为表的字段添加注释"""
    try:
        # 创建数据库连接
        host = os.getenv('MYSQL_HOST', 'localhost')
        port = int(os.getenv('MYSQL_PORT', '3306'))
        database = os.getenv('MYSQL_DATABASE', 'ai_yingji')
        user = os.getenv('MYSQL_USER', 'root')
        password = os.getenv('MYSQL_PASSWORD', '')
        
        db = MySQLDatabase(
            host=host,
            port=port,
            database=database,
            user=user,
            password=password
        )
        
        logger.info("=" * 70)
        logger.info("为MySQL表的字段添加注释")
        logger.info("=" * 70)
        
        # 解析字段结构
        fields_info = parse_field_structure_from_doc()
        
        if not fields_info:
            logger.error("未能解析到字段信息")
            return
        
        # 获取数据库中的所有表
        existing_tables = db.get_tables()
        logger.info(f"\n数据库中共有 {len(existing_tables)} 个表")
        
        # 为每个表的字段添加注释
        total_fields = 0
        success_fields = 0
        
        for table_name in existing_tables:
            try:
                if table_name not in fields_info:
                    logger.debug(f"跳过表 {table_name}（无字段信息）")
                    continue
                
                logger.info(f"\n处理表: {table_name}")
                fields = fields_info[table_name]
                
                # 获取表的字段列表
                schema = db.get_table_schema(table_name)
                
                field_count = 0
                for field_info in schema:
                    field_name = field_info.get('Field')
                    if not field_name:
                        continue
                    
                    # 查找字段描述
                    field_desc = fields.get(field_name, '')
                    
                    if field_desc:
                        try:
                            # 获取字段的完整信息
                            field_type = field_info.get('Type', '')
                            null_info = 'NULL' if field_info.get('Null') == 'YES' else 'NOT NULL'
                            default_info = ''
                            if field_info.get('Default') is not None:
                                default_val = field_info.get('Default')
                                default_info = f"DEFAULT '{default_val}'"
                            elif field_info.get('Null') == 'YES':
                                default_info = 'DEFAULT NULL'
                            
                            # 清理描述文本
                            field_desc = field_desc.replace("'", "\\'").replace('\n', ' ').replace('\r', ' ')
                            field_desc = re.sub(r'\s+', ' ', field_desc).strip()
                            field_desc = field_desc.replace('\\\'', "\\'")
                            
                            # 构建ALTER语句
                            parts = [
                                f"ALTER TABLE `{table_name}`",
                                f"MODIFY COLUMN `{field_name}`",
                                field_type,
                                null_info
                            ]
                            if default_info:
                                parts.append(default_info)
                            parts.append(f"COMMENT '{field_desc}'")
                            
                            sql = ' '.join(parts) + ';'
                            
                            # 执行
                            db.execute_update(sql)
                            field_count += 1
                            success_fields += 1
                            total_fields += 1
                            
                        except Exception as e:
                            logger.warning(f"  ✗ 字段 {field_name} 添加注释失败: {e}")
                            total_fields += 1
                    else:
                        logger.debug(f"  跳过字段 {field_name}（无描述）")
                        total_fields += 1
                
                logger.info(f"  ✓ 成功为 {field_count} 个字段添加注释")
                        
            except Exception as e:
                logger.error(f"处理表 {table_name} 失败: {e}")
        
        logger.info("\n" + "=" * 70)
        logger.info(f"完成！成功为 {success_fields}/{total_fields} 个字段添加注释")
        logger.info("=" * 70)
        
    except Exception as e:
        logger.error(f"添加字段注释时出错: {e}")
        import traceback
        logger.error(traceback.format_exc())


if __name__ == "__main__":
    add_column_comments()