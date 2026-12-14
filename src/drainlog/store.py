"""Immutable raw snapshot storage behind an S3-style interface.

Layout (keys are relative to the store root):
    raw/{dataset}/{YYYYMMDDTHHMMSSZ}--{sha256}.csv   raw bytes, written once, never changed
    manifests/{dataset}/{sha256}.json                 one manifest per distinct content hash
    fetch-log.jsonl                                   one line per fetch attempt

A hash that is already stored appends a log line only, so reruns are idempotent.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from drainlog.profile import profile_bytes
from drainlog.schema import MalformedFile

FETCH_LOG_KEY = "fetch-log.jsonl"


class ObjectStore(Protocol):
    def exists(self, key: str) -> bool: ...

    def get(self, key: str) -> bytes: ...

    def put_new(self, key: str, data: bytes) -> bool:
        """Write `data` only if `key` is absent. Returns False, leaving the object, if present."""

    def list(self, prefix: str) -> list[str]: ...

    def append_line(self, key: str, line: str) -> None:
        """Append one line (object stores without append emulate this; see docs/02-plan.md)."""

    def read_lines(self, key: str) -> list[str]: ...


class LocalStore:
    """Local-directory backend."""

    def __init__(self, root: Path | str) -> None:
        self.root = Path(root).resolve()

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if not path.is_relative_to(self.root) or path == self.root:
            raise ValueError(f"key escapes store root: {key!r}")
        return path

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def get(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def put_new(self, key: str, data: bytes) -> bool:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            try:
                os.link(tmp_name, path)  # atomic and fails if the target exists: never overwrites
            except FileExistsError:
                return False
            return True
        finally:
            os.unlink(tmp_name)

    def list(self, prefix: str) -> list[str]:
        base = self._path(prefix.rstrip("/")) if prefix.rstrip("/") else self.root
        if not base.exists():
            return []
        files = [base] if base.is_file() else [p for p in base.rglob("*") if p.is_file()]
        return sorted(
            p.relative_to(self.root).as_posix() for p in files if not p.name.startswith(".tmp-")
        )

    def append_line(self, key: str, line: str) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(line.rstrip("\n") + "\n")

    def read_lines(self, key: str) -> list[str]:
        path = self._path(key)
        if not path.is_file():
            return []
        return path.read_text(encoding="utf-8").splitlines()


def format_timestamp(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def iso_utc(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def raw_key(dataset: str, captured_at: datetime, sha256: str) -> str:
    return f"raw/{dataset}/{format_timestamp(captured_at)}--{sha256}.csv"


def manifest_key(dataset: str, sha256: str) -> str:
    return f"manifests/{dataset}/{sha256}.json"


def _find_raw(store: ObjectStore, dataset: str, sha256: str) -> str | None:
    suffix = f"--{sha256}.csv"
    return next((k for k in store.list(f"raw/{dataset}/") if k.endswith(suffix)), None)


@dataclass(frozen=True)
class SaveResult:
    sha256: str
    byte_size: int
    new_content: bool
    rejected: bool
    reject_reason: str | None
    raw_key: str | None


def save_snapshot(
    store: ObjectStore,
    *,
    dataset: str,
    url: str,
    data: bytes,
    captured_at: datetime,
    status: int | None,
    headers: list[list[str]] | None,
    source: str = "phac",
) -> SaveResult:
    """Store `data` once per distinct hash. Content that fails validation is kept as evidence
    and marked rejected in its manifest; the loader skips it."""
    sha256 = hashlib.sha256(data).hexdigest()
    m_key = manifest_key(dataset, sha256)
    if store.exists(m_key):
        manifest = json.loads(store.get(m_key))
        return SaveResult(
            sha256,
            len(data),
            False,
            manifest["rejected"],
            manifest["reject_reason"],
            manifest["raw_key"],
        )

    try:
        schema_fingerprint = profile_bytes(data, dataset).schema_fingerprint
        reject_reason = None
    except MalformedFile as exc:
        schema_fingerprint, reject_reason = None, exc.reason

    # Raw first, manifest second: a crash in between is repaired by the next run via _find_raw.
    key = _find_raw(store, dataset, sha256) or raw_key(dataset, captured_at, sha256)
    store.put_new(key, data)
    manifest = {
        "dataset": dataset,
        "source": source,
        "url": url,
        "sha256": sha256,
        "byte_size": len(data),
        "captured_at": iso_utc(captured_at),
        "first_seen_at": iso_utc(datetime.now(UTC)),
        "http_status": status,
        "response_headers": headers,
        "schema_fingerprint": schema_fingerprint,
        "rejected": reject_reason is not None,
        "reject_reason": reject_reason,
        "raw_key": key,
    }
    store.put_new(m_key, json.dumps(manifest, indent=2, sort_keys=True).encode("utf-8"))
    return SaveResult(sha256, len(data), True, reject_reason is not None, reject_reason, key)


def append_fetch_log(store: ObjectStore, entry: dict) -> None:
    store.append_line(FETCH_LOG_KEY, json.dumps(entry, sort_keys=True))
