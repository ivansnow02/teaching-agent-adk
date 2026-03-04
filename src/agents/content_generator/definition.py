import datetime
import logging
from typing import AsyncGenerator

from agents.content_generator.schema import (
    ChapterPlan,
    SingleSectionResult,
    PedagogicalFeedback,
)
from core.prompts import load_agent_config, render_prompt
from core import LLMAdapter
from google.adk.agents import LlmAgent, LoopAgent, SequentialAgent, BaseAgent
from core.llm_adapter import MODEL_QWEN_FLASH
from google.adk.planners import PlanReActPlanner
from google.adk.tools.agent_tool import AgentTool
from ..rag_agent.definition import rag_agent
from google.genai.types import Content, Part
from tools.rag import search_knowledge_base
from tools.web_search import web_search
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from .. import logger

lesson_logic_planner_config = load_agent_config(__file__, "lesson_logic_planner")

lesson_logic_planner = LlmAgent(
    model=LLMAdapter.get_model(MODEL_QWEN_FLASH),
    name="lesson_logic_planner",
    description=lesson_logic_planner_config["description"],
    instruction=lesson_logic_planner_config["instruction"],
    output_schema=ChapterPlan,
    tools=[AgentTool(rag_agent)],
    output_key="current_chapter_plan",
)


# === 1. Single Section Writer ===
single_section_writer_config = load_agent_config(__file__, "single_section_writer")
single_section_writer = LlmAgent(
    model=LLMAdapter.get_model(MODEL_QWEN_FLASH),
    planner=PlanReActPlanner(),
    name="single_section_writer",
    description=single_section_writer_config["description"],
    instruction=single_section_writer_config["instruction"],
    output_key="latest_section_content",
    output_schema=SingleSectionResult,
    include_contents="none",
    tools=[search_knowledge_base, web_search],
)

# === 2. Pedagogical Evaluator ===
pedagogical_evaluator_config = load_agent_config(__file__, "pedagogical_evaluator")
pedagogical_evaluator = LlmAgent(
    model=LLMAdapter.get_model(MODEL_QWEN_FLASH),
    name="pedagogical_evaluator",
    description=pedagogical_evaluator_config["description"],
    instruction=pedagogical_evaluator_config["instruction"],
    output_key="lesson_evaluation",
    include_contents="none",
    output_schema=PedagogicalFeedback,
)


class EscalationChecker(BaseAgent):
    """
    检查教学评估结果。如果评估通过 (grade='pass')，则触发升级(escalate)以终止循环。
    """

    def __init__(self, name: str = "escalation_checker"):
        super().__init__(name=name)

    async def _run_async_impl(
        self, ctx: InvocationContext
    ) -> AsyncGenerator[Event, None]:
        # 1. 从 session state 中获取评估结果
        # 注意：这里的 key "lesson_evaluation" 必须与 pedagogical_evaluator 的 output_key 一致
        evaluation = ctx.session.state.get("lesson_evaluation")

        # 2. 简单的防御性编程：如果还没评估过，或者数据为空，就默认继续循环
        if not evaluation:
            logging.warning(f"[{self.name}] 未找到评估结果，继续循环。")
            yield Event(author=self.name)
            return

        # 3. 获取评分 (兼容 Pydantic 对象或 Dict 字典模式)
        # 因为我们定义了 output_schema=PedagogicalFeedback，通常这里是对象
        grade = getattr(evaluation, "grade", None)
        if grade is None and isinstance(evaluation, dict):
            grade = evaluation.get("grade")

        # 4. 判断逻辑
        if grade == "pass":
            logging.info(f"[{self.name}] 评估通过 (Pass)。正在终止循环...")
            # === 核心逻辑 ===
            # actions=EventActions(escalate=True) 会告诉父级 LoopAgent：
            # "我的任务完成了，不要再执行后面的 Agent 了，也不要再开启下一次迭代了。"
            yield Event(author=self.name, actions=EventActions(escalate=True))
        else:
            logging.info(f"[{self.name}] 评估未通过 (Fail)。继续进入修正流程...")
            # 发送一个普通事件，LoopAgent 会自然地继续执行列表中的下一个 Agent (content_refiner)
            yield Event(author=self.name)


# === 3. Single Section Refiner ===
single_section_refiner_config = load_agent_config(__file__, "single_section_refiner")
single_section_refiner = LlmAgent(
    model=LLMAdapter.get_model(MODEL_QWEN_FLASH),
    planner=PlanReActPlanner(),
    name="single_section_refiner",
    description=single_section_refiner_config["description"],
    instruction=single_section_refiner_config["instruction"],
    include_contents="none",
    output_key="latest_section_content",
    output_schema=SingleSectionResult,
    tools=[search_knowledge_base, web_search],
)
section_formatter_config = load_agent_config(__file__, "section_formatter")
section_formatter = LlmAgent(
    model=LLMAdapter.get_model(),
    name="section_formatter",
    description=section_formatter_config["description"],
    instruction=section_formatter_config["instruction"],
    include_contents="none",
    output_key="latest_section_content",
    output_schema=SingleSectionResult,
)


