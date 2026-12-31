"""Render the Markdown data-quality report from the dbt marts.

The report is deterministic: it reads only the database, uses the as-of date as an explicit
UTC cutoff, and never prints the current time. Two runs against the same database and date
produce identical bytes.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

import psycopg
from psycopg.rows import dict_row

from drainlog import __version__
from drainlog.schema import AGGREGATE, TREND

DatasetName = Literal["aggregate", "trend"]

SHORT_DATASET = {AGGREGATE: "aggregate", TREND: "trend"}
DATASET_BY_SHORT = {"aggregate": AGGREGATE, "trend": TREND}
FIELD_ORDER = ("w_avg", "min", "max", "populationcoverage")

# The task fixes this expression: the end of the as-of day in UTC, independent of the
# session time zone. `%s` is the as-of date.
_BOUNDARY = "(%s::date + 1)::timestamp at time zone 'UTC'"

_ATTRIBUTION = """Source and attribution
Data source: National Wastewater Monitoring of Pathogens (NWMP): Respiratory virus activity
Author: Public Health Agency of Canada
Original files: wastewater_aggregate.csv and wastewater_trend.csv
  https://health-infobase.canada.ca/src/data/wastewater/wastewater_aggregate.csv
  https://health-infobase.canada.ca/src/data/wastewater/wastewater_trend.csv
