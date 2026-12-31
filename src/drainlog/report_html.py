"""Render the interactive HTML report from the dbt marts.

The report is one self-contained file: the page, its styles, its script and its data. It loads
nothing from the network. Like the Markdown report it reads only the database, uses the as-of
date as an explicit UTC cutoff and never prints the current time, so the same database, date
and `values` setting produce identical bytes.

The page compares every captured version with the one captured before it. Counts are always
included. `values` decides which old and new values are embedded:

- `all`: every changed value above the noise threshold, for every comparison;
- `main`: only weekly averages that changed by more than 1%, for every comparison;
- `latest`: every changed value for the latest comparison, counts only for the older ones.
"""

from __future__ import annotations

import json
import math
import re
from datetime import date, timedelta
from importlib import resources
from pathlib import Path
from typing import Any, Literal

import psycopg

from drainlog import __version__
from drainlog.report import (
    _ATTRIBUTION,
    _BOUNDARY,
    FIELD_ORDER,
    ReportError,
    _capture_count,
    _freshness,
    _iso,
    _last_captures,
    _latest_version,
    _method,
    _newest_weekstart,
    _require_marts,
    _rows,
    _snapshot,
    resolve_as_of,
)
from drainlog.schema import AGGREGATE

Values = Literal["all", "main", "latest"]
VALUES: tuple[Values, ...] = ("all", "main", "latest")

# The page shows the size of a change as counted from the old value: (new - old) / |old|.
# Upper edges of the size groups for weekly averages that changed by more than 1%; the last
# group is open-ended. 1.0 is a value that doubled, 9.0 is ten times the old value. A decrease
# cannot be larger than 1.0.
SIZE_EDGES = (0.05, 0.10, 0.25, 0.50, 1.0, 9.0)

# The same number pattern as the dbt macro `number_pattern`, so the page and the models agree
# on what is a number.
_NUMBER = re.compile(r"^[+-]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?$")
_ISO_DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_ROW_COLUMNS = ("l", "w", "m", "f", "o", "n", "t", "h")


def build_html_report(
    conn: psycopg.Connection, as_of: date | None = None, values: Values = "all"
) -> str:
    """Build the whole page. Raises ReportError when the database cannot support it."""
    meta, rows = collect(conn, as_of, values)
    return render(meta, rows)


