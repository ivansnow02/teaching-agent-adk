import grpc
import logging
import os
import agent_pb2
import agent_pb2_grpc

logger = logging.getLogger(__name__)


async def trigger_generate_courseware(
    course_id: int, chapter_id: int, requirements: str, user_id: int = 0
) -> str:
    """
    触发异步课件生成流水线。

    Args:
        course_id: 课程 ID
        chapter_id: 章节 ID
        requirements: 生成要求
        user_id: 用户 ID

    Returns:
        str: 任务 ID
    """
    grpc_port = os.getenv("GRPC_PORT", "50052")
    target = f"localhost:{grpc_port}"

    logger.info(f"Triggering GenerateCourseware via gRPC to {target}")

    try:
        # grpc.aio is definitely available in the environment but sometimes missed by linters
        async with grpc.aio.insecure_channel(target) as channel:  # type: ignore
            stub = agent_pb2_grpc.AgentServiceStub(channel)
            request = agent_pb2.GenerateCoursewareReq(  # type: ignore
                course_id=course_id,
                chapter_id=chapter_id,
                requirements=requirements,
                user_id=user_id,
            )
            response = await stub.GenerateCourseware(request)
            return str(response.task_id)
    except Exception as e:
        logger.error(f"Failed to trigger GenerateCourseware: {e}")
        return f"Error: {str(e)}"
