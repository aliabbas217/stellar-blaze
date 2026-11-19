"""C4: a direct danger-hour classifier (LightGBM binary on the real event), with nested configuration choice.

The label is the scoreboard's danger hour of the TRAINING rows (truth effective TWL in the High or Red zone; the truth
does not depend on the lead, so it is computed once per station-hour). The features are the cold set of v1, optionally
the recent-error features of C3, and the raw TWL of the forecast (the C0 score itself); the booster is monotone
increasing in the raw WBGT and decreasing in the raw TWL. Nothing of the held-out summer is used for fitting, for the
choice of the configuration or for the calibration:

* the configuration is chosen among the eight registered ones by an inner leave-one-summer-out over the training
  summers (each inner model trained on one training summer, weighted log-loss on the other); configurations within 1%
  of the best tie and the simpler one wins (rule 6.1's tie-break);
* the isotonic map (per lead, monotone increasing) is fitted on the chosen configuration's out-of-fold predictions of
  the training summers, then applied to the outer model's predictions.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

import lightgbm as lgb
import numpy as np
import polars as pl
from sklearn.isotonic import IsotonicRegression

from stellar_blaze.domain.forecast.features import FeatureSet, feature_columns, fit_fold_stats
from stellar_blaze.domain.forecast.grid import F64
from stellar_blaze.domain.risk.levels import Zone, zone_of
from stellar_blaze.domain.risk.twl_samples import effective_twl
from stellar_blaze.ml.conformal import calibration_mask, fit_mask
from stellar_blaze.ml.selection import HYPERPARAMETER_GRID
from stellar_blaze.ml.twl_rows import frozen_withdrawal, truth_raw_twl
from training.experiments.common import log
from training.experiments.events import Frozen
from training.experiments.foldrun import CACHE, Context, FoldSpec
from training.experiments.parallel import parallel_raw_twl
from training.experiments.variant import KEYS, prepare_frame

__all__ = ["ClassifierResult", "danger_table", "raw_twl_table", "run_classifier_fold"]

_CALENDAR: Final = "calibration_window"
LABEL: Final = "danger"
_PARAMS: Final[dict[str, object]] = {
    "objective": "binary",
    "learning_rate": 0.05,
    "feature_fraction": 0.8,
    "bagging_fraction": 0.8,
    "bagging_freq": 1,
    "lambda_l2": 1.0,
    "seed": 20261119,
    "num_threads": 8,
    "deterministic": True,
    "force_row_wise": True,
    "verbosity": -1,
}
_TIE: Final = 0.01


@dataclass(frozen=True)
class ClassifierResult:
    """Per-row outputs of one fold: raw and isotonic P(danger), and the configuration the inner folds chose."""

    rows: pl.DataFrame
    config: tuple[int, int, int]
    inner_scores: dict[str, float]


def danger_table(ctx: Context) -> pl.DataFrame:
    """Truth danger per station-hour (hours 02-15, every summer): ``station``, ``valid_time``, ``danger``,
    ``truth_ok``."""
    path = CACHE / "danger_table.parquet"
    if path.exists():
        return pl.read_parquet(path)
    frozen: Frozen = ctx.frozen
    gold = ctx.pairs.filter((pl.col("model") == "ecmwf_ifs025") & (pl.col("lead_days") == 1)).sort(
        "station", "valid_time"
    )
    truth = truth_raw_twl(gold)
    enabled = frozen.ruleset.twl_withdrawal.enabled
    eff = effective_twl(
        truth,
        margin_w_m2=frozen.params.twl_margin_w_m2,
        withdrawal=frozen_withdrawal(frozen.ruleset) if enabled else None,
        t_c=gold["obs_t_c"].cast(pl.Float64).fill_null(float("nan")).to_numpy().astype(np.float64),
        tnwb_c=None,
    )
    ok = np.isfinite(eff)
    danger = np.asarray(zone_of(eff, frozen.edges) >= int(Zone.HIGH), dtype=np.bool_) & ok
    table = pl.DataFrame(
        {"station": gold["station"], "valid_time": gold["valid_time"], "danger": danger, "truth_ok": ok}
    )
    CACHE.mkdir(parents=True, exist_ok=True)
    table.write_parquet(path)
    return table


def raw_twl_table(ctx: Context) -> pl.DataFrame:
    """The raw forecast TWL (no margin) of every IFS row (leads 1-7, hours 02-15): ``station``, ``valid_time``,
    ``lead_days``, ``raw_twl``."""
    path = CACHE / "raw_twl_table.parquet"
    if path.exists():
        return pl.read_parquet(path)
    gold = ctx.pairs.filter(pl.col("model") == "ecmwf_ifs025").sort("station", "lead_days", "valid_time")
    values = parallel_raw_twl(gold)
    table = pl.DataFrame(
        {
            "station": gold["station"],
            "valid_time": gold["valid_time"],
            "lead_days": gold["lead_days"].cast(pl.Int64),
            "raw_twl": values,
        }
    )
    table.write_parquet(path)
    return table


def _frame(
    pairs: pl.DataFrame, stats_pairs: pl.DataFrame, extra: pl.DataFrame | None, ctx: Context, window: str
) -> tuple[pl.DataFrame, object]:
    calendar = stats_pairs.select(pl.col("valid_time").dt.date().alias("valid_date"), pl.col("summer"))
    stats = fit_fold_stats(stats_pairs.filter(fit_mask(calendar, window) | calibration_mask(calendar, window)))  # type: ignore[arg-type]
    frame = prepare_frame(pairs, stats, extra)
    frame = frame.join(danger_table(ctx), on=["station", "valid_time"], how="left", validate="m:1")
    frame = frame.join(raw_twl_table(ctx), on=["station", "valid_time", "lead_days"], how="left", validate="m:1")
    return frame, stats


def _matrix(frame: pl.DataFrame, columns: Sequence[str]) -> F64:
    return np.ascontiguousarray(
        frame.select(pl.col(c).cast(pl.Float64()) for c in columns).to_numpy(), dtype=np.float64
    )


def _fit(x: F64, y: F64, columns: Sequence[str], config: tuple[int, int, int]) -> lgb.Booster:
    leaves, child, trees = config
    monotone = [1 if c == "wbgt_fc_c" else (-1 if c == "raw_twl" else 0) for c in columns]
    params = {**_PARAMS, "num_leaves": leaves, "min_data_in_leaf": child, "monotone_constraints": monotone}
    return lgb.train(params, lgb.Dataset(x, label=y, feature_name=list(columns), params=params), num_boost_round=trees)


def _logloss(p: F64, y: F64, w: F64) -> float:
    q = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.sum(w * (y * np.log(q) + (1 - y) * np.log(1 - q))) / np.sum(w))


def _select(scores: dict[tuple[int, int, int], float]) -> tuple[int, int, int]:
    best = min(scores.values())
    tied = [c for c, s in scores.items() if s <= best * (1 + _TIE)]
    return sorted(tied, key=lambda c: (c[0], c[2], -c[1]))[0]


def run_classifier_fold(
    name: str,
    spec: FoldSpec,
    ctx: Context,
    scoring: pl.DataFrame,
    *,
    extra: pl.DataFrame | None,
    extra_columns: Sequence[str],
) -> ClassifierResult:
    """Fit the classifier on ``spec.train`` (configuration and isotonic map nested inside them), score
    ``spec.held_out``.

    ``scoring`` is the scoring frame (``base_ok``, ``w``, ``danger`` of the scored rows) used to weight the inner
    scores and the isotonic fit on the scored hours only.
    """
    path = CACHE / f"{name}__{spec.held_out}__train{'-'.join(str(s) for s in spec.train)}.parquet"
    window = ctx.cfg.calibration_window
    columns = (*feature_columns(FeatureSet.COLD), *extra_columns, "raw_twl")
    keys = ["station", "valid_time", "lead_days"]
    scored = scoring.filter(pl.col("base_ok")).select(*keys, "w", "danger", "summer")

    def prepared(summers: Sequence[int], fit_summers: Sequence[int]) -> tuple[pl.DataFrame, object]:
        pairs = ctx.pairs.filter(pl.col("summer").is_in(list(summers)))
        stats_pairs = ctx.pairs.filter(pl.col("summer").is_in(list(fit_summers)))
        return _frame(pairs, stats_pairs, extra, ctx, window)

    def training(frame: pl.DataFrame) -> tuple[F64, F64]:
        calendar = frame.select("valid_date", "summer")
        use = (fit_mask(calendar, window) | calibration_mask(calendar, window)).to_numpy()
        labelled = frame.filter(pl.Series(use) & pl.col("truth_ok").fill_null(False) & pl.col("raw_twl").is_finite())
        return _matrix(labelled, columns), labelled[LABEL].cast(pl.Float64).to_numpy().astype(np.float64)

    def evaluation(frame: pl.DataFrame) -> pl.DataFrame:
        rows = frame.filter(pl.col("lead_days").is_in([1, 2, 3]) & pl.col("hour_utc").is_between(6, 14))
        return rows.join(scored.drop("danger", "summer"), on=keys, how="inner", validate="1:1")

    # inner folds: every configuration, each training summer predicted by a model trained on the other training summer
    inner: dict[tuple[int, int, int], list[float]] = {c: [] for c in HYPERPARAMETER_GRID}
    oof: dict[tuple[int, int, int], list[pl.DataFrame]] = {c: [] for c in HYPERPARAMETER_GRID}
    for held in spec.train:
        others = [s for s in spec.train if s != held]
        train_frame, _ = prepared(others, others)
        x, y = training(train_frame)
        test_frame, _ = prepared([held], others)
        rows = evaluation(test_frame)
        labelled = rows.filter(pl.col("truth_ok").fill_null(False) & pl.col("raw_twl").is_finite())
        xt = _matrix(labelled, columns)
        yt = labelled[LABEL].cast(pl.Float64).to_numpy().astype(np.float64)
        wt = labelled["w"].to_numpy().astype(np.float64)
        for config in HYPERPARAMETER_GRID:
            booster = _fit(x, y, columns, config)
            p = np.asarray(booster.predict(xt), dtype=np.float64)
            inner[config].append(_logloss(p, yt, wt))
            oof[config].append(labelled.select(*keys, "w", pl.Series("p", p), pl.Series("y", yt)))
        log(f"{name}: held-out {spec.held_out}: inner fold {held} done")
    mean_scores = {c: float(np.mean(v)) for c, v in inner.items()}
    config = _select(mean_scores)
    calibration = pl.concat(oof[config])
    isotonic = {}
    for lead in (1, 2, 3):
        part = calibration.filter(pl.col("lead_days") == lead)
        iso = IsotonicRegression(y_min=0.0, y_max=1.0, increasing=True, out_of_bounds="clip")
        iso.fit(part["p"].to_numpy(), part["y"].to_numpy(), sample_weight=part["w"].to_numpy())
        isotonic[lead] = iso
    # the outer model on both training summers
    train_frame, _ = prepared(spec.train, spec.train)
    x, y = training(train_frame)
    booster = _fit(x, y, columns, config)
    test_frame, _ = prepared([spec.held_out], spec.train)
    rows = evaluation(test_frame)
    xt = _matrix(rows, columns)
    ok = np.isfinite(xt[:, columns.index("raw_twl")])
    p = np.full(rows.height, np.nan)
    p[ok] = np.asarray(booster.predict(xt[ok]), dtype=np.float64)
    pi = np.full(rows.height, np.nan)
    row_leads = rows["lead_days"].to_numpy()
    for ld, iso in isotonic.items():
        sel = ok & (row_leads == ld)
        pi[sel] = iso.predict(p[sel])
    out = rows.select(*keys, pl.Series("p_raw", p), pl.Series("p_iso", pi))
    out.write_parquet(path)
    return ClassifierResult(
        rows=out, config=config, inner_scores={f"{c[0]}-{c[1]}-{c[2]}": s for c, s in mean_scores.items()}
    )


# the reference to ``KEYS`` keeps the join keys of ``variant`` and this module visibly the same
_ = KEYS
