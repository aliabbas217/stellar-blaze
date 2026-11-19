"""Round-2 building blocks: S1 smoothing, the empirical distribution function of C9, the C0N rule and the D1 profile."""

from datetime import UTC, date, datetime

import numpy as np
import polars as pl
import pytest
from training.experiments.c0n import fit_slopes, ols_through_origin, shifted_inputs
from training.experiments.d1 import budgets, false_alarm_profile, loosest_threshold
from training.experiments.round2 import ecdf, smooth3

pytestmark = pytest.mark.unit


def _rows(
    scores: list[float], *, station: str = "OMAA", day: date = date(2026, 7, 1), start_hour: int = 6
) -> pl.DataFrame:
    n = len(scores)
    return pl.DataFrame(
        {
            "station": [station] * n,
            "summer": [day.year] * n,
            "lead_days": [1] * n,
            "day": [day] * n,
            "valid_time": [datetime(day.year, day.month, day.day, start_hour + i, tzinfo=UTC) for i in range(n)],
            "score": scores,
        }
    ).with_columns(pl.col("valid_time").dt.replace_time_zone("UTC"))


def test_smooth3_is_the_centered_mean_with_edge_hours_using_their_neighbours() -> None:
    frame = _rows([0.0, 3.0, 6.0, 9.0, 12.0, 15.0, 18.0, 21.0, 24.0])  # hours 06-14
    out = smooth3(frame, "score")
    assert out[0] == pytest.approx(1.5)  # hour 06: hours 06 and 07
    assert out[1] == pytest.approx(3.0)  # hour 07: 06, 07, 08
    assert out[4] == pytest.approx(12.0)
    assert out[8] == pytest.approx(22.5)  # hour 14: hours 13 and 14


def test_smooth3_skips_a_missing_neighbour_and_never_crosses_days_or_stations() -> None:
    frame = pl.concat(
        [
            _rows([1.0, float("nan"), 5.0]),
            _rows([100.0, 100.0, 100.0], day=date(2026, 7, 2)),
            _rows([7.0, 7.0, 7.0], station="OMDB"),
        ]
    )
    out = smooth3(frame, "score")
    assert out[1] == pytest.approx(3.0)  # the NaN hour is the mean of its two neighbours
    assert out[0] == pytest.approx(1.0)  # hour 06: itself and a missing neighbour
    assert out[3] == pytest.approx(100.0)
    assert out[6] == pytest.approx(7.0)


def test_smooth3_gives_an_isolated_warned_hour_a_third_of_its_height() -> None:
    frame = _rows([0.0, 0.0, 0.0, 0.9, 0.0, 0.0, 0.0, 0.0, 0.0])
    out = smooth3(frame, "score")
    assert out[3] == pytest.approx(0.3)
    assert out[2] == pytest.approx(0.3)
    assert out[4] == pytest.approx(0.3)


def test_ecdf_is_mid_rank_and_keeps_nan() -> None:
    f = ecdf(np.array([1.0, 2.0, 2.0, 4.0]))
    out = f(np.array([0.0, 2.0, 3.0, 9.0, np.nan]))
    assert out[0] == 0.0
    assert out[1] == pytest.approx((1 + 3) / 8)  # two ties at 2: mid-rank between 1/4 and 3/4
    assert out[2] == pytest.approx(0.75)
    assert out[3] == 1.0
    assert np.isnan(out[4])


def test_ols_through_origin_recovers_the_slope_and_ignores_missing_rows() -> None:
    x = np.array([1.0, 2.0, 3.0, np.nan, 4.0])
    y = 0.5 * x
    y[4] = np.nan
    assert ols_through_origin(x, y) == pytest.approx(0.5)
    assert ols_through_origin(np.array([np.nan]), np.array([1.0])) == 0.0


def _gold_like(sderr_t: float | None, *, hour: int = 8) -> pl.DataFrame:
    return pl.DataFrame(
        {
            "block": ["peak" if hour < 11 else "late"],
            "fc_t_c": [40.0],
            "fc_td_c": [20.0],
            "fc_wind_ms": [1.0],
            "obs_t_c": [41.0],
            "obs_td_c": [21.0],
            "obs_wind_ms": [0.5],
            "sderr_t": [sderr_t],
            "sderr_td": [sderr_t],
            "sderr_wind": [sderr_t],
        },
        schema_overrides={"sderr_t": pl.Float64, "sderr_td": pl.Float64, "sderr_wind": pl.Float64},
    )


