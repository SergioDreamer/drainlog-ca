"""Load the raw store into PostgreSQL. The database can be rebuilt from the store at any time.

Manifests give the distinct contents (one snapshot each); the fetch log gives every time a
content was observed (captures). Loaded rows are never updated or deleted, and values are kept
as text: typing and comparison belong to the modelling layer.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from collections import Counter
from collections.abc import Iterator

import psycopg
from psycopg import sql

from drainlog.profile import profile_bytes
from drainlog.schema import (
    AGGREGATE,
    AGGREGATE_COLUMNS,
    TREND,
    TREND_CANONICAL_COLUMNS,
    MalformedFile,
    classify_header,
    normalise_row,
)
from drainlog.store import FETCH_LOG_KEY, ObjectStore

ROW_TABLES = {
    AGGREGATE: ("aggregate_rows", AGGREGATE_COLUMNS),
    TREND: ("trend_rows", TREND_CANONICAL_COLUMNS),
}

_DDL = """
CREATE SCHEMA IF NOT EXISTS raw;
CREATE TABLE IF NOT EXISTS raw.snapshots (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset text NOT NULL,
    sha256 text NOT NULL,
    byte_size bigint NOT NULL,
    status text NOT NULL CHECK (status IN ('loaded', 'rejected')),
    reject_reason text,
    schema_fingerprint text,
    columns text[],
    row_count integer NOT NULL,
    raw_key text NOT NULL,
    loaded_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (dataset, sha256)
);
CREATE TABLE IF NOT EXISTS raw.captures (
    snapshot_id bigint NOT NULL REFERENCES raw.snapshots,
    source text NOT NULL,
    captured_at timestamptz NOT NULL,
    note text,
    PRIMARY KEY (snapshot_id, source, captured_at)
);
"""


def ensure_schema(conn: psycopg.Connection) -> None:
    with conn.transaction():
        conn.execute(_DDL)
        for table, columns in ROW_TABLES.values():
            column_defs = sql.SQL(", ").join(
                sql.SQL("{} text").format(sql.Identifier(c.lower())) for c in columns
            )
            conn.execute(
                sql.SQL(
                    "CREATE TABLE IF NOT EXISTS {} ("
                    "snapshot_id bigint NOT NULL REFERENCES raw.snapshots, "
                    "row_number integer NOT NULL, {}, "
                    "PRIMARY KEY (snapshot_id, row_number))"
                ).format(sql.Identifier("raw", table), column_defs)
            )


def _rows(data: bytes, dataset: str) -> Iterator[list[str | None]]:
    """Canonical rows of an already validated file."""
    reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""))
    layout = classify_header(next(reader), dataset)
    columns = ROW_TABLES[dataset][1]
    for row in reader:
        if row:
            values = normalise_row(layout, row)
            yield [values[c] for c in columns]


def _load_snapshot(conn: psycopg.Connection, store: ObjectStore, manifest: dict) -> int | None:
    """Insert one snapshot and its rows. Returns the row count, or None if already loaded."""
    dataset, sha256 = manifest["dataset"], manifest["sha256"]
    found = conn.execute(
        "SELECT 1 FROM raw.snapshots WHERE dataset = %s AND sha256 = %s", (dataset, sha256)
    ).fetchone()
    if found:
        return None

    data = store.get(manifest["raw_key"])
    if hashlib.sha256(data).hexdigest() != sha256:
        raise ValueError(f"raw object does not match its manifest hash: {manifest['raw_key']}")
    try:
        profile = profile_bytes(data, dataset)
        reason = None
    except MalformedFile as exc:
        profile, reason = None, exc.reason

    snapshot_id = conn.execute(
        "INSERT INTO raw.snapshots (dataset, sha256, byte_size, status, reject_reason, "
        "schema_fingerprint, columns, row_count, raw_key) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (
            dataset,
            sha256,
            len(data),
            "rejected" if reason else "loaded",
            reason,
            profile.schema_fingerprint if profile else None,
            profile.columns if profile else None,
            profile.row_count if profile else 0,
            manifest["raw_key"],
        ),
    ).fetchone()[0]
    if profile is None:
        return 0

    table, columns = ROW_TABLES[dataset]
    names = ["snapshot_id", "row_number", *(c.lower() for c in columns)]
    copy_sql = sql.SQL("COPY {} ({}) FROM STDIN").format(
        sql.Identifier("raw", table), sql.SQL(", ").join(map(sql.Identifier, names))
    )
    with conn.cursor() as cursor, cursor.copy(copy_sql) as copy:
        for number, row in enumerate(_rows(data, dataset), start=1):
            copy.write_row([snapshot_id, number, *row])
    return profile.row_count


def _load_captures(conn: psycopg.Connection, store: ObjectStore) -> int:
    added = 0
    with conn.transaction():
        for line in store.read_lines(FETCH_LOG_KEY):
            entry = json.loads(line)
            if not entry.get("sha256") or entry.get("error"):
                continue
            cursor = conn.execute(
                "INSERT INTO raw.captures (snapshot_id, source, captured_at, note) "
                "SELECT id, %s, %s, %s FROM raw.snapshots WHERE dataset = %s AND sha256 = %s "
                "ON CONFLICT DO NOTHING",
                (
                    entry.get("source", "phac"),
                    entry["time_utc"],
                    entry.get("note"),
                    entry["dataset"],
                    entry["sha256"],
                ),
            )
            added += cursor.rowcount
    return added


def load_store(conn: psycopg.Connection, store: ObjectStore) -> dict:
    """Load everything not yet in the database. `conn` must be in autocommit mode."""
    ensure_schema(conn)
    counts: Counter[str] = Counter()
    for key in store.list("manifests/"):
        manifest = json.loads(store.get(key))
        with conn.transaction():
            rows = _load_snapshot(conn, store, manifest)
        if rows is None:
            counts["already_loaded"] += 1
        else:
            counts["new_snapshots"] += 1
            counts["new_rows"] += rows
    captures = _load_captures(conn, store)
    rejected = dict(
        conn.execute(
            "SELECT reject_reason, count(*) FROM raw.snapshots "
            "WHERE status = 'rejected' GROUP BY reject_reason"
        ).fetchall()
    )
    return {
        "new_snapshots": counts["new_snapshots"],
        "already_loaded": counts["already_loaded"],
        "new_rows": counts["new_rows"],
        "new_captures": captures,
        "rejected_by_reason": rejected,
    }
