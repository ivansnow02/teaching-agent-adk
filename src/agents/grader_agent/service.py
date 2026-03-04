import logging
import json
from src.core.runner_utils import run_agent_full_response
from google.adk.runners import InMemoryRunner

logger = logging.getLogger(__name__)


async def grade_subjective(request, runner: InMemoryRunner):
    """
    主观题批改业务逻辑封装。

    Args:
        request: gRPC GradeSubjectiveReq 对象
        runner: ADK Runner 实例 (已加载 grader_agent)
    """
    # 构造初始状态，ADK 会自动填充到 instruction 的 {key} 中
    # 注意：这里的 key 必须与 definition.py 中的模板占位符一致
    initial_state = {
        "question_content": request.question_content,
        "standard_answer": request.standard_answer,
        "knowledge_points": request.knowledge_points,
        "user_answer": request.user_answer,
        "max_score": str(request.max_score),
        "course_id": request.course_id,  # 注入 context 以备工具使用（如 RAG）
    }

    # 触发词可以是简单的指令，因为具体的上下文已经在 state 里且被模板引用了
    message_text = "请开始批改并给出 JSON 结果。"

    raw_response = await run_agent_full_response(
        runner=runner,
        user_id=str(request.user_id),
        session_id=request.session_id or f"grade_{request.user_id}",
        message_text=message_text,
        initial_state=initial_state,
    )

    # 清理和解析 JSON
    try:
        # 有时 LLM 可能还是带了 Markdown，做个简单的清洗
        clean_json = raw_response.strip()
        if clean_json.startswith("```json"):
            clean_json = clean_json[7:]
        if clean_json.endswith("```"):
            clean_json = clean_json[:-3]

        result = json.loads(clean_json.strip())
        return result
    except Exception as e:
        logger.error(f"Failed to parse grader response: {raw_response}, error: {e}")
        return {
            "score": "0",
            "is_correct": 0,
            "ai_comment": f"评分系统解析失败: {str(e)}",
        }
