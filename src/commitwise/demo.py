"""Run the measurements and write the page."""
from __future__ import annotations

import json
from importlib import resources
from pathlib import Path

import numpy as np

from .evaluate import HISTORY, chain_check, evaluate, load, parts
from .plan import WEEK, chain, futures_of, level_grid, plan, saving_over, Offer

# Test subscriptions picked by hand to show four different shapes. They are not typical: 3 in 4 are almost flat.
EXAMPLES = [(169, "Busy days, quiet nights"), (11, "Falls after the decision"), (6, "Grows after the decision"), (24, "Steady, then a cut")]


def example(past: np.ndarray, future: np.ndarray, library, name: str) -> dict:
    past = np.round(past, 1)
    profile = past[-WEEK:]
    paths = futures_of(past, library, 200)
    year = chain(paths, 364, np.random.default_rng(0)).reshape(200, 52, 7).mean(2)
    sets = {"short": np.round(paths, 3), "year": np.round(year, 3)}
    levels = level_grid(profile)
    check = {}
    for k, p in sets.items():
        money, use = saving_over(profile, p, levels, 0.62)
        s = money / use.mean()
        i = int(np.argmax(s.mean(0)))
        check[k] = {"level": float(levels[i]), "mean": float(s[:, i].mean()), "odds": float((s[:, i] < -1e-9).mean())}
    real = future.reshape(-1, 24).mean(1)
    return {"name": name, "past": past.tolist(), "paths": {k: v.tolist() for k, v in sets.items()}, "levels": np.round(levels, 4).tolist(), "real": np.round(real, 1).tolist(),
            "future": np.round(future, 1).tolist(), "check": check}


def stretch(test: np.ndarray, library, count: int = 200) -> dict:
    """The same subscriptions with futures of 20 days, and with futures stretched to a year."""
    rows = []
    for u in test[:count]:
        a, b = plan(u[:HISTORY], library, Offer(0.62)), plan(u[:HISTORY], library, Offer(0.62), days=365)
        m = u[HISTORY - WEEK:HISTORY].mean()
        rows.append([x for p in (a, b) for x in (p.levels[p.chosen] / m, p.mean()[p.chosen], p.loss_odds()[p.chosen])])
    r = np.array(rows).mean(0)
    return {"n": len(rows), "short": r[:3].tolist(), "year": r[3:].tolist()}


def pct(x: float, digits: int = 1) -> str:
    return f"{100 * x:.{digits}f}%".replace("-", "\u2212")


def build(out: Path) -> dict:
    use = load()
    library, _, test = parts(use)
    e = evaluate("test")
    e["chain"], e["stretch"] = chain_check(use), stretch(test, library)
    ex = [example(test[i, :HISTORY], test[i, HISTORY:], library, n) for i, n in EXAMPLES]
    names = [("usual advice", "Usual advice: best size for the past 10 days"), ("commitwise", "Commitwise: best average over 200 futures"), ("careful", "Commitwise, careful: at most 10 in 100 lose"),
             ("average", "Commit to average use"), ("lowest hour", "Commit to the lowest hour"), ("hindsight", "Perfect hindsight")]

    def table(part: dict) -> str:
        s = part["strategies"]
        return "".join(f"<tr{' class=us' if k == 'commitwise' else ''}><th>{n}</th><td data-l='Average saving'>{pct(s[k]['saved'])}</td><td data-l='Lost money'>{pct(s[k]['lost'])}</td><td data-l='Worst 5 in 100'>{pct(s[k]['worst'])}</td></tr>" for k, n in names)

    odds = "".join(f"<tr><th>{round(100 * r['from'])} to {round(100 * r['to'])} in 100</th><td data-l='Subscriptions'>{r['n']}</td><td data-l='Said, on average'>{pct(r['said'])}</td><td data-l='Lost money'>{pct(r['happened'])}</td></tr>" for r in e["odds"])
    o, st = e["one year"], e["stretch"]
    a, b = o["strategies"]["commitwise"], o["strategies"]["usual advice"]
    fields = {
        "DATA": json.dumps(ex, separators=(",", ":")), "TABLE": table(o), "MOVING": table(e["moving"]), "ODDS": odds,
        "N": f"{o['n']:,}", "NMOVING": str(e["moving"]["n"]), "LIB": f"{e['library']:,}", "STEADY": pct(e["steady"], 0),
        "A": pct(a["saved"]), "B": pct(b["saved"]), "AW": pct(-a["worst"]), "BW": pct(-b["worst"]),
        "G0": f"{100 * o['gain_range'][0]:.2f}".replace("-", "\u2212"), "G1": f"{100 * o['gain_range'][1]:.2f}",
        "W0": f"{100 * o['worst_gain_range'][0]:.1f}", "W1": f"{100 * o['worst_gain_range'][1]:.1f}", "COVER": pct(o["covered"], 0),
        "SN": str(st["n"]), "S1": pct(st["short"][0], 0), "S2": pct(st["short"][1], 0), "S3": pct(st["short"][2], 0), "Y1": pct(st["year"][0], 0), "Y2": pct(st["year"][1], 0), "Y3": pct(st["year"][2], 0),
    }
    page = resources.files("commitwise.bundled").joinpath("page.html").read_text()
    for k, v in fields.items():
        page = page.replace("{{" + k + "}}", v)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page)
    return e
