"""
将 data/excel_files 中的所有 Excel 文件向量化并保存到 Chroma 向量数据库
【暂时不将excel文件向量化,所以该文件只做备份】
"""
from dotenv import load_dotenv
from loguru import logger

# 加载环境变量
load_dotenv()

# 导入模块
from ai_yinji.models.model_loader import get_model_loaders
model_loaders = get_model_loaders()
from ai_yinji.loaders.excel_loader import load_excel_documents, parse_excel_nodes
from ai_yinji.core.vector_store import create_index_from_nodes

# loguru 已默认配置，可以直接使用 logger.info(), logger.error() 等方法


def create_vector_store_excel():
    """创建向量数据库并索引Excel文档"""
    # 读取所有Excel文件
    excel_dir = "data/excel_files"
    
    # 加载文档
    documents = load_excel_documents(excel_dir)
    
    if not documents:
        logger.warning("没有成功读取任何Excel内容")
        return
    
    # 解析为节点
    nodes = parse_excel_nodes(documents)
    
    # 创建索引
    index = create_index_from_nodes(nodes)
    
    logger.info("向量索引创建完成！")
    logger.info(f"向量数据库已保存到: ./chroma_db")
    
    return index


if __name__ == "__main__":
    try:
        create_vector_store_excel()
    except Exception as e:
        logger.error(f"创建向量库失败: {e}", exc_info=True)
        raise

