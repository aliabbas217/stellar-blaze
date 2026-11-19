"""Assemble the per-row scores of all methods and write the frontier, calibration, CRPS and alert result files.

A *method* is a score column of the scoring frame. The reference methods need no model: ``C0`` (the raw forecast
through the zone engine) and ``C0W`` (the raw WBGT); ``C0P`` is C0's score turned into a probability by isotonic
regression fitted on the two training summers of each fold. The model methods come from ``foldrun`` caches. Everything
is read on the same rows (``base_ok`` and a finite score from every method of the run).

Outputs (``artifacts/eval/dev3/``): ``frontier_<tag>.json``, ``calibration_<tag>.json``, ``crps_<tag>.json`` and
``alerts_<tag>.json``, each with a provenance block.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from typing import Final

import numpy as np
import polars as pl
from sklearn.isotonic import IsotonicRegression

from training.experiments.analysis import FrontierSpec, analyse, day_index, season_length
from training.experiments.calibration import ece_from_sums, reliability_table, sums_matrix
from training.experiments.common import (
    ALL_SUMMERS,
    BOOTSTRAP_BLOCK_DAYS,
    BOOTSTRAP_REPLICATES,
    BOOTSTRAP_SEED,
    REPO_ROOT,
    STATIONS_ORDER,
    log,
    provenance,
)
from training.experiments.events import Frozen, scoring_frame
from training.experiments.foldrun import CACHE, Context, FoldSpec
from training.experiments.frontier import BlockResampler, percentile_interval
from training.experiments.resultio import write_split

__all__ = ["OUT", "SCOPES", "SUMMER_SETS", "Methods", "assemble", "run_all"]

OUT: Final = REPO_ROOT / "artifacts" / "eval" / "dev3"
SCOPES: Final[dict[str, tuple[str, ...]]] = {
    "OMAA": ("OMAA",),
    "ALL8": STATIONS_ORDER,
    "NO_OMFJ": tuple(
        s for s in STATIONS_ORDER if s != "OMFJ"
    ),  # post hoc, descriptive: the pooled gain without Fujairah
}
SUMMER_SETS: Final[tuple[tuple[int, ...], ...]] = ((2024,), (2025,), (2026,), ALL_SUMMERS)
LEADS: Final = (1, 2, 3)


@dataclass(frozen=True)
class Methods:
    """The methods of one run: score columns (``s_<name>``), the probability ones, and the CRPS columns by method."""

    scores: tuple[str, ...]
    probabilities: tuple[str, ...]
    crps: tuple[str, ...]


def scoring_all(ctx: Context) -> pl.DataFrame:
    """The scoring frame of all three summers (leads 1-3, working daytime, 8 stations), cached."""
    path = CACHE / "scoring_all.parquet"
    if path.exists():
        return pl.read_parquet(path)
    gold = ctx.pairs.filter(pl.col("model") == "ecmwf_ifs025")
    frame = scoring_frame(gold, ctx.frozen)
    raw_err = gold.select(
        "station",
        "valid_time",
        "lead_days",
        (pl.col("fc_t_c") - pl.col("obs_t_c")).abs().alias("crps_t_C0"),
        (pl.col("fc_td_c") - pl.col("obs_td_c")).abs().alias("crps_td_C0"),
        (pl.col("fc_wind_ms") - pl.col("obs_wind_ms")).abs().alias("crps_wind_C0"),
    ).with_columns(pl.col("lead_days").cast(pl.Int64))
    frame = frame.join(raw_err, on=["station", "valid_time", "lead_days"], how="left", validate="1:1")
    CACHE.mkdir(parents=True, exist_ok=True)
    frame.write_parquet(path)
    return frame


def _fold_cache(name: str, spec: FoldSpec) -> pl.DataFrame:
    path = CACHE / f"{name}__{spec.held_out}__train{'-'.join(str(s) for s in spec.train)}.parquet"
    return pl.read_parquet(path)


def model_scores(name: str, specs: Sequence[FoldSpec]) -> pl.DataFrame:
    """The cached per-row scores of one model over the held-out summers of ``specs`` (columns renamed to ``name``)."""
    frames = [_fold_cache(name, spec) for spec in specs]
    stacked = pl.concat(frames).select(
        "station",
        "valid_time",
        "lead_days",
        pl.col("p_high").alias(f"s_{name}"),
        pl.col("crps_t").alias(f"crps_t_{name}"),
        pl.col("crps_td").alias(f"crps_td_{name}"),
        pl.col("crps_wind").alias(f"crps_wind_{name}"),
    )
    return stacked.with_columns(pl.col("lead_days").cast(pl.Int64))


def with_c0_methods(frame: pl.DataFrame, frozen: Frozen) -> pl.DataFrame:
    """Add ``s_C0`` (115 minus the raw effective TWL: positive = the registered P2 rule warns) and ``s_C0W``."""
    return frame.with_columns(
        (frozen.edges.medium_min - pl.col("raw_twl_eff")).alias("s_C0"), pl.col("raw_wbgt_c").alias("s_C0W")
    )


def with_c0p(frame: pl.DataFrame) -> pl.DataFrame:
    """Add ``s_C0P``: isotonic probability of danger given C0's score, fitted on the two other summers, per lead."""
    out = np.full(frame.height, np.nan)
    usable = frame["base_ok"].to_numpy() & np.isfinite(frame["s_C0"].to_numpy())
    summer = frame["summer"].to_numpy()
    lead = frame["lead_days"].to_numpy()
    score = frame["s_C0"].to_numpy()
    danger = frame["danger"].to_numpy().astype(np.float64)
    w = frame["w"].to_numpy()
    for held in ALL_SUMMERS:
        for ld in LEADS:
            fit = usable & (summer != held) & (lead == ld)
            iso = IsotonicRegression(y_min=0.0, y_max=1.0, increasing=True, out_of_bounds="clip")
            iso.fit(score[fit], danger[fit], sample_weight=w[fit])
            apply = usable & (summer == held) & (lead == ld)
            out[apply] = iso.predict(score[apply])
    return frame.with_columns(pl.Series("s_C0P", out))


