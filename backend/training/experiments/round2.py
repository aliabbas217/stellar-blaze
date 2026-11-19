"""Round 2 (plan amendment 3): smoothing S1, the C9 blends, the round-2 scoring frame and its reports.

A *method* is a score column ``s_<name>`` of the scoring frame, as in ``report``. The round-2 frame holds the references
(C0, C0W, C0P, C0S, C0B, C0N), the round-1 models it compares with (C1, C3), the new candidates C8, C3@500, C8@500,
the S1 variants (C0+S1, C3+S1, C8+S1) and the two blends (C9a, C9b, each as a ranking ``_raw`` and a probability).
Everything is read on the same rows (``base_ok`` and a finite score from every method of the run).
"""

import argparse
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from typing import Final

import numpy as np
import polars as pl
from sklearn.isotonic import IsotonicRegression

from training.experiments.analysis import FrontierSpec, analyse
from training.experiments.c0n import c0n_frame
from training.experiments.common import ALL_SUMMERS, STATIONS_ORDER, log, provenance
from training.experiments.d1 import add_truth_distance, profile_scope
from training.experiments.foldrun import CACHE, FOLDS, Context, load_context, record_candidate
from training.experiments.report import (
    OUT,
    SCOPES,
    SUMMER_SETS,
    alerts_report,
    calibration_report,
    crps_report,
    model_scores,
    scoring_all,
    with_c0_methods,
    with_c0b,
    with_c0p,
    with_c0s,
)
from training.experiments.resultio import write_split

__all__ = [
    "MODEL_FILES",
    "ecdf",
    "main",
    "round2_frame",
    "run_d1",
    "run_reports",
    "smooth3",
]

LEADS: Final = (1, 2, 3)
MODEL_FILES: Final[dict[str, str]] = {
    "C1": "C1",
    "C3": "C3_k3-7-14",
    "C8": "C8",
    "C3@500": "C3_k3-7-14_n500",
    "C8@500": "C8_n500",
}
_KEY: Final = ["station", "summer", "lead_days", "day"]


def smooth3(frame: pl.DataFrame, column: str) -> np.ndarray:
    """The centered 3-hour mean of ``column`` within station, summer, lead and date, over hours 06-14 UTC (S1).

    An edge hour uses the neighbours it has; a neighbour without a finite score is skipped; a row whose three hours are
    all missing is NaN. Aligned with the rows of ``frame``.
    """
    keyed = frame.select(
        pl.int_range(pl.len()).alias("_row"),
        *_KEY,
        pl.col("valid_time").dt.hour().cast(pl.Int64).alias("hour"),
        pl.col(column).cast(pl.Float64).fill_nan(None).alias("score"),
    )
    inside = keyed.filter(pl.col("hour").is_between(6, 14))
    contributions = pl.concat([inside.select(*_KEY, (pl.col("hour") - k).alias("hour"), "score") for k in (-1, 0, 1)])
    mean = contributions.group_by(*_KEY, "hour").agg(pl.col("score").mean().alias("smooth"))
    joined = keyed.join(mean, on=[*_KEY, "hour"], how="left", validate="m:1", maintain_order="left")
    return np.asarray(joined["smooth"].fill_null(float("nan")).to_numpy(), dtype=np.float64)


def ecdf(reference: np.ndarray) -> Callable[[np.ndarray], np.ndarray]:
    """The empirical distribution function of the finite values of ``reference`` (mid-rank for ties), NaN-preserving."""
    sorted_ref = np.sort(reference[np.isfinite(reference)])
    if sorted_ref.size == 0:
        raise ValueError("the reference has no finite value")

    def apply(x: np.ndarray) -> np.ndarray:
        values = np.asarray(x, dtype=np.float64)
        low = np.searchsorted(sorted_ref, values, side="left")
        high = np.searchsorted(sorted_ref, values, side="right")
        out = (low + high) / (2.0 * sorted_ref.size)
        return np.where(np.isfinite(values), out, np.nan)

    return apply


def _nested(file_name: str, held: int, trainer: int) -> pl.DataFrame:
    path = CACHE / f"{file_name}__{held}__train{trainer}.parquet"
    return (
        pl.read_parquet(path)
        .select("station", "valid_time", "lead_days", pl.col("p_high").alias("p_oof"))
        .with_columns(pl.col("lead_days").cast(pl.Int64))
    )


