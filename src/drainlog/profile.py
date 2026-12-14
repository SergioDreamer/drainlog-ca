"""Profile a CSV capture: row count, columns, schema fingerprint and aggregate key uniqueness."""

from __future__ import annotations

import csv
import io
from dataclasses import asdict, dataclass
from pathlib import Path

from drainlog.schema import (
    AGGREGATE,
    AGGREGATE_KEY,
    MalformedFile,
    classify_header,
    decompress,
    fingerprint,
)


@dataclass(frozen=True)
class Profile:
    dataset: str
    row_count: int
    columns: list[str]
    schema_fingerprint: str
    interval_columns: list[str] | None
    has_week_start: bool
    # Aggregate only: rows whose key was already seen (0 means the key is unique); else None.
    duplicate_key_rows: int | None

    def as_dict(self) -> dict:
        return asdict(self)


def profile_bytes(data: bytes, dataset: str | None = None) -> Profile:
    """Profile CSV bytes (plain or gzip). Raises MalformedFile if the file must be rejected."""
    try:
        text = decompress(data).decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise MalformedFile("not_utf8", str(exc)) from exc

    reader = csv.reader(io.StringIO(text, newline=""))
    try:
        header = next(reader)
    except StopIteration:
        raise MalformedFile("empty_file") from None
    layout = classify_header(header, dataset)

    is_aggregate = layout.dataset == AGGREGATE
    key_positions = [layout.columns.index(name) for name in AGGREGATE_KEY] if is_aggregate else []
    seen: set[tuple[str, ...]] = set()
    duplicates = 0
    rows = 0
    try:
        for row in reader:
            if not row:  # blank line, e.g. trailing newline
                continue
            if len(row) != len(header):
                raise MalformedFile(
                    "ragged_row",
                    f"line {reader.line_num}: {len(row)} fields, expected {len(header)}",
                )
            rows += 1
            if is_aggregate:
                key = tuple(row[i] for i in key_positions)
                if key in seen:
                    duplicates += 1
                seen.add(key)
    except csv.Error as exc:
        raise MalformedFile("csv_error", str(exc)) from exc

    return Profile(
        dataset=layout.dataset,
        row_count=rows,
        columns=header,
        schema_fingerprint=fingerprint(header),
        interval_columns=list(layout.interval_columns) if layout.interval_columns else None,
        has_week_start=layout.has_week_start,
        duplicate_key_rows=duplicates if is_aggregate else None,
    )


def profile_file(path: Path, dataset: str | None = None) -> Profile:
    return profile_bytes(path.read_bytes(), dataset)
