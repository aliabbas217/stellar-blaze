"""Leave-one-summer-out runs of the quantile-grid candidates (C1, C3) and their per-row scores.

``run_fold`` trains one variant on the training summers of a fold, predicts the held-out summer's working-daytime rows
at leads 1-3 and returns one row per (station, valid time, lead) with P(High or Red) (the share of 50 joint samples
whose effective TWL is in the High or Red zone, the product's own definition) and the CRPS of T, Td and wind on the
19-level grid. Rows are cached under ``RESEARCH_DIR/cache`` so a resumed run never refits.

Nothing of the held-out summer enters a fitted object: fold statistics, boosters, conformal offsets and copulas come
from the training summers only; the only held-out data a feature reads are the held-out summer's own earlier days, and
only for the recent-error features, dated before the issue date (``recent_error``).
"""

import hashlib
import json
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Final

import numpy as np
import polars as pl

from stellar_blaze.domain.forecast.features import Target
from stellar_blaze.domain.forecast.grid import F64
from stellar_blaze.ml.metrics import crps_grid
from stellar_blaze.ml.training_config import TrainingConfig, load_training_config
from training.experiments.common import ALL_SUMMERS, REPO_ROOT, RESEARCH_DIR, load_pairs, log
from training.experiments.events import Frozen, load_frozen
from training.experiments.parallel import exceed_share, parallel_effective
from training.experiments.variant import corrected_variant, prepare_frame, train_variant

__all__ = ["CACHE", "FOLDS", "Context", "FoldSpec", "load_context", "record_candidate", "run_fold"]

CACHE: Final = RESEARCH_DIR / "cache"
CONFIG_PATH: Final = REPO_ROOT / "backend" / "training" / "configs" / "corrector-v1.toml"
LEDGER: Final = REPO_ROOT / "artifacts" / "eval" / "dev3" / "candidates_tried.json"
SCORED_LEADS: Final = (1, 2, 3)
WORKING_HOURS: Final = tuple(range(6, 15))
_TARGETS: Final = (("t", Target.T), ("td", Target.TD), ("wind", Target.WIND))


@dataclass(frozen=True)
class FoldSpec:
    """One fold: the held-out summer and the summers the models may train on."""

    held_out: int
    train: tuple[int, ...]


FOLDS: Final[tuple[FoldSpec, ...]] = tuple(FoldSpec(s, tuple(t for t in ALL_SUMMERS if t != s)) for s in ALL_SUMMERS)


@dataclass(frozen=True, eq=False)
class Context:
    """What a fold run needs: the gold rows of all three summers (IFS and GFS), the frozen ruleset, the v1 config."""

    pairs: pl.DataFrame
    frozen: Frozen
    cfg: TrainingConfig
    cfg_sha256: str


def load_context() -> Context:
    """Read the gold pairs (IFS and GFS, all three summers), the frozen ruleset and the v1 training config."""
    cfg, digest = load_training_config(CONFIG_PATH)
    return Context(
        pairs=load_pairs(),
        frozen=load_frozen(REPO_ROOT / "backend" / "rulesets"),
        cfg=cfg,
        cfg_sha256=digest,
    )


def _crps_column(frame: pl.DataFrame, grids: dict[Target, F64], name: str, target: Target) -> F64:
    raw = frame[f"raw_{name}"].cast(pl.Float64).fill_null(float("nan")).to_numpy().astype(np.float64)
    error = frame[f"y_{name}"].cast(pl.Float64).fill_null(float("nan")).to_numpy().astype(np.float64)
    observed = raw + error
    grid = grids[target]
    ok = np.isfinite(observed) & np.isfinite(grid).all(axis=1)
    out = np.full(frame.height, np.nan)
    if ok.any():
        out[ok] = crps_grid(observed[ok], grid[ok])
    return out


