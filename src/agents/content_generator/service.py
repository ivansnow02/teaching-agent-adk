import logging
from src.core.runner_utils import run_agent_stream_generator, run_agent_full_response
from google.adk.runners import InMemoryRunner

logger = logging.getLogger(__name__)


async def generate_courseware_stream(request, runner: InMemoryRunner):
    """
    课件生成业务流式封装。

    Args:
        request: gRPC GenerateCoursewareReq 对象
        runner: ADK Runner 实例 (已加载 lesson_generation_pipeline)
    """
    # 注入核心参数到 state，供流水线中的各级 Agent 使用
    initial_state = {
        "course_id": request.course_id,
        "chapter_id": request.chapter_id,
        "requirements": request.requirements or "按标准大纲生成详细内容",
    }

    # 用户的具体需求作为首条消息发送给 Agent
    message_text = request.requirements or "请开始为该章节生成课件计划。"

    async for event in run_agent_stream_generator(
        runner=runner,
        user_id=str(request.user_id),
        session_id=request.session_id
        or f"courseware_{request.chapter_id}_{request.user_id}",
        message_text=message_text,
        initial_state=initial_state,
        history=getattr(request, "history", None),
    ):
        yield event


async def generate_courseware(request, runner: InMemoryRunner):
    """
    非流式课件生成，用于后台任务。
    """
    initial_state = {
        "course_id": request.course_id,
        "chapter_id": request.chapter_id,
        "requirements": request.requirements or "按标准大纲生成详细内容",
    }

    # 触发词
    message_text = (
        f"开始为课程 {request.course_id} 的章节 {request.chapter_id} 生成课件。"
    )

    raw_response = await run_agent_full_response(
        runner=runner,
        user_id="system_courseware",
        session_id=f"courseware_bg_{request.chapter_id}",
        message_text=message_text,
        initial_state=initial_state,
    )

    return raw_response
