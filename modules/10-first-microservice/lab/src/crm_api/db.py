"""crm-db: one SQLite file on rung 2, Postgres from module 12 on. Owned by crm-api alone (ADR 0003).

Plain SQL. The same queries run on both databases; this file hides the three differences:

| | SQLite | Postgres |
|---|---|---|
| Where | a file path (`CRM_API_DB_PATH`) | a URL (`CRM_API_DB_URL=postgresql://…`) |
| Parameters | `?` | `%s` (rewritten here) |
| Auto-numbered ids | `INTEGER PRIMARY KEY AUTOINCREMENT` | `GENERATED ALWAYS AS IDENTITY` |

Nobody outside crm-api notices the move, because they only ever see the HTTP API.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

Target = Path | str  # a SQLite file, or a postgresql:// URL

TASKS = """
CREATE TABLE IF NOT EXISTS tasks (
    id          {id},
    customer_id TEXT NOT NULL,
    title       TEXT NOT NULL,
    due_date    TEXT NOT NULL,
    created_at  TEXT NOT NULL
)
"""
ID_COLUMN = {
    "sqlite": "INTEGER PRIMARY KEY AUTOINCREMENT",
    "postgres": "BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY",
}


def is_postgres(target: Target) -> bool:
    """A postgresql:// URL rather than a file."""
    return str(target).startswith(("postgresql://", "postgres://"))


def tasks_schema(target: Target) -> str:
    """The tasks table, in the right dialect."""
    return TASKS.format(id=ID_COLUMN["postgres" if is_postgres(target) else "sqlite"])


class Row(dict):
    """A Postgres row that behaves like sqlite3.Row: `dict(row)` and `row[0]` both work."""

    def __getitem__(self, key: str | int) -> Any:  # noqa: ANN401 - a column value
        """By column name, or by position."""
        return list(self.values())[key] if isinstance(key, int) else super().__getitem__(key)


class PostgresConnection:
    """The small part of sqlite3.Connection that crm-api uses, on top of psycopg."""

    def __init__(self, url: str) -> None:
        """Connect. psycopg is imported here, so SQLite users never need it."""
        import psycopg

        def rows(cursor: Any) -> Any:  # noqa: ANN401 - psycopg's row factory protocol
            names = [c.name for c in cursor.description or []]
            return lambda values: Row(zip(names, values, strict=True))

        self.con = psycopg.connect(url, row_factory=rows)

    def execute(self, sql: str, params: tuple | list = ()) -> Any:  # noqa: ANN401 - a cursor
        """Run one statement with `?` placeholders."""
        return self.con.execute(sql.replace("?", "%s"), params)  # type: ignore[arg-type]  # our own SQL text

    def executemany(self, sql: str, rows: list[tuple]) -> None:
        """Run one statement for many rows."""
        with self.con.cursor() as cur:
            cur.executemany(sql.replace("?", "%s"), rows)  # type: ignore[arg-type]

    def commit(self) -> None:
        """Commit the transaction."""
        self.con.commit()

    def rollback(self) -> None:
        """Roll the transaction back."""
        self.con.rollback()

    def close(self) -> None:
        """Close the connection."""
        self.con.close()


Connection = sqlite3.Connection | PostgresConnection


@contextmanager
def connect(target: Target) -> Generator[Connection]:
    """Open the database for one unit of work: commit on success, roll back on error, always close."""
    con: Connection
    if is_postgres(target):
        con = PostgresConnection(str(target))
    else:
        con = sqlite3.connect(target)
        con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def count_customers(target: Target) -> int:
    """How many customers are loaded; 0 if the database or the table is missing (or unreachable)."""
    if not is_postgres(target) and not Path(target).exists():
        return 0
    try:
        with connect(target) as con:
            return con.execute("SELECT count(*) FROM customers").fetchone()[0]
    except Exception:  # no table yet, or Postgres not reachable: either way, not ready
        return 0