def with_c0s(frame: pl.DataFrame) -> pl.DataFrame:
    """Add ``s_C0S``: C0 with a station-specific threshold, as isotonic P(danger | C0 score) per station and lead.

    The no-AI benchmark that knows each airport's own bias: fitted on the two other summers only, so it is the raw
    forecast threshold re-tuned per site on the same training data a model sees (added by plan amendment 1).
    """
    out = np.full(frame.height, np.nan)
    usable = frame["base_ok"].to_numpy() & np.isfinite(frame["s_C0"].to_numpy())
    summer = frame["summer"].to_numpy()
    lead = frame["lead_days"].to_numpy()
    station = frame["station"].to_numpy()
    score = frame["s_C0"].to_numpy()
    danger = frame["danger"].to_numpy().astype(np.float64)
    w = frame["w"].to_numpy()
    for held in ALL_SUMMERS:
        for ld in LEADS:
            for st in STATIONS_ORDER:
                fit = usable & (summer != held) & (lead == ld) & (station == st)
                apply = usable & (summer == held) & (lead == ld) & (station == st)
                iso = IsotonicRegression(y_min=0.0, y_max=1.0, increasing=True, out_of_bounds="clip")
                iso.fit(score[fit], danger[fit], sample_weight=w[fit])
                out[apply] = iso.predict(score[apply])
    return frame.with_columns(pl.Series("s_C0S", out))


def with_c0b(frame: pl.DataFrame, frozen: Frozen) -> pl.DataFrame:
    """Add ``s_C0B``: C0 after a static per-station bias correction of the raw TWL (plan amendment 2).

    The bias is the mean of ``raw TWL - truth TWL`` over the two other summers, per station, lead and hour-block
    (early 02-05, peak 06-10, late 11-15 UTC; only 06-14 UTC rows are scored, so the blocks that matter are peak and
    late). The score keeps its full resolution (no ties), unlike the isotonic ``C0S``.
    """
    block = (
        pl.when(pl.col("valid_time").dt.hour() < 6)
        .then(pl.lit("early"))
        .when(pl.col("valid_time").dt.hour() < 11)
        .then(pl.lit("peak"))
        .otherwise(pl.lit("late"))
        .alias("_block")
    )
    work = frame.with_columns(block)
    out = np.full(frame.height, np.nan)
    keys = ["station", "lead_days", "_block"]
    gap = (pl.col("raw_twl") - pl.col("truth_twl")).alias("_gap")
    margin = frozen.params.twl_margin_w_m2
    for held in ALL_SUMMERS:
        bias = (
            work.filter((pl.col("summer") != held) & pl.col("truth_ok") & pl.col("raw_twl").is_finite())
            .group_by(keys)
            .agg(gap.mean().alias("_bias"))
        )
        part = work.filter(pl.col("summer") == held).join(bias, on=keys, how="left")
        corrected = (part["raw_twl"] - part["_bias"] - margin).to_numpy()
        idx = np.flatnonzero((work["summer"] == held).to_numpy())
        out[idx] = frozen.edges.medium_min - corrected
    return frame.with_columns(pl.Series("s_C0B", out))


