"""
测试SQL模糊查询回退功能
验证当精确查询无结果时，是否能自动切换到模糊查询
"""
from dotenv import load_dotenv
from loguru import logger

# 加载环境变量
load_dotenv()

# 导入模块
from ai_yinji.models.model_loader import get_model_loaders
from ai_yinji.core.sql_query_engine import (
    query_from_mysql,
    check_query_results,
    build_fuzzy_query_prompt_enhancement
)
from ai_yinji.core.hybrid_query_engine import HybridQueryEngine

# loguru 已默认配置，可以直接使用 logger.info(), logger.error() 等方法


def test_fuzzy_query_basic():
    """测试基础模糊查询功能"""
    
    logger.info("\n" + "="*80)
    logger.info("测试：基础模糊查询功能")
    logger.info("="*80)
    
    # 初始化模型
    logger.info("\n初始化模型...")
    model_loaders = get_model_loaders()
    logger.info("✓ 模型初始化完成")
    
    # 测试查询列表
    test_cases = [
        {
            'question': '江苏某某化工有限公司的企业信息',
            'description': '精确查询（应能找到结果）'
        },
        {
            'question': '化工企业数量',
            'description': '统计查询（应有结果）'
        }
    ]
    
    for i, test_case in enumerate(test_cases, 1):
        logger.info(f"\n{'='*80}")
        logger.info(f"测试 {i}/{len(test_cases)}: {test_case['description']}")
        logger.info(f"问题: {test_case['question']}")
        logger.info('='*80)
        
        try:
            result = query_from_mysql(
                test_case['question'],
                enable_fuzzy_fallback=True,
                min_results_threshold=1
            )
            
            logger.info(f"\n查询方式: {result['query_type']}")
            logger.info(f"是否触发模糊查询回退: {result['fallback_triggered']}")
            logger.info(f"\n答案:")
            logger.info(result['answer'])
            
            if result.get('exact_result'):
                logger.info(f"\n精确查询结果（保留）:")
                logger.info(result['exact_result'])
            
        except Exception as e:
            logger.error(f"查询失败: {e}")
            import traceback
            traceback.print_exc()


def test_check_results_function():
    """测试结果检测函数"""
    
    logger.info("\n" + "="*80)
    logger.info("测试：结果检测函数")
    logger.info("="*80)
    
    # 初始化模型
    logger.info("\n初始化模型...")
    model_loaders = get_model_loaders()
    logger.info("✓ 模型初始化完成")
    
    # 创建查询引擎
    from ai_yinji.core.sql_query_engine import create_sql_query_engine
    
    logger.info("\n创建查询引擎...")
    query_engine = create_sql_query_engine()
    logger.info("✓ 引擎创建成功")
    
    # 测试查询（应该能返回结果）
    question = "企业总数"
    logger.info(f"\n测试查询: {question}")
    
    try:
        response = query_engine.query(question)
        logger.info(f"\n查询结果:")
        logger.info(str(response))
        
        # 检测结果
        need_fallback = check_query_results(response)
        logger.info(f"\n是否需要模糊查询回退: {need_fallback}")
        
    except Exception as e:
        logger.error(f"测试失败: {e}")
        import traceback
        traceback.print_exc()


def test_prompt_enhancement():
    """测试Prompt增强功能"""
    
    logger.info("\n" + "="*80)
    logger.info("测试：Prompt增强")
    logger.info("="*80)
    
    fuzzy_prompt = build_fuzzy_query_prompt_enhancement()
    
    logger.info("\n生成的模糊查询Prompt增强内容:")
    logger.info(fuzzy_prompt)


def test_hybrid_engine_with_fuzzy():
    """测试混合查询引擎中的模糊查询"""
    
    logger.info("\n" + "="*80)
    logger.info("测试：混合查询引擎 + 模糊查询")
    logger.info("="*80)
    
    # 初始化模型
    logger.info("\n初始化模型...")
    model_loaders = get_model_loaders()
    logger.info("✓ 模型初始化完成")
    
    # 创建混合查询引擎
    logger.info("\n创建混合查询引擎...")
    engine = HybridQueryEngine(
        similarity_threshold=0.66,
        quality_check_threshold=0.7,
        enable_fallback=True,
        similarity_top_k=10
    )
    logger.info("✓ 引擎创建成功")
    
    # 测试问题
    question = "化工企业有多少家？"
    
    logger.info(f"\n查询问题: {question}")
    logger.info("-"*80)
    
    try:
        result = engine.query(question)
        
        logger.info(f"\n数据来源: {result['source']}")
        logger.info(f"\n答案:")
        logger.info(result['answer'])
        
        # 显示元数据
        metadata = result.get('metadata', {})
        if result['source'] == 'mysql':
            logger.info(f"\nSQL查询类型: {metadata.get('sql_query_type', 'N/A')}")
            logger.info(f"是否使用模糊查询回退: {metadata.get('fuzzy_fallback', 'N/A')}")
        
    except Exception as e:
        logger.error(f"查询失败: {e}")
        import traceback
        traceback.print_exc()


def main():
    """主函数"""
    
    logger.info("\n" + "="*80)
    logger.info("SQL模糊查询回退功能测试")
    logger.info("="*80)
    
    try:
        # 测试1：Prompt增强
        test_prompt_enhancement()
        
        # 测试2：基础模糊查询功能
        test_fuzzy_query_basic()
        
        # 测试3：结果检测函数
        # test_check_results_function()
        
        # 测试4：混合查询引擎集成
        test_hybrid_engine_with_fuzzy()
        
        logger.info("\n" + "="*80)
        logger.info("所有测试完成")
        logger.info("="*80)
        
    except Exception as e:
        logger.error(f"测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

