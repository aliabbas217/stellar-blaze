"""Post hoc, descriptive: does the gain survive without Fujairah? Per airport and per summer, against C0 and C0W.

Requested by the controller after the round-2 verdict (not a candidate, not counted in N, no gate changed). In round 1
the pooled gain turned out to be one airport's (Fujairah). For C9b (its ranking, ``C9b_raw``), C8 and the no-ML
reference C0N, at lead 1 and on the same rows (``base_ok`` and a finite score from all five methods), the module writes
the frontier statistics, each against C0 and against C0W (the budgets stay C0's: balanced = C0's false-alarm hours at
margin 7, protective = where C0 reaches POD 0.90; the POD difference against C0W is read at those same budgets):

* every airport alone, for each held-out summer and the three summers pooled;
* the eight airports, the seven airports without Fujairah (OMFJ) and OMAA alone, for each summer and pooled, with paired
  7-day block-bootstrap intervals (2,000 replicates, seed 20261119) and the false-alarm-hour reduction at POD 0.80 and
  0.90 against both references.
"""

from concurrent.futures import ProcessPoolExecutor
from typing import Final

import polars as pl

from training.experiments.analysis import FrontierSpec, analyse
from training.experiments.common import ALL_SUMMERS, STATIONS_ORDER, log, provenance
from training.experiments.foldrun import load_context
from training.experiments.report import OUT, SCOPES
from training.experiments.resultio import write_split
from training.experiments.round2 import round2_frame

__all__ = ["METHODS", "REFERENCES", "STEM", "main"]

METHODS: Final[tuple[str, ...]] = ("C0", "C0W", "C0N", "C8", "C9b_raw")
REFERENCES: Final[tuple[str, ...]] = ("C0", "C0W")
STEM: Final = "frontier_posthoc_airports"
SUMMER_SETS: Final = (*((s,) for s in ALL_SUMMERS), ALL_SUMMERS)


def _job(args: tuple[str, pl.DataFrame, FrontierSpec]) -> tuple[str, dict[str, object]]:
    key, frame, spec = args
    return key, analyse(frame, list(METHODS), spec, references=REFERENCES, rel_refs=REFERENCES)


def main() -> None:
    """Write ``frontier_posthoc_airports``."""
    ctx = load_context()
    frame, _ = round2_frame(ctx, models=("C8",), smoothed=(), blends=(("C9b", "C8"),))
    slim = frame.select("station", "summer", "lead_days", "day", "w", "danger", "base_ok", *[f"s_{m}" for m in METHODS])
    jobs: list[tuple[str, pl.DataFrame, FrontierSpec]] = []
    for summers in SUMMER_SETS:
        label = "+".join(str(s) for s in summers)
        for station in STATIONS_ORDER:
            jobs.append((f"ST:{station}|lead1|{label}", slim, FrontierSpec(summers, (station,), 1)))
        for scope in ("ALL8", "NO_OMFJ", "OMAA"):
            jobs.append((f"{scope}|lead1|{label}", slim, FrontierSpec(summers, SCOPES[scope], 1)))
    results: dict[str, object] = {}
    with ProcessPoolExecutor(max_workers=12) as pool:
        for done, (key, result) in enumerate(pool.map(_job, jobs), start=1):
            results[key] = result
            log(f"post hoc: {key} done ({done}/{len(jobs)})")
    write_split(
        OUT / STEM,
        provenance(
            extra={
                "methods": list(METHODS),
                "references": list(REFERENCES),
                "post_hoc": True,
                "note": "descriptive addendum requested by the controller; not a candidate; not counted in N",
            }
        ),
        results,
    )


if __name__ == "__main__":
    main()