def blend_c9(frame: pl.DataFrame, method: str, file_name: str) -> tuple[np.ndarray, np.ndarray]:
    """C9: the rank-average blend of ``method`` with C0W, and its isotonic probability (plan amendment 3).

    For each held-out summer and lead: ``F_m`` and ``F_W`` are the empirical distribution functions of the model's
    nested out-of-fold score and of the raw WBGT over the two training summers' scoring rows; the blend
    ``0.5 F_m + 0.5 F_W`` of those rows is mapped to P(danger) by isotonic regression (ban weights), and both the blend
    and the map are applied to the held-out summer's blend (full-train model score and its raw WBGT).

    Returns:
        ``(raw_blend, probability)`` aligned with the rows of ``frame`` (NaN where a score is missing).
    """
    n = frame.height
    raw = np.full(n, np.nan)
    prob = np.full(n, np.nan)
    summer = frame["summer"].to_numpy()
    lead = frame["lead_days"].to_numpy()
    score = frame[f"s_{method}"].to_numpy().astype(np.float64)
    wbgt = frame["s_C0W"].to_numpy().astype(np.float64)
    base_ok = frame["base_ok"].to_numpy()
    danger = frame["danger"].to_numpy().astype(np.float64)
    w = frame["w"].to_numpy().astype(np.float64)
    for held in ALL_SUMMERS:
        training = [s for s in ALL_SUMMERS if s != held]
        oof = pl.concat([_nested(file_name, held=b, trainer=next(a for a in training if a != b)) for b in training])
        keyed = frame.select(pl.int_range(pl.len()).alias("_row"), "station", "valid_time", pl.col("lead_days")).join(
            oof, on=["station", "valid_time", "lead_days"], how="inner", validate="1:1"
        )
        rows = keyed["_row"].to_numpy()
        p_oof = keyed["p_oof"].to_numpy().astype(np.float64)
        for ld in LEADS:
            fit = (lead[rows] == ld) & base_ok[rows] & np.isfinite(p_oof) & np.isfinite(wbgt[rows])
            idx = rows[fit]
            f_m, f_w = ecdf(p_oof[fit]), ecdf(wbgt[idx])
            blend_oof = 0.5 * f_m(p_oof[fit]) + 0.5 * f_w(wbgt[idx])
            iso = IsotonicRegression(y_min=0.0, y_max=1.0, increasing=True, out_of_bounds="clip")
            iso.fit(blend_oof, danger[idx], sample_weight=w[idx])
            apply = (summer == held) & (lead == ld) & np.isfinite(score) & np.isfinite(wbgt)
            blended = 0.5 * f_m(score[apply]) + 0.5 * f_w(wbgt[apply])
            raw[apply] = blended
            prob[apply] = iso.predict(blended)
    return raw, prob


def _with_model(frame: pl.DataFrame, method: str, file_name: str) -> pl.DataFrame:
    scores = model_scores(file_name, FOLDS).rename(
        {
            f"s_{file_name}": f"s_{method}",
            f"crps_t_{file_name}": f"crps_t_{method}",
            f"crps_td_{file_name}": f"crps_td_{method}",
            f"crps_wind_{file_name}": f"crps_wind_{method}",
        }
    )
    return frame.join(scores, on=["station", "valid_time", "lead_days"], how="left", validate="1:1")


@dataclass(frozen=True)
class Round2Methods:
    """The methods of the round-2 run, by role."""

    scores: tuple[str, ...]
    probabilities: tuple[str, ...]
    crps: tuple[str, ...]


def round2_frame(
    ctx: Context,
    *,
    models: Sequence[str] = tuple(MODEL_FILES),
    smoothed: Sequence[str] = ("C0", "C3", "C8"),
    blends: Sequence[tuple[str, str]] = (("C9a", "C3"), ("C9b", "C8")),
) -> tuple[pl.DataFrame, Round2Methods]:
    """The scoring frame of the round-2 methods: references, ``models``, S1 variants of ``smoothed`` and C9 ``blends``.

    ``blends`` pairs a blend label with the model it averages with C0W (the nested single-summer caches of that model
    must exist).
    """
    frame = with_c0b(with_c0s(with_c0p(with_c0_methods(scoring_all(ctx), ctx.frozen))), ctx.frozen)
    for method in models:
        frame = _with_model(frame, method, MODEL_FILES[method])
    c0n, _ = c0n_frame(ctx, ctx.frozen)
    frame = frame.join(
        c0n.with_columns(pl.col("lead_days").cast(pl.Int64)),
        on=["station", "valid_time", "lead_days"],
        how="left",
        validate="1:1",
    )
    scores = ["C0", "C0W", "C0P", "C0S", "C0B", "C0N", *models]
    probabilities = ["C0P", "C0S", *models]
    for base in smoothed:
        frame = frame.with_columns(pl.Series(f"s_{base}+S1", smooth3(frame, f"s_{base}")))
        scores.append(f"{base}+S1")
        if base != "C0":
            probabilities.append(f"{base}+S1")
    for label, base in blends:
        raw, prob = blend_c9(frame, base, MODEL_FILES[base])
        frame = frame.with_columns(pl.Series(f"s_{label}_raw", raw), pl.Series(f"s_{label}", prob))
        scores += [f"{label}_raw", label]
        probabilities.append(label)
    return frame, Round2Methods(scores=tuple(scores), probabilities=tuple(probabilities), crps=("C0", *models))


def _frontier_job(
    job: tuple[str, pl.DataFrame, list[str], FrontierSpec, list[str]],
) -> tuple[str, dict[str, object]]:
    key, frame, methods, spec, references = job
    return key, analyse(frame, methods, spec, references=references)


