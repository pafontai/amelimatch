"""Application web : dashboard historique, frais non rembourses, declenchement."""
from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from . import db
from .config import get_settings
from .pipeline import run_month

TEMPLATES_DIR = Path(__file__).parent / "templates"

app = FastAPI(title="AmeliMatch")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


def _fetch_months(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        """
        SELECT period,
               SUM(CASE WHEN source='ameli' THEN 1 ELSE 0 END) AS ameli_lines,
               SUM(CASE WHEN source='vivinter' THEN 1 ELSE 0 END) AS vivinter_lines,
               SUM(CASE WHEN match_status='uncovered' THEN 1 ELSE 0 END) AS uncovered,
               SUM(CASE WHEN match_status='matched' THEN 1 ELSE 0 END) AS matched,
               SUM(CASE WHEN match_status='orphan' THEN 1 ELSE 0 END) AS orphan
        FROM line_items GROUP BY period ORDER BY period DESC
        """
    ).fetchall()
    return [dict(r) for r in rows]


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    settings = get_settings()
    with db.connect(settings.db_path) as conn:
        months = _fetch_months(conn)
        current = date.today().strftime("%Y-%m")
        uncovered = conn.execute(
            """SELECT * FROM line_items WHERE match_status='uncovered'
               ORDER BY period DESC, care_date LIMIT 200"""
        ).fetchall()
        runs = conn.execute("SELECT * FROM runs ORDER BY id DESC LIMIT 20").fetchall()
    return templates.TemplateResponse(request, "dashboard.html", {
        "months": months, "uncovered": uncovered, "runs": runs, "current": current,
    })


@app.get("/mois/{period}", response_class=HTMLResponse)
def month_detail(request: Request, period: str):
    settings = get_settings()
    with db.connect(settings.db_path) as conn:
        lines = conn.execute(
            "SELECT * FROM line_items WHERE period=? ORDER BY source, care_date, id",
            (period,),
        ).fetchall()
        files = conn.execute(
            "SELECT * FROM statements WHERE period=? ORDER BY source", (period,),
        ).fetchall()
    return templates.TemplateResponse(request, "month.html", {
        "period": period, "lines": lines, "files": files,
    })


@app.post("/run")
def trigger_run(period: str = Form(...)):
    run_month(period, get_settings())
    from fastapi.responses import RedirectResponse

    return RedirectResponse(url=f"/mois/{period}", status_code=303)
