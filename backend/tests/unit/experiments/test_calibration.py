"""ECE, Brier and the reliability table of the v2 bake-off (plan section 6, metric 2)."""

import numpy as np
import pytest
from training.experiments.analysis import day_index, season_length
from training.experiments.calibration import (
    brier_weighted,
    ece_from_sums,
    ece_weighted,
    reliability_table,
    sums_matrix,
)

pytestmark = pytest.mark.unit


def test_a_constant_overconfident_forecast_has_the_gap_as_its_ece() -> None:
    p = np.full(1000, 0.9)
    y = np.arange(1000) % 2 == 0  # half of the hours are danger hours
    w = np.ones(1000)
    assert ece_weighted(p, y, w) == pytest.approx(0.4)
    assert brier_weighted(p, y, w) == pytest.approx(0.5 * 0.1**2 + 0.5 * 0.9**2)


def test_calibrated_forecasts_have_a_small_ece() -> None:
    rng = np.random.default_rng(0)
    p = rng.random(200_000)
    y = rng.random(200_000) < p
    assert ece_weighted(p, y, np.ones(p.shape[0])) < 0.01


def test_the_weights_scale_both_the_bins_and_the_gaps() -> None:
    p = np.array([0.1, 0.9])
    y = np.array([True, True])
    # one hour at each end; the hour at 0.9 weighs 3: ECE = (1 * |1 - 0.1| + 3 * |1 - 0.9|) / 4
    assert ece_weighted(p, y, np.array([1.0, 3.0])) == pytest.approx((0.9 + 0.3) / 4)


def test_the_sums_matrix_gives_the_same_ece_per_day_split_or_whole() -> None:
    rng = np.random.default_rng(2)
    n = 600
    p = rng.random(n)
    y = rng.random(n) < p**1.3
    w = rng.uniform(0.5, 1.0, n)
    day = rng.integers(0, 12, n).astype(np.int64)
    split = sums_matrix(p, y, w, day, 12).sum(axis=0)
    whole = sums_matrix(p, y, w, np.zeros(n, dtype=np.int64), 1).sum(axis=0)
    assert ece_from_sums(split) == pytest.approx(ece_from_sums(whole))


def test_thin_bins_are_hollow_and_every_bin_is_listed() -> None:
    p = np.concatenate([np.full(60, 0.5), np.full(10, 0.95)])
    y = np.ones(70, dtype=bool)
    table = reliability_table(p, y, np.ones(70))
    assert len(table) == 11  # the pre-registered edges give 11 bins
    by_lo = {row["bin_lo"]: row for row in table}
    assert by_lo[0.45]["hollow"] is False
    assert by_lo[0.95]["hollow"] is True
    assert by_lo[0.05]["n"] == 0


def test_day_index_concatenates_seasons() -> None:
    from datetime import date

    import polars as pl

    days = pl.Series([date(2024, 5, 15), date(2025, 5, 16)])
    summers = pl.Series([2024, 2025], dtype=pl.Int64)
    got = day_index(days, summers, [2024, 2025])
    assert got.tolist() == [0, season_length(2024) + 1]
