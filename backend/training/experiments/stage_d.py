"""Stage D: release PREPARATION for a candidate that cleared the whole rule (plan section 8 and Amendment 3, item 5).

This writes files and nothing else: it fits the C8 family on all three summers, writes a hash-locked model directory
under a NEW model id (v1 is never touched), the blend tables of C9b when asked, and the development scoreboard through
the repo's own scoreboard code. It does not wire anything into ``serving_path``, the replay or the website, and it does
not write under ``backend/models`` (``scan_models`` reads that directory in tests and at start-up).

The model directory has the layout of ``ml.artefacts.write_model`` and reuses its helpers; the two differences are
written down in ``params.json`` and the card: the booster feature list includes the recent-error and same-day columns
(``write_model`` would record the cold set only), and ``blend/`` holds the C9b tables.
"""

import argparse
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

import numpy as np
import polars as pl
from sklearn.isotonic import IsotonicRegression

from stellar_blaze.adapters.compute.lgbm_corrector import dump_booster
from stellar_blaze.domain.config.models import ManifestFile, ModelManifest
from stellar_blaze.domain.forecast.grid import PAIRS
from stellar_blaze.domain.forecast.schemas import QUANTILE_COLUMNS
from stellar_blaze.ml.artefacts import (
    _BOOSTER_SUFFIX,
    _canonical_json,
    _parquet_bytes,
    _sha256,
    render_model_card,
)
from stellar_blaze.ml.train import model_id
from stellar_blaze.ml.training_config import load_training_config
from training.experiments.common import ALL_SUMMERS, REPO_ROOT, file_sha256, log, provenance, write_json
from training.experiments.foldrun import CACHE, FOLDS, Context, load_context
from training.experiments.report import scoring_all
from training.experiments.same_day import SAME_DAY_COLUMNS
from training.experiments.stage3 import C8_NAME, c8_extra
from training.experiments.variant import TrainedVariant, train_variant

__all__ = ["blend_tables", "fit_all", "main", "write_v2_model"]

OUT_DIR: Final = REPO_ROOT / "artifacts" / "eval" / "dev3" / "v2_candidate"
CONFIG: Final = REPO_ROOT / "backend" / "training" / "configs" / "corrector-v2-c8.toml"
GOLD_MANIFEST: Final = REPO_ROOT / "docs" / "research" / "2026-11-12-gold-dataset-manifest.json"
FEATURE_NOTE: Final = {
    "recent_error": "rerr{3,7,14}_{t,td,wind}: mean of observed minus raw IFS forecast over the daily values of the "
    "dates D-L-k .. D-L-1 (hour-block of the row; null when none)",
    "same_day": "sderr_{t,td,wind}: mean of observed minus the lead-L IFS forecast over 02-05 UTC of the issue date; "
    "s5err_{t,td,wind}: the same at 05 UTC; null for the early block (hours before 06 UTC) and when the morning is "
    "missing",
}


def fit_all(ctx: Context) -> TrainedVariant:
    """C8 fitted on all three summers (registered configuration, joint WBGT offsets included)."""
    extra, columns = c8_extra(ctx)
    cfg, digest = load_training_config(CONFIG)
    log(f"fitting {C8_NAME} on {list(ALL_SUMMERS)} with config {cfg.name} ({digest[:6]}), {len(columns)} extra columns")
    return train_variant(ctx.pairs, cfg, cfg_sha256=digest, extra=extra, extra_columns=columns, wbgt=True)


