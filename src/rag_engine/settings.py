from llama_index.core import Settings
import os
from llama_index.llms.dashscope import DashScope
from llama_index.embeddings.dashscope import DashScopeEmbedding

URI = "http://localhost:19530"


def init_settings():
    # 1. 配置 LLM (通过 LiteLLM/vLLM 暴露的 OpenAI 兼容接口调用 Qwen3)
    # 为什么用 OpenAILike? 因为 LlamaIndex 对 OpenAI 接口支持最稳定，支持 Function Calling
    Settings.llm = DashScope(
        model="qwen-plus",
        api_key=os.getenv("DASHSCOPE_API_KEY"),
        # api_base="https://dashscope.aliyuncs.com/compatible-mode/v1",
    )

    # 2. 配置 Embedding
    Settings.embed_model = DashScopeEmbedding(
        model_name="text-embedding-v4",
        dimensions=1024,
        api_key=os.getenv("DASHSCOPE_API_KEY"),
    )
