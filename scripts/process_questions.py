"""
批量处理问题并生成答案（使用混合查询引擎）
"""
import os
import time
from datetime import datetime
from dotenv import load_dotenv
from loguru import logger

# 加载环境变量
load_dotenv()

# 导入模块
from ai_yinji.models.model_loader import get_model_loaders
from ai_yinji.core.hybrid_query_engine import HybridQueryEngine
from ai_yinji.utils.config import Config
from ai_yinji.services.batch_query_services import process_from_hybrid

def process_questions():
    """使用混合查询引擎处理问题列表并生成答案"""
    start_time = time.time()
    
    # 初始化模型
    logger.info("正在初始化模型...")
    get_model_loaders()  # 初始化模型加载器（单例模式，需要调用以触发初始化）
    
    # 创建混合查询引擎
    logger.info("正在创建混合查询引擎...")
    hybrid_engine = HybridQueryEngine(
        similarity_threshold=0.66,      # 相似度阈值
        quality_check_threshold=0.75,   # 质量检查阈值
        enable_fallback=True,          # 启用MySQL回退
        similarity_top_k=10,           # 检索文档数量
        response_mode="tree_summarize" # 响应模式
    )
    
    # 从环境变量读取速率控制参数（避免速率限制）
    delay_seconds = float(os.getenv("BATCH_DELAY_SECONDS", "10.0"))  # 默认10秒延时
    max_retries = int(os.getenv("BATCH_MAX_RETRIES", "3"))  # 默认最多3次重试
    retry_delay = float(os.getenv("BATCH_RETRY_DELAY", "10.0"))  # 默认10秒重试延时
    
    logger.info(f"速率控制参数: 延时={delay_seconds}秒, 最大重试={max_retries}次, 重试延时={retry_delay}秒")
    
    # 生成输出文件名（使用当前日期时间）
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    output_filename = f"answer-hybrid-{timestamp}.csv"
    output_file = Config.OUTPUT_DIR / output_filename
    
    # 批量处理问题
    logger.info("开始批量处理问题...")
    logger.info(f"输出文件: {output_file}")
    batch_start_time = time.time()
    process_from_hybrid(
        hybrid_engine,
        str(Config.QUESTION_FILE),
        str(output_file),
        delay_seconds=delay_seconds,
        max_retries=max_retries,
        retry_delay=retry_delay
    )
    batch_execution_time = time.time() - batch_start_time
    
    # 计算总耗时
    total_execution_time = time.time() - start_time
    logger.info(f"批量处理完成，批量处理耗时: {batch_execution_time:.2f} 秒")
    logger.info(f"程序总耗时: {total_execution_time:.2f} 秒 (约 {total_execution_time/60:.2f} 分钟)")


if __name__ == "__main__":
    main_start_time = time.time()
    try:
        process_questions()
        main_execution_time = time.time() - main_start_time
        logger.info(f"程序执行完成，总耗时: {main_execution_time:.2f} 秒 (约 {main_execution_time/60:.2f} 分钟)")
    except Exception as e:
        main_execution_time = time.time() - main_start_time
        logger.error(f"程序执行失败（耗时: {main_execution_time:.2f} 秒）: {e}", exc_info=True)

