from core.llm_adapter import LLMAdapter
from core.prompts import load_agent_config
from google.adk.agents import Agent
from google.adk.agents import LlmAgent

config = load_agent_config(__file__, "grader_agent")

grader_agent: LlmAgent = Agent(
    name="grader_agent",
    model=LLMAdapter.get_model(),
    description=config["description"],
    instruction=config["instruction"],
)