def assemble(
    ctx: Context, names: Mapping[str, Sequence[FoldSpec]], crps_names: Sequence[str]
) -> tuple[pl.DataFrame, Methods]:
    """The scoring frame with every method's score and CRPS columns (``names``: model name to its fold specs).

    ``crps_names`` are the models whose caches carry a CRPS (the quantile-grid candidates; a classifier has none).
    """
    frame = with_c0b(with_c0s(with_c0p(with_c0_methods(scoring_all(ctx), ctx.frozen))), ctx.frozen)
    for name, specs in names.items():
        frame = frame.join(
            model_scores(name, specs), on=["station", "valid_time", "lead_days"], how="left", validate="1:1"
        )
    scores = ("C0", "C0W", "C0P", "C0S", "C0B", *names)
    return frame, Methods(scores=scores, probabilities=("C0P", "C0S", *names), crps=("C0", *crps_names))


def _day_matrix(frame: pl.DataFrame, order: Sequence[int]) -> np.ndarray:
    return day_index(frame["day"], frame["summer"], order)


def calibration_report(
    frame: pl.DataFrame,
    probabilities: Sequence[str],
    *,
    reference: str = "C1",
    n_boot: int = BOOTSTRAP_REPLICATES,
    summer_sets: Sequence[tuple[int, ...]] = SUMMER_SETS,
) -> dict[str, object]:
    """Brier, ECE (weighted, all bins) and reliability tables per scope, lead and summer set, with paired intervals.

    The interval of each method's ECE and Brier minus the reference's comes from the same block replicates.
    """
    out: dict[str, object] = {}
    cols = [f"s_{m}" for m in probabilities]
    for scope, stations in SCOPES.items():
        for lead in LEADS:
            for summers in summer_sets:
                rows = frame.filter(
                    pl.col("station").is_in(list(stations))
                    & (pl.col("lead_days") == lead)
                    & pl.col("summer").is_in(list(summers))
                    & pl.col("base_ok")
                )
                rows = rows.filter(pl.all_horizontal(pl.col(c).is_finite() for c in cols))
                order = list(summers)
                n_days = sum(season_length(s) for s in order)
                day = _day_matrix(rows, order)
                danger = rows["danger"].to_numpy()
                w = rows["w"].to_numpy().astype(np.float64)
                mats = {
                    m: sums_matrix(rows[f"s_{m}"].to_numpy().astype(np.float64), danger, w, day, n_days)
                    for m in probabilities
                }
                resampler = BlockResampler(
                    [season_length(s) for s in order],
                    block_days=BOOTSTRAP_BLOCK_DAYS,
                    n_boot=n_boot,
                    seed=BOOTSTRAP_SEED,
                )
                reps = {m: np.array([ece_from_sums(r) for r in resampler.sums(mat)]) for m, mat in mats.items()}
                methods_out: dict[str, object] = {}
                entry: dict[str, object] = {"n_rows": rows.height, "methods": methods_out}
                for m in probabilities:
                    ece, brier = ece_from_sums(mats[m].sum(axis=0))
                    p = rows[f"s_{m}"].to_numpy().astype(np.float64)
                    table = reliability_table(p, danger, w)
                    hollow = sum(float(r["weight"] or 0.0) for r in table if r["hollow"])
                    total = sum(float(r["weight"] or 0.0) for r in table)
                    item: dict[str, object] = {
                        "ece": ece,
                        "brier": brier,
                        "ece_ci": percentile_interval(reps[m][:, 0]),
                        "brier_ci": percentile_interval(reps[m][:, 1]),
                        "hollow_weight_share": hollow / total if total else None,
                        "reliability": table,
                    }
                    if m != reference and reference in probabilities:
                        item["ece_minus_ref"] = ece - ece_from_sums(mats[reference].sum(axis=0))[0]
                        item["ece_minus_ref_ci"] = percentile_interval(reps[m][:, 0] - reps[reference][:, 0])
                        item["brier_minus_ref"] = brier - ece_from_sums(mats[reference].sum(axis=0))[1]
                        item["brier_minus_ref_ci"] = percentile_interval(reps[m][:, 1] - reps[reference][:, 1])
                    methods_out[m] = item
                out[f"{scope}|lead{lead}|{'+'.join(str(s) for s in summers)}"] = entry
        log(f"calibration: scope {scope} done")
    return out


