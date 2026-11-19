"""Inference latency on CPU of the learners, for release clause (d) of the plan.

``--mode repo`` (repo venv): v1 through the serving path's own ``LightGbmCorrector.correct`` for one station and 7
days (98 rows) and 98 rows x 7 leads, and a 150-tree and a 400-tree LightGBM classifier on 98 rows (C4). ``--mode
research`` (research venv, torch and TabPFN): the five-seed network (C5) on CPU and TabPFN v2 on CPU with a 10,000-row
context (C6), 98 rows. Each time is the median of repeated calls after a warm-up, on an otherwise idle machine, in
seconds. The joint sampling and the TWL solver (common to every candidate of the quantile family and to the
classifiers' warnings) are not part of these figures.
"""

# mypy: disable-error-code="import-not-found,misc"
# (the research mode imports torch and tabpfn, which only the research venv has)
import argparse
import json
import statistics
import time
from collections.abc import Callable
from pathlib import Path
from typing import Final

REPEATS: Final = 7


def _median(fn: Callable[[], object], repeats: int = REPEATS) -> float:
    fn()
    times = []
    for _ in range(repeats):
        started = time.perf_counter()
        fn()
        times.append(time.perf_counter() - started)
    return statistics.median(times)


def repo() -> dict[str, float]:
    """The repo-venv timings."""
    import lightgbm as lgb
    import numpy as np
    import polars as pl

    from stellar_blaze.adapters.compute.lgbm_corrector import LightGbmCorrector
    from stellar_blaze.ml.serving_path import _forecast_frame, _observed_frame, load_released_model
    from training.experiments.common import REPO_ROOT, load_pairs

    model = load_released_model(REPO_ROOT / "backend" / "models", "corrector-20261114-d327987-6edafa")
    corrector = LightGbmCorrector.load(model)
    gold = load_pairs(summers=[2026]).filter(pl.col("station") == "OMAA")
    ifs = gold.filter(pl.col("model") == "ecmwf_ifs025")
    gfs = (
        gold.filter(pl.col("model") == "ecmwf_aifs025_single")
        if False
        else gold.filter(pl.col("model") == "gfs_seamless")
    )
    window = ifs.filter(pl.col("valid_time").dt.date().is_between(pl.date(2026, 7, 10), pl.date(2026, 7, 16)))
    one_lead = window.filter(pl.col("lead_days") == 1)
    history = _observed_frame(ifs.filter(pl.col("lead_days") == 1))
    out: dict[str, float] = {}
    for label, frame in (("v1_correct_98_rows", one_lead), ("v1_correct_686_rows", window)):
        out[label] = _median(
            lambda f=frame: corrector.correct(
                ifs=_forecast_frame(f),
                gfs=_forecast_frame(gfs.filter(pl.col("valid_time").is_in(f["valid_time"].implode()))),
                history=history,
                history_ifs=None,
            ),
            repeats=3,
        )
    rng = np.random.default_rng(0)
    x = rng.normal(size=(20_000, 45))
    y = (x[:, 0] + rng.normal(size=20_000) > 0).astype(float)
    test = rng.normal(size=(98, 45))
    for trees, leaves in ((150, 7), (400, 15)):
        params = {"objective": "binary", "num_leaves": leaves, "verbosity": -1, "num_threads": 8}
        booster = lgb.train(params, lgb.Dataset(x, label=y), num_boost_round=trees)
        out[f"lightgbm_classifier_{trees}x{leaves}_98_rows"] = _median(lambda b=booster: b.predict(test))
    return out


def research(*, large: bool) -> dict[str, float]:
    """The research-venv timings (CPU)."""
    import numpy as np
    import torch

    from training.experiments.nn_train import QuantileNet

    torch.set_num_threads(8)
    out: dict[str, float] = {}
    nets = [QuantileNet(52, 8).eval() for _ in range(5)]
    x, s = torch.randn(98, 52), torch.zeros(98, dtype=torch.long)

    def nn_forward() -> None:
        with torch.no_grad():
            for net in nets:
                net(x, s)

    out["qnet_5_seeds_cpu_98_rows"] = _median(nn_forward)
    from tabpfn import TabPFNClassifier
    from tabpfn.constants import ModelVersion

    rng = np.random.default_rng(0)
    xt = rng.normal(size=(98, 45))
    # context of 1,000 rows (what the package allows on CPU by default): median of three calls
    x1 = rng.normal(size=(1_000, 45))
    y1 = (x1[:, 0] + rng.normal(size=1_000) > 0).astype(int)
    small = TabPFNClassifier.create_default_for_version(ModelVersion.V2, device="cpu")
    small.fit(x1, y1)
    out["tabpfn_v2_cpu_predict_98_rows_context_1000"] = _median(lambda: small.predict_proba(xt), repeats=3)
    if (
        large
    ):  # 10,000 rows (the context used in the bake-off): ONE call, the package's CPU guard overridden by the caller
        xc = rng.normal(size=(10_000, 45))
        yc = (xc[:, 0] + rng.normal(size=10_000) > 0).astype(int)
        big = TabPFNClassifier.create_default_for_version(ModelVersion.V2, device="cpu")
        big.fit(xc, yc)
        started = time.perf_counter()
        big.predict_proba(xt)
        out["tabpfn_v2_cpu_predict_98_rows_context_10000_single_call"] = time.perf_counter() - started
    return out


def main() -> None:
    """Time the chosen mode and write the result next to the other dev3 files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["repo", "research"], required=True)
    parser.add_argument("--large", action="store_true", help="also time TabPFN with the 10,000-row context (slow)")
    args = parser.parse_args()
    result = repo() if args.mode == "repo" else research(large=args.large)
    out = Path(__file__).resolve().parents[3] / "artifacts" / "eval" / "dev3" / f"latency_{args.mode}.json"
    out.write_text(
        json.dumps(
            {"seconds": result, "repeats": REPEATS, "cpu": "AMD Ryzen 9 5900HX, 8 cores"}, indent=1, sort_keys=True
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )


if __name__ == "__main__":
    main()
