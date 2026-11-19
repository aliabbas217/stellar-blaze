"""Stage 0 of the v2 bake-off: reproduce the v1 policy scoreboard, then re-score v1 on the real danger-hour event.

Part 1 (``reproduce``) rebuilds ``artifacts/eval/2026/policy_scoreboard.json`` lead 1 from the committed
``corrected_series_OMAA.parquet`` with the repo's own scoring code (``inputs_2026``, ``warnings_scoreboard``, ruleset
``ae-heat-2026.1``, margin 7 W/m2, the released model's sampler) and compares every missed-danger and false-alarm figure
with the committed file. A mismatch stops the run.

Part 2 (``diagnose``) puts v1's P(High or Red) and the raw forecast (C0: the zone engine on the raw forecast with the
margin swept) on the same hours and computes ROC AUC, average precision and the POD-against-false-alarm-hours frontier
of both, with paired 7-day block-bootstrap intervals. 2026 is v1's own pre-registered test summer, so this is the
re-scoring of a number that already exists, not a v2 candidate.

Run from ``backend/`` with ``PYTHONPATH=src`` and ``SB_DATA_DIR`` set.
"""

import argparse
import hashlib
import json
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final

import numpy as np
import polars as pl

from stellar_blaze.domain.scoreboard import Provenance, ProvenanceLabel
from stellar_blaze.ml.eval_inputs import released_sampler
from stellar_blaze.ml.scoreboard_inputs import inputs_2026, load_theta
from stellar_blaze.ml.scoreboards import BoardContext, warnings_scoreboard
from training.experiments.analysis import FrontierSpec, analyse
from training.experiments.common import REPO_ROOT, RESEARCH_DIR, load_pairs, log, provenance, write_json
from training.experiments.events import FROZEN_RULESET_ID, load_frozen, scoring_frame

__all__ = ["main"]

B3_SERIES: Final = Path(r"D:\dev\stellar-blaze-b3\artifacts\eval\2026\corrected_series_OMAA.parquet")
B3_MANIFEST: Final = Path(r"D:\dev\stellar-blaze-b3\artifacts\eval\2026\corrected_series_OMAA.manifest.json")
MODEL_ID: Final = "corrector-20261114-d327987-6edafa"
POLICIES: Final = ("P0", "P1", "P2", "P3_protect", "P3_balanced")
OUT_DIR: Final = REPO_ROOT / "artifacts" / "eval" / "dev3"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reproduce() -> tuple[pl.DataFrame, dict[str, object]]:
    """Re-score v1 with the repo's scoreboard code and compare with the committed file (lead 1, every policy)."""
    series_sha = _sha256(B3_SERIES)
    recorded = json.loads(B3_MANIFEST.read_bytes())["sha256"]
    if series_sha != recorded:
        raise RuntimeError(f"the committed series hashes to {series_sha}, its manifest says {recorded}")
    frozen = load_frozen(REPO_ROOT / "backend" / "rulesets")
    series = pl.read_parquet(B3_SERIES)
    gold = load_pairs(summers=[2026], models=["ecmwf_ifs025"]).filter(pl.col("station") == "OMAA")
    sampler = released_sampler(REPO_ROOT / "backend" / "models", MODEL_ID)
    inputs = inputs_2026(series, gold, sampler, frozen.ruleset, frozen.params, icao="OMAA")
    theta = load_theta(REPO_ROOT / "artifacts" / "eval" / "dev" / "theta.json")
    context = BoardContext(
        evaluation_set="scored_2026",
        station="OMAA",
        season_start=date(2026, 5, 15),
        season_end=date(2026, 9, 30),
        ruleset_id=FROZEN_RULESET_ID,
        ruleset_sha256=frozen.ruleset_sha256,
        provenance=Provenance(
            protocol_path="docs/research/2026-11-19-model-v2-plan.md",
            protocol_anchor="#stage-0",
            script="training.experiments.stage0",
            function="reproduce",
            git_sha="0" * 7,
            data_sha256=str(provenance()["gold_sha256"]),
            model_id=MODEL_ID,
            label=ProvenanceLabel.REAL,
            generated_at=datetime.now(UTC),
        ),
        evaluation_label="REPRODUCTION of the v1 2026 scoreboard from the committed series (v2 bake-off, stage 0)",
    )
    board = warnings_scoreboard(
        inputs.rows,
        theta_protect=theta.theta_protect,
        theta_balanced=theta.theta_balanced,
        ruleset=frozen.ruleset,
        params=frozen.params,
        context=context,
    )
    committed = json.loads((REPO_ROOT / "artifacts" / "eval" / "2026" / "policy_scoreboard.json").read_bytes())
    report_rows: list[dict[str, object]] = []
    ok = True
    for lead in (1, 2, 3):
        mine = next(r for r in board.leads if r.lead_days == lead)
        theirs = next(r for r in committed["leads"] if r["lead_days"] == lead)
        for policy in POLICIES:
            a = next(r for r in mine.rows if r.policy == policy)
            b = next(r for r in theirs["rows"] if r["policy"] == policy)
            for field in ("missed_danger_hours", "false_alarm_hours"):
                mine_v, theirs_v = getattr(a, field).value, b[field]["value"]
                same = abs(mine_v - theirs_v) < 1e-9
                ok &= same
                report_rows.append(
                    {
                        "lead": lead,
                        "policy": policy,
                        "field": field,
                        "mine": mine_v,
                        "committed": theirs_v,
                        "same": same,
                    }
                )
    report: dict[str, object] = {
        "series_sha256": series_sha,
        "rows": report_rows,
        "all_equal": ok,
        "n_days_mine": board.n_days,
        "n_days_committed": committed["n_days"],
    }
    if not ok:
        raise RuntimeError("the re-score does not reproduce the committed scoreboard; stop (see the report rows)")
    return inputs.rows, report


