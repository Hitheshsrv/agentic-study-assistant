"""
GET    /api/sessions            — list all known chat sessions (for the sidebar)
DELETE /api/sessions/{session_id} — drop a session's server-side history

Not part of the original Phase 2 file list, but the sidebar component
needs *something* to list sessions from — this is the natural companion
to `core/memory.py`'s MemoryStore.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.core.memory import memory_store

router = APIRouter()


class SessionSummary(BaseModel):
    session_id: str
    message_count: int
    created_at: float
    updated_at: float
    preview: str


class StoredMessage(BaseModel):
    role: str
    content: str


@router.get("/api/sessions", response_model=list[SessionSummary])
async def list_sessions() -> list[SessionSummary]:
    return [SessionSummary(**s) for s in memory_store.list_sessions()]


@router.get("/api/sessions/{session_id}/messages", response_model=list[StoredMessage])
async def get_session_messages(session_id: str) -> list[StoredMessage]:
    messages = memory_store.get_messages(session_id)
    return [
        StoredMessage(role=m.get("role", "user"), content=str(m.get("content", "")))
        for m in messages
    ]


@router.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str) -> dict:
    deleted = memory_store.delete_session(session_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"session_id": session_id, "deleted": True}
