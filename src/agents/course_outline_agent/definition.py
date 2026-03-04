from core.llm_adapter import LLMAdapter
from core.prompts import load_agent_config
from google.adk.agents import Agent
from google.adk.agents import LlmAgent

config = load_agent_config(__file__, "course_outline_agent")

# 使用 ADK 状态模板语法 {key} 接收输入
instruction_template = (
    config["instruction"]
    + """

## 大纲要求：
- 课程 ID: {course_id}
- 课程主题: {topic}
- 额外要求: {requirements}
"""
)

course_outline_agent: LlmAgent = Agent(
    name="course_outline_agent",
    model=LLMAdapter.get_model(),
    description=config["description"],
    instruction=instruction_template,
)
