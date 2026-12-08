"""Connecteur portail ameli.fr (https://assure.ameli.fr).

Deroulement implemente :
1. ouverture de la page de connexion et saisie automatique du NIR et du mot de passe ;
2. en cas de CAPTCHA / validation d'appareil, relais manuel (navigateur headed) ;
3. navigation vers "Mes paiements et remboursements" ;
4. selection du mois demande et telechargement du decompte PDF.

Les selecteurs peuvent evoluer avec le site : ils sont centralises dans
SELECTORS pour etre ajustes en un seul endroit.
"""
from __future__ import annotations

from pathlib import Path

from ..models import SOURCE_AMELI
from .base import PortalConnector, PortalSession

URL_LOGIN = "https://assure.ameli.fr/"

SELECTORS = {
    "username": "input[name='login'], input#user_nir",
    "password": "input[name='password'], input#user_password",
    "submit": "button[type='submit'], #submit_bouton, button.connexion",
    "captcha": "iframe[src*='captcha'], div.captcha, #captcha",
    "payments_menu": "a:has-text('Mes paiements'), a:has-text('paiements et remboursements')",
    "month_select": "select.month-selector, #selectedMonth",
    "download_pdf": "a:has-text('PDF'), a:has-text('Télécharger'), button:has-text('PDF')",
}


class AmeliConnector(PortalConnector):
    source = SOURCE_AMELI

    def export_month(self, period: str) -> PortalSession:
        """Exporte le decompte PDF du mois (format YYYY-MM)."""
        session = PortalSession(source=self.source, period=period)
        if self.page is None:
            raise RuntimeError("Appeler open() ou utiliser with AmeliConnector(...)")

        self.goto(URL_LOGIN)
        self._login()

        # page de synthese des paiements
        try:
            self.page.click(SELECTORS["payments_menu"], timeout=15000)
        except Exception:
            self.goto("https://assure.ameli.fr/portail/inscriptions/paiements")
            self.wait_for_relay("Ouvrez la rubrique 'Mes paiements et remboursements'")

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
        return session

    def _login(self) -> None:
        page = self.page
        page.wait_for_selector(SELECTORS["username"], timeout=20000)
        page.fill(SELECTORS["username"], self.settings.ameli_username)
        page.fill(SELECTORS["password"], self.settings.ameli_password)
        page.click(SELECTORS["submit"])
        page.wait_for_load_state("networkidle")

        if page.query_selector(SELECTORS["captcha"]) or "captcha" in (page.url or ""):
            self.wait_for_relay("Completez le CAPTCHA ameli puis laissez la page se recharger")
            page.wait_for_load_state("networkidle")

    def _select_month(self, period: str) -> None:
        page = self.page
        label_month = period  # le portail affiche les mois libelles ; on ouvre le selecteur
        try:
            page.select_option(SELECTORS["month_select"], label=label_month, timeout=8000)
        except Exception:
            try:
                page.click(f"button:has-text('{period[:4]}')", timeout=5000)
            except Exception:
                self.wait_for_relay(f"Selectionnez le decompte du mois {period}")

    def _target_path(self, period: str) -> Path:
        out_dir = self.settings.download_dir / self.source
        out_dir.mkdir(parents=True, exist_ok=True)
        return out_dir / f"decompte_ameli_{period}.pdf"
