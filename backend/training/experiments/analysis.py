"""Frontier statistics per (scope, lead, summers) with paired block-bootstrap intervals against reference methods.

A *method* is a named score column of the scoring frame (``s_<name>``; a higher score is a stronger warning). The
benchmark is ``C0`` (the raw forecast through the zone engine: ``115 - raw_twl_eff``, warned when positive, which is
the registered P2 policy at margin 7 W/m2; sweeping the threshold is sweeping the margin). Statistics of one method on
one resample:

* ``pod_bal``: POD at C0's *balanced* false-alarm hours (the false alarms of the registered P2 rule on that resample);
* ``pod_prot``: POD at C0's *protective* false-alarm hours (the false alarms at which C0's frontier reaches POD 0.90,
  the design target of the protective setting, ``artifacts/eval/dev/theta.json``);
* ``d_pod_bal``, ``d_pod_prot``: those minus C0's own POD at the same budget (for ``C0`` they are 0 by construction);
* ``fa_pod90``: false-alarm hours the method needs to reach POD 0.90; ``fa_pod_bal``: false-alarm hours it needs to
  reach C0's balanced POD;
* ``fa_pod80`` (round 2): false-alarm hours the method needs to reach POD 0.80; ``fa_rel80`` and ``fa_rel90``: the
  relative reduction of the false-alarm hours needed for POD 0.80 and 0.90 against C0's (``1 - method / C0``; positive
  is fewer false alarms than the raw rule at the same detection rate);
* ``auc``, ``ap``: area under POD against false-alarm rate and average precision, from the frontier points.

Every interval is the percentile interval of ``n_boot`` moving-block replicates over UTC days (``BlockResampler``);
all methods are read on the same replicates, so a difference against C0 or C1 is paired.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

import numpy as np
import polars as pl

from training.experiments.common import (
    BOOTSTRAP_BLOCK_DAYS,
    BOOTSTRAP_REPLICATES,
    BOOTSTRAP_SEED,
    SEASON_END,
    SEASON_START,
)
from training.experiments.frontier import (
    F64,
    BlockResampler,
    auc_trapezoid,
    average_precision,
    build_curve,
    fa_at_pod,
    percentile_interval,
    pod_at_fa,
)

__all__ = ["REFERENCE", "FrontierSpec", "analyse", "day_index", "season_length"]

REFERENCE = "C0"
PROTECTIVE_POD = 0.90
_BAL_THRESHOLD = float(np.nextafter(0.0, 1.0))
"""C0's registered operating point: ``115 - raw_twl_eff > 0`` is the first float above zero."""
_RATES = (0.01, 0.02, 0.05, 0.10)


@dataclass(frozen=True)
class FrontierSpec:
    """What to analyse: the summers pooled in one run, the stations of the scope and the lead."""

    summers: tuple[int, ...]
    stations: tuple[str, ...]
    lead: int


def season_length(summer: int) -> int:
    """Days of the scored season of ``summer`` (15 May to 30 September: 139)."""
    return (date(summer, *SEASON_END) - date(summer, *SEASON_START)).days + 1


def day_index(days: pl.Series, summers: pl.Series, order: Sequence[int]) -> np.ndarray:
    """Position of each row's UTC date in the concatenated seasons of ``order`` (``summers`` gives each row's
    season)."""
    offsets: dict[int, int] = {}
    total = 0
    for s in order:
        offsets[s] = total
        total += season_length(s)
    starts = np.array([date(int(s), *SEASON_START).toordinal() for s in summers.to_list()], dtype=np.int64)
    dates = np.array([d.toordinal() for d in days.to_list()], dtype=np.int64)
    base = np.array([offsets[int(s)] for s in summers.to_list()], dtype=np.int64)
    return np.asarray(base + (dates - starts), dtype=np.int64)


def _segments(curves: Mapping[str, int]) -> dict[str, tuple[int, int, int]]:
    """Column offsets of each method's ``hits`` and ``fa`` blocks in the sums vector (after ``pos`` and ``neg``)."""
    out: dict[str, tuple[int, int, int]] = {}
    at = 2
    for name, k in curves.items():
        out[name] = (at, at + k, k)
        at += 2 * k
    return out


def _relative_reduction(method_fa: float, reference_fa: float) -> float:
    """``1 - method / reference`` false-alarm hours (NaN when either frontier never reaches the POD)."""
    if not (np.isfinite(method_fa) and np.isfinite(reference_fa)) or reference_fa <= 0.0:
        return float("nan")
    return 1.0 - method_fa / reference_fa


