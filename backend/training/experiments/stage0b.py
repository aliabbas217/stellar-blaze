"""Stage 0, part 3: where does v1 lose its discrimination? (OMAA, 2026, the committed series and the released sampler.)

Each score below is a way to turn the same forecasts into a danger ranking; all are read on the same hours:

* ``C0``  the raw forecast through the zone engine (margin swept);
* ``V1_50`` v1's P(High or Red) from the 50 samples of the scoreboard (what the product ships);
* ``V1_500`` / ``V1_1000`` the same released model drawn with 500 and 1,000 samples (Monte-Carlo noise removed);
* ``MED`` the corrected medians of T, Td and wind put through the TWL solver (a corrected point forecast);
* ``MED_T`` / ``MED_TD`` / ``MED_WIND`` only one variable corrected (the others raw): which correction costs ranking;
* ``MEAN500`` the mean effective TWL of 500 samples (the expected value instead of the exceedance probability).

The weighted ROC AUC is exact (pairs); the paired intervals are 7-day block bootstrap (2,000 replicates, seed
20261119) of the AUC difference against C0 and against V1_50.
"""

from typing import Final

import numpy as np
import polars as pl

from stellar_blaze.domain.risk.levels import Zone, zone_of
from stellar_blaze.ml.eval_inputs import released_sampler
from stellar_blaze.ml.scoreboard_inputs import SAMPLE_SEED, _corrected_frame
from stellar_blaze.ml.twl_rows import forward_effective, raw_twl
from training.experiments.analysis import day_index, season_length
from training.experiments.common import (
    BOOTSTRAP_BLOCK_DAYS,
    BOOTSTRAP_REPLICATES,
    BOOTSTRAP_SEED,
    REPO_ROOT,
    load_pairs,
    log,
    provenance,
    write_json,
)
from training.experiments.events import Frozen, load_frozen, scoring_frame
from training.experiments.frontier import BlockResampler, auc_exact, percentile_interval
from training.experiments.stage0 import B3_SERIES, MODEL_ID, OUT_DIR

__all__ = ["main"]

_MED: Final = 9  # index of the 0.50 level in the 19-level grid


def _grid(frame: pl.DataFrame, name: str) -> np.ndarray:
    return np.asarray(frame[name].to_list(), dtype=np.float64)


def _twl_eff(frame: pl.DataFrame, frozen: Frozen, t: np.ndarray, td: np.ndarray, wind: np.ndarray) -> np.ndarray:
    work = frame.with_columns(pl.Series("x_t", t), pl.Series("x_td", td), pl.Series("x_wind", np.maximum(wind, 0.0)))
    raw = raw_twl(work, "x_t", "x_td", "x_wind", "fc_sw_wm2", "fc_direct_wm2", "fc_pressure_hpa")
    return np.asarray(raw - frozen.params.twl_margin_w_m2, dtype=np.float64)


