"""Connecteur portail ameli.fr (https://assure.ameli.fr).

Deroulement :
1. rechargement de la session persistante si elle existe (evite le 2FA) ;
2. sinon saisie automatique NIR + mot de passe, puis relais manuel
   headless=false pour la validation a double facteur (code SMS/email) ;
3. sauvegarde de la session validee ;
4. navigation vers "Mes paiements et remboursements" et export PDF du mois.

Les selecteurs sont centralises dans SELECTORS pour ajustement ponctuel.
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
    "logged_in": "a:has-text('Déconnexion'), a:has-text('Se déconnecter'), #deconnexion",
    "payments_menu": "a:has-text('Mes paiements'), a:has-text('paiements et remboursements')",
    "month_select": "select.month-selector, #selectedMonth",
    "download_pdf": "a:has-text('PDF'), a:has-text('Télécharger'), button:has-text('PDF')",
}


class AmeliConnector(PortalConnector):
    source = SOURCE_AMELI

    def login(self) -> None:
        """Connexion : session persistante si valide, sinon 2FA en relais manuel."""
        if self.page is None:
            raise RuntimeError("Appeler open() ou utiliser with AmeliConnector(...)")
        self.goto(URL_LOGIN)

        if self.page.query_selector(SELECTORS["logged_in"]):
            self.save_session()
            return

        try:
            self.page.wait_for_selector(SELECTORS["username"], timeout=8000)
        except Exception:
            # session partielle ou page differente : relais manuel global
            self.wait_logged_in(SELECTORS["logged_in"])
            self.save_session()
            return

        self.page.fill(SELECTORS["username"], self.settings.ameli_username)
        self.page.fill(SELECTORS["password"], self.settings.ameli_password)
        self.page.click(SELECTORS["submit"])
        self.page.wait_for_load_state("networkidle")

        # 2FA : code SMS/email a saisir par l'utilisateur dans la fenetre ouverte
        self.wait_logged_in(SELECTORS["logged_in"])
        self.save_session()

    def export_month(self, period: str) -> PortalSession:
        """Exporte le decompte PDF du mois (format YYYY-MM)."""
        session = PortalSession(source=self.source, period=period)
        if self.page is None:
            raise RuntimeError("Appeler open() ou utiliser with AmeliConnector(...)")

        self.login()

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
        self.save_session()
        return session

    def _select_month(self, period: str) -> None:
        page = self.page
        try:
            page.select_option(SELECTORS["month_select"], label=period, timeout=8000)
        except Exception:
            try:
                page.click(f"button:has-text('{period[:4]}')", timeout=5000)
            except Exception:
                self.wait_for_relay(f"Selectionnez le decompte du mois {period}")

    def _target_path(self, period: str) -> Path:
        out_dir = self.settings.download_dir / self.source
        out_dir.mkdir(parents=True, exist_ok=True)
        return out_dir / f"decompte_ameli_{period}.pdf"
