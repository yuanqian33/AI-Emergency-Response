"""
测试SQL查询规则功能
验证企业编码关联、状态过滤和特殊作业时间范围规则是否正确应用
"""
from dotenv import load_dotenv
from loguru import logger

# 加载环境变量
load_dotenv()

# 导入模块
from ai_yinji.models.model_loader import get_model_loaders
from ai_yinji.core.sql_query_engine import (
    create_sql_query_engine,
    get_all_tables
)

# loguru 已默认配置，可以直接使用 logger.info(), logger.error() 等方法


def test_query_rules():
    """测试SQL查询规则功能"""
    
    logger.info("\n" + "="*80)
    logger.info("SQL查询规则测试")
    logger.info("="*80)
    
    # 1. 初始化模型
    logger.info("\n[1/5] 初始化模型...")
    model_loaders = get_model_loaders()
    logger.info("✓ 模型初始化完成")
    
    # 2. 获取所有表
    logger.info("\n[2/5] 获取数据库表列表...")
    try:
        all_tables = get_all_tables()
        logger.info(f"✓ 发现 {len(all_tables)} 张表")
        
        # 显示部分表名
        logger.info(f"表名示例: {', '.join(all_tables[:8])}")
    except Exception as e:
        logger.error(f"获取表列表失败: {e}")
        return
    
    # 3. 创建启用了规则的SQL查询引擎
    logger.info("\n[3/5] 创建SQL查询引擎（启用查询规则）...")
    try:
        query_engine = create_sql_query_engine(
            enable_query_rules=True  # 启用规则
        )
        logger.info("✓ SQL查询引擎创建成功（规则已启用）")
    except Exception as e:
        logger.error(f"创建查询引擎失败: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # 4. 测试查询
    logger.info("\n[4/5] 执行测试查询...")
    
    test_questions = [
        {
            'question': '企业基本信息表中有多少家企业？',
            'description': '基础统计查询'
        },
        {
            'question': '查询所有的企业名称',
            'description': '简单数据查询'
        }
    ]
    
    for i, test_case in enumerate(test_questions, 1):
        logger.info(f"\n{'='*80}")
        logger.info(f"测试 {i}/{len(test_questions)}: {test_case['description']}")
        logger.info(f"问题: {test_case['question']}")
        logger.info('='*80)
        
        try:
            # 执行查询
            response = query_engine.query(test_case['question'])
            
            # 显示结果
            logger.info(f"\n答案:")
            logger.info(str(response))
            
            # 尝试获取生成的SQL
            if hasattr(response, 'metadata'):
                metadata = response.metadata
                if 'sql_query' in metadata:
                    logger.info(f"\n生成的SQL:")
                    logger.info(metadata['sql_query'])
            
            logger.info("✓ 查询成功")
            
        except Exception as e:
            logger.error(f"✗ 查询失败: {e}")
            import traceback
            traceback.print_exc()
    
    # 5. 测试规则构建
    logger.info("\n[5/5] 验证规则构建...")
    try:
        from ai_yinji.core.sql_query_engine import build_sql_generation_rules
        
        # 获取引擎
        from ai_yinji.utils.config import Config
        from sqlalchemy import create_engine, inspect
        
        db_url = f"mysql+mysqlconnector://{Config.MYSQL_USER}:{Config.MYSQL_PASSWORD}@{Config.MYSQL_HOST}:{Config.MYSQL_PORT}/{Config.MYSQL_DATABASE}"
        engine = create_engine(db_url)
        
        # 选择部分表进行测试
        inspector = inspect(engine)
        test_tables = inspector.get_table_names()[:10]
        
        logger.info(f"构建规则（测试表: {len(test_tables)} 张）...")
        rules = build_sql_generation_rules(engine, test_tables)
        
        if rules:
            logger.info("\n✓ 生成的规则文本:")
            logger.info(rules)
        else:
            logger.info("（未生成规则，可能表中不包含需要应用规则的字段）")
        
    except Exception as e:
        logger.error(f"验证规则构建失败: {e}")
        import traceback
        traceback.print_exc()
    
    logger.info("\n" + "="*80)
    logger.info("测试完成")
    logger.info("="*80)


if __name__ == "__main__":
    test_query_rules()

