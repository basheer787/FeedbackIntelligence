"""Local FastAPI service for the React feedback intelligence dashboard."""

from __future__ import annotations

import json
import os
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.database.repository import list_feedback, save
from backend.nlp.topics import discover_topics
from backend.services.analyzer import analyze_feedback
from backend.services.insights import summarize_records


PROJECT_ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"
METRICS_PATH = PROJECT_ROOT / "reports" / "baseline_metrics.json"
REVIEW_METRICS_PATH = PROJECT_ROOT / "reports" / "review_model_comparison.json"

app = FastAPI(title="Feedback Intelligence API", version="1.0.0")
cors_origins = [origin.strip().rstrip("/") for origin in
                os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
                if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class AnalyzeRequest(BaseModel):
    feedback_text: str = Field(min_length=1, max_length=10_000)
    feedback_id: str | None = Field(default=None, max_length=200)
    product: str | None = Field(default=None, max_length=200)
    language: str | None = Field(default=None, max_length=8)
    translate: bool = False


class BatchRequest(BaseModel):
    rows: list[dict[str, Any]] = Field(min_length=1, max_length=1000)
    text_column: str = Field(min_length=1, max_length=200)
    id_column: str | None = None
    product_column: str | None = None
    translate: bool = False


def _filtered_records(start_date: date | None = None, end_date: date | None = None,
                      product: str | None = None) -> list[dict[str, Any]]:
    records = list_feedback(limit=1000)
    if product:
        records = [row for row in records if row.get("product") == product]
    if start_date or end_date:
        filtered = []
        for row in records:
            try:
                row_date = date.fromisoformat(str(row.get("created_at", ""))[:10])
            except ValueError:
                continue
            if start_date and row_date < start_date:
                continue
            if end_date and row_date > end_date:
                continue
            filtered.append(row)
        records = filtered
    return records


def _public_record(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row.get("id"), "feedback_id": row.get("source_id"),
        "feedback_text": row.get("feedback_text"), "product": row.get("product"),
        "language": row.get("detected_language") or "unknown",
        "sentiment": row.get("sentiment") or "unavailable",
        "confidence": row.get("sentiment_confidence"), "created_at": row.get("created_at"),
        "keywords": row.get("keywords", []), "aspects": row.get("aspects", []),
    }


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "feedback-intelligence"}


@app.get("/api/summary")
def summary(start_date: date | None = None, end_date: date | None = None,
            product: str | None = None) -> dict[str, Any]:
    records = _filtered_records(start_date, end_date, product)
    result = summarize_records(records)
    dates = [str(row.get("created_at", ""))[:10] for row in records if row.get("created_at")]
    result["date_range"] = {"start": min(dates) if dates else None, "end": max(dates) if dates else None}
    result["products"] = sorted({row["product"] for row in list_feedback()
                                 if row.get("product") and str(row["product"]).strip()})
    result["records"] = [_public_record(row) for row in records[:8]]
    trend: dict[str, Counter] = {}
    for row in records:
        day = str(row.get("created_at", ""))[:10]
        label = row.get("sentiment") or "unavailable"
        if day:
            trend.setdefault(day, Counter())[label] += 1
    result["trends"] = [
        {"date": day, **dict(counts)} for day, counts in sorted(trend.items())
    ]
    return result


@app.get("/api/feedback")
def feedback(limit: int = Query(default=500, ge=1, le=1000), search: str | None = None,
             sentiment: str | None = None, language: str | None = None,
             product: str | None = None) -> dict[str, Any]:
    records = list_feedback(limit=1000)
    if search:
        needle = search.casefold()
        records = [row for row in records if needle in (row.get("feedback_text") or "").casefold()
                   or needle in (row.get("product") or "").casefold()]
    if sentiment:
        records = [row for row in records if row.get("sentiment") == sentiment]
    if language:
        records = [row for row in records if row.get("detected_language") == language]
    if product:
        records = [row for row in records if row.get("product") == product]
    return {"total": len(records), "records": [_public_record(row) for row in records[:limit]]}


