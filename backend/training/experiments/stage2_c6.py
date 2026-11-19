"""C6 runner (repo venv): export context and test rows of each fold, run TabPFN v2 in the research venv, cache
P(danger).

The context is a seeded sample of at most 10,000 rows (the published row limit of the v2 checkpoint) of the scored
regime (leads 1-3, hours 06-14 UTC, a known danger label) of the two training summers, allocated to (summer, station)
proportionally to their size: the same sample for every fold of the same training summers, drawn with seed 20261119.
The features are those of C4a (cold set, recent errors, raw TWL). No probability map is applied: TabPFN's own
probability is read for both ranking and calibration.
"""

import subprocess
from pathlib import Path
from typing import Final

import numpy as np
import polars as pl

from stellar_blaze.domain.forecast.features import FeatureSet, feature_columns
from training.experiments.classifier import LABEL, _frame, _matrix
from training.experiments.common import REPO_ROOT, RESEARCH_DIR, log, provenance, write_json
from training.experiments.foldrun import CACHE, FOLDS, Context, load_context, record_candidate
from training.experiments.report import OUT, scoring_all
from training.experiments.stage1 import recent_features

__all__ = ["main", "run_c6"]

CONTEXT_ROWS: Final = 10_000
SEED: Final = 20261119
DIR: Final = RESEARCH_DIR / "tabpfn"
RESEARCH_PYTHON: Final = RESEARCH_DIR / ".venv" / "Scripts" / "python.exe"


def _run(npz: Path, out: Path) -> None:
    done = subprocess.run(  # noqa: S603 - fixed argv (research venv interpreter, our module), no shell
        [str(RESEARCH_PYTHON), "-m", "training.experiments.tabpfn_run", str(npz), str(out)],
        cwd=REPO_ROOT / "backend",
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        raise RuntimeError(f"tabpfn_run failed ({done.returncode}):\n{done.stdout[-2000:]}\n{done.stderr[-4000:]}")


def run_c6(ctx: Context) -> dict[str, object]:
    """Run C6 on the three folds; returns what was sampled and how long TabPFN took."""
    DIR.mkdir(parents=True, exist_ok=True)
    extra, extra_columns = recent_features(ctx, (3, 7, 14))
    columns = (*feature_columns(FeatureSet.COLD), *extra_columns, "raw_twl")
    scoring = scoring_all(ctx).filter(pl.col("base_ok")).select("station", "valid_time", "lead_days")
    window = ctx.cfg.calibration_window
    report: dict[str, object] = {}
    for spec in FOLDS:
        cached = CACHE / f"C6__{spec.held_out}__train{'-'.join(str(s) for s in spec.train)}.parquet"
        if cached.exists():
            log(f"C6: held-out {spec.held_out}: cached")
            continue
        train_pairs = ctx.pairs.filter(pl.col("summer").is_in(list(spec.train)))
        frame, _ = _frame(train_pairs, train_pairs, extra, ctx, window)
        from stellar_blaze.ml.conformal import calibration_mask, fit_mask

        calendar = frame.select("valid_date", "summer")
        usable = (fit_mask(calendar, window) | calibration_mask(calendar, window)).to_numpy()
        rows = frame.filter(
            pl.Series(usable)
            & pl.col("lead_days").is_in([1, 2, 3])
            & pl.col("hour_utc").is_between(6, 14)
            & pl.col("truth_ok").fill_null(False)
            & pl.col("raw_twl").is_finite()
        )
        rng = np.random.default_rng(SEED)
        share = CONTEXT_ROWS / rows.height
        picks = []
        for _key, part in rows.with_row_index("_i").group_by(["summer", "station"], maintain_order=True):
            n = max(1, round(part.height * share))
            picks.extend(rng.choice(part["_i"].to_numpy(), size=min(n, part.height), replace=False).tolist())
        sample = rows[sorted(picks)[:CONTEXT_ROWS]]
        test_pairs = ctx.pairs.filter(pl.col("summer") == spec.held_out)
        test_frame, _ = _frame(test_pairs, train_pairs, extra, ctx, window)
        test = test_frame.filter(pl.col("lead_days").is_in([1, 2, 3]) & pl.col("hour_utc").is_between(6, 14)).join(
            scoring, on=["station", "valid_time", "lead_days"], how="inner", validate="1:1"
        )
        npz, probs = DIR / f"fold{spec.held_out}.npz", DIR / f"p{spec.held_out}.npy"
        np.savez_compressed(
            npz,
            x_ctx=_matrix(sample, columns),
            y_ctx=sample[LABEL].cast(pl.Float64).to_numpy().astype(np.int64),
            x_test=_matrix(test, columns),
        )
        log(f"C6: held-out {spec.held_out}: context {sample.height} rows, test {test.height} rows")
        _run(npz, probs)
        p = np.load(probs)
        out = test.select("station", "valid_time", pl.col("lead_days").cast(pl.Int64)).with_columns(
            pl.Series("p_high", p),
            pl.Series("n_finite", p),
            pl.lit(None, dtype=pl.Float64).alias("crps_t"),
            pl.lit(None, dtype=pl.Float64).alias("crps_td"),
            pl.lit(None, dtype=pl.Float64).alias("crps_wind"),
        )
        out.write_parquet(cached)
        report[str(spec.held_out)] = {"context_rows": sample.height, "test_rows": test.height}
    record_candidate(
        "C6", "tabpfn-v2", "candidate", "TabPFN v2 classifier (Prior Labs License weights), 10,000-row context"
    )
    return report


def main() -> None:
    """Run C6 and write ``stage2_c6_tabpfn.json``."""
    ctx = load_context()
    report = run_c6(ctx)
    write_json(OUT / "stage2_c6_tabpfn.json", {"provenance": provenance(), "folds": report})


if __name__ == "__main__":
    main()
