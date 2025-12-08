"""
混合查询引擎 - 整合向量数据库和MySQL Text-to-SQL查询
"""
from typing import Optional, Dict, List, Any, Tuple
from threading import Lock
from loguru import logger

from ai_yinji.core.vector_store import load_vector_index
from ai_yinji.core.query_engine import create_query_engine, query_with_scores
from ai_yinji.core.sql_query_engine import query_from_mysql


class HybridQueryEngine:
    """
    混合查询引擎 - 智能回退策略
    
    先查询向量数据库，如果结果质量不佳则自动回退到MySQL Text-to-SQL查询。
    
    特性:
        - 延迟初始化：引擎在实际使用时才初始化，避免导入时加载资源
        - 智能回退：基于相似度分数和回答质量自动决定是否使用MySQL查询
        - 线程安全：延迟初始化使用锁保护，支持多线程环境
    """
    
    # 默认回退关键词
    DEFAULT_FALLBACK_KEYWORDS: List[str] = [
        "无法确定", "未包含", "没有", "不确定", 
        "无法回答", "无相关", "未找到", "无法提供",
        "无法统计", "无法查询", "无法获取"
    ]
    
    def __init__(
        self,
        similarity_threshold: float = 0.65,
        quality_check_threshold: float = 0.7,
        fallback_keywords: Optional[List[str]] = None,
        enable_fallback: bool = True,
        similarity_top_k: int = 10,
        response_mode: str = "tree_summarize",
        db_collection_name: str = "documents",
        tables: Optional[List[str]] = None
    ):
        """
        初始化混合查询引擎
        
        Args:
            similarity_threshold: 相似度阈值，低于此值可能触发MySQL查询（默认0.65）
            quality_check_threshold: 质量检查阈值，低于此值才检查回答质量（默认0.7）
            fallback_keywords: 触发回退的关键词列表，None使用默认列表
            enable_fallback: 是否启用MySQL回退（默认True）
            similarity_top_k: 向量检索top_k数量（默认10）
            response_mode: 响应模式（默认"tree_summarize"）
            db_collection_name: ChromaDB collection名称（默认"documents"）
            tables: MySQL表列表，None表示所有表
            
        Raises:
            ValueError: 参数验证失败时
        """
        # 参数验证
        if not 0.0 <= similarity_threshold <= 1.0:
            raise ValueError(f"similarity_threshold 必须在 [0.0, 1.0] 范围内，当前值: {similarity_threshold}")
        if not 0.0 <= quality_check_threshold <= 1.0:
            raise ValueError(f"quality_check_threshold 必须在 [0.0, 1.0] 范围内，当前值: {quality_check_threshold}")
        if similarity_threshold > quality_check_threshold:
            raise ValueError(f"similarity_threshold ({similarity_threshold}) 不能大于 quality_check_threshold ({quality_check_threshold})")
        if similarity_top_k <= 0:
            raise ValueError(f"similarity_top_k 必须大于 0，当前值: {similarity_top_k}")
        
        self.similarity_threshold = similarity_threshold
        self.quality_check_threshold = quality_check_threshold
        self.enable_fallback = enable_fallback
        
        # 使用默认关键词或提供的列表
        self.fallback_keywords = fallback_keywords or self.DEFAULT_FALLBACK_KEYWORDS.copy()
        
        # 延迟初始化引擎，避免在导入时就加载
        self._vector_query_engine: Optional[Any] = None
        self._initialized = False
        self._init_lock = Lock()  # 保护延迟初始化的线程安全
        
        # 配置参数
        self.similarity_top_k = similarity_top_k
        self.response_mode = response_mode
        self.db_collection_name = db_collection_name
        self.tables = tables
    
    def _initialize_engines(self) -> None:
        """
        延迟初始化查询引擎（线程安全）
        
        注意：SQL查询引擎采用按需创建方式，不在初始化时创建
        这样可以避免每次都创建新连接，同时保持灵活性
        """
        # 双重检查锁定模式
        if self._initialized:
            return
        
        with self._init_lock:
            # 再次检查，避免重复初始化
            if self._initialized:
                return
            
            logger.info("初始化混合查询引擎...")
            
            try:
                # 初始化向量查询引擎
                index = load_vector_index(collection_name=self.db_collection_name)
                self._vector_query_engine = create_query_engine(
                    index,
                    similarity_top_k=self.similarity_top_k,
                    response_mode=self.response_mode
                )
                logger.info("向量查询引擎初始化成功")
            except Exception as e:
                logger.error(f"初始化向量查询引擎失败: {e}")
                raise RuntimeError(f"无法初始化向量查询引擎: {e}") from e
            
            self._initialized = True
            logger.info("混合查询引擎初始化完成")
    
    def _check_answer_quality(self, answer: str) -> bool:
        """
        检查回答质量，判断是否包含低质量关键词
        
        Args:
            answer: 回答内容
            
        Returns:
            bool: True表示回答质量差（包含低质量关键词），False表示质量可接受
        """
        if not answer:
            return True  # 空回答视为质量差
        
        answer_lower = answer.lower()
        return any(keyword in answer_lower for keyword in self.fallback_keywords)
    
    def _should_fallback(
        self, 
        max_similarity_score: float, 
        answer: str
    ) -> Tuple[bool, str]:
        """
        判断是否应该回退到MySQL查询
        
        判断逻辑：
            1. 如果相似度分数 < similarity_threshold，直接回退
            2. 如果相似度分数在 [similarity_threshold, quality_check_threshold) 区间
               且回答质量不佳，则回退
        
        Args:
            max_similarity_score: 最高相似度分数
            answer: 回答内容
            
        Returns:
            Tuple[bool, str]: (是否回退, 回退原因描述)
        """
        # 如果相似度分数很低，直接回退
        if max_similarity_score < self.similarity_threshold:
            reason = (
                f"相似度分数 {max_similarity_score:.3f} 低于阈值 "
                f"{self.similarity_threshold}"
            )
            return True, reason
        
        # 如果分数在质量检查区间，检查回答质量
        if (self.similarity_threshold <= max_similarity_score < self.quality_check_threshold
            and self._check_answer_quality(answer)):
            reason = (
                f"相似度分数 {max_similarity_score:.3f} 处于质量检查区间 "
                f"({self.similarity_threshold}-{self.quality_check_threshold}) "
                f"且回答质量不佳"
            )
            return True, reason
        
        return False, ""
    
    def _build_vector_metadata(
        self, 
        vector_result: Dict[str, Any], 
        fallback_triggered: bool = False,
        fallback_reason: str = "",
        sql_query_type: Optional[str] = None,
        fuzzy_fallback: Optional[bool] = None,
        sql_source_nodes: Optional[Any] = None,
        vector_answer: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        构建元数据字典
        
        Args:
            vector_result: 向量查询结果
            fallback_triggered: 是否触发了回退
            fallback_reason: 回退原因（如果触发回退）
            sql_query_type: SQL查询类型
            fuzzy_fallback: 是否触发了模糊查询回退
            sql_source_nodes: SQL查询的源节点
            vector_answer: 向量数据库的原始答案
            
        Returns:
            完整的元数据字典
        """
        metadata: Dict[str, Any] = {
            'max_similarity_score': vector_result.get('max_similarity_score', 0.0),
            'avg_similarity_score': vector_result.get('avg_similarity_score', 0.0),
            'num_sources': vector_result.get('num_sources', 0),
            'fallback_triggered': fallback_triggered
        }
        
        # 向量数据库特有的元数据
        if not fallback_triggered:
            metadata.update({
                'min_similarity_score': vector_result.get('min_similarity_score', 0.0),
                'scores': vector_result.get('scores', [])
            })
        else:
            # MySQL回退特有的元数据
            if vector_answer is not None:
                metadata['vector_answer'] = vector_answer
            if fallback_reason:
                metadata['fallback_reason'] = fallback_reason
            if sql_query_type:
                metadata['sql_query_type'] = sql_query_type
            if fuzzy_fallback is not None:
                metadata['fuzzy_fallback'] = fuzzy_fallback
            if sql_source_nodes is not None:
                metadata['sql_source_nodes'] = sql_source_nodes
        
        return metadata
    
    def query(self, question: str) -> Dict[str, Any]:
        """
        执行混合查询
        
        流程：
            1. 先查询向量数据库
            2. 根据相似度分数和回答质量判断是否需要回退
            3. 如需要且启用回退，则查询MySQL数据库
            4. 返回结果（优先MySQL，失败则返回向量结果）
        
        重要说明：
            此方法是无状态的，每次调用都是完全独立的：
            - 只使用传入的 question 参数，不依赖任何实例状态
            - 不修改任何实例变量或全局变量
            - 每次查询都会创建新的局部变量，不会影响后续查询
            - 因此，多次调用此方法查询不同的问题时，查询结果互不干扰
        
        Args:
            question: 问题文本
            
        Returns:
            dict: 包含以下字段的字典
                - answer (str): 答案内容
                - source (str): 数据来源 ('vector_db' 或 'mysql')
                - metadata (dict): 详细的元数据信息
                    
        Raises:
            RuntimeError: 向量查询引擎未初始化或查询失败时
        """
        if not question or not question.strip():
            raise ValueError("问题不能为空")
        
        # 确保引擎已初始化
        self._initialize_engines()
        
        logger.info(f"执行混合查询: {question}")
        
        # 1. 先查询向量数据库
        try:
            vector_result = query_with_scores(self._vector_query_engine, question)
        except Exception as e:
            logger.error(f"向量数据库查询失败: {e}")
            raise RuntimeError(f"向量数据库查询失败: {e}") from e
        
        max_score = vector_result.get('max_similarity_score', 0.0)
        answer = vector_result.get('answer', '')
        
        logger.info(
            f"向量数据库查询完成: 最高相似度={max_score:.3f}, "
            f"文档数={vector_result.get('num_sources', 0)}"
        )
        
        # 2. 判断是否需要回退
        should_fallback, fallback_reason = self._should_fallback(max_score, answer)
        
        # 3. 如果需要回退且启用了回退功能，查询MySQL
        if should_fallback and self.enable_fallback:
            logger.info(f"触发MySQL查询: {fallback_reason}")
            
            try:
                # 回退到MySQL查询（带模糊查询功能）
                sql_result = query_from_mysql(
                    question,
                    tables=self.tables,
                    enable_fuzzy_fallback=True
                )
                
                # 构建包含完整信息的元数据
                metadata = self._build_vector_metadata(
                    vector_result=vector_result,
                    fallback_triggered=True,
                    fallback_reason=fallback_reason,
                    sql_query_type=sql_result.get('query_type', 'exact'),
                    fuzzy_fallback=sql_result.get('fallback_triggered', False),
                    sql_source_nodes=sql_result.get('source'),
                    vector_answer=answer
                )
                
                logger.info(
                    f"MySQL查询成功: 查询类型={metadata.get('sql_query_type')}, "
                    f"模糊回退={metadata.get('fuzzy_fallback', False)}"
                )
                
                return {
                    'answer': sql_result['answer'],
                    'source': 'mysql',
                    'metadata': metadata
                }
                
            except Exception as e:
                logger.error(f"MySQL查询失败: {e}", exc_info=True)
                logger.warning("返回向量数据库结果作为回退")
                # MySQL查询失败，继续返回向量结果（不抛出异常）
        
        # 4. 返回向量数据库结果
        logger.info("使用向量数据库结果")
        metadata = self._build_vector_metadata(vector_result, fallback_triggered=False)
        
        return {
            'answer': answer,
            'source': 'vector_db',
            'metadata': metadata
        }