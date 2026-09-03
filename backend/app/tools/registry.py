"""
The single source of truth connecting three things for every tool:
  1. The string name the LLM uses to call it
  2. The Pydantic schema used to validate its arguments
  3. The Python function that actually executes it

Adding a new tool later (e.g. a "flashcard_generator" tool) means adding
ONE entry here — nothing else in the request/response loop needs to change.
This is the pattern that framework libraries hide from you; here it's
explicit and about 40 lines long.
"""

from typing import Any, Awaitable, Callable, Dict, List

from app.schemas.tools import (
    CalculatorInput,
    CodeExecutionInput,
    NotesSearchInput,
    WebSearchInput,
)
from app.tools.calculator import run_calculator
from app.tools.code_executor import run_python_code
from app.tools.notes_retrieval import run_notes_search
from app.tools.schema_engine import pydantic_to_xai_tool
from app.tools.web_search import run_web_search

# --- Tool metadata: name -> (pydantic schema, description, executor) ---

_TOOL_DEFINITIONS = {
    "calculator": {
        "schema": CalculatorInput,
        "description": (
            "Evaluate a precise arithmetic expression. Use this whenever "
            "the user asks a question requiring exact numeric computation "
            "(sums, percentages, unit conversions, statistics) rather than "
            "estimating the answer yourself."
        ),
        "executor": lambda args: run_calculator(**args),
    },
    "web_search": {
        "schema": WebSearchInput,
        "description": (
            "Search the live web for current information. Use this for "
            "facts that may have changed recently, topics outside general "
            "knowledge, or when the user explicitly asks you to look "
            "something up or cite a source."
        ),
        "executor": lambda args: run_web_search(**args),
    },
    "search_notes": {
        "schema": NotesSearchInput,
        "description": (
            "Search the user's uploaded study materials (PDFs, Markdown "
            "notes) for relevant passages. Use this whenever the user "
            "refers to 'my notes', 'the reading', 'the document I "
            "uploaded', or asks a question that their course materials "
            "would plausibly answer — prefer this over general knowledge "
            "or web search when the question is specific to material "
            "they've shared with you."
        ),
        "executor": lambda args: run_notes_search(**args),
    },
    "run_python_code": {
        "schema": CodeExecutionInput,
        "description": (
            "Execute a short, self-contained Python script in a sandboxed "
            "subprocess and return its stdout/stderr. Use this for exact "
            "computation that goes beyond simple arithmetic — simulations, "
            "algorithm walkthroughs, statistics on a small dataset the "
            "user gives you inline, or verifying a formula numerically. "
            "The sandbox has no network access and a 5-second CPU limit, "
            "so keep scripts short and print() whatever the user should see."
        ),
        "executor": lambda args: run_python_code(**args),
    },
}

# name -> callable(args_dict) -> dict | Awaitable[dict]
TOOL_REGISTRY: Dict[str, Callable[[Dict[str, Any]], Any]] = {
    name: definition["executor"] for name, definition in _TOOL_DEFINITIONS.items()
}

# name -> Pydantic model, used to validate LLM-supplied arguments
TOOL_SCHEMAS: Dict[str, Any] = {
    name: definition["schema"] for name, definition in _TOOL_DEFINITIONS.items()
}


def GET_ALL_XAI_TOOLS() -> List[Dict[str, Any]]:
    """Build the `tools` array to send with every chat completion request."""
    return [
        pydantic_to_xai_tool(
            pydantic_cls=definition["schema"],
            name=name,
            description=definition["description"],
        )
        for name, definition in _TOOL_DEFINITIONS.items()
    ]
