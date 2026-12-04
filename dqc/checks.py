"""The checks. Each takes a dataset (and, for references and reconciliation, the others) and returns Results; none of
them changes the data. Severity "error" blocks publishing, "warn" is reported only."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

import pandas as pd

TYPES = {"string", "integer", "number", "date"}


@dataclass
class Result:
    dataset: str
    check: str
    severity: str
    passed: bool
    observed: str
    expected: str

    def __post_init__(self):
        self.passed = bool(self.passed)       # pandas comparisons give numpy booleans, which JSON can't write

    @property
    def blocks(self) -> bool:
        return not self.passed and self.severity == "error"


def _parsed(series: pd.Series, kind: str) -> pd.Series:
    if kind == "integer":
        number = pd.to_numeric(series, errors="coerce")
        return number.where(number.isna() | (number == number.round()))
    if kind == "number":
        return pd.to_numeric(series, errors="coerce")
    if kind == "date":
        return pd.to_datetime(series, errors="coerce", format="%Y-%m-%d")
    return series.astype("string")


def schema(name: str, frame: pd.DataFrame, columns: dict, severity: str = "error") -> list[Result]:
    out = []
    for column, rule in columns.items():
        if column not in frame.columns:
            out.append(Result(name, f"column {column}", severity, False, "missing", "present"))
            continue
        raw = frame[column]
        parsed = _parsed(raw, rule["type"])
        bad_type = int((parsed.isna() & raw.notna() & (raw.astype(str).str.strip() != "")).sum())
        nulls = int((raw.isna() | (raw.astype(str).str.strip() == "")).sum())
        problems = []
        if bad_type:
            problems.append(f"{bad_type} not {rule['type']}")
        if rule.get("required") and nulls:
            problems.append(f"{nulls} blank")
        out.append(Result(name, f"column {column}", severity, not problems, "; ".join(problems) or "ok",
                          f"{rule['type']}{', required' if rule.get('required') else ''}"))
    return out


def ranges(name: str, frame: pd.DataFrame, columns: dict, severity: str = "error") -> list[Result]:
    out = []
    for column, rule in columns.items():
        if column not in frame.columns or ("min" not in rule and "max" not in rule):
            continue
        values = pd.to_numeric(frame[column], errors="coerce")
        low, high = rule.get("min", float("-inf")), rule.get("max", float("inf"))
        outside = values[(values < low) | (values > high)]
        out.append(Result(name, f"range {column}", severity, outside.empty,
                          "ok" if outside.empty else f"{len(outside)} outside, e.g. {outside.iloc[0]:g}",
                          f"{rule.get('min', '-')} to {rule.get('max', '-')}"))
    return out


def unique(name: str, frame: pd.DataFrame, key: list[str], severity: str = "error") -> Result:
    duplicates = int(frame.duplicated(subset=key).sum())
    return Result(name, "unique " + " + ".join(key), severity, duplicates == 0,
                  "ok" if not duplicates else f"{duplicates} duplicate rows", "no duplicates")


def freshness(name: str, frame: pd.DataFrame, column: str, max_age_days: int, as_of: dt.date,
              severity: str = "error") -> Result:
    latest = pd.to_datetime(frame[column], errors="coerce", format="%Y-%m-%d").max()
    age = (as_of - latest.date()).days if pd.notna(latest) else None
    return Result(name, f"freshness {column}", severity, age is not None and age <= max_age_days,
                  f"latest {latest.date()} ({age} days old)" if age is not None else "no dates",
                  f"at most {max_age_days} days old on {as_of}")


def row_count(name: str, frame: pd.DataFrame, rule: dict, severity: str = "error") -> list[Result]:
    out = [Result(name, "row count", severity, len(frame) >= rule.get("min", 0), f"{len(frame):,} rows",
                  f"at least {rule.get('min', 0):,}")]
    if "by" in rule and "latest_vs_previous_min_pct" in rule:
        counts = frame.groupby(rule["by"]).size().sort_index()
        if len(counts) >= 2:
            latest, previous = counts.iloc[-1], counts.iloc[-2]
            share = 100 * latest / previous
            out.append(Result(name, f"latest {rule['by']} complete", severity,
                              share >= rule["latest_vs_previous_min_pct"],
                              f"{latest:,} rows, {share:.0f}% of the period before",
                              f"at least {rule['latest_vs_previous_min_pct']}% of the period before"))
    return out


def references(name: str, frame: pd.DataFrame, rule: dict, others: dict[str, pd.DataFrame],
               severity: str = "error") -> Result:
    known = set(others[rule["dataset"]][rule["key"]].astype(str))
    missing = sorted(set(frame[rule["column"]].astype(str)) - known)
    return Result(name, f"{rule['column']} in {rule['dataset']}", severity, not missing,
                  "ok" if not missing else f"{len(missing)} unknown, e.g. {missing[0]}", f"every value in {rule['dataset']}")


def reconcile(name: str, frame: pd.DataFrame, rule: dict, others: dict[str, pd.DataFrame],
              severity: str = "error") -> Result:
    total = float(pd.to_numeric(frame[rule["sum"]], errors="coerce").sum())
    source = others[rule["against"]["dataset"]]
    for column, value in rule["against"].get("where", {}).items():
        source = source[source[column].astype(str) == str(value)]
    control = float(pd.to_numeric(source[rule["against"]["column"]], errors="coerce").sum())
    gap = 100 * abs(total - control) / control if control else float("inf")
    return Result(name, rule["name"], severity, gap <= rule["tolerance_pct"],
                  f"{total:,.2f} against {control:,.2f} ({gap:.2f}% apart)", f"within {rule['tolerance_pct']}%")
