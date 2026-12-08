"""Parseur des decomptes Vivinter (complementaire sante).

Un decompte Vivinter presente generalement, par ligne :

    05/03/2024  PHARMACIE CENTRE VILLE  12,50  10,00   0,00
    date soins  acte / prestataire     paye  secu  compl.

Le parseur retient les lignes commençant par une date et heurte les
montants de la meme facon que le parseur ameli ; il reste tolerant aux
variations de mise en page.
"""
from __future__ import annotations

import re
from datetime import date

from ..models import SOURCE_VIVINTER, LineItem

DATE_RE = re.compile(r"(\d{2})/(\d{2})/(\d{4})")
MONEY_RE = re.compile(r"-?\d{1,3}(?: \d{3})*(?:[.,]\d{2})|-?\d+[.,]\d{2}")


def _to_float(token: str) -> float:
    return float(token.replace(" ", "").replace(",", "."))


def parse_vivinter_text(text: str, period: str, statement_file: str = "") -> list[LineItem]:
    items: list[LineItem] = []
    beneficiary = ""

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        date_match = DATE_RE.search(line)
        if not date_match:
            continue

        amounts = MONEY_RE.findall(line)
        if not amounts:
            continue

        care_date = date(int(date_match.group(3)), int(date_match.group(2)), int(date_match.group(1)))
        tail = line[date_match.end():]
        label = tail.strip()
        for token in amounts:
            label = label.replace(token, " ")
        label = re.sub(r"\s{2,}", " ", label).strip(" .-")

        nums = [round(_to_float(a), 2) for a in amounts]
        # ordre attendu : montant facture, remboursement secu, remboursement compl.
        if len(nums) == 1:
            amount_paid, secu_paid, compen_paid = nums[0], 0.0, 0.0
        elif len(nums) == 2:
            amount_paid, compen_paid, secu_paid = nums[0], nums[1], 0.0
        else:
            amount_paid, secu_paid, compen_paid = nums[0], nums[1], nums[2]

        items.append(LineItem(
            source=SOURCE_VIVINTER,
            period=period,
            care_date=care_date,
            beneficiary=beneficiary,
            label=label,
            amount_paid=amount_paid,
            secu_paid=secu_paid,
            compen_paid=compen_paid,
            raw_text=line,
            statement_file=statement_file,
        ))

    return items


def parse_vivinter_pdf(pdf_path, period: str) -> list[LineItem]:
    from .pdf import extract_text

    return parse_vivinter_text(extract_text(pdf_path), period, statement_file=str(pdf_path))
