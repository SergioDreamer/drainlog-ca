"""V1 dbt acceptance on synthetic data.

The fixture is deliberately small and hand-computed so every rule is visible in one place:
one location, one site, one measure, fourteen weeks, two distinct contents. Each case below
exists because the plan names it (docs/03-v1-plan.md, T1):

  * revised, added, missing, unchanged;
  * a reversion (content A -> B -> A) is a new version, and a repeated capture is not;
  * a single-week gap, a multi-week gap, and leading/trailing removals that are NOT gaps;
  * numeric equivalence ("100" == " 100.00 ") and blank `site` ("") matching across versions;
  * noise, note and main tiers, including a difference of exactly 1% (which is `note`);
  * a blank-to-value change on w_avg (which is `main`).

Timeline of captures (UTC): A 06-01, A 06-02 (collapses), B 06-03, A 06-04 (reversion).
Versions: v1 = A, v2 = B, v3 = A. Pairs: 1 = A->B, 2 = B->A.
"""

import os
import shutil
import subprocess
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from drainlog.load import ensure_schema

DBT_PROJECT = os.environ.get("DRAINLOG_DBT_PROJECT", "/app/dbt")


def dbt_available() -> bool:
    """True inside the test image, where dbt and /app/dbt are both present."""
    return shutil.which("dbt") is not None and Path(DBT_PROJECT).is_dir()


pytestmark = pytest.mark.skipif(
    not dbt_available(),
    reason="needs the dbt executable and the dbt project (run inside the image)",
)

LOCATION = "Testville"
SITE = "SiteA"
MEASURE = "covN2"
BASE = {"w_avg": "100", "min": "50", "max": "150", "populationcoverage": "0.5"}


def week(number: int) -> date:
    """Week 1 is 2025-01-05; every following week is seven days later."""
    return date(2025, 1, 5) + timedelta(days=7 * (number - 1))


def row(number: int, **overrides: str) -> dict[str, str]:
    values = {**BASE, **overrides}
    return {
        "location": LOCATION,
        "site": SITE,
        "measureid": MEASURE,
        "weekstart": week(number).isoformat(),
        **values,
    }


# Content A: leading week 0, weeks 1-7, then 10-12 (9 absent so 10-12 are interior),
# week 14 blank, plus an unchanged blank-site row at week 7.
A_ROWS = [row(n) for n in (0, 1, 2, 3, 4, 5, 6, 7, 10, 11, 12)]
A_ROWS.append(row(14, w_avg="", min="", max="", populationcoverage=""))
A_ROWS.append(row(7, site=""))  # blank site stays "" (not NULL) so it joins across versions

# Content B: leading week 0, week 6 and 10-12 removed; 8/9/13 and trailing week 15 added;
# week 7 formatted differently but numerically equal; week 14 filled in; blank-site row kept.
B_ROWS = [row(n) for n in (1, 2, 3, 4, 5, 7, 8, 9, 13, 15)]
B_ROWS[0] = row(1, w_avg="101")  # exactly 1% of the old value: note, not main
B_ROWS[1] = row(2, w_avg="102")  # +2%: main
B_ROWS[2] = row(3, w_avg="100.00001")  # ~1e-7 relative: noise
B_ROWS[3] = row(4, min="60")  # min is never main: note
B_ROWS[4] = row(5, populationcoverage="")  # blank on a non-w_avg field: note
B_ROWS[5] = row(7, w_avg=" 100.00 ", min="50.0", max=" 150", populationcoverage="0.50")  # unchanged
B_ROWS.append(row(14, w_avg="5", min="1", max="9", populationcoverage="0.5"))
B_ROWS.append(row(7, site=""))  # must match A's blank-site row as unchanged


