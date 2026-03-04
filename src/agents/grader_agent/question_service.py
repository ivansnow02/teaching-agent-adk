import logging
import json
from src.core.runner_utils import run_agent_full_response
from google.adk.runners import InMemoryRunner

logger = logging.getLogger(__name__)


async def generate_questions(request, runner: InMemoryRunner):
    """
    智能出题业务逻辑封装。

    Args:
        request: gRPC GenerateQuestionsReq 对象
        runner: ADK Runner 实例 (已加载 question_agent)
    """
    initial_state = {
        "course_id": request.course_id,
        "chapter_id": request.chapter_id,
        "knowledge_points": request.knowledge_points,
        "count": str(request.count),
        "type": str(request.type),
        "difficulty": str(request.difficulty),
    }

    # 针对 question_agent 的触发词
    message_text = "请开始出题并以 JSON 数组格式返回。"

    raw_response = await run_agent_full_response(
        runner=runner,
        user_id="system_question",
        session_id=f"gen_ques_{request.course_id}_{request.chapter_id}",
        message_text=message_text,
        initial_state=initial_state,
    )

    # 清理和解析 JSON
    try:
        clean_json = raw_response.strip()
        if clean_json.startswith("```json"):
            clean_json = clean_json[7:]
        if clean_json.endswith("```"):
            clean_json = clean_json[:-3]

        result = json.loads(clean_json.strip())
        return result
    except Exception as e:
        logger.error(
            f"Failed to parse question generation response: {raw_response}, error: {e}"
        )
        return []
