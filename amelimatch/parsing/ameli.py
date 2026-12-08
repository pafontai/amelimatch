"""Parseur des decomptes ameli.

Un decompte ameli (PDF ou page HTML) presente, par ligne de prestation :

    05/03/2024  PHARMACIE CENTRE VILLE   12,50   12,50   10,00  10,00

avec pour colonnes : date de soins, acte/prestataire, montant paye,
base de remboursement, taux, montant verse par la Secu. Le parseur reste
tolerant : une ligne est retenue si elle commence par une date et contient
au moins un montant.
"""
from __future__ import annotations

import re
from datetime import date

from ..models import SOURCE_AMELI, LineItem

DATE_RE = re.compile(r"(\d{2})/(\d{2})/(\d{4})")
MONEY_RE = re.compile(r"-?\d{1,3}(?: \d{3})*(?:[.,]\d{2})|-?\d+[.,]\d{2}")
BENEFICIARY_RE = re.compile(r"\b(MME|M\.?|MELLE)\s+([A-Z][A-Z\- ]+)")


def _to_float(token: str) -> float:
    return float(token.replace(" ", "").replace(",", "."))


def parse_ameli_text(text: str, period: str, statement_file: str = "") -> list[LineItem]:
    items: list[LineItem] = []
    beneficiary = ""
    current: LineItem | None = None

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        ben = BENEFICIARY_RE.search(line)
        if ben and not DATE_RE.search(line):
            beneficiary = f"{ben.group(1)} {ben.group(2)}".strip()
            continue

        date_match = DATE_RE.search(line)
        if not date_match:
            # ligne de continuation d'un acte multi-lignes
            if current is not None and not MONEY_RE.search(line):
                current.raw_text += "\n" + line
            continue

        care_date = date(int(date_match.group(3)), int(date_match.group(2)), int(date_match.group(1)))
        amounts = [m for m in MONEY_RE.findall(line)]
        if not amounts:
            continue

        tail = line[date_match.end():]
        label = tail.strip()
        # retire les montants en fin de libelle
        for token in amounts:
            label = label.replace(token, " ")
        label = re.sub(r"\s{2,}", " ", label).strip(" .-")

        nums = [_to_float(a) for a in amounts]
        amount_paid = nums[0] if nums else 0.0
        base_amount = nums[1] if len(nums) > 1 else 0.0
        secu_paid = nums[-1] if len(nums) > 1 else 0.0

        current = LineItem(
            source=SOURCE_AMELI,
            period=period,
            care_date=care_date,
            beneficiary=beneficiary,
            label=label,
            amount_paid=round(amount_paid, 2),
            base_amount=round(base_amount, 2),
            secu_paid=round(secu_paid, 2),
            raw_text=line,
            statement_file=statement_file,
        )
        items.append(current)

    return items


def parse_ameli_pdf(pdf_path, period: str) -> list[LineItem]:
    from .pdf import extract_text

    return parse_ameli_text(extract_text(pdf_path), period, statement_file=str(pdf_path))
