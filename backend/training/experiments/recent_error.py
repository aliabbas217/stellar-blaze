"""C3 features: trailing-k-day recent error of the raw forecast at the station, and the causality guard.

Availability rule (derived, plan section 4):

* a lead-``L`` forecast for valid time ``V`` (UTC date ``D``, hour ``h``) is the value "predicted ``24 * L`` hours
before
  valid time" (Open-Meteo Previous Runs ``<var>_previous_day<L>``, data doc 2026-11-11 section on previous runs), so it
  is issued at ``V - 24 L`` hours, which is hour ``h`` of date ``D - L``;
* the daily recent-error value of a UTC date ``X`` is the mean over that date's hours of one hour-block of
  ``observed - raw forecast`` (lead-1 IFS rows, so the forecast of date ``X`` was itself issued on ``X - 1``); it is
  complete at ``X + 1`` 00:00 UTC, so it exists at issue time only if ``X + 1 <= D - L``, that is ``X <= D - L - 1``;
* the window of size ``k`` is the dates ``D - L - k`` to ``D - L - 1``; the feature is the mean of the daily values of
  the dates that have data (a date with no observation is skipped, an empty window is null and is never filled).

This is the repo's own L3 rule (``domain.forecast.features.history_features``: dates ``D - L - 7`` to ``D - L - 1``),
here with three window sizes, observed-minus-forecast sign (the target's sign) and no station climatology. It is
conservative: the hours of the issue date before the issue hour are known operationally and are not used.

``causal_violations`` is the guard: it recomputes, for every feature row, the latest source date that fed each window
and
returns the rows where it is not strictly before the issue date. The unit test makes a leaky builder fail it.
"""

from collections.abc import Sequence
from typing import Final

import polars as pl

from stellar_blaze.domain.forecast.features import hour_block_expr
from stellar_blaze.domain.weather.models import NwpModel

__all__ = [
    "RECENT_COLUMNS",
    "RECENT_WINDOWS",
    "VARIABLES",
    "causal_violations",
    "recent_error_features",
    "window_dates",
]

RECENT_WINDOWS: Final[tuple[int, ...]] = (3, 7, 14)
VARIABLES: Final[tuple[str, ...]] = ("t", "td", "wind")
_OBS: Final = {"t": "obs_t_c", "td": "obs_td_c", "wind": "obs_wind_ms"}
_FC: Final = {"t": "fc_t_c", "td": "fc_td_c", "wind": "fc_wind_ms"}
_IFS: Final = NwpModel.ECMWF_IFS025.value
_KEYS: Final = ("station", "valid_date", "lead_days", "hour_block")
RECENT_COLUMNS: Final[tuple[str, ...]] = tuple(f"rerr{k}_{v}" for k in RECENT_WINDOWS for v in VARIABLES)


def window_dates(valid_date: pl.Expr, lead_days: pl.Expr, back: int) -> pl.Expr:
    """The source date ``back`` days before the issue date of a forecast: ``D - L - back`` (``back >= 1``)."""
    return valid_date - pl.duration(days=lead_days.cast(pl.Int32) + back)


def _daily_errors(pairs: pl.DataFrame) -> pl.DataFrame:
    """Daily mean of ``observed - raw forecast`` per station, hour-block and UTC date, lead-1 IFS rows only."""
    ifs = (
        pairs.filter((pl.col("model") == _IFS) & (pl.col("lead_days") == 1))
        .with_columns(
            pl.col("valid_time").dt.date().alias("valid_date"),
            hour_block_expr(pl.col("valid_time").dt.hour().cast(pl.Int8)).alias("hour_block"),
        )
        .filter(pl.col("hour_block").is_not_null())
    )
    exprs = []
    for v in VARIABLES:
        error = pl.col(_OBS[v]).fill_nan(None) - pl.col(_FC[v]).fill_nan(None)
        exprs.append(error.mean().alias(f"e_{v}"))
    return (
        ifs.group_by("station", "hour_block", "valid_date", maintain_order=True)
        .agg(exprs)
        .rename({"valid_date": "window_date"})
    )


def recent_error_features(
    pairs: pl.DataFrame, windows: Sequence[int] = RECENT_WINDOWS, *, first_back: int = 1
) -> pl.DataFrame:
    """Recent-error features for every (station, UTC date, lead, hour-block) of the IFS rows of ``pairs``.

    Returns the ``KEYS`` columns, ``rerr{k}_{t,td,wind}`` for each window ``k`` (mean of observed minus raw forecast
    over
    the daily values of the dates ``D - L - k`` to ``D - L - 1`` that have data; null when none) and, per window, the
    latest
    source date that had data (``rsrc{k}``, for the guard).

    Args:
        pairs: Gold-shaped rows with ``station``, ``model``, ``valid_time``, ``lead_days``, the ``fc_*`` forecasts
        and the
            ``obs_*`` truth. Pass only the rows the features may come from (a fold's two training summers plus the
            held-out
            summer's own earlier days are all legitimate: every value is dated before the issue date).
        windows: The window sizes ``k`` in days.
        first_back: How many days before the issue date the newest source date is. 1 is the causal rule. 0 builds the
        leaky
            variant (the window ends ON the issue date) that exists only so the guard's test can show it is caught.

    Raises:
        ValueError: ``first_back`` is negative.
    """
    if first_back < 0:
        raise ValueError(f"first_back must be at least 0, got {first_back}")
    biggest = max(windows)
    ifs = (
        pairs.filter(pl.col("model") == _IFS)
        .with_columns(
            pl.col("valid_time").dt.date().alias("valid_date"),
            hour_block_expr(pl.col("valid_time").dt.hour().cast(pl.Int8)).alias("hour_block"),
        )
        .filter(pl.col("hour_block").is_not_null() & (pl.col("lead_days") >= 1))
    )
    targets = ifs.select(_KEYS).unique()
    daily = _daily_errors(pairs)
    back = pl.DataFrame({"back": list(range(first_back, first_back + biggest))}, schema={"back": pl.Int32()})
    expanded = (
        targets.join(back, how="cross")
        .with_columns(window_dates(pl.col("valid_date"), pl.col("lead_days"), 0).alias("_issue"))
        .with_columns((pl.col("_issue") - pl.duration(days=pl.col("back"))).alias("window_date"))
        .join(daily, on=["station", "hour_block", "window_date"], how="left", validate="m:1")
    )
    aggs = []
    for k in windows:
        inside = pl.col("back") < first_back + k
        for v in VARIABLES:
            aggs.append(pl.col(f"e_{v}").filter(inside).mean().alias(f"rerr{k}_{v}"))
        has_data = pl.any_horizontal(pl.col(f"e_{v}").is_not_null() for v in VARIABLES)
        aggs.append(pl.col("window_date").filter(inside & has_data).max().alias(f"rsrc{k}"))
    return expanded.group_by(_KEYS, maintain_order=True).agg(aggs).sort(_KEYS)


def causal_violations(features: pl.DataFrame, windows: Sequence[int] = RECENT_WINDOWS) -> pl.DataFrame:
    """The feature rows whose latest source date is not strictly before the issue date ``D - L`` (empty when causal)."""
    issue = window_dates(pl.col("valid_date"), pl.col("lead_days"), 0)
    bad = pl.any_horizontal(pl.col(f"rsrc{k}").is_not_null() & (pl.col(f"rsrc{k}") >= issue) for k in windows)
    return features.filter(bad)
