from core.llm_adapter import LLMAdapter
from google.adk.agents import LlmAgent, Agent
from core.prompts import load_agent_config
import logging

config = load_agent_config(__file__, "grader_agent")

# 使用 ADK 状态模板语法 {key} 接收输入
instruction_template = (
    config["instruction"]
    + """

## 批改详情：
- 题目内容: {question_content}
- 标准答案: {standard_answer}
- 知识点: {knowledge_points}
- 学生作答: {user_answer}
- 满分: {max_score}
"""
)

grader_agent: LlmAgent = Agent(
    name="grader_agent",
    model=LLMAdapter.get_model(),
    description=config["description"],
    instruction=instruction_template,
)

# 新增：智能出题 Agent
question_instruction = """
你是一名教育专家。请根据传入的参数生成高质量的题目。
输出格式要求：
- 纯 JSON 数组，每个元素包含：title, options (如有), answer, analysis, difficulty, type。
- 不要包含 Markdown 代码块。

## 出题参数：
- 课程 ID: {course_id}
- 章节 ID: {chapter_id}
- 知识点: {knowledge_points}
- 题目数量: {count}
- 题目类型: {type} (1=单选 2=多选 3=判断 4=主观)
- 难度: {difficulty} (1=简单 2=中等 3=困难)
"""

question_agent: LlmAgent = Agent(
    name="question_agent",
    model=LLMAdapter.get_model(),
    description="负责根据知识点和章节生成题目。",
    instruction=question_instruction,
)