def write_html_report(
    db_url: str, as_of: date | None, out_dir: Path, values: Values = "all"
) -> Path:
    """Build the page and write it to `out_dir/report-<as-of>.html`."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    with psycopg.connect(db_url) as conn:
        resolved = resolve_as_of(conn, as_of)
        text = build_html_report(conn, resolved, values)
    path = out_dir / f"report-{resolved.isoformat()}.html"
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def render(meta: dict[str, Any], rows: dict[int, dict[str, list[Any]]]) -> str:
    """Put the data into the page template."""
    template = (
        resources.files("drainlog").joinpath("templates", "report.html").read_text(encoding="utf-8")
    )
    blocks = "\n".join(
        f'<script type="application/json" id="d-rows-{number}">{_json(columns)}</script>'
        for number, columns in sorted(rows.items())
    )
    for marker in ("/*META*/", "<!--ROWS-->"):
        if template.count(marker) != 1:
            raise ReportError(f"the page template must contain {marker} exactly once")
    return template.replace("/*META*/", _json(meta)).replace("<!--ROWS-->", blocks)


def collect(
    conn: psycopg.Connection, as_of: date | None, values: Values
) -> tuple[dict[str, Any], dict[int, dict[str, list[Any]]]]:
    """Read everything the page shows: the page data and the changed values per comparison."""
    if values not in VALUES:
        raise ReportError(f"values must be one of {', '.join(VALUES)}")
    resolved = resolve_as_of(conn, as_of)
    meta: dict[str, Any] = {
        "asOf": resolved.isoformat(),
        "generator": f"drainlog {__version__}",
        "values": values,
        "message": "",
        "measures": [],
        "fields": list(FIELD_ORDER),
        "sizeEdges": list(SIZE_EDGES),
        "weeks": [],
        "locs": [],
        "versions": [],
        "firstVersion": "",
        "versionList": [],
        "coverageStart": "",
        "cov": [],
        "gone": [],
        "freshness": [],
        "method": _page_method(),
        "attribution": _ATTRIBUTION.format(captures="Captures used: none"),
    }
    if _capture_count(conn, resolved) == 0:
        meta["message"] = (
            "No captures were found in the database up to the end of this date. There is "
            "nothing to report, and no data was reproduced."
        )
        return meta, {}
    _require_marts(conn)

    versions = _versions(conn, resolved)
    if versions:
        snapshot_ids = [versions[0]["old_snapshot_id"]] + [v["new_snapshot_id"] for v in versions]
        latest_captured_at = versions[-1]["new_captured_at"]
        first_captured_at = versions[0]["old_captured_at"]
    else:
        latest = _latest_version(conn, resolved)
        if latest is None:
            meta["message"] = (
                "No aggregate captures were found up to the end of this date. The report "
                "compares the aggregate file only; trend is staging only."
            )
            return meta, {}
        snapshot_ids = [latest["snapshot_id"]]
        latest_captured_at = first_captured_at = latest["captured_at"]
        meta["message"] = (
            "Only one aggregate version has been captured up to this date, so there is no "
            "neighbouring version to compare."
        )
    latest_id = snapshot_ids[-1]

    captured = [first_captured_at] + [v["new_captured_at"] for v in versions]
    hashes = [_snapshot(conn, snapshot_id)["sha256"] for snapshot_id in snapshot_ids]
    meta["versionList"] = [
        {"at": _iso(at), "sha": sha256[:12]} for at, sha256 in zip(captured, hashes, strict=True)
    ]
    captures = [(AGGREGATE, first_captured_at, hashes[0])]
    if len(snapshot_ids) > 1:
        captures.append((AGGREGATE, latest_captured_at, hashes[-1]))
    lines = [
        f"Captures used: {dataset} {_iso(captured_at)} SHA-256 {sha256[:12]}"
        for dataset, captured_at, sha256 in captures
    ]
    between = len(snapshot_ids) - 2
    if between > 0:
        lines.append(
            f"  and the {between} version{'' if between == 1 else 's'} captured between these two"
        )
    meta["attribution"] = _ATTRIBUTION.format(captures="\n".join(lines))
    meta["freshness"] = _bullets(
        _freshness(
            resolved,
            _last_captures(conn, resolved),
            latest_captured_at,
            _newest_weekstart(conn, latest_id),
        )
    )
    meta["firstVersion"] = _iso(first_captured_at)

    places = _Places(conn, snapshot_ids)
    meta["measures"] = places.measures
    meta["locs"] = places.locs

    pair_numbers = [v["pair_number"] for v in versions]
    weeks = _Index()
    rows = _changed_values(conn, pair_numbers, values, places, weeks, versions)
    meta["weeks"] = weeks.items
    meta["versions"] = [_version_entry(v) for v in versions]
    meta["gone"] = _disappeared_runs(conn, pair_numbers, places)
    meta["coverageStart"], meta["cov"] = _coverage(conn, snapshot_ids, places)
    return meta, rows


class _Index:
    """Gives every distinct text a stable number, in order of first use."""

    def __init__(self) -> None:
        self.items: list[str] = []
        self._numbers: dict[str, int] = {}

    def number(self, text: str) -> int:
        if text not in self._numbers:
            self._numbers[text] = len(self.items)
            self.items.append(text)
        return self._numbers[text]


class _Places:
    """The series in the captured versions: location, site, province and level."""

    def __init__(self, conn: psycopg.Connection, snapshot_ids: list[int]) -> None:
        found = _rows(
            conn,
            """
            select distinct on (location, site)
                   location, site, coalesce(province, '') as province,
                   coalesce(city, '') as city
            from staging.stg_aggregate
            where snapshot_id = any(%s)
            order by location, site, array_position(%s::bigint[], snapshot_id::bigint) desc
            """,
            (snapshot_ids, snapshot_ids),
        )
        self.locs: list[list[Any]] = []
        self._numbers: dict[tuple[str, str], int] = {}
        for row in found:
            self._numbers[(row["location"], row["site"])] = len(self.locs)
            self.locs.append(
                [
                    row["location"],
                    1 if row["site"] else 0,
                    row["province"],
                    _level(row["province"], row["city"], row["site"]),
                    row["site"],
                ]
            )
        measures = _rows(
            conn,
            "select distinct measureid from staging.stg_aggregate "
            "where snapshot_id = any(%s) order by measureid",
            (snapshot_ids,),
        )
        self.measures: list[str] = [row["measureid"] for row in measures]
        self._measure_numbers = {name: number for number, name in enumerate(self.measures)}

    def loc(self, location: str, site: str) -> int:
        return self._numbers[(location, site)]

    def measure(self, measureid: str) -> int:
        return self._measure_numbers[measureid]


def _level(province: str, city: str, site: str) -> str:
    """PHAC publishes a series for the country, each province, each city and each site."""
    if site:
        return "Site"
    if city:
        return "City"
    if province:
        return "Province"
    return "Country"


def _versions(conn: psycopg.Connection, as_of: date) -> list[dict[str, Any]]:
    """Every version pair up to the cutoff, with its row and value counts by tier."""
    versions = _rows(
        conn,
        f"""
        with key_tier as (
            select pair_number, location, site, weekstart, measureid,
                   case when bool_or(tier = 'main') then 'main'
                        when bool_or(tier = 'note') then 'note'
                        else 'noise' end as tier
            from marts.revisions
            group by pair_number, location, site, weekstart, measureid
        ),
        key_counts as (
            select pair_number,
                   count(*) filter (where tier = 'main') as main,
                   count(*) filter (where tier = 'note') as note,
                   count(*) filter (where tier = 'noise') as noise
            from key_tier
            group by pair_number
        ),
        field_counts as (
            select pair_number,
                   count(*) filter (where tier = 'main') as f_main,
                   count(*) filter (where tier = 'note') as f_note,
                   count(*) filter (where tier = 'noise') as f_noise
            from marts.revisions
            group by pair_number
        )
        select v.pair_number, v.old_snapshot_id, v.old_captured_at, v.new_snapshot_id,
               v.new_captured_at, v.added_count, v.missing_count, v.revised_count,
               v.unchanged_count,
               coalesce(k.main, 0) as main, coalesce(k.note, 0) as note,
               coalesce(k.noise, 0) as noise, coalesce(f.f_main, 0) as f_main,
               coalesce(f.f_note, 0) as f_note, coalesce(f.f_noise, 0) as f_noise
        from marts.versions v
        left join key_counts k using (pair_number)
        left join field_counts f using (pair_number)
        where v.new_captured_at < {_BOUNDARY}
        order by v.pair_number
        """,
        (as_of,),
    )
    for version in versions:
        version["stats"] = {
            "binsUp": [0] * (len(SIZE_EDGES) + 1),
            "binsDown": [0] * (len(SIZE_EDGES) + 1),
            "fromZero": 0,
            "blank": 0,
            "noteByField": [0] * len(FIELD_ORDER),
            "ups": 0,
            "downs": 0,
            "top": None,
            "heat": {},
        }
        version["embedded"] = "none"
    return versions


def _version_entry(version: dict[str, Any]) -> dict[str, Any]:
    stats = version["stats"]
    return {
        "n": version["pair_number"],
        "old": _iso(version["old_captured_at"]),
        "new": _iso(version["new_captured_at"]),
        "added": version["added_count"],
        "missing": version["missing_count"],
        "revised": version["revised_count"],
        "unchanged": version["unchanged_count"],
        "main": version["main"],
        "note": version["note"],
        "noise": version["noise"],
        "f_main": version["f_main"],
        "f_note": version["f_note"],
        "f_noise": version["f_noise"],
        "embedded": version["embedded"],
        "binsUp": stats["binsUp"],
        "binsDown": stats["binsDown"],
        "fromZero": stats["fromZero"],
        "blank": stats["blank"],
        "noteByField": stats["noteByField"],
        "ups": stats["ups"],
        "downs": stats["downs"],
        "top": stats["top"],
        "heat": [[loc, *counts] for loc, counts in sorted(stats["heat"].items())],
    }


def _direction(old: str, new: str) -> int:
    """1 when the value went up, -1 when it went down, 0 when either side is not a number."""
    if not (_NUMBER.match(old) and _NUMBER.match(new)):
        return 0
    before, after = float(old), float(new)
    return 1 if after > before else -1 if after < before else 0


def _change(old: str, new: str) -> float | None:
    """Change counted from the old value, as a fraction: 1.0 is a value that doubled.

    None when either side is not a number. Infinite when the old value is 0 and the new one is
    not: there is no percentage to take. The page does the same sum on the same two values, in
    the same order, so both get the same number.
    """
    if not (_NUMBER.match(old) and _NUMBER.match(new)):
        return None
    before, after = float(old), float(new)
    if before == 0:
        return 0.0 if after == 0 else math.copysign(math.inf, after)
    return (after - before) / abs(before)


def _size_bin(size: float) -> int:
    for number, edge in enumerate(SIZE_EDGES):
        if size <= edge:
            return number
    return len(SIZE_EDGES)


def _page_method() -> list[str]:
    """The Markdown report's method notes, with the two that the page words differently."""
    notes = [
        note
        for note in _bullets(_method())
        if not note.startswith(("**Relative difference:**", "**Tiers:**"))
    ]
    if len(notes) < 2:
        raise ReportError("the method notes of the Markdown report have changed")
    page_notes = [
        "**Size of a change:** counted from the old value, (new - old) / old. A value that "
        "doubled shows +100% and one that halved shows −50%. When the new value is at least "
        "twice the old one, the page also says how many times the old value it is. A change "
        "from 0 has no percentage. Equal values are not a change.",
        "**Groups:** a weekly average is in the group above 1% when the difference is more "
        "than 1% of the larger of the old and new value, or when one side is blank or not a "
        "number. An increase of between 1.00% and 1.01% of the old value is therefore in the "
        "smaller group. Changes of one part in a million or less are counted, not listed.",
        "**Lowest and highest on record:** PHAC's data dictionary describes `min` and `max` as "
        "the lowest and highest weekly average recorded over the years for the same "
        "epidemiological week. They repeat on the rows of every year for that week, so one new "
        "weekly average can change them on several rows.",
    ]
    return notes[:2] + page_notes + notes[2:]


