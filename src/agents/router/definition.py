from authlib.oauth2.rfc7523.validator import logger
import os
import tomllib
from typing import List, Optional, Any
from core.llm_adapter import LLMAdapter
from google.adk.agents import LlmAgent
from agents import time_agent
from agents.rag_agent import rag_agent


class RouterAgent:
    """
    RouterAgent 采用 ADK 官方推荐的 Coordinator/Dispatcher 模式。
    通过 LlmAgent 的 sub_agents 属性实现自动委派。
    """

    def __init__(self, agents: List[LlmAgent], model: Optional[Any] = None):
        """
        初始化 RouterAgent (Coordinator)。

        Args:
            agents: 子 Agent 列表。
            model: 使用的模型实例。
        """
        self.sub_agents = agents
        # 允许在外部传入模型，否则使用全局适配器
        self.model = model or LLMAdapter.get_model()

        # 1. 加载配置
        self._load_config()

        # 2. 创建实际的调度 Agent (Coordinator)
        self.dispatcher = LlmAgent(
            name="Dispatcher",
            model=self.model,
            description="意图识别与分发中心",
            instruction=self.instruction,
            sub_agents=self.sub_agents,
        )

    def _load_config(self):
        """
        加载 TOML 配置（如果存在则从 prompts.toml 读取 instruction）。
        """
        current_dir = os.path.dirname(os.path.abspath(__file__))
        prompts_path = os.path.join(current_dir, "prompts.toml")

        try:
            with open(prompts_path, "rb") as f:
                data = tomllib.load(f)
                base_instruction = data["router"]["instruction"]

                # 动态生成子 Agent 的描述信息
                agents_info = ""
                for agent in self.sub_agents:
                    # 优先使用 agent.description，如果没有则使用 name
                    try:
                        desc = agent.description
                    except AttributeError:
                        logger.warning(f"Agent {agent.name} has no description.")
                        desc = agent.name
                    agents_info += f"- 如果用户想{desc}，请选择调用 {agent.name}。\n"

                self.instruction = base_instruction.format(
                    agents_info=agents_info.strip()
                )
        except Exception as e:
            # 默认指令：明确指出其作为分发者的角色
            logger.warning(f"Failed to load config, using default instruction: {e}")
            self.instruction = (
                "你是一个智能调度中心。你的任务是分析用户的需求，"
                "并委派给最合适的子 Agent 来处理请求。"
            )

    # def register_agent(self, agent: LlmAgent):
    #     """
    #     注册一个新的子 Agent。
    #     """
    #     if agent not in self.sub_agents:
    #         self.sub_agents.append(agent)
    #         # 在 ADK 中，如果是动态添加，通常需要同步更新 dispatcher 的 sub_agents
    #         # 假设 dispatcher.sub_agents 是对 self.sub_agents 的引用或可以直接赋值
    #         self.dispatcher.sub_agents = self.sub_agents

    @staticmethod
    def get_agent(agents: List[LlmAgent], model: Optional[Any] = None) -> LlmAgent:
        return RouterAgent(agents=agents, model=model).dispatcher


agents = [time_agent, rag_agent]


root_agent = RouterAgent.get_agent(agents)