def _exceed_share(frame: pl.DataFrame, frozen: Frozen, samples: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    effective = forward_effective(frame, samples, ruleset=frozen.ruleset, params=frozen.params)
    zones = zone_of(effective, frozen.edges)
    finite = zones >= 0
    n = finite.sum(axis=1)
    share = np.where(n > 0, ((zones >= int(Zone.HIGH)) & finite).sum(axis=1) / np.maximum(n, 1), np.nan)
    mean = np.where(n > 0, np.nanmean(np.where(finite, effective, np.nan), axis=1), np.nan)
    return share, mean


def main() -> None:
    """Compute the scores for lead 1 and 2 and write ``artifacts/eval/dev3/stage0_diagnosis_v1.json``."""
    frozen = load_frozen(REPO_ROOT / "backend" / "rulesets")
    series = pl.read_parquet(B3_SERIES)
    gold = load_pairs(summers=[2026], models=["ecmwf_ifs025"]).filter(pl.col("station") == "OMAA")
    # the frame of ``inputs_2026`` (all scored leads, hours 02-15, series order): a row's draws depend on the other rows
    # of its stratum in the one sampler call, so V1_50 below equals the scoreboard's own P(High) only on this frame
    frame_all = (
        series.filter(
            (pl.col("station") == "OMAA")
            & (pl.col("summer") == 2026)
            & pl.col("lead_days").is_in([1, 2, 3, 5, 7])
            & pl.col("valid_time").dt.hour().is_in(list(range(2, 16)))
        )
        .sort("valid_time", "lead_days")
        .join(
            gold.select("station", "valid_time", "lead_days", "fc_sw_wm2", "fc_direct_wm2", "fc_pressure_hpa"),
            on=["station", "valid_time", "lead_days"],
            how="left",
            maintain_order="left",
            validate="1:1",
        )
    )
    sampler = released_sampler(REPO_ROOT / "backend" / "models", MODEL_ID)
    corrected = _corrected_frame(frame_all)
    pick = (frame_all["lead_days"].is_in([1, 2]) & frame_all["valid_time"].dt.hour().is_between(6, 14)).to_numpy()
    frame = frame_all.filter(pl.Series(pick))
    shares: dict[str, np.ndarray] = {}
    for n in (50, 500, 1000):
        log(f"sampling {n}")
        samples = np.asarray(sampler.sample(corrected, n_samples=n, seed=SAMPLE_SEED), dtype=np.float64)[pick]
        share, mean = _exceed_share(frame, frozen, samples)
        shares[f"V1_{n}"] = share
        if n == 500:
            shares["MEAN500"] = -mean
    gt, gtd, gw = _grid(frame, "grid_t"), _grid(frame, "grid_td"), _grid(frame, "grid_wind")
    rt, rtd, rw = (frame[c].to_numpy().astype(np.float64) for c in ("raw_t", "raw_td", "raw_wind"))
    med = {
        "MED": (gt[:, _MED], gtd[:, _MED], gw[:, _MED]),
        "MED_T": (gt[:, _MED], rtd, rw),
        "MED_TD": (rt, gtd[:, _MED], rw),
        "MED_WIND": (rt, rtd, gw[:, _MED]),
    }
    scores: dict[str, np.ndarray] = {"C0": frozen.edges.medium_min - _twl_eff(frame, frozen, rt, rtd, rw)}
    for name, (t, td, wind) in med.items():
        scores[name] = frozen.edges.medium_min - _twl_eff(frame, frozen, t, td, wind)
    scores.update(shares)
    truth_frame = scoring_frame(gold, frozen, leads=(1, 2)).select(
        "valid_time", "lead_days", "w", "danger", "base_ok", "day", "summer"
    )
    joined = frame.select("valid_time", "lead_days").join(
        truth_frame, on=["valid_time", "lead_days"], how="left", maintain_order="left", validate="1:1"
    )
    ok = joined["base_ok"].to_numpy() & np.all([np.isfinite(s) for s in scores.values()], axis=0)
    result: dict[str, object] = {
        "label": "OMAA 2026, v1 committed series; AUC on the real danger-hour event",
        "scores": list(scores),
    }
    resampler = BlockResampler(
        [season_length(2026)], block_days=BOOTSTRAP_BLOCK_DAYS, n_boot=BOOTSTRAP_REPLICATES, seed=BOOTSTRAP_SEED
    )
    for lead in (1, 2):
        mask = ok & (joined["lead_days"].to_numpy() == lead)
        days = day_index(joined["day"].filter(pl.Series(mask)), joined["summer"].filter(pl.Series(mask)), [2026])
        danger = joined["danger"].to_numpy()[mask]
        w = joined["w"].to_numpy()[mask].astype(np.float64)
        n_days = season_length(2026)
        auc_point = {name: auc_exact(s[mask], danger, w) for name, s in scores.items()}
        # replicate AUC through row weights: a resampled day repeats its rows ``count`` times (weights scale)
        reps = {name: np.empty(resampler.n_boot) for name in scores}
        order = np.argsort(days, kind="stable")
        for b in range(resampler.n_boot):
            counts = resampler.counts[b][days[order]]
            keep = counts > 0
            for name, s in scores.items():
                reps[name][b] = auc_exact(s[mask][order][keep], danger[order][keep], (w[order] * counts)[keep])
        diffs = {
            ref: {
                name: {"est": auc_point[name] - auc_point[ref], "ci": percentile_interval(reps[name] - reps[ref])}
                for name in scores
                if name != ref
            }
            for ref in ("C0", "V1_50")
        }
        result[f"lead{lead}"] = {
            "n_rows": int(mask.sum()),
            "n_days": n_days,
            "auc": auc_point,
            "auc_ci": {k: percentile_interval(v) for k, v in reps.items()},
            "diff": diffs,
        }
        log(f"lead {lead}: " + ", ".join(f"{k}={v:.4f}" for k, v in auc_point.items()))
    write_json(OUT_DIR / "stage0_diagnosis_v1.json", {"provenance": provenance(), **result})


if __name__ == "__main__":
    main()
