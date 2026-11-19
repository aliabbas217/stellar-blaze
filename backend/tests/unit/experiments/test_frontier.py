"""The frontier, its areas, the matched operating points and the block resampler (plan section 6)."""

from datetime import date, timedelta

import numpy as np
import polars as pl
import pytest
from training.experiments.analysis import FrontierSpec, analyse
from training.experiments.frontier import (
    BlockResampler,
    auc_exact,
    auc_trapezoid,
    average_precision,
    build_curve,
    fa_at_pod,
    percentile_interval,
    pod_at_fa,
    threshold_grid,
)

from stellar_blaze.ml.bootstrap import block_bootstrap

pytestmark = pytest.mark.unit


def test_exact_weighted_auc_of_a_hand_example() -> None:
    score = np.array([0.9, 0.8, 0.3, 0.2])
    danger = np.array([True, False, True, False])
    w = np.array([1.0, 1.0, 0.5, 1.0])
    # danger hours: 0.9 (w 1) beats both non-danger hours; 0.3 (w 0.5) beats only the one at 0.2 (w 1)
    assert auc_exact(score, danger, w) == pytest.approx((1.0 * 2.0 + 0.5 * 1.0) / (1.5 * 2.0))


def test_a_tied_score_counts_half() -> None:
    score = np.array([0.5, 0.5])
    assert auc_exact(score, np.array([True, False]), np.ones(2)) == pytest.approx(0.5)


def test_trapezoid_auc_over_every_distinct_threshold_is_the_exact_auc_without_ties() -> None:
    rng = np.random.default_rng(1)
    n = 400
    danger = rng.random(n) < 0.3
    score = rng.normal(size=n) + 1.2 * danger
    w = rng.uniform(0.5, 1.0, size=n)
    day = np.arange(n, dtype=np.int64) % 20
    curve, pos, neg = build_curve(score, danger, w, day, 20, np.ones(n, dtype=np.bool_), max_points=10_000)
    hits, fa = curve.hits.sum(axis=1), curve.fa.sum(axis=1)
    area = auc_trapezoid(fa, hits / pos.sum(), float(neg.sum()))
    assert area == pytest.approx(auc_exact(score, danger, w), abs=1e-12)


def test_thresholds_run_from_nothing_warned_to_everything_warned() -> None:
    grid = threshold_grid(np.array([0.2, 0.2, 0.5, 0.9]))
    assert grid[0] == np.inf
    assert grid[-1] == -np.inf
    assert list(grid[1:-1]) == [0.9, 0.5, 0.2]


def test_matched_operating_points_interpolate_linearly() -> None:
    fa = np.array([0.0, 10.0, 30.0, 100.0])
    pod = np.array([0.0, 0.5, 0.8, 1.0])
    assert pod_at_fa(fa, pod, 20.0) == pytest.approx(0.65)
    assert pod_at_fa(fa, pod, 500.0) == pytest.approx(1.0)  # flat beyond the last point
    assert fa_at_pod(fa, pod, 0.65) == pytest.approx(20.0)
    assert fa_at_pod(fa, pod, 0.0) == 0.0
    assert np.isnan(fa_at_pod(fa, np.array([0.0, 0.1, 0.2, 0.3]), 0.9))


def test_a_vertical_segment_gives_the_best_pod_at_that_false_alarm_count() -> None:
    fa = np.array([0.0, 5.0, 5.0, 9.0])
    pod = np.array([0.0, 0.2, 0.6, 0.7])
    assert pod_at_fa(fa, pod, 5.0) == pytest.approx(0.6)


def test_average_precision_of_a_perfect_ranking_is_one() -> None:
    hits = np.array([0.0, 2.0, 4.0, 4.0])
    fa = np.array([0.0, 0.0, 0.0, 6.0])
    assert average_precision(hits, fa, 4.0) == pytest.approx(1.0)


def test_the_resampler_reproduces_the_repo_bootstrap_for_one_seed() -> None:
    rng = np.random.default_rng(3)
    n_days = 60
    value = rng.random(n_days) * 10
    weight = rng.random(n_days) * 5 + 1
    first = date(2026, 5, 15)
    daily = pl.DataFrame(
        {
            "day": pl.date_range(first, first + timedelta(days=n_days - 1), eager=True),
            "value": value,
            "weight": weight,
        }
    )
    repo = block_bootstrap(daily, value="value", weight="weight", n_boot=300, seed=11)
    mine = BlockResampler([n_days], block_days=7, n_boot=300, seed=11)
    sums = mine.sums(np.column_stack([value, weight]))
    lo, hi = percentile_interval(sums[:, 0] / sums[:, 1])
    assert (lo, hi) == pytest.approx((repo.lo, repo.hi), abs=1e-12)


def test_blocks_never_straddle_two_seasons() -> None:
    resampler = BlockResampler([10, 10], block_days=7, n_boot=50, seed=5)
    assert np.all(resampler.counts[:, :10].sum(axis=1) == 10)
    assert np.all(resampler.counts[:, 10:].sum(axis=1) == 10)


def _synthetic(n_days: int = 60, per_day: int = 60, seed: int = 0) -> pl.DataFrame:
    rng = np.random.default_rng(seed)
    n = n_days * per_day
    danger = rng.random(n) < 0.35
    truth_signal = danger * 1.0 + rng.normal(0.0, 0.8, n)
    season = pl.date_range(date(2026, 5, 15), date(2026, 9, 30), eager=True)
    return pl.DataFrame(
        {
            "station": ["OMAA"] * n,
            "summer": [2026] * n,
            "lead_days": [1] * n,
            "day": season[np.repeat(np.arange(n_days), per_day).tolist()],
            "w": np.ones(n),
            "danger": danger,
            "base_ok": np.ones(n, dtype=bool),
            "s_C0": truth_signal + rng.normal(0.0, 1.5, n),
            "s_GOOD": truth_signal + rng.normal(0.0, 0.2, n),
        }
    )


def test_analyse_ranks_a_better_score_above_the_reference() -> None:
    frame = _synthetic()
    # the C0 column must contain its registered threshold: the first float above zero
    frame = frame.with_columns((pl.col("s_C0") - 0.5).alias("s_C0"))
    result = analyse(
        frame, ["C0", "GOOD"], FrontierSpec(summers=(2026,), stations=("OMAA",), lead=1), n_boot=200, max_points=10_000
    )
    point = result["point"]
    assert isinstance(point, dict)
    assert abs(point["C0:d_pod_bal"]) < 1e-9  # the reference is its own frontier: zero by construction
    assert abs(point["C0:d_pod_prot"]) < 1e-9
    assert point["c0_pod_bal_rule"] <= point["c0_pod_bal"] + 1e-12
    assert point["GOOD:d_pod_bal"] > 0.05
    assert point["GOOD:auc"] > point["C0:auc"]
    diff = result["diff"]
    assert isinstance(diff, dict)
    assert diff["C0"]["GOOD"]["auc_lo"] > 0.0  # the paired interval of the AUC gain excludes zero


def test_analyse_refuses_a_run_without_the_reference() -> None:
    with pytest.raises(ValueError, match="C0"):
        analyse(_synthetic(), ["GOOD"], FrontierSpec(summers=(2026,), stations=("OMAA",), lead=1), n_boot=10)
