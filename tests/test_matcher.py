from datetime import date

from amelimatch import db
from amelimatch.matcher import match_period
from amelimatch.models import SOURCE_AMELI, SOURCE_VIVINTER, LineItem

DB_PATH = ":memory:"


def _build_conn():
    import sqlite3

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(db.SCHEMA)
    return conn


def _seed(conn):
    ameli = [
        LineItem(source=SOURCE_AMELI, period="2024-03", care_date=date(2024, 3, 5),
                 beneficiary="MME DUPONT", label="PHARMACIE CENTRE VILLE",
                 amount_paid=12.50, base_amount=12.50, secu_paid=10.00),
        LineItem(source=SOURCE_AMELI, period="2024-03", care_date=date(2024, 3, 12),
                 beneficiary="MME DUPONT", label="CONSULTATION DR MARTIN",
                 amount_paid=25.00, base_amount=25.00, secu_paid=16.50),
        LineItem(source=SOURCE_AMELI, period="2024-03", care_date=date(2024, 3, 28),
                 beneficiary="MME DUPONT", label="OPTICIEN LUNETTERIE",
                 amount_paid=142.00, base_amount=142.00, secu_paid=84.20),
    ]
    vivinter = [
        LineItem(source=SOURCE_VIVINTER, period="2024-03", care_date=date(2024, 3, 5),
                 beneficiary="MME DUPONT", label="PHARMACIE CENTRE VILLE",
                 amount_paid=12.50, secu_paid=10.00, compen_paid=2.50),
        LineItem(source=SOURCE_VIVINTER, period="2024-03", care_date=date(2024, 3, 15),
                 beneficiary="MME DUPONT", label="OSTEO PATRICIEN",
                 amount_paid=55.00, secu_paid=0.00, compen_paid=30.00),
        LineItem(source=SOURCE_VIVINTER, period="2024-03", care_date=date(2024, 3, 28),
                 beneficiary="MME DUPONT", label="OPTICIEN LUNETTERIE MOD2",
                 amount_paid=142.00, secu_paid=84.20, compen_paid=20.00),
    ]
    stmt_a = db.upsert_statement(conn, SOURCE_AMELI, "2024-03", "a.pdf", "sha-a", "now")
    stmt_v = db.upsert_statement(conn, SOURCE_VIVINTER, "2024-03", "v.pdf", "sha-v", "now")
    for item in ameli:
        item.id = db.insert_line(conn, stmt_a, item)
    for item in vivinter:
        item.id = db.insert_line(conn, stmt_v, item)


def test_match_period_flags_uncovered_and_orphan():
    conn = _build_conn()
    _seed(conn)
    stats = match_period(conn, "2024-03")

    assert stats["matched"] == 2      # pharmacie (cle exacte) + opticien (montant+libelle)
    assert stats["uncovered"] == 1   # consultation secu seule, pas de ligne vivinter
    assert stats["orphan"] == 1       # osteo vivinter sans ligne ameli

    rows = conn.execute(
        "SELECT source, label, match_status FROM line_items ORDER BY id"
    ).fetchall()
    statuses = {(r["source"], r["label"].split()[0]): r["match_status"] for r in rows}
    assert statuses[("ameli", "PHARMACIE")] == "matched"
    assert statuses[("ameli", "CONSULTATION")] == "uncovered"
    assert statuses[("vivinter", "OSTEO")] == "orphan"


def test_rematching_is_idempotent():
    conn = _build_conn()
    _seed(conn)
    first = match_period(conn, "2024-03")
    second = match_period(conn, "2024-03")
    assert first == second
