"""
POST /api/chat

Accepts the message history from the Next.js `useChat()` hook and returns
a streaming SSE response following the Vercel AI SDK Data Stream Protocol.

Phase 2 addition: every request now carries a `session_id`. The server
persists the running conversation for that session in `memory.memory_store`
(so the sidebar can list past sessions and their previews) and trims the
history to a token budget server-side before sending it to Grok — this
matters once RAG/code-exec tool results start bloating individual turns
with large JSON payloads that the client-sent history alone might not
account for consistently.
"""

import uuid
from typing import Any, Dict, List

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.core.memory import memory_store, trim_to_token_budget
from app.core.stream_generator import generate_sse_stream

router = APIRouter()


class UIMessage(BaseModel):
    """
    Minimal shape of a message as sent by @ai-sdk/react's useChat().
    We only need role + text content for Phase 1/2; richer `parts`
    handling (files, tool-call parts round-tripped from history) is a
    natural Phase 3 extension.
    """

    role: str
    content: str | None = None
    parts: List[Dict[str, Any]] | None = None


class ChatRequest(BaseModel):
    messages: List[UIMessage]
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))


def _extract_text(message: UIMessage) -> str:
    """useChat may send `content` (string) or `parts` (array); support both."""
    if message.content:
        return message.content
    if message.parts:
        return "".join(
            part.get("text", "") for part in message.parts if part.get("type") == "text"
        )
    return ""


@router.post("/api/chat")
async def chat(request: ChatRequest) -> StreamingResponse:
    # Convert AI SDK UIMessages -> plain OpenAI/xAI role+content dicts.
    model_messages: List[Dict[str, Any]] = [
        {"role": m.role, "content": _extract_text(m)} for m in request.messages
    ]

    # Persist the client's view of history against this session, then
    # trim server-side before it ever reaches Grok — the trim never
    # mutates what's stored, only what's sent for this one completion.
    memory_store.set_messages(request.session_id, model_messages)
    trimmed_messages = trim_to_token_budget(model_messages)

    return StreamingResponse(
        generate_sse_stream(trimmed_messages),
        media_type="text/event-stream",
        headers={
            "x-vercel-ai-ui-message-stream": "v1",
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Session-Id": request.session_id,
        },
    )
