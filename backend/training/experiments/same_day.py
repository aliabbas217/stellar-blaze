"""C8 features: the same-day refresh from the observed hours 02-05 UTC of the issue date, and the causality guard.

Availability rule (plan amendment 3, derived from the data):

* the issue time is fixed at 06:00 UTC of the issue date ``D`` (10:00 Gulf time); the scored target hours are 06-14 UTC
  of ``D``;
* the gold truth of UTC hour ``h`` is the METAR nearest to ``h`` (data-availability note: observations were assigned to
  the nearest UTC hour, a METAR at HH:50 goes to HH+1), so it rests on reports issued no later than ``h``:30. Hours 02,
  03, 04 and 05 UTC are therefore complete by 05:30 UTC, half an hour before the issue time, under every reading of
  the binning;
* the same-day features of a row ``(station, D, lead L)`` are, over the hours 02-05 UTC of ``D`` where observed and
  forecast are both finite: ``sderr_{t,td,wind}``, the mean of observed minus the lead-``L`` IFS forecast (the same
  forecast vintage the row corrects, issued on ``D - L``), and ``s5err_{t,td,wind}``, the same error at hour 05 alone.
  A feature with no data is null and is never filled;
* a row whose valid time precedes the issue time cannot be refreshed (and its own hour would sit inside the feature):
  the hour block ``early`` (02-05 UTC) carries null same-day features, the blocks ``peak`` (06-10) and ``late``
  (11-15) carry them.

``same_day_violations`` is the guard: it returns the feature rows whose latest source valid time is not strictly
before 06:00 UTC of ``D``, and the ``early`` rows that carry a value. The unit test makes a leaky builder fail it.
"""

from collections.abc import Sequence
from typing import Final

import polars as pl

from stellar_blaze.domain.weather.models import NwpModel

__all__ = [
    "FIRST_HOUR_UTC",
    "ISSUE_HOUR_UTC",
    "LAST_HOUR_UTC",
    "SAME_DAY_BLOCKS",
    "SAME_DAY_COLUMNS",
    "SAME_DAY_KEYS",
    "same_day_features",
    "same_day_violations",
]

ISSUE_HOUR_UTC: Final = 6
FIRST_HOUR_UTC: Final = 2
LAST_HOUR_UTC: Final = 5
SAME_DAY_BLOCKS: Final[tuple[str, ...]] = ("peak", "late")
VARIABLES: Final[tuple[str, ...]] = ("t", "td", "wind")
SAME_DAY_KEYS: Final[tuple[str, ...]] = ("station", "valid_date", "lead_days", "hour_block")
SAME_DAY_COLUMNS: Final[tuple[str, ...]] = (
    *(f"sderr_{v}" for v in VARIABLES),
    *(f"s5err_{v}" for v in VARIABLES),
)
_OBS: Final = {"t": "obs_t_c", "td": "obs_td_c", "wind": "obs_wind_ms"}
_FC: Final = {"t": "fc_t_c", "td": "fc_td_c", "wind": "fc_wind_ms"}
_IFS: Final = NwpModel.ECMWF_IFS025.value


def same_day_features(
    pairs: pl.DataFrame,
    *,
    last_hour: int = LAST_HOUR_UTC,
    blocks: Sequence[str] = SAME_DAY_BLOCKS,
) -> pl.DataFrame:
    """Same-day features for every (station, UTC date, lead, hour-block of ``blocks``) of the IFS rows of ``pairs``.

    Returns ``SAME_DAY_KEYS``, the six feature columns and ``ssrc`` (the latest valid time that fed any feature, for the
    guard).

    Args:
        pairs: Gold-shaped rows with ``station``, ``model``, ``valid_time``, ``lead_days``, the ``fc_*`` forecasts and
            the ``obs_*`` truth.
        last_hour: The last UTC hour that feeds the features. 5 is the causal rule; a larger value builds a leaky
            variant that exists only so the guard's test can show it is caught.
        blocks: The hour blocks that receive the features (``early`` is never legitimate).

    Raises:
        ValueError: ``last_hour`` is below the first hour.
    """
    if last_hour < FIRST_HOUR_UTC:
        raise ValueError(f"last_hour must be at least {FIRST_HOUR_UTC}, got {last_hour}")
    ifs = (
        pairs.filter((pl.col("model") == _IFS) & (pl.col("lead_days") >= 1))
        .with_columns(
            pl.col("valid_time").dt.date().alias("valid_date"),
            pl.col("valid_time").dt.hour().cast(pl.Int8).alias("hour"),
        )
        .filter(pl.col("hour").is_between(FIRST_HOUR_UTC, last_hour))
    )
    error = {v: pl.col(_OBS[v]).fill_nan(None) - pl.col(_FC[v]).fill_nan(None) for v in VARIABLES}
    has_data = pl.any_horizontal(error[v].is_not_null() for v in VARIABLES)
    aggs = [error[v].mean().alias(f"sderr_{v}") for v in VARIABLES]
    aggs += [error[v].filter(pl.col("hour") == last_hour).mean().alias(f"s5err_{v}") for v in VARIABLES]
    aggs.append(pl.col("valid_time").filter(has_data).max().alias("ssrc"))
    daily = ifs.group_by("station", "valid_date", "lead_days", maintain_order=True).agg(aggs)
    block_frame = pl.DataFrame({"hour_block": list(blocks)})
    return daily.join(block_frame, how="cross").select(*SAME_DAY_KEYS, *SAME_DAY_COLUMNS, "ssrc").sort(SAME_DAY_KEYS)


def same_day_violations(features: pl.DataFrame) -> pl.DataFrame:
    """The feature rows that read an observation at or after 06:00 UTC of ``D`` or refresh a row before it."""
    issue = pl.col("valid_date").cast(pl.Datetime("us")).dt.replace_time_zone("UTC") + pl.duration(hours=ISSUE_HOUR_UTC)
    late_source = pl.col("ssrc").is_not_null() & (pl.col("ssrc") >= issue)
    has_value = pl.any_horizontal(pl.col(c).is_not_null() for c in SAME_DAY_COLUMNS)
    unrefreshable = (pl.col("hour_block") == "early") & has_value
    return features.filter(late_source | unrefreshable)
