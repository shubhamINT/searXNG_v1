from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import httpx


class InternetSearchTool:
    """Async SearXNG search client for AI agents."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        timeout: float = 20.0,
        default_results: int = 5,
        api_key: Optional[str] = None,
    ) -> None:
        self.base_url = (
            base_url or os.getenv("SEARXNG_BASE_URL", "http://localhost:8080")
        ).rstrip("/")
        self.timeout = timeout
        self.default_results = default_results
        self.api_key = api_key or os.getenv("SEARXNG_API_KEY")

    async def search(
        self,
        query: str,
        num_results: Optional[int] = None,
        language: str = "en",
        safesearch: int = 1,
        categories: str = "general",
        engines: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        if not query or not query.strip():
            return {"ok": False, "error": "Query cannot be empty", "results": []}

        params: Dict[str, Any] = {
            "q": query.strip(),
            "format": "json",
            "language": language,
            "safesearch": safesearch,
            "categories": categories,
        }

        if engines:
            params["engines"] = ",".join(engines)

        headers: Dict[str, str] = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    f"{self.base_url}/search",
                    params=params,
                    headers=headers,
                )
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPStatusError as exc:
            return {
                "ok": False,
                "error": f"HTTP {exc.response.status_code}: {exc.response.text}",
                "results": [],
            }
        except httpx.HTTPError as exc:
            return {"ok": False, "error": f"HTTP error: {exc}", "results": []}
        except ValueError:
            return {
                "ok": False,
                "error": "Invalid JSON response from search API",
                "results": [],
            }

        raw_results = data.get("results", [])
        limit = num_results if num_results is not None else self.default_results

        results = []
        for item in raw_results[:limit]:
            results.append(
                {
                    "title": item.get("title"),
                    "url": item.get("url"),
                    "snippet": item.get("content"),
                    "engine": item.get("engine"),
                    "score": item.get("score"),
                }
            )

        return {
            "ok": True,
            "query": query,
            "count": len(results),
            "results": results,
        }


if __name__ == "__main__":
    import asyncio

    async def _main() -> None:
        tool = InternetSearchTool(base_url="http://localhost:8080")
        output = await tool.search("latest AI agent frameworks", num_results=5)
        print(output)

    asyncio.run(_main())
