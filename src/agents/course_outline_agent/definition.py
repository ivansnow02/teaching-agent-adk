from core.llm_adapter import LLMAdapter
from core.prompts import load_agent_config
from google.adk.agents import Agent
from google.adk.agents import LlmAgent

config = load_agent_config(__file__, "course_outline_agent")

course_outline_agent: LlmAgent = Agent(
    name="course_outline_agent",
    model=LLMAdapter.get_model(),
    description=config["description"],
    instruction=config["instruction"],
)
