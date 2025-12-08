"""
将 data/md_files 中的所有 md 文件向量化并保存到 Chroma 向量数据库
"""
from dotenv import load_dotenv
from loguru import logger

# 加载环境变量
load_dotenv()

# 导入模块
from ai_yinji.models.model_loader import get_model_loaders
model_loaders = get_model_loaders()
from ai_yinji.loaders.markdown_loader import load_markdown_documents, parse_markdown_nodes
from ai_yinji.core.vector_store import create_index_from_nodes

# loguru 已默认配置，可以直接使用 logger.info(), logger.error() 等方法


def create_vector_store():
    """创建向量数据库并索引文档"""
    # 读取所有md文件
    base_path = "data/md_files"
    
    # 加载文档
    documents = load_markdown_documents(base_path)
    
    if not documents:
        logger.warning("没有找到任何markdown文件")
        return
    
    # 解析为节点
    nodes = parse_markdown_nodes(documents)
    
    # 创建索引
    index = create_index_from_nodes(nodes)
    
    logger.info("向量索引创建完成！")
    logger.info(f"向量数据库已保存到: ./chroma_db")
    
    return index


if __name__ == "__main__":
    try:
        create_vector_store()
    except Exception as e:
        logger.error(f"创建向量库失败: {e}", exc_info=True)
        raise

