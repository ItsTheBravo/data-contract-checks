"""Each check on hand-sized tables: it passes on good data and says what's wrong on bad data."""
import datetime as dt

import pandas as pd

from dqc import checks


def frame(**columns):
    return pd.DataFrame({k: [str(v) for v in values] for k, values in columns.items()})


def test_schema_finds_missing_columns_wrong_types_and_blanks():
    data = frame(store_id=["S1", "", "S3"], units=["4", "x", "2.5"])
    results = checks.schema("t", data, {"store_id": {"type": "string", "required": True},
                                        "units": {"type": "integer"}, "week": {"type": "date"}})
    observed = {r.check: r.observed for r in results}
    assert observed == {"column store_id": "1 blank", "column units": "2 not integer", "column week": "missing"}


def test_ranges_report_how_many_values_are_outside():
    (result,) = checks.ranges("t", frame(pct=["50", "104", "-1"]), {"pct": {"type": "number", "min": 0, "max": 100}})
    assert not result.passed and result.observed.startswith("2 outside")


def test_unique_counts_duplicates_on_the_key():
    result = checks.unique("t", frame(a=["1", "1", "2"], b=["x", "x", "x"]), ["a", "b"])
    assert result.observed == "1 duplicate rows"


def test_freshness_compares_the_latest_date_with_the_run_date():
    data = frame(week=["2026-11-16", "2026-11-23"])
    assert checks.freshness("t", data, "week", 9, dt.date(2026, 11, 30)).passed
    stale = checks.freshness("t", data, "week", 9, dt.date(2026, 12, 4))
    assert not stale.passed and "11 days old" in stale.observed


def test_a_partly_loaded_latest_period_is_caught():
    data = frame(week=["w1"] * 10 + ["w2"] * 4)
    total, latest = checks.row_count("t", data, {"min": 5, "by": "week", "latest_vs_previous_min_pct": 90})
    assert total.passed and not latest.passed and "40% of the period before" in latest.observed


def test_references_and_reconciliation_against_other_datasets():
    others = {"stores": frame(id=["S1", "S2"]), "totals": frame(name=["sales", "other"], value=["30", "999"])}
    sales = frame(store=["S1", "S9"], value=["10", "20"])
    assert checks.references("t", sales, {"column": "store", "dataset": "stores", "key": "id"}, others).observed == \
        "1 unknown, e.g. S9"
    rule = {"name": "matches", "sum": "value", "tolerance_pct": 0.5,
            "against": {"dataset": "totals", "column": "value", "where": {"name": "sales"}}}
    assert checks.reconcile("t", sales, rule, others).passed
    assert not checks.reconcile("t", frame(store=["S1"], value=["10"]), rule, others).passed


def test_only_errors_block():
    assert checks.Result("t", "c", "error", False, "", "").blocks
    assert not checks.Result("t", "c", "warn", False, "", "").blocks