def run_dbt_build(conn, tmp_path: Path) -> None:
    """Run `dbt build` against the test database and fail with dbt's own output."""
    info = conn.info
    env = {
        **os.environ,
        "DBT_PGHOST": info.host or "postgres",
        "DBT_PGPORT": str(info.port or 5432),
        "DBT_PGUSER": info.user or "drainlog",
        "DBT_PGPASSWORD": info.password or "",
        "DBT_PGDATABASE": info.dbname,
        "DBT_PROFILES_DIR": DBT_PROJECT,
        "DBT_TARGET_PATH": str(tmp_path / "dbt-target"),
        "DBT_LOG_PATH": str(tmp_path / "dbt-logs"),
    }
    result = subprocess.run(
        ["dbt", "build", "--project-dir", DBT_PROJECT],
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"dbt build failed\n{result.stdout}\n{result.stderr}"


def _add_snapshot(conn, sha256: str, captured_at: list[datetime]) -> int:
    snapshot_id = conn.execute(
        "INSERT INTO raw.snapshots (dataset, sha256, byte_size, status, row_count, raw_key) "
        "VALUES ('wastewater_aggregate', %s, 0, 'loaded', 0, 'test') RETURNING id",
        (sha256,),
    ).fetchone()[0]
    for moment in captured_at:
        conn.execute(
            "INSERT INTO raw.captures (snapshot_id, source, captured_at) VALUES (%s, 'test', %s)",
            (snapshot_id, moment),
        )
    return snapshot_id


def _add_rows(conn, snapshot_id: int, rows: list[dict[str, str]]) -> None:
    for number, values in enumerate(rows, start=1):
        conn.execute(
            "INSERT INTO raw.aggregate_rows (snapshot_id, row_number, location, site, city, "
            "province, country, epiyear, epiweek, weekstart, measureid, w_avg, min, max, "
            "populationcoverage, pruid) "
            "VALUES (%s, %s, %s, %s, '', '', 'Canada', '2025', '', %s, %s, %s, %s, %s, %s, '')",
            (
                snapshot_id,
                number,
                values["location"],
                values["site"],
                values["weekstart"],
                values["measureid"],
                values["w_avg"],
                values["min"],
                values["max"],
                values["populationcoverage"],
            ),
        )


def test_dbt_models_on_synthetic_data(test_db_connection, tmp_path):
    conn = test_db_connection
    ensure_schema(conn)

    content_a = _add_snapshot(
        conn,
        "a" * 64,
        [datetime(2025, 6, 1, tzinfo=UTC), datetime(2025, 6, 2, tzinfo=UTC)],
    )
    content_b = _add_snapshot(conn, "b" * 64, [datetime(2025, 6, 3, tzinfo=UTC)])
    # A reversion: the same bytes as content A, observed again later.
    conn.execute(
        "INSERT INTO raw.captures (snapshot_id, source, captured_at) VALUES (%s, 'test', %s)",
        (content_a, datetime(2025, 6, 4, tzinfo=UTC)),
    )
    _add_rows(conn, content_a, A_ROWS)
    _add_rows(conn, content_b, B_ROWS)

    run_dbt_build(conn, tmp_path)

    # Four captures, three versions (the repeat collapses), therefore two pairs.
    versions = conn.execute(
        "SELECT pair_number, old_snapshot_id, new_snapshot_id, added_count, missing_count, "
        "revised_count, unchanged_count FROM marts.versions ORDER BY pair_number"
    ).fetchall()
    assert versions == [
        (1, content_a, content_b, 4, 5, 6, 2),
        (2, content_b, content_a, 5, 4, 6, 2),
    ]

    # Tiers: exactly 1% is note, +2% is main, ~1e-7 is noise, min/popcov changes are note,
    # and a blank-to-value w_avg is main.
    tiers = dict(
        conn.execute(
            "SELECT tier, count(*) FROM marts.revisions WHERE pair_number = 1 GROUP BY tier"
        ).fetchall()
    )
    assert tiers == {"main": 2, "note": 6, "noise": 1}

    boundary = conn.execute(
        "SELECT tier, relative_difference FROM marts.revisions "
        "WHERE pair_number = 1 AND weekstart = %s AND field = 'w_avg'",
        (week(1).isoformat(),),
    ).fetchone()
    assert boundary == ("note", Decimal("0.01"))

    blank_to_value = conn.execute(
        "SELECT tier FROM marts.revisions "
        "WHERE pair_number = 1 AND weekstart = %s AND field = 'w_avg'",
        (week(14).isoformat(),),
    ).fetchone()
    assert blank_to_value == ("main",)

    # Added and missing keys, per pair.
    statuses = dict(
        conn.execute(
            "SELECT status, count(*) FROM marts.row_status WHERE pair_number = 1 GROUP BY status"
        ).fetchall()
    )
    assert statuses == {"added": 4, "missing": 5}

    # Week 6 is a single-week hole; weeks 10-12 sit in a wider hole.
    # Leading week 0 (pair 1) and trailing week 15 (pair 2) are NOT interior, so not gaps.
    gap_kinds = dict(
        conn.execute("SELECT gap_kind, count(*) FROM marts.gaps GROUP BY gap_kind").fetchall()
    )
    assert gap_kinds == {"single_week": 2, "multi_week": 5}
    gap_weeks = {r[0] for r in conn.execute("SELECT weekstart FROM marts.gaps").fetchall()}
    assert week(0).isoformat() not in gap_weeks
    assert week(15).isoformat() not in gap_weeks
    single_week = conn.execute(
        "SELECT weekstart FROM marts.gaps WHERE pair_number = 1 AND gap_kind = 'single_week'"
    ).fetchall()
    assert single_week == [(week(6).isoformat(),)]

    # The latest version is the reverted content A: 13 rows, version 3.
    assert conn.execute("SELECT count(*) FROM marts.current").fetchone()[0] == len(A_ROWS)
    assert conn.execute("SELECT DISTINCT version_number FROM marts.current").fetchall() == [(3,)]
    assert conn.execute("SELECT DISTINCT snapshot_id FROM marts.current").fetchall() == [
        (content_a,)
    ]

    # History keeps both contents and counts how often each was seen.
    assert conn.execute("SELECT count(*) FROM marts.history").fetchone()[0] == len(A_ROWS) + len(
        B_ROWS
    )
    spans = dict(
        conn.execute(
            "SELECT snapshot_id, max(capture_count) FROM marts.history GROUP BY snapshot_id"
        ).fetchall()
    )
    assert spans == {content_a: 3, content_b: 1}


def test_relative_difference_is_counted_from_the_old_value(test_db_connection, tmp_path):
    conn = test_db_connection
    ensure_schema(conn)
    old = _add_snapshot(conn, "a" * 64, [datetime(2025, 6, 1, tzinfo=UTC)])
    new = _add_snapshot(conn, "b" * 64, [datetime(2025, 6, 2, tzinfo=UTC)])
    pairs = [("10", "25"), ("25", "10"), ("-4", "4"), ("5", "0"), ("0", "5"), ("0", "0.0")]
    _add_rows(conn, old, [row(n, w_avg=a, min=a) for n, (a, _) in enumerate(pairs, start=1)])
    _add_rows(conn, new, [row(n, w_avg=b, min=b) for n, (_, b) in enumerate(pairs, start=1)])

    run_dbt_build(conn, tmp_path)

    def found(field):
        return conn.execute(
            "SELECT relative_difference, tier FROM marts.revisions "
            "WHERE field = %s ORDER BY weekstart",
            (field,),
        ).fetchall()

    # The last pair is the same number, so it is not a change. A change from 0 has no relative
    # difference; for `w_avg` it is still a main finding.
    sizes = [Decimal("1.5"), Decimal("0.6"), Decimal("2"), Decimal("1"), None]
    assert found("w_avg") == [(size, "main") for size in sizes]
    assert found("min") == [(size, "note") for size in sizes]
