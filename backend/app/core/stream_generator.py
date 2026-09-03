"""
Turns the structured events yielded by `grok_client.run_agent_loop()` into
Server-Sent Events matching the Vercel AI SDK's Data Stream Protocol, so
the Next.js frontend's `useChat()` hook can consume them with zero custom
parsing on the client.

Reference: https://ai-sdk.dev/docs/ai-sdk-ui/stream-protocol
Every event is JSON on a single `data: ...` line, and the stream ends with
the literal line `data: [DONE]`. The route handler must also set the
`x-vercel-ai-ui-message-stream: v1` response header (done in api/chat.py).
"""

import json
import uuid
from typing import Any, AsyncGenerator, Dict

from app.core.grok_client import run_agent_loop


def _sse(payload: Dict[str, Any]) -> str:
    """Format a single SSE data frame."""
    return f"data: {json.dumps(payload)}\n\n"


async def generate_sse_stream(
    messages: list[Dict[str, Any]],
) -> AsyncGenerator[str, None]:
    """
    Consume the agent loop and emit protocol-compliant SSE frames:

      start -> [start-step -> (tool-input-available -> tool-output-available)*
                -> text-start -> text-delta* -> text-end -> finish-step] -> finish

    A "step" here corresponds to one round-trip to the LLM. Tool calls emit
    their own parts (no streamed deltas, since our tool executors return
    a result in one shot rather than incrementally).
    """
    message_id = str(uuid.uuid4())
    text_block_id = str(uuid.uuid4())
    text_started = False

    yield _sse({"type": "start", "messageId": message_id})
    yield _sse({"type": "start-step"})

    try:
        async for event in run_agent_loop(messages):
            event_type = event["type"]

            if event_type == "tool_call_start":
                tool_call_id = f"call_{uuid.uuid4().hex[:24]}"
                # Stash the id on the event dict so tool_call_result/error
                # below can correlate — simplest correlation strategy for
                # a Phase 1 implementation where calls run sequentially.
                event["_call_id"] = tool_call_id
                yield _sse(
                    {
                        "type": "tool-input-available",
                        "toolCallId": tool_call_id,
                        "toolName": event["tool_name"],
                        "input": event["arguments"],
                    }
                )
                _last_call_id = tool_call_id

            elif event_type == "tool_call_result":
                yield _sse(
                    {
                        "type": "tool-output-available",
                        "toolCallId": _last_call_id,
                        "output": event["result"],
                    }
                )

            elif event_type == "tool_call_error":
                yield _sse(
                    {
                        "type": "tool-output-available",
                        "toolCallId": _last_call_id,
                        "output": {"error": event["error"]},
                    }
                )

            elif event_type == "text":
                content = event["content"]
                if content:
                    if not text_started:
                        yield _sse({"type": "text-start", "id": text_block_id})
                        text_started = True
                    yield _sse(
                        {
                            "type": "text-delta",
                            "id": text_block_id,
                            "delta": content,
                        }
                    )

            elif event_type == "error":
                yield _sse({"type": "error", "errorText": event["message"]})

            elif event_type == "done":
                pass  # handled after the loop below

    except Exception as e:  # noqa: BLE001 - last-resort stream safety net
        yield _sse({"type": "error", "errorText": f"Unexpected server error: {e}"})

    if text_started:
        yield _sse({"type": "text-end", "id": text_block_id})

    yield _sse({"type": "finish-step"})
    yield _sse({"type": "finish"})
    yield "data: [DONE]\n\n"
