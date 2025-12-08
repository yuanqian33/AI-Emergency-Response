"""
根据文档为MySQL表添加注释（COMMENT）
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


# 表名映射（中文名 -> 英文表名）
TABLE_NAME_MAPPING = {
    "企业基本信息表": "base_t_enterprise_draft",
    "仓库基本信息表": "base_t_warehouse_draft",
    "企业安全生产责任承诺表": "enterprise_promise",
    "动火作业表": "t_dhzy",
    "断路作业表": "t_dlzy",
    "动土作业表": "t_dtzy",
    "吊装作业表": "t_dzzy",
    "高处作业表": "t_gczy",
    "临时用电表": "t_lsydzy",
    "盲板抽堵作业表": "t_mbcdzy",
    "受限空间表": "t_sxkjzy",
    "危险品企业关联表": "v_sds",
    "高危工艺(重点监管工艺)企业关联表": "v_process",
    "特殊作业超期报警表": "v_work_warning",
    "特殊作业综合表": "v_work",
    "生产装置表": "base_device_draft",
    "企业隐患治理表": "sys_trouble",
}


def parse_table_descriptions(doc_path):
    """
    解析表描述信息
    
    Returns:
        dict: {table_name: description}
    """
    tables = {}
    
    try:
        doc = Document(doc_path)
        lines = [p.text for p in doc.paragraphs if p.text.strip()]
        
        # 解析表名和描述
        # 格式: 表名\n描述
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            
            # 检查是否是表名行（包含"表"）
            if '表' in line and i + 1 < len(lines):
                next_line = lines[i + 1].strip()
                # 如果下一行是描述（比较长）
                if len(next_line) > 15:
                    cn_table_name = line.strip()
                    description = next_line
                    
                    # 映射到英文表名
                    if cn_table_name in TABLE_NAME_MAPPING:
                        en_table_name = TABLE_NAME_MAPPING[cn_table_name]
                        tables[en_table_name] = description
                        logger.debug(f"映射: {cn_table_name} -> {en_table_name}")
            
            i += 1
        
    except Exception as e:
        logger.error(f"解析文档失败: {e}")
    
    return tables


def add_table_comments_from_docs():
    """从文档读取信息并为表添加注释"""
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
        logger.info("读取文档并为表添加注释")
        logger.info("=" * 70)
        
        # 读取文档
        doc_path = Path("data/excel_files/数据表介绍.docx")
        if not doc_path.exists():
            logger.error(f"文件不存在: {doc_path}")
            return
        
        # 解析表描述
        logger.info(f"\n正在读取: {doc_path}")
        tables_info = parse_table_descriptions(doc_path)
        logger.info(f"解析到 {len(tables_info)} 个表的描述信息")
        
        # 打印解析结果
        for table_name, desc in tables_info.items():
            logger.info(f"  {table_name}: {desc[:50]}...")
        
        # 获取数据库中的所有表
        existing_tables = db.get_tables()
        logger.info(f"\n数据库中共有 {len(existing_tables)} 个表")
        
        # 为每个表添加注释
        success_count = 0
        for table_name in existing_tables:
            try:
                if table_name in tables_info:
                    table_desc = tables_info[table_name]
                    
                    # 清理描述文本（移除可能的特殊字符）
                    table_desc = table_desc.replace("'", "\\'").replace("\n", " ")
                    
                    logger.info(f"\n处理表: {table_name}")
                    
                    # 添加表注释
                    try:
                        sql = f"ALTER TABLE `{table_name}` COMMENT = '{table_desc}';"
                        db.execute_update(sql)
                        logger.info(f"  ✓ 成功添加表注释: {table_desc[:50]}...")
                        success_count += 1
                    except Exception as e:
                        logger.error(f"  ✗ 添加表注释失败: {e}")
                else:
                    logger.debug(f"跳过表 {table_name}（文档中无信息）")
                    
            except Exception as e:
                logger.error(f"处理表 {table_name} 失败: {e}")
        
        logger.info("\n" + "=" * 70)
        logger.info(f"完成！成功为 {success_count} 个表添加注释")
        logger.info("=" * 70)
        
    except Exception as e:
        logger.error(f"添加表注释时出错: {e}")
        import traceback
        logger.error(traceback.format_exc())


if __name__ == "__main__":
    add_table_comments_from_docs()