def _changed_values(
    conn: psycopg.Connection,
    pair_numbers: list[int],
    values: Values,
    places: _Places,
    weeks: _Index,
    versions: list[dict[str, Any]],
) -> dict[int, dict[str, list[Any]]]:
    """Fill each version's counts and return the changed values to embed, per comparison.

    The values of a comparison are stored largest change first.

    Values at or below the noise threshold are counted (in `versions`) and never embedded.
    """
    if not pair_numbers:
        return {}
    found = _rows(
        conn,
        """
        select pair_number, location, site, weekstart, measureid, field,
               coalesce(old_value, '') as old_value, coalesce(new_value, '') as new_value,
               tier
        from marts.revisions
        where tier <> 'noise' and pair_number = any(%s)
        order by pair_number, location, site, weekstart, measureid, field
        """,
        (pair_numbers,),
    )
    # Largest change first, as the page counts it. Values with no size come last. The sort is
    # stable, so the order of the query decides between equal sizes.
    for row in found:
        row["change"] = _change(row["old_value"], row["new_value"])
    found.sort(
        key=lambda row: (
            row["pair_number"],
            1.0 if row["change"] is None else -abs(row["change"]),
        )
    )
    by_number = {v["pair_number"]: v for v in versions}
    latest = pair_numbers[-1]
    field_numbers = {name: number for number, name in enumerate(FIELD_ORDER)}

    # How many comparisons changed the same value (same series, week and field).
    times_changed: dict[tuple[Any, ...], int] = {}
    for row in found:
        key = (row["location"], row["site"], row["weekstart"], row["measureid"], row["field"])
        times_changed[key] = times_changed.get(key, 0) + 1

    rows: dict[int, dict[str, list[Any]]] = {}
    seen_keys: set[tuple[Any, ...]] = set()
    for row in found:
        number = row["pair_number"]
        version = by_number[number]
        stats = version["stats"]
        loc = places.loc(row["location"], row["site"])
        measure = places.measure(row["measureid"])
        field = field_numbers[row["field"]]
        is_main = row["tier"] == "main"
        change = row["change"]
        direction = _direction(row["old_value"], row["new_value"])

        if is_main:
            if change is None or direction == 0:
                # No size to take: one side is not a number, or both are zero.
                stats["blank"] += 1
            else:
                if math.isinf(change):
                    stats["fromZero"] += 1
                else:
                    side = "binsUp" if direction > 0 else "binsDown"
                    stats[side][_size_bin(abs(change))] += 1
                if stats["top"] is None:
                    stats["top"] = {
                        "l": loc,
                        "m": measure,
                        "week": row["weekstart"],
                        "old": row["old_value"],
                        "new": row["new_value"],
                        "dir": direction,
                    }
            if direction > 0:
                stats["ups"] += 1
            elif direction < 0:
                stats["downs"] += 1
        else:
            stats["noteByField"][field] += 1

        key = (number, row["location"], row["site"], row["weekstart"], row["measureid"])
        if key not in seen_keys:
            seen_keys.add(key)
            counts = stats["heat"].setdefault(loc, [0] * len(places.measures))
            counts[measure] += 1

        if values == "latest" and number != latest:
            continue
        if values == "main" and not is_main:
            continue
        columns = rows.setdefault(number, {name: [] for name in _ROW_COLUMNS})
        columns["l"].append(loc)
        columns["w"].append(weeks.number(row["weekstart"]))
        columns["m"].append(measure)
        columns["f"].append(field)
        columns["o"].append(row["old_value"])
        columns["n"].append(row["new_value"])
        columns["t"].append(1 if is_main else 0)
        columns["h"].append(times_changed[key[1:] + (row["field"],)])

    for number in pair_numbers:
        version = by_number[number]
        if values == "all" or (values == "latest" and number == latest):
            version["embedded"] = "all"
        elif values == "main":
            version["embedded"] = "main"
        # A comparison with no changed value above the noise threshold still gets a block,
        # so the page can tell "nothing changed" from "values not included".
        if version["embedded"] != "none":
            rows.setdefault(number, {name: [] for name in _ROW_COLUMNS})
    return rows