This report reproduces material from the version available at those URLs.
{captures}
Reproduced for non-commercial purposes under the Government of Canada Terms and
Conditions (https://www.canada.ca/en/transparency/terms.html). The Open Government
Licence - Canada v2.0 is not identified as applying to these two files.
Drainlog is independent. It is not affiliated with, endorsed by, or produced by the
Public Health Agency of Canada or the Government of Canada."""


class ReportError(Exception):
    """A report or listing cannot be produced from the current database."""


def resolve_as_of(conn: psycopg.Connection, as_of: date | None) -> date:
    """Return the requested date, or the UTC date of the latest capture."""
    if as_of is not None:
        return as_of
    try:
        row = _one(
            conn,
            "select (max(captured_at) at time zone 'UTC')::date as as_of from raw.captures",
        )
    except psycopg.errors.UndefinedTable as exc:
        raise ReportError("raw.captures is missing; run `drainlog load` first") from exc
    if row is None or row["as_of"] is None:
        raise ReportError("no captures in the database; pass --as-of to write an empty report")
    return row["as_of"]


def build_report(conn: psycopg.Connection, as_of: date | None = None) -> str:
    """Build the whole report. Raises ReportError when the database cannot support it."""
    resolved = resolve_as_of(conn, as_of)
    if _capture_count(conn, resolved) == 0:
        return _empty_report(resolved)
    _require_marts(conn)
    pair = _latest_pair(conn, resolved)
    if pair is not None:
        return _paired_report(conn, resolved, pair)
    latest = _latest_version(conn, resolved)
    if latest is None:
        return _no_aggregate_report(resolved)
    return _single_version_report(conn, resolved, latest)


def write_report(db_url: str, as_of: date | None, out_dir: Path) -> Path:
    """Build the report and write it to `out_dir/report-<as-of>.md`."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    with psycopg.connect(db_url) as conn:
        resolved = resolve_as_of(conn, as_of)
        text = build_report(conn, resolved)
    path = out_dir / f"report-{resolved.isoformat()}.md"
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def captures_text(conn: psycopg.Connection, dataset: DatasetName | None = None) -> str:
    """Return the deterministic capture listing."""
    if dataset is not None and dataset not in DATASET_BY_SHORT:
        raise ReportError("dataset must be aggregate or trend")
    rows = _rows(
        conn,
        """
        with listed as (
            select c.captured_at, s.dataset, c.source, s.sha256, s.byte_size, c.snapshot_id,
                   row_number() over (
                       partition by s.dataset order by c.captured_at, c.snapshot_id
                   ) as rn
            from raw.captures c
            join raw.snapshots s on s.id = c.snapshot_id
            where s.status = 'loaded'
        ),
        ordered as (
            select *, lag(snapshot_id) over (
                partition by dataset order by rn
            ) as previous_snapshot_id
            from listed
        ),
        versioned as (
            select *,
                   sum(
                       case when previous_snapshot_id is distinct from snapshot_id
                            then 1 else 0 end
                   ) over (partition by dataset order by rn) as version_number
            from ordered
        )
        select captured_at, dataset, source, sha256, byte_size,
               case
                   when dataset = %s and previous_snapshot_id is distinct from snapshot_id
                       then version_number::text
                   when dataset = %s then 'no'
                   when previous_snapshot_id is distinct from snapshot_id then 'yes'
                   else 'no'
               end as version
        from versioned
        order by captured_at, dataset, sha256, source
        """,
        (AGGREGATE, AGGREGATE),
    )
    if dataset is not None:
        full = DATASET_BY_SHORT[dataset]
        rows = [row for row in rows if row["dataset"] == full]

    table_rows = [
        [
            _iso(row["captured_at"]),
            SHORT_DATASET[row["dataset"]],
            row["source"],
            row["sha256"][:12],
            str(row["byte_size"]),
            row["version"],
        ]
        for row in rows
    ]
    table = _table(
        ["captured_at (UTC)", "dataset", "source", "sha256", "byte_size", "version"],
        table_rows,
        ["left", "left", "left", "left", "right", "left"],
    )
    counts = Counter(SHORT_DATASET[row["dataset"]] for row in rows)
    latest = max((row["captured_at"] for row in rows), default=None)
    latest_text = _iso(latest) if latest is not None else "none"
    if dataset is None:
        footer = (
            f"{len(rows)} captures: {counts['aggregate']} aggregate, "
            f"{counts['trend']} trend; latest {latest_text}."
        )
    else:
        footer = f"{len(rows)} {dataset} captures; latest {latest_text}."
    return "\n".join([table, "", footer])


def captures_report(db_url: str, dataset: DatasetName | None = None) -> str:
    """Open a connection and return the capture listing."""
    with psycopg.connect(db_url) as conn:
        return captures_text(conn, dataset)


def _empty_report(as_of: date) -> str:
    return (
        "# Drainlog — PHAC wastewater data-quality report\n\n"
        "## 1. As of\n\n"
        f"- **Report as of:** {as_of.isoformat()} (UTC). Only captures before the end of "
        "this date are used.\n"
        f"- **Generated by:** drainlog {__version__}.\n\n"
        "No captures were found in the database up to the end of this date. There is nothing "
        "to report, and no data was reproduced.\n"
    )


def _no_aggregate_report(as_of: date) -> str:
    return (
        "# Drainlog — PHAC wastewater data-quality report\n\n"
        "## 1. As of\n\n"
        f"- **Report as of:** {as_of.isoformat()} (UTC). Only captures before the end of "
        "this date are used.\n"
        f"- **Generated by:** drainlog {__version__}.\n\n"
        "## 2. No aggregate captures\n\n"
        "No aggregate captures were found up to the end of this date. The report compares the "
        "aggregate file only; trend is staging only.\n"
    )


def _paired_report(conn: psycopg.Connection, as_of: date, pair: dict[str, Any]) -> str:
    old = _snapshot(conn, pair["old_snapshot_id"])
    new = _snapshot(conn, pair["new_snapshot_id"])
    parts = [
        _title(as_of, pair["new_captured_at"]),
        _attribution(
            [
                (AGGREGATE, pair["old_captured_at"], old["sha256"]),
                (AGGREGATE, pair["new_captured_at"], new["sha256"]),
            ]
        ),
        _freshness(
            as_of,
            _last_captures(conn, as_of),
            pair["new_captured_at"],
            _newest_weekstart(conn, pair["new_snapshot_id"]),
        ),
        _main_findings(conn, pair),
        _disappeared(conn, as_of),
        _gaps(conn, as_of),
        _note_tier(conn, pair),
        _method(),
    ]
    return "\n".join(parts)


def _single_version_report(conn: psycopg.Connection, as_of: date, latest: dict[str, Any]) -> str:
    snapshot = _snapshot(conn, latest["snapshot_id"])
    row_count = _row_count(conn, latest["snapshot_id"])
    parts = [
        _title(as_of, latest["captured_at"]),
        _attribution([(AGGREGATE, latest["captured_at"], snapshot["sha256"])]),
        _freshness(
            as_of,
            _last_captures(conn, as_of),
            latest["captured_at"],
            _newest_weekstart(conn, latest["snapshot_id"]),
        ),
        (
            "## 4. Main findings\n\n"
            "Only one aggregate version has been captured up to this date, so there is no "
            "neighbouring version to compare. The version captured at "
            f"{_iso(latest['captured_at'])} contains {row_count:,} rows.\n"
        ),
        "## 5. Disappeared keys\n\nNo version pair, so no disappearances can be identified.\n",
        "## 6. Gaps\n\nNo version pair, so no gaps can be identified.\n",
        "## 7. Note-tier changes\n\nNo version pair, so no note-tier changes can be identified.\n",
        _method(),
    ]
    return "\n".join(parts)


def _title(as_of: date, new_captured_at: datetime) -> str:
    return (
        "# Drainlog — PHAC wastewater data-quality report\n\n"
        "## 1. As of\n\n"
        f"- **Report as of:** {as_of.isoformat()} (UTC). Only captures before the end of "
        "this date are used.\n"
        f"- **Latest new content:** {_iso(new_captured_at)} (the latest version's first "
        "capture).\n"
        f"- **Generated by:** drainlog {__version__}.\n"
    )


def _attribution(captures: list[tuple[str, datetime, str]]) -> str:
    lines = [
        f"Captures used: {dataset} {_iso(captured_at)} SHA-256 {sha256[:12]}"
        for dataset, captured_at, sha256 in captures
    ]
    block = _ATTRIBUTION.format(captures="\n".join(lines))
    return f"## 2. Attribution\n\n```text\n{block}\n```\n"


def _freshness(
    as_of: date,
    last_captures: dict[str, datetime],
    new_captured_at: datetime,
    newest_weekstart: str | None,
) -> str:
    lines = ["## 3. Freshness", ""]
    aggregate = last_captures.get(AGGREGATE)
    trend = last_captures.get(TREND)
    if aggregate is not None and trend is not None and aggregate == trend:
        lines.append(f"- **Last successful capture:** {_iso(aggregate)} (aggregate and trend).")
    else:
        if aggregate is not None:
            lines.append(f"- **Last successful aggregate capture:** {_iso(aggregate)}.")
        if trend is not None:
            lines.append(
                f"- **Last successful trend capture:** {_iso(trend)} (staging only; not compared)."
            )
    new_date = new_captured_at.astimezone(UTC).date()
    days = (as_of - new_date).days
    state = "stale" if days > 10 else "not stale"
    lines.append(
        f"- **Last new content:** {_iso(new_captured_at)}; first captured on "
        f"{new_date.isoformat()}."
    )
    lines.append(
        f"- **Days since new content:** {days} ({state}; the threshold is more than 10 days)."
    )
    if newest_weekstart:
        week_start = date.fromisoformat(newest_weekstart)
        week_end = week_start + timedelta(days=6)
        age_start = max(0, (as_of - week_start).days)
        age_end = (as_of - week_end).days
        if age_end < 0:
            end_text = "that week is still in progress"
        else:
            end_text = f"that week ended {week_end.isoformat()}, {age_end} days before"
        lines.append(
            f"- **Newest week in the latest version:** {week_start.isoformat()} "
            f"({age_start} days before the as-of date; {end_text})."
        )
    else:
        lines.append("- **Newest week in the latest version:** no valid `weekstart` was found.")
    lines.append(
        "- **Capture frequency:** this depends on how often Drainlog captured the file. "
        "A gap in captures is not evidence that PHAC did not publish."
    )
    lines.append("")
    return "\n".join(lines)


def _main_findings(conn: psycopg.Connection, pair: dict[str, Any]) -> str:
    pair_number = pair["pair_number"]
    summary = _pair_summary(conn, pair_number)
    keys = _revised_keys(conn, pair_number)
    lines = [
        "## 4. Main findings — latest version pair",
        "",
        f"**Version pair {pair_number}:** {_iso(pair['old_captured_at'])} → "
        f"{_iso(pair['new_captured_at'])}.",
        "",
        f"{pair['added_count']:,} keys added, {pair['missing_count']:,} disappeared, "
        f"{pair['revised_count']:,} revised, {pair['unchanged_count']:,} unchanged.",
        "",
        f"**Changed keys and fields:** {pair['revised_count']:,} revised keys; "
        f"{summary['fields']:,} changed fields ({summary['main_fields']:,} main, "
        f"{summary['note_fields']:,} note, {summary['noise_fields']:,} noise). "
        f"{_count_phrase(keys['main_keys'], 'key has', 'keys have')} a main-tier change, "
        f"{_count_phrase(keys['note_keys'], 'key has', 'keys have')} note-tier changes only, "
        f"and {_count_phrase(keys['noise_keys'], 'key has', 'keys have')} noise-only changes "
        "(excluded from the matrix). A key counts once even if several fields changed; the "
        "matrix uses that unit.",
        "",
    ]
    matrix = _matrix_rows(conn, pair_number)
    if matrix:
        lines.append("### Changes by location and measure")
        lines.append("")
        lines.append(
            "Distinct revised keys with at least one main- or note-tier change; noise-only "
            "keys are excluded."
        )
        lines.append("")
        lines.append(_matrix_table(matrix))
        lines.append("")
    else:
        lines.append("No revised keys in this pair.")
        lines.append("")

    top = _top_main(conn, pair_number)
    lines.append("### 50 largest main-tier changes")
    lines.append("")
    if top:
        lines.append(
            "Main tier: `w_avg` changes above 1%, or with no relative difference. "
            "Ordered by relative difference, largest first; ties by location, site, "
            "weekstart, measure and field. `n/a` means there is no relative difference: a "
            "value is blank or not a number, or the old value is 0."
        )
        lines.append("")
        lines.append(_top_table(top))
        lines.append("")
        if len(top) == 50:
            lines.append("Showing the 50 largest main-tier changes.")
        else:
            lines.append(f"Showing all {len(top)} main-tier changes.")
        lines.append("")
    else:
        lines.append("No main-tier changes in this pair.")
        lines.append("")
    return "\n".join(lines)


def _count_phrase(count: int, singular: str, plural: str) -> str:
    """Return `count` with the matching noun/verb phrase."""
    return f"{count:,} {singular if count == 1 else plural}"


def _disappeared(conn: psycopg.Connection, as_of: date) -> str:
    counts = _missing_counts(conn, as_of)
    gaps = _gap_counts(conn, as_of)
    gap_total = sum(gaps.values())
    other = counts["events"] - gap_total
    lines = ["## 5. Disappeared keys", ""]
    if counts["events"] == 0:
        lines.append("No keys disappeared in the version pairs up to this date.")
        lines.append("")
        return "\n".join(lines)
    lines.append(
        f"Across the version pairs up to {as_of.isoformat()}, {counts['events']:,} key "
        f"disappearances ({counts['distinct_keys']:,} distinct keys) were observed. Of these, "
        f"{gap_total:,} are interior gaps (section 6) and {other:,} are at the start or end "
        "of a series. The table shows up to 50 non-gap disappearances, newest version pair "
        "first, then the most recent week."
    )
    lines.append("")
    rows = _missing_rows(conn, as_of)
    if rows:
        lines.append(_missing_table(rows))
        lines.append("")
    else:
        lines.append("No non-gap disappearances to show.")
        lines.append("")
    return "\n".join(lines)


def _gaps(conn: psycopg.Connection, as_of: date) -> str:
    counts = _gap_counts(conn, as_of)
    total = sum(counts.values())
    lines = [
        "## 6. Gaps",
        "",
        "A gap is a missing week inside a series: the newer version has rows for the same "
        "(Location, site, measure) both before and after the missing week. A series that "
        "simply starts later or ends earlier is not a gap.",
        "",
    ]
    if total == 0:
        lines.append("No gaps in the version pairs up to this date.")
        lines.append("")
        return "\n".join(lines)
    lines.append(
        f"{total:,} gaps: {counts.get('single_week', 0):,} single-week and "
        f"{counts.get('multi_week', 0):,} multi-week. The table shows up to 50, newest version "
        "pair first, then the most recent missing week."
    )
    lines.append("")
    rows = _gap_rows(conn, as_of)
    if rows:
        lines.append(_gap_table(rows))
        lines.append("")
    else:
        lines.append("No gaps to show.")
        lines.append("")
    return "\n".join(lines)


def _note_tier(conn: psycopg.Connection, pair: dict[str, Any]) -> str:
    counts = _note_counts(conn, pair["pair_number"])
    summary = _pair_summary(conn, pair["pair_number"])
    rows = [[field, str(counts.get(field, 0))] for field in FIELD_ORDER]
    rows.append(["**Total**", f"**{sum(counts.get(field, 0) for field in FIELD_ORDER)}**"])
    lines = [
        "## 7. Note-tier changes",
        "",
        "Note tier: `w_avg` changes at or below 1%, and any change to `min`, `max` or "
        "`populationcoverage` above the noise threshold. Exactly 1% is note.",
        "",
        _table(["Field", "Note-tier changes"], rows, ["left", "right"]),
        "",
        f"Noise-tier changes: {summary['noise_fields']:,} (excluded from findings).",
        "",
    ]
    return "\n".join(lines)


def _method() -> str:
    return (
        "## 8. Method and limits\n\n"
        "- **Version:** one distinct published file content in capture order. Repeated "
        "captures of identical bytes collapse into one version; a reversion (A, B, A) is a "
        "new version. Neighbouring versions are compared.\n"
        "- **Key:** (Location, site, weekstart, measureid), trimmed. Values are trimmed; "
        "numbers are compared exactly as numeric (`11` = `11.0`); non-numbers as text.\n"
        "- **Relative difference:** counted from the old value, |new - old| / |old|, so 10 to "
        "25 is 150%. There is none when a value is blank or not a number, or the old value is "
        "0. Equal values are not a change.\n"
        "- **Tiers:** noise ≤ 0.000001; main = `w_avg` above 0.01 or with no relative "
        "difference; everything else, including exactly 1%, is note.\n"
        "- **Observed changes, not confirmed corrections.** The report does not assign "
        "causes, give health advice or interpret virus levels.\n"
        "- **PHAC's own list:** PHAC publishes a dated [list of data changes]"
        "(https://health-infobase.canada.ca/wastewater/technical-notes.html) that explains "
        "some of its changes. This report does not match its findings against that list.\n"
        "- **Trend is staging only.** No key is proven, so trend rows are not compared.\n"
        "- **Capture frequency:** freshness depends on how often Drainlog captured the file. "
        "A gap in captures is not evidence that PHAC did not publish.\n"
        "- **No raw files.** The report reads the database, not the CSV files, and does not "
        "reproduce raw files or full row sets. It publishes counts and selected old/new "
        "values under G1 scopes (a) and (b).\n"
        "- **As-of cutoff:** only captures before the end of the as-of date (UTC) are used. "
        "The session time zone does not affect the cutoff.\n"
    )


def _matrix_table(rows: list[dict[str, Any]]) -> str:
    measures = sorted({row["measureid"] for row in rows})
    by_location: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for row in rows:
        by_location[row["location"]][row["measureid"]] = row["keys"]
    table_rows: list[list[str]] = []
    totals: dict[str, int] = defaultdict(int)
    for location, counts in by_location.items():
        total = sum(counts.values())
        table_rows.append(
            [location, *[str(counts.get(measure, 0)) for measure in measures], str(total)]
        )
        for measure in measures:
            totals[measure] += counts.get(measure, 0)
    table_rows.sort(key=lambda row: (-int(row[-1]), row[0]))
    table_rows.append(
        [
            "**Total**",
            *[f"**{totals[measure]}**" for measure in measures],
            f"**{sum(totals.values())}**",
        ]
    )
    return _table(
        ["Location", *measures, "Total"],
        table_rows,
        ["left", *["right"] * len(measures), "right"],
    )


def _top_table(rows: list[dict[str, Any]]) -> str:
    table_rows = [
        [
            row["location"],
            row["site"],
            row["weekstart"],
            row["measureid"],
            row["field"],
            row["old_value"],
            row["new_value"],
            _percent(row["relative_difference"]),
        ]
        for row in rows
    ]
    return _table(
        [
            "Location",
            "Site",
            "Week start",
            "Measure",
            "Field",
            "Old",
            "New",
            "Relative difference",
        ],
        table_rows,
        ["left", "left", "left", "left", "left", "left", "left", "right"],
    )


def _missing_table(rows: list[dict[str, Any]]) -> str:
    table_rows = [
        [
            row["location"],
            row["site"],
            row["measureid"],
            row["weekstart"],
            row["last_w_avg"],
            str(row["pair_number"]),
            _iso(row["new_captured_at"]),
        ]
        for row in rows
    ]
    return _table(
        [
            "Location",
            "Site",
            "Measure",
            "Week start (last observed)",
            "Last observed w_avg",
            "Pair",
            "New version",
        ],
        table_rows,
        ["left", "left", "left", "left", "left", "right", "left"],
    )


def _gap_table(rows: list[dict[str, Any]]) -> str:
    table_rows = [
        [
            str(row["pair_number"]),
            row["location"],
            row["site"],
            row["measureid"],
            row["weekstart"],
            row["previous_weekstart"],
            row["next_weekstart"],
            str(row["days_before"]),
            str(row["days_after"]),
            row["previous_w_avg"],
            row["next_w_avg"],
            row["gap_kind"],
        ]
        for row in rows
    ]
    return _table(
        [
            "Pair",
            "Location",
            "Site",
            "Measure",
            "Missing week",
            "Previous week",
            "Next week",
            "Days before",
            "Days after",
            "Previous w_avg",
            "Next w_avg",
            "Kind",
        ],
        table_rows,
        [
            "right",
            "left",
            "left",
            "left",
            "left",
            "left",
            "left",
            "right",
            "right",
            "left",
            "left",
            "left",
        ],
    )


def _table(headers: list[str], rows: list[list[Any]], aligns: list[str]) -> str:
    cells = [[_cell(cell) for cell in row] for row in rows]
    widths = [len(header) for header in headers]
    for row in cells:
        if len(row) != len(headers):
            raise ValueError("table row has the wrong number of cells")
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))

    def render(cell: str, index: int) -> str:
        if aligns[index] == "right":
            return cell.rjust(widths[index])
        return cell.ljust(widths[index])

    header_line = "| " + " | ".join(render(h, i) for i, h in enumerate(headers)) + " |"
    separator = "| " + " | ".join(_rule(widths[i], aligns[i]) for i in range(len(headers))) + " |"
    body = [
        "| " + " | ".join(render(cell, i) for i, cell in enumerate(row)) + " |" for row in cells
    ]
    return "\n".join([header_line, separator, *body])


