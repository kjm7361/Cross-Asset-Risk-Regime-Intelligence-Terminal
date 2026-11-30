"""Durable server-local scenario snapshots beside the existing market cache."""
from contextlib import closing
from datetime import datetime, timezone
import json
import sqlite3
from uuid import uuid4


def connect(data_dir):
    data_dir.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(data_dir / "stress_scenarios.db", timeout=5)
    connection.execute("CREATE TABLE IF NOT EXISTS scenarios (id TEXT PRIMARY KEY, saved_at TEXT NOT NULL, body TEXT NOT NULL)")
    return connection


def save(data_dir, request, dataset_id, rows):
    timestamp = datetime.now(timezone.utc).isoformat()
    ident = uuid4().hex
    resolved = [{"portfolio": row["portfolio"], "scenario": row["scenario"],
                 "weights": row["result"]["metadata"]["weights"] if row["result"] else None,
                 "dataset_id": row["result"]["metadata"]["dataset_id"] if row["result"] else None,
                 "error": row.get("error")} for row in rows]
    body = {**request.model_dump(mode="json"), "saved_at": timestamp, "id": ident,
            "dataset_id": dataset_id, "resolved": resolved}
    with closing(connect(data_dir)) as connection, connection:
        connection.execute("INSERT INTO scenarios VALUES (?, ?, ?)", (ident, timestamp, json.dumps(body)))
    return body


def retrieve(data_dir, ident=None):
    with closing(connect(data_dir)) as connection:
        if ident:
            row = connection.execute("SELECT body FROM scenarios WHERE id=?", (ident,)).fetchone()
            return json.loads(row[0]) if row else None
        return [json.loads(row[0]) for row in connection.execute("SELECT body FROM scenarios ORDER BY saved_at DESC LIMIT 100")]
