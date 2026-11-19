"""Stage 1 runner: C1 (v1 refit under the folds), C3 (recent-error features) and their equivalence check.

``python -m training.experiments.stage1 c1`` and ``c3`` write per-row scores to ``RESEARCH_DIR/cache`` and record the
candidate in ``artifacts/eval/dev3/candidates_tried.json``. ``check`` compares the fold-2026 C1 refit with the
committed v1 series (the released model's grids): they must agree row by row, or the refit is not v1's recipe.
"""

import argparse
from typing import Final

import numpy as np
import polars as pl

from stellar_blaze.ml.metrics import crps_grid
from training.experiments.common import REPO_ROOT, log, provenance, write_json
from training.experiments.foldrun import FOLDS, Context, FoldSpec, load_context, record_candidate, run_fold
from training.experiments.recent_error import RECENT_COLUMNS, RECENT_WINDOWS, causal_violations, recent_error_features
from training.experiments.stage0 import B3_SERIES

__all__ = ["main"]

OUT: Final = REPO_ROOT / "artifacts" / "eval" / "dev3"


def run_c1(ctx: Context, *, force: bool = False) -> dict[int, pl.DataFrame]:
    """C1: the v1 recipe refit on the two other summers, for each held-out summer."""
    out = {spec.held_out: run_fold("C1", spec, ctx, force=force) for spec in FOLDS}
    record_candidate("C1", "v1-refit", "candidate", "v1 recipe (corrector-v1.toml) refit on the two other summers")
    return out


def recent_features(ctx: Context, windows: tuple[int, ...]) -> tuple[pl.DataFrame, tuple[str, ...]]:
    """Recent-error features of the chosen windows for every summer, after the causality guard has passed."""
    features = recent_error_features(ctx.pairs, RECENT_WINDOWS)
    bad = causal_violations(features, RECENT_WINDOWS)
    if bad.height:
        raise RuntimeError(f"{bad.height} recent-error feature rows use a source date on or after the issue date")
    columns = tuple(c for c in RECENT_COLUMNS if int(c.removeprefix("rerr").split("_")[0]) in windows)
    keep = ["station", "valid_date", "lead_days", "hour_block", *columns]
    log(f"recent-error features: {features.height} rows, guard passed (0 violations), columns {columns}")
    return features.select(keep), columns


def run_c3(ctx: Context, windows: tuple[int, ...], *, force: bool = False) -> dict[int, pl.DataFrame]:
    """C3: C1 plus the recent-error features of ``windows``."""
    extra, columns = recent_features(ctx, windows)
    label = "k" + "-".join(str(k) for k in windows)
    out = {
        spec.held_out: run_fold(f"C3_{label}", spec, ctx, extra=extra, extra_columns=columns, force=force)
        for spec in FOLDS
    }
    record_candidate(
        "C3", label, "candidate", f"C1 plus recent-error features, windows {windows} days ({len(columns)} columns)"
    )
    return out


def check_equivalence(ctx: Context) -> dict[str, object]:
    """Fold-2026 C1 against the committed v1 series: same rows, same CRPS to the last digits (T, Td, wind; OMAA)."""
    mine = run_fold("C1", FoldSpec(2026, (2024, 2025)), ctx)
    series = pl.read_parquet(B3_SERIES).filter(
        (pl.col("station") == "OMAA")
        & pl.col("lead_days").is_in([1, 2, 3])
        & pl.col("valid_time").dt.hour().is_between(6, 14)
    )
    gold = ctx.pairs.filter(
        (pl.col("station") == "OMAA") & (pl.col("summer") == 2026) & (pl.col("model") == "ecmwf_ifs025")
    )
    joined = (
        series.select("station", "valid_time", "lead_days", "grid_t", "grid_td", "grid_wind")
        .join(
            gold.select("station", "valid_time", "lead_days", "obs_t_c", "obs_td_c", "obs_wind_ms"),
            on=["station", "valid_time", "lead_days"],
            how="inner",
        )
        .join(
            mine.select("station", "valid_time", "lead_days", "crps_t", "crps_td", "crps_wind"),
            on=["station", "valid_time", "lead_days"],
            how="inner",
        )
    )
    report: dict[str, object] = {"rows_compared": joined.height}
    worst = 0.0
    for name, obs in (("t", "obs_t_c"), ("td", "obs_td_c"), ("wind", "obs_wind_ms")):
        grid = np.asarray(joined[f"grid_{name}"].to_list(), dtype=np.float64)
        y = joined[obs].cast(pl.Float64).fill_null(float("nan")).to_numpy().astype(np.float64)
        ok = np.isfinite(y) & np.isfinite(grid).all(axis=1) & np.isfinite(joined[f"crps_{name}"].to_numpy())
        theirs = crps_grid(y[ok], grid[ok])
        gap = float(np.max(np.abs(theirs - joined[f"crps_{name}"].to_numpy()[ok]))) if ok.any() else float("nan")
        report[f"max_abs_crps_gap_{name}"] = gap
        worst = max(worst, gap)
    report["max_abs_crps_gap"] = worst
    report["same_recipe"] = worst < 1e-9
    return report


def main() -> None:
    """Dispatch ``c1``, ``c3`` and ``check``."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=["c1", "c3", "check"])
    parser.add_argument("--windows", default="3,7,14")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    ctx = load_context()
    if args.what == "c1":
        run_c1(ctx, force=args.force)
    elif args.what == "c3":
        run_c3(ctx, tuple(int(k) for k in args.windows.split(",")), force=args.force)
    else:
        report = check_equivalence(ctx)
        write_json(OUT / "stage1_equivalence_c1_vs_v1.json", {"provenance": provenance(), **report})
        log(f"equivalence: {report}")


if __name__ == "__main__":
    main()