def _v1_frame(v1_rows: pl.DataFrame) -> pl.DataFrame:
    """v1's P(High or Red) per OMAA 2026 station-hour-lead (its sampler draw, as the scoreboard reads it)."""
    share = pl.when(pl.col("n_finite") > 0).then(pl.col("n_high") / pl.col("n_finite")).otherwise(None)
    return v1_rows.select(
        "valid_time", "lead_days", share.alias("s_V1"), "n_finite", "truth_twl", "raw_twl_eff"
    ).with_columns(pl.col("lead_days").cast(pl.Int64))


def diagnose(v1_rows: pl.DataFrame) -> dict[str, object]:
    """v1 against C0 on the real event, OMAA 2026, leads 1 and 2: AUC, AP and the frontier with paired intervals."""
    frozen = load_frozen(REPO_ROOT / "backend" / "rulesets")
    gold = load_pairs(summers=[2026], models=["ecmwf_ifs025"]).filter(pl.col("station") == "OMAA")
    frame = scoring_frame(gold, frozen)
    v1 = _v1_frame(v1_rows)
    joined = frame.join(v1, on=["valid_time", "lead_days"], how="left", suffix="_v1", validate="1:1")
    # the two TWL computations (mine from gold, the repo's from the series join) must agree on every shared row
    both = joined.filter(
        pl.col("truth_twl_v1").is_not_null() & pl.col("truth_twl").is_finite() & pl.col("truth_twl_v1").is_finite()
    )
    twl_gap = float(np.max(np.abs(both["truth_twl"].to_numpy() - both["truth_twl_v1"].to_numpy()), initial=0.0))
    shared = both.filter(pl.col("raw_twl_eff").is_finite() & pl.col("raw_twl_eff_v1").is_finite())
    raw_gap = float(np.max(np.abs(shared["raw_twl_eff"].to_numpy() - shared["raw_twl_eff_v1"].to_numpy()), initial=0.0))
    joined = joined.with_columns(
        (frozen.edges.medium_min - pl.col("raw_twl_eff")).alias("s_C0"),
        pl.col("raw_wbgt_c").alias("s_C0W"),
        pl.col("s_V1"),
    )
    analyses: dict[str, object] = {}
    for lead in (1, 2):
        spec = FrontierSpec(summers=(2026,), stations=("OMAA",), lead=lead)
        log(f"stage0 diagnose lead {lead}")
        analyses[f"lead{lead}"] = analyse(
            joined,
            ["C0", "C0W", "V1"],
            spec,
            operating_points={"V1": {"theta030": 0.3, "theta045": 0.45}, "C0W": {"wbgt32": 32.0}},
        )
    return {"check_twl_max_abs_gap": twl_gap, "check_raw_twl_eff_max_abs_gap": raw_gap, "analyses": analyses}


def main() -> None:
    """Run both parts and write ``artifacts/eval/dev3/stage0_*.json``."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-diagnose", action="store_true")
    args = parser.parse_args()
    rows, report = reproduce()
    log(f"reproduction: all_equal={report['all_equal']}")
    write_json(OUT_DIR / "stage0_reproduction.json", {"provenance": provenance(), **report})
    if args.skip_diagnose:
        return
    result = diagnose(rows)
    write_json(
        OUT_DIR / "stage0_real_event_v1.json",
        {"provenance": provenance(extra={"label_note": "v1 re-scored on 2026"}), **result},
    )
    RESEARCH_DIR.mkdir(parents=True, exist_ok=True)
    np.save(RESEARCH_DIR / "stage0_done.npy", np.array([1]))


if __name__ == "__main__":
    main()