# === 4. Batch Processor (The Orchestrator) ===
class ChapterBatchProcessor(BaseAgent):
    """
    核心编排器：
    1. 读取大纲。
    2. 遍历每个小节 (Section)。
    3. 针对每个小节，依次调用 Writer -> Evaluator -> Refiner (如有需要)。
    4. 将生成好的每一节调用 report_composer 进行组合。
    """

    writer_agent: LlmAgent
    evaluator_agent: LlmAgent
    refiner_agent: LlmAgent
    formatter_agent: LlmAgent
    loop_agent: LoopAgent

    model_config = {"arbitrary_types_allowed": True}

    def __init__(
        self,
        name: str,
        writer_agent: LlmAgent,
        evaluator_agent: LlmAgent,
        refiner_agent: LlmAgent,
        formatter_agent: LlmAgent,
    ):
        loop_agent: LoopAgent = LoopAgent(
            name="section_processing_loop",
            max_iterations=2,
            sub_agents=[
                evaluator_agent,
                EscalationChecker(),
                refiner_agent,
            ],
        )

        sub_agent_list = [writer_agent, loop_agent, formatter_agent]

        super().__init__(
            name=name,
            writer_agent=single_section_writer,
            evaluator_agent=pedagogical_evaluator,
            refiner_agent=single_section_refiner,
            formatter_agent=section_formatter,
            loop_agent=loop_agent,
            sub_agents=sub_agent_list,
        )

    async def _run_async_impl(
        self, ctx: InvocationContext
    ) -> AsyncGenerator[Event, None]:
        logger.info(f"{self.name}: Starting Chapter Batch Processing.")

        current_plan = ctx.session.state.get("current_chapter_plan")
        logger.info(f"Current Chapter Plan: {current_plan}")

        if isinstance(current_plan, dict):
            sections = current_plan.get("sections", [])
        else:
            sections = getattr(current_plan, "sections", [])
        all_sections_completed = []

        logger.info(f"Total sections to process: {len(sections)}")
        for idx, section in enumerate(sections):
            logger.info(f"Processing section {idx + 1}/{len(sections)}: {section}")

            # 更新上下文状态
            ctx.session.state["current_active_section"] = section

            async for event in self.writer_agent.run_async(ctx):
                yield event

            async for event in self.loop_agent.run_async(ctx):
                yield event

            async for event in self.formatter_agent.run_async(ctx):
                yield event

            # 收集本节结果
            latest_section_content = ctx.session.state.get("latest_section_content")
            all_sections_completed.append(latest_section_content)
            logger.info(f"Completed section {idx + 1}/{len(sections)}.")
        ctx.session.state["all_sections_completed"] = all_sections_completed
        logger.info(f"{self.name}: Completed Chapter Batch Processing.")
        yield Event(
            author=self.name,
            content=Content(parts=[Part(text="Chapter batch processing completed.")]),
        )


# === 5. Document Stitcher ===
class DocumentStitcher(BaseAgent):
    """
    将 list[SingleSectionResult] 拼接成一个长 Markdown 字符串。
    """

    def __init__(self, name="document_stitcher"):
        super().__init__(name=name)

    async def _run_async_impl(
        self, ctx: InvocationContext
    ) -> AsyncGenerator[Event, None]:
        state = ctx.session.state
        sections_data = state.get("all_sections_completed", [])
        plan = state.get("current_chapter_plan")

        if isinstance(plan, dict):
            plan_title = plan.get("chapter_title", "Lesson Plan")
            target_audience = plan.get("target_audience", "N/A")
            learning_goals = plan.get("learning_goals", "N/A")
        else:
            plan_title = (
                getattr(plan, "chapter_title", "Lesson Plan") if plan else "Lesson Plan"
            )
            target_audience = getattr(plan, "target_audience", "N/A") if plan else "N/A"
            learning_goals = getattr(plan, "learning_goals", "N/A") if plan else "N/A"

        # 1. 生成文档头
        full_doc = f"# {plan_title}\n\n"
        if plan:
            full_doc += f"**目标受众**: {target_audience}\n"
            full_doc += f"**学习目标**: {learning_goals}\n\n---\n\n"

        # 2. 拼接每一节
        for sec in sections_data:
            if isinstance(sec, dict):
                content = sec.get("content_markdown", "")
                title = sec.get("section_title", "Untitled Section")
            else:
                content = getattr(sec, "content_markdown", "")
                title = getattr(sec, "section_title", "Untitled Section")

            full_doc += f"## {title}\n\n"
            full_doc += content + "\n\n"

        # 3. 存入最终结果
        state["final_report"] = full_doc
        yield Event(author=self.name, content=Content(parts=[Part(text=full_doc)]))


# 实例化自定义的处理器
batch_processor = ChapterBatchProcessor(
    name="chapter_batch_processor",
    writer_agent=single_section_writer,
    evaluator_agent=pedagogical_evaluator,
    refiner_agent=single_section_refiner,
    formatter_agent=section_formatter,
)

# 实例化拼接器
stitcher = DocumentStitcher()

lesson_generation_pipeline_config = load_agent_config(
    __file__, "lesson_generation_pipeline"
)
# New Pipeline
lesson_generation_pipeline = SequentialAgent(
    name="lesson_generation_pipeline",
    description=lesson_generation_pipeline_config["description"],
    sub_agents=[lesson_logic_planner, batch_processor, stitcher],
)

interactive_tutor_agent_config = load_agent_config(__file__, "interactive_tutor_agent")
interactive_tutor_agent = LlmAgent(
    name="interactive_tutor_agent",
    model=LLMAdapter.get_model(MODEL_QWEN_FLASH),
    description=interactive_tutor_agent_config["description"],
    instruction=render_prompt(
        interactive_tutor_agent_config["instruction"],
        current_date=datetime.datetime.now().strftime("%Y-%m-%d"),
    ),
    sub_agents=[lesson_generation_pipeline],
    tools=[
        AgentTool(lesson_logic_planner),
        search_knowledge_base,
        web_search,
    ],
    output_key="conversation_history",
)