def _disappeared_runs(
    conn: psycopg.Connection, pair_numbers: list[int], places: _Places
) -> list[list[Any]]:
    """Rows that disappeared between versions; weeks in a row are combined into one line.

    Each line: comparison, place, measure, 1 for a gap inside a series (0 for the start or end
    of a series), first missing week, last missing week, number of rows.
    """
    if not pair_numbers:
        return []
    found = _rows(
        conn,
        """
        select r.pair_number, r.location, r.site, r.measureid, r.weekstart,
               (g.weekstart is not null) as is_gap
        from marts.row_status r
        left join marts.gaps g using (pair_number, location, site, weekstart, measureid)
        where r.status = 'missing' and r.pair_number = any(%s)
        order by r.pair_number desc, r.location, r.site, r.measureid, is_gap, r.weekstart
        """,
        (pair_numbers,),
    )
    runs: list[list[Any]] = []
    previous: tuple[Any, ...] | None = None
    previous_week: date | None = None
    for row in found:
        series = (row["pair_number"], row["location"], row["site"], row["measureid"], row["is_gap"])
        week = date.fromisoformat(row["weekstart"]) if _ISO_DATE.match(row["weekstart"]) else None
        follows = (
            series == previous
            and week is not None
            and previous_week is not None
            and week - previous_week == timedelta(days=7)
        )
        if follows:
            runs[-1][5] = row["weekstart"]
            runs[-1][6] += 1
        else:
            runs.append(
                [
                    row["pair_number"],
                    places.loc(row["location"], row["site"]),
                    places.measure(row["measureid"]),
                    1 if row["is_gap"] else 0,
                    row["weekstart"],
                    row["weekstart"],
                    1,
                ]
            )
        previous, previous_week = series, week
    runs.sort(key=lambda run: (-run[0], places.locs[run[1]][0], run[1], run[2], run[4]))
    return runs


