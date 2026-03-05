import logging
from typing import Any, AsyncGenerator, Dict, Optional
from google.adk.runners import InMemoryRunner
from google.genai import types
from google.adk.events.event import Event

logger = logging.getLogger(__name__)

# 角色映射转换：ADK 内置角色 -> gRPC 定义角色
ROLE_MAP_ADK_TO_PB = {
    "user": "user",
    "model": "assistant",
}

# 角色映射转换：gRPC 角色 -> ADK 角色
ROLE_MAP_PB_TO_ADK = {
    "user": "user",
    "assistant": "model",
}


async def ensure_adk_session(
    runner: InMemoryRunner,
    user_id: str,
    session_id: str,
    initial_state: Optional[Dict[str, Any]] = None,
    history: Optional[list[str]] = None,
) -> None:
    """
    确保 ADK 会话存在并进行同步。如果不存在，则创建一个包含初始状态和历史记录的会话。

    Args:
        runner: ADK InMemoryRunner 实例
        user_id: 用户 ID
        session_id: 会话 ID
        initial_state: 注入到会话中的初始状态字典
        history: 可选的历史对话片段（字符串列表）
    """
    # 检查会话是否存在。InMemorySessionService 在找不到时返回 None。
    session = await runner.session_service.get_session(
        app_name=runner.app_name, user_id=user_id, session_id=session_id
    )
    if session is None:
        # 会话不存在，创建新会话
        logger.info(f"Creating new ADK session: {session_id} for user: {user_id}")
        session = await runner.session_service.create_session(
            app_name=runner.app_name,
            user_id=user_id,
            session_id=session_id,
            state=initial_state or {},
        )

        # 如果提供了历史记录，将其注入会话
        if history:
            logger.info(
                f"Injecting {len(history)} history messages into new session {session_id}"
            )
            for i, text in enumerate(history):
                # 如果传入的是纯字符串列表，交替填充：偶数为 user，奇数为 assistant (model)
                role = "user" if i % 2 == 0 else "model"
                author = "user" if i % 2 == 0 else "assistant"
                event = Event(
                    author=author,
                    content=types.Content(role=role, parts=[types.Part(text=text)]),
                )
                await runner.session_service.append_event(session, event)


async def run_agent_full_response(
    runner: InMemoryRunner,
    user_id: str,
    session_id: str,
    message_text: str,
    initial_state: Optional[Dict[str, Any]] = None,
    history: Optional[list[str]] = None,
) -> str:
    """
    同步运行 Agent 并等待完整结果返回（非流式交互场景使用）。

    Args:
        runner: ADK Runner
        user_id: 用户 ID
        session_id: 会话 ID
        message_text: 要发送给 Agent 的消息
        initial_state: 注入会话的状态参数
        history: 历史对话列表
    """
    await ensure_adk_session(runner, user_id, session_id, initial_state, history)

    new_message = types.Content(role="user", parts=[types.Part(text=message_text)])
    response_text = ""

    async for event in runner.run_async(
        user_id=user_id, session_id=session_id, new_message=new_message
    ):
        # 针对 Content Generator 等 SequentialAgent，优先从 state 取最终报告
        if hasattr(event, "session") and event.session:
            final = event.session.state.get("final_report")
            if final:
                return final

        if event.content and event.content.parts:
            for part in event.content.parts:
                if hasattr(part, "text") and part.text:
                    response_text += part.text

    return response_text


async def run_agent_stream_generator(
    runner: InMemoryRunner,
    user_id: str,
    session_id: str,
    message_text: str,
    initial_state: Optional[Dict[str, Any]] = None,
    run_config: Any = None,
    history: Optional[list[str]] = None,
) -> AsyncGenerator[Any, None]:
    """
    流式运行 Agent 并透传事件。

    Args:
        runner: ADK Runner
        user_id: 用户 ID
        session_id: 会话 ID
        message_text: 要发送的消息
        initial_state: 初始状态注入
        run_config: ADK 运行配置 (如 StreamingMode.SSE)
        history: 历史对话列表
    """
    await ensure_adk_session(runner, user_id, session_id, initial_state, history)

    new_message = types.Content(role="user", parts=[types.Part(text=message_text)])

    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=new_message,
        run_config=run_config,
    ):
        yield event
