"""
Vector store management
"""
from pathlib import Path
from llama_index.core import VectorStoreIndex, StorageContext
from llama_index.vector_stores.chroma import ChromaVectorStore
import chromadb
from loguru import logger


def create_chroma_client(db_path: str = "./chroma_db"):
    """
    创建 Chroma 客户端
    
    Args:
        db_path: 数据库路径
        
    Returns:
        ChromaClient instance
    """
    return chromadb.PersistentClient(path=db_path)


def create_vector_store(chroma_collection, collection_name: str = "documents"):
    """
    创建向量存储
    
    Args:
        chroma_collection: Chroma collection
        collection_name: Collection 名称
        
    Returns:
        tuple: (vector_store, storage_context)
    """
    vector_store = ChromaVectorStore(chroma_collection=chroma_collection)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)
    return vector_store, storage_context


def load_vector_index(db_path: str = "./chroma_db", collection_name: str = "documents", init_embed_model: bool = True):
    """
    加载已有的向量索引
    
    Args:
        db_path: 数据库路径
        collection_name: Collection 名称
        init_embed_model: 是否初始化 embedding 模型（需要环境变量）
        
    Returns:
        VectorStoreIndex instance
    """
    try:
        # 如果需要初始化 embedding 模型
        if init_embed_model:
            try:
                from ai_yinji.models.model_loader import get_model_loaders
                get_model_loaders()
            except Exception as e:
                logger.warning(f"无法初始化模型: {e}")
                logger.info("将尝试使用默认 embedding 模型")
        
        # 创建Chroma客户端（使用持久化数据库）
        chroma_client = create_chroma_client(db_path)
        
        # 获取已存在的collection
        try:
            chroma_collection = chroma_client.get_collection(name=collection_name)
            logger.info("成功加载已有的向量数据库")
        except Exception as e:
            logger.error(f"加载向量数据库失败: {e}")
            logger.error(f"请先运行相应的脚本创建向量数据库")
            raise
        
        # 创建向量存储
        vector_store, storage_context = create_vector_store(chroma_collection, collection_name)
        
        # 加载索引
        index = VectorStoreIndex.from_vector_store(
            vector_store=vector_store,
            storage_context=storage_context
        )
        
        return index
    
    except Exception as e:
        logger.error(f"加载向量索引失败: {e}")
        raise


def create_index_from_nodes(nodes, db_path: str = "./chroma_db", collection_name: str = "documents"):
    """
    从节点创建索引
    
    Args:
        nodes: 节点列表
        db_path: 数据库路径
        collection_name: Collection 名称
        
    Returns:
        VectorStoreIndex instance
    """
    # 创建Chroma客户端
    chroma_client = create_chroma_client(db_path)
    chroma_collection = chroma_client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"}
    )
    
    # 创建向量存储
    vector_store, storage_context = create_vector_store(chroma_collection, collection_name)
    
    # 从节点创建索引
    logger.info("开始创建向量索引...")
    index = VectorStoreIndex(
        nodes,
        storage_context=storage_context,
        show_progress=True
    )
    
    logger.info("向量索引创建完成！")
    logger.info(f"向量数据库已保存到: {db_path}")
    
    return index

