"""Known CSV layouts, header classification and row normalisation.

Layouts are matched on the exact ordered header. Anything else is rejected as malformed so that
schema drift is counted and visible instead of being loaded silently.
"""

from __future__ import annotations

import gzip
import hashlib
from dataclasses import dataclass

AGGREGATE = "wastewater_aggregate"
TREND = "wastewater_trend"

AGGREGATE_COLUMNS = (
    "Location",
    "site",
    "city",
    "province",
    "country",
    "EpiYear",
    "EpiWeek",
    "weekstart",
    "measureid",
    "w_avg",
    "min",
    "max",
    "populationcoverage",
    "pruid",
)
# Confirmed unique across 14 aggregate versions (docs/hypothesis-test.md).
AGGREGATE_KEY = ("Location", "site", "weekstart", "measureid")

# Trend columns around the interval pair. The pair is stored under canonical
# interval_lower/interval_upper; whether min/max and t_low/t_high mean the same
# thing is NOT established.
_TREND_BEFORE = ("Location", "measureid", "latestTrend", "pruid")
_TREND_AFTER = (
    "latestLevel",
    "grouping",
    "city",
    "province",
    "country",
    "Viral_Activity_Level",
)
INTERVAL_PAIRS = (("min", "max"), ("t_low", "t_high"))
TREND_CANONICAL_COLUMNS = (
    *_TREND_BEFORE,
    "interval_lower",
    "interval_upper",
    *_TREND_AFTER,
    "weekStart",
)

_GZIP_MAGIC = b"\x1f\x8b"


class MalformedFile(Exception):
    """A file that must be rejected. `reason` is a short stable code used for counting."""

    def __init__(self, reason: str, detail: str = "") -> None:
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason
        self.detail = detail


@dataclass(frozen=True)
class Layout:
    dataset: str
    columns: tuple[str, ...]
    interval_columns: tuple[str, str] | None = None
    has_week_start: bool = False


def _trend_layout(pair: tuple[str, str], week_start: bool) -> Layout:
    columns = (*_TREND_BEFORE, *pair, *_TREND_AFTER, *(("weekStart",) if week_start else ()))
    return Layout(TREND, columns, pair, week_start)


LAYOUTS = (
    Layout(AGGREGATE, AGGREGATE_COLUMNS),
    *(_trend_layout(pair, ws) for ws in (False, True) for pair in INTERVAL_PAIRS),
)


def fingerprint(columns: tuple[str, ...] | list[str]) -> str:
    """SHA-256 of the ordered header, so any rename, add, drop or reorder changes it."""
    return hashlib.sha256("\x1f".join(columns).encode("utf-8")).hexdigest()


def classify_header(columns: list[str], dataset: str | None = None) -> Layout:
    """Return the known layout for a header, or raise MalformedFile('unknown_header')."""
    for layout in LAYOUTS:
        if tuple(columns) == layout.columns and dataset in (None, layout.dataset):
            return layout
    raise MalformedFile("unknown_header", ",".join(columns))


def decompress(data: bytes) -> bytes:
    """Return CSV bytes, transparently decompressing gzip (some Wayback captures are gzip)."""
    if data.startswith(_GZIP_MAGIC):
        try:
            return gzip.decompress(data)
        except (OSError, EOFError) as exc:
            raise MalformedFile("bad_gzip", str(exc)) from exc
    return data


def normalise_row(layout: Layout, row: list[str]) -> dict[str, str | None]:
    """Map a raw row to canonical column names; trend intervals become interval_lower/upper."""
    values = dict(zip(layout.columns, row, strict=True))
    if layout.dataset == AGGREGATE:
        return values
    lower, upper = layout.interval_columns
    values["interval_lower"] = values.pop(lower)
    values["interval_upper"] = values.pop(upper)
    values.setdefault("weekStart", None)
    return {column: values[column] for column in TREND_CANONICAL_COLUMNS}
