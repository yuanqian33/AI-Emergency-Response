from loguru import logger
from pathlib import Path
import csv
import io
import time
from typing import List, Tuple, Dict, Any
from ai_yinji.core.query_engine import process_single_question
from ai_yinji.core.hybrid_query_engine import HybridQueryEngine
from ai_yinji.core.sentence_splitter import split_sentences

def read_questions_from_csv(
    question_file: str,
    skip_header: bool = True
) -> List[Tuple[str, str]]:
    """
    从CSV文件读取问题列表
    
    Args:
        question_file: CSV文件路径
        skip_header: 是否跳过表头
        
    Returns:
        问题列表，格式为 [(ID, question), ...]
    """
    question_path = Path(question_file)
    if not question_path.exists():
        logger.error(f"问题文件不存在: {question_path}")
        return []
    
    logger.info(f"正在读取问题文件: {question_path}")
    
    # 尝试不同的编码方式读取文件
    encodings = ['utf-8', 'gbk', 'gb2312', 'utf-8-sig']
    file_content = None
    
    for encoding in encodings:
        try:
            with open(question_path, "r", encoding=encoding) as f:
                file_content = f.read()
            logger.info(f"成功使用 {encoding} 编码读取文件")
            break
        except UnicodeDecodeError:
            continue
    
    if file_content is None:
        logger.error("无法读取问题文件，尝试了多种编码方式")
        return []
    
    # 解析CSV内容
    questions = []
    reader = csv.reader(io.StringIO(file_content))
    if skip_header:
        next(reader, None)  # 跳过表头
    
    for row in reader:
        # 跳过空行或列数不足的行（至少需要ID和问题两列）
        if len(row) >= 2 and row[0].strip() and row[1].strip():
            questions.append((row[0].strip(), row[1].strip()))
    
    logger.info(f"共读取 {len(questions)} 个问题")
    return questions


def process_from_vector(
    query_engine,
    question_file: str,
    output_file: str,
    skip_header: bool = True
) -> List[Tuple[str, str]]:
    """
    从向量数据库批量处理问题
    
    Args:
        query_engine: 查询引擎实例
        question_file: 问题CSV文件路径
        output_file: 输出CSV文件路径
        skip_header: 是否跳过CSV表头
        
    Returns:
        List[tuple]: (问题ID, 答案) 列表
    """
    # 使用统一的CSV读取函数
    questions = read_questions_from_csv(question_file, skip_header)
    if not questions:
        return []
    
    # 处理问题并生成答案
    answers = []
    for idx, (qid, question) in enumerate(questions, 1):
        logger.info(f"正在处理问题 {idx}/{len(questions)} (ID: {qid}): {question}")
        answer = process_single_question(query_engine, question)
        answers.append((qid, answer))
    
    # 确保输出目录存在
    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # 保存答案到CSV文件（使用utf-8-sig编码以支持Excel正确显示中文）
    logger.info(f"正在保存答案到: {output_path}")
    with open(output_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["ID", "answer"])
        for qid, answer in answers:
            writer.writerow([qid, answer])
    
    logger.info(f"已处理 {len(answers)} 个问题，结果已保存到 {output_path}")
    return answers