def test_fit_slopes_on_a_perfect_linear_relation() -> None:
    rows = pl.concat([_gold_like(1.0), _gold_like(2.0).with_columns(pl.lit(42.0).alias("obs_t_c"))])
    slopes = fit_slopes(rows)
    # peak block: T error 1 at sderr 1 and 2 at sderr 2, so the slope is 1; late has no rows and gets the safe 0
    assert slopes["t|peak"] == pytest.approx(1.0)
    assert slopes["t|late"] == 0.0


def test_shifted_inputs_apply_the_slope_floor_the_wind_cap_the_dew_point_and_fall_back_to_no_shift() -> None:
    slopes = {f"{v}|{b}": 1.0 for v in ("t", "td", "wind") for b in ("peak", "late")}
    moved = shifted_inputs(_gold_like(2.0), slopes)
    assert moved["fc_t_c"][0] == pytest.approx(42.0)
    assert moved["fc_td_c"][0] == pytest.approx(22.0)
    assert moved["fc_wind_ms"][0] == pytest.approx(3.0)
    low = shifted_inputs(_gold_like(-5.0), slopes)
    assert low["fc_wind_ms"][0] == 0.0  # floored at zero
    capped = shifted_inputs(_gold_like(2.0), {**slopes, "t|peak": -1.0})  # T goes down, Td goes up: Td <= T
    assert capped["fc_td_c"][0] <= capped["fc_t_c"][0]
    none = shifted_inputs(_gold_like(None), slopes)
    assert (none["fc_t_c"][0], none["fc_td_c"][0], none["fc_wind_ms"][0]) == (40.0, 20.0, 1.0)  # C0's own inputs


def test_budgets_and_the_loosest_threshold() -> None:
    # six hours, weights 1: scores 3, 2, 1, 0, -1, -2; hours 0 and 2 are danger
    score = np.array([3.0, 2.0, 1.0, 0.0, -1.0, -2.0])
    danger = np.array([True, False, True, False, False, False])
    w = np.ones(6)
    balanced, protective = budgets(score, danger, w)
    assert balanced == 1.0  # score > 0: hours 0, 1, 2 warned, hour 1 is a false alarm
    assert protective == 1.0  # POD 1.0 (both danger hours) is reached at threshold 1 with one false alarm
    assert loosest_threshold(score, danger, w, 1.0) == 1.0
    assert loosest_threshold(score, danger, w, 2.0) == 0.0
    assert loosest_threshold(score, danger, w, 0.0) == 3.0


def test_false_alarm_profile_separates_isolated_and_run_hours_and_timing_slips() -> None:
    day = date(2026, 7, 1)
    hours = list(range(6, 15))
    # warned at 7 (isolated), 10-11 (a run of two); danger at hour 8 only; false alarms at 7, 10, 11
    score = [0.0, 1.0, 0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 0.0]
    rows = pl.DataFrame(
        {
            "station": ["OMAA"] * 9,
            "summer": [2026] * 9,
            "day": [day] * 9,
            "valid_time": [datetime(2026, 7, 1, h, tzinfo=UTC) for h in hours],
            "w": [1.0] * 9,
            "danger": [h == 8 for h in hours],
            "truth_dist": [3.0, 3.0, -1.0, 12.0, 25.0, 7.0, 3.0, 3.0, 3.0],
            "s": score,
        }
    ).with_columns(pl.col("valid_time").dt.replace_time_zone("UTC"))
    profile = false_alarm_profile(rows, "s", 0.5)
    assert profile["false_alarm_hours"] == 3.0
    assert profile["share_run_length_1"] == pytest.approx(1 / 3)
    assert profile["share_run_length_2_plus"] == pytest.approx(2 / 3)
    assert profile["share_within_1h_of_danger"] == pytest.approx(1 / 3)  # hour 7 is next to the danger hour 8
    assert profile["share_on_days_without_danger"] == 0.0
    assert profile["share_dist_below_5"] == pytest.approx(1 / 3)
    assert profile["share_dist_10_to_20"] == pytest.approx(0.0)
    assert profile["share_dist_above_20"] == pytest.approx(1 / 3)
    assert profile["pod"] == 0.0
