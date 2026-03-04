import logging
from src.core.runner_utils import run_agent_full_response
from google.adk.runners import InMemoryRunner

logger = logging.getLogger(__name__)


async def generate_course_outline(request, runner: InMemoryRunner):
    """
    课程大纲生成业务逻辑封装。

    Args:
        request: gRPC GenerateCourseOutlineReq 对象
        runner: ADK Runner 实例 (已加载 course_outline_agent)
    """
    initial_state = {
        "course_id": request.course_id,
        "topic": request.topic,
        "requirements": request.requirements or "按标准课程结构生成",
    }

    # 触发词
    message_text = f"开始为课程 {request.course_id} 生成大纲，主题为 {request.topic}。"

    raw_response = await run_agent_full_response(
        runner=runner,
        user_id="system_outline",  # 大纲生成通常是后台任务，可以使用固定前缀
        session_id=f"outline_{request.course_id}",
        message_text=message_text,
        initial_state=initial_state,
    )

    return raw_response.strip()
