"""
The `search_notes` tool: retrieves relevant chunks from the user's
uploaded documents via Qdrant hybrid search.

Kept deliberately thin — all the vector DB mechanics live in
core/vector_db.py. This module's only job is to adapt that generic
search into the {input args} -> {tool result dict} shape every tool in
the registry conforms to, and to format results the way we want the LLM
to see them (compact, with citable source metadata).
"""

from typing import Any

from app.core.vector_db import hybrid_search


def run_notes_search(query: str, top_k: int = 5) -> dict[str, Any]:
    """
    Search the user's indexed study materials for chunks relevant to
    `query`. Returns a dict with a `results` list — each item has the
    chunk text plus enough source metadata (filename, page) for the
    model to cite where the information came from.

    Never raises: vector DB / embedding failures are caught and returned
    as a structured error so the agent loop can report them back to the
    model gracefully instead of crashing the whole request.
    """
    try:
        raw_results = hybrid_search(query=query, top_k=top_k)
    except Exception as e:
        return {"error": f"Notes search failed: {e}"}

    if not raw_results:
        return {
            "results": [],
            "note": (
                "No matching chunks found. Either no documents have been "
                "uploaded yet, or none are relevant to this query."
            ),
        }

    formatted = [
        {
            "filename": item.get("filename", "unknown"),
            "page_number": item.get("page_number"),
            "chunk_text": item.get("chunk_text", ""),
            "relevance_score": round(float(item.get("score", 0.0)), 4),
        }
        for item in raw_results
    ]

    return {"results": formatted}
