from typing import AsyncGenerator
from core.llm_adapter import LLMAdapter
from core.prompts import load_agent_config
from google.adk.agents import Agent, BaseAgent, InvocationContext, LlmAgent, LoopAgent
from google.adk.events import Event, EventActions
from tools.rag import search_knowledge_base
from .schema import EvaluationResult, RewriterOutput


researcher_config = load_agent_config(__file__, "researcher")
researcher = LlmAgent(
    name="researcher",
    model=LLMAdapter.get_model(),
    description=researcher_config["description"],
    instruction=researcher_config["instruction"],
    output_key="research_results",
    tools=[search_knowledge_base],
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
    model=LLMAdapter.get_model(),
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


config = load_agent_config(__file__, "rag_agent")

rag_agent = LoopAgent(
    name="rag_agent",
    description=config["description"],
    max_iterations=3,  # 防止死循环，最多尝试 3 次
    sub_agents=[
        researcher,  # Step 1: 执行搜索
        evaluator,  # Step 2: 评估结果
        EscalationChecker(),  # Step 3: 判断是否通过 (通过则退出循环)
        rewriter,  # Step 4: 未通过则重写 (然后 Loop 回到 Step 1)
    ],
)
