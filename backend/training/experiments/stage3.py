"""Round-2 runners (plan amendment 3): C8 (same-day refresh), the 500-sample variants and the nested fits C9 needs.

``python -m training.experiments.stage3 c8`` runs C8 on the three folds (50 joint samples, as C1 and C3);
``c8-500`` and ``c3-500`` re-run the same fit with 500 samples (a serving setting); ``nested c3`` / ``nested c8``
fit each model on one training summer and score the other (the out-of-fold scores of the C9 blends). All write per-row
caches under ``RESEARCH_DIR/cache`` and record the candidate in ``candidates_tried.json``; the guards of the same-day
features run before any fold is fitted.
"""

import argparse
from typing import Final

import polars as pl

from training.experiments.common import ALL_SUMMERS, log, provenance, write_json
from training.experiments.foldrun import (
    CACHE,
    FOLDS,
    Context,
    FoldSpec,
    load_context,
    record_candidate,
    run_fold,
)
from training.experiments.report import OUT
from training.experiments.same_day import SAME_DAY_COLUMNS, SAME_DAY_KEYS, same_day_features, same_day_violations
from training.experiments.stage1 import recent_features
from training.experiments.stage2_c7 import AIFS_COLUMNS, aifs_features

__all__ = ["C3_NAME", "C8_NAME", "c8_extra", "main", "nested_specs"]

C3_NAME: Final = "C3_k3-7-14"
C8_NAME: Final = "C8"
_WINDOWS: Final = (3, 7, 14)


def c8_extra(ctx: Context) -> tuple[pl.DataFrame, tuple[str, ...]]:
    """C3's recent-error features joined with the same-day features, after both causality guards have passed."""
    c3, c3_columns = recent_features(ctx, _WINDOWS)
    same_day = same_day_features(ctx.pairs)
    bad = same_day_violations(same_day)
    if bad.height:
        raise RuntimeError(
            f"{bad.height} same-day feature rows use an observation at or after 06:00 UTC of the issue date"
        )
    log(f"same-day features: {same_day.height} rows, guard passed (0 violations)")
    merged = c3.join(same_day.drop("ssrc"), on=list(SAME_DAY_KEYS), how="left", validate="1:1")
    return merged, (*c3_columns, *SAME_DAY_COLUMNS)


def n500_equivalence() -> dict[str, object]:
    """The 500-sample runs against their 50-sample twins: same fit means the CRPS columns agree to the last digit.

    Only the draws differ, so ``p_high`` is allowed to differ (and is reported: mean absolute difference).
    """
    out: dict[str, object] = {}
    for model, base_name in (("C3", C3_NAME), ("C8", C8_NAME)):
        worst = 0.0
        diff_p: list[float] = []
        for spec in FOLDS:
            tag = f"__{spec.held_out}__train{'-'.join(str(s) for s in spec.train)}.parquet"
            a = pl.read_parquet(CACHE / f"{base_name}{tag}")
            b = pl.read_parquet(CACHE / f"{base_name}_n500{tag}")
            joined = a.join(b, on=["station", "valid_time", "lead_days"], suffix="_500", validate="1:1")
            for col in ("crps_t", "crps_td", "crps_wind"):
                gap = (joined[col] - joined[f"{col}_500"]).abs().drop_nans().drop_nulls().max()
                worst = max(worst, float(gap) if gap is not None else 0.0)  # type: ignore[arg-type]
            diff_p.append(float((joined["p_high"] - joined["p_high_500"]).abs().drop_nans().drop_nulls().mean()))  # type: ignore[arg-type]
        out[model] = {
            "max_abs_crps_gap": worst,
            "same_fit": worst < 1e-9,
            "mean_abs_p_high_difference_by_fold": diff_p,
        }
    return out


