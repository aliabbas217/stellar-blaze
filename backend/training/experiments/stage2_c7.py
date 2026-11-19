"""C7: C3 plus multi-model features (AIFS), folds 2025 and 2026 only (flagged: AIFS has no 2024 forecasts, ADR 0020).

For each valid hour: the AIFS 2 m temperature, dew point and 10 m wind and their difference from IFS (the GFS features
are already in the cold set). Fold 2024 cannot use AIFS (no AIFS forecast exists before 2025), so only the two folds
whose held-out summer has AIFS are run, and the model of fold 2025 sees AIFS in one training summer (2026) and a
missing value in the other (2024), as the model of fold 2026 sees it in 2025 only. The result is a two-fold,
one-summer-of-AIFS-in-training comparison against C3 on the same folds, not a three-fold one.
"""

import polars as pl

from stellar_blaze.domain.weather.models import NwpModel
from training.experiments.common import load_pairs, log, provenance, write_json
from training.experiments.foldrun import FOLDS, Context, load_context, record_candidate, run_fold
from training.experiments.report import OUT
from training.experiments.stage1 import recent_features

__all__ = ["aifs_features", "main", "run_c7"]

AIFS_COLUMNS = (
    "aifs_t_c",
    "aifs_td_c",
    "aifs_wind_ms",
    "ifs_minus_aifs_t_c",
    "ifs_minus_aifs_td_c",
    "ifs_minus_aifs_wind_ms",
)


def aifs_features(ctx: Context) -> pl.DataFrame:
    """AIFS forecasts and IFS-minus-AIFS differences per (station, valid time, lead), summers 2025 and 2026."""
    aifs = load_pairs(summers=[2025, 2026], models=[NwpModel.ECMWF_AIFS025.value]).select(
        "station",
        "valid_time",
        "lead_days",
        pl.col("fc_t_c").fill_nan(None).alias("aifs_t_c"),
        pl.col("fc_td_c").fill_nan(None).alias("aifs_td_c"),
        pl.col("fc_wind_ms").fill_nan(None).alias("aifs_wind_ms"),
    )
    ifs = ctx.pairs.filter(pl.col("model") == NwpModel.ECMWF_IFS025.value).select(
        "station", "valid_time", "lead_days", "fc_t_c", "fc_td_c", "fc_wind_ms"
    )
    joined = aifs.join(ifs, on=["station", "valid_time", "lead_days"], how="inner", validate="1:1")
    return joined.select(
        "station",
        "valid_time",
        "lead_days",
        "aifs_t_c",
        "aifs_td_c",
        "aifs_wind_ms",
        (pl.col("fc_t_c") - pl.col("aifs_t_c")).alias("ifs_minus_aifs_t_c"),
        (pl.col("fc_td_c") - pl.col("aifs_td_c")).alias("ifs_minus_aifs_td_c"),
        (pl.col("fc_wind_ms") - pl.col("aifs_wind_ms")).alias("ifs_minus_aifs_wind_ms"),
    )


def run_c7(ctx: Context) -> None:
    """Run C7 on folds 2025 and 2026."""
    extra, columns = recent_features(ctx, (3, 7, 14))
    rows = aifs_features(ctx)
    log(f"C7: AIFS features for {rows.height} station-hour-leads")
    for spec in FOLDS:
        if spec.held_out == 2024:
            continue
        run_fold("C7", spec, ctx, extra=extra, extra_columns=(*columns, *AIFS_COLUMNS), extra_rows=rows)
    record_candidate(
        "C7",
        "aifs",
        "candidate",
        "C3 plus AIFS and IFS-minus-AIFS features; folds 2025 and 2026 only (flagged)",
        folds=(2025, 2026),
    )


def main() -> None:
    """Run C7 and note it in ``stage2_c7.json``."""
    ctx = load_context()
    run_c7(ctx)
    write_json(
        OUT / "stage2_c7.json", {"provenance": provenance(), "folds": [2025, 2026], "flag": "two folds only (ADR 0020)"}
    )


if __name__ == "__main__":
    main()
