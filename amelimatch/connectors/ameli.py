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
    # "Vos derniers paiements" sur la page d'accueil du compte
    "payments_menu": 'a.text[title="Voir mes paiements"], a:has-text("Mes paiements"), a:has-text("paiements et remboursements")',
    # champ "Du" de la recherche de paiements + bouton de validation
    "date_from": "#paiements_1dateDebut_calendrier, input[name='dateDebut']",
    "apply": "a.r_btsubmit, button[type='submit']",
    # liens de telechargement des decomptes, numerotes (00, 50, ...)
    "download_links": "a[id^='liendowndecompte']",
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
        """Exporte tous les decomptes PDF du mois (format YYYY-MM).

        Le portail expose des liens numerotes #liendowndecompteXX (00 : PDFServletDetailPaiementRS,
        remboursement de soins ; 50 : ...PT, paiement a un tiers). Tous les liens
        presents sont actives ; un lien absent ou inactif est ignore sans erreur.
        """
        session = PortalSession(source=self.source, period=period)
        if self.page is None:
            raise RuntimeError("Appeler open() ou utiliser with AmeliConnector(...)")

        self.login()

        try:
            self.page.click(SELECTORS["payments_menu"], timeout=15000)
        except Exception:
            self.goto("https://assure.ameli.fr/portail/inscriptions/paiements")
            self.wait_for_relay("Ouvrez la rubrique 'Vos derniers paiements'")

        self._select_month(period)

        links = self.page.query_selector_all(SELECTORS["download_links"])
        if not links:
            session.error = "Aucun lien de decompte PDF (#liendowndecompteXX) trouve pour ce mois"
            return session

        for link in links:
            href = link.get_attribute("href") or ""
            suffix = "pt" if "PT" in href.upper() else "rs"
            try:
                with self.page.expect_download(timeout=60000) as download_info:
                    link.click()
            except Exception:
                continue  # lien absent ou inactif : passer au suivant
            target = self._target_path(period, suffix)
            download_info.value.save_as(str(target))
            session.pdf_files.append(target)

        if not session.pdf_files:
            session.error = "Aucun PDF telecharge (liens #liendowndecompteXX introuvables ou inactifs)"
            return session
        self.save_session()
        return session

    def _select_month(self, period: str) -> None:
        """Remplit le champ 'Du' avec le premier jour du mois et valide."""
        page = self.page
        date_from = f"{period[-2:]}/{period[:4]}"  # MM/YYYY
        try:
            page.fill(SELECTORS["date_from"], f"01/{date_from}", timeout=8000)
            page.click(SELECTORS["apply"], timeout=8000)
            page.wait_for_load_state("networkidle")
        except Exception:
            self.wait_for_relay(f"Affichez les paiements depuis le 01/{date_from} puis validez")

    def _target_path(self, period: str, suffix: str) -> Path:
        out_dir = self.settings.download_dir / self.source
        out_dir.mkdir(parents=True, exist_ok=True)
        return out_dir / f"decompte_ameli_{period}_{suffix}.pdf"
