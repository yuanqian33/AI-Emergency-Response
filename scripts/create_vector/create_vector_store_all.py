"""
将 data/md_files 和 data/excel_files 中的所有文件向量化并保存到 Chroma 向量数据库
【暂时不将excel文件向量化,所以该文件只做备份】
"""
from dotenv import load_dotenv
from loguru import logger

# 加载环境变量
load_dotenv()

# 导入模块
from ai_yinji.models.model_loader import get_model_loaders
model_loaders = get_model_loaders()
from ai_yinji.loaders.markdown_loader import load_markdown_documents, parse_markdown_nodes
from ai_yinji.loaders.excel_loader import load_excel_documents, parse_excel_nodes
from ai_yinji.core.vector_store import create_index_from_nodes

# loguru 已默认配置，可以直接使用 logger.info(), logger.error() 等方法


def create_vector_store_all():
    """创建向量数据库并索引所有文档（包括Markdown和Excel）"""
    all_nodes = []
    
    # ============= 处理 Markdown 文件 =============
    md_path = "data/md_files"
    md_documents = load_markdown_documents(md_path)
    
    if md_documents:
        md_nodes = parse_markdown_nodes(md_documents)
        all_nodes.extend(md_nodes)
    
    # ============= 处理 Excel 文件 =============
    excel_dir = "data/excel_files"
    excel_documents = load_excel_documents(excel_dir)
    
    if excel_documents:
        excel_nodes = parse_excel_nodes(excel_documents)
        all_nodes.extend(excel_nodes)
    
    if not all_nodes:
        logger.error("没有生成任何节点，请检查数据文件是否存在")
        return
    
    logger.info(f"总共生成了 {len(all_nodes)} 个节点")
    
    # ============= 创建索引 =============
    index = create_index_from_nodes(all_nodes)
    
    # 统计信息
    md_count = sum(1 for node in all_nodes if node.metadata.get("file_type") == "markdown")
    excel_count = sum(1 for node in all_nodes if node.metadata.get("file_type") == "excel")
    logger.info(f"节点统计: Markdown={md_count}, Excel={excel_count}, 总计={len(all_nodes)}")
    
    return index


if __name__ == "__main__":
    try:
        create_vector_store_all()
    except Exception as e:
        logger.error(f"创建向量库失败: {e}", exc_info=True)
        raise

