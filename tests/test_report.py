"""Markdown report acceptance on synthetic data.

The fixture is the same hand-computed A/B/A timeline as tests/test_dbt.py, so every count in
the report is known. No PHAC data is used. The golden file is generated from this fixture and
pinned in tests/golden/report-synthetic.md.
"""

import os
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

from drainlog.cli import app
from drainlog.load import ensure_schema
from drainlog.report import ReportError, build_report, captures_text, write_report
from test_dbt import A_ROWS, B_ROWS, _add_rows, _add_snapshot, dbt_available, run_dbt_build

pytestmark = pytest.mark.skipif(
    not dbt_available(),
    reason="needs the dbt executable and the dbt project (run inside the image)",
)

GOLDEN = Path(__file__).parent / "golden" / "report-synthetic.md"
runner = CliRunner()


def _db_url(conn) -> str:
    info = conn.info
    password = info.password or ""
    return f"postgresql://{info.user}:{password}@{info.host}:{info.port}/{info.dbname}"


def _fixture(conn, tmp_path: Path) -> tuple[int, int]:
    """A 06-01, A 06-02, B 06-03, A 06-04 (reversion): three versions, two pairs."""
    ensure_schema(conn)
    content_a = _add_snapshot(
        conn,
        "a" * 64,
        [datetime(2025, 6, 1, tzinfo=UTC), datetime(2025, 6, 2, tzinfo=UTC)],
    )
    content_b = _add_snapshot(conn, "b" * 64, [datetime(2025, 6, 3, tzinfo=UTC)])
    conn.execute(
        "INSERT INTO raw.captures (snapshot_id, source, captured_at) VALUES (%s, 'test', %s)",
        (content_a, datetime(2025, 6, 4, tzinfo=UTC)),
    )
    _add_rows(conn, content_a, A_ROWS)
    _add_rows(conn, content_b, B_ROWS)
    run_dbt_build(conn, tmp_path)
    return content_a, content_b


def test_synthetic_report_matches_golden(test_db_connection, tmp_path):
    _fixture(test_db_connection, tmp_path)
    text = build_report(test_db_connection, None)
    if os.environ.get("DRAINLOG_UPDATE_GOLDEN"):
        GOLDEN.parent.mkdir(parents=True, exist_ok=True)
        GOLDEN.write_text(text, encoding="utf-8", newline="\n")
    assert text == GOLDEN.read_text(encoding="utf-8")
    # Two runs against the same database and date are byte-identical.
    assert build_report(test_db_connection, None) == text


def test_empty_database_and_explicit_as_of(test_db_connection, tmp_path):
    conn = test_db_connection
    ensure_schema(conn)
    run_dbt_build(conn, tmp_path)

    with pytest.raises(ReportError, match="no captures"):
        build_report(conn, None)

    text = build_report(conn, date(2025, 1, 1))
    assert "No captures were found" in text
    path = write_report(_db_url(conn), date(2025, 1, 1), tmp_path / "out")
    assert path.name == "report-2025-01-01.md"
    assert path.read_text(encoding="utf-8") == text

    result = runner.invoke(app, ["report", "--db", _db_url(conn), "--out", str(tmp_path / "cli")])
    assert result.exit_code == 1
    output = (result.stderr or "") + (result.stdout or "")
    assert "no captures" in output.lower()

    result = runner.invoke(
        app,
        [
            "report",
            "--db",
            _db_url(conn),
            "--as-of",
            "2025-01-01",
            "--out",
            str(tmp_path / "cli"),
        ],
    )
    assert result.exit_code == 0
    assert (tmp_path / "cli" / "report-2025-01-01.md").exists()


def test_single_version_database(test_db_connection, tmp_path):
    conn = test_db_connection
    ensure_schema(conn)
    content = _add_snapshot(conn, "a" * 64, [datetime(2025, 6, 1, tzinfo=UTC)])
    _add_rows(conn, content, A_ROWS)
    run_dbt_build(conn, tmp_path)

    text = build_report(conn, None)
    assert "Only one aggregate version" in text
    assert "2025-06-01T00:00:00Z" in text
    assert "## 5. Disappeared keys" in text

    path = write_report(_db_url(conn), None, tmp_path / "out")
    assert path.name == "report-2025-06-01.md"


