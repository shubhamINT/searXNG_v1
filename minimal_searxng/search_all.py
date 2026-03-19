#!/usr/bin/env python3
"""Async SearXNG client — web info + image search."""

from __future__ import annotations

import argparse
import asyncio
import json
import time
from typing import Any

import httpx

try:
    from minimal_searxng.preprocessing_info import (
        preprocess_for_llm,
        preprocess_images_for_llm,
    )
except ModuleNotFoundError:
    from preprocessing_info import preprocess_for_llm, preprocess_images_for_llm

DEFAULT_BASE_URL = "http://127.0.0.1:8090"
DEFAULT_LIMIT = 10
DEFAULT_TIMEOUT = 3.0
SearchResult = dict[str, Any] | str


# ── shared helpers ────────────────────────────────────────────────────────────


def _error_payload(message: str, query: str, source: str) -> dict[str, Any]:
    return {"error": True, "message": message, "query": query, "source": source}


def _fmt_http_error(exc: httpx.HTTPError) -> str:
    detail = str(exc).strip() or repr(exc)
    return f"{exc.__class__.__name__}: {detail}"


async def _get_json(
    url: str,
    params: dict[str, str],
    timeout: float,
) -> dict[str, Any]:
    """Single shared HTTP call. Raises httpx.HTTPError or ValueError."""
    async with httpx.AsyncClient(timeout=timeout) as client:
        r = await client.get(url, params=params)
        r.raise_for_status()
        return r.json()


# ── search functions ──────────────────────────────────────────────────────────


async def search_info(
    query: str,
    limit: int = DEFAULT_LIMIT,
    base_url: str = DEFAULT_BASE_URL,
    timeout: float = DEFAULT_TIMEOUT,
) -> SearchResult:
    """General web search → {title, url, snippet, engine}"""
    q, source = query.strip(), base_url.rstrip("/")
    if not q:
        return _error_payload("empty query", q, source)
    if limit <= 0:
        return _error_payload("limit must be > 0", q, source)

    t0 = time.perf_counter()
    try:
        data = await _get_json(
            f"{source}/search",
            {"q": q, "format": "json"},
            timeout,
        )
    except httpx.HTTPError as e:
        return _error_payload(f"request failed: {_fmt_http_error(e)}", q, source)
    except ValueError as e:
        return _error_payload(f"bad JSON: {e}", q, source)

    results = [
        {
            "title": item.get("title") or "",
            "url": item.get("url") or "",
            "snippet": item.get("content") or "",
            "engine": item.get("engine") or "",
        }
        for item in data.get("results", [])[:limit]
    ]
    raw_results = {
        "query": q,
        "count": len(results),
        "results": results,
        "took_ms": round((time.perf_counter() - t0) * 1000, 2),
        "source": source,
    }

    results = preprocess_for_llm(raw_results)
    return results if isinstance(results, str) else raw_results


async def search_images(
    query: str,
    limit: int = DEFAULT_LIMIT,
    base_url: str = DEFAULT_BASE_URL,
    timeout: float = DEFAULT_TIMEOUT,
) -> SearchResult:
    """Image search → {image_url, source_url, source_title}"""
    q, source = query.strip(), base_url.rstrip("/")
    if not q:
        return _error_payload("empty query", q, source)
    if limit <= 0:
        return _error_payload("limit must be > 0", q, source)

    t0 = time.perf_counter()
    try:
        data = await _get_json(
            f"{source}/search",
            {"q": q, "format": "json", "categories": "images"},
            timeout,
        )
    except httpx.HTTPError as e:
        return _error_payload(f"request failed: {_fmt_http_error(e)}", q, source)
    except ValueError as e:
        return _error_payload(f"bad JSON: {e}", q, source)

    results: list[dict[str, Any]] = []
    for item in data.get("results", []):
        img = item.get("img_src") or item.get("thumbnail_src") or ""
        if not img:
            continue
        results.append(
            {
                "image_url": img,
                "source_url": item.get("url") or "",
                "source_title": item.get("title") or "",
            }
        )
        if len(results) >= limit:
            break

    raw_results = {
        "query": q,
        "count": len(results),
        "results": results,
        "took_ms": round((time.perf_counter() - t0) * 1000, 2),
        "source": source,
    }
    processed = preprocess_images_for_llm(raw_results, q)
    return processed if isinstance(processed, str) else raw_results


# ── CLI ───────────────────────────────────────────────────────────────────────


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Query local SearXNG")
    p.add_argument("mode", choices=["info", "images"], help="Search mode")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    p.add_argument("--base-url", default=DEFAULT_BASE_URL)
    p.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    return p.parse_args()


async def _main() -> int:
    args = _parse_args()
    fn = search_images if args.mode == "images" else search_info
    result = await fn(args.query, args.limit, args.base_url, args.timeout)
    if isinstance(result, str):
        print(result)
        return 0

    print(json.dumps(result, ensure_ascii=True, separators=(",", ":")))
    return 1 if result.get("error") else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_main()))
