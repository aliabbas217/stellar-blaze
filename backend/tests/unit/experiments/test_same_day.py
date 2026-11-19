"""The C8 same-day features and their causality guard (plan amendment 3).

Tested four ways: the features of a hand-computed row, a perturbation of every observation and forecast at or after
06:00 UTC of a date (the features of that date and every earlier one must not move), a deliberately leaky builder
(hours 02-08 UTC, and one that feeds the ``early`` block) which the guard must catch, and a check that the perturbation
test is not vacuous (changing hour 05 does move the features).
"""

from datetime import UTC, date, datetime, timedelta

import polars as pl
import pytest
from training.experiments.same_day import (
    SAME_DAY_COLUMNS,
    SAME_DAY_KEYS,
    same_day_features,
    same_day_violations,
)

pytestmark = pytest.mark.unit

START = date(2026, 6, 1)
DAYS = 12
HOURS = range(2, 16)


def _frame(*, bump_from: datetime | None = None, blank_obs: bool = False) -> pl.DataFrame:
    """One station, 12 days, hours 02-15, leads 1-3.

    The T error of day ``i`` at hour ``h`` is ``i + h / 100`` for lead 1 and 2x that for lead 2, 3x for lead 3, so every
    (day, hour, lead) has its own value. ``bump_from``: every observation and forecast at or after that valid time is
    replaced by wild values (or, with ``blank_obs``, the observations by nulls).
    """
    rows = []
    for i in range(DAYS):
        day = START + timedelta(days=i)
        for hour in HOURS:
            for lead in (1, 2, 3):
                valid = datetime(day.year, day.month, day.day, hour, tzinfo=UTC)
                fc, obs = 30.0, 30.0 + lead * (i + hour / 100)
                td_fc, td_obs = 10.0, 10.0 + (i % 3) * lead
                w_fc, w_obs = 3.0, 3.0 - (i % 2)
                if bump_from is not None and valid >= bump_from:
                    fc, obs, td_fc, td_obs, w_fc, w_obs = 1000.0, -1000.0, 7.0, 7.0, 7.0, 7.0
                    if blank_obs:
                        obs = td_obs = w_obs = None  # type: ignore[assignment]
                rows.append(
                    {
                        "station": "OMAA",
                        "model": "ecmwf_ifs025",
                        "valid_time": valid,
                        "lead_days": lead,
                        "fc_t_c": fc,
                        "fc_td_c": td_fc,
                        "fc_wind_ms": w_fc,
                        "obs_t_c": obs,
                        "obs_td_c": td_obs,
                        "obs_wind_ms": w_obs,
                    }
                )
    return pl.DataFrame(
        rows, schema_overrides={"obs_t_c": pl.Float64, "obs_td_c": pl.Float64, "obs_wind_ms": pl.Float64}
    ).with_columns(pl.col("valid_time").dt.replace_time_zone("UTC"), pl.col("lead_days").cast(pl.Int8))


def _row(features: pl.DataFrame, day: date, lead: int, block: str = "peak") -> dict[str, object]:
    sel = features.filter(
        (pl.col("valid_date") == day) & (pl.col("lead_days") == lead) & (pl.col("hour_block") == block)
    )
    assert sel.height == 1
    return sel.row(0, named=True)


def test_a_hand_computed_row() -> None:
    features = same_day_features(_frame())
    day, lead, i = START + timedelta(days=5), 2, 5
    row = _row(features, day, lead)
    # the T error at hour h of lead 2 is 2 * (i + h / 100); the mean over hours 2-5 and the value at hour 5
    assert row["sderr_t"] == pytest.approx(2 * (i + (2 + 3 + 4 + 5) / 4 / 100))
    assert row["s5err_t"] == pytest.approx(2 * (i + 0.05))
    assert row["sderr_td"] == pytest.approx((i % 3) * lead)  # Td error = (i mod 3) * lead at every hour
    assert row["ssrc"] == datetime(day.year, day.month, day.day, 5, tzinfo=UTC)


def test_the_early_block_is_not_refreshed_and_peak_and_late_are() -> None:
    features = same_day_features(_frame())
    assert set(features["hour_block"].unique().to_list()) == {"peak", "late"}
    assert features.height == DAYS * 3 * 2


def test_the_guard_passes_on_the_causal_features() -> None:
    assert same_day_violations(same_day_features(_frame())).is_empty()


def test_the_guard_catches_a_builder_that_reads_hours_past_the_issue_time() -> None:
    leaky = same_day_features(_frame(), last_hour=8)
    assert same_day_violations(leaky).height == leaky.height  # every row used hours 06-08


def test_the_guard_catches_a_builder_that_refreshes_the_early_block() -> None:
    leaky = same_day_features(_frame(), blocks=("early", "peak", "late"))
    caught = same_day_violations(leaky)
    assert caught.height == DAYS * 3
    assert set(caught["hour_block"].unique().to_list()) == {"early"}


@pytest.mark.parametrize("blank", [False, True])
@pytest.mark.parametrize("offset", [3, 7, 10])
def test_changing_everything_from_06_utc_of_a_date_moves_no_feature_up_to_that_date(offset: int, blank: bool) -> None:
    d0 = START + timedelta(days=offset)
    cut = datetime(d0.year, d0.month, d0.day, 6, tzinfo=UTC)
    base = same_day_features(_frame())
    bumped = same_day_features(_frame(bump_from=cut, blank_obs=blank))
    cols = [*SAME_DAY_KEYS, *SAME_DAY_COLUMNS]
    up_to = pl.col("valid_date") <= d0
    assert base.filter(up_to).select(cols).equals(bumped.filter(up_to).select(cols))  # bit-identical, nulls included


def test_the_perturbation_test_is_not_vacuous() -> None:
    d0 = START + timedelta(days=5)
    cut = datetime(d0.year, d0.month, d0.day, 5, tzinfo=UTC)  # one hour earlier: hour 05 is now perturbed
    base = same_day_features(_frame())
    bumped = same_day_features(_frame(bump_from=cut))
    assert _row(base, d0, 1)["sderr_t"] != _row(bumped, d0, 1)["sderr_t"]
    assert _row(base, d0, 1)["s5err_t"] != _row(bumped, d0, 1)["s5err_t"]


def test_a_missing_morning_gives_null_features_never_a_fill() -> None:
    frame = _frame().with_columns(
        pl.when(pl.col("valid_time").dt.hour() <= 5).then(None).otherwise(pl.col("obs_t_c")).alias("obs_t_c")
    )
    row = _row(same_day_features(frame), START + timedelta(days=4), 1)
    assert row["sderr_t"] is None
    assert row["s5err_t"] is None
    assert row["sderr_td"] is not None  # the other variables still have data
