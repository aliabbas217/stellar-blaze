"""Write the frontier, calibration and CRPS result files for a set of cached candidates.

``python -m training.experiments.stage1_report <tag> C1 C3_k3-7-14 ...`` reads the per-row caches of the named models
(all three folds) and writes ``artifacts/eval/dev3/{frontier,calibration,crps}_<tag>.json``. Names listed after
``--no-crps`` have no quantile grid (classifiers) and are left out of the CRPS file.
"""

import argparse

from training.experiments.common import ALL_SUMMERS
from training.experiments.foldrun import FOLDS, load_context
from training.experiments.report import run_all

__all__ = ["main"]


def main() -> None:
    """Parse the names and run the three reports."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("names", nargs="+")
    parser.add_argument("--no-crps", nargs="*", default=[])
    parser.add_argument("--summers", default="2024,2025,2026", help="held-out summers the models were run on")
    parser.add_argument("--reference", default="C1", help="the model ECE, Brier and CRPS are compared with")
    parser.add_argument("--extra-ref", nargs="*", default=[], help="more models to take frontier differences against")
    args = parser.parse_args()
    ctx = load_context()
    summers = tuple(int(s) for s in args.summers.split(","))
    specs = tuple(f for f in FOLDS if f.held_out in summers)
    names = dict.fromkeys([*args.names, *args.no_crps], specs)
    sets = (*((s,) for s in summers), summers)
    run_all(
        ctx,
        names,
        args.tag,
        crps_names=args.names,
        summer_sets=sets,
        references=("C0", args.reference, *args.extra_ref),
        reference=args.reference,
        per_station=len(summers) == len(ALL_SUMMERS),
    )


if __name__ == "__main__":
    main()
