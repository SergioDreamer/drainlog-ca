# Tests for the drainlog load module.

import json
import os
from datetime import UTC, datetime

import psycopg
import pytest
from typer.testing import CliRunner

from drainlog.cli import app
from drainlog.importer import Capture, import_captures
from drainlog.load import load_store
from drainlog.schema import AGGREGATE_COLUMNS
from drainlog.store import LocalStore

pytestmark = pytest.mark.skipif(
    not os.environ.get("DRAINLOG_TEST_DB_URL"),
    reason="DRAINLOG_TEST_DB_URL is unset",
)

AGG_HEADER = ",".join(AGGREGATE_COLUMNS)
AGG_ROW = "Alberton,A1,Alberton,PE,Canada,2022,43,2022-10-30,covN2,11.0,0.1,2.0,,11"

TREND_MIN_MAX_HEADER = (
    "Location,measureid,latestTrend,pruid,min,max,"
    "latestLevel,grouping,city,province,country,Viral_Activity_Level"
)
TREND_MIN_MAX_ROW = "Alberton,covN2,up,11,0.10,0.90,low,g,Alberton,PE,Canada,Low"

TREND_T_LOW_HIGH_HEADER = TREND_MIN_MAX_HEADER.replace("min,max", "t_low,t_high") + ",weekStart"
TREND_T_LOW_HIGH_ROW = "Alberton,covN2,up,11,0.100,0.900,low,g,Alberton,PE,Canada,Low,2025-08-10"


def aggregate_csv():
    return f"{AGG_HEADER}\n{AGG_ROW}\n".encode()


def trend_min_max_csv():
    return f"{TREND_MIN_MAX_HEADER}\n{TREND_MIN_MAX_ROW}\n".encode()


def trend_t_low_high_csv():
    return f"{TREND_T_LOW_HIGH_HEADER}\n{TREND_T_LOW_HIGH_ROW}\n".encode()


def save_aggregate(store, captured_at=None):
    captured_at = captured_at or datetime(2024, 8, 23, 22, 17, 34, tzinfo=UTC)
    from drainlog.store import save_snapshot

    return save_snapshot(
        store,
        dataset="wastewater_aggregate",
        url="https://example.test/wastewater_aggregate.csv",
        data=aggregate_csv(),
        captured_at=captured_at,
        status=200,
        headers=[],
        source="test",
    )


def test_loads_valid_aggregate_and_both_trend_interval_variants(test_db_connection, tmp_path):
    store = LocalStore(tmp_path / "store")
    aggregate_result = save_aggregate(store)
    from drainlog.store import save_snapshot

    trend_min = save_snapshot(
        store,
        dataset="wastewater_trend",
        url="https://example.test/wastewater_trend.csv",
        data=trend_min_max_csv(),
        captured_at=datetime(2024, 8, 24, 22, 17, 34, tzinfo=UTC),
        status=200,
        headers=[],
        source="test",
    )
    trend_threshold = save_snapshot(
        store,
        dataset="wastewater_trend",
        url="https://example.test/wastewater_trend.csv",
        data=trend_t_low_high_csv(),
        captured_at=datetime(2024, 8, 25, 22, 17, 34, tzinfo=UTC),
        status=200,
        headers=[],
        source="test",
    )

    summary = load_store(test_db_connection, store)

    assert summary["new_snapshots"] == 3
    assert summary["new_rows"] == 3
    aggregate_row = test_db_connection.execute(
        "SELECT w_avg, populationcoverage FROM raw.aggregate_rows"
    ).fetchone()
    assert aggregate_row == ("11.0", "")

    trend_rows = test_db_connection.execute(
        "SELECT s.columns, r.interval_lower, r.interval_upper, r.weekstart "
        "FROM raw.trend_rows r JOIN raw.snapshots s ON s.id = r.snapshot_id"
    ).fetchall()
    trend_by_lower = {row[1]: row for row in trend_rows}
    assert trend_by_lower["0.10"][2:] == ("0.90", None)
    assert trend_by_lower["0.100"][2:] == ("0.900", "2025-08-10")
    assert trend_by_lower["0.10"][0] == TREND_MIN_MAX_HEADER.split(",")
    assert trend_by_lower["0.100"][0] == TREND_T_LOW_HIGH_HEADER.split(",")

    aggregate_snapshot = test_db_connection.execute(
        "SELECT columns FROM raw.snapshots WHERE dataset = 'wastewater_aggregate'"
    ).fetchone()
    assert aggregate_snapshot[0] == list(AGGREGATE_COLUMNS)
    assert aggregate_result.sha256
    assert trend_min.sha256
    assert trend_threshold.sha256


