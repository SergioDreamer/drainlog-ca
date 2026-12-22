"""CI-safe check of the comparison rules that the real-data acceptance test relies on."""

import os
from datetime import UTC, datetime

import pytest

from comparison import compare_versions
from drainlog.load import load_store
from drainlog.schema import AGGREGATE, AGGREGATE_COLUMNS
from drainlog.store import LocalStore, append_fetch_log, iso_utc, save_snapshot

pytestmark = pytest.mark.skipif(
    not os.environ.get("DRAINLOG_TEST_DB_URL"), reason="DRAINLOG_TEST_DB_URL is unset"
)


def _csv(*rows: tuple[str, str]) -> bytes:
    """Rows of (site, w_avg)."""
    lines = [",".join(AGGREGATE_COLUMNS)]
    lines += [f"L,{site},c,p,Canada,2022,43,2022-10-30,covN2,{w},1,2,50,11" for site, w in rows]
    return ("\n".join(lines) + "\n").encode()


def _observe(store: LocalStore, data: bytes, day: int) -> None:
    captured_at = datetime(2024, 1, day, tzinfo=UTC)
    result = save_snapshot(
        store,
        dataset=AGGREGATE,
        url="https://example.test/a.csv",
        data=data,
        captured_at=captured_at,
        status=None,
        headers=None,
        source="test",
    )
    append_fetch_log(
        store,
        {
            "dataset": AGGREGATE,
            "sha256": result.sha256,
            "source": "test",
            "time_utc": iso_utc(captured_at),
        },
    )


def test_changed_removed_added_and_number_equivalence(test_db_connection, tmp_path):
    store = LocalStore(tmp_path / "store")
    first = _csv(("same", "11"), ("edit", "1.5"), ("noise", "2.7960381513010164"), ("gone", "1"))
    second = _csv(("same", " 11.0 "), ("edit", "1.6"), ("noise", "2.79603815130102"), ("new", "1"))
    _observe(store, first, 1)
    _observe(store, second, 2)
    _observe(store, first, 3)  # reverting to earlier content is a further pair
    load_store(test_db_connection, store)

    result = compare_versions(test_db_connection, AGGREGATE, ["test"])

    assert result == {
        "pairs": 2,
        "removed": 2,
        "added": 2,
        "changed": 4,
        "changed_noise_only": 2,
    }
