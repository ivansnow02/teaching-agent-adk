from core.llm_adapter import LLMAdapter
from core.prompts import load_agent_config
from google.adk.agents import Agent, LlmAgent
from tools.rag import search_knowledge_base


config = load_agent_config(__file__, "rag_agent")

rag_agent: LlmAgent = Agent(
    name="rag_agent",
    model=LLMAdapter.get_model(),
    description=config["description"],
    instruction=config["instruction"],
    tools=[search_knowledge_base]
)
