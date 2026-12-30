"""Decide after 10 days for subscriptions that were kept apart, and compare with the 20 days that really followed."""
from __future__ import annotations

from importlib import resources

import numpy as np

from .plan import WEEK, Offer, best_for_past, chain, futures_of, make_library, plan, real_saving, saving_over

HISTORY = 240
SEED = 19


def eligible(use: np.ndarray) -> np.ndarray:
    """At least 8 cores on average, and some use on each of the last 7 days before the decision."""
    days = use[:, HISTORY - WEEK:HISTORY].reshape(len(use), 7, 24).mean(2)
    return (use[:, :HISTORY].mean(1) >= 8) & (days > 0).all(1)


def split(n: int) -> np.ndarray:
    """0: library of futures, 1: design, 2: test."""
    return np.random.default_rng(SEED).choice(3, size=n, p=[0.6, 0.15, 0.25])


def load() -> np.ndarray:
    """Cores in use, one row per subscription and one column per hour, for the eligible subscriptions."""
    with resources.as_file(resources.files("commitwise.bundled").joinpath("usage.npz")) as f:
        z = np.load(f)
        change = z["change"].astype(np.float64)
    return np.cumsum(change, axis=1) / 10


def parts(use: np.ndarray):
    s = split(len(use))
    return make_library(use[s == 0], HISTORY), use[s == 1], use[s == 2]


def judge(use: np.ndarray, library, rate: float, futures: int = 200, risk: float = 0.1) -> dict:
    """Savings are per hour and divided by the cost in the week before the decision, so each subscription counts the same."""
    n, future = len(use), use[:, HISTORY:]
    size = {k: np.zeros(n) for k in ("commitwise", "careful", "usual advice", "lowest hour", "average", "hindsight")}
    odds, low, high = np.zeros(n), np.zeros(n), np.zeros(n)
    for i in range(n):
        past = use[i, :HISTORY]
        p = plan(past, library, Offer(rate), futures, risk)
        usual = best_for_past(past, rate)
        size["commitwise"][i], size["careful"][i], size["usual advice"][i] = p.levels[p.chosen], p.levels[p.careful], usual
        size["lowest hour"][i], size["average"][i], size["hindsight"][i] = past.min(), past.mean(), best_for_past(future[i], rate)
        money = p.savings[:, int(np.argmin(np.abs(p.levels - usual)))]
        odds[i], (low[i], high[i]) = (money < -1e-9).mean(), np.quantile(money * p.base, [0.1, 0.9])
    level = use[:, HISTORY - WEEK:HISTORY].mean(1)
    saved = {k: np.array([real_saving(f, x, rate) for f, x in zip(future, c)]) / level for k, c in size.items()}
    usual = saved["usual advice"] * level
    return {"n": n, "rate": rate, "saved": saved, "odds": odds, "lost": usual < -1e-9, "covered": float(((usual >= low - 1e-6) & (usual <= high + 1e-6)).mean()),
            "level": level, "future": future.mean(1), "steady": past_swing(use) < 0.02}


def past_swing(use: np.ndarray) -> np.ndarray:
    week = use[:, HISTORY - WEEK:HISTORY]
    return week.std(1) / week.mean(1)


def worst(saved: np.ndarray, share: float = 0.05) -> float:
    """Average of the worst 5 in 100."""
    return float(np.sort(saved)[: max(1, round(len(saved) * share))].mean())


def summary(j: dict, rounds: int = 2000) -> dict:
    out = {k: {"saved": float(v.mean()), "lost": float((v < -1e-9).mean()), "worst": worst(v), "saved_by_cost": float((v * j["level"]).sum() / j["future"].sum())} for k, v in j["saved"].items()}
    rng, a, b = np.random.default_rng(SEED), j["saved"]["commitwise"], j["saved"]["usual advice"]
    d = np.array([(a[i].mean() - b[i].mean(), worst(a[i]) - worst(b[i])) for i in (rng.integers(0, j["n"], j["n"]) for _ in range(rounds))])
    return {"n": j["n"], "rate": j["rate"], "strategies": out, "covered": j["covered"],
            "gain_range": np.quantile(d[:, 0], [0.025, 0.975]).tolist(), "worst_gain_range": np.quantile(d[:, 1], [0.025, 0.975]).tolist()}


def reliability(odds: np.ndarray, lost: np.ndarray, edges=(0, 0.02, 0.05, 0.1, 0.2, 1.01)) -> list[dict]:
    """In groups by the odds that were given: how often money was really lost."""
    rows = []
    for a, b in zip(edges, edges[1:]):
        m = (odds >= a) & (odds < b)
        if m.any():
            rows.append({"from": a, "to": min(b, 1), "n": int(m.sum()), "said": float(odds[m].mean()), "happened": float(lost[m].mean())})
    return rows


def chain_check(use: np.ndarray, rate: float = 0.62) -> dict:
    """Joining two 10-day futures into one of 20 days: are the odds as good as with real 20-day futures?"""
    s = split(len(use))
    short = make_library(use[s == 0][:, :HISTORY + 240], HISTORY)
    test, rng, odds, lost = use[s == 2], np.random.default_rng(SEED), [], []
    for u in test:
        past, size = u[:HISTORY], best_for_past(u[:HISTORY], rate)
        paths = chain(futures_of(past, short, 200), 20, rng)
        money, _ = saving_over(past[-WEEK:], paths, np.array([size]), rate)
        odds.append((money[:, 0] < -1e-9).mean())
        lost.append(real_saving(u[HISTORY:], size, rate) < -1e-9)
    return {"said": float(np.mean(odds)), "happened": float(np.mean(lost)), "groups": reliability(np.array(odds), np.array(lost))}


def evaluate(which: str = "test") -> dict:
    use = load()
    library, design, test = parts(use)
    chosen = test if which == "test" else design
    out = {"library": len(library.paths), "steady": float((past_swing(chosen) < 0.02).mean())}
    for name, rate in (("one year", 0.62), ("savings plan", 0.69), ("three years", 0.40)):
        j = judge(chosen, library, rate)
        out[name] = summary(j)
        if name == "one year":
            out["odds"] = reliability(j["odds"], j["lost"])
            moving = {**j, "n": int((~j["steady"]).sum()), "saved": {k: v[~j["steady"]] for k, v in j["saved"].items()}, "level": j["level"][~j["steady"]], "future": j["future"][~j["steady"]]}
            out["moving"] = summary(moving)
    return out
