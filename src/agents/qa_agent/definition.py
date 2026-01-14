from core.llm_adapter import LLMAdapter
from core.prompts import load_agent_config
from google.adk.tools.agent_tool import AgentTool
from ..rag_agent.definition import rag_agent
from google.adk.agents import Agent
from google.adk.agents import LlmAgent

config = load_agent_config(__file__, "qa_agent")

qa_agent: LlmAgent = Agent(
    name="qa_agent",
    model=LLMAdapter.get_model(),
    description=config["description"],
    instruction=config["instruction"],
    tools=[AgentTool(rag_agent)],
)