def _summarize(
    sums: F64,
    seg: Mapping[str, tuple[int, int, int]],
    bal_index: int,
    ops: Mapping[str, Mapping[str, int]],
    rel_refs: Sequence[str] = (),
) -> dict[str, float]:
    pos, neg = float(sums[0]), float(sums[1])
    ref_start, _, _ = seg[REFERENCE]
    k0 = seg[REFERENCE][2]
    ref_hits, ref_fa = sums[ref_start : ref_start + k0], sums[ref_start + k0 : ref_start + 2 * k0]
    ref_pod = ref_hits / pos
    bal_fa, rule_pod = float(ref_fa[bal_index]), float(ref_pod[bal_index])
    bal_pod = pod_at_fa(ref_fa, ref_pod, bal_fa)  # C0's FRONTIER at that many false-alarm hours (>= the rule's own POD)
    prot_fa = fa_at_pod(ref_fa, ref_pod, PROTECTIVE_POD)
    prot_pod = pod_at_fa(ref_fa, ref_pod, prot_fa) if np.isfinite(prot_fa) else float("nan")  # >= 0.90 on a step
    ref_fa80 = fa_at_pod(ref_fa, ref_pod, 0.80)
    ref_fa90 = fa_at_pod(ref_fa, ref_pod, PROTECTIVE_POD)
    out: dict[str, float] = {
        "pos": pos,
        "neg": neg,
        "c0_fa_bal": bal_fa,
        "c0_pod_bal": bal_pod,
        "c0_pod_bal_rule": rule_pod,
        "c0_fa_prot": prot_fa,
        "c0_pod_prot": prot_pod,
    }
    for name, (start, _, k) in seg.items():
        hits, fa = sums[start : start + k], sums[start + k : start + 2 * k]
        pod = hits / pos
        out[f"{name}:pod_bal"] = pod_at_fa(fa, pod, bal_fa)
        out[f"{name}:pod_prot"] = pod_at_fa(fa, pod, prot_fa) if np.isfinite(prot_fa) else float("nan")
        out[f"{name}:d_pod_bal"] = out[f"{name}:pod_bal"] - bal_pod
        out[f"{name}:d_pod_prot"] = out[f"{name}:pod_prot"] - prot_pod
        out[f"{name}:fa_pod90"] = fa_at_pod(fa, pod, PROTECTIVE_POD)
        out[f"{name}:fa_pod80"] = fa_at_pod(fa, pod, 0.80)
        out[f"{name}:fa_rel80"] = _relative_reduction(out[f"{name}:fa_pod80"], ref_fa80)
        out[f"{name}:fa_rel90"] = _relative_reduction(out[f"{name}:fa_pod90"], ref_fa90)
        out[f"{name}:fa_pod_bal"] = fa_at_pod(fa, pod, bal_pod)
        out[f"{name}:auc"] = auc_trapezoid(fa, pod, neg)
        out[f"{name}:ap"] = average_precision(hits, fa, pos)
        for rate in _RATES:
            out[f"{name}:pod_fa{int(rate * 100)}pct"] = pod_at_fa(fa, pod, rate * neg)
        for label, at in ops.get(name, {}).items():
            # a named operating point of this method (for example theta 0.3) and C0's POD at the same false-alarm hours
            out[f"{name}:op_{label}:fa"] = float(fa[at])
            out[f"{name}:op_{label}:pod"] = float(pod[at])
            ref_pod_there = pod_at_fa(ref_fa, ref_pod, float(fa[at]))
            out[f"{name}:op_{label}:c0_pod_same_fa"] = ref_pod_there
            out[f"{name}:op_{label}:d_pod_vs_c0"] = float(pod[at]) - ref_pod_there
    for name in seg:  # relative false-alarm reduction against any other reference method of the run (post hoc tables)
        for ref in rel_refs:
            for level in ("80", "90"):
                out[f"{name}:fa_rel{level}_vs_{ref}"] = _relative_reduction(
                    out[f"{name}:fa_pod{level}"], out[f"{ref}:fa_pod{level}"]
                )
    return out