def blend_tables(ctx: Context, base_file: str = C8_NAME) -> dict[str, bytes]:
    """The C9b tables fitted on the three summers' out-of-fold scores (each summer scored by the other two's model).

    For each lead: the empirical distribution of the model's out-of-fold score (value and count; it has at most 51
    levels), of the raw WBGT (the exact sorted values, one parquet per lead) and the isotonic knots of the blend.
    """
    frame = scoring_all(ctx).filter(pl.col("base_ok") & pl.col("raw_wbgt_c").is_finite())
    parts = [
        pl.read_parquet(CACHE / f"{base_file}__{spec.held_out}__train{'-'.join(str(s) for s in spec.train)}.parquet")
        for spec in FOLDS
    ]
    scores = pl.concat(parts).select(
        "station", "valid_time", pl.col("lead_days").cast(pl.Int64), pl.col("p_high").alias("p_oof")
    )
    joined = frame.join(scores, on=["station", "valid_time", "lead_days"], how="inner", validate="1:1").filter(
        pl.col("p_oof").is_finite()
    )
    files: dict[str, bytes] = {}
    meta: dict[str, Any] = {"weights": [0.5, 0.5], "leads": {}}
    for lead in (1, 2, 3):
        part = joined.filter(pl.col("lead_days") == lead)
        p = part["p_oof"].to_numpy().astype(np.float64)
        wbgt = part["raw_wbgt_c"].to_numpy().astype(np.float64)
        w = part["w"].to_numpy().astype(np.float64)
        danger = part["danger"].to_numpy().astype(np.float64)
        sorted_p, sorted_w = np.sort(p), np.sort(wbgt)

        def cdf(ref: np.ndarray, x: np.ndarray) -> np.ndarray:
            return (np.searchsorted(ref, x, side="left") + np.searchsorted(ref, x, side="right")) / (2.0 * ref.size)

        blend = 0.5 * cdf(sorted_p, p) + 0.5 * cdf(sorted_w, wbgt)
        iso = IsotonicRegression(y_min=0.0, y_max=1.0, increasing=True, out_of_bounds="clip").fit(
            blend, danger, sample_weight=w
        )
        values, counts = np.unique(p, return_counts=True)
        meta["leads"][str(lead)] = {
            "n_rows": int(p.size),
            "model_score_values": [float(v) for v in values],
            "model_score_counts": [int(c) for c in counts],
            "isotonic_x": [float(v) for v in iso.X_thresholds_],
            "isotonic_y": [float(v) for v in iso.y_thresholds_],
        }
        files[f"blend/ecdf_wbgt_lead{lead}.parquet"] = _parquet_bytes(pl.DataFrame({"raw_wbgt_c": sorted_w}))
    files["blend/blend.json"] = _canonical_json(meta)
    return files


def write_v2_model(
    variant: TrainedVariant,
    *,
    out_dir: Path,
    created_at: datetime,
    git_sha: str,
    dev_metrics: dict[str, dict[str, float]],
    extra_files: dict[str, bytes] | None = None,
    addendum: str = "",
) -> Path:
    """Write the hash-locked model directory of ``variant`` under ``out_dir`` and return its path.

    Raises:
        FileExistsError: The model id already exists (a model id is never overwritten).
    """
    trained = variant.trained
    identifier = model_id(created_at.astimezone(UTC).date(), git_sha, trained.cfg_sha256)
    final = out_dir / identifier
    if final.exists():
        raise FileExistsError(f"{final} exists; a model id is never overwritten")
    files: dict[str, bytes] = {}
    for target in sorted(trained.boosters, key=lambda t: t.value):
        for column, booster in zip(QUANTILE_COLUMNS, trained.boosters[target], strict=True):
            files[f"boosters/{target.value}/{column}{_BOOSTER_SUFFIX}"] = dump_booster(booster)
    files["conformal.json"] = _canonical_json(trained.offsets.model_dump(mode="json"))
    files["copula.json"] = _canonical_json(
        {
            "variables": ["t", "td", "wind"],
            "corr": {key: matrix.tolist() for key, matrix in trained.copulas.items()},
            "fallback": list(trained.copula_fallback),
        }
    )
    files["fold_stats/pooled.parquet"] = _parquet_bytes(trained.stats.pooled_climatology)
    files["fold_stats/station.parquet"] = _parquet_bytes(trained.stats.station_climatology)
    files["params.json"] = _canonical_json(
        {
            "config": trained.cfg.model_dump(mode="json"),
            "config_sha256": trained.cfg_sha256,
            "feature_columns": list(variant.columns),
            "feature_definitions": FEATURE_NOTE,
            "same_day_columns": list(SAME_DAY_COLUMNS),
            "boosted_targets": sorted(t.value for t in trained.boosters),
            "counts": {
                "train_rows": trained.train_rows,
                "cal_rows": trained.cal_rows,
                "wbgt_rejected_rows": trained.wbgt_rejected_rows,
            },
            "summers": list(trained.summers),
            "stations": list(trained.stations),
        }
    )
    files.update(extra_files or {})

    def manifest_of(listed: dict[str, bytes]) -> ModelManifest:
        return ModelManifest(
            model_id=identifier,
            created_at=created_at,
            git_sha=git_sha,
            uv_lock_sha256=_sha256((REPO_ROOT / "backend" / "uv.lock").read_bytes().replace(b"\r\n", b"\n")),
            gold_manifest_sha256=file_sha256(GOLD_MANIFEST),
            training_config_path="training/configs/corrector-v2-c8.toml",
            training_config_sha256=trained.cfg_sha256,
            calibrated_pairs=PAIRS,
            metrics=dev_metrics,
            files=tuple(ManifestFile(path=p, sha256=_sha256(listed[p])) for p in sorted(listed)),
        )

    card = render_model_card(manifest_of(files), None, trained=trained) + "\n" + addendum
    files["model_card.md"] = card.encode("utf-8")
    manifest = _canonical_json(manifest_of(files).model_dump(mode="json"))
    partial = out_dir / f".{identifier}.partial"
    if partial.exists():
        shutil.rmtree(partial)
    try:
        for path, data in {**files, "manifest.json": manifest}.items():
            destination = partial / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
        partial.rename(final)
    except BaseException:
        shutil.rmtree(partial, ignore_errors=True)
        raise
    return final


