"""
Converts a Pydantic model into an xAI/OpenAI-compliant function-calling
tool schema, with zero framework dependency.

This is the piece that replaces what LangChain's `@tool` decorator or
LlamaIndex's `FunctionTool` would normally do for you. Understanding this
function is the key to understanding "raw" function calling: at the end
of the day, tool calling is just JSON Schema shipped inside a chat request.
"""

from typing import Any, Dict, Type

from pydantic import BaseModel


def pydantic_to_xai_tool(
    pydantic_cls: Type[BaseModel],
    name: str,
    description: str,
) -> Dict[str, Any]:
    """
    Build a single tool definition in the shape the xAI/OpenAI
    chat.completions API expects:

        {
          "type": "function",
          "function": {
            "name": "...",
            "description": "...",
            "parameters": { <JSON Schema> }
          }
        }

    Args:
        pydantic_cls: The Pydantic model describing the tool's arguments.
        name: The function name the LLM will use to invoke this tool.
              Must match a key in TOOL_REGISTRY.
        description: A natural-language description of WHEN to use this
              tool (not how — the "how" lives in the field descriptions).

    Returns:
        A dict ready to be placed directly into the `tools` array of an
        xAI/OpenAI chat completion request.
    """
    schema = pydantic_cls.model_json_schema()

    # Pydantic v2 emits a "title" key at the top level and sometimes on
    # nested fields; OpenAI/xAI's function schema doesn't need it and some
    # providers are picky about unexpected keys, so we strip it at the
    # top level to keep the payload minimal and predictable.
    schema.pop("title", None)

    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": schema,
        },
    }
