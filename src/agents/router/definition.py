from typing import List, Optional, Any
from core.llm_adapter import LLMAdapter
from core.prompts import PromptTemplate, load_agent_config
from google.adk.agents import LlmAgent
from ..time_agent.definition import time_agent
from ..qa_agent.definition import qa_agent
from ..content_generator.definition import interactive_tutor_agent
import logging

logger = logging.getLogger("agents")


class RouterAgent:
    """
    RouterAgent 采用 ADK 官方推荐的 Coordinator/Dispatcher 模式。
    通过 LlmAgent 的 sub_agents 属性实现自动委派。
    """

    def __init__(self, agents: List, model: Optional[Any] = None):
        """
        初始化 RouterAgent (Coordinator)。

        Args:
            agents: 子 Agent 列表。
            model: 使用的模型实例。
        """
        self.sub_agents: List = agents
        # 允许在外部传入模型，否则使用全局适配器
        self.model = model or LLMAdapter.get_model()
        self.config: dict = {}

        # 1. 加载配置
        self._load_config()

        # 2. 创建实际的调度 Agent (Coordinator)
        self.dispatcher = LlmAgent(
            name="Dispatcher",
            model=self.model,
            description=self.config["description"],
            instruction=self.instruction,
            sub_agents=self.sub_agents,
        )

    def _load_config(self):
        """
        加载 TOML 配置（如果存在则从 prompts.toml 读取 instruction）。
        """
        try:
            config = load_agent_config(__file__, "router")
            base_instruction = config["instruction"]
            self.config = config

            # 准备渲染数据
            agents_data = []
            for agent in self.sub_agents:
                try:
                    desc = agent.description
                except AttributeError:
                    logger.warning(f"Agent {agent.name} has no description.")
                    desc = agent.name

                agents_data.append({"name": agent.name, "desc": desc})

            # 使用 PromptTemplate 渲染
            self.instruction = PromptTemplate(template_str=base_instruction).render(
                agents=agents_data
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


agents = [time_agent, qa_agent, interactive_tutor_agent]


root_agent = RouterAgent.get_agent(agents)
