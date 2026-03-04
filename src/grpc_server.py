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

import grpc
import redis.asyncio as aioredis
from dotenv import load_dotenv
import litellm.exceptions
from google.adk.runners import InMemoryRunner
from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.models.llm_response import LlmResponse
from google.genai import types

import agent_pb2
import agent_pb2_grpc

from agents.grader_agent.definition import grader_agent
from agents.qa_agent.definition import qa_agent
from agents.course_outline_agent.definition import course_outline_agent
from agents.content_generator.definition import interactive_tutor_agent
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


async def _ensure_session(
    runner: InMemoryRunner,
    user_id: str,
    session_id: str,
    initial_state: dict | None = None,
) -> None:
    """确保 ADK session 存在，不存在则创建。如提供 initial_state，则在创建时注入。"""
    session = await runner.session_service.get_session(
        app_name=runner.app_name, user_id=user_id, session_id=session_id
    )
    if not session:
        await runner.session_service.create_session(
            app_name=runner.app_name,
            user_id=user_id,
            session_id=session_id,
            state=initial_state or {},
        )


def _resolve_session_id(provided: str) -> tuple[str, bool]:
    """
    解析 session_id。
    返回 (session_id, is_new)：
      is_new=True  表示服务端新建，需要在首帧返回给客户端。
    """
    if provided:
        return provided, False
    return uuid.uuid4().hex, True


# ---------------------------------------------------------------------------
# Servicer 实现
# ---------------------------------------------------------------------------


