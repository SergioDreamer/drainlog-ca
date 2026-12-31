"""HTML report acceptance on synthetic data.

The fixture is the same hand-computed A/B/A timeline as tests/test_dbt.py and
tests/test_report.py, so every count on the page is known. No PHAC data is used. The data the
page embeds is pinned in tests/golden/report-synthetic.json.
"""

import json
import math
import os
import re
from datetime import UTC, date, datetime
from importlib import resources
from pathlib import Path

import pytest
from typer.testing import CliRunner

from drainlog.cli import app
from drainlog.load import ensure_schema
from drainlog.report import ReportError, build_report
from drainlog.report_html import (
    SIZE_EDGES,
    _change,
    _direction,
    _json,
    _size_bin,
    build_html_report,
    collect,
    render,
    write_html_report,
)
from test_dbt import A_ROWS, B_ROWS, _add_rows, _add_snapshot, dbt_available, row, run_dbt_build
from test_report import _db_url, _fixture

needs_dbt = pytest.mark.skipif(
    not dbt_available(),
    reason="needs the dbt executable and the dbt project (run inside the image)",
)

GOLDEN = Path(__file__).parent / "golden" / "report-synthetic.json"
runner = CliRunner()

# The attribution block names three addresses and the method notes name one. The page must
# contain no other address.
ALLOWED_URLS = {
    "https://health-infobase.canada.ca/wastewater/technical-notes.html",
    "https://health-infobase.canada.ca/src/data/wastewater/wastewater_aggregate.csv",
    "https://health-infobase.canada.ca/src/data/wastewater/wastewater_trend.csv",
    "https://www.canada.ca/en/transparency/terms.html",
}


def _template() -> str:
    return (
        resources.files("drainlog").joinpath("templates", "report.html").read_text(encoding="utf-8")
    )


def _page_data(page: str) -> tuple[dict, dict[int, dict]]:
    """Read back the data a page embeds, the way a browser would."""
    meta = re.search(r'<script type="application/json" id="d-meta">(.*?)</script>', page, re.S)
    assert meta is not None
    blocks = re.findall(
        r'<script type="application/json" id="d-rows-(\d+)">(.*?)</script>', page, re.S
    )
    return json.loads(meta.group(1)), {int(number): json.loads(text) for number, text in blocks}


def _minimal_meta(**overrides) -> dict:
    meta = {"asOf": "2025-01-01", "versions": [], "message": "nothing"}
    return {**meta, **overrides}


# --- no database needed -------------------------------------------------------------------


def test_direction_uses_the_number_pattern():
    assert _direction("1", "2") == 1
    assert _direction("2.50", "2.5") == 0
    assert _direction("1e2", "99") == -1
    assert _direction("", "5") == 0
    assert _direction("<5", "5") == 0
    assert _direction("nan", "5") == 0


def test_change_is_counted_from_the_old_value():
    assert _change("100", "150") == 0.5
    assert _change("150", "100") == pytest.approx(-1 / 3)
    assert _change("27.4123693552985", "61.5959921413746") == pytest.approx(1.24701, abs=1e-5)
    assert _change("61.5959921413746", "27.4123693552985") == pytest.approx(-0.554965, abs=1e-6)
    assert _change("4", "0") == -1.0
    assert _change("0", "3") == math.inf
    assert _change("0", "0.0") == 0.0
    assert _change("", "5") is None
    assert _change("5", "<5") is None


def test_size_groups_have_inclusive_upper_edges():
    assert [_size_bin(edge) for edge in SIZE_EDGES] == [0, 1, 2, 3, 4, 5]
    assert _size_bin(0.0100001) == 0
    assert _size_bin(0.5000001) == 4
    assert _size_bin(1.0) == 4  # doubled, or fell to zero
    assert _size_bin(1.0000001) == 5
    assert _size_bin(9.0) == 5  # ten times the old value
    assert _size_bin(9.0000001) == 6


def test_json_cannot_close_the_script_element():
    text = _json({"name": "</script><script>alert(1)</script>", "accent": "Montréal"})
    assert "<" not in text
    assert json.loads(text) == {"name": "</script><script>alert(1)</script>", "accent": "Montréal"}


def test_template_is_self_contained():
    template = _template()
    assert template.count("/*META*/") == 1
    assert template.count("<!--ROWS-->") == 1
    assert re.findall(r"https?://", template) == []
    for forbidden in ("<link", "<img", "<iframe", " src=", "@import", "url(", "fetch(",
                      "XMLHttpRequest", "WebSocket", "sendBeacon", "import("):  # fmt: skip
        assert forbidden not in template, forbidden
    assert template.count("<script") == 2  # the page data and the page's own script