def run_fold(
    name: str,
    spec: FoldSpec,
    ctx: Context,
    *,
    extra: pl.DataFrame | None = None,
    extra_columns: tuple[str, ...] = (),
    force: bool = False,
    extra_rows: pl.DataFrame | None = None,
    train_exclude: tuple[str, ...] = (),
    test_only: tuple[str, ...] = (),
    n_samples: int | None = None,
    workers: int = 8,
) -> pl.DataFrame:
    """Train on ``spec.train``, score ``spec.held_out``; one row per held-out station-hour-lead (cached).

    Columns: ``station``, ``valid_time``, ``lead_days``, ``p_high``, ``n_finite``, ``crps_t``, ``crps_td``,
    ``crps_wind``.

    ``n_samples`` replaces the number of joint samples drawn per row (a serving setting: the boosters, offsets and
    copulas are the same fit, the draws are new); ``workers`` is the number of TWL-solver processes.
    """
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{name}__{spec.held_out}__train{'-'.join(str(s) for s in spec.train)}.parquet"
    if path.exists() and not force:
        log(f"{name}: held-out {spec.held_out}: cached")
        return pl.read_parquet(path)
    started = datetime.now(UTC)
    train = ctx.pairs.filter(pl.col("summer").is_in(list(spec.train)))
    test = ctx.pairs.filter(pl.col("summer") == spec.held_out)
    if train_exclude:  # a held-out cluster: its stations leave the training rows (regime (c))
        train = train.filter(~pl.col("station").is_in(list(train_exclude)))
    if test_only:
        test = test.filter(pl.col("station").is_in(list(test_only)))
    log(f"{name}: held-out {spec.held_out}: training on {spec.train} ({train.height} gold rows)")
    variant = train_variant(
        train,
        ctx.cfg,
        cfg_sha256=ctx.cfg_sha256,
        extra=extra,
        extra_columns=extra_columns,
        wbgt=False,
        extra_rows=extra_rows,
    )
    frame = prepare_frame(test, variant.trained.stats, extra, extra_rows).filter(
        pl.col("lead_days").is_in(list(SCORED_LEADS)) & pl.col("hour_utc").is_in(list(WORKING_HOURS))
    )
    if n_samples is not None:
        drawn_cfg = variant.trained.cfg.model_copy(update={"n_joint_samples": n_samples})
        variant = replace(variant, trained=replace(variant.trained, cfg=drawn_cfg))
    grids, samples = corrected_variant(variant, frame, samples=True)
    if samples is None:
        raise RuntimeError("no joint samples were drawn")
    log(f"{name}: held-out {spec.held_out}: fitted, solving TWL for {frame.height} rows")
    effective = parallel_effective(frame, samples, ctx.frozen.ruleset, ctx.frozen.params, workers=workers)
    share, n_finite = exceed_share(effective, ctx.frozen.edges)
    out = pl.DataFrame(
        {
            "station": frame["station"],
            "valid_time": frame["valid_time"],
            "lead_days": frame["lead_days"].cast(pl.Int64),
            "p_high": share,
            "n_finite": n_finite,
            **{f"crps_{n}": _crps_column(frame, grids, n, t) for n, t in _TARGETS},
        }
    )
    out.write_parquet(path)
    log(f"{name}: held-out {spec.held_out}: done in {(datetime.now(UTC) - started).total_seconds():.0f} s")
    return out


def record_candidate(
    name: str, variant: str, kind: str, note: str, *, counted: bool = True, folds: tuple[int, ...] = ALL_SUMMERS
) -> None:
    """Append (or update) a line of ``candidates_tried.json``: every candidate and variant run, none dropped."""
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    ledger: list[dict[str, object]] = json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else []
    key = f"{name}/{variant}"
    entry: dict[str, object] = {
        "id": key,
        "candidate": name,
        "variant": variant,
        "kind": kind,
        "counted_in_N": counted,
        "folds_run": list(folds),
        "note": note,
        "recorded_at": datetime.now(UTC).isoformat(),
        "digest": hashlib.sha256(key.encode()).hexdigest()[:8],
    }
    ledger = [e for e in ledger if e["id"] != key] + [entry]
    LEDGER.write_text(json.dumps(ledger, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
