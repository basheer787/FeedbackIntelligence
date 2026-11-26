"""Persist analyzed feedback in local SQLite or hosted PostgreSQL."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any


def _database_url() -> str | None:
    value = os.getenv("DATABASE_URL", "").strip()
    if value.startswith("postgres://"):
        value = "postgresql://" + value[len("postgres://"):]
    if value.startswith("postgresql+psycopg://"):
        value = "postgresql://" + value[len("postgresql+psycopg://"):]
    return value or None


def connect():
    url = _database_url()
    if url:
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise RuntimeError("Install psycopg[binary] to use DATABASE_URL.") from exc
        db = psycopg.connect(url, row_factory=dict_row, connect_timeout=10)
        db.execute("""CREATE TABLE IF NOT EXISTS feedback (
            id BIGSERIAL PRIMARY KEY,
            source_id TEXT,
            feedback_text TEXT NOT NULL,
            product TEXT,
            detected_language TEXT,
            language_confidence DOUBLE PRECISION,
            translated_text TEXT,
            sentiment TEXT,
            sentiment_confidence DOUBLE PRECISION,
            sentiment_probabilities TEXT,
            sentiment_model TEXT,
            sentiment_status TEXT,
            keywords TEXT NOT NULL,
            aspects TEXT NOT NULL,
            emotions TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        return db

    path = Path(os.getenv("FEEDBACK_DB_PATH", "data/feedback.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS feedback (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source_id TEXT,
        feedback_text TEXT NOT NULL,
        product TEXT,
        detected_language TEXT,
        language_confidence REAL,
        translated_text TEXT,
        sentiment TEXT,
        sentiment_confidence REAL,
        sentiment_probabilities TEXT,
        sentiment_model TEXT,
        sentiment_status TEXT,
        keywords TEXT NOT NULL,
        aspects TEXT NOT NULL,
        emotions TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    existing = {row["name"] for row in db.execute("PRAGMA table_info(feedback)").fetchall()}
    if "sentiment_model" not in existing:
        db.execute("ALTER TABLE feedback ADD COLUMN sentiment_model TEXT")
    db.commit()
    return db


@contextmanager
def connection():
    db = connect()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _sql(statement: str) -> str:
    return statement.replace("?", "%s") if _database_url() else statement


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def save(result: dict[str, Any]) -> int:
    values = (
        result.get("source_id"), result["feedback_text"], result.get("product"),
        result.get("language", {}).get("code"), result.get("language", {}).get("confidence"),
        result.get("translation", {}).get("text"),
        result.get("sentiment", {}).get("label"), result.get("sentiment", {}).get("confidence"),
        _json(result.get("sentiment", {}).get("probabilities", {})),
        result.get("sentiment", {}).get("model"), result.get("sentiment", {}).get("status", "ok"),
        _json(result.get("keywords", [])), _json(result.get("aspects", [])),
        _json(result.get("emotions", {})),
    )
    with connection() as db:
        statement = """INSERT INTO feedback
            (source_id, feedback_text, product, detected_language, language_confidence,
             translated_text, sentiment, sentiment_confidence, sentiment_probabilities,
             sentiment_model, sentiment_status, keywords, aspects, emotions)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"""
        if _database_url():
            row = db.execute(_sql(statement) + " RETURNING id", values).fetchone()
            return int(row["id"])
        return int(db.execute(statement, values).lastrowid)


def update_by_source_id(result: dict[str, Any]) -> int:
    source_id = result.get("source_id")
    if not source_id:
        return 0
    sentiment = result.get("sentiment", {})
    values = (
        sentiment.get("label"), sentiment.get("confidence"), _json(sentiment.get("probabilities", {})),
        sentiment.get("model"), sentiment.get("status", "ok"), _json(result.get("keywords", [])),
        _json(result.get("aspects", [])), _json(result.get("emotions", {})), source_id,
    )
    with connection() as db:
        cursor = db.execute(_sql("""UPDATE feedback SET sentiment=?, sentiment_confidence=?,
            sentiment_probabilities=?, sentiment_model=?, sentiment_status=?, keywords=?, aspects=?, emotions=?
            WHERE source_id=?"""), values)
        return int(cursor.rowcount)


def list_feedback(limit: int = 1000) -> list[dict[str, Any]]:
    with connection() as db:
        rows = db.execute(_sql("SELECT * FROM feedback ORDER BY id DESC LIMIT ?"), (limit,)).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        if item.get("created_at") is not None:
            item["created_at"] = str(item["created_at"])
        for key in ("sentiment_probabilities", "keywords", "aspects", "emotions"):
            item[key] = json.loads(item[key] or "{}")
        result.append(item)
    return result


def count_feedback() -> int:
    with connection() as db:
        return int(db.execute("SELECT COUNT(*) FROM feedback").fetchone()[0])
