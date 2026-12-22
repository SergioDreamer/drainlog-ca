# Tests for the drainlog importer module.

import gzip
import json
from datetime import UTC, datetime

import pytest

from drainlog.importer import Capture, import_captures, index_captures, wayback_captures
from drainlog.schema import AGGREGATE_COLUMNS
from drainlog.store import LocalStore

AGG_HEADER = ",".join(AGGREGATE_COLUMNS)
AGG_ROW = "Alberton,A1,Alberton,PE,Canada,2022,43,2022-10-30,covN2,11.0,0.1,2.0,,11"

TREND_HEADER = (
    "Location,measureid,latestTrend,pruid,min,max,"
    "latestLevel,grouping,city,province,country,Viral_Activity_Level"
)
TREND_ROW = "Alberton,covN2,up,11,0.1,0.9,low,g,Alberton,PE,Canada,Low"


def aggregate_csv():
    return f"{AGG_HEADER}\n{AGG_ROW}\n".encode()


def trend_csv():
    return f"{TREND_HEADER}\n{TREND_ROW}\n".encode()


def test_wayback_captures_names_dataset_source_and_utc(tmp_path):
    root = tmp_path / "wayback"
    aggregate = root / "aggregate"
    trend = root / "trend"
    aggregate.mkdir(parents=True)
    trend.mkdir(parents=True)
    (aggregate / "20240823221734.csv").write_bytes(aggregate_csv())
    (trend / "20240823221800.csv").write_bytes(trend_csv())
    (aggregate / "ignored.txt").write_text("ignored")

    captures = wayback_captures(root)

    assert [capture.dataset for capture in captures] == [
        "wastewater_aggregate",
        "wastewater_trend",
    ]
    assert all(capture.source == "wayback" for capture in captures)
    assert captures[0].captured_at == datetime(2024, 8, 23, 22, 17, 34, tzinfo=UTC)
    assert captures[1].captured_at == datetime(2024, 8, 23, 22, 18, 0, tzinfo=UTC)


def test_wayback_captures_rejects_bad_name_or_empty_root(tmp_path):
    root = tmp_path / "wayback"
    bad = root / "aggregate"
    bad.mkdir(parents=True)
    (bad / "not-a-timestamp.csv").write_bytes(aggregate_csv())

    with pytest.raises(ValueError, match="unexpected Wayback file name"):
        wayback_captures(root)

    for path in bad.iterdir():
        path.unlink()
    with pytest.raises(ValueError, match="no Wayback captures"):
        wayback_captures(root)


def test_index_captures_parses_json_lines(tmp_path):
    base = tmp_path / "files"
    base.mkdir()
    (base / "aggregate.csv").write_bytes(aggregate_csv())
    index = tmp_path / "index.jsonl"
    index.write_text(
        json.dumps(
            {
                "path": "aggregate.csv",
                "dataset": "wastewater_aggregate",
                "source": "index",
                "captured_at": "2024-08-23T22:17:34+00:00",
                "note": "synthetic",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    captures = index_captures(index, base)

    assert len(captures) == 1
    assert captures[0].dataset == "wastewater_aggregate"
    assert captures[0].captured_at == datetime(2024, 8, 23, 22, 17, 34, tzinfo=UTC)


@pytest.mark.parametrize(
    ("item", "message"),
    [
        (
            {
                "path": "aggregate.csv",
                "dataset": "unknown",
                "source": "index",
                "captured_at": "2024-08-23T22:17:34+00:00",
            },
            "unknown dataset",
        ),
        (
            {
                "path": "aggregate.csv",
                "dataset": "wastewater_aggregate",
                "source": "index",
                "captured_at": "2024-08-23T22:17:34",
            },
            "captured_at needs a time zone",
        ),
    ],
)
def test_index_captures_rejects_invalid_entries(tmp_path, item, message):
    base = tmp_path / "files"
    base.mkdir()
    index = tmp_path / "index.jsonl"
    index.write_text(json.dumps(item) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match=message):
        index_captures(index, base)


def test_import_captures_deduplicates_content_and_keeps_rejections(tmp_path):
    store = LocalStore(tmp_path / "store")
    gzip_path = tmp_path / "aggregate.csv.gz"
    plain_path = tmp_path / "aggregate.csv"
    malformed_path = tmp_path / "trend.csv"
    gzip_path.write_bytes(gzip.compress(aggregate_csv()))
    plain_path.write_bytes(aggregate_csv())
    malformed_path.write_bytes(b"<html>error</html>")
    source_before = {
        gzip_path: gzip_path.read_bytes(),
        plain_path: plain_path.read_bytes(),
        malformed_path: malformed_path.read_bytes(),
    }

    captures = [
        Capture(
            gzip_path,
            "wastewater_aggregate",
            "wayback",
            datetime(2024, 8, 23, 22, 17, 34, tzinfo=UTC),
        ),
        Capture(
            plain_path,
            "wastewater_aggregate",
            "wayback",
            datetime(2024, 8, 24, 22, 17, 34, tzinfo=UTC),
        ),
        Capture(
            malformed_path,
            "wastewater_trend",
            "wayback",
            datetime(2024, 8, 25, 22, 17, 34, tzinfo=UTC),
        ),
    ]

    result = import_captures(store, captures)

    assert result["new_captures"] == 3
    assert result["new_content"] == 2
    assert result["rejected"] == 1
    assert len(store.list("raw/wastewater_aggregate")) == 1
    aggregate_raw = store.list("raw/wastewater_aggregate")[0]
    assert store.get(aggregate_raw) == aggregate_csv()

    lines = [json.loads(line) for line in store.read_lines("fetch-log.jsonl")]
    assert len(lines) == 3
    assert sum(line["dataset"] == "wastewater_aggregate" for line in lines) == 2
    rejected = next(line for line in lines if line["dataset"] == "wastewater_trend")
    assert rejected["rejected"] is True
    assert rejected["reject_reason"] == "unknown_header"

    manifest_keys = store.list("manifests/")
    manifests = [json.loads(store.get(key)) for key in manifest_keys]
    malformed = next(item for item in manifests if item["dataset"] == "wastewater_trend")
    assert malformed["rejected"] is True
    assert malformed["reject_reason"] == "unknown_header"

    before = {path: store.get(path) for path in store.list("")}
    rerun = import_captures(store, captures)

    assert rerun["new_captures"] == 0
    after = {path: store.get(path) for path in store.list("")}
    assert after == before
    assert {path: path.read_bytes() for path in source_before} == source_before
