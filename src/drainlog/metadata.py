"""Public fetch metadata: one JSON line per file and fetch, never the file itself.

The log is the public half of the scheduled collector (docs/design.md, "Scheduled collection").
It records that a fetch happened, what the server answered and the SHA-256 of the bytes, and
nothing from inside the file.
"""

from __future__ import annotations

import json
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx

from drainlog.fetch import DATASET_URLS, fetch_all
from drainlog.store import LocalStore

# The only response headers that are published.
HEADER_FIELDS = {
    "etag": "etag",
    "last-modified": "last_modified",
    "content-length": "content_length",
    "content-type": "content_type",
}
ENTRY_FIELDS = (
    "time_utc",
    "dataset",
    "url",
    "status",
    "sha256",
    "byte_size",
    "new_content",
    "rejected",
    "reject_reason",
    "error",
)


class LogError(ValueError):
    """The metadata log cannot be read as JSON lines."""


def read_log(path: Path) -> list[dict]:
    """All entries of a fetch log (public or store); an absent file is an empty log."""
    if not path.is_file():
        return []
    entries = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        try:
            entry = json.loads(line)
        except json.JSONDecodeError as exc:
            raise LogError(f"{path}, line {number}: not JSON") from exc
        if not isinstance(entry, dict):
            raise LogError(f"{path}, line {number}: not a JSON object")
        entries.append(entry)
    return entries


def succeeded(entry: dict) -> bool:
    """True if this fetch got an accepted file. Failed fetches are logged too, so a line in the
    log is not proof of a capture. 304 (unchanged) occurs only in a store's own log."""
    return (
        entry.get("status") in (200, 304)
        and bool(entry.get("sha256"))
        and not entry.get("rejected")
        and not entry.get("error")
    )


def last_success(entries: list[dict], dataset: str) -> dict | None:
    """The newest accepted fetch of one dataset."""
    for entry in reversed(entries):
        if entry.get("dataset") == dataset and succeeded(entry):
            return entry
    return None


def fetch_metadata(client: httpx.Client, log: Path, **fetch_options) -> list[dict]:
    """Fetch both files into a temporary directory, append one line per file to `log`, and
    discard the files. `new_content` compares with the last accepted file of the dataset, so a
    failed fetch in between does not make an unchanged file look new."""
    known = read_log(log)
    with tempfile.TemporaryDirectory(prefix="drainlog-") as scratch:
        fetched = fetch_all(client, LocalStore(scratch), **fetch_options)

    entries = []
    for source in fetched:
        headers = {name.lower(): value for name, value in source["response_headers"] or []}
        entry = {field: source[field] for field in ENTRY_FIELDS}
        entry.update({field: headers.get(name) for name, field in HEADER_FIELDS.items()})
        if entry["error"]:
            # Keep the kind of failure only: the full message can quote bytes from the server.
            entry["error"] = entry["error"].split(":", 1)[0]
        previous = last_success(known, entry["dataset"])
        entry["new_content"] = succeeded(entry) and (
            previous is None or previous["sha256"] != entry["sha256"]
        )
        entries.append(entry)

    store = LocalStore(log.parent)
    for entry in entries:
        store.append_line(log.name, json.dumps(entry, sort_keys=True))
    return entries


def check_fresh(log: Path, max_age: timedelta, now: datetime | None = None) -> list[dict]:
    """Age of the last successful fetch of each dataset, and whether it is within `max_age`."""
    moment = now or datetime.now(UTC)
    entries = read_log(log)
    results = []
    for dataset in DATASET_URLS:
        entry = last_success(entries, dataset)
        age = None
        if entry is not None:
            try:
                age = moment - datetime.fromisoformat(entry["time_utc"])
            except (KeyError, TypeError, ValueError) as exc:
                raise LogError(f"{log}: a {dataset} line has no usable time_utc") from exc
        results.append(
            {
                "dataset": dataset,
                "last_success": entry["time_utc"] if entry else None,
                "age_hours": round(age.total_seconds() / 3600, 1) if age is not None else None,
                "fresh": age is not None and age <= max_age,
            }
        )
    return results
