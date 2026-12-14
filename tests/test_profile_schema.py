import gzip

import pytest

from drainlog.profile import profile_bytes
from drainlog.schema import (
    AGGREGATE,
    AGGREGATE_COLUMNS,
    TREND,
    MalformedFile,
    classify_header,
    fingerprint,
    normalise_row,
)

AGG_HEADER = ",".join(AGGREGATE_COLUMNS)
AGG_ROW = "Alberton,A1,Alberton,PE,Canada,2022,43,2022-10-30,covN2,1.5,0.1,2.0,50,11"

TREND_BASE = (
    "Location,measureid,latestTrend,pruid,{lo},{hi},"
    "latestLevel,grouping,city,province,country,Viral_Activity_Level"
)


def trend_csv(lo="min", hi="max", week_start=False):
    header = TREND_BASE.format(lo=lo, hi=hi) + (",weekStart" if week_start else "")
    row = "Alberton,covN2,up,11,0.1,0.9,low,g,Alberton,PE,Canada,Low" + (
        ",2025-08-10" if week_start else ""
    )
    return f"{header}\n{row}\n".encode()


def test_aggregate_profile_counts_rows_and_unique_key():
    data = f"{AGG_HEADER}\n{AGG_ROW}\n{AGG_ROW.replace('2022-10-30', '2022-11-06')}\n".encode()
    result = profile_bytes(data)
    assert result.dataset == AGGREGATE
    assert result.row_count == 2
    assert result.duplicate_key_rows == 0
    assert result.schema_fingerprint == fingerprint(AGGREGATE_COLUMNS)


def test_aggregate_duplicate_key_is_counted():
    data = f"{AGG_HEADER}\n{AGG_ROW}\n{AGG_ROW}\n".encode()
    assert profile_bytes(data).duplicate_key_rows == 1


@pytest.mark.parametrize("pair", [("min", "max"), ("t_low", "t_high")])
@pytest.mark.parametrize("week_start", [False, True])
def test_all_trend_variants_load_and_normalise(pair, week_start):
    result = profile_bytes(trend_csv(*pair, week_start=week_start))
    assert result.dataset == TREND
    assert result.interval_columns == list(pair)
    assert result.has_week_start is week_start
    assert result.duplicate_key_rows is None


def test_trend_row_normalised_to_canonical_interval_and_nullable_week_start():
    old = classify_header(trend_csv("t_low", "t_high").decode().splitlines()[0].split(","))
    row = "Alberton,covN2,up,11,0.1,0.9,low,g,Alberton,PE,Canada,Low".split(",")
    normalised = normalise_row(old, row)
    assert normalised["interval_lower"] == "0.1"
    assert normalised["interval_upper"] == "0.9"
    assert normalised["weekStart"] is None
    assert "t_low" not in normalised


def test_variants_have_distinct_fingerprints():
    prints = {
        profile_bytes(trend_csv(*p, week_start=w)).schema_fingerprint
        for p in [("min", "max"), ("t_low", "t_high")]
        for w in (False, True)
    }
    assert len(prints) == 4


def test_gzip_is_read_transparently():
    assert profile_bytes(gzip.compress(trend_csv())).row_count == 1


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        (b"", "empty_file"),
        (b"a,b,c\n1,2,3\n", "unknown_header"),
        (f"{AGG_HEADER}\n{AGG_ROW},extra\n".encode(), "ragged_row"),
        (f"{AGG_HEADER}\n{AGG_ROW}\nshort,row\n".encode(), "ragged_row"),
        (b"\xff\xfe\x00bad", "not_utf8"),
        (b"\x1f\x8bnot really gzip", "bad_gzip"),
    ],
)
def test_malformed_files_are_rejected(data, reason):
    with pytest.raises(MalformedFile) as excinfo:
        profile_bytes(data)
    assert excinfo.value.reason == reason


def test_dataset_hint_rejects_other_layout():
    with pytest.raises(MalformedFile):
        profile_bytes(trend_csv(), dataset=AGGREGATE)
