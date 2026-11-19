"""The C3 recent-error features and their causality guard (plan section 4.3).

The guard is tested three ways: the features of a hand-computed row, a perturbation of everything dated on or after the
issue date (the features must not move), and a deliberately leaky builder (``first_back=0``), which the guard must
catch.
"""

from datetime import UTC, date, datetime, timedelta

import polars as pl
import pytest
from training.experiments.recent_error import RECENT_WINDOWS, causal_violations, recent_error_features

pytestmark = pytest.mark.unit

START = date(2026, 6, 1)
DAYS = 40
HOURS = range(2, 16)


def _frame(*, bump_from: date | None = None) -> pl.DataFrame:
    """One station, 40 days, hours 02-15, leads 1-3. The error of day ``i`` is ``(i + 1) * 0.1`` for T (an easy ramp).

    ``bump_from``: every observation and forecast dated on or after it is replaced by wild values.
    """
    rows = []
    for i in range(DAYS):
        day = START + timedelta(days=i)
        for hour in HOURS:
            for lead in (1, 2, 3):
                valid = datetime(day.year, day.month, day.day, hour, tzinfo=UTC)
                fc, obs = 30.0 + hour * 0.1, 30.0 + hour * 0.1 + (i + 1) * 0.1
                if bump_from is not None and day >= bump_from:
                    fc, obs = 1000.0, -1000.0
                rows.append(
                    {
                        "station": "OMAA",
                        "model": "ecmwf_ifs025",
                        "valid_time": valid,
                        "lead_days": lead,
                        "fc_t_c": fc,
                        "fc_td_c": 10.0,
                        "fc_wind_ms": 3.0,
                        "obs_t_c": obs,
                        "obs_td_c": 10.0 + (i % 3),
                        "obs_wind_ms": 3.0 - (i % 2),
                    }
                )
    return pl.DataFrame(rows).with_columns(
        pl.col("valid_time").dt.replace_time_zone("UTC"), pl.col("lead_days").cast(pl.Int8)
    )


def _row(features: pl.DataFrame, day: date, lead: int, block: str = "peak") -> dict[str, object]:
    sel = features.filter(
        (pl.col("valid_date") == day) & (pl.col("lead_days") == lead) & (pl.col("hour_block") == block)
    )
    assert sel.height == 1
    return sel.row(0, named=True)


def test_a_hand_computed_row() -> None:
    features = recent_error_features(_frame())
    target = START + timedelta(days=30)  # day index 30
    row = _row(features, target, lead=2)
    # lead 2: the issue date is index 28; the window of k = 3 is indices 25, 26, 27; errors are (i + 1) * 0.1
    assert row["rerr3_t"] == pytest.approx(((26 + 27 + 28) / 3) * 0.1)
    # k = 7: indices 21 .. 27
    assert row["rerr7_t"] == pytest.approx(((22 + 23 + 24 + 25 + 26 + 27 + 28) / 7) * 0.1)
    assert row["rsrc3"] == START + timedelta(days=27)


def test_the_start_of_the_season_has_no_history_and_is_null() -> None:
    features = recent_error_features(_frame())
    row = _row(features, START + timedelta(days=1), lead=1)  # issue index 0, no earlier date at all
    assert row["rerr3_t"] is None
    assert row["rsrc3"] is None


def test_the_guard_passes_on_the_causal_features() -> None:
    assert causal_violations(recent_error_features(_frame())).is_empty()


def test_the_guard_catches_a_leaky_builder() -> None:
    leaky = recent_error_features(_frame(), first_back=0)
    assert causal_violations(leaky, RECENT_WINDOWS).height > 0


def test_changing_everything_on_or_after_the_issue_date_changes_no_feature() -> None:
    day, lead = START + timedelta(days=30), 2
    issue = day - timedelta(days=lead)
    base = recent_error_features(_frame())
    bumped = recent_error_features(_frame(bump_from=issue))  # observations AND forecasts from the issue date on
    columns = [c for c in base.columns if c.startswith("rerr")]
    for block in ("early", "peak", "late"):
        before, after = _row(base, day, lead, block), _row(bumped, day, lead, block)
        assert [before[c] for c in columns] == [after[c] for c in columns]


def test_changing_the_day_before_the_issue_date_does_change_the_features() -> None:
    day, lead = START + timedelta(days=30), 2
    last_allowed = day - timedelta(days=lead + 1)
    base = recent_error_features(_frame())
    bumped = recent_error_features(_frame(bump_from=last_allowed))
    assert _row(base, day, lead)["rerr3_t"] != _row(bumped, day, lead)["rerr3_t"]  # the guard test is not vacuous