def crps_report(
    frame: pl.DataFrame,
    methods: Sequence[str],
    *,
    reference: str = "C1",
    n_boot: int = BOOTSTRAP_REPLICATES,
    summer_sets: Sequence[tuple[int, ...]] = SUMMER_SETS,
) -> dict[str, object]:
    """Mean CRPS of T, Td and wind per scope, lead and summer set; each method minus the reference, with intervals."""
    out: dict[str, object] = {}
    for scope, stations in SCOPES.items():
        for lead in LEADS:
            for summers in summer_sets:
                for target in ("t", "td", "wind"):
                    cols = [f"crps_{target}_{m}" for m in methods]
                    rows = frame.filter(
                        pl.col("station").is_in(list(stations))
                        & (pl.col("lead_days") == lead)
                        & pl.col("summer").is_in(list(summers))
                    ).filter(pl.all_horizontal(pl.col(c).is_finite() for c in cols))
                    if rows.is_empty():
                        continue
                    order = list(summers)
                    n_days = sum(season_length(s) for s in order)
                    day = _day_matrix(rows, order)
                    resampler = BlockResampler(
                        [season_length(s) for s in order],
                        block_days=BOOTSTRAP_BLOCK_DAYS,
                        n_boot=n_boot,
                        seed=BOOTSTRAP_SEED,
                    )
                    count = np.bincount(day, minlength=n_days).astype(np.float64)
                    sums = {
                        m: np.bincount(day, weights=rows[f"crps_{target}_{m}"].to_numpy(), minlength=n_days)
                        for m in methods
                    }
                    rep_count = resampler.sums(count[:, None])[:, 0]
                    rep = {m: resampler.sums(sums[m][:, None])[:, 0] / rep_count for m in methods}
                    item: dict[str, object] = {"n_rows": rows.height}
                    for m in methods:
                        mean = float(sums[m].sum() / count.sum())
                        entry: dict[str, object] = {"mean": mean, "ci": percentile_interval(rep[m])}
                        if m != reference and reference in methods:
                            entry["minus_ref"] = mean - float(sums[reference].sum() / count.sum())
                            entry["minus_ref_ci"] = percentile_interval(rep[m] - rep[reference])
                        item[m] = entry
                    out[f"{scope}|lead{lead}|{'+'.join(str(s) for s in summers)}|{target}"] = item
    return out


def frontier_report(
    frame: pl.DataFrame,
    methods: Sequence[str],
    *,
    references: Sequence[str] = ("C0", "C1"),
    summer_sets: Sequence[tuple[int, ...]] = SUMMER_SETS,
    per_station: bool = True,
) -> dict[str, object]:
    """``analyse`` for every scope, lead and summer set (paired intervals against C0 and C1)."""
    out: dict[str, object] = {}
    for scope, stations in SCOPES.items():
        for lead in LEADS:
            for summers in summer_sets:
                key = f"{scope}|lead{lead}|{'+'.join(str(s) for s in summers)}"
                out[key] = analyse(
                    frame,
                    list(methods),
                    FrontierSpec(summers=summers, stations=stations, lead=lead),
                    references=[r for r in references if r in methods],
                )
        log(f"frontier: scope {scope} done")
    pooled = max(summer_sets, key=len)
    for station in STATIONS_ORDER if per_station else ():  # descriptive: each airport on its own, summers pooled
        for lead in (1, 2):
            key = f"ST:{station}|lead{lead}|{'+'.join(str(s) for s in pooled)}"
            out[key] = analyse(
                frame,
                list(methods),
                FrontierSpec(summers=pooled, stations=(station,), lead=lead),
                references=[r for r in references if r in methods],
            )
        log(f"frontier: station {station} done")
    return out


def _alert_point(
    score: np.ndarray,
    threshold: float,
    *,
    danger: np.ndarray,
    w: np.ndarray,
    counted: np.ndarray,
    adjacent: np.ndarray,
    shift_days: int,
) -> tuple[float, float, float]:
    """False-alarm hours, POD and alerts per shift of the rule ``score >= threshold`` on one summer at one airport."""
    warned = score >= threshold
    fa_h = float(np.sum(np.where(warned & ~danger, w, 0.0)))
    hit = float(np.sum(np.where(warned & danger, w, 0.0)))
    flag = warned & counted
    previous = np.concatenate([[False], flag[:-1]])
    runs = float((flag & ~(previous & adjacent)).sum())
    return fa_h, hit / float(np.sum(np.where(danger, w, 0.0))), runs / max(shift_days, 1)


