import datetime
from core.prompts import load_agent_config, render_prompt
from core import LLMAdapter
from google.adk.agents import LlmAgent
from core.llm_adapter import MODEL_QWEN_FLASH
from google.adk.tools.agent_tool import AgentTool
from tools.rag import search_knowledge_base
from tools.web_search import web_search
from tools.courseware import trigger_generate_courseware
from ..lesson_generation.definition import lesson_logic_planner

interactive_tutor_agent_config = load_agent_config(__file__, "interactive_tutor_agent")

interactive_tutor_agent = LlmAgent(
    name="interactive_tutor_agent",
    model=LLMAdapter.get_model(MODEL_QWEN_FLASH),
    description=interactive_tutor_agent_config["description"],
    instruction=render_prompt(
        interactive_tutor_agent_config["instruction"],
        current_date=datetime.datetime.now().strftime("%Y-%m-%d"),
    ),
    tools=[
        AgentTool(lesson_logic_planner),
        trigger_generate_courseware,
        search_knowledge_base,
        web_search,
    ],
    output_key="conversation_history",
)
