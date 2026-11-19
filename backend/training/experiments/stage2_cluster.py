"""Regime (c) check of the finalist: leave one airport cluster out inside each leave-one-summer-out fold.

For every fold (held-out summer) and every one of the six clusters, the models train on the two other summers WITHOUT
the cluster's airports and are scored on the held-out summer at the cluster's airports: a new site in a new summer.
Two models are run on identical folds: C1 (the v1 recipe, cold) and C3 (plus recent errors). C3's recent-error
features at the new site come from the new site's own earlier observations (dated before the issue date), which is
what a pilot site with a sensor would have; without any local observation they are missing and the model is C1. The
per-cluster outputs are joined into one cache per fold under the names ``C1cl`` and ``C3cl``.
"""

import polars as pl

from stellar_blaze.domain.weather.stations import STATIONS
from training.experiments.common import log, provenance, write_json
from training.experiments.foldrun import CACHE, FOLDS, Context, load_context, record_candidate, run_fold
from training.experiments.report import OUT
from training.experiments.stage1 import recent_features

__all__ = ["clusters", "main", "run_cluster_check"]


def clusters() -> dict[str, tuple[str, ...]]:
    """The six clusters of ADR 0005 with their airports."""
    out: dict[str, list[str]] = {}
    for s in STATIONS:
        out.setdefault(s.cluster, []).append(s.icao)
    return {k: tuple(sorted(v)) for k, v in out.items()}


def run_cluster_check(ctx: Context) -> None:
    """Run C1cl and C3cl on every fold and cluster and write the joined per-fold caches."""
    extra, columns = recent_features(ctx, (3, 7, 14))
    groups = clusters()
    for tag, use_extra in (("C1cl", False), ("C3cl", True)):
        for spec in FOLDS:
            joined = CACHE / f"{tag}__{spec.held_out}__train{'-'.join(str(s) for s in spec.train)}.parquet"
            if joined.exists():
                log(f"{tag}: held-out {spec.held_out}: cached")
                continue
            parts = []
            for cluster, stations in groups.items():
                parts.append(
                    run_fold(
                        f"{tag}_{cluster}",
                        spec,
                        ctx,
                        extra=extra if use_extra else None,
                        extra_columns=columns if use_extra else (),
                        train_exclude=stations,
                        test_only=stations,
                    )
                )
            pl.concat(parts).write_parquet(joined)
        record_candidate(
            tag[:2],
            f"{tag}-leave-one-cluster-out",
            "regime-c",
            "finalist check, six clusters x three folds",
            counted=False,
        )


def main() -> None:
    """Run the regime (c) check."""
    ctx = load_context()
    run_cluster_check(ctx)
    write_json(
        OUT / "stage2_cluster.json",
        {"provenance": provenance(), "clusters": {k: list(v) for k, v in clusters().items()}},
    )


if __name__ == "__main__":
    main()
