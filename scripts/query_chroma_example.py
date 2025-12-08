"""
示例：如何使用向量数据库进行查询
"""
from dotenv import load_dotenv
from loguru import logger

# 加载环境变量
load_dotenv()

# 导入模块
from ai_yinji.models.model_loader import get_model_loaders
model_loaders = get_model_loaders()
from ai_yinji.core.vector_store import load_vector_index
from ai_yinji.core.query_engine import create_query_engine, process_single_question

# loguru 已默认配置，可以直接使用 logger.info(), logger.error() 等方法


def query_documents(query_text: str):
    """查询向量数据库"""
    # 加载索引
    index = load_vector_index()
    
    # 创建查询引擎
    query_engine = create_query_engine(
        index,
        similarity_top_k=10,
        response_mode="tree_summarize"
    )
    
    # 执行查询
    print(f"\n查询: {query_text}\n")
    response = query_engine.query(query_text)
    print(f"\n回答: {response}\n")


    # 打印相似度分数
    if hasattr(response, 'source_nodes') and response.source_nodes:
        print("\n检索到的文档相似度分数:")
        for i, node in enumerate(response.source_nodes, 1):
            score = node.score if hasattr(node, 'score') else 'N/A'
            print(f"  文档 {i}: 分数 = {score:.4f}")
            # 可选：打印文档片段预览
            # text_preview = node.node.text[:100] + "..." if len(node.node.text) > 100 else node.node.text
            # print(f"    内容预览: {text_preview}\n")
        
        # 计算最高和平均分数
        scores = [node.score for node in response.source_nodes if hasattr(node, 'score')]
        if scores:
            print(f"\n  最高分数: {max(scores):.4f}")
            print(f"  平均分数: {sum(scores)/len(scores):.4f}")
            print(f"  最低分数: {min(scores):.4f}\n")
    else:
        print("\n未找到相关文档或无分数信息\n")

    
    return response


if __name__ == "__main__":
    # 示例查询
    # query_documents("2025年3月22日开停车企业数量？")
    query_documents("涉及重氮化工艺的企业数量？")
