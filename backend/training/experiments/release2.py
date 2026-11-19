"""The release rule on every round-2 candidate, exactly as in round 1 (plan section 8, OMAA safeguard included).

``python -m training.experiments.release2 <tag>`` reads ``frontier_<tag>``, ``calibration_<tag>`` and ``crps_<tag>`` and
writes ``release_round2.json``: per candidate the four clauses with their numbers, whether it qualifies, and (for the
statement of what a candidate buys) its POD difference at matched false-alarm hours against C0W, C0S and C0N at lead 1.
Clause (d) (CPU latency and licence) is read from ``latency_samples.json`` and ``latency_repo.json``; a candidate whose
latency was not measured is never reported as qualified.
"""

import argparse
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any, Final

from training.experiments.common import ALL_SUMMERS, provenance, write_json
from training.experiments.release import POOLED, Candidate, evaluate, load
from training.experiments.report import OUT

__all__ = ["CANDIDATES", "main"]

CANDIDATES: Final[tuple[Candidate, ...]] = (
    Candidate("C3 (round 1, for context)", "C3", "C3", "C3"),
    Candidate("C8", "C8", "C8", "C8"),
    Candidate("C8@500", "C8@500", "C8@500", "C8@500"),
    Candidate("C3@500", "C3@500", "C3@500", "C3"),
    Candidate("C3+S1", "C3+S1", "C3+S1", "C3"),
    Candidate("C8+S1", "C8+S1", "C8+S1", "C8"),
    Candidate("C9a", "C9a_raw", "C9a", "C3"),
    Candidate("C9b", "C9b_raw", "C9b", "C8"),
)
_USES_MORNING: Final = frozenset({"C8", "C8@500", "C8+S1", "C9b"})
_REFERENCES: Final = ("C0", "C0W", "C0S", "C0N", "C3")


def _latency_text(name: str, base: dict[str, float], samples: dict[str, float]) -> str:
    n500 = name.endswith("@500")
    c98 = base.get("v1_correct_98_rows")
    c686 = base.get("v1_correct_686_rows")
    text = (
        f"v1 `correct` on CPU, 50 samples: {c98:.3f} s (98 rows), {c686:.3f} s (686 rows); "
        "planner ceiling 3 s (ADR 0011)"
    )
    if n500 and samples:
        text += (
            f"; 500 samples (`correct` with n_joint_samples=500): "
            f"{samples['v1_correct_98_rows_n500']:.3f} s (98 rows), "
            f"{samples['v1_correct_686_rows_n500']:.3f} s (686 rows); TWL solve of 500 samples: "
            f"{samples['twl_solve_98_rows_n500']:.3f} s (98 rows), "
            f"{samples['twl_solve_686_rows_n500']:.3f} s (686 rows)"
        )
    return text


