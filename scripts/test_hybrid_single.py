"""
混合查询引擎单条查询测试脚本
便于调试和分析单个问题的查询过程
"""
import time
from pathlib import Path
from dotenv import load_dotenv
from loguru import logger

# 加载环境变量 - 明确指定项目根目录的 .env 文件路径
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(dotenv_path=env_path)

# 导入模块
from ai_yinji.models.model_loader import get_model_loaders
from ai_yinji.core.hybrid_query_engine import HybridQueryEngine
from ai_yinji.core.sentence_splitter import split_sentences


def test_single_query(question: str):
    """
    测试单个查询
    
    Args:
        question: 要查询的问题
    """
    test_start_time = time.time()
    logger.info("="*40)
    logger.info("混合查询引擎测试")
    logger.info("="*40)
    
    # 初始化模型
    logger.info("\n[1/3] 初始化模型...")
    init_start_time = time.time()
    model_loaders = get_model_loaders()
    init_time = time.time() - init_start_time
    logger.info(f"✓ 模型初始化完成，耗时: {init_time:.2f} 秒")
    
    # 创建混合查询引擎
    logger.info("\n[2/3] 创建混合查询引擎...")
    engine_start_time = time.time()
    engine = HybridQueryEngine(
        similarity_threshold=0.72,      # 相似度阈值
        quality_check_threshold=0.75,    # 质量检查阈值
        enable_fallback=True,           # 启用MySQL回退
        similarity_top_k=10             # 检索文档数量
    )
    engine_time = time.time() - engine_start_time
    logger.info(f"✓ 引擎创建完成，耗时: {engine_time:.2f} 秒")
    
    # 执行查询
    logger.info("\n[3/3] 执行查询...")
    logger.info(f"问题: {question}")
    logger.info("-"*40)
    
    try:
        query_start_time = time.time()
        last_result=''
        sentences = split_sentences(question)
        logger.info(f"拆分后的句子: {sentences}")
        for idx, sentence in enumerate(sentences, 1):
            logger.info(f"\n{'='*80}")
            logger.info(f"查询第 {idx}/{len(sentences)} 个拆分后的句子: {sentence}")
            logger.info("-"*80)
            
            try:
                sentence_start_time = time.time()
                result = engine.query(sentence)
                sentence_time = time.time() - sentence_start_time
                
                # 显示结果
                logger.info("="*80)
                logger.info(f"第 {idx} 个句子的查询结果")
                logger.info("="*80)
                logger.info(f"\n📝 当前查询的句子: {sentence}")
                logger.info(f"\n✅ 数据来源: {result['source']}")
                logger.info(f"\n💬 答案:")
                logger.info(result['answer'])
                last_result += result['answer']
                
                # 显示元数据
                metadata = result.get('metadata', {})
                logger.info(f"\n📊 元数据:")
                logger.info(f"   最高相似度分数: {metadata.get('max_similarity_score', 'N/A')}")
                logger.info(f"   平均相似度分数: {metadata.get('avg_similarity_score', 'N/A')}")
                logger.info(f"   是否触发回退: {metadata.get('fallback_triggered', 'N/A')}")
                
                if metadata.get('fallback_triggered'):
                    logger.info(f"   回退原因: {metadata.get('fallback_reason', 'N/A')}")
                
                logger.info(f"   检索到的文档数: {metadata.get('num_sources', 'N/A')}")
                
                # 显示相似度分数分布
                if 'scores' in metadata and metadata['scores']:
                    scores = metadata['scores']
                    logger.info(f"   相似度分数分布: {[f'{s:.3f}' for s in scores]}")
                
                logger.info(f"\n⏱️  第 {idx} 个句子查询耗时: {sentence_time:.2f} 秒")
                
            except Exception as e:
                logger.error(f"第 {idx} 个句子查询失败: {e}")
                logger.error(f"失败的句子: {sentence}")
                import traceback
                traceback.print_exc()
                # 继续处理下一个句子，不中断整个流程
                continue

        query_time = time.time() - query_start_time
        
        logger.info(f"\n{'='*80}")
        logger.info(f"最终合并答案: {last_result}")
        logger.info(f"{'='*80}")
        # 显示执行耗时
        total_time = time.time() - test_start_time
        logger.info(f"\n⏱️  执行耗时:")
        logger.info(f"   模型初始化: {init_time:.2f} 秒")
        logger.info(f"   引擎创建: {engine_time:.2f} 秒")
        logger.info(f"   查询执行: {query_time:.2f} 秒")
        logger.info(f"   总耗时: {total_time:.2f} 秒")
        
        logger.info("="*40)
        
        # 返回最后一个结果（如果需要返回所有结果，可以返回 last_result）
        return {'answer': last_result, 'source': 'hybrid'}
         
        
    except Exception as e:
        total_time = time.time() - test_start_time
        logger.error(f"查询失败（耗时: {total_time:.2f} 秒）: {e}")
        import traceback
        traceback.print_exc()
        return None


def main():
    """主函数"""
    main_start_time = time.time()
    
    # 可以在这里直接修改测试问题
    test_questions = [
        #  "2025年3月22日开停车企业数量？"
       # "企业126的企业简称是什么？",
       # "名称为[企业126]对应的企业简称是什么？",
       # "涉及裂解（裂化）工艺的企业数量？",
       # "涉及聚合工艺的企业数量？",
        # "企业信息表中有多少条记录？",
        #"全市共有危化品存储类型企业多少家？"
        #  "2023年4月23日-2023年5月26日期间实施的动火作业中，风险辨识包括火灾的有多少个？"
        #"查询全市涉及氯化工艺的企业名单。"
       # "查询全市涉及重氮化工艺的企业名单。" 
        #"江苏金陵特种涂料有限公司有多少职工？" # 0
        # "查询2025年8月1日结束动火作业实施的企业名称。说明动火作业分为哪几个级别？"
        # "给出全市风险等级为一般风险的企业数量"
       # "统计在2025年7月1日-2025年7月15日期间有多少条二级吊装作业记录"
        # "统计在2025年7月1日-2025年7月15日期间有多少条吊装作业记录"
        # "涉及重氮化工艺的企业数量？"
        #"查询2025年7月2日结束受限空间作业实施的企业名称"
        # "2023年5月23日-2023年5月26日期间实施的动火作业中，动火方式包含砂轮切割机的动火作业有多少个？"
        #"查询进行受限空间作业时，涉及临时用电作业的企业名称。说明监护人在特殊作业中的职责是什么？"
         "有哪些企业涉及管道介质为甲苯的盲板抽堵作业？"
    ]
    
    # 测试所有问题
    logger.info(f"开始测试，共 {len(test_questions)} 个问题\n")
    for idx, question in enumerate(test_questions, 1):
        #logger.info(f"\n{'='*80}")
        logger.info(f"问题 {idx}/{len(test_questions)}")
        #logger.info(f"{'='*80}")
        result = test_single_query(question)
        logger.info(f"查询结果: {result}")
        #logger.info("\n")
    
    main_execution_time = time.time() - main_start_time
    #logger.info(f"="*40)
    logger.info(f"所有测试完成，总耗时: {main_execution_time:.2f} 秒 (约 {main_execution_time/60:.2f} 分钟)")
    # logger.info(f"{'='*40}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        logger.error(f"程序执行失败: {e}", exc_info=True)

