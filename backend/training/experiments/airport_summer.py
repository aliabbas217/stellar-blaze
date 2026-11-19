"""Per airport and per summer: how the models stand against the raw forecast at each airport in each held-out summer.

A descriptive table for the bake-off (lead 1; the same frontier statistics and paired block bootstrap as the main
report, one airport at a time). It exists because the pooled answer, the OMAA answer and the per-airport answer
differ, and because the OMAA losses sit in the 2026 fold. Methods: the raw forecast (C0), the refit (C1), C3, C5 and
C6.
"""

import argparse
from typing import Final

from training.experiments.analysis import FrontierSpec, analyse
from training.experiments.common import ALL_SUMMERS, STATIONS_ORDER, log, provenance
from training.experiments.foldrun import FOLDS, load_context
from training.experiments.report import OUT, assemble
from training.experiments.resultio import write_split

__all__ = ["main"]

METHODS: Final = ("C0", "C1", "C3_k3-7-14", "C5", "C6")


def main() -> None:
    """Write ``frontier_airports_<tag>.json``."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag", nargs="?", default="final")
    args = parser.parse_args()
    ctx = load_context()
    frame, _ = assemble(ctx, dict.fromkeys(METHODS[1:], FOLDS), list(METHODS[1:]))
    results: dict[str, object] = {}
    for station in STATIONS_ORDER:
        for summers in (*((s,) for s in ALL_SUMMERS), ALL_SUMMERS):
            key = f"ST:{station}|lead1|{'+'.join(str(s) for s in summers)}"
            results[key] = analyse(
                frame,
                list(METHODS),
                FrontierSpec(summers=summers, stations=(station,), lead=1),
                references=("C0",),
            )
        log(f"airport x summer: {station} done")
    write_split(
        OUT / f"frontier_airports_{args.tag}",
        provenance(extra={"methods": list(METHODS), "tag": args.tag}),
        results,
    )


if __name__ == "__main__":
    main()
