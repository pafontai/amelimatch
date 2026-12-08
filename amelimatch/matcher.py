"""Moteur de rapprochement ameli <-> vivinter.

Strategie :
1. cles exactes (beneficiaire + date de soins + libelle normalise)
2. sinon date de soins + montant facture egal (+/- 0,02 EUR)
3. sinon date de soins + libelle normalise commun d'au moins 3 mots

Une ligne ameli dont la Secu a verse un montant mais sans aucune ligne
vivinter associee est marquee UNCOVERED (frais non rembourses par la
complementaire). Les lignes vivinter sans ligne ameli sont ORPHAN.
"""
from __future__ import annotations

import sqlite3
from itertools import product

from . import db
from .models import MatchStatus, SOURCE_AMELI, LineItem, _normalize_label

AMOUNT_TOLERANCE = 0.02


def match_period(conn: sqlite3.Connection, period: str) -> dict[str, int]:
    """Rapproche les lignes du mois donnee et met a jour la base. Retourne un decompte."""
    db.clear_matches(conn, period)
    ameli_lines = db.fetch_lines(conn, period, SOURCE_AMELI)
    vivinter_lines = db.fetch_lines(conn, period, "vivinter")

    pairs = _find_pairs(ameli_lines, vivinter_lines)

    matched_ameli_ids = set()
    stats = {MatchStatus.MATCHED.value: 0, MatchStatus.UNCOVERED.value: 0, MatchStatus.ORPHAN.value: 0}

    for ameli_line, vivinter_line in pairs:
        db.update_match(conn, ameli_line.id, MatchStatus.MATCHED.value, vivinter_line.id)
        db.update_match(conn, vivinter_line.id, MatchStatus.MATCHED.value, ameli_line.id)
        matched_ameli_ids.add(ameli_line.id)
        stats[MatchStatus.MATCHED.value] += 1

    for line in ameli_lines:
        if line.id in matched_ameli_ids:
            continue
        status = MatchStatus.UNCOVERED.value if line.secu_paid > 0 else MatchStatus.MATCHED.value
        db.update_status(conn, line.id, status)
        stats[status] += 1

    matched_vivinter_ids = {v.id for _, v in pairs}
    for line in vivinter_lines:
        if line.id in matched_vivinter_ids:
            continue
        db.update_status(conn, line.id, MatchStatus.ORPHAN.value)
        stats[MatchStatus.ORPHAN.value] += 1

    return stats


def _find_pairs(ameli_lines: list[LineItem], vivinter_lines: list[LineItem]):
    pairs: list[tuple[LineItem, LineItem]] = []
    used_vivinter: set[int] = set()

    by_key = {}
    for v in vivinter_lines:
        by_key.setdefault(v.match_key(), []).append(v)

    for a in ameli_lines:
        for v in list(by_key.get(a.match_key(), [])):
            if v.id not in used_vivinter:
                pairs.append((a, v))
                used_vivinter.add(v.id)
                break

    for a in ameli_lines:
        if any(p[0] is a for p in pairs):
            continue
        for v in vivinter_lines:
            if v.id in used_vivinter or v.care_date != a.care_date:
                continue
            if abs(v.amount_paid - a.amount_paid) <= AMOUNT_TOLERANCE:
                pairs.append((a, v))
                used_vivinter.add(v.id)
                break

    remaining = [a for a in ameli_lines if not any(p[0] is a for p in pairs)]
    for a, v in product(remaining, vivinter_lines):
        if v.id in used_vivinter or any(p[1] is v for p in pairs):
            continue
        if v.care_date != a.care_date:
            continue
        words_a = set(_normalize_label(a.label).split())
        words_v = set(_normalize_label(v.label).split())
        if len(words_a & words_v) >= 3:
            pairs.append((a, v))
            used_vivinter.add(v.id)

    return pairs
