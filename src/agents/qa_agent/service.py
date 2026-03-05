import logging
from src.core.runner_utils import run_agent_stream_generator
from google.adk.runners import InMemoryRunner

logger = logging.getLogger(__name__)


async def ask_question_stream(request, runner: InMemoryRunner):
    """
    问答业务流式封装。

    Args:
        request: gRPC AskQuestionReq 对象
        runner: ADK Runner 实例 (已加载 qa_agent)
    """
    # 注入 course_id 到 state，RAG 工具和 Agent 指令都会用到
    initial_state = {
        "course_id": request.course_id,
    }

    # QA 通常是直接透传用户的 question
    message_text = request.question

    async for event in run_agent_stream_generator(
        runner=runner,
        user_id=str(request.user_id),
        session_id=request.session_id or f"qa_{request.user_id}",
        message_text=message_text,
        initial_state=initial_state,
        history=getattr(request, "history", None),
    ):
        yield event
