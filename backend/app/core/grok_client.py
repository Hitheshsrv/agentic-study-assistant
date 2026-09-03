"""
Thin async client around xAI's chat.completions endpoint that implements
the agentic tool-calling loop by hand:

    user message
      -> call Grok with tool schemas
      -> if Grok's response contains tool_calls:
           validate args with Pydantic -> execute tool -> append tool result
           -> call Grok again with the updated message history
         else:
           stream text back to the caller
      -> repeat, capped at MAX_TOOL_CALLS rounds to avoid infinite loops

This module does NOT stream token-by-token itself; it yields structured
"events" (dicts) that `stream_generator.py` turns into SSE frames. Keeping
the two concerns separate makes each one easy to reason about / test.
"""

import asyncio
import json
from typing import Any, AsyncGenerator, Dict, List

import httpx
from pydantic import ValidationError

from app.config import settings
from app.tools.registry import GET_ALL_XAI_TOOLS, TOOL_REGISTRY, TOOL_SCHEMAS

_MAX_RETRIES = 3
_BASE_BACKOFF_SECONDS = 1.0


class GrokAPIError(Exception):
    """Raised when the xAI API returns a non-recoverable error."""


async def _post_with_retry(client: httpx.AsyncClient, payload: Dict[str, Any]) -> Dict[str, Any]:
    """POST to xAI with exponential backoff on transient failures."""
    last_error: Exception | None = None

    for attempt in range(_MAX_RETRIES):
        try:
            response = await client.post(
                settings.XAI_BASE_URL,
                json=payload,
                headers={
                    "Authorization": f"Bearer {settings.XAI_API_KEY}",
                    "Content-Type": "application/json",
                },
                timeout=settings.REQUEST_TIMEOUT_SECONDS,
            )
            # Retry on server errors / rate limits; fail fast on client errors
            # like bad auth or malformed payloads (4xx other than 429).
            if response.status_code == 429 or response.status_code >= 500:
                response.raise_for_status()
            if response.status_code >= 400:
                raise GrokAPIError(
                    f"xAI API returned {response.status_code}: {response.text}"
                )
            return response.json()

        except (httpx.TransportError, httpx.HTTPStatusError) as e:
            last_error = e
            if attempt < _MAX_RETRIES - 1:
                backoff = _BASE_BACKOFF_SECONDS * (2**attempt)
                await asyncio.sleep(backoff)
            continue

    raise GrokAPIError(f"xAI API request failed after {_MAX_RETRIES} attempts: {last_error}")


def _validate_tool_arguments(tool_name: str, raw_arguments: str) -> Dict[str, Any]:
    """
    Parse the LLM's raw JSON argument string and validate it against the
    tool's Pydantic schema. This is the safety boundary between "the model
    said to do this" and "we actually execute it".
    """
    schema_cls = TOOL_SCHEMAS.get(tool_name)
    if schema_cls is None:
        raise ValueError(f"Unknown tool requested by model: {tool_name}")

    try:
        parsed_args = json.loads(raw_arguments)
    except json.JSONDecodeError as e:
        raise ValueError(f"Tool arguments were not valid JSON: {e}")

    validated = schema_cls.model_validate(parsed_args)
    return validated.model_dump()


async def _execute_tool(tool_name: str, validated_args: Dict[str, Any]) -> Dict[str, Any]:
    executor = TOOL_REGISTRY[tool_name]
    result = executor(validated_args)
    # Tool executors may be sync (calculator) or async (web_search).
    if asyncio.iscoroutine(result):
        result = await result
    return result


async def run_agent_loop(
    messages: List[Dict[str, Any]],
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Drive the multi-turn tool-calling loop and yield structured events:

      {"type": "tool_call_start", "tool_name": str, "arguments": dict}
      {"type": "tool_call_result", "tool_name": str, "result": dict}
      {"type": "tool_call_error", "tool_name": str, "error": str}
      {"type": "text", "content": str}
      {"type": "done"}
      {"type": "error", "message": str}

    `messages` follows the standard OpenAI/xAI chat message format and is
    mutated locally (a copy) across tool round-trips.
    """
    conversation = list(messages)
    tools_schema = GET_ALL_XAI_TOOLS()

    async with httpx.AsyncClient() as client:
        for round_index in range(settings.MAX_TOOL_CALLS):
            payload = {
                "model": settings.XAI_MODEL,
                "messages": conversation,
                "tools": tools_schema,
                "tool_choice": "auto",
            }

            try:
                data = await _post_with_retry(client, payload)
            except GrokAPIError as e:
                yield {"type": "error", "message": str(e)}
                return

            choice = data.get("choices", [{}])[0]
            message = choice.get("message", {})
            tool_calls = message.get("tool_calls")

            if not tool_calls:
                # Terminal turn: the model produced a final text answer.
                content = message.get("content", "") or ""
                yield {"type": "text", "content": content}
                yield {"type": "done"}
                return

            # The model wants to call one or more tools. Record the
            # assistant's tool_calls message, then append one "tool" role
            # message per call with its result, per the OpenAI/xAI spec.
            conversation.append(message)

            for call in tool_calls:
                tool_name = call["function"]["name"]
                raw_arguments = call["function"].get("arguments", "{}")
                call_id = call["id"]

                try:
                    validated_args = _validate_tool_arguments(tool_name, raw_arguments)
                except (ValueError, ValidationError) as e:
                    error_message = f"Invalid arguments for '{tool_name}': {e}"
                    yield {"type": "tool_call_error", "tool_name": tool_name, "error": error_message}
                    conversation.append(
                        {
                            "role": "tool",
                            "tool_call_id": call_id,
                            "content": json.dumps({"error": error_message}),
                        }
                    )
                    continue

                yield {
                    "type": "tool_call_start",
                    "tool_name": tool_name,
                    "arguments": validated_args,
                }

                try:
                    result = await _execute_tool(tool_name, validated_args)
                except Exception as e:
                    result = {"error": f"Tool execution failed: {e}"}
                    yield {"type": "tool_call_error", "tool_name": tool_name, "error": str(e)}
                else:
                    yield {"type": "tool_call_result", "tool_name": tool_name, "result": result}

                conversation.append(
                    {
                        "role": "tool",
                        "tool_call_id": call_id,
                        "content": json.dumps(result),
                    }
                )

        # Loop guard: we hit MAX_TOOL_CALLS rounds without a final answer.
        yield {
            "type": "error",
            "message": (
                f"Reached the maximum of {settings.MAX_TOOL_CALLS} tool-call "
                "rounds without a final answer. Stopping to avoid an "
                "infinite loop."
            ),
        }