def test_malformed_snapshot_is_rejected_without_rows(test_db_connection, tmp_path):
    store = LocalStore(tmp_path / "store")
    from drainlog.store import save_snapshot

    save_snapshot(
        store,
        dataset="wastewater_aggregate",
        url="https://example.test/wastewater_aggregate.csv",
        data=b"<html>error</html>",
        captured_at=datetime(2024, 8, 23, 22, 17, 34, tzinfo=UTC),
        status=200,
        headers=[],
        source="test",
    )

    summary = load_store(test_db_connection, store)

    snapshot = test_db_connection.execute(
        "SELECT status, reject_reason, row_count FROM raw.snapshots"
    ).fetchone()
    assert snapshot == ("rejected", "unknown_header", 0)
    assert test_db_connection.execute("SELECT count(*) FROM raw.aggregate_rows").fetchone()[0] == 0
    assert test_db_connection.execute("SELECT count(*) FROM raw.trend_rows").fetchone()[0] == 0
    assert summary["rejected_by_reason"] == {"unknown_header": 1}


def test_rerun_load_store_is_idempotent(test_db_connection, tmp_path):
    store = LocalStore(tmp_path / "store")
    save_aggregate(store)

    first = load_store(test_db_connection, store)
    before = (
        test_db_connection.execute("SELECT count(*) FROM raw.snapshots").fetchone()[0],
        test_db_connection.execute("SELECT count(*) FROM raw.captures").fetchone()[0],
        test_db_connection.execute("SELECT count(*) FROM raw.aggregate_rows").fetchone()[0],
        test_db_connection.execute("SELECT count(*) FROM raw.trend_rows").fetchone()[0],
    )
    second = load_store(test_db_connection, store)
    after = (
        test_db_connection.execute("SELECT count(*) FROM raw.snapshots").fetchone()[0],
        test_db_connection.execute("SELECT count(*) FROM raw.captures").fetchone()[0],
        test_db_connection.execute("SELECT count(*) FROM raw.aggregate_rows").fetchone()[0],
        test_db_connection.execute("SELECT count(*) FROM raw.trend_rows").fetchone()[0],
    )

    assert first["new_snapshots"] == 1
    assert after == before
    assert second["new_snapshots"] == 0
    assert second["new_rows"] == 0
    assert second["new_captures"] == 0


def test_same_content_at_two_times_and_later_observation(test_db_connection, tmp_path):
    store = LocalStore(tmp_path / "store")
    source = tmp_path / "aggregate.csv"
    source.write_bytes(aggregate_csv())
    captures = [
        Capture(
            source,
            "wastewater_aggregate",
            "wayback",
            datetime(2024, 8, 23, 22, 17, 34, tzinfo=UTC),
        ),
        Capture(
            source,
            "wastewater_aggregate",
            "wayback",
            datetime(2024, 8, 24, 22, 17, 34, tzinfo=UTC),
        ),
    ]
    import_captures(store, captures)

    load_store(test_db_connection, store)

    assert test_db_connection.execute("SELECT count(*) FROM raw.snapshots").fetchone()[0] == 1
    assert test_db_connection.execute("SELECT count(*) FROM raw.captures").fetchone()[0] == 2

    import_captures(
        store,
        [
            Capture(
                source,
                "wastewater_aggregate",
                "wayback",
                datetime(2024, 8, 25, 22, 17, 34, tzinfo=UTC),
            )
        ],
    )
    summary = load_store(test_db_connection, store)

    assert test_db_connection.execute("SELECT count(*) FROM raw.snapshots").fetchone()[0] == 1
    assert test_db_connection.execute("SELECT count(*) FROM raw.captures").fetchone()[0] == 3
    assert test_db_connection.execute("SELECT count(*) FROM raw.aggregate_rows").fetchone()[0] == 1
    assert summary["new_snapshots"] == 0
    assert summary["new_rows"] == 0
    assert summary["new_captures"] == 1


