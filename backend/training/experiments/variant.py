"""The v1 recipe with a replaceable feature list, for the v2 candidates C1 and C3 (and the base of C5).

``train_variant`` is ``stellar_blaze.ml.train.train_corrector`` with one change: the booster feature columns are
``cold features + extra columns`` instead of ``feature_columns(cfg.feature_set)``. Everything else is the repo's own
code and is called, not copied: fold statistics (``fit_fold_stats``), the calibration and fit masks (``fit_mask``,
``calibration_mask``), the conformal offsets (``fit_symmetric_offsets``), the copulas (``fit_stratum_copulas``), the
joint WBGT grid (``joint_wbgt_value_grid``). With no extra column the output equals ``train_corrector`` plus
``corrected_grids`` to the last bit (checked on real data by ``stage1.check_equivalence``).

Mirrored here, with the reason: ``train_corrector`` and ``corrected_grids`` build the booster matrix from the domain
``FeatureSet`` enum, which has no room for extra columns, and the domain package is not part of this work.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

import lightgbm as lgb
import numpy as np
import polars as pl

from stellar_blaze.adapters.compute.lgbm_corrector import predict_grid
from stellar_blaze.domain.forecast.conformal import STRATUM_BLOCKS, apply_offsets, stratum_key
from stellar_blaze.domain.forecast.features import (
    FeatureSet,
    FoldStats,
    Target,
    build_features,
    feature_columns,
    fit_fold_stats,
)
from stellar_blaze.domain.forecast.grid import F64, LEVELS, cdf
from stellar_blaze.ml.conformal import calibration_mask, fit_mask, fit_symmetric_offsets
from stellar_blaze.ml.quantile_models import MIN_TRAIN_ROWS, lgbm_native_params
from stellar_blaze.ml.train import (
    TrainedCorrector,
    calibrated_value_grids,
    draw_joint_samples,
    fit_stratum_copulas,
    joint_wbgt_value_grid,
    stratum_codes,
    stratum_key_of,
    value_grid,
)
from stellar_blaze.ml.training_config import TrainingConfig

__all__ = ["KEYS", "TrainedVariant", "corrected_variant", "prepare_frame", "train_variant"]

KEYS: Final = ("station", "valid_date", "lead_days", "hour_block")
_JOINT: Final = (Target.T, Target.TD, Target.WIND)
_N_LEVELS: Final = len(LEVELS)


@dataclass(frozen=True, eq=False)
class TrainedVariant:
    """A ``TrainedCorrector`` (boosters, offsets, copulas, fold statistics) and the booster feature columns it used."""

    trained: TrainedCorrector
    columns: tuple[str, ...]


ROW_KEYS: Final = ("station", "valid_time", "lead_days")


def prepare_frame(
    pairs: pl.DataFrame,
    stats: FoldStats,
    extra: pl.DataFrame | None,
    extra_rows: pl.DataFrame | None = None,
) -> pl.DataFrame:
    """``build_features`` rows of the cold set (modelled hours only) with extra columns joined.

    ``extra`` is keyed by ``KEYS`` (station, UTC date, lead, hour-block: the recent-error features); ``extra_rows`` by
    ``ROW_KEYS`` (station, valid time, lead: per-row features such as another model's forecast).
    """
    frame = build_features(pairs, feature_set=FeatureSet.COLD, stats=stats, history=None).filter(
        pl.col("hour_block").is_not_null()
    )
    if extra is not None:
        frame = frame.join(extra, on=list(KEYS), how="left", validate="m:1", maintain_order="left")
    if extra_rows is not None:
        rows = extra_rows.with_columns(pl.col("lead_days").cast(frame.schema["lead_days"]))
        frame = frame.join(rows, on=list(ROW_KEYS), how="left", validate="m:1", maintain_order="left")
    return frame


def _matrix(rows: pl.DataFrame, columns: Sequence[str]) -> F64:
    missing = [name for name in columns if name not in rows.columns]
    if missing:
        raise ValueError(f"the frame lacks the feature columns {missing}")
    return np.ascontiguousarray(
        rows.select(pl.col(name).cast(pl.Float64()) for name in columns).to_numpy(), dtype=np.float64
    )


def _floats(frame: pl.DataFrame, name: str) -> F64:
    return frame[name].cast(pl.Float64()).fill_null(float("nan")).to_numpy().astype(np.float64, copy=False)


def _fit_boosters(
    rows: pl.DataFrame, target: Target, cfg: TrainingConfig, columns: Sequence[str]
) -> tuple[lgb.Booster, ...]:
    label = f"y_{target.value}"
    scored = rows.filter(pl.col(label).cast(pl.Float64()).is_finite())
    if scored.height < MIN_TRAIN_ROWS:
        raise ValueError(f"only {scored.height} rows have {label!r}")
    x = _matrix(scored, columns)
    y = scored[label].cast(pl.Float64()).to_numpy()
    boosters: list[lgb.Booster] = []
    for level in LEVELS:
        params = lgbm_native_params(cfg.lgbm, alpha=level)
        boosters.append(
            lgb.train(
                params,
                lgb.Dataset(x, label=y, feature_name=list(columns), params=params),
                num_boost_round=cfg.lgbm.n_estimators,
            )
        )
    return tuple(boosters)


def train_variant(
    pairs: pl.DataFrame,
    cfg: TrainingConfig,
    *,
    cfg_sha256: str,
    extra: pl.DataFrame | None = None,
    extra_columns: Sequence[str] = (),
    wbgt: bool = False,
    extra_rows: pl.DataFrame | None = None,
) -> TrainedVariant:
    """Fit boosters, conformal offsets and copulas on ``pairs``.

    ``extra`` holds one row per ``KEYS`` with the ``extra_columns`` (for example the recent-error features); a missing
    value is NaN for LightGBM and is never filled. The calibration window follows ``cfg.calibration_window``.

    ``wbgt`` also fits the joint-method WBGT offsets (a Liljegren solve of 50 samples per calibration row). The danger
    event is a TWL event, so the warning scores do not need them; they are fitted only where a WBGT CRPS is reported.

    Raises:
        ValueError: ``cfg`` asks for the direct WBGT method (not mirrored), or a stratum has no calibration row.
    """
    if cfg.wbgt_method != "joint":
        raise ValueError("train_variant mirrors the joint WBGT method only")
    columns = (*feature_columns(FeatureSet.COLD), *extra_columns)
    window = cfg.calibration_window
    summer = pl.col("summer") if "summer" in pairs.columns else pl.col("valid_time").dt.year().cast(pl.Int16())
    calendar = pairs.select(pl.col("valid_time").dt.date().alias("valid_date"), summer.alias("summer"))
    stats = fit_fold_stats(pairs.filter(fit_mask(calendar, window) | calibration_mask(calendar, window)))
    frame = prepare_frame(pairs, stats, extra, extra_rows)
    in_fit, in_cal = fit_mask(frame, window), calibration_mask(frame, window)
    fit_rows, cal = frame.filter(in_fit), frame.filter(in_cal)
    if cal.height == 0:
        raise ValueError(f"no calibration rows in the {window!r} window")
    lead = cal["lead_days"].cast(pl.Int8()).to_numpy()
    block = cal["hour_block"]
    codes = stratum_codes(lead, block)
    expected = {stratum_key(lead_id, name) for lead_id in cfg.leads for name in STRATUM_BLOCKS}
    absent = sorted(expected - {stratum_key_of(code) for code in np.unique(codes).tolist()})
    if absent:
        raise ValueError(f"the calibration rows have no row in the strata {absent}")
    boosters = {target: _fit_boosters(fit_rows, target, cfg, columns) for target in _JOINT}
    x_cal = _matrix(cal, columns)
    error_grids = {target: predict_grid(boosters[target], x_cal) for target in _JOINT}
    raw = {target: _floats(cal, f"raw_{target.value}") for target in Target}
    truth_error = {target: _floats(cal, f"y_{target.value}") for target in Target}
    offsets = {
        target: fit_symmetric_offsets(error_grids[target], truth_error[target], lead, block, target=target)
        for target in _JOINT
    }
    merged_joint = offsets[Target.T].merge(offsets[Target.TD]).merge(offsets[Target.WIND])
    values = calibrated_value_grids(error_grids, raw, lead, block, merged_joint)
    pit = np.stack([cdf(values[target], raw[target] + truth_error[target]) for target in _JOINT], axis=1)
    copulas, fallback = fit_stratum_copulas(pit, lead, block, leads=cfg.leads)
    rejected = 0
    merged = merged_joint
    if wbgt:
        joint, rejected = joint_wbgt_value_grid(cal, values, copulas, cfg, codes)
        offsets[Target.WBGT] = fit_symmetric_offsets(
            joint - raw[Target.WBGT][:, None], truth_error[Target.WBGT], lead, block, target=Target.WBGT
        )
        merged = merged_joint.merge(offsets[Target.WBGT])
    used = frame.filter(in_fit | in_cal)
    trained = TrainedCorrector(
        cfg=cfg,
        cfg_sha256=cfg_sha256,
        boosters=boosters,
        offsets=merged,
        copulas=copulas,
        copula_fallback=fallback,
        stats=stats,
        train_rows=fit_rows.height,
        cal_rows=cal.height,
        wbgt_rejected_rows=rejected,
        summers=tuple(sorted(int(y) for y in used["summer"].unique().to_list())),
        stations=tuple(sorted(str(s) for s in used["station"].unique().to_list())),
    )
    return TrainedVariant(trained=trained, columns=tuple(columns))


def corrected_variant(
    variant: TrainedVariant, rows: pl.DataFrame, *, samples: bool = True, wbgt: bool = False
) -> tuple[dict[Target, F64], F64 | None]:
    """The calibrated ``(n, 19)`` value grids of t, td and wind of ``rows`` and, optionally, the joint samples and WBGT.

    ``rows`` is a ``prepare_frame`` frame of modelled hours. Same recipe as ``ml.predict.corrected_grids``: booster
    error grids, conformal offsets of the row's stratum, the raw forecast added; then the joint samples through the
    stratum's copula (``draw_joint_samples``: the draws ``joint_wbgt_value_grid`` makes, without the WBGT solver).
    ``wbgt`` also returns the WBGT grid (the variant must have been trained with ``wbgt=True``).
    """
    trained = variant.trained
    cfg = trained.cfg
    x = _matrix(rows, variant.columns)
    lead = rows["lead_days"].cast(pl.Int8()).to_numpy()
    block = rows["hour_block"]
    raw = {target: _floats(rows, f"raw_{target.value}") for target in Target}
    error_grids = {target: predict_grid(trained.boosters[target], x) for target in _JOINT}
    values = calibrated_value_grids(error_grids, raw, lead, block, trained.offsets)
    codes = stratum_codes(lead, block)
    drawn: F64 | None = None
    grids: dict[Target, F64] = dict(values)
    if wbgt:
        drawn = np.full((rows.height, cfg.n_joint_samples, 3), np.nan, dtype=np.float64)
        joint, _ = joint_wbgt_value_grid(rows, values, trained.copulas, cfg, codes, samples_out=drawn)
        error = joint - raw[Target.WBGT][:, None]
        grids[Target.WBGT] = value_grid(
            apply_offsets(error, lead, block, trained.offsets, Target.WBGT), raw[Target.WBGT], Target.WBGT
        )
    elif samples:
        drawn = draw_joint_samples(values, trained.copulas, cfg, codes)
    return grids, drawn
