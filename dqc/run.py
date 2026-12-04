"""Run every contract against one delivery, write the report, raise an alert and decide: publish or blocked.

    python -m dqc.run contracts demo/good --as-of 2026-12-04        # exit 0: publish
    python -m dqc.run contracts demo/bad  --as-of 2026-12-04        # exit 1: blocked, with an alert

Writes reports/<data folder>-<date>.md and .json. On a block it also writes alerts/<data folder>-<date>.md, and posts the
same text to DQC_WEBHOOK_URL when that environment variable is set (a Teams or Slack incoming webhook). Nothing in the
data is changed.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import urllib.request
from dataclasses import asdict
from pathlib import Path

import pandas as pd
import yaml

from . import checks

ROOT = Path(__file__).resolve().parents[1]


def load_contracts(folder: Path) -> list[dict]:
    return [yaml.safe_load(path.read_text(encoding="utf-8")) for path in sorted(folder.glob("*.yml"))]


def run(contracts: list[dict], data: Path, as_of: dt.date) -> list[checks.Result]:
    frames = {c["dataset"]: pd.read_csv(data / c["file"], dtype=str, keep_default_na=False) for c in contracts}
    results: list[checks.Result] = []
    for c in contracts:
        name, frame = c["dataset"], frames[c["dataset"]]
        results += checks.schema(name, frame, c["columns"])
        results += checks.ranges(name, frame, c["columns"])
        if c.get("unique"):
            results.append(checks.unique(name, frame, c["unique"]))
        if c.get("freshness"):
            rule = c["freshness"]
            results.append(checks.freshness(name, frame, rule["column"], rule["max_age_days"], as_of,
                                            rule.get("severity", "error")))
        if c.get("row_count"):
            results += checks.row_count(name, frame, c["row_count"], c["row_count"].get("severity", "error"))
        for rule in c.get("references", []):
            results.append(checks.references(name, frame, rule, frames, rule.get("severity", "error")))
        for rule in c.get("reconcile", []):
            results.append(checks.reconcile(name, frame, rule, frames, rule.get("severity", "error")))
    return results


def report(results: list[checks.Result], data: Path, as_of: dt.date) -> str:
    blocking = [r for r in results if r.blocks]
    warnings = [r for r in results if not r.passed and not r.blocks]
    verdict = (f"**BLOCKED: {len(blocking)} check{'s' if len(blocking) != 1 else ''} failed. Nothing is published.**"
               if blocking else "**PUBLISH: every blocking check passed.**")
    lines = [f"# Data contract run: {data.name}, {as_of}", "", verdict, "",
             f"{len(results)} checks: {sum(r.passed for r in results)} passed, {len(blocking)} blocking failures, "
             f"{len(warnings)} warnings.", ""]
    if blocking or warnings:
        lines += ["| Dataset | Check | Severity | Observed | Expected |", "|---|---|---|---|---|"]
        lines += [f"| {r.dataset} | {r.check} | {r.severity} | {r.observed} | {r.expected} |" for r in blocking + warnings]
        lines.append("")
    lines += ["<details><summary>Every check</summary>", "", "| Dataset | Check | Result | Observed |", "|---|---|---|---|"]
    lines += [f"| {r.dataset} | {r.check} | {'pass' if r.passed else 'FAIL'} | {r.observed} |" for r in results]
    lines += ["", "</details>", ""]
    return "\n".join(lines)


def alert(results: list[checks.Result], data: Path, as_of: dt.date) -> str:
    blocking = [r for r in results if r.blocks]
    lines = [f"Data contract run BLOCKED for {data.name} on {as_of}: {len(blocking)} checks failed, nothing published.", ""]
    lines += [f"- {r.dataset}: {r.check}: {r.observed} (expected {r.expected})" for r in blocking]
    lines += ["", "Fix the delivery or the source, then rerun. Don't publish by hand around a failed check."]
    return "\n".join(lines) + "\n"


def post(text: str, url: str) -> None:
    body = json.dumps({"text": text}).encode("utf-8")
    request = urllib.request.Request(url, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=20):
        pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("contracts", type=Path)
    parser.add_argument("data", type=Path)
    parser.add_argument("--as-of", type=dt.date.fromisoformat, default=dt.date.today())
    parser.add_argument("--out", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    results = run(load_contracts(args.contracts), args.data, args.as_of)
    stem = f"{args.data.name}-{args.as_of}"
    (args.out / "reports").mkdir(parents=True, exist_ok=True)
    (args.out / "reports" / f"{stem}.md").write_text(report(results, args.data, args.as_of), encoding="utf-8")
    (args.out / "reports" / f"{stem}.json").write_text(json.dumps([asdict(r) for r in results], indent=1),
                                                       encoding="utf-8")
    blocked = any(r.blocks for r in results)
    if blocked:
        text = alert(results, args.data, args.as_of)
        (args.out / "alerts").mkdir(parents=True, exist_ok=True)
        (args.out / "alerts" / f"{stem}.md").write_text(text, encoding="utf-8")
        if os.environ.get("DQC_WEBHOOK_URL"):
            post(text, os.environ["DQC_WEBHOOK_URL"])
    print(("BLOCKED" if blocked else "PUBLISH") + f": {len(results)} checks, "
          f"{sum(r.blocks for r in results)} blocking failures (report: reports/{stem}.md)")
    return 1 if blocked else 0


if __name__ == "__main__":
    raise SystemExit(main())