def _rule(width: int, align: str) -> str:
    width = max(3, width)
    if align == "right":
        return "-" * (width - 1) + ":"
    if align == "center":
        return ":" + "-" * (width - 2) + ":"
    return ":" + "-" * (width - 1)


def _cell(value: Any) -> str:
    if value is None:
        return "(blank)"
    text = str(value)
    if text.strip() == "":
        return "(blank)"
    return text.replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def _percent(value: Decimal | None) -> str:
    if value is None:
        return "n/a"
    if not isinstance(value, Decimal):
        value = Decimal(value)
    return f"{value * 100:.4f}%"


def _iso(moment: datetime) -> str:
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _rows(conn: psycopg.Connection, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cursor:
        cursor.execute(sql, params)
        return cursor.fetchall()


def _one(conn: psycopg.Connection, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    rows = _rows(conn, sql, params)
    return rows[0] if rows else None


def _capture_count(conn: psycopg.Connection, as_of: date) -> int:
    try:
        row = _one(
            conn,
            f"select count(*) as n from raw.captures where captured_at < {_BOUNDARY}",
            (as_of,),
        )
    except psycopg.errors.UndefinedTable as exc:
        raise ReportError("raw.captures is missing; run `drainlog load` first") from exc
    return row["n"] if row is not None else 0


def _require_marts(conn: psycopg.Connection) -> None:
    required = (
        "marts.versions",
        "marts.revisions",
        "marts.row_status",
        "marts.gaps",
        "staging.stg_aggregate",
    )
    missing = [
        name
        for name in required
        if _one(conn, "select to_regclass(%s) as oid", (name,))["oid"] is None
    ]
    if missing:
        raise ReportError(
            "dbt marts are missing (" + ", ".join(missing) + "); run `make dbt` first"
        )


def _latest_pair(conn: psycopg.Connection, as_of: date) -> dict[str, Any] | None:
    return _one(
        conn,
        f"""
        select pair_number, old_snapshot_id, old_captured_at, new_snapshot_id,
               new_captured_at, added_count, missing_count, revised_count, unchanged_count
        from marts.versions
        where new_captured_at < {_BOUNDARY}
        order by pair_number desc
        limit 1
        """,
        (as_of,),
    )


def _latest_version(conn: psycopg.Connection, as_of: date) -> dict[str, Any] | None:
    return _one(
        conn,
        f"""
        with captures as (
            select c.snapshot_id, c.captured_at,
                   row_number() over (order by c.captured_at, c.snapshot_id) as rn
            from raw.captures c
            join raw.snapshots s on s.id = c.snapshot_id
            where s.dataset = %s and s.status = 'loaded'
              and c.captured_at < {_BOUNDARY}
        ),
        ordered as (
            select *, lag(snapshot_id) over (order by rn) as previous_snapshot_id
            from captures
        )
        select snapshot_id, captured_at
        from ordered
        where previous_snapshot_id is distinct from snapshot_id
        order by rn desc
        limit 1
        """,
        (AGGREGATE, as_of),
    )


def _snapshot(conn: psycopg.Connection, snapshot_id: int) -> dict[str, Any]:
    row = _one(
        conn,
        "select sha256, byte_size, row_count from raw.snapshots where id = %s",
        (snapshot_id,),
    )
    if row is None:
        raise ReportError(f"snapshot {snapshot_id} is missing")
    return row


def _last_captures(conn: psycopg.Connection, as_of: date) -> dict[str, datetime]:
    rows = _rows(
        conn,
        f"""
        select s.dataset, max(c.captured_at) as captured_at
        from raw.captures c
        join raw.snapshots s on s.id = c.snapshot_id
        where s.status = 'loaded' and c.captured_at < {_BOUNDARY}
        group by s.dataset
        """,
        (as_of,),
    )
    return {row["dataset"]: row["captured_at"] for row in rows}


def _newest_weekstart(conn: psycopg.Connection, snapshot_id: int) -> str | None:
    row = _one(
        conn,
        """
        select max(weekstart) as weekstart
        from staging.stg_aggregate
        where snapshot_id = %s and weekstart ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
        """,
        (snapshot_id,),
    )
    return row["weekstart"] if row is not None else None


def _row_count(conn: psycopg.Connection, snapshot_id: int) -> int:
    row = _one(
        conn,
        "select count(*) as n from staging.stg_aggregate where snapshot_id = %s",
        (snapshot_id,),
    )
    return row["n"] if row is not None else 0


def _pair_summary(conn: psycopg.Connection, pair_number: int) -> dict[str, int]:
    row = _one(
        conn,
        """
        select count(*) as fields,
               count(*) filter (where tier = 'main') as main_fields,
               count(*) filter (where tier = 'note') as note_fields,
               count(*) filter (where tier = 'noise') as noise_fields
        from marts.revisions
        where pair_number = %s
        """,
        (pair_number,),
    )
    return row or {"fields": 0, "main_fields": 0, "note_fields": 0, "noise_fields": 0}


def _revised_keys(conn: psycopg.Connection, pair_number: int) -> dict[str, int]:
    row = _one(
        conn,
        """
        select count(*) as keys,
               count(*) filter (where has_main) as main_keys,
               count(*) filter (where not has_main and has_note) as note_keys,
               count(*) filter (where not has_main and not has_note) as noise_keys
        from (
            select location, site, weekstart, measureid,
                   bool_or(tier = 'main') as has_main,
                   bool_or(tier = 'note') as has_note
            from marts.revisions
            where pair_number = %s
            group by location, site, weekstart, measureid
        ) keys
        """,
        (pair_number,),
    )
    return row or {"keys": 0, "main_keys": 0, "note_keys": 0, "noise_keys": 0}


def _matrix_rows(conn: psycopg.Connection, pair_number: int) -> list[dict[str, Any]]:
    return _rows(
        conn,
        """
        select location, measureid, count(distinct (site, weekstart)) as keys
        from marts.revisions
        where pair_number = %s and tier <> 'noise'
        group by location, measureid
        order by location, measureid
        """,
        (pair_number,),
    )


def _top_main(conn: psycopg.Connection, pair_number: int) -> list[dict[str, Any]]:
    return _rows(
        conn,
        """
        select location, site, weekstart, measureid, field, old_value, new_value,
               relative_difference
        from marts.revisions
        where pair_number = %s and tier = 'main'
        order by relative_difference desc nulls last, location, site, weekstart, measureid, field
        limit 50
        """,
        (pair_number,),
    )


def _note_counts(conn: psycopg.Connection, pair_number: int) -> dict[str, int]:
    rows = _rows(
        conn,
        """
        select field, count(*) as n
        from marts.revisions
        where pair_number = %s and tier = 'note'
        group by field
        """,
        (pair_number,),
    )
    return {row["field"]: row["n"] for row in rows}


def _missing_counts(conn: psycopg.Connection, as_of: date) -> dict[str, int]:
    row = _one(
        conn,
        f"""
        select count(*) as events,
               count(distinct (r.location, r.site, r.weekstart, r.measureid)) as distinct_keys
        from marts.row_status r
        join marts.versions v on v.pair_number = r.pair_number
        where r.status = 'missing' and v.new_captured_at < {_BOUNDARY}
        """,
        (as_of,),
    )
    return row or {"events": 0, "distinct_keys": 0}


def _gap_counts(conn: psycopg.Connection, as_of: date) -> dict[str, int]:
    rows = _rows(
        conn,
        f"""
        select g.gap_kind, count(*) as n
        from marts.gaps g
        join marts.versions v on v.pair_number = g.pair_number
        where v.new_captured_at < {_BOUNDARY}
        group by g.gap_kind
        """,
        (as_of,),
    )
    return {row["gap_kind"]: row["n"] for row in rows}


def _missing_rows(conn: psycopg.Connection, as_of: date) -> list[dict[str, Any]]:
    return _rows(
        conn,
        f"""
        with values as (
            select distinct on (snapshot_id, location, site, weekstart, measureid)
                   snapshot_id, location, site, weekstart, measureid, w_avg
            from staging.stg_aggregate
            order by snapshot_id, location, site, weekstart, measureid
        )
        select r.pair_number, r.location, r.site, r.weekstart, r.measureid,
               a.w_avg as last_w_avg, v.new_captured_at
        from marts.row_status r
        join marts.versions v on v.pair_number = r.pair_number
        left join values a
            on a.snapshot_id = r.old_snapshot_id
           and a.location = r.location
           and a.site = r.site
           and a.weekstart = r.weekstart
           and a.measureid = r.measureid
        where r.status = 'missing'
          and v.new_captured_at < {_BOUNDARY}
          and not exists (
              select 1
              from marts.gaps g
              where g.pair_number = r.pair_number
                and g.location = r.location
                and g.site = r.site
                and g.weekstart = r.weekstart
                and g.measureid = r.measureid
          )
        order by v.new_captured_at desc, r.weekstart desc, r.location, r.site, r.measureid
        limit 50
        """,
        (as_of,),
    )


def _gap_rows(conn: psycopg.Connection, as_of: date) -> list[dict[str, Any]]:
    return _rows(
        conn,
        f"""
        with values as (
            select distinct on (snapshot_id, location, site, weekstart, measureid)
                   snapshot_id, location, site, weekstart, measureid, w_avg
            from staging.stg_aggregate
            order by snapshot_id, location, site, weekstart, measureid
        ),
        gaps as (
            select g.*, v.new_captured_at
            from marts.gaps g
            join marts.versions v on v.pair_number = g.pair_number
            where v.new_captured_at < {_BOUNDARY}
        )
        select gaps.pair_number, gaps.location, gaps.site, gaps.measureid, gaps.weekstart,
               gaps.previous_weekstart, gaps.next_weekstart,
               gaps.days_before, gaps.days_after, gaps.gap_kind,
               pv.w_avg as previous_w_avg, nv.w_avg as next_w_avg
        from gaps
        left join values pv
            on pv.snapshot_id = gaps.new_snapshot_id
           and pv.location = gaps.location
           and pv.site = gaps.site
           and pv.weekstart = gaps.previous_weekstart::text
           and pv.measureid = gaps.measureid
        left join values nv
            on nv.snapshot_id = gaps.new_snapshot_id
           and nv.location = gaps.location
           and nv.site = gaps.site
           and nv.weekstart = gaps.next_weekstart::text
           and nv.measureid = gaps.measureid
        order by gaps.new_captured_at desc, gaps.weekstart desc, gaps.location, gaps.site,
                 gaps.measureid
        limit 50
        """,
        (as_of,),
    )