def development_scoreboard(ctx: Context, method_file: str, *, n_tried: int, uses_morning: bool) -> Path:
    """``policy_scoreboard.v2.json``: the repo's own warnings scoreboard on OMAA 2026 from a fold-2026 run.

    The rows are the scoring frame of the OMAA 2026 working daytime with the candidate's sample shares in place of v1's
    (``n_high``, ``n_finite`` from the cache of the leave-one-summer-out fold whose training summers are 2024 and 2025);
    the policies P0 to P2 are the raw forecast's and are the same as v1's, P3 uses the registered thetas of v1
    (``artifacts/eval/dev/theta.json``), which were selected for v1's probabilities and are NOT re-tuned here. The
    board is labelled a development result, never the pre-registered 2026 board.
    """
    from datetime import date

    from stellar_blaze.domain.scoreboard import Provenance, ProvenanceLabel
    from stellar_blaze.ml.scoreboard_inputs import load_theta
    from stellar_blaze.ml.scoreboards import BoardContext, warnings_scoreboard
    from training.experiments.events import FROZEN_RULESET_ID

    if method_file.startswith("blend:"):
        # C9b: its isotonic probability stands in for the sample share (n_high = p, n_finite = 1), so the repo's P3
        # reads "warn when the blend's calibrated probability is at least theta"
        from training.experiments.round2 import round2_frame

        label = method_file.removeprefix("blend:")
        blended, _ = round2_frame(ctx, models=("C8",), smoothed=(), blends=((label, "C8"),))
        cache = blended.select(
            "station",
            "valid_time",
            "lead_days",
            pl.col(f"s_{label}").alias("p_high"),
            pl.when(pl.col(f"s_{label}").is_finite()).then(1.0).otherwise(0.0).alias("n_finite"),
        )
    else:
        fold = next(spec for spec in FOLDS if spec.held_out == 2026)
        cache = pl.read_parquet(
            CACHE / f"{method_file}__2026__train{'-'.join(str(x) for x in fold.train)}.parquet"
        ).with_columns(pl.col("lead_days").cast(pl.Int64))
    frame = scoring_all(ctx).filter((pl.col("station") == "OMAA") & (pl.col("summer") == 2026))
    rows = (
        frame.join(
            cache.select("station", "valid_time", "lead_days", "p_high", "n_finite"),
            on=["station", "valid_time", "lead_days"],
            how="left",
            validate="1:1",
        )
        .with_columns(
            pl.when(pl.col("n_finite") > 0).then(pl.col("p_high") * pl.col("n_finite")).otherwise(0.0).alias("n_high"),
            pl.col("truth_ok").alias("has_joint_obs"),
        )
        .select(
            "valid_time",
            "lead_days",
            "truth_twl",
            "truth_t_c",
            "raw_wbgt_c",
            "raw_twl_eff",
            "n_high",
            "n_finite",
            "has_joint_obs",
        )
        .sort("valid_time", "lead_days")
    )
    frozen = ctx.frozen
    theta = load_theta(REPO_ROOT / "artifacts" / "eval" / "dev" / "theta.json")
    label = (
        f"DEVELOPMENT, leave-one-summer-out fold 2026 (training summers 2024, 2025); not pre-registered; {n_tried} "
        "candidates tried; v1's registered thetas, not re-tuned"
        + ("; uses the morning's observations (a same-day refresh at about 10:00 local)" if uses_morning else "")
    )
    context = BoardContext(
        evaluation_set="scored_2026",
        station="OMAA",
        season_start=date(2026, 5, 15),
        season_end=date(2026, 9, 30),
        ruleset_id=FROZEN_RULESET_ID,
        ruleset_sha256=frozen.ruleset_sha256,
        provenance=Provenance(
            protocol_path="docs/research/2026-11-19-model-v2-plan.md",
            protocol_anchor="#9-amendments",
            script="training.experiments.stage_d",
            function="development_scoreboard",
            git_sha=str(provenance()["git_sha"])[:7],
            data_sha256=str(provenance()["gold_sha256"]),
            model_id=method_file,
            label=ProvenanceLabel.REAL,
            generated_at=datetime.now(UTC),
        ),
        evaluation_label=label,
    )
    board = warnings_scoreboard(
        rows,
        theta_protect=theta.theta_protect,
        theta_balanced=theta.theta_balanced,
        ruleset=frozen.ruleset,
        params=frozen.params,
        context=context,
    )
    path = REPO_ROOT / "artifacts" / "eval" / "dev3" / "policy_scoreboard.v2.json"
    path.write_text(board.model_dump_json(indent=1) + "\n", encoding="utf-8", newline="\n")
    # sanity check of the row construction: the raw-forecast policies P0 to P2 do not depend on the model, so they must
    # equal the committed v1 board exactly
    committed = json.loads((REPO_ROOT / "artifacts" / "eval" / "2026" / "policy_scoreboard.json").read_bytes())
    checks: list[dict[str, object]] = []
    for lead in (1, 2, 3):
        mine = next(r for r in board.leads if r.lead_days == lead)
        theirs = next(r for r in committed["leads"] if r["lead_days"] == lead)
        for policy in ("P0", "P1", "P2"):
            a_row = next(r for r in mine.rows if r.policy == policy)
            b_row = next(r for r in theirs["rows"] if r["policy"] == policy)
            for field in ("missed_danger_hours", "false_alarm_hours"):
                value, other = getattr(a_row, field).value, b_row[field]["value"]
                checks.append({"lead": lead, "policy": policy, "field": field, "v2_board": value, "v1_board": other})
    equal = all(abs(float(c["v2_board"]) - float(c["v1_board"])) < 1e-9 for c in checks)  # type: ignore[arg-type]
    write_json(
        REPO_ROOT / "artifacts" / "eval" / "dev3" / "policy_scoreboard.v2.checks.json",
        {"provenance": provenance(), "p0_p2_equal_to_committed_v1_board": equal, "rows": checks},
    )
    if not equal:
        raise RuntimeError("P0 to P2 of the v2 development board differ from the committed v1 board: stop")
    return path


