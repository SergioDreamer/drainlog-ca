"""Command-line entry point: one CLI for collection, profiling and loading."""

import typer

from drainlog import __version__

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