def test_render_puts_the_data_into_the_template():
    name = "</script><script>alert(1)</script>"
    page = render(_minimal_meta(locs=[[name, 0, "", "Country", ""]]), {3: {"l": [0], "o": ["<"]}})
    meta, rows = _page_data(page)
    assert meta["locs"][0][0] == name
    assert rows == {3: {"l": [0], "o": ["<"]}}
    assert "/*META*/" not in page and "<!--ROWS-->" not in page
    assert "alert(1)</script>" not in page
    assert page.count("<script") == 3
    assert page.count("</script>") == 3


# --- on the synthetic database ------------------------------------------------------------


@needs_dbt
def test_synthetic_data_matches_golden(test_db_connection, tmp_path):
    conn = test_db_connection
    _fixture(conn, tmp_path)
    meta, rows = collect(conn, None, "all")
    text = json.dumps({"meta": meta, "rows": rows}, indent=1, ensure_ascii=False) + "\n"
    if os.environ.get("DRAINLOG_UPDATE_GOLDEN"):
        GOLDEN.parent.mkdir(parents=True, exist_ok=True)
        GOLDEN.write_text(text, encoding="utf-8", newline="\n")
    assert text == GOLDEN.read_text(encoding="utf-8")

    page = build_html_report(conn, None)
    # Two runs against the same database and date are byte-identical.
    assert build_html_report(conn, None) == page
    # The page embeds exactly the collected data.
    page_meta, page_rows = _page_data(page)
    assert page_meta == json.loads(json.dumps(meta))
    assert page_rows == json.loads(json.dumps(rows), object_hook=_int_keys)
    assert set(re.findall(r"https?://[^\s\"\\)]+", page)) == ALLOWED_URLS


def _int_keys(value: dict) -> dict:
    return {int(k) if k.isdigit() else k: v for k, v in value.items()}


@needs_dbt
def test_counts_equal_the_marts_and_the_markdown_report(test_db_connection, tmp_path):
    conn = test_db_connection
    _fixture(conn, tmp_path)
    meta, rows = collect(conn, None, "all")
    versions = meta["versions"]
    assert [v["n"] for v in versions] == [1, 2]

    for version in versions:
        number = version["n"]
        added, missing, revised, unchanged = conn.execute(
            "select added_count, missing_count, revised_count, unchanged_count "
            "from marts.versions where pair_number = %s",
            (number,),
        ).fetchone()
        assert (version["added"], version["missing"]) == (added, missing)
        assert (version["revised"], version["unchanged"]) == (revised, unchanged)
        by_tier = dict(
            conn.execute(
                "select tier, count(*) from marts.revisions where pair_number = %s group by tier",
                (number,),
            ).fetchall()
        )
        assert version["f_main"] == by_tier.get("main", 0)
        assert version["f_note"] == by_tier.get("note", 0)
        assert version["f_noise"] == by_tier.get("noise", 0)
        # Every row changed in some value is in exactly one of the three groups.
        assert version["main"] + version["note"] + version["noise"] == revised
        # Size groups, values by field and the place table add up to the same counts.
        assert (
            sum(version["binsUp"])
            + sum(version["binsDown"])
            + version["fromZero"]
            + version["blank"]
            == version["f_main"]
        )
        assert sum(version["binsUp"]) + version["fromZero"] == version["ups"]
        assert sum(version["binsDown"]) == version["downs"]
        # Stored largest change first; values with no size come last.
        sizes = [
            -1.0 if change is None else abs(change)
            for change in map(_change, rows[number]["o"], rows[number]["n"])
        ]
        assert sizes == sorted(sizes, reverse=True)
        assert sum(version["noteByField"]) == version["f_note"]
        assert sum(sum(line[1:]) for line in version["heat"]) == version["main"] + version["note"]
        assert version["ups"] + version["downs"] <= version["f_main"]
        # Every changed value above the noise threshold is embedded; noise never is.
        assert len(rows[number]["l"]) == version["f_main"] + version["f_note"]
        assert sum(rows[number]["t"]) == version["f_main"]

    # Hand-computed for the fixture (see tests/test_dbt.py); pair 2 is B back to A.
    latest = versions[-1]
    assert (latest["added"], latest["missing"], latest["revised"], latest["unchanged"]) == (
        5,
        4,
        6,
        2,
    )
    assert (latest["f_main"], latest["f_note"], latest["f_noise"]) == (2, 6, 1)
    assert (latest["main"], latest["note"], latest["noise"]) == (2, 3, 1)
    assert (latest["ups"], latest["downs"], latest["blank"]) == (0, 1, 1)
    assert latest["binsUp"] == [0, 0, 0, 0, 0, 0, 0]
    assert latest["binsDown"] == [1, 0, 0, 0, 0, 0, 0]  # 102 to 100 is down 1.96%
    assert latest["fromZero"] == 0
    assert latest["top"]["week"] == "2025-01-12"
    assert (latest["top"]["old"], latest["top"]["new"], latest["top"]["dir"]) == ("102", "100", -1)

    # The same numbers as the Markdown report prints for its latest version pair.
    markdown = build_report(conn, None)
    assert "5 keys added, 4 disappeared, 6 revised, 2 unchanged." in markdown
    assert "9 changed fields (2 main, 6 note, 1 noise)" in markdown
    assert "2 keys have a main-tier change, 3 keys have note-tier changes only" in markdown

    # Disappeared rows: every one is on the page, weeks in a row combined into one line.
    assert sum(line[6] for line in meta["gone"]) == sum(v["missing"] for v in versions)
    gaps = conn.execute("select count(*) from marts.gaps").fetchone()[0]
    assert sum(line[6] for line in meta["gone"] if line[3]) == gaps
    assert max(line[6] for line in meta["gone"]) == 3  # weeks 10-12 left version B together


