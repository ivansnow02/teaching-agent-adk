from core.llm_adapter import LLMAdapter
from tools.base import get_current_time
from google.adk.agents import Agent
from google.adk.agents import LlmAgent

time_agent: LlmAgent = Agent(
    name="time_agent",
    model=LLMAdapter.get_model(),
    description="获取当前时间",
    instruction="你是一个非常有用的助手，可以获取当前的时间信息。",
    tools=[get_current_time],
)

