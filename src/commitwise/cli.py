from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

from .evaluate import evaluate, load, parts
from .plan import WEEK, Offer, best_for_past, plan


def read_hours(path: str) -> np.ndarray:
    """The last column of a CSV, one row for each hour, oldest first. A first row that is not a number is a heading."""
    values = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for n, row in enumerate(r for r in csv.reader(f) if r):
            try:
                values.append(float(row[-1]))
            except ValueError:
                if n:
                    raise ValueError(f"row {n + 1}: '{row[-1]}' is not a number") from None
    x = np.array(values)
    if not np.isfinite(x).all() or (x < 0).any():
        raise ValueError("use must be zero or more in every hour")
    if len(x) < WEEK:
        raise ValueError(f"{len(x)} hours given, at least {WEEK} are needed")
    return x[len(x) % 24:]


def change(text: str) -> tuple[int, float, float]:
    """DAY:FACTOR or DAY:FACTOR:CHANCE, for example 90:0.5:0.7."""
    v = [float(x) for x in text.split(":")]
    if len(v) not in (2, 3) or v[0] < 0 or v[1] < 0 or not 0 <= (v + [1.0])[2] <= 1:
        raise argparse.ArgumentTypeError("write DAY:FACTOR or DAY:FACTOR:CHANCE, for example 90:0.5:0.7")
    return int(v[0]), v[1], (v + [1.0])[2]


def share(text: str) -> float:
    v = float(text)
    if not 0 < v < 1:
        raise argparse.ArgumentTypeError("write a share between 0 and 1")
    return v


def main() -> None:
    ap = argparse.ArgumentParser(prog="commitwise", description="How much cloud capacity to commit to, with the odds of saving and of wasting money.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo", help="run the measurements and write the page")
    d.add_argument("--out", default="demo/index.html")
    p = sub.add_parser("plan", help="choose a size for your own hourly use")
    p.add_argument("csv", help="one row for each hour, oldest first; the last column is the use")
    p.add_argument("--rate", type=share, required=True, help="price of the commitment as a share of the normal price, for example 0.62")
    p.add_argument("--days", type=int, default=365, help="length of the commitment (default 365; more than 20 is stretched, not checked)")
    p.add_argument("--change", type=change, action="append", default=[], help="planned change, DAY:FACTOR[:CHANCE]; can be repeated")
    p.add_argument("--risk", type=share, default=0.1, help="highest odds of losing money for the careful size (default 0.1)")
    e = sub.add_parser("evaluate", help="measure again on the bundled data, as JSON")
    e.add_argument("--set", choices=("test", "design"), default="test")
    a = ap.parse_args()
    if a.cmd == "evaluate":
        print(json.dumps(evaluate(a.set), indent=1))
    elif a.cmd == "demo":
        from .demo import build
        r = build(Path(a.out))
        o = r["one year"]
        print(f"{o['n']:,} subscriptions kept apart. Size chosen after 10 days, judged on the next 20. Price 62% of normal.")
        for k, name in (("commitwise", "commitwise"), ("careful", "commitwise, careful"), ("usual advice", "usual advice"), ("lowest hour", "lowest hour"), ("hindsight", "perfect hindsight")):
            s = o["strategies"][k]
            print(f"  {name:22} average saving {100 * s['saved']:5.1f}%   lost money {100 * s['lost']:4.1f}%   worst 5 in 100: {100 * s['worst']:+5.1f}%")
        print(f"Average gain over the usual advice: {100 * (o['strategies']['commitwise']['saved'] - o['strategies']['usual advice']['saved']):.2f} points (95% range {100 * o['gain_range'][0]:.2f} to {100 * o['gain_range'][1]:.2f}), so not a clear win.")
        print(f"Worst 5 in 100: better by {100 * o['worst_gain_range'][0]:.1f} to {100 * o['worst_gain_range'][1]:.1f} points.")
        print("Page:", a.out)
    else:
        try:
            history = read_hours(a.csv)
            if a.days < 1:
                raise ValueError("--days must be 1 or more")
            r = plan(history, parts(load())[0], Offer(a.rate), risk=a.risk, changes=a.change, days=a.days)
        except (ValueError, OSError) as x:
            sys.exit(f"commitwise: {x}")
        mean, odds = r.mean(), r.loss_odds()
        usual = int(np.argmin(np.abs(r.levels - best_for_past(history, a.rate))))
        print(f"{len(history)} hours read, average use {history.mean():.1f}. 200 futures of {a.days} days.")
        print(f"{'':24}{'size':>10}{'expected saving':>18}{'1 in 10 below':>16}{'odds of a loss':>17}")
        for name, i in (("best average", r.chosen), ("careful", r.careful), ("best size for the past", usual)):
            print(f"{name:24}{r.levels[i]:10.1f}{100 * mean[i]:17.1f}%{100 * np.quantile(r.savings[:, i], 0.1):15.1f}%{100 * odds[i]:16.0f}%")
        if a.days > 20:
            print("Futures longer than 20 days are joined from shorter ones. That was checked for 20 days, not for a year.")
