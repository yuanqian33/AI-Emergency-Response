"""
Excel document loader
"""
from pathlib import Path
from llama_index.readers.file import PandasExcelReader
from llama_index.core.node_parser import SimpleNodeParser
from llama_index.core import Document
from loguru import logger


def load_excel_documents(excel_dir: str, concat_rows: bool = True):
    """
    加载 Excel 文档
    
    Args:
        excel_dir: Excel 文件目录
        concat_rows: 是否合并所有行为一个文档
        
    Returns:
        List of Document objects
    """
    excel_path = Path(excel_dir)
    if not excel_path.exists():
        logger.error(f"目录 {excel_path} 不存在")
        return []
    
    excel_files = list(excel_path.glob("*.xlsx")) + list(excel_path.glob("*.xls"))
    
    if not excel_files:
        logger.warning("没有找到任何Excel文件")
        return []
    
    logger.info(f"找到 {len(excel_files)} 个 Excel 文件")
    
    # 创建Excel读取器
    excel_reader = PandasExcelReader(
        concat_rows=concat_rows,
        field_separator=", ",
        key_value_separator=": "
    )
    
    all_documents = []
    
    # 读取每个Excel文件
    for excel_file in excel_files:
        logger.info(f"正在处理: {excel_file.name}")
        try:
            # 读取Excel文件
            documents = excel_reader.load_data(excel_file)
            
            # 为每个文档添加元数据
            for doc in documents:
                if not doc.metadata:
                    doc.metadata = {}
                doc.metadata["source"] = excel_file.name
                doc.metadata["file_type"] = "excel"
                all_documents.append(doc)
            
            logger.info(f"成功处理: {excel_file.name}, 生成了 {len(documents)} 个文档片段")
            
        except Exception as e:
            logger.error(f"处理 {excel_file.name} 失败: {e}")
            continue
    
    logger.info(f"总共生成了 {len(all_documents)} 个文档片段")
    return all_documents


def parse_excel_nodes(documents, chunk_size: int = 1024, chunk_overlap: int = 200):
    """
    解析 Excel 文档为节点
    
    Args:
        documents: Document 对象列表
        chunk_size: 每个节点的最大字符数
        chunk_overlap: 节点之间的重叠字符数
        
    Returns:
        List of Node objects
    """
    # 配置节点解析器
    node_parser = SimpleNodeParser.from_defaults(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    
    # 将文档解析为节点列表
    logger.info("开始解析文档为节点...")
    nodes = node_parser.get_nodes_from_documents(documents)
    
    logger.info(f"解析为 {len(nodes)} 个节点")
    return nodes

