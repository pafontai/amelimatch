"""Configuration chargee depuis .env avec valeurs par defaut."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:  # pragma: no cover - dotenv absent
    pass

_BASE_DIR = Path(__file__).resolve().parent.parent


def _bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(os.getenv("DATA_DIR", _BASE_DIR / "data")))
    download_dir: Path = field(default_factory=lambda: Path(os.getenv("DOWNLOAD_DIR", _BASE_DIR / "downloads")))
    secret_key: str = field(default_factory=lambda: os.getenv("SECRET_KEY", ""))
    ameli_username: str = field(default_factory=lambda: os.getenv("AMELI_USERNAME", ""))
    ameli_password: str = field(default_factory=lambda: os.getenv("AMELI_PASSWORD", ""))
    vivinter_username: str = field(default_factory=lambda: os.getenv("VIVINTER_USERNAME", ""))
    vivinter_password: str = field(default_factory=lambda: os.getenv("VIVINTER_PASSWORD", ""))
    run_day: int = field(default_factory=lambda: int(os.getenv("RUN_DAY", "2") or 2))
    timezone: str = field(default_factory=lambda: os.getenv("TIMEZONE", "Europe/Paris"))
    headed: bool = field(default_factory=lambda: _bool(os.getenv("HEADED"), True))
    relay_timeout: int = field(default_factory=lambda: int(os.getenv("RELAY_TIMEOUT", "180") or 180))

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.download_dir.mkdir(parents=True, exist_ok=True)

    @property
    def db_path(self) -> Path:
        return self.data_dir / "amelimatch.sqlite3"


def get_settings() -> Settings:
    s = Settings()
    s.ensure_dirs()
    return s
