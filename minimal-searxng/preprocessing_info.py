def preprocess_images_for_llm(
    search_result: dict,
    query: str,
    max_url_len: int = 120,
) -> str:
    """
    Clean image results for LLM consumption.
    - Strips tracking params from URLs
    - Filters results where title has no overlap with query terms
    - Returns compact numbered list
    """
    results = search_result.get("results", [])
    query_terms = set(query.lower().split())

    lines = []
    skipped = 0

    for i, r in enumerate(results, 1):
        title = r.get("source_title", "").strip()
        image_url = r.get("image_url", "").strip()
        source_url = r.get("source_url", "").strip()

        # ── Filter: skip if title shares no words with query ──────────────
        title_words = set(title.lower().split())
        overlap = query_terms & title_words
        if not overlap:
            skipped += 1
            continue

        # ── Clean: truncate bloated URLs (keep base, strip params) ────────
        def clean_url(url: str) -> str:
            if len(url) <= max_url_len:
                return url
            # cut at first '?' to drop query params
            base = url.split("?")[0]
            return base if len(base) <= max_url_len else base[:max_url_len] + "..."

        lines.append(
            f"[{len(lines)+1}] {title}\n"
            f"    image : {clean_url(image_url)}\n"
            f"    source: {clean_url(source_url)}"
        )

    summary = f"(filtered out {skipped} irrelevant results)\n\n" if skipped else ""
    return summary + "\n\n".join(lines) if lines else "No relevant images found."


def preprocess_for_llm(search_result: dict, min_snippet_len: int = 40) -> str:
    """
    Strip noise and filter low-quality snippets before sending to LLM.
    Returns a compact plaintext block instead of raw JSON.
    """
    results = search_result.get("results", [])
    lines = []

    for i, r in enumerate(results, 1):
        snippet = r.get("snippet", "").strip()

        # Skip snippets that are too short or generic to be useful
        if len(snippet) < min_snippet_len:
            continue

        # Truncate very long snippets — LLM doesn't need 500 chars per result
        if len(snippet) > 200:
            snippet = snippet[:200].rsplit(" ", 1)[0] + "..."

        lines.append(f"[{i}] {r['title']}\n    {snippet}")

    return "\n\n".join(lines) if lines else "No useful snippets found."