"""CPU cost of 500 joint samples against 50 (plan amendment 3, release clause (d)), in the repo venv.

Two measurements, each the median of three calls after a warm-up, in seconds, on a machine with nothing else running:

* the serving path's own ``LightGbmCorrector.correct`` for one station and 7 days (98 rows) and 7 days x 7 leads (686
  rows) with the released model's ``n_joint_samples`` overridden to 50 and to 500 (it draws the samples and solves the
  WBGT for each one);
* the TWL solve of 50 and of 500 joint samples (``forward_effective``, the product's function that the zone share of
  every candidate comes from) for the same rows, in one process.

The ceiling for a whole request is the planner's wall p95 of 3 s (ADR 0011); the figures below are one component of it.
"""

import statistics
import time
from collections.abc import Callable
from pathlib import Path
from typing import Final

import numpy as np
import polars as pl

from stellar_blaze.adapters.compute.lgbm_corrector import LightGbmCorrector
from stellar_blaze.ml.serving_path import _forecast_frame, _observed_frame, load_released_model
from stellar_blaze.ml.twl_rows import forward_effective
from training.experiments.common import REPO_ROOT, load_pairs, log, provenance, write_json
from training.experiments.events import load_frozen

__all__ = ["main"]

REPEATS: Final = 3


def _median(fn: Callable[[], object]) -> float:
    fn()
    times = []
    for _ in range(REPEATS):
        started = time.perf_counter()
        fn()
        times.append(time.perf_counter() - started)
    return statistics.median(times)


def main() -> None:
    """Measure and write ``latency_samples.json``."""
    model = load_released_model(REPO_ROOT / "backend" / "models", "corrector-20261114-d327987-6edafa")
    corrector = LightGbmCorrector.load(model)
    frozen = load_frozen(REPO_ROOT / "backend" / "rulesets")
    gold = load_pairs(summers=[2026]).filter(pl.col("station") == "OMAA")
    ifs = gold.filter(pl.col("model") == "ecmwf_ifs025")
    gfs = gold.filter(pl.col("model") == "gfs_seamless")
    window = ifs.filter(pl.col("valid_time").dt.date().is_between(pl.date(2026, 7, 10), pl.date(2026, 7, 16)))
    frames = {"98_rows": window.filter(pl.col("lead_days") == 1), "686_rows": window}
    history = _observed_frame(ifs.filter(pl.col("lead_days") == 1))
    rng = np.random.default_rng(0)
    out: dict[str, float] = {}
    for n in (50, 500):
        corrector._config = corrector._config.model_copy(update={"n_joint_samples": n})  # noqa: SLF001 - timing only
        for label, frame in frames.items():
            gfs_rows = gfs.filter(pl.col("valid_time").is_in(frame["valid_time"].implode()))

            def correct(f: pl.DataFrame = frame, g: pl.DataFrame = gfs_rows) -> object:
                return corrector.correct(
                    ifs=_forecast_frame(f), gfs=_forecast_frame(g), history=history, history_ifs=None
                )

            out[f"v1_correct_{label}_n{n}"] = _median(correct)
            log(f"correct {label} n={n}: {out[f'v1_correct_{label}_n{n}']:.3f} s")
            base = np.stack(
                [
                    frame["fc_t_c"].cast(pl.Float64).fill_null(30.0).to_numpy(),
                    frame["fc_td_c"].cast(pl.Float64).fill_null(10.0).to_numpy(),
                    frame["fc_wind_ms"].cast(pl.Float64).fill_null(3.0).to_numpy(),
                ],
                axis=1,
            )
            samples = base[:, None, :] + rng.normal(scale=[1.0, 1.0, 0.5], size=(frame.height, n, 3))
            samples[:, :, 2] = np.maximum(samples[:, :, 2], 0.0)

            def solve(f: pl.DataFrame = frame, s: np.ndarray = samples) -> object:
                return forward_effective(f, s, ruleset=frozen.ruleset, params=frozen.params)

            out[f"twl_solve_{label}_n{n}"] = _median(solve)
            log(f"twl {label} n={n}: {out[f'twl_solve_{label}_n{n}']:.3f} s")
    path = Path(__file__).resolve().parents[3] / "artifacts" / "eval" / "dev3" / "latency_samples.json"
    write_json(
        path,
        {
            "provenance": provenance(extra={"cpu": "AMD Ryzen 9 5900HX, 8 cores", "repeats": REPEATS}),
            "seconds": out,
            "ceiling_s": 3.0,
            "ceiling_source": "planner wall p95, ADR 0011",
        },
    )


if __name__ == "__main__":
    main()
