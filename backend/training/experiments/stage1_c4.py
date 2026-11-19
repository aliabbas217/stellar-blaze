"""C4 runner: the direct danger-hour classifier with and without the recent-error features.

Per fold it writes two caches in the ``foldrun`` format: ``<tag>`` (the classifier's own probability, the ranking read
by the frontier) and ``<tag>i`` (after the nested isotonic map, the calibration read by ECE and Brier). A classifier
has no quantile grid, so its CRPS columns are empty.
"""

import argparse
import json
from typing import Final

import polars as pl

from training.experiments.classifier import run_classifier_fold
from training.experiments.common import log, provenance, write_json
from training.experiments.foldrun import CACHE, FOLDS, Context, load_context, record_candidate
from training.experiments.report import OUT, scoring_all
from training.experiments.stage1 import recent_features

__all__ = ["main", "run_c4"]

VARIANTS: Final = {"C4a": ("recent errors k=3,7,14", (3, 7, 14)), "C4b": ("no recent errors", ())}


def run_c4(ctx: Context, tag: str) -> dict[str, object]:
    """Run one C4 variant on the three folds; returns what the inner folds chose."""
    note, windows = VARIANTS[tag]
    scoring = scoring_all(ctx)
    extra, columns = recent_features(ctx, windows) if windows else (None, ())
    chosen: dict[str, object] = {}
    for spec in FOLDS:
        result = run_classifier_fold(f"{tag}_raw", spec, ctx, scoring, extra=extra, extra_columns=columns)
        suffix = f"__{spec.held_out}__train{'-'.join(str(s) for s in spec.train)}.parquet"
        for name, column in ((tag, "p_raw"), (f"{tag}i", "p_iso")):
            result.rows.select(
                "station",
                "valid_time",
                "lead_days",
                pl.col(column).alias("p_high"),
                pl.col(column).alias("n_finite"),
                pl.lit(None, dtype=pl.Float64).alias("crps_t"),
                pl.lit(None, dtype=pl.Float64).alias("crps_td"),
                pl.lit(None, dtype=pl.Float64).alias("crps_wind"),
            ).write_parquet(CACHE / f"{name}{suffix}")
        chosen[str(spec.held_out)] = {"config": list(result.config), "inner_logloss": result.inner_scores}
        log(f"{tag}: held-out {spec.held_out}: config {result.config}")
    record_candidate(
        "C4",
        tag,
        "candidate",
        f"direct LightGBM classifier on the real event, {note}; 8 configs chosen inside the training summers",
    )
    record_candidate(
        "C4", f"{tag}i", "candidate", f"{tag} plus nested isotonic map (calibration variant of the same fit)"
    )
    return chosen


def main() -> None:
    """Run the named variant(s) and write ``stage1_c4_<tag>.json``."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variants", nargs="+", choices=sorted(VARIANTS))
    args = parser.parse_args()
    ctx = load_context()
    for tag in args.variants:
        chosen = run_c4(ctx, tag)
        write_json(OUT / f"stage1_c4_{tag}.json", {"provenance": provenance(), "chosen": chosen})
    _ = json


if __name__ == "__main__":
    main()
