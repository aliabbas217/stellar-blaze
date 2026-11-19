"""The TWL solver over many rows, spread over processes (the solver is single-threaded numpy).

``forward_effective`` (the product's own function: margin, then the cap) is called unchanged in each worker on a slice
of the rows; only the slicing and the process pool are new. Rows of one station stay together in a slice is not
required (``forward_effective`` solves station by station inside a slice), so slices are plain row ranges.
"""

from concurrent.futures import ProcessPoolExecutor
from itertools import pairwise
from typing import Final

import numpy as np
import polars as pl

from stellar_blaze.domain.config.runtime import EffectiveParams
from stellar_blaze.domain.physics.types import F64
from stellar_blaze.domain.risk.levels import Zone, ZoneEdges, zone_of
from stellar_blaze.domain.rules.ruleset import Ruleset
from stellar_blaze.ml.twl_rows import forward_effective, raw_twl

__all__ = ["exceed_share", "parallel_effective", "parallel_raw_twl"]

_MIN_ROWS_PER_SLICE: Final = 500


def _slice_job(args: tuple[pl.DataFrame, F64, Ruleset, EffectiveParams]) -> F64:
    frame, samples, ruleset, params = args
    return forward_effective(frame, samples, ruleset=ruleset, params=params)


def parallel_effective(
    frame: pl.DataFrame, samples: F64, ruleset: Ruleset, params: EffectiveParams, *, workers: int = 8
) -> F64:
    """Effective TWL ``(rows, n)`` of joint samples ``(rows, n, 3)``, computed in ``workers`` processes.

    Identical to ``forward_effective(frame, samples, ...)`` row by row (a row's value does not depend on the other
    rows).
    """
    rows = frame.height
    n_slices = max(1, min(workers, rows // _MIN_ROWS_PER_SLICE))
    if n_slices == 1:
        return forward_effective(frame, samples, ruleset=ruleset, params=params)
    bounds = np.linspace(0, rows, n_slices + 1).astype(int)
    jobs = [
        (frame.slice(int(a), int(b - a)), np.ascontiguousarray(samples[a:b]), ruleset, params)
        for a, b in pairwise(bounds)
    ]
    with ProcessPoolExecutor(max_workers=n_slices) as pool:
        parts = list(pool.map(_slice_job, jobs))
    return np.concatenate(parts, axis=0)


def _raw_job(frame: pl.DataFrame) -> F64:
    return raw_twl(frame, "fc_t_c", "fc_td_c", "fc_wind_ms", "fc_sw_wm2", "fc_direct_wm2", "fc_pressure_hpa")


def parallel_raw_twl(frame: pl.DataFrame, *, workers: int = 8) -> F64:
    """The raw forecast TWL (no margin, no cap) of every gold row of ``frame``, in ``workers`` processes."""
    rows = frame.height
    n_slices = max(1, min(workers, rows // _MIN_ROWS_PER_SLICE))
    if n_slices == 1:
        return _raw_job(frame)
    bounds = np.linspace(0, rows, n_slices + 1).astype(int)
    jobs = [frame.slice(int(a), int(b - a)) for a, b in pairwise(bounds)]
    with ProcessPoolExecutor(max_workers=n_slices) as pool:
        parts = list(pool.map(_raw_job, jobs))
    return np.concatenate(parts)


def exceed_share(effective: F64, edges: ZoneEdges) -> tuple[F64, F64]:
    """``(share, n_finite)`` per row: the share of finite samples in the High or Red zone, NaN where none is finite."""
    zones = zone_of(effective, edges)
    finite = zones >= 0
    n = finite.sum(axis=1).astype(np.float64)
    high = ((zones >= int(Zone.HIGH)) & finite).sum(axis=1).astype(np.float64)
    share = np.divide(high, n, out=np.full(n.shape, np.nan), where=n > 0)
    return share, n
