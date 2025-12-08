"""
Query engine management
"""
from pathlib import Path
import csv
import io
import time
from typing import List, Tuple, Dict, Any, Optional, TYPE_CHECKING
from llama_index.core.postprocessor import SimilarityPostprocessor
from loguru import logger


def create_query_engine(
    index,
    similarity_top_k: int = 10,
    response_mode: str = "tree_summarize",
    similarity_cutoff: Optional[float] = None
):
    """
    创建查询引擎
    
    Args:
        index: VectorStoreIndex 实例
        similarity_top_k: 检索文档数量
        response_mode: 响应模式 (compact, tree_summarize, refine)
        similarity_cutoff: 相似度阈值
        
    Returns:
        QueryEngine instance
    """
    node_postprocessors = []
    
    if similarity_cutoff is not None:
        node_postprocessors.append(
            SimilarityPostprocessor(similarity_cutoff=similarity_cutoff)
        )
    
    query_engine = index.as_query_engine(
        similarity_top_k=similarity_top_k,
        response_mode=response_mode,
        node_postprocessors=node_postprocessors if node_postprocessors else None
    )
    
    logger.info("查询引擎创建完成")
    return query_engine


def process_single_question(query_engine, question: str) -> str:
    """
    处理单个问题
    
    Args:
        query_engine: 查询引擎实例
        question: 问题文本
        
    Returns:
        str: 答案
    """
    try:
        response = query_engine.query(question)
        return str(response)
    except Exception as e:
        logger.error(f"问题回答失败: {e}")
        return f"回答失败: {str(e)}"


def query_with_scores(query_engine, question: str) -> Dict[str, Any]:
    """
    查询并返回答案及相似度分数信息
    
    Args:
        query_engine: 查询引擎实例
        question: 问题文本
        
    Returns:
        dict: 包含答案和相似度信息的字典
            {
                'answer': str,
                'max_similarity_score': float,
                'avg_similarity_score': float,
                'min_similarity_score': float,
                'num_sources': int,
                'scores': List[float]
            }
    """
    try:
        response = query_engine.query(question)
        answer = str(response)
        
        # 提取相似度分数
        scores = []
        num_sources = 0
        
        if hasattr(response, 'source_nodes') and response.source_nodes:
            for node in response.source_nodes:
                if hasattr(node, 'score') and node.score is not None:
                    scores.append(node.score)
            num_sources = len(scores)
        
        result = {
            'answer': answer,
            'num_sources': num_sources,
            'scores': scores
        }
        
        if scores:
            result['max_similarity_score'] = max(scores)
            result['avg_similarity_score'] = sum(scores) / len(scores)
            result['min_similarity_score'] = min(scores)
        else:
            result['max_similarity_score'] = 0.0
            result['avg_similarity_score'] = 0.0
            result['min_similarity_score'] = 0.0
        
        return result
        
    except Exception as e:
        logger.error(f"问题回答失败: {e}")
        return {
            'answer': f"回答失败: {str(e)}",
            'num_sources': 0,
            'scores': [],
            'max_similarity_score': 0.0,
            'avg_similarity_score': 0.0,
            'min_similarity_score': 0.0
        }


