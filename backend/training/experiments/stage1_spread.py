"""The finalist's spread over the eight registered LightGBM configurations (plan section 3; no selection from it).

The quantile candidates are fixed to v1's registered configuration (7 leaves, 1,000 rows per leaf, 150 trees). To show
how much that choice matters, the finalist is re-run under every one of the eight registered configurations on the
same three folds and the spread of its scores is reported. Nothing here chooses a configuration: the headline stays
the registered one.
"""

import argparse
from typing import Final

import polars as pl

from stellar_blaze.ml.selection import HYPERPARAMETER_GRID
from training.experiments.common import log, provenance, write_json
from training.experiments.foldrun import FOLDS, Context, load_context, record_candidate, run_fold
from training.experiments.report import OUT
from training.experiments.stage1 import recent_features

__all__ = ["main", "run_spread"]

REGISTERED: Final = (7, 1000, 150)


def run_spread(ctx: Context, windows: tuple[int, ...]) -> list[str]:
    """Run the finalist (C3, ``windows``) under every configuration but the registered one; returns cache names."""
    extra, columns = recent_features(ctx, windows) if windows else (None, ())
    label = "k" + "-".join(str(k) for k in windows)
    names: list[str] = []
    for leaves, child, trees in HYPERPARAMETER_GRID:
        if (leaves, child, trees) == REGISTERED:
            continue
        lgbm = ctx.cfg.lgbm.model_copy(update={"num_leaves": leaves, "min_child_samples": child, "n_estimators": trees})
        varied = Context(ctx.pairs, ctx.frozen, ctx.cfg.model_copy(update={"lgbm": lgbm}), ctx.cfg_sha256)
        name = f"C3_{label}_L{leaves}_M{child}_N{trees}"
        for spec in FOLDS:
            run_fold(name, spec, varied, extra=extra, extra_columns=columns)
        record_candidate(
            "C3",
            f"{label}-L{leaves}-M{child}-N{trees}",
            "spread",
            "registered-grid configuration of the finalist",
            counted=False,
        )
        names.append(name)
        log(f"spread: {name} done")
    return names


def main() -> None:
    """Run the spread and write ``stage1_spread_<label>.json`` with each configuration's pooled summary."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--windows", default="3,7,14")
    args = parser.parse_args()
    ctx = load_context()
    windows = tuple(int(k) for k in args.windows.split(","))
    names = run_spread(ctx, windows)
    write_json(
        OUT / "stage1_spread_runs.json", {"provenance": provenance(), "names": names, "registered": list(REGISTERED)}
    )
    _ = pl


if __name__ == "__main__":
    main()