def test_captures_listing_is_deterministic(test_db_connection, tmp_path):
    conn = test_db_connection
    _fixture(conn, tmp_path)
    trend_id = conn.execute(
        "INSERT INTO raw.snapshots (dataset, sha256, byte_size, status, row_count, raw_key) "
        "VALUES ('wastewater_trend', %s, 0, 'loaded', 0, 'test') RETURNING id",
        ("t" * 64,),
    ).fetchone()[0]
    conn.execute(
        "INSERT INTO raw.captures (snapshot_id, source, captured_at) VALUES (%s, 'test', %s)",
        (trend_id, datetime(2025, 6, 1, tzinfo=UTC)),
    )

    text = captures_text(conn)
    assert text == captures_text(conn)
    lines = text.splitlines()
    assert lines[0].startswith("| captured_at")
    rows = [line for line in lines if line.startswith("| 2025-")]
    cells = [[cell.strip() for cell in row.strip().strip("|").split("|")] for row in rows]
    assert [cell[1] for cell in cells] == [
        "aggregate",
        "trend",
        "aggregate",
        "aggregate",
        "aggregate",
    ]
    # Aggregate version starts 1, 2, 3; the repeated 06-02 capture is `no`. Trend is yes/no.
    assert [cell[-1] for cell in cells] == ["1", "yes", "no", "2", "3"]
    assert "5 captures: 4 aggregate, 1 trend; latest 2025-06-04T00:00:00Z." in text

    trend_only = captures_text(conn, "trend")
    assert "1 trend captures; latest 2025-06-01T00:00:00Z." in trend_only
    assert "aggregate" not in trend_only


def test_as_of_boundary_uses_utc_with_non_utc_session(test_db_connection, tmp_path):
    """The 23:01Z capture belongs to the as-of day; 02:00Z the next day does not."""
    conn = test_db_connection
    ensure_schema(conn)
    content_a = _add_snapshot(
        conn,
        "a" * 64,
        [
            datetime(2025, 6, 1, tzinfo=UTC),
            datetime(2025, 6, 2, tzinfo=UTC),
            datetime(2025, 6, 4, 23, 1, 52, tzinfo=UTC),
        ],
    )
    content_b = _add_snapshot(conn, "b" * 64, [datetime(2025, 6, 3, tzinfo=UTC)])
    content_c = _add_snapshot(conn, "c" * 64, [datetime(2025, 6, 5, 2, 0, tzinfo=UTC)])
    _add_rows(conn, content_a, A_ROWS)
    _add_rows(conn, content_b, B_ROWS)
    _add_rows(conn, content_c, A_ROWS)
    run_dbt_build(conn, tmp_path)

    conn.execute("SET TIME ZONE 'America/Toronto'")
    text = build_report(conn, date(2025, 6, 4))

    assert "2025-06-04T23:01:52Z" in text
    assert "2025-06-05T02:00:00Z" not in text
    assert "**Version pair 2:** 2025-06-03T00:00:00Z → 2025-06-04T23:01:52Z." in text


def test_cli_report_is_byte_identical(test_db_connection, tmp_path):
    _fixture(test_db_connection, tmp_path)
    url = _db_url(test_db_connection)
    first = tmp_path / "first"
    second = tmp_path / "second"
    one = runner.invoke(app, ["report", "--db", url, "--out", str(first)])
    two = runner.invoke(app, ["report", "--db", url, "--out", str(second)])
    assert one.exit_code == 0, one.stderr
    assert two.exit_code == 0, two.stderr
    path_one = first / "report-2025-06-04.md"
    path_two = second / "report-2025-06-04.md"
    assert path_one.read_bytes() == path_two.read_bytes()
    assert path_one.name in one.stdout


def test_missing_marts_is_a_clear_error(test_db_connection):
    conn = test_db_connection
    ensure_schema(conn)
    _add_snapshot(conn, "a" * 64, [datetime(2025, 6, 1, tzinfo=UTC)])
    with pytest.raises(ReportError, match="make dbt"):
        build_report(conn, None)
