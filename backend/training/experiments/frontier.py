"""POD against false-alarm hours: the frontier, its areas, matched operating points and the paired block bootstrap.

Definitions (plan section 3; hours carry their ban weight ``w``, as in ``ml.scoreboards``):

* an hour is *warned* at threshold ``t`` when ``score >= t`` (a higher score is a stronger warning); a *hit* is a warned
  danger hour, a *false alarm* a warned non-danger hour; POD = weighted hits / weighted danger hours; the false-alarm
  rate is weighted false alarms / weighted non-danger hours;
* a frontier is the set of (false-alarm hours, POD) points over a grid of thresholds, from "warn nothing" (0, 0) to
  "warn everything" (all non-danger hours, 1). Between two adjacent points the frontier is linear: the point of a
  mixed rule that flips a coin on the hours in between, which is how a discrete score (50 samples give 51 levels) can
  match a false-alarm count exactly;
* ``pod_at_fa`` reads a frontier at a false-alarm budget; ``fa_at_pod`` reads the budget at which a frontier reaches a
  POD;
* the interval of any statistic is the percentile interval of the moving-block bootstrap over UTC days (blocks of
  7 days; every station-hour of a day moves together; blocks never straddle summers), replicated by ``BlockResampler``
  and paired across methods because every method is read on the same resampled days.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

__all__ = [
    "BlockResampler",
    "Curve",
    "auc_exact",
    "auc_trapezoid",
    "average_precision",
    "build_curve",
    "daily_sums",
    "fa_at_pod",
    "percentile_interval",
    "pod_at_fa",
    "threshold_grid",
]

F64 = NDArray[np.float64]
I64 = NDArray[np.int64]
Bool = NDArray[np.bool_]


def threshold_grid(score: F64, *, max_points: int = 400, include: Sequence[float] = ()) -> F64:
    """Descending thresholds for ``score >= t``: ``+inf`` first, the distinct values (thinned by quantile), ``-inf``
    last.

    A score with at most ``max_points`` distinct finite values keeps every one of them (the frontier is then exact); a
    continuous score is thinned to ``max_points`` quantiles of the rows. ``include`` values are always present (an
    operating point that a rule defines, such as the registered zone edge).

    Raises:
        ValueError: ``score`` has no finite value.
    """
    finite = score[np.isfinite(score)]
    if finite.size == 0:
        raise ValueError("the score has no finite value")
    distinct = np.unique(finite)
    if distinct.size > max_points:
        distinct = np.unique(np.quantile(finite, np.linspace(0.0, 1.0, max_points), method="higher"))
    grid = np.unique(np.concatenate([distinct, np.asarray(include, dtype=np.float64)]))[::-1]
    return np.concatenate([[np.inf], grid, [-np.inf]])


def daily_sums(
    score: F64, danger: Bool, w: F64, day: I64, n_days: int, thresholds: F64, mask: Bool
) -> tuple[F64, F64, F64, F64]:
    """Per-day weighted sums: ``hits[k, d]``, ``fa[k, d]``, ``pos[d]``, ``neg[d]`` for every threshold ``k``.

    Only rows in ``mask`` count; a row with a non-finite score is never warned (it stays a danger or non-danger hour).
    """
    s, d, wt, y = score[mask], day[mask], w[mask], danger[mask]
    pos = np.bincount(d, weights=np.where(y, wt, 0.0), minlength=n_days).astype(np.float64)
    neg = np.bincount(d, weights=np.where(y, 0.0, wt), minlength=n_days).astype(np.float64)
    hits = np.zeros((thresholds.size, n_days))
    fa = np.zeros((thresholds.size, n_days))
    finite = np.isfinite(s)
    for k, t in enumerate(thresholds):
        warned = finite & (s >= t)
        hits[k] = np.bincount(d, weights=np.where(warned & y, wt, 0.0), minlength=n_days)
        fa[k] = np.bincount(d, weights=np.where(warned & ~y, wt, 0.0), minlength=n_days)
    return hits, fa, pos, neg


@dataclass(frozen=True)
class Curve:
    """One method's per-day frontier sums on a threshold grid (``hits``, ``fa``: ``(k, days)``)."""

    thresholds: F64
    hits: F64
    fa: F64


def build_curve(
    score: F64,
    danger: Bool,
    w: F64,
    day: I64,
    n_days: int,
    mask: Bool,
    *,
    max_points: int = 400,
    include: Sequence[float] = (),
) -> tuple[Curve, F64, F64]:
    """The curve of ``score`` and the per-day ``pos`` and ``neg`` sums (thresholds from ``threshold_grid``)."""
    thresholds = threshold_grid(score[mask], max_points=max_points, include=include)
    hits, fa, pos, neg = daily_sums(score, danger, w, day, n_days, thresholds, mask)
    return Curve(thresholds, hits, fa), pos, neg


def _monotone(fa: F64, pod: F64) -> tuple[F64, F64]:
    """The frontier points in threshold order, both coordinates non-decreasing (rounding noise in a replicate removed).

    ``fa`` and ``pod`` come from a descending threshold grid, so they never decrease. Points that share a false-alarm
    value (a run of hits with no new false alarm) are all kept: the frontier steps up there, and a straight line from
    the last point of one run to the first point of the next is the mixed rule between two adjacent thresholds.
    """
    return np.maximum.accumulate(fa), np.maximum.accumulate(pod)


