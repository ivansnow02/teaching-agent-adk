from core.llm_adapter import LLMAdapter
from core.prompts import load_agent_config
from google.adk.tools.agent_tool import AgentTool
from ..rag_agent.definition import rag_agent
from google.adk.agents import Agent
from google.adk.agents import LlmAgent

config = load_agent_config(__file__, "qa_agent")

# 使用 ADK 状态模板语法 {course_id} 标明当前课程上下文
instruction_template = (
    config["instruction"]
    + """

## 当前上下文：
- 课程 ID: {course_id}
"""
)

qa_agent: LlmAgent = Agent(
    name="qa_agent",
    model=LLMAdapter.get_model(),
    description=config["description"],
    instruction=instruction_template,
    tools=[AgentTool(rag_agent)],
)
