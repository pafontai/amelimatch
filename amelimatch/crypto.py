"""Chiffrement des identifiants avec Fernet (AES128-CBC + HMAC)."""
from __future__ import annotations

import base64
import sys
from pathlib import Path

from cryptography.fernet import Fernet

from .config import get_settings

_KEY_FILE = "secret.fernet-key"


def _key_path() -> Path:
    return get_settings().data_dir / _KEY_FILE


def get_fernet() -> Fernet:
    """Retourne un Fernet initialise avec SECRET_KEY ou la cle locale generee."""
    settings = get_settings()
    if settings.secret_key:
        key = settings.secret_key.strip()
        if not key.startswith("gAAA"):
            key = base64.urlsafe_b64encode(key.encode()).decode()
        return Fernet(key.encode())
    path = _key_path()
    if not path.exists():
        path.write_text(Fernet.generate_key().decode())
        path.chmod(0o600)
    return Fernet(path.read_text().encode())


def encrypt(value: str) -> str:
    return get_fernet().encrypt(value.encode()).decode()


def decrypt(value: str) -> str:
    return get_fernet().decrypt(value.encode()).decode()


if __name__ == "__main__":  # pragma: no cover
    if len(sys.argv) > 1 and sys.argv[1] == "generate-key":
        print(Fernet.generate_key().decode())
