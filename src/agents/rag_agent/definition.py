from typing import AsyncGenerator
from core.llm_adapter import MODEL_QWEN_FLASH, LLMAdapter
from core.prompts import load_agent_config
from google.adk.agents import (
    BaseAgent,
    InvocationContext,
    LlmAgent,
    LoopAgent,
    SequentialAgent,
)
from google.genai.types import Content, Part
from google.adk.events import Event, EventActions
from tools.rag import search_knowledge_base, add_document_to_knowledge_base
from tools.web_search import web_search
from .schema import EvaluationResult, RewriterOutput


researcher_config = load_agent_config(__file__, "researcher")
researcher = LlmAgent(
    name="researcher",
    model=LLMAdapter.get_model(MODEL_QWEN_FLASH),
    description=researcher_config["description"],
    instruction=researcher_config["instruction"],
    output_key="research_results",
    tools=[search_knowledge_base, add_document_to_knowledge_base, web_search],
)


evaluator_config = load_agent_config(__file__, "evaluator")
evaluator = LlmAgent(
    name="evaluator",
    model=LLMAdapter.get_model(),
    description=evaluator_config["description"],
    instruction=evaluator_config["instruction"],
    output_key="evaluation_report",
    output_schema=EvaluationResult,
)

rewriter_config = load_agent_config(__file__, "rewriter")
rewriter = LlmAgent(
    name="rewriter",
    model=LLMAdapter.get_model(MODEL_QWEN_FLASH),
    description=rewriter_config["description"],
    instruction=rewriter_config["instruction"],
    output_key="rewritten_query",
    output_schema=RewriterOutput,
)


class EscalationChecker(BaseAgent):
    def __init__(self, name: str = "escalation_checker"):
        super().__init__(name=name)

    async def _run_async_impl(
        self, ctx: InvocationContext
    ) -> AsyncGenerator[Event, None]:
        # 从 Session State 中读取 Evaluator 的输出
        eval_report = ctx.session.state.get("evaluation_report")
        # 逻辑：如果 Evaluator 还没运行过，或者结果是 'pass'，则跳出循环
        if eval_report and eval_report.get("grade") == "pass":
            # 发送 escalate=True 事件，通知 LoopAgent 停止循环
            yield Event(author=self.name, actions=EventActions(escalate=True))
        else:
            # 否则什么都不做，让 Loop 继续执行下一个 Agent (即 Rewriter)
            yield Event(author=self.name)


reresearcher_config = load_agent_config(__file__, "reresearcher")
reresearcher = LlmAgent(
    name="reresearcher",
    model=LLMAdapter.get_model(MODEL_QWEN_FLASH),
    description=reresearcher_config["description"],
    instruction=reresearcher_config["instruction"],
    output_key="research_results",
    tools=[search_knowledge_base, web_search],
)


class ResultPublisher(BaseAgent):
    def __init__(self, name="publisher"):
        super().__init__(name=name)

    async def _run_async_impl(self, ctx: InvocationContext):
        # 这样 SequentialAgent 的“最后一棒”就是这个 result 字符串了
        final_answer = ctx.session.state.get("research_results", "未找到结果")

        yield Event(author=self.name, content=Content(parts=[Part(text=final_answer)]))


config = load_agent_config(__file__, "rag_agent")

rag_agent = SequentialAgent(
    name="rag_agent",
    description=config["description"],
    sub_agents=[
        researcher,
        LoopAgent(
            name="research_evaluation_loop",
            max_iterations=3,
            sub_agents=[
                evaluator,
                EscalationChecker(),
                rewriter,
                reresearcher,
            ],
        ),
        ResultPublisher(),
    ],
)
