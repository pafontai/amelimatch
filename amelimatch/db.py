"""Base SQLite : historique des decomptes, lignes et executions."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .models import LineItem

SCHEMA = """
CREATE TABLE IF NOT EXISTS statements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    period TEXT NOT NULL,
    downloaded_at TEXT NOT NULL,
    file_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    UNIQUE(source, period, sha256)
);

CREATE TABLE IF NOT EXISTS line_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    statement_id INTEGER NOT NULL REFERENCES statements(id),
    source TEXT NOT NULL,
    period TEXT NOT NULL,
    care_date TEXT,
    beneficiary TEXT DEFAULT '',
    label TEXT DEFAULT '',
    amount_paid REAL DEFAULT 0,
    base_amount REAL DEFAULT 0,
    secu_paid REAL DEFAULT 0,
    compen_paid REAL DEFAULT 0,
    raw_text TEXT DEFAULT '',
    match_status TEXT DEFAULT '',
    matched_line_id INTEGER REFERENCES line_items(id)
);
CREATE INDEX IF NOT EXISTS idx_line_source_period ON line_items(source, period);
CREATE INDEX IF NOT EXISTS idx_line_status ON line_items(match_status);

CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    period TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    ameli_statements INTEGER DEFAULT 0,
    vivinter_statements INTEGER DEFAULT 0,
    uncovered_count INTEGER DEFAULT 0,
    message TEXT DEFAULT ''
);
"""


@contextmanager
def connect(db_path: Path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(SCHEMA)
        yield conn
        conn.commit()
    finally:
        conn.close()


def upsert_statement(conn: sqlite3.Connection, source: str, period: str,
                     file_path: str, sha256: str, downloaded_at: str) -> int | None:
    """Insere le decompte ; retourne None s'il est deja connu (meme sha256)."""
    cur = conn.execute(
        "SELECT id FROM statements WHERE source=? AND period=? AND sha256=?",
        (source, period, sha256),
    )
    row = cur.fetchone()
    if row:
        return None
    cur = conn.execute(
        "INSERT INTO statements (source, period, downloaded_at, file_path, sha256) VALUES (?,?,?,?,?)",
        (source, period, downloaded_at, file_path, sha256),
    )
    return cur.lastrowid


def insert_line(conn: sqlite3.Connection, statement_id: int, item: LineItem) -> int:
    cur = conn.execute(
        """INSERT INTO line_items
           (statement_id, source, period, care_date, beneficiary, label,
            amount_paid, base_amount, secu_paid, compen_paid, raw_text, match_status)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            statement_id, item.source, item.period,
            item.care_date.isoformat() if item.care_date else None,
            item.beneficiary, item.label,
            item.amount_paid, item.base_amount, item.secu_paid, item.compen_paid,
            item.raw_text, item.match_status,
        ),
    )
    return cur.lastrowid


def fetch_lines(conn: sqlite3.Connection, period: str, source: str) -> list[LineItem]:
    rows = conn.execute(
        "SELECT * FROM line_items WHERE period=? AND source=? ORDER BY care_date, id",
        (period, source),
    ).fetchall()
    return [_row_to_item(r) for r in rows]


def _row_to_item(r: sqlite3.Row) -> LineItem:
    from datetime import date as _date

    care = _date.fromisoformat(r["care_date"]) if r["care_date"] else None
    return LineItem(
        source=r["source"], period=r["period"], care_date=care,
        beneficiary=r["beneficiary"], label=r["label"],
        amount_paid=r["amount_paid"], base_amount=r["base_amount"],
        secu_paid=r["secu_paid"], compen_paid=r["compen_paid"],
        raw_text=r["raw_text"], id=r["id"],
        match_status=r["match_status"], matched_line_id=r["matched_line_id"],
    )


def clear_matches(conn: sqlite3.Connection, period: str) -> None:
    conn.execute(
        "UPDATE line_items SET match_status='', matched_line_id=NULL WHERE period=?",
        (period,),
    )


def update_match(conn: sqlite3.Connection, line_id: int, status: str, matched_id: int | None) -> None:
    conn.execute(
        "UPDATE line_items SET match_status=?, matched_line_id=? WHERE id=?",
        (status, matched_id, line_id),
    )


def update_status(conn: sqlite3.Connection, line_id: int, status: str) -> None:
    conn.execute("UPDATE line_items SET match_status=? WHERE id=?", (status, line_id))


def start_run(conn: sqlite3.Connection, period: str, started_at: str) -> int:
    cur = conn.execute(
        "INSERT INTO runs (period, started_at, status) VALUES (?,?,?)",
        (period, started_at, "running"),
    )
    return cur.lastrowid


def finish_run(conn: sqlite3.Connection, run_id: int, status: str, finished_at: str,
               ameli_count: int = 0, vivinter_count: int = 0,
               uncovered: int = 0, message: str = "") -> None:
    conn.execute(
        """UPDATE runs SET status=?, finished_at=?, ameli_statements=?,
           vivinter_statements=?, uncovered_count=?, message=? WHERE id=?""",
        (status, finished_at, ameli_count, vivinter_count, uncovered, message, run_id),
    )
