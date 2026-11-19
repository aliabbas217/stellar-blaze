"""D1 (plan amendment 3): where the false-alarm hours of a method come from. Descriptive; no gate, no candidate.

For each scope (OMAA, the 8 airports), lead and method, the method is read at the two budgets of the plan (balanced: the
false-alarm hours of C0 at margin 7; protective: the false-alarm hours at which C0 first reaches POD 0.90), at the
loosest threshold whose false-alarm hours do not exceed the budget (no coin flip). For the false-alarm hours (weighted
by the ban weight):

* the distance of the truth effective TWL above the High-zone edge (115 W/m2): bins below 5, 5-10, 10-20, above 20;
* the share inside a run of warned hours of length 1 (consecutive worked hours of one station, summer, lead and day)
  against runs of two or more;
* the share within one hour of a true danger hour of the same station and day (a timing slip);
* the share on station-days with no danger hour at all;
* the split by UTC hour and by month.
"""

from collections.abc import Mapping, Sequence
from typing import Final

import numpy as np
import polars as pl

from stellar_blaze.domain.risk.twl_samples import effective_twl
from stellar_blaze.ml.twl_rows import frozen_withdrawal
from training.experiments.common import log
from training.experiments.events import Frozen

__all__ = [
    "BINS",
    "add_truth_distance",
    "budgets",
    "false_alarm_profile",
    "loosest_threshold",
    "profile_scope",
]

BINS: Final[tuple[tuple[str, float, float], ...]] = (
    ("below_5", -np.inf, 5.0),
    ("5_to_10", 5.0, 10.0),
    ("10_to_20", 10.0, 20.0),
    ("above_20", 20.0, np.inf),
)
PROTECTIVE_POD: Final = 0.90
_BAL_THRESHOLD: Final = float(np.nextafter(0.0, 1.0))


def add_truth_distance(frame: pl.DataFrame, frozen: Frozen) -> pl.DataFrame:
    """Add ``truth_dist`` (W/m2): the truth effective TWL minus the High-zone edge, as the scoring frame defines it."""
    enabled = frozen.ruleset.twl_withdrawal.enabled
    eff = effective_twl(
        frame["truth_twl"].to_numpy().astype(np.float64),
        margin_w_m2=frozen.params.twl_margin_w_m2,
        withdrawal=frozen_withdrawal(frozen.ruleset) if enabled else None,
        t_c=frame["truth_t_c"].to_numpy().astype(np.float64),
        tnwb_c=None,
    )
    return frame.with_columns(pl.Series("truth_dist", eff - frozen.edges.medium_min))