def pod_at_fa(fa: F64, pod: F64, budget: float) -> float:
    """POD of the frontier at ``budget`` false-alarm hours (linear between points, flat beyond the last).

    At a false-alarm value shared by several points the best POD is returned (the last point of the run).
    """
    x, y = _monotone(fa, pod)
    if budget >= x[-1]:
        return float(y[-1])
    j = int(np.searchsorted(x, budget, side="right"))  # first point with more false alarms than the budget
    if j == 0:
        return float(y[0])
    x0, y0, x1, y1 = x[j - 1], y[j - 1], x[j], y[j]
    return float(y0 + (budget - x0) / (x1 - x0) * (y1 - y0))


def fa_at_pod(fa: F64, pod: F64, target: float) -> float:
    """The smallest false-alarm hours at which the frontier reaches ``target`` POD (linear between points).

    NaN when the frontier never reaches ``target``.
    """
    x, y = np.maximum.accumulate(pod), np.maximum.accumulate(fa)
    if target > x[-1] + 1e-12:
        return float("nan")
    j = int(np.searchsorted(x, target, side="left"))  # first point with pod >= target
    if j == 0:
        return float(y[0])
    span = x[j] - x[j - 1]
    if span <= 0.0:
        return float(y[j])
    return float(y[j - 1] + (target - x[j - 1]) / span * (y[j] - y[j - 1]))


def auc_trapezoid(fa: F64, pod: F64, neg_total: float) -> float:
    """Area under POD against false-alarm rate (``fa / neg_total``), trapezoids over the frontier points."""
    x, y = _monotone(fa / neg_total, pod)
    x = np.concatenate([[0.0], x, [1.0]])
    y = np.concatenate([[0.0], y, [1.0]])
    return float(np.sum((x[1:] - x[:-1]) * (y[1:] + y[:-1]) / 2.0))


def average_precision(hits: F64, fa: F64, pos_total: float) -> float:
    """Average precision of a frontier: the sum of precision times the POD gained at each threshold (step form)."""
    order = np.argsort(hits + fa, kind="stable")
    h, f = hits[order], fa[order]
    recall = h / pos_total
    with np.errstate(invalid="ignore", divide="ignore"):
        precision = np.where(h + f > 0, h / (h + f), 1.0)
    gained = np.diff(np.concatenate([[0.0], recall]))
    return float(np.sum(gained * precision))


def auc_exact(score: F64, danger: Bool, w: F64) -> float:
    """Weighted ROC AUC by pairs: P(score of a danger hour > score of a non-danger hour), ties count half."""
    pos_scores, pos_w = score[danger], w[danger]
    neg_scores, neg_w = score[~danger], w[~danger]
    order = np.argsort(neg_scores, kind="stable")
    neg_sorted, cum = neg_scores[order], np.concatenate([[0.0], np.cumsum(neg_w[order])])
    below = cum[np.searchsorted(neg_sorted, pos_scores, side="left")]
    upto = cum[np.searchsorted(neg_sorted, pos_scores, side="right")]
    return float(np.sum(pos_w * (below + 0.5 * (upto - below))) / (pos_w.sum() * neg_w.sum()))


class BlockResampler:
    """Moving-block bootstrap over days, replicated from ``ml.bootstrap`` (same blocks, same draws for one seed).

    ``season_days`` lists the number of consecutive days of each season (blocks are circular inside a season and never
    straddle two). ``counts[b, d]`` is how often day ``d`` (seasons concatenated in order) is drawn in replicate ``b``,
    so the replicate sums of any ``(days, columns)`` matrix are ``counts @ matrix``.
    """

    def __init__(self, season_days: Sequence[int], *, block_days: int, n_boot: int, seed: int) -> None:
        rng = np.random.default_rng(seed)
        offsets = np.arange(block_days)
        total = int(sum(season_days))
        counts = np.zeros((n_boot, total), dtype=np.float64)
        begin = 0
        for length in season_days:
            n_blocks = math.ceil(length / block_days)
            starts = rng.integers(0, length, size=(n_boot, n_blocks))
            picked = (starts[:, :, None] + offsets[None, None, :]) % length
            rows = picked.reshape(n_boot, n_blocks * block_days)[:, :length]
            for b in range(n_boot):
                counts[b, begin : begin + length] += np.bincount(rows[b], minlength=length)
            begin += length
        self.counts = counts
        self.n_boot = n_boot
        self.n_days = total

    def sums(self, matrix: F64) -> F64:
        """Replicate sums of a ``(days, columns)`` matrix: ``(n_boot, columns)``."""
        if matrix.shape[0] != self.n_days:
            raise ValueError(f"the matrix has {matrix.shape[0]} days, the resampler {self.n_days}")
        return np.asarray(self.counts @ matrix, dtype=np.float64)


def percentile_interval(values: F64, level: float = 0.95) -> tuple[float, float]:
    """The percentile interval of replicate values, NaN replicates dropped."""
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return float("nan"), float("nan")
    tail = 100.0 * (1.0 - level) / 2.0
    lo, hi = np.percentile(finite, [tail, 100.0 - tail])
    return float(lo), float(hi)
