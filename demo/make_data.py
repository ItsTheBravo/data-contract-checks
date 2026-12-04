"""Two synthetic deliveries for the demo, seeded: demo/good passes every contract, demo/bad has five faults a real
feed can have. All stores, products and figures are invented.

    python demo/make_data.py

The bad delivery: the latest week only partly loaded, a distribution figure of 104%, a sale for a store that isn't in
the store list, a sales total that no longer matches the sender's control total, and a distribution file two weeks old.
"""
from __future__ import annotations

import csv
import datetime as dt
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
WEEKS = [dt.date(2026, 10, 12) + dt.timedelta(weeks=n) for n in range(8)]     # Mondays to 30 Nov 2026
STORES = [(f"S{n:03d}", f"Store {n:03d}", ["North", "South", "East", "West"][n % 4]) for n in range(1, 31)]
PRODUCTS = [f"P{n:02d}" for n in range(1, 13)]


def write(folder: Path, name: str, header: list[str], rows: list[list]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / name).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def good(seed: int = 3) -> dict[str, tuple[list[str], list[list]]]:
    rng = random.Random(seed)
    sales = []
    for week in WEEKS:
        for store_id, *_ in STORES:
            for product in PRODUCTS:
                units = rng.randint(0, 40)
                sales.append([store_id, week.isoformat(), product, units, round(units * rng.uniform(1.8, 3.2), 2)])
    distribution = [[store_id, week.isoformat(), round(rng.uniform(55, 95), 1)] for week in WEEKS for store_id, *_ in STORES]
    total = round(sum(row[4] for row in sales), 2)
    return {"stores.csv": (["store_id", "store_name", "region"], [list(s) for s in STORES]),
            "store_sales.csv": (["store_id", "week_start", "product_id", "units", "value_eur"], sales),
            "distribution.csv": (["store_id", "week_start", "distribution_pct"], distribution),
            "control_totals.csv": (["dataset_name", "value_eur"], [["store_sales", total]])}


def bad(files: dict) -> dict:
    files = {name: (header, [list(row) for row in rows]) for name, (header, rows) in files.items()}
    header, sales = files["store_sales.csv"]
    latest = WEEKS[-1].isoformat()
    kept = [row for row in sales if row[1] != latest]
    last_week = [row for row in sales if row[1] == latest]
    sales = kept + last_week[: int(len(last_week) * 0.4)]                    # a partial load of the latest week
    sales[5][0] = "S999"                                                      # a store that isn't in the store list
    files["store_sales.csv"] = (header, sales)
    header, distribution = files["distribution.csv"]
    stale = [row for row in distribution if row[1] < WEEKS[-2].isoformat()]  # the last two weeks didn't arrive
    stale[7][2] = 104.0                                                       # an impossible percentage
    files["distribution.csv"] = (header, stale)
    return files                                                              # control total still the full week's


def main() -> None:
    files = good()
    for folder, content in (("good", files), ("bad", bad(files))):
        for name, (header, rows) in content.items():
            write(HERE / folder, name, header, rows)
    print("wrote demo/good and demo/bad")


if __name__ == "__main__":
    main()
