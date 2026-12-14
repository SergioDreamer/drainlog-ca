import json
from datetime import UTC, datetime

import httpx

from drainlog.fetch import DATASET_URLS, fetch_all, fetch_dataset
from drainlog.schema import AGGREGATE_COLUMNS
from drainlog.store import LocalStore

AGG_HEADER = ",".join(AGGREGATE_COLUMNS)
AGG_ROW = "Alberton,A1,Alberton,PE,Canada,2022,43,2022-10-30,covN2,1.5,0.1,2.0,50,11"


def aggregate_csv():
    return f"{AGG_HEADER}\n{AGG_ROW}\n".encode()


def trend_csv():
    header = (
        "Location,measureid,latestTrend,pruid,min,max,"
        "latestLevel,grouping,city,province,country,Viral_Activity_Level"
    )
    row = "Alberton,covN2,up,11,0.1,0.9,low,g,Alberton,PE,Canada,Low"
    return f"{header}\n{row}\n".encode()


def fixed_now():
    return datetime(2026, 12, 1, 10, 30, 0, tzinfo=UTC)


def log_lines(store):
    return [json.loads(line) for line in store.read_lines("fetch-log.jsonl")]


def file_snapshot(store):
    return store.list("raw") + store.list("manifests")


def test_first_200_stores_snapshot_and_logs_validators(tmp_path):
    store = LocalStore(tmp_path)
    seen_headers = {}

    def handler(request):
        seen_headers.update(
            {
                "user_agent": request.headers.get("user-agent"),
                "if_none_match": request.headers.get("if-none-match"),
                "if_modified_since": request.headers.get("if-modified-since"),
            }
        )
        return httpx.Response(
            200,
            content=aggregate_csv(),
            headers={
                "etag": 'W/"agg-v1"',
                "last-modified": "Tue, 01 Dec 2026 12:00:00 GMT",
            },
        )

    client = httpx.Client(
        transport=httpx.MockTransport(handler),
        follow_redirects=False,
        headers={"User-Agent": "drainlog-ca/test (+https://github.com/SergioDreamer/drainlog-ca)"},
    )
    with client:
        entry = fetch_dataset(
            client,
            store,
            "wastewater_aggregate",
            DATASET_URLS["wastewater_aggregate"],
            now=fixed_now,
        )

    assert seen_headers["if_none_match"] is None
    assert seen_headers["if_modified_since"] is None
    assert seen_headers["user_agent"].startswith("drainlog-ca/")
    assert "github.com/SergioDreamer/drainlog-ca" in seen_headers["user_agent"]
    assert entry["status"] == 200
    assert entry["new_content"] is True
    assert entry["etag"] == 'W/"agg-v1"'
    assert entry["last_modified"] == "Tue, 01 Dec 2026 12:00:00 GMT"
    assert len(store.list("raw/wastewater_aggregate")) == 1
    assert len(store.list("manifests/wastewater_aggregate")) == 1
    lines = log_lines(store)
    assert len(lines) == 1
    assert lines[0]["dataset"] == "wastewater_aggregate"
    assert lines[0]["status"] == 200
    assert lines[0]["sha256"] == entry["sha256"]
    assert lines[0]["new_content"] is True
    assert lines[0]["etag"] == 'W/"agg-v1"'
    assert lines[0]["last_modified"] == "Tue, 01 Dec 2026 12:00:00 GMT"


def test_second_run_sends_validators_and_accepts_304(tmp_path):
    store = LocalStore(tmp_path)
    requests = []

    def handler(request):
        requests.append(
            {
                "if_none_match": request.headers.get("if-none-match"),
                "if_modified_since": request.headers.get("if-modified-since"),
            }
        )
        if len(requests) == 1:
            return httpx.Response(
                200,
                content=aggregate_csv(),
                headers={
                    "etag": 'W/"agg-v1"',
                    "last-modified": "Tue, 01 Dec 2026 12:00:00 GMT",
                },
            )
        return httpx.Response(304)

    client = httpx.Client(
        transport=httpx.MockTransport(handler),
        follow_redirects=False,
        headers={"User-Agent": "drainlog-ca/test (+https://github.com/SergioDreamer/drainlog-ca)"},
    )
    with client:
        first = fetch_dataset(
            client,
            store,
            "wastewater_aggregate",
            DATASET_URLS["wastewater_aggregate"],
            now=fixed_now,
        )
        before = file_snapshot(store)
        second = fetch_dataset(
            client,
            store,
            "wastewater_aggregate",
            DATASET_URLS["wastewater_aggregate"],
            now=fixed_now,
        )

    assert requests[0]["if_none_match"] is None
    assert requests[0]["if_modified_since"] is None
    assert requests[1]["if_none_match"] == 'W/"agg-v1"'
    assert requests[1]["if_modified_since"] == "Tue, 01 Dec 2026 12:00:00 GMT"
    assert second["status"] == 304
    assert second["new_content"] is False
    assert second["sha256"] == first["sha256"]
    assert file_snapshot(store) == before
    lines = log_lines(store)
    assert len(lines) == 2
    assert lines[1]["status"] == 304
    assert lines[1]["new_content"] is False
    assert lines[1]["sha256"] == first["sha256"]


