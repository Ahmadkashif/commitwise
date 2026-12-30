"""Simulate possible futures for one usage history, and score every size of commitment on them."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

WEEK = 168


@dataclass(frozen=True)
class Offer:
    """A commitment: pay `rate` of the normal price for every hour of the term, used or not."""
    rate: float


@dataclass
class Library:
    """Real usage of others: how their daily level moved after the moment of decision."""
    features: np.ndarray        # one row per series
    paths: np.ndarray           # daily level after the decision, divided by the level in the week before


@dataclass
class Plan:
    levels: np.ndarray          # sizes of commitment, in the unit of the history
    savings: np.ndarray         # futures x levels: saving as a share of the cost without a commitment, on expected use
    base: float                 # average use in the simulated futures
    chosen: int
    careful: int

    def mean(self) -> np.ndarray:
        return self.savings.mean(0)

    def loss_odds(self) -> np.ndarray:
        return (self.savings < -1e-9).mean(0)


def features(history: np.ndarray) -> np.ndarray:
    """Four plain facts about each history: size, hourly swing, change over the period, day to day swing."""
    h = np.atleast_2d(np.asarray(history, dtype=float))
    days = h[:, :h.shape[1] // 24 * 24].reshape(len(h), -1, 24).mean(2)
    last = np.maximum(h[:, -WEEK:].mean(1), 1e-9)
    n = max(1, days.shape[1] - 7)
    first = np.maximum(days[:, :n].mean(1), 1e-3 * last)
    return np.column_stack([
        0.1 * np.log(last),
        np.sqrt(h[:, -WEEK:].std(1) / last),
        np.clip(np.log(last / first), -2, 2),
        np.sqrt(np.abs(np.diff(days[:, -8:], axis=1)).mean(1) / last),
    ])


def make_library(use: np.ndarray, history: int) -> Library:
    """`use` holds one series per row, by hour. The first `history` hours are what was known."""
    past, future = use[:, :history], use[:, history:]
    level = np.maximum(past[:, -WEEK:].mean(1), 1e-9)
    days = future[:, :future.shape[1] // 24 * 24].reshape(len(use), -1, 24).mean(2)
    return Library(features(past), days / level[:, None])


def nearest(library: Library, row: np.ndarray, count: int) -> np.ndarray:
    d = ((library.features - row) ** 2).sum(1)
    return np.argsort(d, kind="stable")[:count]


def futures_of(history: np.ndarray, library: Library, count: int) -> np.ndarray:
    return library.paths[nearest(library, features(history)[0], count)]


def chain(paths: np.ndarray, days: int, rng: np.random.Generator) -> np.ndarray:
    """Longer futures: join random pieces end to end. Each piece starts from the level at which the last one ended."""
    pieces, at = [], np.ones(len(paths))
    while sum(p.shape[1] for p in pieces) < days:
        piece = paths[rng.permutation(len(paths))] * at[:, None]
        pieces.append(piece)
        at = piece[:, -7:].mean(1)
    return np.concatenate(pieces, axis=1)[:, :days]


def used_share(profile: np.ndarray, x: np.ndarray) -> np.ndarray:
    """Average of min(profile, x): how much of a commitment of size x is used over this week."""
    p = np.sort(profile)
    n = len(p)
    under = np.concatenate([[0.0], np.cumsum(p)])
    k = np.searchsorted(p, x)
    return (under[k] + (n - k) * x) / n


def saving_over(profile: np.ndarray, paths: np.ndarray, levels: np.ndarray, rate: float) -> tuple[np.ndarray, np.ndarray]:
    """Money saved per hour for each future (row) and level (column), and the average use of each future."""
    r = np.maximum(paths, 1e-9)[:, :, None]
    used = (r * used_share(profile, levels[None, None, :] / r)).mean(1)
    return used - rate * levels[None, :], paths.mean(1) * profile.mean()


def with_change(paths: np.ndarray, day: int, factor: float, chance: float = 1.0) -> np.ndarray:
    """A planned change: from `day` on, use is multiplied by `factor`, in this share of the futures."""
    out = paths.copy()
    n = round(chance * len(out))
    out[np.linspace(0, len(out) - 1, n).round().astype(int) if n else [], day:] *= factor
    return out


def level_grid(profile: np.ndarray, count: int = 61) -> np.ndarray:
    return np.unique(np.concatenate([[0.0], np.quantile(profile, np.linspace(0, 1, count // 3)), np.linspace(0, 1.5 * profile.max(), count)]))


def plan(history: np.ndarray, library: Library, offer: Offer, futures: int = 200, risk: float = 0.1, changes=(), days: int | None = None) -> Plan:
    """The size with the best average saving, and the best size whose odds of losing money are at most `risk`."""
    history = np.asarray(history, dtype=float)
    if len(history) < WEEK or history[-WEEK:].mean() <= 0:
        raise ValueError("the history needs at least 168 hours, and some use in the last week")
    profile = history[-WEEK:]
    paths = futures_of(history, library, futures)
    if days:
        paths = chain(paths, days, np.random.default_rng(0))
    for c in changes:
        paths = with_change(paths, *c)
    if paths.shape[1] > 60:                 # weekly averages are enough for long futures, and much faster
        weeks = paths.shape[1] // 7
        paths = np.stack([part.mean(1) for part in np.array_split(paths, weeks, axis=1)], axis=1)
    levels = level_grid(profile)
    money, use = saving_over(profile, paths, levels, offer.rate)
    base = max(use.mean(), 1e-9)
    s = money / base
    mean, odds = s.mean(0), (s < -1e-9).mean(0)
    best = int(np.argmax(mean))
    ok = np.flatnonzero(odds <= risk)
    return Plan(levels, s, base, best, int(ok[np.argmax(mean[ok])]))


def best_for_past(history: np.ndarray, rate: float) -> float:
    """The usual advice: the size that would have been cheapest over the period you can see.

    Each extra unit pays off if it was in use for more than `rate` of the time, so this is one of the sorted hours.
    """
    p = np.sort(history)
    n = len(p)
    return float(p[max(0, int(np.ceil(n * (1 - rate) - 1e-9)) - 1)])


def real_saving(future: np.ndarray, level, rate: float):
    """Money saved per hour in what really happened."""
    return np.minimum(np.asarray(future), level).mean(-1) - rate * level
