"""Pipeline mensuel : export des deux portails, ingestion, rapprochement, historique."""
from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime, timezone

from . import db
from .config import Settings, get_settings
from .connectors.ameli import AmeliConnector
from .connectors.vivinter import VivinterConnector
from .matcher import match_period
from .models import MatchStatus, SOURCE_AMELI, SOURCE_VIVINTER
from .parsing.ameli import parse_ameli_pdf
from .parsing.vivinter import parse_vivinter_pdf


def _sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_month(period: str, settings: Settings | None = None) -> dict:
    """Execute le cycle complet pour un mois (YYYY-MM) et retourne un resume."""
    settings = settings or get_settings()
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")

    with db.connect(settings.db_path) as conn:
        run_id = db.start_run(conn, period, now)
        try:
            ameli_statements = _export_and_ingest(conn, AmeliConnector(settings), period, parse_ameli_pdf, now)
            vivinter_statements = _export_and_ingest(conn, VivinterConnector(settings), period, parse_vivinter_pdf, now)
        except Exception as exc:
            db.finish_run(conn, run_id, "error", datetime.now(timezone.utc).isoformat(timespec="seconds"),
                          message=str(exc))
            raise

        stats = match_period(conn, period)
        db.finish_run(conn, run_id, "ok", datetime.now(timezone.utc).isoformat(timespec="seconds"),
                      ameli_count=ameli_statements, vivinter_count=vivinter_statements,
                      uncovered=stats[MatchStatus.UNCOVERED.value])

    return {
        "period": period,
        "ameli_statements": ameli_statements,
        "vivinter_statements": vivinter_statements,
        "matched": stats[MatchStatus.MATCHED.value],
        "uncovered": stats[MatchStatus.UNCOVERED.value],
        "orphan": stats[MatchStatus.ORPHAN.value],
    }


def _export_and_ingest(conn: sqlite3.Connection, connector, period: str,
                       parser, downloaded_at: str) -> int:
    count = 0
    with connector:
        session = connector.export_month(period)
    for pdf in session.pdf_files:
        digest = _sha256(pdf)
        statement_id = db.upsert_statement(conn, connector.source, period, str(pdf), digest, downloaded_at)
        if statement_id is None:
            continue  # decompte deja ingere
        for item in parser(pdf, period):
            db.insert_line(conn, statement_id, item)
        count += 1
    if session.error:
        raise RuntimeError(f"{connector.source}: {session.error}")
    return count
