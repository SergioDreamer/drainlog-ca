"""Sequential, polite downloads of the two PHAC CSVs with conditional requests."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime

import httpx

from drainlog import __version__
from drainlog.schema import AGGREGATE, TREND
from drainlog.store import FETCH_LOG_KEY, ObjectStore, append_fetch_log, iso_utc, save_snapshot

BASE_URL = "https://health-infobase.canada.ca/src/data/wastewater/"
DATASET_URLS = {
    AGGREGATE: f"{BASE_URL}wastewater_aggregate.csv",
    TREND: f"{BASE_URL}wastewater_trend.csv",
}
USER_AGENT = f"drainlog-ca/{__version__} (+https://github.com/SergioDreamer/drainlog-ca)"
TIMEOUT_SECONDS = 60.0


def make_client() -> httpx.Client:
    # Redirects are not followed: a redirect is logged as an outcome, not silently chased.
    return httpx.Client(
        headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT_SECONDS, follow_redirects=False
    )


def _last_validators(store: ObjectStore, dataset: str) -> dict[str, str]:
    """Validators and hash from the most recent successful (200/304) log line for the dataset."""
    for line in reversed(store.read_lines(FETCH_LOG_KEY)):
        entry = json.loads(line)
        if entry.get("dataset") == dataset and entry.get("status") in (200, 304):
            return {
                k: entry[k] for k in ("etag", "last_modified", "sha256") if entry.get(k) is not None
            }
    return {}


def fetch_dataset(
    client: httpx.Client,
    store: ObjectStore,
    dataset: str,
    url: str,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> dict:
    """Fetch one dataset, store new content, append one fetch-log line, return that entry."""
    previous = _last_validators(store, dataset)
    request_headers = {}
    if "etag" in previous:
        request_headers["If-None-Match"] = previous["etag"]
    if "last_modified" in previous:
        request_headers["If-Modified-Since"] = previous["last_modified"]

    captured_at = now()
    entry: dict = {
        "time_utc": iso_utc(captured_at),
        "dataset": dataset,
        "url": url,
        "conditional": bool(request_headers),
        "status": None,
        "sha256": None,
        "byte_size": None,
        "new_content": False,
        "rejected": False,
        "reject_reason": None,
        "etag": None,
        "last_modified": None,
        "response_headers": None,
        "error": None,
    }
    try:
        response = client.get(url, headers=request_headers)
    except httpx.HTTPError as exc:
        entry["error"] = f"{type(exc).__name__}: {exc}"
        append_fetch_log(store, entry)
        return entry

    headers = [[k, v] for k, v in response.headers.items()]
    entry.update(
        status=response.status_code,
        response_headers=headers,
        etag=response.headers.get("etag"),
        last_modified=response.headers.get("last-modified"),
    )
    if response.status_code == 304:
        entry["sha256"] = previous.get("sha256")
        entry["etag"] = entry["etag"] or previous.get("etag")
        entry["last_modified"] = entry["last_modified"] or previous.get("last_modified")
    elif response.status_code == 200:
        result = save_snapshot(
            store,
            dataset=dataset,
            url=url,
            data=response.content,
            captured_at=captured_at,
            status=response.status_code,
            headers=headers,
        )
        entry.update(
            sha256=result.sha256,
            byte_size=result.byte_size,
            new_content=result.new_content,
            rejected=result.rejected,
            reject_reason=result.reject_reason,
        )
    else:
        entry["error"] = f"unexpected HTTP status {response.status_code}"
    append_fetch_log(store, entry)
    return entry


def fetch_all(
    client: httpx.Client,
    store: ObjectStore,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> list[dict]:
    """Fetch both datasets one after the other (aggregate, then trend)."""
    return [fetch_dataset(client, store, ds, url, now) for ds, url in DATASET_URLS.items()]
