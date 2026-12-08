"""Socle commun des connecteurs portails (Playwright).

Gestion des sessions : apres une premiere connexion validee (y compris
CAPTCHA / 2FA en mode relais manuel), le contexte Playwright est sauvegarde
(cookies + localStorage) dans data/sessions/<source>.json. Les executions
suivantes rechargent cette session et evitent les etapes bloquantes.
"""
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
    """Base a heriter : navigateur, session persistante, relais manuel."""

    source: str = ""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.context = None
        self.page = None

    # -- session persistante ----------------------------------------------
    @property
    def session_path(self) -> Path:
        return self.settings.data_dir / "sessions" / f"{self.source}.json"

    def save_session(self) -> None:
        if self.context is None:
            return
        self.session_path.parent.mkdir(parents=True, exist_ok=True)
        self.context.storage_state(path=str(self.session_path))

    # -- cycle de vie -----------------------------------------------------
    def open(self):
        from playwright.sync_api import sync_playwright

        self._playwright = sync_playwright().start()
        browser = self._playwright.chromium.launch(
            headless=not self.settings.headed,
            args=["--disable-blink-features=AutomationControlled"],
        )
        context_kwargs = {"accept_downloads": True}
        if self.session_path.exists():
            context_kwargs["storage_state"] = str(self.session_path)
        self.context = browser.new_context(**context_kwargs)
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
        if not self.settings.headed:
            raise RuntimeError(
                f"{self.source}: etape bloquante ({message}) mais navigateur headless "
                f"et session absente/expiree. Lancez 'amelimatch login' en mode headed."
            )
        print(f"[relais] {message} (delai: {self.settings.relay_timeout}s)")
        self.page.wait_for_timeout(self.settings.relay_timeout * 1000)

    def goto(self, url: str):
        if self.page is None:
            raise RuntimeError("Navigateur non ouvert")
        self.page.goto(url, wait_until="domcontentloaded")
        self.page.wait_for_load_state("networkidle")

    def wait_logged_in(self, success_selector: str) -> None:
        """Attend l'indicateur de connexion ; laisse le relais humain agir entre-temps.

        Retourne des que l'indicateur apparait ; echoue si le delai
        RELAY_TIMEOUT est depasse.
        """
        import time

        if self.page.query_selector(success_selector):
            return
        if not self.settings.headed:
            raise RuntimeError(
                f"{self.source}: pas de session valide et navigateur headless. "
                "Lancez 'amelimatch login' en mode headed pour valider CAPTCHA/2FA."
            )
        print("[relais] Completez la connexion (CAPTCHA/2FA) dans la fenetre ouverte.")
        deadline = time.monotonic() + self.settings.relay_timeout
        while time.monotonic() < deadline:
            if self.page.query_selector(success_selector):
                return
            self.page.wait_for_timeout(2000)
        raise RuntimeError(f"{self.source}: connexion non confirmee avant le delai relais.")
