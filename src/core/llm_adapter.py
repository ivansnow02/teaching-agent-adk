from typing import Optional
from google.adk.models.lite_llm import LiteLlm
import os

# 预设一些常用的模型名称
MODEL_QWEN_PLUS = "openai/qwen-plus"
MODEL_QWEN_FLASH = "openai/qwen-flash"

class LLMAdapter:
    """
    LLM 适配器，用于统一管理和创建 LLM 实例。
    通过 LiteLlm 适配不同的模型供应商（如 OpenAI, DashScope 等）。
    """

    @staticmethod
    def get_model(model_name: Optional[str] = MODEL_QWEN_FLASH, **kwargs) -> LiteLlm:
        """
        创建一个 LiteLlm 实例。

        Args:
            model_name: 模型标识符。如果为 None，则尝试从环境变量 MODEL_NAME 获取。
            **kwargs: 传递给 LiteLlm 的其他参数，例如 api_base, max_tokens 等。

        Returns:
            LiteLlm: 实例化的模型对象。
        """
        # 优先使用传入的模型名称，其次使用环境变量，最后使用默认值
        target_model = model_name or os.getenv("MODEL_NAME", MODEL_QWEN_PLUS)

        kwargs.setdefault('stream', True)
        return LiteLlm(
            model=target_model,
            **kwargs)



# 快捷调用方法
def get_llm(model_name: Optional[str] = None, **kwargs) -> LiteLlm:
    return LLMAdapter.get_model(model_name=model_name, **kwargs)
