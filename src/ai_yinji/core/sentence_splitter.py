import logging
from typing import List 

from loguru import logger

# 导入LlamaIndex相关模块  
from llama_index.core import Settings, PromptTemplate
from llama_index.core.llms import ChatMessage

# 语句拆分的提示模板
SENTENCE_SPLIT_PROMPT = """
你是一个专业的语句拆分助手。请将用户输入的文本按照自然语言的句子边界拆分成多个独立的句子。

要求：
1. 每个句子必须是完整的，表达一个完整的意思
2. 保留原始文本的标点符号
3. 确保拆分后的句子语法正确
4. 只返回拆分后的句子列表，不要添加任何额外的解释或说明

输入文本：{input_text}

请以JSON格式返回拆分后的句子列表，格式如下：
{"sentences": ["句子1", "句子2", "句子3"]}
"""


def split_sentences(input_text: str) -> List[str]:
    """
    使用大模型将输入文本拆分成多个句子
    
    Args:
        input_text: 用户输入的文本，可以包含多句话
        llm: 已初始化的语言模型，如果为None则自动初始化
    
    Returns:
        List[str]: 拆分后的句子列表
    """
    if not input_text or not input_text.strip():
        logger.warning("输入文本为空")
        return []
    
    
    try:
        #logger.info(f"开始拆分句子，输入文本长度: {len(input_text)} 字符")
        
        # 创建提示模板
        prompt_template = PromptTemplate(SENTENCE_SPLIT_PROMPT)
        
        # 格式化提示
        formatted_prompt = prompt_template.format(input_text=input_text)
        
        # 创建聊天消息
        messages = [
            ChatMessage(role="system", content="你是一个专业的语句拆分助手。"),
            ChatMessage(role="user", content=formatted_prompt)
        ]
        
        # 调用模型
        response = Settings.llm.chat(messages)
        
        # 提取响应内容
        response_content = response.message.content.strip()
       # logger.info(f"模型返回响应: {response_content}")
        
        # 解析JSON响应
        import json
        try:
            # 提取JSON部分（处理模型可能返回的额外文本）
            if "{" in response_content:
                json_start = response_content.find("{")
                json_end = response_content.rfind("}") + 1
                json_str = response_content[json_start:json_end]
                result = json.loads(json_str)
                sentences = result.get("sentences", [])
                #logger.info(f"成功拆分出 {len(sentences)} 个句子")
                return sentences
            else:
                logger.error("模型响应中未找到JSON格式数据")
                # 备用方案：尝试基本的正则拆分
                import re
                sentences = re.split(r'[。！？.!?]\s*', input_text)
                return [s.strip() for s in sentences if s.strip()]
        except json.JSONDecodeError:
            logger.error("无法解析JSON响应")
            # 备用方案：尝试基本的正则拆分
            import re
            sentences = re.split(r'[。！？.!?]\s*', input_text)
            return [s.strip() for s in sentences if s.strip()]
    except Exception as e:
        logger.error(f"语句拆分过程中出错: {str(e)}")
        # 错误处理：使用简单的正则表达式作为备用方案
        try:
            import re
            sentences = re.split(r'[。！？.!?]\s*', input_text)
            return [s.strip() for s in sentences if s.strip()]
        except Exception:
            return [input_text]  # 最后返回原始文本



# 添加一个简单的测试函数
def test_split():
    """测试语句拆分功能"""
    test_cases = [
        #"你好，很高兴认识你。今天天气真好，我们去公园玩吧！",
        # "Python是一种广泛使用的解释型、高级的通用编程语言。它由荷兰人吉多·范罗苏姆于1989年圣诞节期间，为了打发圣诞节的无趣，而开发的。",
        # "This is a test. Can you split these sentences correctly? I hope so!",
        # "这是一个非常长的句子，中间没有任何标点符号，测试模型是否能正确处理这种情况虽然有些难度但我们可以看看效果如何如果真的处理不了的话至少能返回原始文本。"
        #"给出全市风险等级为一般风险的企业数量，并说明如何划分安全风险评估的区域。",
        "查询全市涉及烷基化工艺的企业名单。并说明烷基化工艺的重点监控工艺参数。"
    ]
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\n测试用例 {i}: {test_case}")
        sentences = split_sentences(test_case, llm)
        print(f"拆分结果 ({len(sentences)}个句子):")
        for j, sentence in enumerate(sentences, 1):
            print(f"  {j}. {sentence}")


if __name__ == "__main__":
    # 默认运行主函数
    #main()
    # 如果想要运行测试，可以取消下面一行的注释
    test_split()