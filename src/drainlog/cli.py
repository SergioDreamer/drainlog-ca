"""Command-line entry point: one CLI for collection, profiling and loading."""

import json
from collections import Counter
from pathlib import Path
from typing import Annotated

import typer

from drainlog import __version__
from drainlog.profile import profile_file
from drainlog.schema import MalformedFile

app = typer.Typer(
    help="Collect, profile and load PHAC wastewater CSV snapshots.", no_args_is_help=True
)


@app.callback()
def main() -> None:
    """drainlog command group."""


@app.command()
def version() -> None:
    """Print the package version."""
    typer.echo(__version__)


@app.command()
def fetch(
    store: Annotated[Path, typer.Option(help="Store root directory (created if missing).")],
) -> None:
    """Download both PHAC CSVs into the store; exit 1 if any fetch failed or was rejected."""
    from drainlog.fetch import fetch_all, make_client
    from drainlog.store import LocalStore

    with make_client() as client:
        entries = fetch_all(client, LocalStore(store))
    for entry in entries:
        typer.echo(
            json.dumps(
                {
                    k: entry[k]
                    for k in ("dataset", "status", "sha256", "new_content", "rejected", "error")
                }
            )
        )
    if any(e["error"] or e["rejected"] for e in entries):
        raise typer.Exit(1)


StoreOption = Annotated[Path, typer.Option("--store", help="Store root directory.")]


@app.command()
def import_wayback(
    directory: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
    store: StoreOption,
) -> None:
    """Import Wayback captures (DIRECTORY/{aggregate,trend}/<timestamp>.csv) into the store."""
    from drainlog.importer import import_captures, wayback_captures
    from drainlog.store import LocalStore

    typer.echo(json.dumps(import_captures(LocalStore(store), wayback_captures(directory))))


@app.command()
def import_index(
    index: Annotated[Path, typer.Argument(exists=True, dir_okay=False)],
    base: Annotated[Path, typer.Option(exists=True, file_okay=False, help="Root for paths.")],
    store: StoreOption,
) -> None:
    """Import the files listed in a JSON-lines index into the store."""
    from drainlog.importer import import_captures, index_captures
    from drainlog.store import LocalStore

    typer.echo(json.dumps(import_captures(LocalStore(store), index_captures(index, base))))


@app.command()
def load(
    store: StoreOption,
    db: Annotated[str, typer.Option(envvar="DRAINLOG_DB_URL", help="PostgreSQL URL.")],
) -> None:
    """Load everything new in the store into PostgreSQL."""
    import psycopg

    from drainlog.load import load_store
    from drainlog.store import LocalStore

    with psycopg.connect(db, autocommit=True) as conn:
        typer.echo(json.dumps(load_store(conn, LocalStore(store))))


@app.command()
def profile(
    paths: Annotated[list[Path], typer.Argument(exists=True, dir_okay=False, readable=True)],
) -> None:
    """Profile CSV files (plain or gzip): one JSON line each; exit 1 if any is rejected."""
    rejected: Counter[str] = Counter()
    for path in paths:
        try:
            result = {"file": str(path), "status": "ok", **profile_file(path).as_dict()}
        except MalformedFile as exc:
            rejected[exc.reason] += 1
            result = {
                "file": str(path),
                "status": "rejected",
                "reason": exc.reason,
                "detail": exc.detail,
            }
        typer.echo(json.dumps(result))
    summary = {"files": len(paths), "rejected": sum(rejected.values()), "by_reason": dict(rejected)}
    typer.echo(json.dumps({"summary": summary}), err=True)
    if rejected:
        raise typer.Exit(1)
