"""Command-line entry point: one CLI for collection, profiling and loading."""

import json
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

import typer

from drainlog import __version__
from drainlog.profile import profile_file
from drainlog.schema import MalformedFile

app = typer.Typer(
    help="Collect, profile, load and report on PHAC wastewater CSV snapshots.",
    no_args_is_help=True,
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


@app.command()
def fetch_metadata(
    log: Annotated[Path, typer.Option("--log", help="JSON-lines log (created if missing).")],
) -> None:
    """Fetch both PHAC CSVs, log their metadata and discard them; exit 1 if any fetch failed."""
    from drainlog.fetch import make_client
    from drainlog.metadata import LogError, succeeded
    from drainlog.metadata import fetch_metadata as run

    try:
        with make_client() as client:
            entries = run(client, log)
    except (LogError, OSError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from exc
    for entry in entries:
        typer.echo(json.dumps(entry, sort_keys=True))
    if not all(succeeded(entry) for entry in entries):
        raise typer.Exit(1)


@app.command()
def check_fresh(
    log: Annotated[Path, typer.Option("--log", exists=True, dir_okay=False, help="Fetch log.")],
    max_age_hours: Annotated[
        float, typer.Option("--max-age-hours", min=0, help="Oldest acceptable last success.")
    ] = 60,
) -> None:
    """Exit 1 if the last successful fetch of either dataset is older than the limit."""
    from datetime import timedelta

    from drainlog.metadata import LogError
    from drainlog.metadata import check_fresh as run

    try:
        results = run(log, timedelta(hours=max_age_hours))
    except (LogError, OSError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from exc
    for result in results:
        typer.echo(json.dumps(result))
    if not all(result["fresh"] for result in results):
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
def report(
    db: Annotated[str, typer.Option("--db", envvar="DRAINLOG_DB_URL", help="PostgreSQL URL.")],
    as_of: Annotated[
        date | None,
        typer.Option(
            "--as-of",
            help="As-of date (YYYY-MM-DD, UTC); default is the latest capture date.",
        ),
    ] = None,
    out: Annotated[Path, typer.Option("--out", help="Output directory.")] = Path("reports/local"),
    output_format: Annotated[
        Literal["md", "html"],
        typer.Option(
            "--format",
            help="md: the Markdown report. html: the interactive report, one self-contained file.",
        ),
    ] = "md",
    values: Annotated[
        Literal["all", "main", "latest"],
        typer.Option(
            "--values",
            help="HTML only: which old and new values the file holds. all: every changed value "
            "of every comparison. main: weekly averages that changed by more than 1%. "
            "latest: every changed value of the latest comparison, counts for the older ones.",
        ),
    ] = "all",
) -> None:
    """Write the data-quality report for one as-of date, as Markdown or as an HTML page."""
    import psycopg

    from drainlog.report import ReportError, write_report
    from drainlog.report_html import write_html_report

    try:
        if output_format == "html":
            path = write_html_report(db, as_of, out, values)
        else:
            path = write_report(db, as_of, out)
    except (ReportError, psycopg.Error, OSError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from exc
    typer.echo(str(path))


@app.command()
def captures(
    db: Annotated[str, typer.Option("--db", envvar="DRAINLOG_DB_URL", help="PostgreSQL URL.")],
    dataset: Annotated[
        Literal["aggregate", "trend"] | None,
        typer.Option("--dataset", help="Limit to one dataset."),
    ] = None,
) -> None:
    """List captures, their source and whether each started a new version."""
    import psycopg

    from drainlog.report import ReportError, captures_report

    try:
        text = captures_report(db, dataset)
    except (ReportError, psycopg.Error) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from exc
    typer.echo(text)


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
