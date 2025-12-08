"""
Model loader for OpenAI-like APIs
"""
import os
from llama_index.core import Settings
from llama_index.embeddings.openai_like import OpenAILikeEmbedding
from llama_index.llms.openai_like import OpenAILike


class OpenAiLikeModelLoader:
    """OpenAI-like 模型加载器"""
    
    _instance = None
    _initialized = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(OpenAiLikeModelLoader, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        # 避免重复初始化
        if self._initialized:
            return
            
        api_base = os.getenv("OPENAI_API_BASE", "https://api.siliconflow.cn/v1")
        api_key = os.getenv("OPENAI_API_KEY")
        llm_model_name = os.getenv("LLM_MODEL")
        embedding_model_name = os.getenv("EMBEDDING_MODEL", "Qwen/Qwen3-Embedding-8B")

        # 检查必要的环境变量
        if not api_key or not llm_model_name:
            print("警告: 环境变量未配置，模型加载将被跳过")
            print(f"需要配置: OPENAI_API_KEY={bool(api_key)}, LLM_MODEL={bool(llm_model_name)}")
            return
            
        print("初始化大模型llm和embedding...")
        
        try:
            embed_model = OpenAILikeEmbedding(
                model_name=embedding_model_name,
                api_base=api_base,
                api_key=api_key,
                embed_batch_size=10,
            )
            llm = OpenAILike(
                model=llm_model_name,
                api_base=api_base,
                api_key=api_key,
                max_tokens=1300,
                context_window=8192,  # Qwen3-4B 最大上下文长度为 8192
                is_chat_model=True
            )

            Settings.embed_model = embed_model
            Settings.llm = llm
            
            self._initialized = True
            print("模型初始化成功！")
        except Exception as e:
            print(f"模型初始化失败: {e}")
            print("请检查 .env 文件配置")


# 延迟创建单例
def get_model_loaders():
    """获取模型加载器实例（延迟初始化）"""
    if OpenAiLikeModelLoader._instance is None:
        OpenAiLikeModelLoader._instance = OpenAiLikeModelLoader()
    return OpenAiLikeModelLoader._instance

# 为了保持向后兼容，仍然导出（但不会立即初始化）
model_loaders = None  # 延迟到实际使用时初始化

