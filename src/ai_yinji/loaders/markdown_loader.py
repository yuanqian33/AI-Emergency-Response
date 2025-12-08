"""
Markdown document loader
"""
from pathlib import Path
from llama_index.core import SimpleDirectoryReader
from llama_index.core.node_parser import MarkdownNodeParser
from loguru import logger


def load_markdown_documents(input_dir: str):
    """
    加载 Markdown 文档
    
    Args:
        input_dir: 输入目录路径
        
    Returns:
        List of Document objects
    """
    base_path = Path(input_dir)
    if not base_path.exists():
        logger.error(f"目录 {base_path} 不存在")
        return []
    
    logger.info("开始读取文档...")
    
    # 使用SimpleDirectoryReader读取所有md文件
    documents = SimpleDirectoryReader(
        input_dir=str(base_path),
        recursive=True,
        required_exts=[".md"]
    ).load_data()
    
    logger.info(f"成功加载 {len(documents)} 个文档")
    return documents


def parse_markdown_nodes(documents, include_metadata: bool = True, 
                         include_prev_next_rel: bool = True,
                         header_path_separator: str = "/"):
    """
    解析 Markdown 文档为节点
    
    Args:
        documents: Document 对象列表
        include_metadata: 是否包含元数据
        include_prev_next_rel: 是否包含前后节点关系
        header_path_separator: 标题路径分隔符
        
    Returns:
        List of Node objects
    """
    # 配置 MarkdownNodeParser
    logger.info("开始使用 MarkdownNodeParser 解析文档...")
    node_parser = MarkdownNodeParser.from_defaults(
        include_metadata=include_metadata,
        include_prev_next_rel=include_prev_next_rel,
        header_path_separator=header_path_separator
    )
    
    # 将文档解析为节点列表
    nodes = node_parser.get_nodes_from_documents(documents)
    
    # 为节点添加元数据
    for node in nodes:
        if not node.metadata:
            node.metadata = {}
        node.metadata["file_type"] = "markdown"
    
    logger.info(f"解析为 {len(nodes)} 个节点")
    
    return nodes

