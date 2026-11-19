"""C0N, the reference that answers "do we need the model?": the raw forecast shifted by the morning's error.

C0 with the raw T, Td and wind of the lead-``L`` IFS forecast shifted by ``b * sderr`` (the same-day early error of
``same_day``) before the zone engine (plan amendment 3):

* ``T' = T + b_T sderr_t``, ``Td' = Td + b_Td sderr_td``, ``wind' = max(0, wind + b_w sderr_wind)``, the dew point
  capped at the shifted temperature, radiation and pressure raw, then margin 7 W/m2 and the zone engine exactly as C0;
* the six slopes are ordinary least squares through the origin of the target error (observed minus the lead-``L``
  forecast) on ``sderr`` of the same variable, pooled over stations and leads 1-3, one per variable and hour block
  (``peak`` 06-10, ``late`` 11-15 UTC; rows of 06-14 UTC), fitted on the two training summers only;
* a row with no ``sderr`` is shifted by zero (it is C0's score).

The score is ``115 - effective TWL`` (positive: the registered rule warns), the same orientation as C0.
"""

from collections.abc import Mapping
from typing import Final

import numpy as np
import polars as pl

from stellar_blaze.domain.risk.twl_samples import effective_twl, withdrawal_limits
from stellar_blaze.domain.weather.models import NwpModel
from training.experiments.common import ALL_SUMMERS, WORKING_HOURS_UTC, log
from training.experiments.events import Frozen
from training.experiments.foldrun import CACHE, Context
from training.experiments.parallel import parallel_raw_twl
from training.experiments.same_day import same_day_features

__all__ = ["BLOCKS", "VARIABLES", "c0n_frame", "fit_slopes", "ols_through_origin", "shifted_inputs"]

VARIABLES: Final[tuple[str, ...]] = ("t", "td", "wind")
BLOCKS: Final[tuple[str, ...]] = ("peak", "late")
_FC: Final = {"t": "fc_t_c", "td": "fc_td_c", "wind": "fc_wind_ms"}
_OBS: Final = {"t": "obs_t_c", "td": "obs_td_c", "wind": "obs_wind_ms"}
_IFS: Final = NwpModel.ECMWF_IFS025.value


def ols_through_origin(x: np.ndarray, y: np.ndarray) -> float:
    """The least-squares slope of ``y`` on ``x`` through the origin over the rows where both are finite (0 if none)."""
    ok = np.isfinite(x) & np.isfinite(y)
    denominator = float(np.sum(x[ok] ** 2))
    return float(np.sum(x[ok] * y[ok]) / denominator) if denominator > 0.0 else 0.0


def _block_of(hour: pl.Expr) -> pl.Expr:
    return pl.when(hour < 11).then(pl.lit("peak")).otherwise(pl.lit("late"))


def working_rows(ctx: Context) -> pl.DataFrame:
    """IFS rows of leads 1-3 and 06-14 UTC in the scoring frame's order, with the morning's errors joined on."""
    gold = ctx.pairs.filter(pl.col("model") == _IFS)
    rows = (
        gold.filter(
            pl.col("lead_days").is_in([1, 2, 3]) & pl.col("valid_time").dt.hour().is_in(list(WORKING_HOURS_UTC))
        )
        .sort("station", "lead_days", "valid_time")
        .with_columns(
            pl.col("valid_time").dt.date().alias("valid_date"),
            _block_of(pl.col("valid_time").dt.hour()).alias("block"),
            pl.col("lead_days").cast(pl.Int64),
        )
    )
    morning = (
        same_day_features(ctx.pairs, blocks=("peak",))
        .drop("hour_block", "ssrc", *(f"s5err_{v}" for v in VARIABLES))
        .with_columns(pl.col("lead_days").cast(pl.Int64))
    )
    return rows.join(
        morning, on=["station", "valid_date", "lead_days"], how="left", validate="m:1", maintain_order="left"
    )


def fit_slopes(rows: pl.DataFrame) -> dict[str, float]:
    """The six slopes ``{variable}|{block}`` of training ``rows`` (``block``, ``sderr_*``, ``fc_*``, ``obs_*``)."""
    out: dict[str, float] = {}
    for block in BLOCKS:
        part = rows.filter(pl.col("block") == block)
        for v in VARIABLES:
            x = part[f"sderr_{v}"].cast(pl.Float64).fill_null(float("nan")).to_numpy()
            y = (part[_OBS[v]].fill_nan(None) - part[_FC[v]].fill_nan(None)).cast(pl.Float64).fill_null(float("nan"))
            out[f"{v}|{block}"] = ols_through_origin(x, y.to_numpy())
    return out


def shifted_inputs(rows: pl.DataFrame, slopes: Mapping[str, float]) -> pl.DataFrame:
    """``rows`` with ``fc_t_c``, ``fc_td_c`` and ``fc_wind_ms`` shifted (a row with no ``sderr`` is not shifted)."""
    block = rows["block"].to_numpy()
    shifted: dict[str, np.ndarray] = {}
    for v in VARIABLES:
        beta = np.where(block == "peak", slopes[f"{v}|peak"], slopes[f"{v}|late"])
        early = rows[f"sderr_{v}"].cast(pl.Float64).fill_null(0.0).to_numpy()
        shifted[v] = rows[_FC[v]].cast(pl.Float64).to_numpy() + beta * early
    shifted["wind"] = np.maximum(shifted["wind"], 0.0)
    shifted["td"] = np.minimum(shifted["td"], shifted["t"])
    return rows.with_columns(*(pl.Series(_FC[v], shifted[v]) for v in VARIABLES))


def c0n_frame(ctx: Context, frozen: Frozen) -> tuple[pl.DataFrame, dict[str, dict[str, float]]]:
    """``(station, valid_time, lead_days, s_C0N)`` for the three held-out summers and each fold's slopes (cached)."""
    path = CACHE / "C0N.parquet"
    rows = working_rows(ctx)
    slopes_by_fold: dict[str, dict[str, float]] = {}
    parts = []
    for held in ALL_SUMMERS:
        slopes = fit_slopes(rows.filter(pl.col("summer") != held))
        slopes_by_fold[str(held)] = slopes
        log(f"C0N fold {held}: slopes {slopes}")
    if path.exists():
        return pl.read_parquet(path), slopes_by_fold
    for held in ALL_SUMMERS:
        part = rows.filter(pl.col("summer") == held)
        moved = shifted_inputs(part, slopes_by_fold[str(held)])
        twl = parallel_raw_twl(moved, workers=12)
        eff = effective_twl(
            twl,
            margin_w_m2=frozen.params.twl_margin_w_m2,
            withdrawal=withdrawal_limits(frozen.ruleset),
            t_c=moved["fc_t_c"].cast(pl.Float64).to_numpy(),
            tnwb_c=None,
        )
        parts.append(
            part.select("station", "valid_time", "lead_days").with_columns(
                pl.Series("s_C0N", frozen.edges.medium_min - eff)
            )
        )
    out = pl.concat(parts)
    out.write_parquet(path)
    return out, slopes_by_fold
