"""
示例：使用 LlamaIndex 自然语言转 SQL 查询 MySQL 数据库
"""
from dotenv import load_dotenv
from loguru import logger

# 加载环境变量
load_dotenv()

# 导入模块
from ai_yinji.models.model_loader import get_model_loaders
from ai_yinji.core.sql_query_engine import (
    create_sql_query_engine,
    query_mysql_with_nl,
    get_all_tables
)

# loguru 已默认配置，可以直接使用 logger.info(), logger.error() 等方法


def main():
    """主函数：演示 MySQL Text-to-SQL 查询"""
    
    # 1. 初始化模型
    logger.info("初始化模型...")
    model_loaders = get_model_loaders()
    
    # 2. 获取数据库中的所有表
    logger.info("\n正在获取数据库表列表...")
    try:
        all_tables = get_all_tables()
        logger.info(f"数据库中共有 {len(all_tables)} 张表:")
        for i, table in enumerate(all_tables, 1):
            logger.info(f"  {i}. {table}")
    except Exception as e:
        logger.error(f"获取表列表失败: {e}")
        return
    
    # 3. 创建 SQL 查询引擎
    logger.info("\n创建 SQL 查询引擎...")
    try:
        # 可以指定要查询的表，如果不指定则查询所有表
        # tables = ["base_t_enterprise_draft", "t_dhzy"]
        query_engine = create_sql_query_engine(tables=None)  # 使用所有表
    except Exception as e:
        logger.error(f"创建查询引擎失败: {e}")
        return
    
    # 4. 执行示例查询
    logger.info("\n" + "="*80)
    logger.info("开始执行自然语言查询")
    logger.info("="*80)
    
    questions = [
        "2025年3月22日开停车企业数量？"
    ]
    
    for i, question in enumerate(questions, 1):
        logger.info(f"\n[问题 {i}/{len(questions)}] {question}")
        logger.info("-" * 80)
        
        try:
            # 执行查询
            result = query_mysql_with_nl(question)
            
            # 显示结果
            logger.info(f"\n答案:")
            logger.info(result['answer'])
            
        except Exception as e:
            logger.error(f"查询失败: {e}")
            import traceback
            traceback.print_exc()
    
    logger.info("\n" + "="*80)
    logger.info("查询完成")
    logger.info("="*80)


if __name__ == "__main__":
    main()

