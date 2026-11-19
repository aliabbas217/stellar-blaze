"""The v1 pipeline with the learner replaced by precomputed error grids (C5: the neural network trains elsewhere).

The neural network needs torch, which lives in the research venv, not in the repo-compatible one. So the work is split
at the one interface where a learner is replaceable: ``export_fold`` writes the fit, calibration and test matrices of
a fold, the network (``nn_train``, research venv) writes ``(n, 3, 19)`` error-quantile grids for the calibration and
test rows, and ``import_fold`` runs everything after the learner exactly as ``variant.train_variant`` does (conformal
offsets per lead x hour-block, Gaussian copulas, 50 joint samples, the product's TWL solver, P(High or Red) and CRPS).

``check_with_lightgbm`` feeds the LightGBM grids of ``variant`` through the same ``import_fold`` path and returns the
largest difference of the resulting CRPS from ``variant`` (zero), which is what makes the split trustworthy.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Final

import numpy as np
import polars as pl

from stellar_blaze.domain.forecast.conformal import STRATUM_BLOCKS, stratum_key
from stellar_blaze.domain.forecast.features import FeatureSet, Target, feature_columns, fit_fold_stats
from stellar_blaze.domain.forecast.grid import F64, cdf
from stellar_blaze.ml.conformal import calibration_mask, fit_mask, fit_symmetric_offsets
from stellar_blaze.ml.train import (
    calibrated_value_grids,
    draw_joint_samples,
    fit_stratum_copulas,
    stratum_codes,
    stratum_key_of,
)
from stellar_blaze.ml.training_config import TrainingConfig
from training.experiments.foldrun import CACHE, SCORED_LEADS, WORKING_HOURS, Context, FoldSpec, _crps_column
from training.experiments.parallel import exceed_share, parallel_effective
from training.experiments.variant import prepare_frame

__all__ = ["FoldSplit", "export_fold", "finish_fold", "split_training"]

_JOINT: Final = (Target.T, Target.TD, Target.WIND)
_TARGET_NAMES: Final = ("t", "td", "wind")
N_LEVELS: Final = 19


@dataclass(frozen=True, eq=False)
class FoldSplit:
    """The training frame of a fold split into fit and calibration rows, and the held-out frame to predict."""

    fit: pl.DataFrame
    cal: pl.DataFrame
    test: pl.DataFrame
    columns: tuple[str, ...]


def split_training(ctx: Context, spec: FoldSpec, extra: pl.DataFrame | None, extra_columns: Sequence[str]) -> FoldSplit:
    """Fit rows, calibration rows (v1's window) of the training summers and the scored rows of the held-out summer."""
    cfg = ctx.cfg
    window = cfg.calibration_window
    train = ctx.pairs.filter(pl.col("summer").is_in(list(spec.train)))
    test = ctx.pairs.filter(pl.col("summer") == spec.held_out)
    calendar = train.select(pl.col("valid_time").dt.date().alias("valid_date"), pl.col("summer"))
    stats = fit_fold_stats(train.filter(fit_mask(calendar, window) | calibration_mask(calendar, window)))
    frame = prepare_frame(train, stats, extra)
    fit = frame.filter(fit_mask(frame, window))
    cal = frame.filter(calibration_mask(frame, window))
    scored = prepare_frame(test, stats, extra).filter(
        pl.col("lead_days").is_in(list(SCORED_LEADS)) & pl.col("hour_utc").is_in(list(WORKING_HOURS))
    )
    return FoldSplit(fit, cal, scored, (*feature_columns(FeatureSet.COLD), *extra_columns))


def export_fold(split: FoldSplit, path: str) -> None:
    """Write the matrices of a fold for the network trainer: features, the three error targets, station ids, roles."""
    stations = sorted(set(split.fit["station"].to_list()) | set(split.test["station"].to_list()))
    index = {s: i for i, s in enumerate(stations)}

    def block(frame: pl.DataFrame) -> dict[str, F64]:
        x = np.ascontiguousarray(
            frame.select(pl.col(c).cast(pl.Float64()) for c in split.columns).to_numpy(), dtype=np.float64
        )
        y = np.column_stack(
            [
                frame[f"y_{n}"].cast(pl.Float64).fill_null(float("nan")).to_numpy().astype(np.float64)
                for n in _TARGET_NAMES
            ]
        )
        station = np.array([index[s] for s in frame["station"].to_list()], dtype=np.int64)
        return {"x": x, "y": y, "station": station.astype(np.float64)}

    parts = {"fit": block(split.fit), "cal": block(split.cal), "test": block(split.test)}
    # an inner time block for early stopping: fit rows from 8 to 28 August (summer days 86-106) of each summer
    day_of = split.fit.select(
        ((pl.col("valid_date") - pl.date(pl.col("summer"), 5, 15)).dt.total_days() + 1).alias("d")
    )["d"].to_numpy()
    val = (day_of >= 86) & (day_of <= 106)
    payload: dict[str, Any] = {"columns": np.array(split.columns), "n_stations": np.array(len(stations)), "val": val}
    payload.update({f"{role}_{k}": v for role, d in parts.items() for k, v in d.items()})
    np.savez_compressed(path, **payload)


def finish_fold(
    name: str,
    spec: FoldSpec,
    ctx: Context,
    split: FoldSplit,
    grids_cal: dict[Target, F64],
    grids_test: dict[Target, F64],
) -> pl.DataFrame:
    """Everything after the learner: offsets, copulas, joint samples, TWL, P(High or Red) and CRPS; cached like a
    fold run.

    ``grids_*`` are error-quantile grids ``(n, 19)`` (truth minus forecast) per target, sorted along the levels.
    """
    cfg: TrainingConfig = ctx.cfg
    cal = split.cal
    lead = cal["lead_days"].cast(pl.Int8()).to_numpy()
    block = cal["hour_block"]
    codes = stratum_codes(lead, block)
    expected = {stratum_key(lead_id, b) for lead_id in cfg.leads for b in STRATUM_BLOCKS}
    absent = sorted(expected - {stratum_key_of(c) for c in np.unique(codes).tolist()})
    if absent:
        raise ValueError(f"the calibration rows have no row in the strata {absent}")

    def floats(frame: pl.DataFrame, col: str) -> F64:
        return frame[col].cast(pl.Float64()).fill_null(float("nan")).to_numpy().astype(np.float64, copy=False)

    raw = {t: floats(cal, f"raw_{t.value}") for t in Target}
    truth_error = {t: floats(cal, f"y_{t.value}") for t in Target}
    offsets = {t: fit_symmetric_offsets(grids_cal[t], truth_error[t], lead, block, target=t) for t in _JOINT}
    merged = offsets[Target.T].merge(offsets[Target.TD]).merge(offsets[Target.WIND])
    values = calibrated_value_grids(grids_cal, raw, lead, block, merged)
    pit = np.stack([cdf(values[t], raw[t] + truth_error[t]) for t in _JOINT], axis=1)
    copulas, _ = fit_stratum_copulas(pit, lead, block, leads=cfg.leads)

    test = split.test
    lead_t = test["lead_days"].cast(pl.Int8()).to_numpy()
    block_t = test["hour_block"]
    raw_t = {t: floats(test, f"raw_{t.value}") for t in Target}
    values_t = calibrated_value_grids(grids_test, raw_t, lead_t, block_t, merged)
    samples = draw_joint_samples(values_t, copulas, cfg, stratum_codes(lead_t, block_t))
    effective = parallel_effective(test, samples, ctx.frozen.ruleset, ctx.frozen.params)
    share, n_finite = exceed_share(effective, ctx.frozen.edges)
    out = pl.DataFrame(
        {
            "station": test["station"],
            "valid_time": test["valid_time"],
            "lead_days": test["lead_days"].cast(pl.Int64),
            "p_high": share,
            "n_finite": n_finite,
            **{f"crps_{n}": _crps_column(test, values_t, n, t) for n, t in zip(_TARGET_NAMES, _JOINT, strict=True)},
        }
    )
    path = CACHE / f"{name}__{spec.held_out}__train{'-'.join(str(s) for s in spec.train)}.parquet"
    out.write_parquet(path)
    return out


def check_with_lightgbm(ctx: Context, spec: FoldSpec) -> float:
    """Largest CRPS and P(High) difference between ``finish_fold`` fed with LightGBM grids and ``run_fold`` (C1).

    The learner here is the repo's boosters (``variant.train_variant``); everything after is ``finish_fold``. Zero
    means the export/import split changes nothing but the learner.
    """
    from stellar_blaze.adapters.compute.lgbm_corrector import predict_grid
    from training.experiments.foldrun import run_fold
    from training.experiments.variant import train_variant

    split = split_training(ctx, spec, None, ())
    trained = train_variant(
        ctx.pairs.filter(pl.col("summer").is_in(list(spec.train))), ctx.cfg, cfg_sha256=ctx.cfg_sha256
    ).trained

    def grids(frame: pl.DataFrame) -> dict[Target, F64]:
        x = np.ascontiguousarray(
            frame.select(pl.col(c).cast(pl.Float64()) for c in split.columns).to_numpy(), dtype=np.float64
        )
        return {t: predict_grid(trained.boosters[t], x) for t in _JOINT}

    mine = finish_fold("CHECK_split", spec, ctx, split, grids(split.cal), grids(split.test))
    reference = run_fold("C1", spec, ctx)
    joined = mine.join(reference, on=["station", "valid_time", "lead_days"], suffix="_ref", validate="1:1")
    gaps = [
        float(np.nanmax(np.abs(joined[c].to_numpy() - joined[f"{c}_ref"].to_numpy())))
        for c in ("p_high", "crps_t", "crps_td", "crps_wind")
    ]
    return max(gaps)