def test_identical_200_ignoring_validators_is_still_idempotent(tmp_path):
    store = LocalStore(tmp_path)
    call_count = 0

    def handler(request):
        nonlocal call_count
        call_count += 1
        return httpx.Response(
            200,
            content=aggregate_csv(),
            headers={
                "etag": 'W/"agg-v1"',
                "last-modified": "Tue, 01 Dec 2026 12:00:00 GMT",
            },
        )

    client = httpx.Client(
        transport=httpx.MockTransport(handler),
        follow_redirects=False,
        headers={"User-Agent": "drainlog-ca/test (+https://github.com/SergioDreamer/drainlog-ca)"},
    )
    with client:
        first = fetch_dataset(
            client,
            store,
            "wastewater_aggregate",
            DATASET_URLS["wastewater_aggregate"],
            now=fixed_now,
        )
        before = file_snapshot(store)
        second = fetch_dataset(
            client,
            store,
            "wastewater_aggregate",
            DATASET_URLS["wastewater_aggregate"],
            now=fixed_now,
        )

    assert call_count == 2
    assert second["status"] == 200
    assert second["new_content"] is False
    assert second["sha256"] == first["sha256"]
    assert file_snapshot(store) == before
    assert len(store.list("raw/wastewater_aggregate")) == 1
    assert len(store.list("manifests/wastewater_aggregate")) == 1
    assert len(log_lines(store)) == 2


def test_http_500_and_connect_error_are_logged_without_raw_files(tmp_path):
    store = LocalStore(tmp_path)
    call_count = 0

    def handler(request):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return httpx.Response(500, content=b"server error")
        raise httpx.ConnectError("connection refused", request=request)

    client = httpx.Client(
        transport=httpx.MockTransport(handler),
        follow_redirects=False,
        headers={"User-Agent": "drainlog-ca/test (+https://github.com/SergioDreamer/drainlog-ca)"},
    )
    with client:
        first = fetch_dataset(
            client,
            store,
            "wastewater_aggregate",
            DATASET_URLS["wastewater_aggregate"],
            now=fixed_now,
        )
        second = fetch_dataset(
            client,
            store,
            "wastewater_aggregate",
            DATASET_URLS["wastewater_aggregate"],
            now=fixed_now,
        )

    assert first["status"] == 500
    assert first["error"] is not None
    assert second["status"] is None
    assert second["error"] is not None
    assert len(store.list("raw")) == 0
    assert len(store.list("manifests")) == 0
    lines = log_lines(store)
    assert len(lines) == 2
    assert lines[0]["status"] == 500
    assert lines[0]["error"]
    assert lines[1]["status"] is None
    assert lines[1]["error"]


def test_invalid_200_body_is_logged_and_stored_raw(tmp_path):
    store = LocalStore(tmp_path)

    def handler(request):
        return httpx.Response(200, content=b"<html>error</html>")

    client = httpx.Client(
        transport=httpx.MockTransport(handler),
        follow_redirects=False,
        headers={"User-Agent": "drainlog-ca/test (+https://github.com/SergioDreamer/drainlog-ca)"},
    )
    with client:
        entry = fetch_dataset(
            client,
            store,
            "wastewater_trend",
            DATASET_URLS["wastewater_trend"],
            now=fixed_now,
        )

    assert entry["rejected"] is True
    assert entry["reject_reason"] == "unknown_header"
    assert len(store.list("raw/wastewater_trend")) == 1
    assert len(store.list("manifests/wastewater_trend")) == 1
    line = log_lines(store)[0]
    assert line["rejected"] is True
    assert line["reject_reason"] == "unknown_header"


def test_fetch_all_requests_aggregate_then_trend_with_separate_logs(tmp_path):
    store = LocalStore(tmp_path)
    requested_paths = []

    def handler(request):
        requested_paths.append(request.url.path)
        if request.url.path.endswith("wastewater_aggregate.csv"):
            return httpx.Response(200, content=aggregate_csv())
        return httpx.Response(200, content=trend_csv())

    client = httpx.Client(
        transport=httpx.MockTransport(handler),
        follow_redirects=False,
        headers={"User-Agent": "drainlog-ca/test (+https://github.com/SergioDreamer/drainlog-ca)"},
    )
    with client:
        entries = fetch_all(client, store, now=fixed_now)

    assert requested_paths == [
        "/src/data/wastewater/wastewater_aggregate.csv",
        "/src/data/wastewater/wastewater_trend.csv",
    ]
    assert [entry["dataset"] for entry in entries] == [
        "wastewater_aggregate",
        "wastewater_trend",
    ]
    lines = log_lines(store)
    assert [line["dataset"] for line in lines] == [
        "wastewater_aggregate",
        "wastewater_trend",
    ]
    assert [line["status"] for line in lines] == [200, 200]
