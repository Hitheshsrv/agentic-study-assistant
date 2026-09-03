"""
Per-session conversation buffer with context-window trimming.

Phase 1 was stateless from the server's perspective — the frontend sent
the full message history on every request, and that's all the server
ever saw. Phase 2 adds a server-side session store so that:

  1. Multi-session history (the sidebar) has somewhere to persist across
     page reloads within a server process's lifetime.
  2. We can enforce a token budget server-side regardless of what the
     client sends, which matters once RAG and code-exec tool results
     start bloating the message history with large payloads.

Storage: in-memory dict keyed by session_id. This is intentionally the
simplest thing that works for Phase 2 — swap `_SESSIONS` for a Redis-
backed store behind the same three functions
(get_or_create/append_messages/list_sessions) if you need persistence
across server restarts or multiple backend instances.
"""

import threading
import time
from dataclasses import dataclass, field
from typing import Any

from app.config import settings

_MESSAGE_OVERHEAD_CHARS = 20  # rough allowance for role/formatting tokens


@dataclass
class SessionRecord:
    session_id: str
    messages: list[dict[str, Any]] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)


class MemoryStore:
    """Thread-safe in-memory session store."""

    def __init__(self) -> None:
        self._sessions: dict[str, SessionRecord] = {}
        self._lock = threading.Lock()

    def get_or_create(self, session_id: str) -> SessionRecord:
        with self._lock:
            if session_id not in self._sessions:
                self._sessions[session_id] = SessionRecord(session_id=session_id)
            return self._sessions[session_id]

    def append_messages(self, session_id: str, messages: list[dict[str, Any]]) -> SessionRecord:
        with self._lock:
            record = self._sessions.setdefault(
                session_id, SessionRecord(session_id=session_id)
            )
            record.messages.extend(messages)
            record.updated_at = time.time()
            return record

    def set_messages(self, session_id: str, messages: list[dict[str, Any]]) -> SessionRecord:
        """
        Overwrite the stored history for a session with a full snapshot.

        We use this (rather than append) from /api/chat because the AI SDK
        client resends its complete message list on every turn — treating
        each request as the source of truth is simpler and self-correcting
        than trying to diff/append against what we last saw. The one gap:
        the assistant's reply to the *current* turn isn't captured until
        the *next* request arrives with it included, since Phase 2 doesn't
        hook into the SSE stream to persist the final assistant text
        as it's generated. Acceptable for a session-preview sidebar;
        revisit if you need the store to be authoritative mid-stream.
        """
        with self._lock:
            record = self._sessions.setdefault(
                session_id, SessionRecord(session_id=session_id)
            )
            record.messages = list(messages)
            record.updated_at = time.time()
            return record

    def get_messages(self, session_id: str) -> list[dict[str, Any]]:
        with self._lock:
            record = self._sessions.get(session_id)
            return list(record.messages) if record else []

    def list_sessions(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                {
                    "session_id": r.session_id,
                    "message_count": len(r.messages),
                    "created_at": r.created_at,
                    "updated_at": r.updated_at,
                    "preview": _preview_text(r.messages),
                }
                for r in sorted(
                    self._sessions.values(), key=lambda r: r.updated_at, reverse=True
                )
            ]

    def delete_session(self, session_id: str) -> bool:
        with self._lock:
            return self._sessions.pop(session_id, None) is not None


def _preview_text(messages: list[dict[str, Any]], max_chars: int = 60) -> str:
    for msg in messages:
        if msg.get("role") == "user":
            content = str(msg.get("content", ""))
            return content[:max_chars] + ("…" if len(content) > max_chars else "")
    return "New session"


def _estimate_tokens(text: str) -> int:
    """Cheap heuristic: ~4 chars/token for English text (see config.py note)."""
    return max(1, len(text) // settings.APPROX_CHARS_PER_TOKEN)


def _message_token_estimate(message: dict[str, Any]) -> int:
    content = str(message.get("content", ""))
    return _estimate_tokens(content) + _MESSAGE_OVERHEAD_CHARS


def trim_to_token_budget(
    messages: list[dict[str, Any]],
    max_tokens: int | None = None,
) -> list[dict[str, Any]]:
    """
    Trim `messages` from the front (oldest first) until the estimated
    total token count fits within `max_tokens`, always preserving:
      - any leading system message (index 0, if role == "system")
      - the most recent message (so we never drop the user's current turn)

    This is a conservative, dependency-free approximation rather than an
    exact tokenizer count — good enough to keep requests well under a
    model's context limit without pulling in a tokenizer whose vocabulary
    may not even match Grok's.
    """
    max_tokens = max_tokens or settings.MAX_CONTEXT_TOKENS
    if not messages:
        return []

    system_message = None
    rest = list(messages)
    if rest and rest[0].get("role") == "system":
        system_message = rest.pop(0)

    if not rest:
        return [system_message] if system_message else []

    latest = rest[-1]
    reserved_tokens = _message_token_estimate(latest)
    if system_message:
        reserved_tokens += _message_token_estimate(system_message)

    budget = max(max_tokens - reserved_tokens, 0)

    # Walk backwards through everything except the latest message,
    # keeping as much recent history as fits in the remaining budget.
    kept_middle: list[dict[str, Any]] = []
    running_total = 0
    for message in reversed(rest[:-1]):
        cost = _message_token_estimate(message)
        if running_total + cost > budget:
            break
        kept_middle.append(message)
        running_total += cost

    kept_middle.reverse()

    trimmed = []
    if system_message:
        trimmed.append(system_message)
    trimmed.extend(kept_middle)
    trimmed.append(latest)
    return trimmed


# Process-wide singleton, imported directly by api/chat.py and api/sessions.py
memory_store = MemoryStore()