def _coverage(
    conn: psycopg.Connection, snapshot_ids: list[int], places: _Places
) -> tuple[str, list[list[Any]]]:
    """Which weeks each series has in the latest version.

    Returns the first week of the axis and one line per series: place, measure, the offset of
    its first week in weeks, and one character per week up to its last week: `1` published in
    the latest version, `2` published in an earlier captured version only, `0` in no captured
    version.
    """
    latest_id = snapshot_ids[-1]
    present_rows = _rows(
        conn,
        "select location, site, measureid, weekstart from staging.stg_aggregate "
        "where snapshot_id = %s",
        (latest_id,),
    )
    earlier_rows = _rows(
        conn,
        """
        select distinct o.location, o.site, o.measureid, o.weekstart
        from staging.stg_aggregate o
        where o.snapshot_id = any(%s)
          and not exists (
              select 1 from staging.stg_aggregate c
              where c.snapshot_id = %s and c.location = o.location and c.site = o.site
                and c.measureid = o.measureid and c.weekstart = o.weekstart
          )
        """,
        (snapshot_ids[:-1], latest_id),
    )

    def by_series(found: list[dict[str, Any]]) -> dict[tuple[int, int], set[date]]:
        result: dict[tuple[int, int], set[date]] = {}
        for row in found:
            if not _ISO_DATE.match(row["weekstart"]):
                continue
            series = (places.loc(row["location"], row["site"]), places.measure(row["measureid"]))
            result.setdefault(series, set()).add(date.fromisoformat(row["weekstart"]))
        return result

    present = by_series(present_rows)
    earlier = by_series(earlier_rows)
    if not present:
        return "", []
    start = min(min(weeks) for weeks in present.values())
    lines: list[list[Any]] = []
    for series in sorted(present):
        weeks = {(week - start).days // 7 for week in present[series]}
        gone = {(week - start).days // 7 for week in earlier.get(series, set())}
        first, last = min(weeks), max(weeks)
        marks = "".join(
            "1" if number in weeks else "2" if number in gone else "0"
            for number in range(first, last + 1)
        )
        lines.append([series[0], series[1], first, marks])
    return start.isoformat(), lines


def _bullets(markdown: str) -> list[str]:
    """The bullet lines of a Markdown section, without the leading dash."""
    return [line[2:] for line in markdown.split("\n") if line.startswith("- ")]


def _json(value: Any) -> str:
    """Compact JSON that is safe inside a script element: `<` never appears literally."""
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return text.replace("<", "\\u003c")
