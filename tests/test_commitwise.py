import subprocess
import sys

import numpy as np
import pytest

from commitwise.cli import change, read_hours
from commitwise.evaluate import HISTORY, judge, load, parts, split
from commitwise.plan import Library, Offer, best_for_past, chain, features, make_library, plan, real_saving, saving_over, used_share, with_change

RNG = np.random.default_rng(1)


@pytest.fixture(scope="module")
def data():
    use = load()
    return (use, *parts(use))


def flat_library(paths):
    return Library(np.zeros((len(paths), 4)), np.asarray(paths, dtype=float))


# 1. The money is right
def test_used_share_matches_hour_by_hour_sum():
    p = RNG.gamma(2, 50, 168)
    x = np.array([0, 1, p.min(), 77.7, p.max(), 5000])
    assert np.allclose(used_share(p, x), [np.minimum(p, v).mean() for v in x])


def test_saving_matches_a_direct_simulation():
    p, paths, levels = RNG.gamma(2, 50, 168), RNG.uniform(0, 2, (5, 20)), np.array([0.0, 40, 120])
    paths[0, 5:] = 0                                    # a future in which everything is switched off
    money, use = saving_over(p, paths, levels, 0.6)
    for i, path in enumerate(paths):
        hours = np.outer(path, p).ravel()
        assert np.allclose(money[i], [np.minimum(hours, x).mean() - 0.6 * x for x in levels], atol=1e-6)
        assert use[i] == pytest.approx(hours.mean())


@pytest.mark.parametrize("rate", [0.31, 0.4, 0.5, 0.62, 0.69, 0.95])
def test_usual_advice_is_the_true_best_for_the_past(rate):
    for n in (168, 240, 480):
        h = np.round(RNG.gamma(1.5, 30, n), 1)
        assert real_saving(h, best_for_past(h, rate), rate) == pytest.approx(max(real_saving(h, x, rate) for x in [0, *h]))


# 2. Uncertainty changes the advice
def test_risk_of_a_shutdown_lowers_the_careful_size():
    h = np.full(240, 100.0) + np.tile(np.r_[np.zeros(12), np.full(12, 20.0)], 10)
    safe = plan(h, flat_library(np.ones((200, 20))), Offer(0.62))
    paths = np.ones((200, 20))
    paths[:60, 2:] = 0.3
    risky = plan(h, flat_library(paths), Offer(0.62))
    assert safe.levels[safe.careful] == pytest.approx(100, abs=3) and safe.loss_odds()[safe.careful] == 0
    assert risky.levels[risky.careful] < 60 and risky.loss_odds()[risky.careful] <= 0.1


def test_dead_service_gets_no_commitment():
    p = plan(np.full(240, 50.0), flat_library(np.zeros((200, 20))), Offer(0.62))
    assert p.levels[p.chosen] == 0 and p.mean()[p.chosen] == 0


# 3. Planned changes
def test_planned_change_hits_the_right_days_and_share():
    c = with_change(np.ones((200, 20)), 10, 0.5, 0.25)
    assert (c[:, :10] == 1).all() and (c[:, 10:] == 0.5).all(1).sum() == 50
    assert (with_change(np.ones((9, 5)), 0, 0.0, 0.0) == 1).all()


def test_planned_move_lowers_the_size(data):
    use, library, _, test = data
    h = test[0, :HISTORY]
    a, b = plan(h, library, Offer(0.62)), plan(h, library, Offer(0.62), changes=[(5, 0.2, 1.0)])
    assert b.levels[b.chosen] < 0.5 * a.levels[a.chosen]


# 4. No looking ahead, and no mixing of the sets
def test_plan_does_not_depend_on_the_future(data):
    use, library, _, test = data
    small, changed = test[:20].copy(), test[:20].copy()
    changed[:, HISTORY:] = 0
    a, b = judge(small, library, 0.62), judge(changed, library, 0.62)
    assert (a["odds"] == b["odds"]).all() and (b["saved"]["commitwise"] <= 0).all()


def test_sets_are_apart_and_library_is_scaled(data):
    use, library, design, test = data
    assert len(library.paths) + len(design) + len(test) == len(use) == 4435
    assert (np.bincount(split(len(use))) == [len(library.paths), len(design), len(test)]).all()
    lib = make_library(np.r_[[np.full(720, 8.0)], [np.r_[np.full(240, 10.0), np.full(480, 5.0)]]], HISTORY)
    assert np.allclose(lib.paths, [[1.0] * 20, [0.5] * 20])


# 5. Longer futures
def test_chain_keeps_shutdowns_and_carries_the_level():
    paths = np.tile([0.5] * 20, (30, 1))
    assert np.allclose(chain(paths, 45, np.random.default_rng(0))[0], [0.5] * 20 + [0.25] * 20 + [0.125] * 5)
    paths = np.vstack([np.zeros((10, 20)), np.ones((10, 20))])
    out = chain(paths, 60, np.random.default_rng(0))
    assert out.shape == (20, 60) and (out[:, 40:].sum(1) > 0).sum() <= (out[:, :20].sum(1) > 0).sum()


# 6. The bundled data gives the published result in kind
def test_worst_cases_improve_on_kept_apart_data(data):
    use, library, _, test = data
    s = judge(test, library, 0.62)["saved"]
    tail = lambda v: np.sort(v)[:55].mean()
    assert tail(s["commitwise"]) > tail(s["usual advice"])
    assert all((s["hindsight"] >= v - 1e-9).all() for v in s.values())


# Input
def test_reading_a_csv(tmp_path):
    f = tmp_path / "u.csv"
    f.write_text("time,cores\n" + "".join(f"{i},{i % 5}\n" for i in range(170)))
    assert len(read_hours(str(f))) == 168
    for bad in ("x,1\n" * 20, "h\n" + "1\n" * 200 + "oops\n", "1\n" * 200 + "-3\n", "1\n" * 200 + "nan\n"):
        f.write_text(bad)
        with pytest.raises(ValueError):
            read_hours(str(f))


def test_change_argument():
    assert change("90:0.5") == (90, 0.5, 1.0) and change("3:0:0.2") == (3, 0.0, 0.2)
    for bad in ("90", "90:0.5:2"):
        with pytest.raises(Exception):
            change(bad)


def test_command_line_plan(tmp_path):
    f = tmp_path / "u.csv"
    f.write_text("cores\n" + "100\n" * 240)
    out = subprocess.run([sys.executable, "-c", "from commitwise.cli import main; main()", "plan", str(f), "--rate", "0.62"], capture_output=True, text=True)
    assert out.returncode == 0 and "best average" in out.stdout and "not for a year" in out.stdout
    f.write_text("0\n" * 240)
    out = subprocess.run([sys.executable, "-c", "from commitwise.cli import main; main()", "plan", str(f), "--rate", "0.62"], capture_output=True, text=True)
    assert out.returncode == 1 and "some use in the last week" in out.stderr


def test_features_are_finite_for_odd_histories():
    assert np.isfinite(features(np.vstack([np.r_[np.zeros(200), np.ones(40)], np.full(240, 1e6)]))).all()
