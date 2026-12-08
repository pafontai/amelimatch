from datetime import date

from amelimatch import db
from amelimatch.models import SOURCE_AMELI, LineItem


def test_statement_dedup(tmp_path):
    with db.connect(tmp_path / "t.sqlite3") as conn:
        _statement_dedup(conn)


def _statement_dedup(conn):
    stmt_id = db.upsert_statement(conn, SOURCE_AMELI, "2024-03", "a.pdf", "sha1", "t")
    assert stmt_id is not None
    assert db.upsert_statement(conn, SOURCE_AMELI, "2024-03", "a.pdf", "sha1", "t") is None
    assert db.upsert_statement(conn, SOURCE_AMELI, "2024-03", "a2.pdf", "sha2", "t") is not None


def test_insert_and_fetch_lines(tmp_path):
    with db.connect(tmp_path / "t.sqlite3") as conn:
        _insert_and_fetch(conn)


def _insert_and_fetch(conn):
    stmt_id = db.upsert_statement(conn, SOURCE_AMELI, "2024-03", "a.pdf", "sha1", "t")
    item = LineItem(
        source=SOURCE_AMELI, period="2024-03", care_date=date(2024, 3, 5),
        beneficiary="MME DUPONT", label="PHARMACIE", amount_paid=12.5,
        base_amount=12.5, secu_paid=10.0,
    )
    line_id = db.insert_line(conn, stmt_id, item)
    fetched = db.fetch_lines(conn, "2024-03", SOURCE_AMELI)
    assert len(fetched) == 1
    assert fetched[0].id == line_id
    assert fetched[0].care_date == date(2024, 3, 5)
    assert fetched[0].remaining == 2.5

    db.update_status(conn, line_id, "uncovered")
    assert db.fetch_lines(conn, "2024-03", SOURCE_AMELI)[0].match_status == "uncovered"


def test_run_lifecycle(tmp_path):
    with db.connect(tmp_path / "t.sqlite3") as conn:
        _run_lifecycle(conn)


def _run_lifecycle(conn):
    run_id = db.start_run(conn, "2024-03", "start")
    db.finish_run(conn, run_id, "ok", "end", ameli_count=1, vivinter_count=1, uncovered=3)
    row = conn.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
    assert row["status"] == "ok"
    assert row["uncovered_count"] == 3
