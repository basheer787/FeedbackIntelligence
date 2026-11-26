"""Evidence-based aggregates derived only from saved analysis records."""

from __future__ import annotations

from collections import Counter
from typing import Any


def summarize_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    sentiment_counts = Counter((row.get("sentiment") or "unavailable") for row in records)
    language_counts = Counter((row.get("detected_language") or "unknown") for row in records)
    negative_rows = [row for row in records if row.get("sentiment") == "negative"]
    negative_aspects = Counter(
        aspect.get("aspect", "unknown")
        for row in negative_rows
        for aspect in row.get("aspects", [])
        if aspect.get("sentiment") in {"negative", "mixed"}
    )
    negative_terms = Counter(
        term.get("term", "")
        for row in negative_rows
        for term in row.get("keywords", [])
        if term.get("term")
    )
    positive_aspects = Counter(
        aspect.get("aspect", "unknown")
        for row in records if row.get("sentiment") == "positive"
        for aspect in row.get("aspects", [])
        if aspect.get("sentiment") == "positive"
    )
    return {
        "total": len(records),
        "sentiments": dict(sentiment_counts),
        "languages": dict(language_counts),
        "negative_count": len(negative_rows),
        "negative_aspects": negative_aspects.most_common(5),
        "negative_terms": negative_terms.most_common(8),
        "positive_aspects": positive_aspects.most_common(5),
        "negative_examples": [row for row in negative_rows[:5]],
        "evidence_note": "All counts come from stored feedback analyses. Aspect and keyword groups use the documented lexical baseline.",
    }
