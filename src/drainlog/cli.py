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
