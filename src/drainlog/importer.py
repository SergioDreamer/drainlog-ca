"""Bring previously captured files into the raw store: Wayback downloads or an index file.

Gzip is removed before hashing, so hashes match what `fetch` computes for the same content.
The source files are only read.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from drainlog.fetch import DATASET_URLS
from drainlog.schema import AGGREGATE, TREND, MalformedFile, decompress
from drainlog.store import FETCH_LOG_KEY, ObjectStore, append_fetch_log, iso_utc, save_snapshot

WAYBACK_DIRS = {"aggregate": AGGREGATE, "trend": TREND}
_WAYBACK_NAME = re.compile(r"\d{14}\.csv")


@dataclass(frozen=True)
class Capture:
    path: Path
    dataset: str
    source: str
    captured_at: datetime
    note: str | None = None


def wayback_captures(root: Path) -> list[Capture]:
    """Files named {root}/{aggregate,trend}/YYYYMMDDHHMMSS.csv (Internet Archive capture, UTC)."""
    captures = []
    for folder, dataset in WAYBACK_DIRS.items():
        for path in sorted((root / folder).glob("*.csv")):
            if not _WAYBACK_NAME.fullmatch(path.name):
                raise ValueError(f"unexpected Wayback file name: {path}")
            captured_at = datetime.strptime(path.stem, "%Y%m%d%H%M%S").replace(tzinfo=UTC)
            note = "Internet Archive capture time, not a PHAC publish time"
            captures.append(Capture(path, dataset, "wayback", captured_at, note))
    if not captures:
        raise ValueError(f"no Wayback captures found under {root}")
    return captures


def index_captures(index: Path, base: Path) -> list[Capture]:
    """One JSON object per line: path (relative to base), dataset, source, captured_at, note."""
    captures = []
    for line in index.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if item["dataset"] not in DATASET_URLS:
            raise ValueError(f"unknown dataset: {item['dataset']!r}")
        captured_at = datetime.fromisoformat(item["captured_at"])
        if captured_at.tzinfo is None:
            raise ValueError(f"captured_at needs a time zone: {item['captured_at']!r}")
        captures.append(
            Capture(
                base / item["path"],
                item["dataset"],
                item["source"],
                captured_at,
                item.get("note"),
            )
        )
    return captures


def import_captures(store: ObjectStore, captures: Iterable[Capture]) -> dict:
    """Store each content once and log each capture once, so reruns change nothing."""
    logged = set()
    for line in store.read_lines(FETCH_LOG_KEY):
        e = json.loads(line)
        logged.add((e["dataset"], e["sha256"], e.get("source", "phac"), e["time_utc"]))

    counts: Counter[str] = Counter()
    for capture in sorted(captures, key=lambda c: c.captured_at):
        data = capture.path.read_bytes()
        try:
            data = decompress(data)
        except MalformedFile:
            pass  # kept as found; save_snapshot marks it rejected
        url = DATASET_URLS[capture.dataset]
        result = save_snapshot(
            store,
            dataset=capture.dataset,
            url=url,
            data=data,
            captured_at=capture.captured_at,
            status=None,
            headers=None,
            source=capture.source,
        )
        counts["files"] += 1
        counts["new_content"] += result.new_content
        counts["rejected"] += result.rejected
        time_utc = iso_utc(capture.captured_at)
        identity = (capture.dataset, result.sha256, capture.source, time_utc)
        if identity in logged:
            continue
        logged.add(identity)
        counts["new_captures"] += 1
        append_fetch_log(
            store,
            {
                "time_utc": time_utc,
                "dataset": capture.dataset,
                "url": url,
                "source": capture.source,
                "note": capture.note,
                "status": None,
                "sha256": result.sha256,
                "byte_size": result.byte_size,
                "new_content": result.new_content,
                "rejected": result.rejected,
                "reject_reason": result.reject_reason,
                "error": None,
            },
        )
    return {k: counts[k] for k in ("files", "new_content", "new_captures", "rejected")}