@needs_dbt
def test_values_setting_decides_what_is_embedded(test_db_connection, tmp_path):
    conn = test_db_connection
    _fixture(conn, tmp_path)
    all_meta, all_rows = collect(conn, None, "all")
    main_meta, main_rows = collect(conn, None, "main")
    latest_meta, latest_rows = collect(conn, None, "latest")

    assert [v["embedded"] for v in all_meta["versions"]] == ["all", "all"]
    assert [v["embedded"] for v in main_meta["versions"]] == ["main", "main"]
    assert [v["embedded"] for v in latest_meta["versions"]] == ["none", "all"]

    assert sorted(all_rows) == [1, 2] and sorted(main_rows) == [1, 2]
    assert sorted(latest_rows) == [2]
    assert latest_rows[2] == all_rows[2]
    for number in (1, 2):
        assert set(main_rows[number]["t"]) == {1}
        assert len(main_rows[number]["l"]) == all_meta["versions"][number - 1]["f_main"]

    # The counts never depend on the setting.
    def counts(meta):
        return [
            {k: v for k, v in version.items() if k != "embedded"} for version in meta["versions"]
        ]

    assert counts(all_meta) == counts(main_meta) == counts(latest_meta)
    assert all_meta["cov"] == main_meta["cov"] == latest_meta["cov"]
    assert all_meta["gone"] == main_meta["gone"] == latest_meta["gone"]

    with pytest.raises(ReportError, match="values must be one of"):
        collect(conn, None, "everything")


@needs_dbt
def test_hostile_text_stays_data(test_db_connection, tmp_path):
    conn = test_db_connection
    ensure_schema(conn)
    name = '</script><script>alert("x")</script><b>'
    old = _add_snapshot(conn, "a" * 64, [datetime(2025, 6, 1, tzinfo=UTC)])
    new = _add_snapshot(conn, "b" * 64, [datetime(2025, 6, 3, tzinfo=UTC)])
    _add_rows(conn, old, [row(1, location=name), row(2, location=name)])
    _add_rows(conn, new, [row(1, location=name, w_avg="<5"), row(2, location=name, w_avg="200")])
    run_dbt_build(conn, tmp_path)

    page = build_html_report(conn, None)
    assert "alert(" not in page.replace('alert(\\"x\\")', "")
    assert page.count("<script") == 3  # page data, one comparison, the page's own script
    assert page.count("</script>") == 3
    meta, rows = _page_data(page)
    assert meta["locs"][0][0] == name
    assert sorted(rows[1]["n"]) == ["200", "<5"]
    # A value that is not a number is a main change with no size and no direction.
    version = meta["versions"][0]
    assert (version["f_main"], version["blank"], version["ups"], version["downs"]) == (2, 1, 1, 0)


@needs_dbt
def test_empty_database_and_explicit_as_of(test_db_connection, tmp_path):
    conn = test_db_connection
    ensure_schema(conn)
    run_dbt_build(conn, tmp_path)

    with pytest.raises(ReportError, match="no captures"):
        build_html_report(conn, None)

    page = build_html_report(conn, date(2025, 1, 1))
    meta, rows = _page_data(page)
    assert "No captures were found" in meta["message"]
    assert meta["versions"] == [] and rows == {}
    assert meta["cov"] == [] and meta["gone"] == [] and meta["versionList"] == []
    assert "Captures used: none" in meta["attribution"]

    path = write_html_report(_db_url(conn), date(2025, 1, 1), tmp_path / "out")
    assert path.name == "report-2025-01-01.html"
    assert path.read_text(encoding="utf-8") == page


