import hashlib
import json
from datetime import UTC, datetime

import pytest

from drainlog.schema import AGGREGATE_COLUMNS, fingerprint
from drainlog.store import (
    LocalStore,
    manifest_key,
    raw_key,
    save_snapshot,
)

AGG_HEADER = ",".join(AGGREGATE_COLUMNS)
AGG_ROW = "Alberton,A1,Alberton,PE,Canada,2022,43,2022-10-30,covN2,1.5,0.1,2.0,50,11"


def aggregate_csv(weekstart="2022-10-30"):
    row = AGG_ROW.replace("2022-10-30", weekstart)
    return f"{AGG_HEADER}\n{row}\n".encode()


def trend_csv():
    header = (
        "Location,measureid,latestTrend,pruid,min,max,"
        "latestLevel,grouping,city,province,country,Viral_Activity_Level"
    )
    row = "Alberton,covN2,up,11,0.1,0.9,low,g,Alberton,PE,Canada,Low"
    return f"{header}\n{row}\n".encode()


def test_put_new_is_content_immutable(tmp_path):
    store = LocalStore(tmp_path)

    assert store.put_new("objects/sample.bin", b"first") is True
    assert store.put_new("objects/sample.bin", b"different") is False
    assert store.get("objects/sample.bin") == b"first"


@pytest.mark.parametrize("key", ["../x", "/absolute/x"])
def test_local_store_rejects_keys_escaping_root(tmp_path, key):
    store = LocalStore(tmp_path)

    with pytest.raises(ValueError):
        store.put_new(key, b"x")


def test_save_snapshot_is_idempotent_and_uses_first_capture(tmp_path):
    store = LocalStore(tmp_path)
    data = aggregate_csv()
    first_capture = datetime(2026, 12, 1, 10, 30, 0, tzinfo=UTC)
    second_capture = datetime(2026, 12, 2, 11, 45, 0, tzinfo=UTC)
    headers = [["etag", 'W/"v1"'], ["last-modified", "Tue, 01 Dec 2026 12:00:00 GMT"]]

    first = save_snapshot(
        store,
        dataset="wastewater_aggregate",
        url="https://example.test/wastewater_aggregate.csv",
        data=data,
        captured_at=first_capture,
        status=200,
        headers=headers,
    )
    second = save_snapshot(
        store,
        dataset="wastewater_aggregate",
        url="https://example.test/wastewater_aggregate.csv",
        data=data,
        captured_at=second_capture,
        status=200,
        headers=headers,
    )

    assert first.new_content is True
    assert second.new_content is False
    assert second.raw_key == first.raw_key
    sha = first.sha256
    expected_raw = raw_key("wastewater_aggregate", first_capture, sha)
    assert first.raw_key == expected_raw
    assert store.list("raw/wastewater_aggregate") == [expected_raw]
    manifest_key_found = manifest_key("wastewater_aggregate", sha)
    assert store.list("manifests/wastewater_aggregate") == [manifest_key_found]

    manifest = json.loads(store.get(manifest_key_found))
    assert manifest["sha256"] == sha
    assert manifest["byte_size"] == len(data)
    assert manifest["captured_at"] == "2026-12-01T10:30:00Z"
    assert manifest["http_status"] == 200
    assert manifest["response_headers"] == headers
    assert manifest["schema_fingerprint"] == fingerprint(AGGREGATE_COLUMNS)
    assert manifest["raw_key"] == expected_raw


def test_save_snapshot_stores_changed_bytes_as_second_content(tmp_path):
    store = LocalStore(tmp_path)
    first_data = aggregate_csv("2022-10-30")
    second_data = aggregate_csv("2022-11-06")
    captured = datetime(2026, 12, 1, 10, 30, tzinfo=UTC)

    first = save_snapshot(
        store,
        dataset="wastewater_aggregate",
        url="https://example.test/aggregate.csv",
        data=first_data,
        captured_at=captured,
        status=200,
        headers=[],
    )
    second = save_snapshot(
        store,
        dataset="wastewater_aggregate",
        url="https://example.test/aggregate.csv",
        data=second_data,
        captured_at=captured,
        status=200,
        headers=[],
    )

    assert first.new_content is True
    assert second.new_content is True
    assert len(store.list("raw/wastewater_aggregate")) == 2
    assert len(store.list("manifests/wastewater_aggregate")) == 2


def test_save_snapshot_keeps_invalid_body_raw_and_rejected(tmp_path):
    store = LocalStore(tmp_path)
    captured = datetime(2026, 12, 1, 10, 30, tzinfo=UTC)
    data = b"<html>error</html>"

    result = save_snapshot(
        store,
        dataset="wastewater_aggregate",
        url="https://example.test/aggregate.csv",
        data=data,
        captured_at=captured,
        status=200,
        headers=[],
    )

    assert result.rejected is True
    assert result.reject_reason == "unknown_header"
    assert result.raw_key is not None
    assert len(store.list("raw/wastewater_aggregate")) == 1
    manifest = json.loads(store.get(manifest_key("wastewater_aggregate", result.sha256)))
    assert manifest["rejected"] is True
    assert manifest["reject_reason"] == "unknown_header"
    assert manifest["schema_fingerprint"] is None


def test_save_snapshot_repairs_missing_manifest_without_duplicate_raw(tmp_path):
    store = LocalStore(tmp_path)
    data = trend_csv()
    sha = hashlib.sha256(data).hexdigest()
    captured = datetime(2026, 12, 1, 10, 30, tzinfo=UTC)
    existing_raw = raw_key("wastewater_trend", captured, sha)
    assert store.put_new(existing_raw, data) is True

    result = save_snapshot(
        store,
        dataset="wastewater_trend",
        url="https://example.test/trend.csv",
        data=data,
        captured_at=datetime(2026, 12, 2, 11, 45, tzinfo=UTC),
        status=200,
        headers=[],
    )

    assert result.new_content is True
    assert result.raw_key == existing_raw
    assert len(store.list("raw/wastewater_trend")) == 1
    assert store.get(existing_raw) == data
    assert len(store.list("manifests/wastewater_trend")) == 1
    manifest = json.loads(store.get(manifest_key("wastewater_trend", sha)))
    assert manifest["raw_key"] == existing_raw


def test_list_read_and_append_lines(tmp_path):
    store = LocalStore(tmp_path)

    assert store.list("missing") == []
    assert store.read_lines("missing/file.jsonl") == []
    store.append_line("fetch-log.jsonl", '{"n":1}')
    store.append_line("fetch-log.jsonl", '{"n":2}')

    assert store.read_lines("fetch-log.jsonl") == ['{"n":1}', '{"n":2}']
