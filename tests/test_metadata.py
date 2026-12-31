import json
import tempfile
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from typer.testing import CliRunner

import drainlog.fetch
from drainlog.cli import app
from drainlog.fetch import DATASET_URLS
from drainlog.metadata import LogError, check_fresh, fetch_metadata, succeeded
from drainlog.schema import AGGREGATE, TREND
from test_fetch import aggregate_csv, trend_csv

NOW = datetime(2027, 1, 5, 12, 0, tzinfo=UTC)
HEADERS = {
    "ETag": 'W/"v1"',
    "Last-Modified": "Tue, 05 Jan 2027 10:00:00 GMT",
    "Content-Type": "text/csv",
    "Set-Cookie": "session=not-for-publication",
    "X-Server": "internal-name",
}
PUBLISHED_FIELDS = {
    "time_utc",
    "dataset",
    "url",
    "status",
    "sha256",
    "byte_size",
    "new_content",
    "rejected",
    "reject_reason",
    "error",
    "etag",
    "last_modified",
    "content_length",
    "content_type",
}
runner = CliRunner()


def good(request):
    body = aggregate_csv() if "aggregate" in request.url.path else trend_csv()
    return httpx.Response(200, content=body, headers=HEADERS)


def changed(request):
    return httpx.Response(200, content=good(request).content.replace(b"1.5", b"1.6"))


def timeout(request):
    raise httpx.ReadTimeout("timed out", request=request)


def not_csv(request):
    return httpx.Response(200, content=b"<html>maintenance</html>")


def empty(request):
    return httpx.Response(200, content=b"")


def server_error(request):
    return httpx.Response(503, content=b"busy")


def garbled(request):
    # The HTTP library quotes the bytes it could not read.
    raise httpx.RemoteProtocolError("illegal status line: b'Alberton,1.5'", request=request)


def client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def run(handler, log, now=NOW):
    with client(handler) as http:
        return fetch_metadata(http, log, now=lambda: now)


def lines(log):
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


def test_logs_one_line_per_file_with_the_published_fields_only(tmp_path):
    log = tmp_path / "metadata" / "fetch-log.jsonl"
    entries = run(good, log)

    assert lines(log) == entries
    assert [e["dataset"] for e in entries] == [AGGREGATE, TREND]
    for entry in entries:
        assert set(entry) == PUBLISHED_FIELDS
        assert entry["new_content"] is True
        assert entry["etag"] == 'W/"v1"'
        assert entry["content_type"] == "text/csv"
        assert int(entry["content_length"]) == entry["byte_size"]
    text = log.read_text(encoding="utf-8")
    assert "not-for-publication" not in text
    assert "internal-name" not in text
    assert "Alberton" not in text  # nothing from inside the files


@pytest.mark.parametrize(
    ("handler", "published"),
    [(garbled, "RemoteProtocolError"), (server_error, "unexpected HTTP status 503")],
)
def test_the_error_names_the_failure_without_quoting_the_server(tmp_path, handler, published):
    log = tmp_path / "log.jsonl"
    entries = run(handler, log)
    assert {e["error"] for e in entries} == {published}
    assert "Alberton" not in log.read_text(encoding="utf-8")


def test_the_files_are_discarded(tmp_path, monkeypatch):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    log = tmp_path / "out" / "log.jsonl"
    run(good, log)
    assert list(scratch.iterdir()) == []
    assert [p.name for p in log.parent.iterdir()] == ["log.jsonl"]


def test_requests_are_never_conditional(tmp_path):
    seen = []

    def handler(request):
        seen.append("if-none-match" in request.headers or "if-modified-since" in request.headers)
        return good(request)

    log = tmp_path / "log.jsonl"
    run(handler, log)
    run(handler, log)
    assert seen == [False] * 4


def test_new_content_follows_the_bytes(tmp_path):
    log = tmp_path / "log.jsonl"
    run(good, log)
    assert [e["new_content"] for e in run(good, log)] == [False, False]
    # Only the aggregate file contains 1.5, so only that one changes.
    assert [e["new_content"] for e in run(changed, log)] == [True, False]
    assert [e["new_content"] for e in run(good, log)] == [True, False]


