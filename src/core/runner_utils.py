import logging
from typing import Any, AsyncGenerator, Dict, Optional
from google.adk.runners import InMemoryRunner
from google.genai import types

logger = logging.getLogger(__name__)


async def ensure_adk_session(
    runner: InMemoryRunner,
    user_id: str,
    session_id: str,
    initial_state: Optional[Dict[str, Any]] = None,
) -> None:
    """
    确保 ADK 会话存在。如果不存在，则创建一个包含初始状态的会话。

    Args:
        runner: ADK InMemoryRunner 实例
        user_id: 用户 ID
        session_id: 会话 ID
        initial_state: 注入到会话中的初始状态字典
    """
    # 检查会话是否存在。InMemorySessionService 在找不到时返回 None。
    session = await runner.session_service.get_session(
        app_name=runner.app_name, user_id=user_id, session_id=session_id
    )
    if session is None:
        # 会话不存在，创建新会话并注入初始状态
        logger.info(f"Creating new ADK session: {session_id} for user: {user_id}")
        await runner.session_service.create_session(
            app_name=runner.app_name,
            user_id=user_id,
            session_id=session_id,
            state=initial_state or {},
        )


async def run_agent_full_response(
    runner: InMemoryRunner,
    user_id: str,
    session_id: str,
    message_text: str,
    initial_state: Optional[Dict[str, Any]] = None,
) -> str:
    """
    同步运行 Agent 并等待完整结果返回（非流式交互场景使用）。

    Args:
        runner: ADK Runner
        user_id: 用户 ID
        session_id: 会话 ID
        message_text: 要发送给 Agent 的消息（通常是包含参数的触发词）
        initial_state: 注入会话的状态参数
    """
    await ensure_adk_session(runner, user_id, session_id, initial_state)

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
) -> AsyncGenerator[Any, None]:
    """
    流式运行 Agent 并透传事件。

    Args:
        runner: ADK Runner
        user_id: 用户 ID
        session_id: 会话 ID
        message_text: 要发送的消息
        initial_state: 初始状态注入
        run_config: ADK 运行配置（如 StreamingMode.SSE）
    """
    await ensure_adk_session(runner, user_id, session_id, initial_state)

    new_message = types.Content(role="user", parts=[types.Part(text=message_text)])

    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=new_message,
        run_config=run_config,
    ):
        yield event
