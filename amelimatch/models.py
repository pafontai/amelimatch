"""Modeles de donnees partages (lignes de decompte, statuts de rapprochement)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum

SOURCE_AMELI = "ameli"
SOURCE_VIVINTER = "vivinter"


class MatchStatus(str, Enum):
    MATCHED = "matched"
    # Ligne ameli remboursee par la Secu mais aucune ligne vivinter associee
    UNCOVERED = "uncovered"
    # Ligne vivinter sans ligne ameli (par exemple tiers payant)
    ORPHAN = "orphan"


@dataclass
class LineItem:
    """Une ligne de remboursement d'un decompte (ameli ou vivinter)."""
    source: str
    period: str                     # mois du decompte, format YYYY-MM
    care_date: date | None
    beneficiary: str = ""
    label: str = ""                 # acte / prestataire
    amount_paid: float = 0.0        # montant facture
    base_amount: float = 0.0        # base de remboursement Secu
    secu_paid: float = 0.0          # verse par le regime obligatoire
    compen_paid: float = 0.0         # verse par la complementaire
    raw_text: str = ""
    statement_file: str = ""
    match_status: str = ""
    matched_line_id: int | None = None
    id: int | None = None

    @property
    def total_paid(self) -> float:
        return round(self.secu_paid + self.compen_paid, 2)

    @property
    def remaining(self) -> float:
        """Reste a charge apres tous remboursements connus."""
        return round(self.amount_paid - self.total_paid, 2)

    def match_key(self) -> tuple:
        return (self.beneficiary.strip().lower(), self.care_date, _normalize_label(self.label))


def _normalize_label(label: str) -> str:
    import re
    import unicodedata

    text = unicodedata.normalize("NFKD", label)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^a-z0-9 ]", " ", text.lower())
    text = re.sub(r"\s+", " ", text).strip()
    return text
