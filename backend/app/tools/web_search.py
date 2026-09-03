"""
Async web search tool.

Primary provider: Tavily (purpose-built for LLM agents, returns clean
snippets). Fallback provider: DuckDuckGo's free HTML endpoint, used only
if Tavily errors out (e.g. bad/missing key, rate limit, network issue) so
the assistant can degrade gracefully instead of hard-failing the tool call.
"""

import re
from typing import Any, Dict, List

import httpx

from app.config import settings

_DDG_HTML_URL = "https://duckduckgo.com/html/"


def _sanitize_snippet(text: str) -> str:
    """Strip HTML tags / excess whitespace from a snippet."""
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


async def _search_tavily(query: str, max_results: int) -> List[Dict[str, str]]:
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            "https://api.tavily.com/search",
            json={
                "api_key": settings.TAVILY_API_KEY,
                "query": query,
                "max_results": max_results,
                "search_depth": "basic",
            },
        )
        resp.raise_for_status()
        data = resp.json()

    results = []
    for item in data.get("results", [])[:max_results]:
        results.append(
            {
                "title": item.get("title", "") or "Untitled",
                "url": item.get("url", ""),
                "snippet": _sanitize_snippet(item.get("content", "")),
            }
        )
    return results


async def _search_duckduckgo(query: str, max_results: int) -> List[Dict[str, str]]:
    """Fallback: scrape DuckDuckGo's no-JS HTML results page."""
    async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
        resp = await client.post(
            _DDG_HTML_URL,
            data={"q": query},
            headers={"User-Agent": "Mozilla/5.0 (AgenticStudyAssistant/1.0)"},
        )
        resp.raise_for_status()
        html = resp.text

    # Minimal, dependency-free scraping of DDG's result blocks.
    blocks = re.findall(
        r'<a rel="nofollow" class="result__a" href="(.*?)".*?>(.*?)</a>.*?'
        r'<a class="result__snippet".*?>(.*?)</a>',
        html,
        flags=re.DOTALL,
    )

    results = []
    for url, title, snippet in blocks[:max_results]:
        results.append(
            {
                "title": _sanitize_snippet(title),
                "url": url,
                "snippet": _sanitize_snippet(snippet),
            }
        )
    return results


async def run_web_search(query: str, max_results: int = 3) -> Dict[str, Any]:
    """
    Run a web search and return sanitized results.

    Returns:
        {"results": [{"title", "url", "snippet"}, ...]} on success, or
        {"error": "<message>"} if every provider failed.
    """
    try:
        results = await _search_tavily(query, max_results)
        if results:
            return {"results": results, "provider": "tavily"}
    except Exception:
        # Fall through to the backup provider below.
        pass

    try:
        results = await _search_duckduckgo(query, max_results)
        return {"results": results, "provider": "duckduckgo"}
    except Exception as e:
        return {"error": f"All search providers failed: {e}"}