def alerts_report(
    frame: pl.DataFrame, methods: Sequence[str], summers_run: Sequence[int] = ALL_SUMMERS
) -> dict[str, object]:
    """Alerts per worker-shift at OMAA, per summer and lead, at each method's threshold for C0's two budgets.

    The scoreboard's definition: the number of runs of consecutive warned worked hours per day, over the days that
    have a worked hour. A method is read at the loosest threshold whose false-alarm hours do not exceed the budget (no
    coin flip: an alert count needs a real rule). Point estimates only.
    """
    out: dict[str, object] = {}
    cols = [f"s_{m}" for m in methods]
    for lead in (1, 2):
        for summer in summers_run:
            rows = (
                frame.filter(
                    (pl.col("station") == "OMAA")
                    & (pl.col("lead_days") == lead)
                    & (pl.col("summer") == summer)
                    & pl.col("base_ok")
                )
                .filter(pl.all_horizontal(pl.col(c).is_finite() for c in cols))
                .sort("valid_time")
            )
            day = _day_matrix(rows, [summer])
            n_days = season_length(summer)
            danger, w = rows["danger"].to_numpy(), rows["w"].to_numpy().astype(np.float64)
            times = rows["valid_time"].dt.replace_time_zone(None).to_numpy().astype("datetime64[h]")
            adjacent = np.concatenate([[False], (times[1:] - times[:-1]) == np.timedelta64(1, "h")])
            counted = w > 0
            shift_days = int((np.bincount(day, weights=counted.astype(float), minlength=n_days) > 0).sum())

            point = partial(_alert_point, danger=danger, w=w, counted=counted, adjacent=adjacent, shift_days=shift_days)

            c0 = rows["s_C0"].to_numpy().astype(np.float64)
            thresholds = np.unique(c0)[::-1]
            fa_curve = np.array([point(c0, t)[0] for t in thresholds])
            pod_curve = np.array([point(c0, t)[1] for t in thresholds])
            fa_bal = point(c0, float(np.nextafter(0.0, 1.0)))[0]
            reach = np.flatnonzero(pod_curve >= 0.90)
            fa_prot = float(fa_curve[reach[0]]) if reach.size else float("nan")
            entry: dict[str, object] = {"budget_balanced_fa_hours": fa_bal, "budget_protective_fa_hours": fa_prot}
            for m in methods:
                score = rows[f"s_{m}"].to_numpy().astype(np.float64)
                grid = np.unique(score)[::-1]
                fas = np.array([point(score, t)[0] for t in grid[:: max(1, grid.size // 400)]])
                grid = grid[:: max(1, grid.size // 400)]
                item: dict[str, object] = {}
                for label, budget in (("balanced", fa_bal), ("protective", fa_prot)):
                    ok = np.flatnonzero(fas <= budget)
                    if not ok.size or not np.isfinite(budget):
                        item[label] = None
                        continue
                    fa_h, pod, alerts = point(score, float(grid[ok[-1]]))
                    item[label] = {"false_alarm_hours": fa_h, "pod": pod, "alerts_per_shift": alerts}
                entry[m] = item
            out[f"OMAA|lead{lead}|{summer}"] = entry
    return out


def run_all(
    ctx: Context,
    names: Mapping[str, Sequence[FoldSpec]],
    tag: str,
    crps_names: Sequence[str] | None = None,
    *,
    summer_sets: Sequence[tuple[int, ...]] = SUMMER_SETS,
    references: Sequence[str] = ("C0", "C1"),
    reference: str = "C1",
    per_station: bool = True,
) -> None:
    """Write ``frontier_<tag>.json``, ``calibration_<tag>.json``, ``crps_<tag>.json`` and ``alerts_<tag>.json``.

    ``summer_sets`` lists the summer sets analysed (the last, longest one is the pooled set); ``references`` are the
    methods the frontier differences are taken against, ``reference`` the one ECE, Brier and CRPS are compared with.
    """
    frame, methods = assemble(ctx, names, list(names) if crps_names is None else crps_names)
    prov = provenance(extra={"methods": list(methods.scores), "tag": tag})
    pooled = max(summer_sets, key=len)
    write_split(
        OUT / f"frontier_{tag}",
        prov,
        frontier_report(frame, methods.scores, references=references, summer_sets=summer_sets, per_station=per_station),
    )
    write_split(
        OUT / f"calibration_{tag}",
        prov,
        calibration_report(frame, methods.probabilities, reference=reference, summer_sets=summer_sets),
    )
    write_split(
        OUT / f"crps_{tag}", prov, crps_report(frame, methods.crps, reference=reference, summer_sets=summer_sets)
    )
    write_split(OUT / f"alerts_{tag}", prov, alerts_report(frame, methods.scores, pooled))
