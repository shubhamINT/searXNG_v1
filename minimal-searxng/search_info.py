#!/usr/bin/env python3
"""Fast async info-search client for a local SearXNG instance."""

from __future__ import annotations

import argparse
import asyncio
import json
import time
from typing import Any

import httpx

DEFAULT_BASE_URL = "http://127.0.0.1:8090"
DEFAULT_LIMIT = 10
DEFAULT_TIMEOUT = 3.0


def _error_payload(message: str, query: str, source: str) -> dict[str, Any]:
    return {
        "error": True,
        "message": message,
        "query": query,
        "source": source,
    }


def _format_http_error(exc: httpx.HTTPError) -> str:
    detail = str(exc).strip()
    if not detail:
        detail = repr(exc)
    return f"{exc.__class__.__name__}: {detail}"


async def search_info(
    query: str,
    limit: int = DEFAULT_LIMIT,
    base_url: str = DEFAULT_BASE_URL,
    timeout: float = DEFAULT_TIMEOUT,
) -> dict[str, Any]:
    """Search general web results from SearXNG and return compact JSON.

    Output envelope:
    - query: original query string
    - count: number of returned results
    - results: list of {title, url, snippet, engine}
    - took_ms: request + parse time in milliseconds
    - source: SearXNG base URL

    On failure, returns:
    - error: true
    - message, query, source
    """
    q = (query or "").strip()
    source = base_url.rstrip("/")

    if not q:
        return _error_payload("query must be a non-empty string", q, source)
    if limit <= 0:
        return _error_payload("limit must be a positive integer", q, source)
    if timeout <= 0:
        return _error_payload("timeout must be a positive number", q, source)

    search_url = f"{source}/search"
    params = {
        "q": q,
        "format": "json",
    }

    start = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(search_url, params=params)
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPError as exc:
        return _error_payload(f"request failed: {_format_http_error(exc)}", q, source)
    except ValueError as exc:
        return _error_payload(f"invalid JSON response: {exc}", q, source)

    raw_results = data.get("results", [])
    normalized: list[dict[str, Any]] = []
    for item in raw_results[:limit]:
        normalized.append(
            {
                "title": item.get("title") or "",
                "url": item.get("url") or "",
                "snippet": item.get("content") or "",
                "engine": item.get("engine") or "",
            }
        )

    took_ms = round((time.perf_counter() - start) * 1000, 2)
    return {
        "query": q,
        "count": len(normalized),
        "results": normalized,
        "took_ms": took_ms,
        "source": source,
    }


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Search web info via local SearXNG")
    parser.add_argument("query", help="Search query")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="Max results")
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help="SearXNG base URL (default: http://127.0.0.1:8090)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help="Request timeout in seconds",
    )
    return parser.parse_args()


async def _main() -> int:
    args = _parse_args()
    payload = await search_info(
        query=args.query,
        limit=args.limit,
        base_url=args.base_url,
        timeout=args.timeout,
    )
    print(json.dumps(payload, ensure_ascii=True, separators=(",", ":")))
    return 1 if payload.get("error") else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_main()))
