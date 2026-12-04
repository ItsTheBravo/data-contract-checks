# Data contract checks: stop before publishing a wrong number

[![ci](https://github.com/ItsTheBravo/data-contract-checks/actions/workflows/ci.yml/badge.svg)](https://github.com/ItsTheBravo/data-contract-checks/actions/workflows/ci.yml) [![Runs from a clean clone](https://github.com/ItsTheBravo/data-contract-checks/actions/workflows/run-from-clone.yml/badge.svg)](https://github.com/ItsTheBravo/data-contract-checks/actions/workflows/run-from-clone.yml)

Feeds arrive late, half-loaded or simply wrong, and a report built on a bad feed looks just as confident as one built on a
good one. This small framework checks each delivery against a written contract before anything is published. If a
blocking check fails, nothing is published, and a report and an alert say exactly why. All data is synthetic.

## Approach

- **A contract per dataset** ([contracts/](contracts/)), in YAML. It sets out the columns and their types, required fields,
  value ranges, unique keys and freshness. It also covers row counts (including "the latest week is complete"),
  references to other datasets, and reconciliation against the sender's control totals.
- **One run, one decision.** `python -m dqc.run` checks every dataset and writes a report (Markdown and JSON). It exits
  1 on a block, so a scheduler or a CI job stops there.
- **Alerts.** A block also writes an alert. If `DQC_WEBHOOK_URL` is set, it posts the alert to a Teams or Slack
  incoming webhook.
- **Severity.** `error` blocks; `warn` is reported only. Nothing in the data is ever changed.

## What a block looks like

The demo's bad delivery has five faults a real feed can have. The run blocks it for exactly those five
([full report](docs/example-blocked-run.md)):

| Dataset | Check | Observed | Expected |
|---|---|---|---|
| distribution | range distribution_pct | 1 outside, e.g. 104 | 0 to 100 |
| distribution | freshness week_start | latest 2026-11-16 (18 days old) | at most 9 days old on 2026-12-04 |
| store_sales | latest week_start complete | 144 rows, 40% of the period before | at least 90% of the period before |
| store_sales | store_id in stores | 1 unknown, e.g. S999 | every value in stores |
| store_sales | sales value matches the feed's control total | 131,210.61 against 141,052.52 (6.98% apart) | within 0.5% |

The good delivery passes all 30 checks and publishes.

## How it was tested

- 10 tests. Each check is tried on hand-sized tables. The good delivery publishes. The bad one is blocked for exactly its
  five faults and writes an alert. The webhook fires only when one is configured.
- CI also runs both demo deliveries and fails if the bad one isn't blocked.

## Where the rule comes from

My weekly scorecard build works the same way. Each Monday it checks 80 of 80 distribution figures in each deck against
the dashboard, and any difference stops publication ([scorecard-builder](https://github.com/ItsTheBravo/scorecard-builder)).
This repository is that rule as a small, reusable tool.

## How to run it

You need Git and Python 3.12.

**Windows (PowerShell)**
```powershell
git clone https://github.com/ItsTheBravo/data-contract-checks.git
cd data-contract-checks
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt pytest
python demo/make_data.py
python -m pytest -q
python -m dqc.run contracts demo/good --as-of 2026-12-04    # PUBLISH, exit 0
python -m dqc.run contracts demo/bad --as-of 2026-12-04     # BLOCKED, exit 1, and an alert in alerts/
```
If PowerShell blocks `Activate.ps1`, skip it and type `.venv\Scripts\python` in place of `python`.

**macOS**
```bash
git clone https://github.com/ItsTheBravo/data-contract-checks.git
cd data-contract-checks
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt pytest
python demo/make_data.py
python -m pytest -q
python -m dqc.run contracts demo/good --as-of 2026-12-04
python -m dqc.run contracts demo/bad --as-of 2026-12-04
```

Reports go to `reports/` and alerts to `alerts/`. The `run-from-clone` workflow runs these steps on Windows and macOS
whenever this section or the requirements change.

## What this proves

- The "stop rather than publish a wrong number" rule as a reusable tool: contracts, a gate, a report and an alert.
- Checks that catch real feed faults: partial loads, stale files, impossible values, unknown keys and totals that don't
  reconcile.
- Built for automation: exit codes a scheduler or CI can act on, and both outcomes tested in CI.

Built with GitHub Copilot.