@app.post("/api/analyze")
def analyze(request: AnalyzeRequest) -> dict[str, Any]:
    try:
        result = analyze_feedback(
            request.feedback_text,
            language_override=request.language,
            product=request.product,
            source_id=request.feedback_id,
            enable_translation=request.translate,
        )
        result["record_id"] = save(result)
        return result
    except (ValueError, RuntimeError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/batch")
def batch(request: BatchRequest) -> dict[str, Any]:
    results = []
    for index, row in enumerate(request.rows, start=1):
        text = str(row.get(request.text_column) or "").strip()
        feedback_id = str(row.get(request.id_column) or "").strip() or None if request.id_column else None
        product = str(row.get(request.product_column) or "").strip() or None if request.product_column else None
        if not text:
            results.append({"row": index, "status": "error", "error": "Feedback text is empty."})
            continue
        try:
            result = analyze_feedback(text, product=product, source_id=feedback_id,
                                      enable_translation=request.translate)
            result["record_id"] = save(result)
            results.append({"row": index, "status": "analyzed", **_public_record({
                "id": result["record_id"], "source_id": feedback_id, "feedback_text": text,
                "product": product, "detected_language": result["language"]["code"],
                "sentiment": result["sentiment"].get("label"),
                "sentiment_confidence": result["sentiment"].get("confidence"),
                "created_at": date.today().isoformat(), "keywords": result.get("keywords", []),
                "aspects": result.get("aspects", []),
            }), "translation": result.get("translation", {}).get("text"),
                "sentiment_note": result.get("sentiment", {}).get("note")})
        except (ValueError, RuntimeError, TypeError) as exc:
            results.append({"row": index, "status": "error", "error": str(exc),
                            "feedback_id": feedback_id, "feedback_text": text[:600]})
    return {"processed": sum(row["status"] == "analyzed" for row in results),
            "invalid": sum(row["status"] == "error" for row in results), "results": results}


@app.get("/api/topics")
def topics(n_topics: int = Query(default=8, ge=2, le=12),
           start_date: date | None = None, end_date: date | None = None,
           product: str | None = None) -> dict[str, Any]:
    records = _filtered_records(start_date, end_date, product)
    if len(records) < 3:
        return {"total": len(records), "topics": [], "note": "Analyze at least three messages to discover topics."}
    try:
        found = discover_topics([row["feedback_text"] for row in records], n_topics=n_topics)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    output = []
    for item in found:
        members = [records[i] for i in item["indices"]]
        sentiments = Counter(row.get("sentiment") or "unavailable" for row in members)
        output.append({
            "id": item["topic_id"], "label": item["label"], "keywords": item["keywords"],
            "count": item["count"], "share": item["count"] / len(records),
            "sentiment": sentiments.most_common(1)[0][0],
            "sentiment_counts": dict(sentiments),
            "language_counts": dict(Counter(row.get("detected_language") or "unknown" for row in members)),
            "examples": [row["feedback_text"] for row in members[:3]],
        })
    return {"total": len(records), "topics": sorted(output, key=lambda row: row["count"], reverse=True),
            "note": "TF-IDF/KMeans topic clusters are exploratory; labels are representative terms, not verified categories."}


@app.get("/api/evaluation")
def evaluation() -> dict[str, Any]:
    if not METRICS_PATH.exists():
        raise HTTPException(status_code=404, detail="No evaluation report has been generated yet.")
    return json.loads(METRICS_PATH.read_text(encoding="utf-8"))


@app.get("/api/evaluation/reviews")
def review_evaluation() -> dict[str, Any]:
    if not REVIEW_METRICS_PATH.exists():
        raise HTTPException(status_code=404, detail="No customer-review evaluation report has been generated yet.")
    return json.loads(REVIEW_METRICS_PATH.read_text(encoding="utf-8"))


if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str = ""):
        requested = (FRONTEND_DIST / path).resolve()
        if requested.is_relative_to(FRONTEND_DIST.resolve()) and requested.is_file():
            return FileResponse(requested)
        return FileResponse(FRONTEND_DIST / "index.html")
