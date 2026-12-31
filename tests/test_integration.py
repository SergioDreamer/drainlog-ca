"""V0 acceptance on the real local captures. Skipped where the data is absent (e.g. CI).

Run with `make test-integration`. Expected counts come from docs/hypothesis-test.md.
"""

import hashlib
import os
from datetime import UTC, datetime
from pathlib import Path

import pytest

from comparison import compare_versions
from drainlog.importer import Capture, import_captures, wayback_captures
from drainlog.load import load_store
from drainlog.schema import AGGREGATE, TREND
from drainlog.store import LocalStore
from test_dbt import dbt_available, run_dbt_build

DATA_DIR = os.environ.get("DRAINLOG_DATA_DIR")

pytestmark = pytest.mark.skipif(
    not (DATA_DIR and os.environ.get("DRAINLOG_TEST_DB_URL")),
    reason="needs DRAINLOG_DATA_DIR and DRAINLOG_TEST_DB_URL (make test-integration)",
)

# 2026-12-07 seed copies (owner local time, UTC-5). The local files carry the same bytes.
SEEDS = (
    (
        AGGREGATE,
        "raw/wastewater_aggregate_20261203.csv",
        "04ec541a042e10d53fe9d0bf47aee43e23b1d11f3d73ce3bc16d535188d67770",
        datetime(2026, 12, 7, 15, 18, tzinfo=UTC),
    ),
    (
        TREND,
        "raw/wastewater_trend_20261203.csv",
        "231a3bc7805d63188e374b921a470db75e62bfe60fa922c73c1bf4f18f3a25c8",
        datetime(2026, 12, 7, 15, 26, tzinfo=UTC),
    ),
)


def _counts(conn) -> list[tuple]:
    return conn.execute(
        "SELECT (SELECT count(*) FROM raw.snapshots), (SELECT count(*) FROM raw.captures), "
        "(SELECT count(*) FROM raw.aggregate_rows), (SELECT count(*) FROM raw.trend_rows)"
    ).fetchall()


def _files(root: Path) -> dict[str, str]:
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*")
        if p.is_file()
    }


def _real_captures(data: Path) -> list[Capture]:
    """The 13 Wayback aggregate captures, 18 trend captures and the two seed copies."""
    captures = wayback_captures(data / "wayback")
    assert [c.dataset for c in captures].count(AGGREGATE) == 13
    assert [c.dataset for c in captures].count(TREND) == 18
    for dataset, name, sha256, captured_at in SEEDS:
        path = data / name
        assert hashlib.sha256(path.read_bytes()).hexdigest() == sha256
        captures.append(Capture(path, dataset, "seed", captured_at))
    return captures


def test_v0_acceptance_on_real_captures(test_db_connection, tmp_path):
    data = Path(DATA_DIR)
    captures = _real_captures(data)
    # A real capture cut off mid-row stands in for a damaged download.
    damaged = tmp_path / "damaged.csv"
    damaged.write_bytes((data / SEEDS[0][1]).read_bytes()[:100_000])
    captures.append(Capture(damaged, AGGREGATE, "damaged", datetime(2026, 12, 8, tzinfo=UTC)))

    store = LocalStore(tmp_path / "store")
    import_captures(store, captures)
    first = load_store(test_db_connection, store)
    files, counts = _files(store.root), _counts(test_db_connection)

    # (a) idempotent rerun
    import_captures(store, captures)
    second = load_store(test_db_connection, store)
    assert (second["new_snapshots"], second["new_rows"], second["new_captures"]) == (0, 0, 0)
    assert _files(store.root) == files
    assert _counts(test_db_connection) == counts

    # (b) both trend column variants loaded, with and without weekStart
    variants = test_db_connection.execute(
        "SELECT DISTINCT columns[5], array_length(columns, 1) FROM raw.snapshots "
        "WHERE dataset = %s",
        (TREND,),
    ).fetchall()
    assert set(variants) == {("min", 12), ("min", 13), ("t_low", 13)}

    # (c) the damaged file is rejected and contributes no rows
    assert first["rejected_by_reason"] == {"ragged_row": 1}
    rejected_rows = test_db_connection.execute(
        "SELECT count(*) FROM raw.aggregate_rows r JOIN raw.snapshots s ON s.id = r.snapshot_id "
        "WHERE s.status = 'rejected'"
    ).fetchone()[0]
    assert rejected_rows == 0

    # (d) historical observed changes and disappearing keys
    aggregate = compare_versions(test_db_connection, AGGREGATE, ["wayback", "seed"])
    trend = compare_versions(test_db_connection, TREND, ["wayback", "seed"])
    print(f"\naggregate: {aggregate}\ntrend: {trend}")
    assert aggregate["pairs"] == 13
    assert aggregate["changed"] == 213_050
    assert aggregate["removed"] == 1_323
    assert trend["removed"] == 11


@pytest.mark.skipif(
    not dbt_available(),
    reason="needs the dbt executable and the dbt project (run inside the image)",
)
def test_v1_dbt_acceptance_on_real_captures(test_db_connection, tmp_path):
    """The T1 acceptance numbers on the owner's captures (docs/03-v1-plan.md, T1)."""
    store = LocalStore(tmp_path / "store")
    import_captures(store, _real_captures(Path(DATA_DIR)))
    load_store(test_db_connection, store)

    run_dbt_build(test_db_connection, tmp_path)

    pairs, revised, missing, added = test_db_connection.execute(
        "SELECT count(*), sum(revised_count), sum(missing_count), sum(added_count) "
        "FROM marts.versions"
    ).fetchone()
    tiers = dict(
        test_db_connection.execute(
            "SELECT tier, count(*) FROM marts.revisions WHERE field = 'w_avg' GROUP BY tier"
        ).fetchall()
    )
    print(f"\npairs={pairs} revised={revised} missing={missing} added={added} w_avg={tiers}")

    # Expected values from the plan; if one differs, report it rather than tune the rules.
    assert (pairs, revised, missing) == (13, 213_050, 1_323)
    assert tiers["noise"] == 143_305
    assert tiers["main"] == 29_719
