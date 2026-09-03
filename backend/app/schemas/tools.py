"""
Pydantic models that define the *shape* of each tool's arguments.

Why this matters for learning: these classes serve TWO purposes at once:
  1. They generate the JSON Schema that we hand to Grok, so the model knows
     what arguments a tool accepts (via .model_json_schema()).
  2. They validate the JSON that Grok sends back when it decides to call a
     tool, so we never execute a tool with malformed/unsafe arguments.

The `Field(description=...)` text is not just documentation for humans —
it is read by the LLM itself as part of the function schema, so write it
as if you were briefing the model on how to use the parameter correctly.
"""

from pydantic import BaseModel, Field


class CalculatorInput(BaseModel):
    """Arguments for the calculator tool."""

    expression: str = Field(
        ...,
        description=(
            "A single arithmetic expression to evaluate, using standard "
            "infix notation. Supported operators: + - * / // % ** and "
            "parentheses for grouping. Supported functions: sqrt(x), "
            "abs(x), round(x, n), min(...), max(...), sum([...]), "
            "log(x), log10(x), sin(x), cos(x), tan(x). Do NOT include "
            "words, units, or currency symbols — only the mathematical "
            "expression itself, e.g. '(3.5 + 12) * 2 / sqrt(4)'."
        ),
    )


class WebSearchInput(BaseModel):
    """Arguments for the web search tool."""

    query: str = Field(
        ...,
        description=(
            "A concise, keyword-optimized search query, similar to what "
            "a human would type into a search engine. Strip filler words "
            "and focus on the core entities/topics. Prefer specific terms "
            "over vague ones — e.g. 'Krebs cycle ATP yield per glucose' "
            "rather than 'how does the Krebs cycle work'."
        ),
    )
    max_results: int = Field(
        default=3,
        ge=1,
        le=10,
        description=(
            "Maximum number of search results to return. Use the default "
            "of 3 for most factual lookups; increase toward 10 only when "
            "the user needs a broad survey of sources or is comparing "
            "multiple viewpoints."
        ),
    )


class NotesSearchInput(BaseModel):
    """Arguments for the notes/knowledge-base retrieval tool (RAG)."""

    query: str = Field(
        ...,
        description=(
            "A natural-language question or topic to search for in the "
            "user's uploaded study materials (PDFs, Markdown notes). "
            "Phrase it as a semantic query, not a keyword list — e.g. "
            "'how does the professor define marginal utility' rather than "
            "'marginal utility definition'. Use this tool whenever the "
            "user references 'my notes', 'the document I uploaded', 'the "
            "reading', or asks something that might be covered in "
            "materials they've shared, before falling back to general "
            "knowledge or web search."
        ),
    )
    top_k: int = Field(
        default=5,
        ge=1,
        le=20,
        description=(
            "Number of top-matching chunks to retrieve. Use the default "
            "of 5 for a focused answer; increase toward 15-20 only when "
            "the user wants a comprehensive summary spanning many parts "
            "of a document."
        ),
    )


class CodeExecutionInput(BaseModel):
    """Arguments for the sandboxed Python code execution tool."""

    code: str = Field(
        ...,
        description=(
            "Complete, self-contained Python 3 source code to execute. "
            "The code runs in an isolated subprocess with no network "
            "access, a 5-second CPU time limit, and a 512MB memory limit "
            "— write short, focused scripts (data transforms, simulations, "
            "algorithm demonstrations, plotting math) rather than anything "
            "long-running. Use print() to emit any output you want the "
            "user to see; the return value of the script is not captured, "
            "only stdout/stderr. Do not attempt file I/O, subprocess "
            "spawning, or network calls — they will be blocked or fail."
        ),
    )