def frontier_parallel(
    frame: pl.DataFrame,
    methods: Sequence[str],
    *,
    references: Sequence[str],
    workers: int = 12,
    lead3_pooled_only: bool = True,
) -> dict[str, object]:
    """``report.frontier_report`` with the independent analyses spread over processes (same numbers, same seed)."""
    pooled = max(SUMMER_SETS, key=len)
    columns = ["station", "summer", "lead_days", "day", "w", "danger", "base_ok", *[f"s_{m}" for m in methods]]
    slim = frame.select(columns)
    refs = [r for r in references if r in methods]
    jobs: list[tuple[str, pl.DataFrame, list[str], FrontierSpec, list[str]]] = []
    for scope, stations in SCOPES.items():
        for lead in LEADS:
            for summers in SUMMER_SETS:
                if lead == 3 and lead3_pooled_only and summers != pooled:
                    continue
                key = f"{scope}|lead{lead}|{'+'.join(str(s) for s in summers)}"
                jobs.append(
                    (key, slim, list(methods), FrontierSpec(summers=summers, stations=stations, lead=lead), refs)
                )
    for station in STATIONS_ORDER:
        for lead in (1, 2):
            key = f"ST:{station}|lead{lead}|{'+'.join(str(s) for s in pooled)}"
            jobs.append((key, slim, list(methods), FrontierSpec(summers=pooled, stations=(station,), lead=lead), refs))
    out: dict[str, object] = {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for done, (key, result) in enumerate(pool.map(_frontier_job, jobs), start=1):
            out[key] = result
            log(f"frontier: {key} done ({done}/{len(jobs)})")
    return out


def run_reports(
    ctx: Context,
    tag: str,
    *,
    models: Sequence[str] = tuple(MODEL_FILES),
    smoothed: Sequence[str] = ("C0", "C3", "C8"),
    blends: Sequence[tuple[str, str]] = (("C9a", "C3"), ("C9b", "C8")),
    workers: int = 12,
) -> None:
    """Write ``frontier_<tag>``, ``calibration_<tag>``, ``crps_<tag>`` and ``alerts_<tag>`` for the round-2 methods."""
    frame, methods = round2_frame(ctx, models=models, smoothed=smoothed, blends=blends)
    record_candidate(
        "C0N",
        "reference",
        "reference",
        "C0 with T, Td and wind shifted by OLS slopes times the morning's error",
        counted=False,
    )
    for base in smoothed:
        record_candidate(
            f"{base}+S1", "s1", "candidate", f"{base} score replaced by its centered 3-hour mean over hours 06-14 UTC"
        )
    for label, base in blends:
        record_candidate(
            label,
            f"blend-{base}-c0w",
            "candidate",
            f"equal-weight empirical-CDF rank average of {base} and C0W, nested out-of-fold isotonic probability",
        )
    prov = provenance(extra={"methods": list(methods.scores), "tag": tag, "round": 2})
    references = ("C0", "C0W", "C0S", "C0N", "C1", "C3", "C8")
    write_split(
        OUT / f"frontier_{tag}", prov, frontier_parallel(frame, methods.scores, references=references, workers=workers)
    )
    write_split(
        OUT / f"calibration_{tag}",
        prov,
        calibration_report(frame, methods.probabilities, reference="C1", summer_sets=SUMMER_SETS),
    )
    write_split(OUT / f"crps_{tag}", prov, crps_report(frame, methods.crps, reference="C1", summer_sets=SUMMER_SETS))
    write_split(OUT / f"alerts_{tag}", prov, alerts_report(frame, methods.scores, ALL_SUMMERS))


def run_d1(ctx: Context, models: Sequence[str] = ("C1", "C3", "C8")) -> None:
    """Write ``d1_false_alarms``: where the false-alarm hours of C0, C0W, C0N and ``models`` come from (D1)."""
    frame, _ = round2_frame(ctx, models=models, smoothed=(), blends=())
    frame = add_truth_distance(frame, ctx.frozen)
    methods = ("C0", "C0W", "C0N", *models)
    results: dict[str, object] = {}
    for scope in ("OMAA", "ALL8"):
        for lead in (1, 2):
            results[f"{scope}|lead{lead}"] = profile_scope(frame, methods, SCOPES[scope], lead)
    write_split(OUT / "d1_false_alarms", provenance(extra={"methods": list(methods), "round": 2}), results)


def _csv(value: str) -> tuple[str, ...]:
    return tuple(v for v in value.split(",") if v)


def main() -> None:
    """``d1`` or ``report <tag> --models ... --smoothed ... --blends C9a:C3,C9b:C8``."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=["d1", "report"])
    parser.add_argument("tag", nargs="?", default="round2")
    parser.add_argument("--models", default=",".join(MODEL_FILES))
    parser.add_argument("--smoothed", default="C0,C3,C8")
    parser.add_argument("--blends", default="C9a:C3,C9b:C8")
    parser.add_argument("--workers", type=int, default=12)
    args = parser.parse_args()
    ctx = load_context()
    if args.what == "d1":
        run_d1(ctx, _csv(args.models))
        return
    blends = tuple((pair.split(":")[0], pair.split(":")[1]) for pair in _csv(args.blends))
    run_reports(
        ctx, args.tag, models=_csv(args.models), smoothed=_csv(args.smoothed), blends=blends, workers=args.workers
    )


if __name__ == "__main__":
    main()
