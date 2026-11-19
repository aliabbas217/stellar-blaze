"""C5 runner (repo venv): export each fold, train the network in the research venv, finish the pipeline.

``python -m training.experiments.stage2_c5`` runs the three folds (cached); ``--check`` first verifies that the export
and import split reproduces C1 when LightGBM is the learner. The network trains in ``RESEARCH_DIR/.venv`` (torch,
CUDA) by ``nn_train``; its grids come back as an ``.npz``.
"""

import argparse
import subprocess
import sys
from pathlib import Path
from typing import Final

import numpy as np

from stellar_blaze.domain.forecast.features import Target
from training.experiments.common import REPO_ROOT, RESEARCH_DIR, log, provenance, write_json
from training.experiments.foldrun import CACHE, FOLDS, Context, FoldSpec, load_context, record_candidate
from training.experiments.report import OUT
from training.experiments.stage1 import recent_features
from training.experiments.variant_nn import check_with_lightgbm, export_fold, finish_fold, split_training

__all__ = ["main", "run_c5"]

NN_DIR: Final = RESEARCH_DIR / "nn"
RESEARCH_PYTHON: Final = RESEARCH_DIR / ".venv" / "Scripts" / "python.exe"
_TARGETS: Final = (Target.T, Target.TD, Target.WIND)


def _train(npz: Path, out: Path) -> None:
    env_root = REPO_ROOT / "backend"
    done = subprocess.run(  # noqa: S603 - fixed argv (the research venv's interpreter and our own module), no shell
        [str(RESEARCH_PYTHON), "-m", "training.experiments.nn_train", str(npz), str(out)],
        cwd=env_root,
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        raise RuntimeError(f"nn_train failed ({done.returncode}):\n{done.stdout[-2000:]}\n{done.stderr[-4000:]}")


def run_c5(ctx: Context) -> dict[str, object]:
    """Run C5 on the three folds; returns the training diagnostics of the networks."""
    NN_DIR.mkdir(parents=True, exist_ok=True)
    extra, columns = recent_features(ctx, (3, 7, 14))
    diagnostics: dict[str, object] = {}
    for spec in FOLDS:
        cached = CACHE / f"C5__{spec.held_out}__train{'-'.join(str(s) for s in spec.train)}.parquet"
        if cached.exists():
            log(f"C5: held-out {spec.held_out}: cached")
            continue
        split = split_training(ctx, spec, extra, columns)
        npz, grids = NN_DIR / f"fold{spec.held_out}.npz", NN_DIR / f"grids{spec.held_out}.npz"
        export_fold(split, str(npz))
        log(f"C5: held-out {spec.held_out}: training the networks (fit {split.fit.height}, cal {split.cal.height})")
        _train(npz, grids)
        loaded = np.load(grids)
        grids_cal = {t: np.asarray(loaded["cal"][:, i, :], dtype=np.float64) for i, t in enumerate(_TARGETS)}
        grids_test = {t: np.asarray(loaded["test"][:, i, :], dtype=np.float64) for i, t in enumerate(_TARGETS)}
        finish_fold("C5", spec, ctx, split, grids_cal, grids_test)
        diagnostics[str(spec.held_out)] = (grids.with_suffix(".npz.json")).read_text(encoding="utf-8")
        log(f"C5: held-out {spec.held_out}: done")
    record_candidate(
        "C5", "qnet-5seed", "candidate", "multi-output quantile network, station embedding, C3 features, 5 seeds"
    )
    return diagnostics


def main() -> None:
    """Optionally check the split, then run C5."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    ctx = load_context()
    if args.check:
        gap = check_with_lightgbm(ctx, FoldSpec(2026, (2024, 2025)))
        write_json(OUT / "stage2_split_check.json", {"provenance": provenance(), "max_abs_gap_vs_c1": gap})
        log(f"split check: max abs gap vs C1 = {gap}")
        if gap > 1e-9:
            sys.exit("the export/import split does not reproduce C1; stop")
        return
    diagnostics = run_c5(ctx)
    write_json(OUT / "stage2_c5_networks.json", {"provenance": provenance(), "networks": diagnostics})


if __name__ == "__main__":
    main()