def _against_references(frontier: dict[str, Any], method: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for scope in ("ALL8", "OMAA"):
        entry = frontier[f"{scope}|lead1|{POOLED}"]["diff"]
        per_scope: dict[str, Any] = {}
        for ref in _REFERENCES:
            if ref == method or ref not in entry or method not in entry[ref]:
                continue
            d = entry[ref][method]
            per_scope[ref] = {
                stat: {"point": d[stat], "ci": [d[f"{stat}_lo"], d[f"{stat}_hi"]]}
                for stat in ("d_pod_bal", "d_pod_prot", "fa_rel80", "fa_rel90")
            }
        out[scope] = per_scope
    return out


def evaluate_two_summers(tag: str, method: str, *, reference: str = "C1") -> dict[str, Any]:
    """The rule for a candidate that exists on the folds 2025 and 2026 only (C10): "2 of 3" is read as "both of 2".

    Stricter, not looser (Amendment 3): the point estimate must be above zero in both summers at both budgets, the
    pooled-over-the-two-summers interval entirely above zero, the pooled OMAA point at least zero; ECE below the
    reference's in both summers; no CRPS regression above the noise floor against the reference.
    """
    frontier, calibration, crps = load(tag)
    pooled = "2025+2026"
    detail: dict[str, Any] = {}
    a_ok = True
    for stat in ("d_pod_bal", "d_pod_prot"):
        per = {s: float(frontier[f"ALL8|lead1|{s}"]["point"][f"{method}:{stat}"]) for s in (2025, 2026)}
        lo, hi = frontier[f"ALL8|lead1|{pooled}"]["ci"][f"{method}:{stat}"]
        omaa = float(frontier[f"OMAA|lead1|{pooled}"]["point"][f"{method}:{stat}"])
        ok = all(v > 0 for v in per.values()) and lo > 0 and omaa >= 0
        a_ok &= ok
        detail[stat] = {"per_summer_all8": per, "pooled_all8_ci": [lo, hi], "pooled_omaa_point": omaa, "holds": ok}
    b_detail = {}
    b_ok = True
    for s in (2025, 2026):
        res = calibration[f"ALL8|lead1|{s}"]["methods"]
        mine, ref = float(res[method]["ece"]), float(res[reference]["ece"])
        b_detail[str(s)] = {"ece": mine, "ece_ref": ref, "lower": mine < ref}
        b_ok &= mine < ref
    worst = max(
        float(crps[f"ALL8|lead{lead}|{s}|{t}"][method].get("minus_ref", 0.0))
        for lead in (1, 2, 3)
        for s in (2025, 2026)
        for t in ("t", "td")
    )
    c_ok = worst <= 0.1
    return {
        "a": a_ok,
        "a_detail": detail,
        "b": b_ok,
        "b_detail": b_detail,
        "c": c_ok,
        "c_detail": {"worst_minus_ref": worst, "noise_floor": 0.1},
        "two_folds_only": True,
        "qualifies": False,
        "note": (
            "two folds (AIFS has no 2024 forecasts, ADR 0020); clause (d) not established (the AIFS feed is a new "
            "serving input); read as a direction, not as a release candidate"
        ),
    }


def main() -> None:
    """Evaluate every candidate and write ``release_round2.json``."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag", nargs="?", default="round2")
    args = parser.parse_args()
    frontier, _, _ = load(args.tag)
    base = json.loads((OUT / "latency_repo.json").read_text(encoding="utf-8"))["seconds"]
    samples_path = Path(OUT / "latency_samples.json")
    samples = json.loads(samples_path.read_text(encoding="utf-8"))["seconds"] if samples_path.exists() else {}
    ledger = json.loads((OUT / "candidates_tried.json").read_text(encoding="utf-8"))
    n_tried = sum(1 for e in ledger if e["counted_in_N"])
    results: dict[str, Any] = {}
    for candidate in CANDIDATES:
        if f"{candidate.rank}:auc" not in frontier[f"ALL8|lead1|{POOLED}"]["point"]:
            results[candidate.name] = {"run": False, "note": "not in this run's result files"}
            continue
        verdict = evaluate(
            candidate,
            args.tag,
            latency=_latency_text(candidate.name, base, samples),
            licence=(
                "LightGBM (MIT), scikit-learn (BSD-3-Clause), polars (MIT): commercial use permitted; no new dependency"
            ),
        )
        entry = asdict(verdict)
        entry["qualifies"] = verdict.qualifies
        entry["uses_the_mornings_observations"] = (
            candidate.name.removesuffix(" (round 1, for context)") in _USES_MORNING
        )
        entry["against_references_lead1_pooled"] = _against_references(frontier, candidate.rank)
        results[candidate.name] = entry
    results["C0+S1"] = {
        "qualifies": False,
        "note": (
            "a ranking rule without a probability: clause (b) is not evaluable, so it cannot qualify (plan amendment 3)"
        ),
        "against_references_lead1_pooled": _against_references(frontier, "C0+S1"),
    }
    if (OUT / "frontier_r2_c10.1.json").exists():
        results["C10"] = evaluate_two_summers("r2_c10", "C10")
    document = {
        "provenance": provenance(extra={"tag": args.tag, "n_tried": n_tried, "summers": list(ALL_SUMMERS)}),
        "label": f"development, leave-one-summer-out; not pre-registered; {n_tried} candidates tried",
        "candidates": results,
    }
    write_json(OUT / "release_round2.json", document)


if __name__ == "__main__":
    main()