@pytest.mark.parametrize("failure", [timeout, not_csv, empty, server_error])
def test_a_failure_is_logged_and_does_not_make_the_next_file_look_new(tmp_path, failure):
    log = tmp_path / "log.jsonl"
    run(good, log)
    failed = run(failure, log)
    assert len(lines(log)) == 4
    assert not any(succeeded(e) or e["new_content"] for e in failed)
    assert all(e["rejected"] or e["error"] for e in failed)
    assert [e["new_content"] for e in run(good, log)] == [False, False]


def test_a_damaged_log_stops_before_any_request(tmp_path):
    log = tmp_path / "log.jsonl"
    log.write_text('{"dataset": "x"}\n<<<<<<< HEAD\n', encoding="utf-8")

    def handler(request):
        raise AssertionError("no request expected")

    with pytest.raises(LogError, match="line 2"):
        run(handler, log)


def test_check_fresh_boundary(tmp_path):
    log = tmp_path / "log.jsonl"
    run(good, log)
    limit = timedelta(hours=60)
    assert all(r["fresh"] for r in check_fresh(log, limit, NOW + limit))
    late = check_fresh(log, limit, NOW + limit + timedelta(seconds=1))
    assert not any(r["fresh"] for r in late)
    assert [r["dataset"] for r in late] == list(DATASET_URLS)


def test_recent_failures_do_not_count_as_fresh(tmp_path):
    log = tmp_path / "log.jsonl"
    run(good, log)
    for hours in (12, 24, 36, 48, 60, 72):
        run(timeout, log, NOW + timedelta(hours=hours))
    results = check_fresh(log, timedelta(hours=60), NOW + timedelta(hours=73))
    assert [r["fresh"] for r in results] == [False, False]
    assert {r["age_hours"] for r in results} == {73.0}


def test_one_stale_dataset_is_reported(tmp_path):
    log = tmp_path / "log.jsonl"
    run(good, log)

    def only_aggregate(request):
        return good(request) if "aggregate" in request.url.path else timeout(request)

    later = NOW + timedelta(hours=72)
    run(only_aggregate, log, later)
    assert [r["fresh"] for r in check_fresh(log, timedelta(hours=60), later)] == [True, False]


def test_check_fresh_reads_a_store_log_with_unchanged_answers(tmp_path):
    log = tmp_path / "fetch-log.jsonl"
    log.write_text(
        "".join(
            json.dumps(
                {
                    "dataset": dataset,
                    "time_utc": "2027-01-05T12:00:00Z",
                    "status": 304,
                    "sha256": "0" * 64,
                    "rejected": False,
                    "error": None,
                }
            )
            + "\n"
            for dataset in DATASET_URLS
        ),
        encoding="utf-8",
    )
    assert all(r["fresh"] for r in check_fresh(log, timedelta(hours=1), NOW))


@pytest.mark.parametrize(
    ("handler", "code"), [(good, 0), (timeout, 1), (not_csv, 1), (server_error, 1)]
)
def test_fetch_metadata_command_exit_code(tmp_path, monkeypatch, handler, code):
    monkeypatch.setattr(drainlog.fetch, "make_client", lambda: client(handler))
    log = tmp_path / "log.jsonl"
    result = runner.invoke(app, ["fetch-metadata", "--log", str(log)])
    assert result.exit_code == code
    assert len(lines(log)) == 2


def test_check_fresh_command_exit_codes(tmp_path):
    log = tmp_path / "log.jsonl"
    command = ["check-fresh", "--log", str(log), "--max-age-hours", "60"]
    assert runner.invoke(app, command).exit_code == 2  # no such file

    log.write_text("", encoding="utf-8")
    assert runner.invoke(app, command).exit_code == 1  # nothing captured yet

    log.unlink()
    run(good, log, datetime.now(UTC) - timedelta(hours=61))
    assert runner.invoke(app, command).exit_code == 1
    run(good, log, datetime.now(UTC))
    assert runner.invoke(app, command).exit_code == 0