def _frontier_points(score: np.ndarray, danger: np.ndarray, w: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """``(thresholds, false-alarm hours, hit hours)`` at every distinct score, loosest last (``score >= threshold``)."""
    order = np.argsort(-score, kind="stable")
    s = score[order]
    fa = np.cumsum(np.where(danger, 0.0, w)[order])
    hit = np.cumsum(np.where(danger, w, 0.0)[order])
    ends = np.flatnonzero(np.concatenate([s[1:] != s[:-1], [True]]))
    return s[ends], fa[ends], hit[ends]


def budgets(c0: np.ndarray, danger: np.ndarray, w: np.ndarray) -> tuple[float, float]:
    """The balanced and protective false-alarm budgets read on C0's score (``115 - raw effective TWL``)."""
    warned = c0 >= _BAL_THRESHOLD
    balanced = float(np.sum(np.where(warned & ~danger, w, 0.0)))
    thresholds, fa, hit = _frontier_points(c0, danger, w)
    pod = hit / float(np.sum(np.where(danger, w, 0.0)))
    reach = np.flatnonzero(pod >= PROTECTIVE_POD)
    del thresholds
    return balanced, float(fa[reach[0]]) if reach.size else float("nan")


def loosest_threshold(score: np.ndarray, danger: np.ndarray, w: np.ndarray, budget: float) -> float:
    """The smallest threshold whose false-alarm hours do not exceed ``budget`` (``+inf`` when none does)."""
    thresholds, fa, _ = _frontier_points(score, danger, w)
    ok = np.flatnonzero(fa <= budget + 1e-9)
    return float(thresholds[ok[-1]]) if ok.size else float("inf")


def false_alarm_profile(rows: pl.DataFrame, score_column: str, threshold: float) -> dict[str, object]:
    """The D1 statistics of the false-alarm hours of the rule ``score >= threshold`` on ``rows``.

    ``rows`` must be sorted by ``station``, ``summer``, ``day``, ``valid_time`` and hold one lead only; columns:
    ``station``, ``summer``, ``day``, ``valid_time``, ``w``, ``danger``, ``truth_dist`` and the score column.
    """
    score = rows[score_column].to_numpy().astype(np.float64)
    danger = rows["danger"].to_numpy()
    w = rows["w"].to_numpy().astype(np.float64)
    hour = rows["valid_time"].dt.hour().to_numpy().astype(np.int64)
    month = rows["valid_time"].dt.month().to_numpy().astype(np.int64)
    station = rows["station"].to_numpy()
    summer = rows["summer"].to_numpy()
    day = rows["day"].to_numpy()
    warned = score >= threshold
    fa = warned & ~danger
    fa_hours = float(np.sum(w[fa]))
    hit_hours = float(np.sum(w[warned & danger]))
    pos = float(np.sum(w[danger]))

    adjacent = np.zeros(rows.height, dtype=bool)  # row i continues the group of row i - 1, one hour later
    adjacent[1:] = (
        (station[1:] == station[:-1])
        & (summer[1:] == summer[:-1])
        & (day[1:] == day[:-1])
        & (hour[1:] - hour[:-1] == 1)
    )
    starts = warned & ~(np.concatenate([[False], warned[:-1]]) & adjacent)
    run_id = np.cumsum(starts) - 1
    run_length = np.bincount(run_id[warned], minlength=int(run_id.max()) + 1 if run_id.size else 0)
    length = np.where(warned, run_length[np.maximum(run_id, 0)], 0)

    danger_before = np.concatenate([[False], danger[:-1]]) & adjacent
    danger_after = np.concatenate([danger[1:], [False]]) & np.concatenate([adjacent[1:], [False]])
    near_danger = danger_before | danger_after

    day_has_danger = (
        rows.with_columns((pl.col("danger") & (pl.col("w") > 0)).any().over("station", "summer", "day").alias("_d"))[
            "_d"
        ]
        .to_numpy()
        .astype(bool)
    )

    def share(mask: np.ndarray) -> float | None:
        return float(np.sum(w[fa & mask]) / fa_hours) if fa_hours > 0 else None

    dist = rows["truth_dist"].to_numpy().astype(np.float64)
    out: dict[str, object] = {
        "threshold": threshold if np.isfinite(threshold) else None,
        "false_alarm_hours": fa_hours,
        "pod": hit_hours / pos if pos > 0 else None,
        "share_run_length_1": share(length == 1),
        "share_run_length_2_plus": share(length >= 2),
        "share_within_1h_of_danger": share(near_danger),
        "share_on_days_without_danger": share(~day_has_danger),
    }
    for name, low, high in BINS:
        out[f"share_dist_{name}"] = share((dist >= low) & (dist < high))
    out["by_utc_hour"] = {str(h): float(np.sum(w[fa & (hour == h)])) for h in range(6, 15)}
    out["by_month"] = {str(m): float(np.sum(w[fa & (month == m)])) for m in sorted({int(v) for v in month})}
    return out


def profile_scope(
    frame: pl.DataFrame, methods: Sequence[str], stations: Sequence[str], lead: int
) -> Mapping[str, object]:
    """The D1 profiles of ``methods`` for one scope and lead, at both budgets (three summers pooled)."""
    cols = [f"s_{m}" for m in methods]
    rows = (
        frame.filter(pl.col("station").is_in(list(stations)) & (pl.col("lead_days") == lead) & pl.col("base_ok"))
        .filter(pl.all_horizontal(pl.col(c).is_finite() for c in cols))
        .sort("station", "summer", "day", "valid_time")
    )
    danger, w = rows["danger"].to_numpy(), rows["w"].to_numpy().astype(np.float64)
    bal, prot = budgets(rows["s_C0"].to_numpy().astype(np.float64), danger, w)
    out: dict[str, object] = {
        "n_rows": rows.height,
        "budget_balanced_fa_hours": bal,
        "budget_protective_fa_hours": prot if np.isfinite(prot) else None,
    }
    for label, budget in (("balanced", bal), ("protective", prot)):
        per_method: dict[str, object] = {}
        for m in methods:
            threshold = loosest_threshold(rows[f"s_{m}"].to_numpy().astype(np.float64), danger, w, budget)
            per_method[m] = false_alarm_profile(rows, f"s_{m}", threshold)
        out[label] = per_method
    log(f"D1: {len(stations)} station(s), lead {lead}: balanced {bal:.1f} h, protective {prot:.1f} h")
    return out
