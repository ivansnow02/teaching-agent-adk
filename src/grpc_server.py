"""
gRPC Microservice for Teaching Agent

实现 agent.proto 中定义的 AgentService。
使用 grpc.aio (asyncio 原生) 以兼容 ADK 的异步 InMemoryRunner。

## Agent 映射
- GradeSubjective           -> grader_agent
- EmbedMaterial             -> rag_engine (异步后台 + Redis 状态)
- GetEmbedStatus            -> Redis embed:status:{material_id}
- AskQuestion               -> qa_runner (单次)
- AskQuestionStream         -> qa_runner (多轮流式，session_id)
- GenerateQuestions         -> grader_runner (root_agent 路由)
- GenerateCourseOutline     -> outline_runner (异步 task_id)
- GenerateCourseware        -> courseware_runner (异步 task_id)
- GenerateCoursewareStream  -> courseware_runner (多轮流式，session_id)
- GetTaskStatus             -> Redis grpc:task:{task_id}

## 多轮对话
流式 RPC 通过 session_id 维护多轮上下文：
  - 客户端不传 session_id -> 服务端生成新 UUID，在首帧 StreamDelta.session_id 返回
  - 客户端传 session_id  -> 复用已有 ADK session，Agent 能读到历史对话

## Redis Key 规范
  - grpc:task:{task_id}         Hash: status/result/message  TTL 3600s
  - embed:status:{material_id}  Hash: status/message          TTL 3600s
"""

import asyncio
import json
import logging
import os
import uuid
import tomllib
from typing import AsyncGenerator

import grpc
import redis.asyncio as aioredis
from dotenv import load_dotenv
from google.adk.runners import InMemoryRunner

import agent_pb2
import agent_pb2_grpc

from agents.grader_agent import service as grader_service
from agents.grader_agent import question_service
from agents.qa_agent import service as qa_service
from agents.content_generator import service as content_service
from agents.course_outline_agent import service as outline_service

from agents.grader_agent.definition import grader_agent, question_agent
from agents.qa_agent.definition import qa_agent
from agents.course_outline_agent.definition import course_outline_agent
from agents.lesson_generation.definition import (
    lesson_generation_pipeline,
)
from agents.interactive_tutor.definition import (
    interactive_tutor_agent,
)
from rag_engine.main import RAGEngine

# ---------------------------------------------------------------------------
# 初始化
# ---------------------------------------------------------------------------

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# 读取配置
# ---------------------------------------------------------------------------

CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.toml")
if not os.path.exists(CONFIG_PATH):
    CONFIG_PATH = "config.toml"

try:
    with open(CONFIG_PATH, "rb") as f:
        config = tomllib.load(f)
except Exception as e:
    logger.warning(f"Could not load config.toml: {e}. Using defaults.")
    config = {}

GRPC_PORT = config.get("server", {}).get("port") or int(os.getenv("GRPC_PORT", "50051"))
REDIS_URL = config.get("redis", {}).get("url") or os.getenv(
    "REDIS_URL", "redis://localhost:6379/0"
)
RAG_DATA_PATH = config.get("rag", {}).get("data_path") or os.getenv(
    "RAG_DATA_PATH", "./data"
)

TASK_KEY_PREFIX = "grpc:task:"
EMBED_KEY_PREFIX = "embed:status:"
TASK_TTL = 3600  # 1 小时


# ---------------------------------------------------------------------------
# Redis 工具函数
# ---------------------------------------------------------------------------


async def _redis_set_task(
    redis: aioredis.Redis,
    task_id: str,
    status: int,
    result: str = "",
    message: str = "",
    key_prefix: str = TASK_KEY_PREFIX,
) -> None:
    key = f"{key_prefix}{task_id}"
    await redis.hset(
        key, mapping={"status": str(status), "result": result, "message": message}
    )
    await redis.expire(key, TASK_TTL)


async def _redis_get_task(
    redis: aioredis.Redis, task_id: str, key_prefix: str = TASK_KEY_PREFIX
) -> dict[str, str] | None:
    key = f"{key_prefix}{task_id}"
    data = await redis.hgetall(key)
    if not data:
        return None
    return {k.decode(): v.decode() for k, v in data.items()}