def analyse(
    frame: pl.DataFrame,
    methods: Sequence[str],
    spec: FrontierSpec,
    *,
    references: Sequence[str] = ("C0",),
    n_boot: int = BOOTSTRAP_REPLICATES,
    seed: int = BOOTSTRAP_SEED,
    max_points: int = 400,
    operating_points: Mapping[str, Mapping[str, float]] | None = None,
    rel_refs: Sequence[str] = (),
) -> dict[str, object]:
    """Frontier statistics and paired intervals of ``methods`` on ``frame`` for one scope, lead and set of summers.

    ``frame`` needs ``station``, ``summer``, ``lead_days``, ``day``, ``w``, ``danger``, ``base_ok`` and one
    ``s_<name>`` column per method (NaN = the method gave no score for the row: the row is dropped for EVERY method,
    so all methods are read on identical hours; the count is returned). ``C0`` must be among the methods.

    Returns:
        ``{"n_rows": ..., "dropped_for_missing_score": ..., "point": {...}, "ci": {...}, "diff": {ref: {...}}}``.

    Raises:
        ValueError: ``C0`` is not among the methods, or no row is left.
    """
    if REFERENCE not in methods:
        raise ValueError(f"{REFERENCE} must be one of the methods")
    cols = [f"s_{m}" for m in methods]
    scope = frame.filter(
        pl.col("station").is_in(list(spec.stations))
        & (pl.col("lead_days") == spec.lead)
        & pl.col("summer").is_in(list(spec.summers))
        & pl.col("base_ok")
    )
    complete = scope.filter(pl.all_horizontal(pl.col(c).is_finite() for c in cols))
    dropped = scope.height - complete.height
    if complete.is_empty():
        raise ValueError(f"no row left for {spec}")
    order = list(spec.summers)
    n_days = sum(season_length(s) for s in order)
    day = day_index(complete["day"], complete["summer"], order)
    danger = complete["danger"].to_numpy()
    w = complete["w"].to_numpy().astype(np.float64)
    mask = np.ones(complete.height, dtype=np.bool_)
    curves = {}
    pos = np.bincount(day, weights=np.where(danger, w, 0.0), minlength=n_days).astype(np.float64)
    neg = np.bincount(day, weights=np.where(danger, 0.0, w), minlength=n_days).astype(np.float64)
    named = {m: dict(points) for m, points in (operating_points or {}).items()}
    for m in methods:
        include = [_BAL_THRESHOLD] if m == REFERENCE else []
        include += list(named.get(m, {}).values())
        curve, _, _ = build_curve(
            complete[f"s_{m}"].to_numpy().astype(np.float64),
            danger,
            w,
            day,
            n_days,
            mask,
            max_points=max_points,
            include=include,
        )
        curves[m] = curve
    blocks = [pos[:, None], neg[:, None]]  # then, per method, its hits block (k columns) and its fa block (k columns)
    for m in methods:
        blocks.extend([curves[m].hits.T, curves[m].fa.T])
    matrix = np.hstack(blocks)
    seg = _segments({m: curves[m].thresholds.size for m in methods})
    bal_index = int(np.flatnonzero(curves[REFERENCE].thresholds == _BAL_THRESHOLD)[0])
    ops = {
        m: {label: int(np.flatnonzero(curves[m].thresholds == value)[0]) for label, value in points.items()}
        for m, points in named.items()
    }
    point = _summarize(matrix.sum(axis=0), seg, bal_index, ops, rel_refs)
    resampler = BlockResampler(
        [season_length(s) for s in order], block_days=BOOTSTRAP_BLOCK_DAYS, n_boot=n_boot, seed=seed
    )
    sums = resampler.sums(matrix)
    reps = [_summarize(sums[b], seg, bal_index, ops, rel_refs) for b in range(n_boot)]
    keys = list(point)
    table = {k: np.array([r[k] for r in reps]) for k in keys}
    ci = {k: percentile_interval(table[k]) for k in keys}
    diff: dict[str, dict[str, dict[str, float]]] = {}
    for ref in references:
        per_ref: dict[str, dict[str, float]] = {}
        for m in methods:
            if m == ref:
                continue
            for stat in (
                "d_pod_bal",
                "d_pod_prot",
                "pod_bal",
                "pod_prot",
                "fa_pod90",
                "fa_pod80",
                "fa_pod_bal",
                "fa_rel80",
                "fa_rel90",
                "auc",
                "ap",
            ):
                est = point[f"{m}:{stat}"] - point[f"{ref}:{stat}"]
                lo, hi = percentile_interval(table[f"{m}:{stat}"] - table[f"{ref}:{stat}"])
                per_ref.setdefault(m, {})[f"{stat}"] = est
                per_ref[m][f"{stat}_lo"] = lo
                per_ref[m][f"{stat}_hi"] = hi
        diff[ref] = per_ref
    return {
        "scope": {"summers": list(spec.summers), "stations": list(spec.stations), "lead": spec.lead},
        "n_rows": int(complete.height),
        "n_days": n_days,
        "dropped_for_missing_score": int(dropped),
        "n_boot": n_boot,
        "point": point,
        "ci": {k: list(v) for k, v in ci.items()},
        "diff": diff,
    }
