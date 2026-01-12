class CoreError(Exception):
    """Core 模块基础异常类"""

    pass


class PromptError(CoreError):
    """Prompt 模板相关异常"""

    pass


class LLMError(CoreError):
    """LLM 交互相关异常"""

    pass