def _hashes(path: Path) -> dict[str, str]:
    manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
    return {f["path"]: f["sha256"] for f in manifest["files"]}


def main() -> None:
    """``fit`` the candidate on all three summers and write the directory (the addendum text comes from a file)."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=["fit", "scoreboard"])
    parser.add_argument("--blend", action="store_true", help="also write the C9b tables")
    parser.add_argument("--addendum", type=Path, help="markdown appended to the model card")
    parser.add_argument("--metrics", type=Path, help="JSON {regime: {metric: value}} for the manifest")
    parser.add_argument("--git-sha")
    parser.add_argument("--method-file", default="C8", help="fold-cache name the scoreboard reads")
    parser.add_argument("--n-tried", type=int, default=0)
    args = parser.parse_args()
    ctx = load_context()
    if args.what == "scoreboard":
        path = development_scoreboard(ctx, args.method_file, n_tried=args.n_tried, uses_morning=True)
        log(f"wrote {path}")
        return
    variant = fit_all(ctx)
    extra = blend_tables(ctx) if args.blend else None
    path = write_v2_model(
        variant,
        out_dir=OUT_DIR,
        created_at=datetime.now(UTC),
        git_sha=args.git_sha,
        dev_metrics=json.loads(args.metrics.read_text(encoding="utf-8")),
        extra_files=extra,
        addendum=args.addendum.read_text(encoding="utf-8"),
    )
    log(f"wrote {path} ({len(_hashes(path))} hashed files); provenance {provenance()['gold_sha256'][:12]}")


if __name__ == "__main__":
    main()
