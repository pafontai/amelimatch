"""Socle commun des connecteurs portails (Playwright)."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..config import Settings


@dataclass
class PortalSession:
    """Resultat d'une session d'export : fichiers telecharges pour un mois."""
    source: str
    period: str
    pdf_files: list[Path] = field(default_factory=list)
    skipped: bool = False      # decompte deja connu (sha256 identique)
    error: str = ""


class PortalConnector:
    """Base a heriter : gere le contexte navigateur et le relais manuel.

    Le mode "autonome + relais" : le connecteur saisit seul les identifiants.
    Si un CAPTCHA / une validation d'appareil apparait, le navigateur (mode
    headed) reste ouvert pour que l'utilisateur complete l'etape, puis la
    session reprend automatiquement.
    """

    source: str = ""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.context = None
        self.page = None

    # -- cycle de vie -----------------------------------------------------
    def open(self):
        from playwright.sync_api import sync_playwright

        self._playwright = sync_playwright().start()
        browser = self._playwright.chromium.launch(
            headless=not self.settings.headed,
            args=["--disable-blink-features=AutomationControlled"],
        )
        self.context = browser.new_context(accept_downloads=True)
        self.page = self.context.new_page()

    def close(self):
        try:
            if self.context:
                self.context.close()
            if getattr(self, "_playwright", None):
                self._playwright.stop()
        except Exception:
            pass

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *exc):
        self.close()

    # -- helpers ----------------------------------------------------------
    def wait_for_relay(self, message: str):
        """Attend que l'utilisateur complete une etape bloquante (CAPTCHA, 2FA)."""
        if self.page is None:
            raise RuntimeError("Navigateur non ouvert")
        print(f"[relais] {message} (delai: {self.settings.relay_timeout}s)")
        self.page.wait_for_timeout(self.settings.relay_timeout * 1000)

    def goto(self, url: str):
        if self.page is None:
            raise RuntimeError("Navigateur non ouvert")
        self.page.goto(url, wait_until="domcontentloaded")
        self.page.wait_for_load_state("networkidle")