def run_cluster_c8(ctx: Context, *, workers: int = 8) -> None:
    """Regime (c) check of C8 (not a candidate): leave one airport cluster out inside each fold, as ``stage2_cluster``.

    The new site's own morning observations and recent errors are the features (what a pilot site with a sensor would
    have); the joined per-fold caches are named ``C8cl``.
    """
    from training.experiments.stage2_cluster import clusters

    extra, columns = c8_extra(ctx)
    for spec in FOLDS:
        joined = CACHE / f"C8cl__{spec.held_out}__train{'-'.join(str(x) for x in spec.train)}.parquet"
        if joined.exists():
            log(f"C8cl: held-out {spec.held_out}: cached")
            continue
        parts = [
            run_fold(
                f"C8cl_{cluster}",
                spec,
                ctx,
                extra=extra,
                extra_columns=columns,
                train_exclude=stations,
                test_only=stations,
                workers=workers,
            )
            for cluster, stations in clusters().items()
        ]
        pl.concat(parts).write_parquet(joined)
    record_candidate(
        "C8",
        "C8cl-leave-one-cluster-out",
        "regime-c",
        "regime (c) check of C8, six clusters x three folds",
        counted=False,
    )


def nested_specs() -> tuple[FoldSpec, ...]:
    """One training summer, one scored summer: the six out-of-fold fits the isotonic maps of C2 and C9 are fitted on."""
    return tuple(FoldSpec(held, (trainer,)) for held in ALL_SUMMERS for trainer in ALL_SUMMERS if trainer != held)


def main() -> None:
    """Dispatch the round-2 runs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=["c8", "c8-500", "c3-500", "nested", "c10", "check-500", "cluster"])
    parser.add_argument("model", nargs="?", choices=["c3", "c8"])
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    ctx = load_context()
    if args.what == "c8":
        extra, columns = c8_extra(ctx)
        for spec in FOLDS:
            run_fold(C8_NAME, spec, ctx, extra=extra, extra_columns=columns, force=args.force, workers=args.workers)
        record_candidate(
            "C8",
            "same-day-refresh",
            "candidate",
            "C3 plus six same-day features (hours 02-05 UTC of the issue date); 50 samples",
        )
    elif args.what == "c8-500":
        extra, columns = c8_extra(ctx)
        for spec in FOLDS:
            run_fold(
                f"{C8_NAME}_n500",
                spec,
                ctx,
                extra=extra,
                extra_columns=columns,
                n_samples=500,
                force=args.force,
                workers=args.workers,
            )
        record_candidate("C8", "n500", "candidate", "C8 with 500 joint samples instead of 50 (a serving setting)")
    elif args.what == "c3-500":
        extra, columns = recent_features(ctx, _WINDOWS)
        for spec in FOLDS:
            run_fold(
                f"{C3_NAME}_n500",
                spec,
                ctx,
                extra=extra,
                extra_columns=columns,
                n_samples=500,
                force=args.force,
                workers=args.workers,
            )
        record_candidate(
            "C3", "n500", "candidate", "C3 (k = 3, 7, 14) with 500 joint samples instead of 50 (a serving setting)"
        )
    elif args.what == "cluster":
        run_cluster_c8(ctx, workers=args.workers)
    elif args.what == "check-500":
        report = n500_equivalence()
        write_json(OUT / "stage3_n500_equivalence.json", {"provenance": provenance(), **report})
        log(f"n500 equivalence: {report}")
    elif args.what == "c10":
        extra, columns = c8_extra(ctx)
        rows = aifs_features(ctx)
        for spec in FOLDS:
            if spec.held_out == 2024:  # AIFS has no 2024 forecasts (ADR 0020)
                continue
            run_fold(
                "C10",
                spec,
                ctx,
                extra=extra,
                extra_columns=(*columns, *AIFS_COLUMNS),
                extra_rows=rows,
                force=args.force,
                workers=args.workers,
            )
        record_candidate(
            "C10",
            "c8-aifs",
            "candidate",
            "C8 plus the AIFS features of C7; folds 2025 and 2026 only",
            folds=(2025, 2026),
        )
    else:
        if args.model is None:
            parser.error("nested needs a model: c3 or c8")
        if args.model == "c8":
            extra, columns = c8_extra(ctx)
            name = C8_NAME
        else:
            extra, columns = recent_features(ctx, _WINDOWS)
            name = C3_NAME
        for spec in nested_specs():
            run_fold(name, spec, ctx, extra=extra, extra_columns=columns, force=args.force, workers=args.workers)
        record_candidate(
            args.model.upper(),
            "nested-single-summer",
            "reference",
            "fits on one training summer scoring the other: the out-of-fold scores of the C9 blends",
            counted=False,
        )


if __name__ == "__main__":
    main()