# ---------------------------------------------------------------------------
# ADK Session 工具函数
# ---------------------------------------------------------------------------


# 注意：大部分会话管理已下沉到 runner_utils 和 service 层。
# 此处仅保留最基础的 ID 解析逻辑。
def _resolve_session_id(provided: str) -> tuple[str, bool]:
    """
    解析 session_id。
    返回 (session_id, is_new)：
      is_new=True  表示服务端新建，需要在首帧返回给客户端。
    """
    if not provided:
        return uuid.uuid4().hex, True
    return provided, False


# ---------------------------------------------------------------------------
# Servicer 实现
# ---------------------------------------------------------------------------


class AgentServiceServicer(agent_pb2_grpc.AgentServiceServicer):
    """
    实现 AgentService 所有 RPC。

    - grader_runner:     专用于主观题批改
    - question_runner:   专用于智能出题
    - qa_runner:         专用于 RAG 问答（多轮）
    - outline_runner:    专用于课程大纲生成
    - tutor_runner:      专用于交互式课件规划（interactive_tutor_agent，多轮流式）
    - courseware_runner: 专用于全量课件生成（lesson_generation_pipeline，后台异步）
    - rag_engine:        向量化与检索
    - redis:             异步任务状态 & embed 状态
    """

    def __init__(
        self,
        grader_runner: InMemoryRunner,
        question_runner: InMemoryRunner,
        qa_runner: InMemoryRunner,
        outline_runner: InMemoryRunner,
        tutor_runner: InMemoryRunner,
        courseware_runner: InMemoryRunner,
        rag_engine: RAGEngine,
        redis: aioredis.Redis,
    ):
        self.grader_runner = grader_runner
        self.question_runner = question_runner
        self.qa_runner = qa_runner
        self.outline_runner = outline_runner
        self.tutor_runner = tutor_runner
        self.courseware_runner = courseware_runner
        self.rag_engine = rag_engine
        self.redis = redis

    # ------------------------------------------------------------------
    # 判卷
    # ------------------------------------------------------------------

    async def GradeSubjective(
        self,
        request: agent_pb2.GradeSubjectiveReq,
        context: grpc.aio.ServicerContext,
    ) -> agent_pb2.GradeSubjectiveRes:
        logger.info(
            f"GradeSubjective: record_id={request.record_id}, question_id={request.question_id}"
        )

        try:
            # 业务下沉到 grader_service
            data = await grader_service.grade_subjective(request, self.grader_runner)

            return agent_pb2.GradeSubjectiveRes(
                question_id=request.question_id,
                score=str(data.get("score", "0")),
                is_correct=int(data.get("is_correct", 0)),
                ai_comment=data.get("ai_comment", ""),
            )

        except Exception as e:
            logger.exception(f"GradeSubjective ERROR: {e}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return agent_pb2.GradeSubjectiveRes(question_id=request.question_id)

    # ------------------------------------------------------------------
    # 课件向量化（异步后台 + Redis 状态）
    # ------------------------------------------------------------------

    async def EmbedMaterial(
        self,
        request: agent_pb2.EmbedMaterialReq,
        context: grpc.aio.ServicerContext,
    ) -> agent_pb2.EmbedMaterialRes:
        logger.info(
            f"EmbedMaterial: material_id={request.material_id}, url={request.url}"
        )
        task_id = str(request.material_id)

        # 立即标记为处理中
        await _redis_set_task(
            self.redis, task_id, status=1, message="处理中", key_prefix=EMBED_KEY_PREFIX
        )

        # 后台异步向量化
        asyncio.create_task(self._run_embed_material(task_id, request))

        return agent_pb2.EmbedMaterialRes(accepted=True, task_id=task_id)

    async def _run_embed_material(
        self, task_id: str, request: agent_pb2.EmbedMaterialReq
    ) -> None:
        try:
            await asyncio.to_thread(
                self.rag_engine.ingest_document,
                request.url,
                course_id=str(request.course_id),
                source_name=request.title or request.url,
            )
            await _redis_set_task(
                self.redis,
                task_id,
                status=2,
                message="已完成",
                key_prefix=EMBED_KEY_PREFIX,
            )
            logger.info(f"EmbedMaterial {task_id} completed.")
        except Exception as e:
            logger.exception(f"EmbedMaterial {task_id} failed.")
            await _redis_set_task(
                self.redis,
                task_id,
                status=3,
                message=str(e),
                key_prefix=EMBED_KEY_PREFIX,
            )

    async def GetEmbedStatus(
        self,
        request: agent_pb2.GetEmbedStatusReq,
        context: grpc.aio.ServicerContext,
    ) -> agent_pb2.GetEmbedStatusRes:
        logger.info(f"GetEmbedStatus: material_id={request.material_id}")
        data = await _redis_get_task(
            self.redis, str(request.material_id), key_prefix=EMBED_KEY_PREFIX
        )
        if data is None:
            # 未提交过，视为未处理
            return agent_pb2.GetEmbedStatusRes(ai_status=0, message="未处理")
        return agent_pb2.GetEmbedStatusRes(
            ai_status=int(data.get("status", 0)),
            message=data.get("message", ""),
        )

    # ------------------------------------------------------------------
    # 智能助教 RAG — 非流式
    # ------------------------------------------------------------------

    async def AskQuestion(
        self,
        request: agent_pb2.AskQuestionReq,
        context: grpc.aio.ServicerContext,
    ) -> agent_pb2.AskQuestionRes:
        logger.info(f"AskQuestion: user_id={request.user_id}, topic={request.question}")

        try:
            # 业务下沉
            response_text = ""
            async for event in qa_service.ask_question_stream(request, self.qa_runner):
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if hasattr(part, "text") and part.text:
                            response_text += part.text

            return agent_pb2.AskQuestionRes(answer=response_text)

        except Exception as e:
            logger.exception("AskQuestion ERROR")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return agent_pb2.AskQuestionRes()

    # ------------------------------------------------------------------
    # 智能助教 RAG — 流式 + 多轮
    # ------------------------------------------------------------------

    async def AskQuestionStream(
        self,
        request: agent_pb2.AskQuestionReq,
        context: grpc.aio.ServicerContext,
    ) -> AsyncGenerator[agent_pb2.StreamDelta, None]:
        logger.info(
            f"AskQuestionStream: user_id={request.user_id}, topic={request.question}"
        )

        try:
            session_id, is_new = _resolve_session_id(request.session_id)
            # 更新 request 对象以便 service 层使用 resolve 后的 id
            request.session_id = session_id

            first_frame = True
            async for event in qa_service.ask_question_stream(request, self.qa_runner):
                if first_frame:
                    yield agent_pb2.StreamDelta(
                        delta=event.content.parts[0].text
                        if event.content and event.content.parts
                        else "",
                        finished=False,
                        session_id=session_id if is_new else None,
                    )
                    first_frame = False
                elif event.content and event.content.parts:
                    for part in event.content.parts:
                        if hasattr(part, "text") and part.text:
                            yield agent_pb2.StreamDelta(delta=part.text, finished=False)

            yield agent_pb2.StreamDelta(finished=True)

        except Exception as e:
            logger.exception("AskQuestionStream ERROR")
            yield agent_pb2.StreamDelta(delta=f"\n[问答失败: {str(e)}]", finished=True)

    # ------------------------------------------------------------------
    # 智能生成 — GenerateQuestions（使用 grader_runner 暂时路由）
    # ------------------------------------------------------------------

    async def GenerateQuestions(
        self,
        request: agent_pb2.GenerateQuestionsReq,
        context: grpc.aio.ServicerContext,
    ) -> agent_pb2.GenerateTaskRes:
        task_id = _new_task_id()
        logger.info(
            f"GenerateQuestions: task_id={task_id}, course_id={request.course_id}"
        )
        await _redis_set_task(self.redis, task_id, status=0, message="处理中")
        asyncio.create_task(self._run_generate_questions(task_id, request))
        return agent_pb2.GenerateTaskRes(task_id=task_id)

    async def _run_generate_questions(
        self, task_id: str, request: agent_pb2.GenerateQuestionsReq
    ) -> None:
        try:
            # 业务下沉
            # 注意：此处 GenerateQuestionsReq 是异步任务的一部分
            questions = await question_service.generate_questions(
                request, self.grader_runner
            )

            await _redis_set_task(
                self.redis,
                task_id,
                status=2,
                result=json.dumps(questions, ensure_ascii=False),
            )
        except Exception as e:
            logger.exception(f"GenerateQuestions Task ERROR: {e}")
            await _redis_set_task(self.redis, task_id, status=3, message=str(e))

    # ------------------------------------------------------------------
    # 智能生成 — GenerateCourseOutline（异步 task_id）
    # ------------------------------------------------------------------

    async def GenerateCourseOutline(
        self,
        request: agent_pb2.GenerateCourseOutlineReq,
        context: grpc.aio.ServicerContext,
    ) -> agent_pb2.GenerateTaskRes:
        task_id = _new_task_id()
        logger.info(f"GenerateCourseOutline: task_id={task_id}")
        await _redis_set_task(self.redis, task_id, status=0, message="处理中")
        asyncio.create_task(self._run_generate_outline(task_id, request))
        return agent_pb2.GenerateTaskRes(task_id=task_id)

    async def _run_generate_outline(
        self, task_id: str, request: agent_pb2.GenerateCourseOutlineReq
    ) -> None:
        try:
            # 业务下沉
            outline = await outline_service.generate_course_outline(
                request, self.outline_runner
            )

            await _redis_set_task(self.redis, task_id, status=2, result=outline)
        except Exception as e:
            logger.exception(f"GenerateOutline Task ERROR: {e}")
            await _redis_set_task(self.redis, task_id, status=3, message=str(e))

    # ------------------------------------------------------------------
    # 智能生成 — GenerateCourseware（异步 task_id，interactive_tutor_agent）
    # ------------------------------------------------------------------

    async def GenerateCourseware(
        self,
        request: agent_pb2.GenerateCoursewareReq,
        context: grpc.aio.ServicerContext,
    ) -> agent_pb2.GenerateTaskRes:
        task_id = _new_task_id()
        logger.info(
            f"GenerateCourseware: task_id={task_id}, chapter_id={request.chapter_id}"
        )
        await _redis_set_task(self.redis, task_id, status=0, message="处理中")
        asyncio.create_task(self._run_generate_courseware_async(task_id, request))
        return agent_pb2.GenerateTaskRes(task_id=task_id)

    async def _run_generate_courseware_async(
        self, task_id: str, request: agent_pb2.GenerateCoursewareReq
    ) -> None:
        try:
            # 业务下沉
            result_text = await content_service.generate_courseware(
                request, self.courseware_runner
            )
            await _redis_set_task(
                self.redis, task_id, status=2, result=result_text, message="已完成"
            )
            logger.info(f"GenerateCourseware task {task_id} completed.")
        except Exception as e:
            logger.exception(f"GenerateCourseware task {task_id} failed.")
            await _redis_set_task(self.redis, task_id, status=3, message=str(e))

    # ------------------------------------------------------------------
    # 流式生成课件 — 多轮（interactive_tutor_agent）
    # ------------------------------------------------------------------

    async def GenerateCoursewareStream(
        self,
        request: agent_pb2.GenerateCoursewareReq,
        context: grpc.aio.ServicerContext,
    ) -> AsyncGenerator[agent_pb2.StreamDelta, None]:
        logger.info(
            f"GenerateCoursewareStream: chapter_id={request.chapter_id}, user_id={request.user_id}"
        )

        try:
            session_id, is_new = _resolve_session_id(request.session_id)
            request.session_id = session_id

            first_frame = True
            async for event in content_service.generate_courseware_stream(
                request, self.tutor_runner
            ):
                if first_frame:
                    yield agent_pb2.StreamDelta(
                        delta=event.content.parts[0].text
                        if event.content and event.content.parts
                        else "",
                        finished=False,
                        session_id=session_id if is_new else None,
                    )
                    first_frame = False
                elif event.content and event.content.parts:
                    for part in event.content.parts:
                        if hasattr(part, "text") and part.text:
                            yield agent_pb2.StreamDelta(delta=part.text, finished=False)

            yield agent_pb2.StreamDelta(finished=True)

        except Exception as e:
            logger.exception("GenerateCoursewareStream ERROR")
            yield agent_pb2.StreamDelta(delta=f"\n[生成失败: {str(e)}]", finished=True)

    # ------------------------------------------------------------------
    # 查询异步任务状态
    # ------------------------------------------------------------------

    async def GetTaskStatus(
        self,
        request: agent_pb2.GetTaskStatusReq,
        context: grpc.aio.ServicerContext,
    ) -> agent_pb2.GetTaskStatusRes:
        logger.info(f"GetTaskStatus: task_id={request.task_id}")
        data = await _redis_get_task(self.redis, request.task_id)
        if data is None:
            context.set_code(grpc.StatusCode.NOT_FOUND)
            context.set_details(f"task_id={request.task_id!r} 不存在")
            return agent_pb2.GetTaskStatusRes()
        return agent_pb2.GetTaskStatusRes(
            status=int(data.get("status", 0)),
            result=data.get("result", ""),
            message=data.get("message", ""),
        )

    # 已移除通用任务运行器，逻辑已全部下沉到专有异步函数。


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------


def _new_task_id() -> str:
    return uuid.uuid4().hex


def _build_rag_prompt(request: agent_pb2.AskQuestionReq) -> str:
    history_lines = "\n".join(request.history)
    return (
        f"[课程 ID: {request.course_id}]\n"
        f"历史对话:\n{history_lines}\n\n"
        f"学生提问: {request.question}"
    )


# ---------------------------------------------------------------------------
# 启动入口
# ---------------------------------------------------------------------------


async def serve() -> None:
    # 1. 初始化 Redis
    logger.info(f"Connecting to Redis: {REDIS_URL}")
    redis = aioredis.from_url(REDIS_URL, encoding="utf-8", decode_responses=False)
    await redis.ping()
    logger.info("Redis connected.")

    # 2. 初始化 RAGEngine（纯 Milvus 模式，不加载本地文件）
    rag_engine = RAGEngine()
    try:
        rag_engine.setup()
        logger.info("RAGEngine initialized (Milvus-only mode).")
    except Exception as e:
        logger.error(f"RAGEngine initialization failed (continuing): {e}")

    # 3. 初始化各 ADK Runner
    grader_runner = InMemoryRunner(agent=grader_agent, app_name="teaching_grader")
    question_runner = InMemoryRunner(agent=question_agent, app_name="teaching_question")
    qa_runner = InMemoryRunner(agent=qa_agent, app_name="teaching_qa")
    outline_runner = InMemoryRunner(
        agent=course_outline_agent, app_name="teaching_outline"
    )
    tutor_runner = InMemoryRunner(
        agent=interactive_tutor_agent, app_name="teaching_tutor"
    )
    courseware_runner = InMemoryRunner(
        agent=lesson_generation_pipeline, app_name="teaching_courseware"
    )
    logger.info("InMemoryRunners initialized.")

    # 4. 启动 gRPC 服务器
    server = grpc.aio.server(
        options=[
            ("grpc.max_send_message_length", 64 * 1024 * 1024),
            ("grpc.max_receive_message_length", 64 * 1024 * 1024),
            ("grpc.so_reuseport", 0),
        ]
    )
    agent_pb2_grpc.add_AgentServiceServicer_to_server(
        AgentServiceServicer(
            grader_runner=grader_runner,
            question_runner=question_runner,
            qa_runner=qa_runner,
            outline_runner=outline_runner,
            tutor_runner=tutor_runner,
            courseware_runner=courseware_runner,
            rag_engine=rag_engine,
            redis=redis,
        ),
        server,
    )
    listen_addr = f"[::]:{GRPC_PORT}"
    server.add_insecure_port(listen_addr)

    logger.info(f"gRPC AgentService listening on {listen_addr}")
    await server.start()

    try:
        await server.wait_for_termination()
    finally:
        await server.stop(grace=5)
        await redis.aclose()
        logger.info("Server stopped.")


if __name__ == "__main__":
    asyncio.run(serve())
