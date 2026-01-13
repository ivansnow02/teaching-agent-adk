from core.llm_adapter import LLMAdapter
from core.prompts import load_agent_config
from tools.base import get_current_time
from google.adk.agents import Agent
from google.adk.agents import LlmAgent

config = load_agent_config(__file__, "time_agent")

time_agent: LlmAgent = Agent(
    name="time_agent",
    model=LLMAdapter.get_model(),
    description="获取当前时间",
    instruction=config["instruction"],
    tools=[get_current_time],
)
