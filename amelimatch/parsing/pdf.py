"""Extraction de texte depuis un PDF de decompte."""
from __future__ import annotations

from pathlib import Path


def extract_text(pdf_path: str | Path) -> str:
    import pdfplumber

    parts: list[str] = []
    with pdfplumber.open(str(pdf_path)) as pdf:
        for page in pdf.pages:
            parts.append(page.extract_text() or "")
    return "\n".join(parts)
