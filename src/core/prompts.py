import os
import tomllib
from typing import Any, Dict, Optional
from jinja2 import Template, Environment, FileSystemLoader
from .exceptions import PromptError


class PromptTemplate:
    """
    基于 Jinja2 的 Prompt 模板管理。
    """

    def __init__(
        self, template_str: Optional[str] = None, template_path: Optional[str] = None
    ):
        """
        初始化模板。

        Args:
            template_str: 直接传入的模板字符串。
            template_path: 模板文件路径。
        """
        self.template: Optional[Template] = None

        if template_str:
            try:
                self.template = Template(template_str)
            except Exception as e:
                raise PromptError(f"Failed to parse template string: {e}")
        elif template_path:
            try:
                # 这里简单处理，如果需要更复杂的环境配置可以扩展
                env = Environment(loader=FileSystemLoader("."))
                self.template = env.get_template(template_path)
            except Exception as e:
                raise PromptError(f"Failed to load template from {template_path}: {e}")
        else:
            raise PromptError("Must provide either template_str or template_path")

    def render(self, **kwargs: Any) -> str:
        """
        渲染模板。

        Args:
            **kwargs: 渲染所需的变量。

        Returns:
            str: 渲染后的字符串。
        """
        if not self.template:
            raise PromptError("Template not initialized")

        try:
            return self.template.render(**kwargs)
        except Exception as e:
            raise PromptError(f"Error rendering template: {e}")


def render_prompt(template_str: str, **kwargs: Any) -> str:
    """
    快速渲染 Prompt 的便捷函数。
    """
    return PromptTemplate(template_str=template_str).render(**kwargs)


def load_agent_config(module_path: str, agent_config_key: str) -> Dict[str, Any]:
    """
    加载指定模块目录下的 prompts.toml 配置文件。

    Args:
        module_path: 模块路径，通常传 __file__
        agent_config_key: TOML 配置中的 section key

    Returns:
        Dict: 配置字典
    """
    current_dir = os.path.dirname(os.path.abspath(module_path))
    prompts_path = os.path.join(current_dir, "prompts.toml")

    if not os.path.exists(prompts_path):
        raise FileNotFoundError(f"Config file not found: {prompts_path}")

    try:
        with open(prompts_path, "rb") as f:
            data = tomllib.load(f)
            if agent_config_key not in data:
                raise KeyError(f"Key '{agent_config_key}' not found in {prompts_path}")
            return data[agent_config_key]
    except Exception as e:
        raise RuntimeError(f"Failed to load config from {prompts_path}: {e}")
