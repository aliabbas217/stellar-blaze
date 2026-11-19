"""Brier score, expected calibration error and reliability bins of a danger-hour probability, weighted by ban weight.

Hours carry their ban weight ``w`` (``ml.scoreboards.ban_weights``), like every count of the scoreboard. The bins are
the pre-registered reliability edges (``PREREGISTERED_RELIABILITY_EDGES``: centered on 0.1 ... 0.9 with half-width end
bins). A bin with fewer than 50 forecasts (rows, not weight) is *hollow*: it is listed but never quoted. ECE is the
weight-share-weighted mean of ``|observed frequency - mean forecast|`` over ALL bins (hollow ones included, so the
figure does not depend on which bins happen to be thin); ``hollow_share`` says how much of the weight sits in hollow
bins.
"""

from typing import Final

import numpy as np
from numpy.typing import NDArray

from stellar_blaze.ml.metrics import PREREGISTERED_RELIABILITY_EDGES

__all__ = [
    "EDGES",
    "MIN_BIN_ROWS",
    "brier_weighted",
    "ece_from_sums",
    "ece_weighted",
    "reliability_table",
    "sums_matrix",
]

F64 = NDArray[np.float64]
EDGES: Final = np.asarray(PREREGISTERED_RELIABILITY_EDGES, dtype=np.float64)
MIN_BIN_ROWS: Final = 50
N_BINS: Final = len(EDGES) - 1


def _bin(p: F64) -> NDArray[np.intp]:
    index = np.searchsorted(EDGES, p, side="right").astype(np.intp) - 1
    return np.asarray(np.minimum(index, N_BINS - 1), dtype=np.intp)


def brier_weighted(p: F64, y: NDArray[np.bool_], w: F64) -> float:
    """Weighted Brier score ``sum(w (p - y)^2) / sum(w)``."""
    return float(np.sum(w * (p - y.astype(np.float64)) ** 2) / np.sum(w))


def sums_matrix(p: F64, y: NDArray[np.bool_], w: F64, day: NDArray[np.int64], n_days: int) -> F64:
    """Per-day weighted sums for ECE and Brier: ``(n_days, 3 * N_BINS + 1)``.

    Columns: weight, weight times p and weight times y for each bin, then the weighted squared error (Brier
    numerator). Row counts per bin are needed for hollow bins and are returned by ``reliability_table`` instead.
    """
    b = _bin(p)
    out = np.zeros((n_days, 3 * N_BINS + 1))
    yf = y.astype(np.float64)
    for k in range(N_BINS):
        sel = b == k
        out[:, k] = np.bincount(day[sel], weights=w[sel], minlength=n_days)
        out[:, N_BINS + k] = np.bincount(day[sel], weights=(w * p)[sel], minlength=n_days)
        out[:, 2 * N_BINS + k] = np.bincount(day[sel], weights=(w * yf)[sel], minlength=n_days)
    out[:, -1] = np.bincount(day, weights=w * (p - yf) ** 2, minlength=n_days)
    return out


def ece_from_sums(sums: F64) -> tuple[float, float]:
    """``(ece, brier)`` from the column sums of ``sums_matrix``."""
    weight, wp, wy = sums[:N_BINS], sums[N_BINS : 2 * N_BINS], sums[2 * N_BINS : 3 * N_BINS]
    total = float(weight.sum())
    if total <= 0.0:
        return float("nan"), float("nan")
    occupied = weight > 0
    gap = np.zeros(N_BINS)
    gap[occupied] = np.abs(wy[occupied] / weight[occupied] - wp[occupied] / weight[occupied])
    return float(np.sum(weight / total * gap)), float(sums[-1] / total)


def ece_weighted(p: F64, y: NDArray[np.bool_], w: F64) -> float:
    """Weighted expected calibration error of probabilities ``p`` against outcomes ``y`` (see the module docstring)."""
    day = np.zeros(p.shape[0], dtype=np.int64)
    return ece_from_sums(sums_matrix(p, y, w, day, 1).sum(axis=0))[0]


def reliability_table(p: F64, y: NDArray[np.bool_], w: F64) -> list[dict[str, float | int | bool | None]]:
    """The reliability table: per bin the rows, the weight, the mean forecast and the observed frequency."""
    b = _bin(p)
    rows: list[dict[str, float | int | bool | None]] = []
    for k in range(N_BINS):
        sel = b == k
        n = int(sel.sum())
        weight = float(w[sel].sum())
        rows.append(
            {
                "bin_lo": float(EDGES[k]),
                "bin_hi": float(EDGES[k + 1]),
                "n": n,
                "weight": weight,
                "mean_p": float(np.sum(w[sel] * p[sel]) / weight) if weight > 0 else None,
                "obs_freq": float(np.sum(w[sel] * y[sel]) / weight) if weight > 0 else None,
                "hollow": n < MIN_BIN_ROWS,
            }
        )
    return rows
