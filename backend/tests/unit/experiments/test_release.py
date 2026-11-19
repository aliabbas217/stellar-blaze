"""The release rule of the plan (section 8) evaluated from synthetic result files."""

import json
from pathlib import Path

import pytest
from training.experiments import release
from training.experiments.release import Candidate, evaluate

pytestmark = pytest.mark.unit

SUMMERS = ("2024", "2025", "2026")
POOLED = "2024+2025+2026"


def _frontier(m: str, *, per_summer: float, pooled_lo: float, omaa: float) -> dict[str, object]:
    def entry(value: float, lo: float) -> dict[str, object]:
        point = {f"{m}:d_pod_bal": value, f"{m}:d_pod_prot": value}
        ci = {f"{m}:d_pod_bal": [lo, value + 0.01], f"{m}:d_pod_prot": [lo, value + 0.01]}
        return {"point": point, "ci": ci}

    out: dict[str, object] = {f"ALL8|lead1|{s}": entry(per_summer, 0.0) for s in SUMMERS}
    out[f"ALL8|lead1|{POOLED}"] = entry(per_summer, pooled_lo)
    out[f"OMAA|lead1|{POOLED}"] = entry(omaa, 0.0)
    return out


def _write(tmp_path: Path, *, m: str, ece: float, crps_diff: float, **frontier_kwargs: float) -> None:
    (tmp_path / "frontier_t.json").write_text(
        json.dumps({"provenance": {}, "results": _frontier(m, **frontier_kwargs)}),
        encoding="utf-8",
    )
    cal = {f"ALL8|lead1|{s}": {"methods": {m: {"ece": ece}, "C1": {"ece": 0.05}}} for s in SUMMERS}
    (tmp_path / "calibration_t.json").write_text(json.dumps({"provenance": {}, "results": cal}), encoding="utf-8")
    crps = {
        f"ALL8|lead{lead}|{s}|{t}": {m: {"minus_ref": crps_diff}}
        for lead in (1, 2, 3)
        for s in SUMMERS
        for t in ("t", "td")
    }
    (tmp_path / "crps_t.json").write_text(json.dumps({"provenance": {}, "results": crps}), encoding="utf-8")


def test_a_candidate_that_clears_every_measurable_clause_qualifies_once_clause_d_is_given(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(release, "OUT", tmp_path)
    _write(tmp_path, m="X", ece=0.03, crps_diff=0.01, per_summer=0.02, pooled_lo=0.005, omaa=0.01)
    candidate = Candidate("X", "X", "X", "X")
    assert not evaluate(candidate, "t").qualifies  # clause (d) not established
    verdict = evaluate(candidate, "t", latency="0.1 s", licence="Apache-2.0")
    assert verdict.a
    assert verdict.b
    assert verdict.c
    assert verdict.qualifies


def test_the_omaa_safeguard_alone_blocks_a_candidate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(release, "OUT", tmp_path)
    _write(tmp_path, m="X", ece=0.03, crps_diff=0.0, per_summer=0.02, pooled_lo=0.005, omaa=-0.01)
    verdict = evaluate(Candidate("X", "X", "X", "X"), "t", latency="x", licence="y")
    assert not verdict.a
    assert verdict.b
    assert not verdict.qualifies


def test_a_pooled_interval_that_reaches_zero_fails_clause_a(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(release, "OUT", tmp_path)
    _write(tmp_path, m="X", ece=0.03, crps_diff=0.0, per_summer=0.02, pooled_lo=-0.001, omaa=0.01)
    assert not evaluate(Candidate("X", "X", "X", "X"), "t").a


def test_an_ece_above_c1s_in_any_summer_fails_clause_b(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(release, "OUT", tmp_path)
    _write(tmp_path, m="X", ece=0.06, crps_diff=0.0, per_summer=0.02, pooled_lo=0.005, omaa=0.01)
    assert not evaluate(Candidate("X", "X", "X", "X"), "t").b


def test_a_crps_regression_above_the_noise_floor_fails_clause_c(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(release, "OUT", tmp_path)
    _write(tmp_path, m="X", ece=0.03, crps_diff=0.11, per_summer=0.02, pooled_lo=0.005, omaa=0.01)
    assert evaluate(Candidate("X", "X", "X", "X"), "t").c is False
    assert evaluate(Candidate("X", "X", "X", None), "t").c is None  # a classifier has no forecast of its own