class AgentServiceServicer(agent_pb2_grpc.AgentServiceServicer):
    """
    实现 AgentService 所有 RPC。

    - grader_runner:     专用于主观题批改
    - qa_runner:         专用于 RAG 问答（多轮）
    - outline_runner:    专用于课程大纲生成
    - courseware_runner: 专用于课件生成（interactive_tutor_agent，多轮）
    - rag_engine:        向量化与检索
    - redis:             异步任务状态 & embed 状态
    """

    def __init__(
        self,
        grader_runner: InMemoryRunner,
        qa_runner: InMemoryRunner,
        outline_runner: InMemoryRunner,
        courseware_runner: InMemoryRunner,
        rag_engine: RAGEngine,
        redis: aioredis.Redis,
    ):
        self.grader_runner = grader_runner
        self.qa_runner = qa_runner
        self.outline_runner = outline_runner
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

        user_id = f"grader_{request.record_id}"
        session_id = uuid.uuid4().hex

        prompt = (
            f"请对以下主观题进行批改，并以 JSON 格式返回结果。\n"
            f"题目内容: {request.question_content}\n"
            f"标准答案: {request.standard_answer}\n"
            f"知识点: {request.knowledge_points}\n"
            f"学生作答: {request.user_answer}\n"
            f"满分: {request.max_score}\n\n"
            f"返回格式 (纯 JSON，不要 Markdown 围栏):\n"
            f'{{"score": "...", "is_correct": 0|1|2, "ai_comment": "..."}}'
        )
        new_message = types.Content(role="user", parts=[types.Part(text=prompt)])

        try:
            await _ensure_session(self.grader_runner, user_id, session_id)

            response_text = ""
            async for event in self.grader_runner.run_async(
                user_id=user_id, session_id=session_id, new_message=new_message
            ):
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if hasattr(part, "text") and part.text:
                            response_text += part.text

            # 清理可能存在的 Markdown 围栏
            cleaned = (
                response_text.strip()
                .removeprefix("```json")
                .removeprefix("```")
                .removesuffix("```")
                .strip()
            )
            data = json.loads(cleaned)
            return agent_pb2.GradeSubjectiveRes(
                question_id=request.question_id,
                score=str(data.get("score", "0")),
                is_correct=int(data.get("is_correct", 0)),
                ai_comment=data.get("ai_comment", ""),
            )

        except json.JSONDecodeError:
            logger.error(f"GradeSubjective: 无法解析 JSON 响应: {response_text!r}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details("AI 响应格式错误")
            return agent_pb2.GradeSubjectiveRes(question_id=request.question_id)
        except Exception as e:
            logger.exception("GradeSubjective error")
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
        logger.info(
            f"AskQuestion: course_id={request.course_id}, user_id={request.user_id}"
        )
        course_id_str = str(request.course_id)
        user_id_str = str(request.user_id)
        # session_id 按 user_id + course_id 双维度隔离，确保同一用户在不同课程有独立对话
        session_id = request.session_id or f"qa_{user_id_str}_{course_id_str}"

        prompt = _build_rag_prompt(request)
        new_message = types.Content(role="user", parts=[types.Part(text=prompt)])

        try:
            # 以 user_id 作为 ADK session 隔离键，同时注入 course_id 到 session state
            await _ensure_session(
                self.qa_runner,
                user_id_str,
                session_id,
                initial_state={"course_id": course_id_str},
            )

            response_text = ""
            async for event in self.qa_runner.run_async(
                user_id=user_id_str, session_id=session_id, new_message=new_message
            ):
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if hasattr(part, "text") and part.text:
                            response_text += part.text

            return agent_pb2.AskQuestionRes(answer=response_text)
        except Exception as e:
            logger.exception("AskQuestion error")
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
    ):
        """
        流式多轮 RAG 问答。
        - 客户端不传 session_id：服务端新建，首帧 StreamDelta.session_id 返回。
        - 客户端传 session_id：复用 session，Agent 携带历史上下文作答。
        """
        session_id, is_new = _resolve_session_id(request.session_id)
        course_id_str = str(request.course_id)
        user_id_str = str(request.user_id)
        logger.info(
            f"AskQuestionStream [START]: course_id={course_id_str}, user_id={user_id_str}, session_id={session_id}, question={request.question[:50]}..."
        )

        new_message = types.Content(
            role="user", parts=[types.Part(text=request.question)]
        )

        try:
            # 以 user_id 作为 ADK session 隔离键，同时注入 course_id 到 session state
            await _ensure_session(
                self.qa_runner,
                user_id_str,
                session_id,
                initial_state={"course_id": course_id_str},
            )

            run_config = RunConfig(streaming_mode=StreamingMode.SSE)

            first_frame = True
            chunk_count = 0
            try:
                async for event in self.qa_runner.run_async(
                    user_id=user_id_str,
                    session_id=session_id,
                    new_message=new_message,
                    run_config=run_config,
                ):
                    # 如果有函数调用，给出提示
                    if event.get_function_calls():
                        logger.info(
                            f"AskQuestionStream [TOOL]: session={session_id}, calls={event.get_function_calls()}"
                        )
                        yield agent_pb2.StreamDelta(
                            delta="\n[正在调用工具处理中...]\n", finished=False
                        )
                        continue

                    # 只有在 partial 为 True 时才 yield 文本 chunk
                    if not event.partial:
                        continue

                    if event.content and event.content.parts:
                        for part in event.content.parts:
                            if hasattr(part, "text") and part.text:
                                chunk_count += 1
                                if first_frame:
                                    logger.info(
                                        f"AskQuestionStream [FIRST CHUNK]: session={session_id}"
                                    )
                                    yield agent_pb2.StreamDelta(
                                        delta=part.text,
                                        finished=False,
                                        session_id=session_id,
                                    )
                                    first_frame = False
                                else:
                                    yield agent_pb2.StreamDelta(
                                        delta=part.text, finished=False
                                    )
            except litellm.exceptions.BadRequestError as e:
                # 处理内容审核错误 (data_inspection_failed)
                error_msg = str(e)
                if "data_inspection_failed" in error_msg:
                    logger.warning(f"AskQuestionStream [MODERATION]: {error_msg}")
                    yield agent_pb2.StreamDelta(
                        delta="\n\n[内容审核拦截：输入或输出内容可能包含不适当信息]",
                        finished=False,
                    )
                else:
                    logger.error(f"AskQuestionStream [LITELLM ERR]: {error_msg}")
                    raise
            except Exception as e:
                logger.exception(f"AskQuestionStream [RUNNER ERR]: {e}")
                raise

            logger.info(
                f"AskQuestionStream [DONE]: session={session_id}, chunks={chunk_count}"
            )
            yield agent_pb2.StreamDelta(finished=True)

        except Exception as e:
            logger.exception("AskQuestionStream [CRITICAL]")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))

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
        prompt = (
            f"请根据以下参数生成题目，并以 JSON 数组格式返回。\n"
            f"课程ID: {request.course_id}\n"
            f"知识点: {request.knowledge_points}\n"
            f"题目数量: {request.count}\n"
            f"题目类型: {request.type}（1=单选 2=多选 3=判断 4=主观）\n"
            f"难度: {request.difficulty}（1=简单 2=中等 3=困难）"
        )
        # 使用 grader_runner 执行（后续可换成专用出题 Agent）
        await self._run_agent_task(self.grader_runner, task_id, prompt)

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
        prompt = (
            f"请为以下课程生成章节大纲，每行输出一个章节名称。\n"
            f"课程ID: {request.course_id}\n"
            f"课程主题: {request.topic}\n"
            f"额外要求: {request.requirements}"
        )
        await self._run_agent_task(self.outline_runner, task_id, prompt)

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
        asyncio.create_task(self._run_generate_courseware(task_id, request))
        return agent_pb2.GenerateTaskRes(task_id=task_id)

    async def _run_generate_courseware(
        self, task_id: str, request: agent_pb2.GenerateCoursewareReq
    ) -> None:
        prompt = (
            f"请根据以下要求生成章节课件。\n"
            f"章节ID: {request.chapter_id}\n"
            f"需求: {request.requirements}"
        )
        # 使用 interactive_tutor_agent 执行完整的规划→写作→评估→合成流水线
        # 结果从 session state 的 final_report 取，若无则使用原始输出
        user_id = f"courseware_{request.user_id or task_id}"
        session_id = request.session_id or uuid.uuid4().hex
        new_message = types.Content(role="user", parts=[types.Part(text=prompt)])

        try:
            await _ensure_session(self.courseware_runner, user_id, session_id)

            result_text = ""
            async for event in self.courseware_runner.run_async(
                user_id=user_id, session_id=session_id, new_message=new_message
            ):
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if hasattr(part, "text") and part.text:
                            result_text += part.text

                # 优先取 session state 中 DocumentStitcher 写入的 final_report
                if hasattr(event, "session") and event.session:
                    final = event.session.state.get("final_report")
                    if final:
                        result_text = final

            await _redis_set_task(
                self.redis, task_id, status=1, result=result_text, message="已完成"
            )
            logger.info(f"GenerateCourseware task {task_id} completed.")
        except Exception as e:
            logger.exception(f"GenerateCourseware task {task_id} failed.")
            await _redis_set_task(self.redis, task_id, status=2, message=str(e))

    # ------------------------------------------------------------------
    # 流式生成课件 — 多轮（interactive_tutor_agent）
    # ------------------------------------------------------------------

    async def GenerateCoursewareStream(
        self,
        request: agent_pb2.GenerateCoursewareReq,
        context: grpc.aio.ServicerContext,
    ):
        """
        流式多轮课件生成。
        第一轮：Agent 生成大纲并返回确认请求。
        后续轮：客户端用相同 session_id 发送确认/修改意见，Agent 继续生成完整课件。
        """
        session_id, is_new = _resolve_session_id(request.session_id)
        user_id = f"courseware_{request.user_id or session_id}"
        logger.info(
            f"GenerateCoursewareStream [START]: chapter_id={request.chapter_id}, session_id={session_id}, is_new={is_new}"
        )

        prompt = (
            (
                f"请根据以下要求生成章节课件。\n"
                f"章节ID: {request.chapter_id}\n"
                f"需求: {request.requirements}"
            )
            if request.requirements
            else f"章节ID: {request.chapter_id}"
        )

        new_message = types.Content(role="user", parts=[types.Part(text=prompt)])

        try:
            await _ensure_session(self.courseware_runner, user_id, session_id)

            run_config = RunConfig(streaming_mode=StreamingMode.SSE)

            first_frame = True
            chunk_count = 0
            try:
                async for event in self.courseware_runner.run_async(
                    user_id=user_id,
                    session_id=session_id,
                    new_message=new_message,
                    run_config=run_config,
                ):
                    # 如果有函数调用（例如搜索、规划），给出流式反馈
                    if event.get_function_calls():
                        logger.info(
                            f"GenerateCoursewareStream [TOOL]: session={session_id}, calls={event.get_function_calls()}"
                        )
                        yield agent_pb2.StreamDelta(
                            delta="\n[正在构思并生成文档大纲...]\n", finished=False
                        )
                        continue

                    # 只 yield 增量 chunk (partial=True)
                    if not event.partial:
                        continue

                    if event.content and event.content.parts:
                        for part in event.content.parts:
                            if hasattr(part, "text") and part.text:
                                chunk_count += 1
                                if first_frame:
                                    logger.info(
                                        f"GenerateCoursewareStream [FIRST CHUNK]: session={session_id}"
                                    )
                                    yield agent_pb2.StreamDelta(
                                        delta=part.text,
                                        finished=False,
                                        session_id=session_id,
                                    )
                                    first_frame = False
                                else:
                                    yield agent_pb2.StreamDelta(
                                        delta=part.text, finished=False
                                    )
            except litellm.exceptions.BadRequestError as e:
                error_msg = str(e)
                if "data_inspection_failed" in error_msg:
                    logger.warning(
                        f"GenerateCoursewareStream [MODERATION]: {error_msg}"
                    )
                    yield agent_pb2.StreamDelta(
                        delta="\n\n[内容审核拦截：输入或输出内容可能包含不适当信息]",
                        finished=False,
                    )
                else:
                    logger.error(f"GenerateCoursewareStream [LITELLM ERR]: {error_msg}")
                    raise
            except Exception as e:
                logger.exception(f"GenerateCoursewareStream [RUNNER ERR]: {e}")
                raise

            logger.info(
                f"GenerateCoursewareStream [DONE]: session={session_id}, chunks={chunk_count}"
            )
            yield agent_pb2.StreamDelta(finished=True)

        except Exception as e:
            logger.exception("GenerateCoursewareStream [CRITICAL]")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))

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

    # ------------------------------------------------------------------
    # 内部工具方法
    # ------------------------------------------------------------------

    async def _run_agent_task(
        self, runner: InMemoryRunner, task_id: str, prompt: str
    ) -> None:
        """通用后台任务：调用指定 runner，将结果/错误写入 Redis。"""
        task_user_id = f"task_{task_id}"
        session_id = uuid.uuid4().hex
        new_message = types.Content(role="user", parts=[types.Part(text=prompt)])

        try:
            await _ensure_session(runner, task_user_id, session_id)

            result_text = ""
            async for event in runner.run_async(
                user_id=task_user_id, session_id=session_id, new_message=new_message
            ):
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if hasattr(part, "text") and part.text:
                            result_text += part.text

            await _redis_set_task(
                self.redis, task_id, status=1, result=result_text, message="已完成"
            )
            logger.info(f"Task {task_id} completed.")
        except Exception as e:
            logger.exception(f"Task {task_id} failed.")
            await _redis_set_task(self.redis, task_id, status=2, message=str(e))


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
    qa_runner = InMemoryRunner(agent=qa_agent, app_name="teaching_qa")
    outline_runner = InMemoryRunner(
        agent=course_outline_agent, app_name="teaching_outline"
    )
    courseware_runner = InMemoryRunner(
        agent=interactive_tutor_agent, app_name="teaching_courseware"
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
            qa_runner=qa_runner,
            outline_runner=outline_runner,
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
