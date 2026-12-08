"""Connecteur portail adherent Vivinter (https://www.vivinter.fr).

Deroulement :
1. rechargement de la session persistante si elle existe (evite le CAPTCHA) ;
2. sinon saisie automatique des identifiants, puis relais manuel
   (navigateur headed) pour valider le CAPTCHA ;
3. sauvegarde de la session validee ;
4. navigation vers les decomptes et telechargement PDF du mois demande.

Vivinter pouvant heberger plusieurs plateformes adherents, l'URL de
connexion est configurable via VIVINTER_LOGIN_URL dans .env.
"""
from __future__ import annotations

import os
from pathlib import Path

from ..models import SOURCE_VIVINTER
from .base import PortalConnector, PortalSession

URL_LOGIN = os.getenv("VIVINTER_LOGIN_URL", "https://www.vivinter.fr/adherent")

SELECTORS = {
    "username": "input[name='username'], input[type='email'], input[name='email'], #username",
    "password": "input[name='password'], input[type='password']",
    "submit": "button[type='submit'], a:has-text('Se connecter'), button:has-text('Valider')",
    "captcha": "iframe[src*='captcha'], div.captcha",
    "logged_in": "a:has-text('Déconnexion'), a:has-text('Se déconnecter'), button:has-text('Se déconnecter')",
    "statements_menu": "a:has-text('remboursement'), a:has-text('décompte'), a:has-text('Mes remboursements')",
    "month_select": "select[name='periode'], select.period",
    "download_pdf": "a:has-text('PDF'), button:has-text('Télécharger')",
}


class VivinterConnector(PortalConnector):
    source = SOURCE_VIVINTER

    def login(self) -> None:
        """Connexion : session persistante si valide, sinon CAPTCHA en relais manuel."""
        if self.page is None:
            raise RuntimeError("Appeler open() ou utiliser with VivinterConnector(...)")

        for _ in range(3):
            self.goto(URL_LOGIN)

            if self.page.query_selector(SELECTORS["logged_in"]):
                self.save_session()
                return

            captcha_present = (
                self.page.query_selector(SELECTORS["captcha"]) or "captcha" in (self.page.url or "")
            )
            if captcha_present:
                self.wait_logged_in(SELECTORS["logged_in"])
                self.save_session()
                return

            try:
                self.page.wait_for_selector(SELECTORS["username"], timeout=8000)
            except Exception:
                self.wait_logged_in(SELECTORS["logged_in"])
                self.save_session()
                return

            self.page.fill(SELECTORS["username"], self.settings.vivinter_username)
            self.page.fill(SELECTORS["password"], self.settings.vivinter_password)
            self.page.click(SELECTORS["submit"])
            self.page.wait_for_load_state("networkidle")

            try:
                self.wait_logged_in(SELECTORS["logged_in"])
                self.save_session()
                return
            except RuntimeError:
                # le CAPTCHA peut n'apparaitre qu'apres la premiere soumission
                continue

        raise RuntimeError("vivinter: connexion non confirmee apres 3 tentatives.")

    def export_month(self, period: str) -> PortalSession:
        session = PortalSession(source=self.source, period=period)
        if self.page is None:
            raise RuntimeError("Appeler open() ou utiliser with VivinterConnector(...)")

        self.login()

        try:
            self.page.click(SELECTORS["statements_menu"], timeout=15000)
        except Exception:
            self.wait_for_relay("Ouvrez la rubrique 'Mes remboursements / decomptes'")

        self._select_month(period)

        try:
            with self.page.expect_download(timeout=60000) as download_info:
                self.page.click(SELECTORS["download_pdf"], timeout=15000)
            download = download_info.value
        except Exception as exc:
            session.error = f"Telechargement PDF impossible: {exc}"
            return session

        target = self._target_path(period)
        download.save_as(str(target))
        session.pdf_files = [target]
        self.save_session()
        return session

    def _select_month(self, period: str) -> None:
        page = self.page
        try:
            page.select_option(SELECTORS["month_select"], label=period, timeout=8000)
        except Exception:
            try:
                page.click(f"text={period}", timeout=5000)
            except Exception:
                self.wait_for_relay(f"Selectionnez le decompte du mois {period}")

    def _target_path(self, period: str) -> Path:
        out_dir = self.settings.download_dir / self.source
        out_dir.mkdir(parents=True, exist_ok=True)
        return out_dir / f"decompte_vivinter_{period}.pdf"