def test_load_is_atomic_if_row_copy_fails(test_db_connection, tmp_path, monkeypatch):
    import drainlog.load as load_module

    store = LocalStore(tmp_path / "store")
    save_aggregate(store)
    original_rows = load_module._rows

    def broken_rows(data, dataset):
        rows = iter(original_rows(data, dataset))
        yield next(rows)
        raise RuntimeError("synthetic copy failure")

    monkeypatch.setattr(load_module, "_rows", broken_rows)
    with pytest.raises(RuntimeError, match="synthetic copy failure"):
        load_store(test_db_connection, store)

    assert test_db_connection.execute("SELECT count(*) FROM raw.snapshots").fetchone()[0] == 0
    assert test_db_connection.execute("SELECT count(*) FROM raw.aggregate_rows").fetchone()[0] == 0

    monkeypatch.setattr(load_module, "_rows", original_rows)
    summary = load_store(test_db_connection, store)

    assert summary["new_snapshots"] == 1
    assert test_db_connection.execute("SELECT count(*) FROM raw.snapshots").fetchone()[0] == 1
    assert test_db_connection.execute("SELECT count(*) FROM raw.aggregate_rows").fetchone()[0] == 1


def test_tampered_raw_object_is_rejected_without_insert(test_db_connection, tmp_path):
    store = LocalStore(tmp_path / "store")
    save_aggregate(store)
    manifest_key = store.list("manifests/wastewater_aggregate")[0]
    manifest = json.loads(store.get(manifest_key))
    (store.root / manifest["raw_key"]).write_bytes(b"tampered")

    with pytest.raises(ValueError, match="does not match its manifest hash"):
        load_store(test_db_connection, store)

    assert test_db_connection.execute("SELECT count(*) FROM raw.snapshots").fetchone()[0] == 0
    assert test_db_connection.execute("SELECT count(*) FROM raw.aggregate_rows").fetchone()[0] == 0
    assert test_db_connection.execute("SELECT count(*) FROM raw.trend_rows").fetchone()[0] == 0


def test_cli_import_wayback_then_load(test_db_connection, tmp_path):
    root = tmp_path / "wayback"
    aggregate = root / "aggregate"
    trend = root / "trend"
    aggregate.mkdir(parents=True)
    trend.mkdir(parents=True)
    (aggregate / "20240823221734.csv").write_bytes(aggregate_csv())
    (trend / "20240823221800.csv").write_bytes(
        f"{TREND_MIN_MAX_HEADER}\n{TREND_MIN_MAX_ROW}\n".encode()
    )
    store = tmp_path / "store"
    runner = CliRunner()

    imported = runner.invoke(
        app,
        ["import-wayback", str(root), "--store", str(store)],
    )
    assert imported.exit_code == 0, imported.stdout
    assert json.loads(imported.stdout)["new_captures"] == 2

    db_url = psycopg.conninfo.make_conninfo(
        os.environ["DRAINLOG_TEST_DB_URL"],
        dbname=test_db_connection.info.dbname,
    )
    loaded = runner.invoke(app, ["load", "--store", str(store), "--db", db_url])

    assert loaded.exit_code == 0, loaded.stdout
    summary = json.loads(loaded.stdout)
    assert summary["new_snapshots"] == 2
    assert summary["new_rows"] == 2
