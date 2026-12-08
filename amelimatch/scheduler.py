"""Planificateur mensuel : declenche le pipeline chaque RUN_DAY du mois."""
from __future__ import annotations

import logging

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from .config import get_settings
from .pipeline import run_month


def _job() -> None:
    from datetime import date

    settings = get_settings()
    today = date.today()
    period = today.strftime("%Y-%m")
    try:
        result = run_month(period, settings)
        logging.info("Run %s termine: %s", period, result)
    except Exception:
        logging.exception("Echec du run mensuel pour %s", period)


def start_scheduler() -> None:
    settings = get_settings()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    scheduler = BlockingScheduler(timezone=settings.timezone)
    scheduler.add_job(
        _job,
        CronTrigger(day=settings.run_day, hour=6, minute=0),
        id="monthly_export",
        replace_existing=True,
    )
    print(f"Planificateur actif : run le {settings.run_day} de chaque mois a 06:00 ({settings.timezone}). Ctrl-C pour arreter.")
    scheduler.start()
