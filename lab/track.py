"""Run tracking: every experiment run is one row in a local SQLite file."""
import json
import secrets
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from lab import LAB_ROOT

DEFAULT_DB = LAB_ROOT / "runs.db"

_SCHEMA = """CREATE TABLE IF NOT EXISTS runs (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT UNIQUE NOT NULL,
    experiment TEXT NOT NULL,
    created_at TEXT NOT NULL,
    config TEXT NOT NULL,
    metrics TEXT NOT NULL
)"""


def log_run(experiment: str, config: dict, metrics: dict, db: Path = DEFAULT_DB) -> str:
    run_id = secrets.token_hex(4)
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute(_SCHEMA)
        conn.execute(
            "INSERT INTO runs (run_id, experiment, created_at, config, metrics) VALUES (?, ?, ?, ?, ?)",
            (run_id, experiment, created_at, json.dumps(config), json.dumps(metrics)),
        )
    return run_id


def list_runs(experiment: str | None = None, db: Path = DEFAULT_DB) -> list[dict]:
    if not Path(db).exists():
        return []
    query = "SELECT run_id, experiment, created_at, config, metrics FROM runs"
    params: tuple = ()
    if experiment is not None:
        query += " WHERE experiment = ?"
        params = (experiment,)
    query += " ORDER BY seq DESC"
    with closing(sqlite3.connect(db)) as conn:
        conn.execute(_SCHEMA)
        rows = conn.execute(query, params).fetchall()
    return [
        {"run_id": r[0], "experiment": r[1], "created_at": r[2],
         "config": json.loads(r[3]), "metrics": json.loads(r[4])}
        for r in rows
    ]
