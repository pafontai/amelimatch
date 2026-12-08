"""CLI : amelimatch run / serve / schedule / ingest."""
from __future__ import annotations

import typer

from .config import get_settings
from .pipeline import run_month

app = typer.Typer(help="Rapprochement des decomptes ameli et Vivinter.")


@app.command()
def run(
    period: str = typer.Option(..., "--period", "-p", help="Mois a traiter, format YYYY-MM"),
) -> None:
    """Exporte les decomptes des deux portails puis rapproche le mois."""
    result = run_month(period, get_settings())
    typer.echo(
        f"{period} : ameli={result['ameli_statements']} vivinter={result['vivinter_statements']} "
        f"rapproches={result['matched']} non_rembourses={result['uncovered']} orphelins={result['orphan']}"
    )


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", help="Hote d'ecoute"),
    port: int = typer.Option(8000, help="Port d'ecoute"),
) -> None:
    """Lance l'application web (dashboard, historique, declenchement manuel)."""
    import uvicorn

    uvicorn.run("amelimatch.web:app", host=host, port=port)


@app.command()
def schedule() -> None:
    """Lance le planificateur mensuel autonome."""
    from .scheduler import start_scheduler

    start_scheduler()


if __name__ == "__main__":
    app()