@needs_dbt
def test_single_version_database(test_db_connection, tmp_path):
    conn = test_db_connection
    ensure_schema(conn)
    content = _add_snapshot(conn, "a" * 64, [datetime(2025, 6, 1, tzinfo=UTC)])
    _add_rows(conn, content, A_ROWS)
    run_dbt_build(conn, tmp_path)

    meta, rows = collect(conn, None, "all")
    assert "Only one aggregate version" in meta["message"]
    assert meta["versions"] == [] and rows == {} and meta["gone"] == []
    assert meta["versionList"] == [{"at": "2025-06-01T00:00:00Z", "sha": "a" * 12}]
    # Coverage of the one version is still shown: two series, the blank-site one has one week.
    assert meta["coverageStart"] == "2024-12-29"
    assert sorted(line[3] for line in meta["cov"]) == ["1", "111111110011101"]


@needs_dbt
def test_coverage_marks_weeks_from_earlier_versions(test_db_connection, tmp_path):
    conn = test_db_connection
    ensure_schema(conn)
    content_b = _add_snapshot(conn, "b" * 64, [datetime(2025, 6, 1, tzinfo=UTC)])
    content_a = _add_snapshot(conn, "a" * 64, [datetime(2025, 6, 2, tzinfo=UTC)])
    _add_rows(conn, content_b, B_ROWS)
    _add_rows(conn, content_a, A_ROWS)
    run_dbt_build(conn, tmp_path)

    meta, _ = collect(conn, None, "all")
    site = next(line for line in meta["cov"] if meta["locs"][line[0]][1] == 1)
    # Latest version A has weeks 0-7, 10-12 and 14. Weeks 8, 9 and 13 were in version B only.
    assert site[2] == 0
    assert site[3] == "111111112211121"


@needs_dbt
def test_as_of_cutoff_drops_later_versions(test_db_connection, tmp_path):
    conn = test_db_connection
    _fixture(conn, tmp_path)
    meta, rows = collect(conn, date(2025, 6, 3), "all")
    assert [v["n"] for v in meta["versions"]] == [1]
    assert sorted(rows) == [1]
    assert meta["asOf"] == "2025-06-03"
    assert [x["at"] for x in meta["versionList"]] == [
        "2025-06-01T00:00:00Z",
        "2025-06-03T00:00:00Z",
    ]


@needs_dbt
def test_missing_marts_is_a_clear_error(test_db_connection):
    conn = test_db_connection
    ensure_schema(conn)
    _add_snapshot(conn, "a" * 64, [datetime(2025, 6, 1, tzinfo=UTC)])
    with pytest.raises(ReportError, match="make dbt"):
        build_html_report(conn, None)


@needs_dbt
def test_cli_writes_the_html_report(test_db_connection, tmp_path):
    _fixture(test_db_connection, tmp_path)
    url = _db_url(test_db_connection)
    first, second, small = tmp_path / "first", tmp_path / "second", tmp_path / "small"

    one = runner.invoke(app, ["report", "--db", url, "--format", "html", "--out", str(first)])
    two = runner.invoke(app, ["report", "--db", url, "--format", "html", "--out", str(second)])
    assert one.exit_code == 0, one.stderr
    assert two.exit_code == 0, two.stderr
    path = first / "report-2025-06-04.html"
    assert path.read_bytes() == (second / path.name).read_bytes()
    assert path.name in one.stdout
    assert _page_data(path.read_text(encoding="utf-8"))[0]["values"] == "all"

    three = runner.invoke(
        app,
        ["report", "--db", url, "--format", "html", "--values", "latest", "--out", str(small)],
    )
    assert three.exit_code == 0, three.stderr
    meta, rows = _page_data((small / path.name).read_text(encoding="utf-8"))
    assert meta["values"] == "latest" and sorted(rows) == [2]

    bad = runner.invoke(app, ["report", "--db", url, "--format", "html", "--values", "some"])
    assert bad.exit_code == 2

    # The default is still the Markdown report.
    plain = runner.invoke(app, ["report", "--db", url, "--out", str(first)])
    assert plain.exit_code == 0, plain.stderr
    assert (first / "report-2025-06-04.md").exists()
