"""crm-db on rung 2: one SQLite file, owned by crm-api alone (ADR 0003).

Plain SQL through the standard library. In module 12 the same tables move to Postgres; the queries
barely change, and nobody outside crm-api notices, because they only ever see the HTTP API.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT NOT NULL,
    title       TEXT NOT NULL,
    due_date    TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
"""


@contextmanager
def connect(path: Path) -> Generator[sqlite3.Connection]:
    """Open the database for one unit of work: commit on success, roll back on error, always close."""
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def count_customers(path: Path) -> int:
    """How many customers are loaded; 0 if the database or the table is missing."""
    if not path.exists():
        return 0
    with connect(path) as con:
        try:
            return con.execute("SELECT count(*) FROM customers").fetchone()[0]
        except sqlite3.OperationalError:
            return 0
