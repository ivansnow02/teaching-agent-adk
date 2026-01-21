"""
FastAPI Microservice for Teaching Agent

This module provides an OpenAI-compatible API endpoint for the Teaching Agent.
It uses ADK's InMemoryRunner for session management and event handling.
"""

import logging
import uuid
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from google.adk.runners import InMemoryRunner
from google.genai import types
from pydantic import BaseModel, Field

from agents.router.definition import root_agent

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Teaching Agent API",
    description="OpenAI-compatible API for Teaching Agent",
    version="1.0.0",
)

# Initialize InMemoryRunner with the root agent
runner = InMemoryRunner(agent=root_agent, app_name="teaching_agent")


# --- Request/Response Models ---


class ChatMessage(BaseModel):
    role: str = Field(
        ..., description="The role of the message author (user/assistant)"
    )
    content: str = Field(..., description="The content of the message")


class ChatCompletionRequest(BaseModel):
    messages: list[ChatMessage] = Field(
        ..., description="List of messages in the conversation"
    )
    user: str = Field(
        default="default_user", description="User ID for session isolation"
    )
    session_id: str | None = Field(
        default=None, description="Optional session ID for multi-turn conversations"
    )
    stream: bool = Field(default=False, description="Whether to stream the response")


class ChatCompletionChoice(BaseModel):
    index: int
    message: ChatMessage
    finish_reason: str


class ChatCompletionResponse(BaseModel):
    id: str
    object: str = "chat.completion"
    choices: list[ChatCompletionChoice]


# --- API Endpoints ---


@app.post("/v1/chat/completions", response_model=ChatCompletionResponse)
async def chat_completions(request: ChatCompletionRequest):
    """
    OpenAI-compatible chat completions endpoint.
    """
    user_id = request.user
    session_id = request.session_id or str(uuid.uuid4())

    # Get the latest user message
    if not request.messages:
        raise HTTPException(status_code=400, detail="messages cannot be empty")

    last_message = request.messages[-1]
    if last_message.role != "user":
        raise HTTPException(status_code=400, detail="Last message must be from user")

    # Create user message content
    new_message = types.Content(
        role="user",
        parts=[types.Part(text=last_message.content)],
    )

    # Collect agent response
    response_text = ""
    try:
        # Ensure session exists
        session = await runner.session_service.get_session(
            app_name=runner.app_name, user_id=user_id, session_id=session_id
        )
        if not session:
            session = await runner.session_service.create_session(
                app_name=runner.app_name, user_id=user_id, session_id=session_id
            )
            logger.info(f"Created new session: {session_id}")

        if request.stream:
            # Streaming response
            return StreamingResponse(
                _stream_response(user_id, session_id, new_message),
                media_type="text/event-stream",
            )
        else:
            # Synchronous response
            async for event in runner.run_async(
                user_id=user_id,
                session_id=session_id,
                new_message=new_message,
            ):
                # Extract text content from events
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if hasattr(part, "text") and part.text:
                            response_text += part.text

    except Exception as e:
        logger.exception("Error during agent execution")
        raise HTTPException(status_code=500, detail=str(e))

    # Build response
    return ChatCompletionResponse(
        id=f"chatcmpl-{uuid.uuid4().hex[:8]}",
        choices=[
            ChatCompletionChoice(
                index=0,
                message=ChatMessage(role="assistant", content=response_text),
                finish_reason="stop",
            )
        ],
    )


async def _stream_response(user_id: str, session_id: str, new_message: types.Content):
    """
    Generator for streaming SSE responses.
    """
    try:
        async for event in runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=new_message,
        ):
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if hasattr(part, "text") and part.text:
                        # Format as SSE
                        chunk = {
                            "id": f"chatcmpl-{uuid.uuid4().hex[:8]}",
                            "object": "chat.completion.chunk",
                            "choices": [
                                {
                                    "index": 0,
                                    "delta": {"content": part.text},
                                    "finish_reason": None,
                                }
                            ],
                        }
                        yield f"data: {chunk}\n\n"
        # Send final chunk
        yield "data: [DONE]\n\n"
    except Exception as e:
        logger.exception("Error during streaming")
        yield f'data: {{"error": "{str(e)}"}}\n\n'


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok"}


# --- Main Entry Point ---

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
