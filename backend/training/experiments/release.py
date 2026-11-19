"""Evaluate the release rule of the plan (section 8) from the result files, candidate by candidate.

Every verdict is computed from ``frontier_<tag>.json``, ``calibration_<tag>.json`` and ``crps_<tag>.json``. Clause (d)
(CPU latency and licence) cannot be computed from them: it is filled in by hand through the ``latency`` and
``licence`` arguments, so a candidate without them is never reported as qualified.

A candidate maps to the method that carries its ranking (read by the frontier) and the method that carries its
probabilities (read by ECE); they differ only for a classifier followed by an isotonic map.
"""

from dataclasses import dataclass
from typing import Any, Final

from training.experiments.common import ALL_SUMMERS
from training.experiments.report import OUT
from training.experiments.resultio import read_results

__all__ = ["POOLED", "Candidate", "Verdict", "evaluate", "load"]

NOISE_FLOOR: Final = 0.1
POOLED: Final = "+".join(str(s) for s in ALL_SUMMERS)


@dataclass(frozen=True)
class Candidate:
    """A candidate's methods in the result files: ``rank`` (frontier), ``prob`` (ECE) and ``crps`` (CRPS, or None)."""

    name: str
    rank: str
    prob: str
    crps: str | None


@dataclass(frozen=True)
class Verdict:
    """The four clauses of the release rule for one candidate, each with the numbers behind it."""

    candidate: str
    a: bool
    a_detail: dict[str, Any]
    b: bool
    b_detail: dict[str, Any]
    c: bool | None
    c_detail: dict[str, Any]
    d: bool | None
    d_detail: dict[str, Any]

    @property
    def qualifies(self) -> bool:
        """All four clauses hold (a classifier has no clause (c): ``None`` does not block)."""
        return self.a and self.b and self.c is not False and self.d is True


def load(tag: str) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """The frontier, calibration and CRPS result dictionaries of one run."""
    return (
        read_results(OUT / f"frontier_{tag}")[1],
        read_results(OUT / f"calibration_{tag}")[1],
        read_results(OUT / f"crps_{tag}")[1],
    )


def _key(scope: str, lead: int, summers: str) -> str:
    return f"{scope}|lead{lead}|{summers}"


def evaluate(
    candidate: Candidate,
    tag: str,
    *,
    latency: str | None = None,
    licence: str | None = None,
    reference: str = "C1",
) -> Verdict:
    """The verdict of one candidate on the run ``tag`` (see the module docstring)."""
    frontier, calibration, crps = load(tag)
    m = candidate.rank
    # (a) POD at matched false-alarm hours over C0, lead 1, both budgets
    a_detail: dict[str, Any] = {}
    a_ok = True
    for stat in ("d_pod_bal", "d_pod_prot"):
        wins = 0
        per_summer: dict[str, float] = {}
        for s in ALL_SUMMERS:
            value = float(frontier[_key("ALL8", 1, str(s))]["point"][f"{m}:{stat}"])
            per_summer[str(s)] = value
            wins += value > 0.0
        pooled = frontier[_key("ALL8", 1, POOLED)]
        lo, hi = pooled["ci"][f"{m}:{stat}"]
        point_pooled = float(pooled["point"][f"{m}:{stat}"])
        omaa_pooled = float(frontier[_key("OMAA", 1, POOLED)]["point"][f"{m}:{stat}"])
        ok = wins >= 2 and lo > 0.0 and omaa_pooled >= 0.0
        a_ok &= ok
        a_detail[stat] = {
            "per_summer_all8": per_summer,
            "summers_above_zero": wins,
            "pooled_all8": point_pooled,
            "pooled_all8_ci": [lo, hi],
            "pooled_omaa_point": omaa_pooled,
            "holds": ok,
        }
    # (b) ECE below the reference's in all three summers (lead 1, ALL8)
    b_detail: dict[str, Any] = {}
    b_ok = True
    for s in ALL_SUMMERS:
        res = calibration[_key("ALL8", 1, str(s))]["methods"]
        mine, ref = float(res[candidate.prob]["ece"]), float(res[reference]["ece"])
        b_detail[str(s)] = {"ece": mine, "ece_ref": ref, "lower": mine < ref}
        b_ok &= mine < ref
    # (c) CRPS of T and Td at leads 1-3 not worse than the reference by more than the noise floor, every summer
    c_detail: dict[str, Any] = {}
    c_ok: bool | None
    if candidate.crps is None:
        c_ok, c_detail = (
            None,
            {"note": "no T/Td forecast of its own: the served T and Td forecasts are the reference's"},
        )
    else:
        worst = -1e9
        for lead in (1, 2, 3):
            for s in ALL_SUMMERS:
                for target in ("t", "td"):
                    entry = crps[f"ALL8|lead{lead}|{s}|{target}"][candidate.crps]
                    worst = max(worst, float(entry.get("minus_ref", 0.0)))
        c_detail = {"worst_minus_ref": worst, "noise_floor": NOISE_FLOOR}
        c_ok = worst <= NOISE_FLOOR
    d_ok: bool | None = True if latency is not None and licence is not None else None
    d_detail: dict[str, Any] = {"latency": latency, "licence": licence}
    return Verdict(candidate.name, a_ok, a_detail, b_ok, b_detail, c_ok, c_detail, d_ok, d_detail)