def process_from_hybrid(
    hybrid_engine: HybridQueryEngine,
    question_file: str,
    output_file: str,
    skip_header: bool = True,
    delay_seconds: float = 10.0,
    max_retries: int = 3,
    retry_delay: float = 10.0
) -> List[Dict[str, Any]]:
    """
    从混合查询引擎批量处理问题
    
    Args:
        hybrid_engine: HybridQueryEngine 实例
        question_file: 问题CSV文件路径
        output_file: 输出CSV文件路径
        skip_header: 是否跳过CSV表头
        delay_seconds: 每个问题之间的延时（秒），默认10秒以避免速率限制
        max_retries: 遇到速率限制时的最大重试次数
        retry_delay: 重试时的延时（秒），默认10秒
        
    Returns:
        List[dict]: 包含完整结果的字典列表
    """
    # 使用统一的CSV读取函数
    questions = read_questions_from_csv(question_file, skip_header)
    if not questions:
        return []
    
    # 处理问题并生成答案（使用混合引擎）
    results = []
    for idx, (qid, question) in enumerate(questions, 1):
        logger.info(f"正在处理问题 {idx}/{len(questions)} (ID: {qid}): {question}")
        
        # 带重试机制的查询处理
        retries = 0
        success = False
        result_data = None
        
        while retries < max_retries and not success:
            try:
                # 对问题进行语义拆分
                sentences = split_sentences(question)
                logger.info(f"问题拆分为 {len(sentences)} 个子句: {sentences}")
                
                # 如果只有一个子句或拆分失败（返回原问题），直接查询
                if not sentences or len(sentences) == 1:
                    sentence = sentences[0] if sentences else question
                    result = hybrid_engine.query(sentence)
                    
                    # 提取元数据
                    metadata = result.get('metadata', {})
                    
                    result_data = {
                        'id': qid,
                        'question': question,
                        'answer': result.get('answer', ''),
                        'source': result.get('source', 'unknown'),
                        'max_similarity_score': metadata.get('max_similarity_score', 'N/A'),
                        'fallback_triggered': metadata.get('fallback_triggered', False),
                        'fallback_reason': metadata.get('fallback_reason', 'N/A'),
                        'num_sources': metadata.get('num_sources', 0)
                    }
                else:
                    # 多个子句，分别查询并合并结果
                    # 
                    # 重要说明：每个子句的查询是完全独立的，互不干扰：
                    # 1. HybridQueryEngine.query() 方法是无状态的，每次调用只使用传入的 question 参数
                    # 2. 向量查询引擎的 query() 方法是无状态的，每次查询都是独立的
                    # 3. MySQL 查询每次都会创建新的引擎实例（create_sql_query_engine），不会共享状态
                    # 4. 没有使用任何全局变量、缓存或共享状态
                    # 因此，第1个子句的查询结果不会影响第2个子句的查询
                    #
                    combined_answer = ""
                    all_sources = []
                    max_scores = []
                    all_fallback_triggered = []
                    all_fallback_reasons = []
                    total_sources = 0
                    
                    for sentence_idx, sentence in enumerate(sentences, 1):
                        logger.info(f"查询子句 {sentence_idx}/{len(sentences)}: {sentence}")
                        try:
                            # 每个子句独立查询，互不干扰
                            sub_result = hybrid_engine.query(sentence)
                            sub_metadata = sub_result.get('metadata', {})
                            sub_answer = sub_result.get('answer', '')
                            
                            # 检查答案是否为空
                            if not sub_answer or not sub_answer.strip():
                                logger.warning(f"子句 {sentence_idx} 查询返回空答案，句子: {sentence}")
                                sub_answer = f"[子句 {sentence_idx} 查询返回空答案]"
                            
                            # 记录查询结果详情
                            max_score = sub_metadata.get('max_similarity_score', 'N/A')
                            source = sub_result.get('source', 'unknown')
                            num_sources = sub_metadata.get('num_sources', 0)
                            fallback_triggered = sub_metadata.get('fallback_triggered', False)
                            
                            logger.info(
                                f"子句 {sentence_idx} 查询完成: "
                                f"来源={source}, "
                                f"最高相似度={max_score}, "
                                f"文档数={num_sources}, "
                                f"触发回退={fallback_triggered}, "
                                f"答案长度={len(sub_answer)}字符"
                            )
                            
                            # 合并答案
                            if combined_answer:
                                combined_answer += "\n" + sub_answer
                            else:
                                combined_answer = sub_answer
                            
                            # 收集元数据
                            all_sources.append(source)
                            if isinstance(max_score, (int, float)) and max_score != 'N/A':
                                max_scores.append(max_score)
                            if fallback_triggered:
                                all_fallback_triggered.append(True)
                                reason = sub_metadata.get('fallback_reason', '')
                                if reason and reason != 'N/A':
                                    all_fallback_reasons.append(reason)
                            total_sources += num_sources
                            
                        except Exception as sub_e:
                            # 某个子句查询失败，记录错误但继续处理其他子句
                            logger.error(f"子句 {sentence_idx} 查询失败: {sub_e}，句子: {sentence}")
                            logger.error(f"错误详情:", exc_info=True)
                            error_answer = f"[子句 {sentence_idx} 查询失败: {str(sub_e)}]"
                            if combined_answer:
                                combined_answer += "\n" + error_answer
                            else:
                                combined_answer = error_answer
                            all_sources.append('error')
                    
                    # 记录所有子句的处理总结
                    success_count = len([s for s in all_sources if s != 'error'])
                    error_count = len([s for s in all_sources if s == 'error'])
                    logger.info(
                        f"问题 {qid} 的所有子句处理完成: "
                        f"成功={success_count}/{len(sentences)}, "
                        f"失败={error_count}/{len(sentences)}, "
                        f"合并答案长度={len(combined_answer)}字符"
                    )
                    
                    # 合并元数据
                    # 确保至少有一些答案内容（如果所有子句都失败，combined_answer 会包含错误信息）
                    if not combined_answer.strip():
                        combined_answer = "所有子句查询均失败"
                        logger.warning(f"问题 {qid} 的所有子句查询均失败或返回空答案")
                    
                    # 数据来源：如果所有子句都来自同一来源，则使用该来源，否则标记为mixed
                    unique_sources = list(set(all_sources))
                    # 排除error来源，优先使用非错误来源
                    non_error_sources = [s for s in unique_sources if s != 'error']
                    if non_error_sources:
                        final_source = non_error_sources[0] if len(non_error_sources) == 1 else 'mixed'
                    else:
                        final_source = 'error'
                    
                    # 最高相似度：取所有子句中的最大值
                    final_max_score = max(max_scores) if max_scores else 'N/A'
                    
                    # 回退触发：如果任何一个子句触发了回退，则标记为已触发
                    final_fallback_triggered = any(all_fallback_triggered)
                    
                    # 回退原因：合并所有回退原因
                    final_fallback_reason = '; '.join(all_fallback_reasons) if all_fallback_reasons else 'N/A'
                    
                    result_data = {
                        'id': qid,
                        'question': question,
                        'answer': combined_answer,
                        'source': final_source,
                        'max_similarity_score': final_max_score,
                        'fallback_triggered': final_fallback_triggered,
                        'fallback_reason': final_fallback_reason,
                        'num_sources': total_sources
                    }
                
                success = True
                
            except Exception as e:
                error_str = str(e)
                logger.error(f"问题 {qid} 处理失败: {e}")
                
                # 检查是否是速率限制错误
                is_rate_limit = 'rate limit' in error_str.lower() or 'tpm limit' in error_str.lower() or 'rate limiting' in error_str.lower()
                
                if is_rate_limit and retries < max_retries - 1:
                    retries += 1
                    wait_time = retry_delay * retries  # 指数退避
                    logger.warning(f"检测到速率限制，等待 {wait_time} 秒后重试 (第 {retries}/{max_retries} 次)...")
                    time.sleep(wait_time)
                else:
                    # 其他错误或已达到最大重试次数
                    result_data = {
                        'id': qid,
                        'question': question,
                        'answer': f"处理失败: {str(e)}",
                        'source': 'error',
                        'max_similarity_score': 'N/A',
                        'fallback_triggered': False,
                        'fallback_reason': 'N/A',
                        'num_sources': 0
                    }
                    success = True  # 标记为完成（即使失败），避免无限重试
        
        # 添加结果
        if result_data:
            results.append(result_data)
        
        # 处理间隔延时（最后一个问题不需要延时）
        if idx < len(questions):
            logger.info(f"等待 {delay_seconds} 秒后处理下一个问题...")
            time.sleep(delay_seconds)
    
    # 确保输出目录存在
    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # 保存答案到CSV文件（详细格式）
    logger.info(f"正在保存答案到: {output_path}")
    with open(output_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        # 表头
        writer.writerow([
            "ID", "answer", "source", "max_similarity_score", 
            "fallback_triggered", "fallback_reason", "num_sources"
        ])
        # 数据
        for result in results:
            writer.writerow([
                result['id'],
                result['answer'],
                result['source'],
                result['max_similarity_score'],
                result['fallback_triggered'],
                result['fallback_reason'],
                result['num_sources']
            ])
    
    # 生成简化的result.csv（只包含id和answer）
    result_path = output_path.parent / "result.csv"
    logger.info(f"正在保存简化结果到: {result_path}")
    with open(result_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        # 表头
        writer.writerow(["ID", "answer"])
        # 数据
        for result in results:
            writer.writerow([
                result['id'],
                result['answer']
            ])
    
    logger.info(f"已处理 {len(results)} 个问题，结果已保存到 {output_path}")
    return results


