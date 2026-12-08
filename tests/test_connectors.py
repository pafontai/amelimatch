"""Tests des connecteurs sans Playwright (sessions, relais, import)."""
from amelimatch.connectors.ameli import AmeliConnector, URL_LOGIN, SELECTORS as AMELI_SEL
from amelimatch.connectors.base import PortalConnector
from amelimatch.connectors.vivinter import VivinterConnector
from amelimatch.config import Settings

import pytest


def test_connector_modules_import_without_playwright():
    # les imports des connecteurs ne doivent pas exiger playwright
    assert AmeliConnector.source == "ameli"
    assert VivinterConnector.source == "vivinter"


def test_selectors_define_auth_markers():
    assert "logged_in" in AMELI_SEL
    assert "captcha" in AMELI_SEL


def test_ameli_selectors_match_confirmed_portal():
    assert 'title="Voir mes paiements"' in AMELI_SEL["payments_menu"]
    assert "#paiements_1dateDebut_calendrier" in AMELI_SEL["date_from"]
    assert "a.r_btsubmit" in AMELI_SEL["apply"]
    assert AMELI_SEL["download_links"] == "a[id^='liendowndecompte']"


def test_session_path_per_source(tmp_path):
    s = Settings(data_dir=tmp_path)
    ameli = AmeliConnector(s)
    viv = VivinterConnector(s)
    assert ameli.session_path == tmp_path / "sessions" / "ameli.json"
    assert viv.session_path == tmp_path / "sessions" / "vivinter.json"


def test_wait_logged_in_immediate_success(tmp_path):
    class FakePage:
        def query_selector(self, sel):
            return True if sel == "#ok" else None

    c = AmeliConnector(Settings(data_dir=tmp_path))
    c.page = FakePage()
    c.wait_logged_in("#ok")


def test_wait_logged_in_headless_raises(tmp_path):
    class FakePage:
        def query_selector(self, sel):
            return None

    c = AmeliConnector(Settings(data_dir=tmp_path, headed=False))
    c.page = FakePage()
    with pytest.raises(RuntimeError, match="amelimatch login"):
        c.wait_logged_in("#ok")
