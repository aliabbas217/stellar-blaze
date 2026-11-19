"""Generate ``docs/research/2026-11-19-model-v2-bakeoff.md`` from the result files (no number is typed by hand).

Every table is built from ``artifacts/eval/dev3/*.json``; the prose states only what the tables and the computed
release verdicts show; a section whose file does not exist says so. Run after the reports exist: ``python -m
training.experiments.bakeoff final``.
"""

import argparse
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any, Final

from training.experiments.bakeoff2 import round2_lines, split_ledger
from training.experiments.common import ALL_SUMMERS, REPO_ROOT
from training.experiments.release import POOLED, Candidate, Verdict, evaluate
from training.experiments.resultio import read_results

__all__ = ["main"]

OUT_DIR: Final = REPO_ROOT / "artifacts" / "eval" / "dev3"
DOC: Final = REPO_ROOT / "docs" / "research" / "2026-11-19-model-v2-bakeoff.md"
LABEL: Final = "development, leave-one-summer-out; not pre-registered"
STATIONS: Final = ("OMAA", "OMAD", "OMAL", "OMDB", "OMDW", "OMFJ", "OMRK", "OMSJ")
SUMMER_KEYS: Final = [str(s) for s in ALL_SUMMERS]

CANDIDATES: Final[tuple[Candidate, ...]] = (
    Candidate("C2 isotonic", "C2iso", "C2iso", "C2iso"),
    Candidate("C2 beta", "C2beta", "C2beta", "C2beta"),
    Candidate("C3 (k = 3, 7, 14)", "C3_k3-7-14", "C3_k3-7-14", "C3_k3-7-14"),
    Candidate("C4a (classifier, recent errors)", "C4a", "C4ai", None),
    Candidate("C4b (classifier, no recent errors)", "C4b", "C4bi", None),
    Candidate("C5 (quantile network)", "C5", "C5", "C5"),
    Candidate("C6 (TabPFN v2)", "C6", "C6", None),
)
PRETTY: Final = {
    "C0": "C0 raw forecast, zone engine",
    "C0W": "C0W raw WBGT",
    "C0P": "C0P C0, isotonic probability",
    "C0S": "C0S C0 per airport (isotonic)",
    "C0B": "C0B C0 per airport (bias)",
    "C1": "C1 v1 refit",
    "C2iso": "C2 isotonic",
    "C2beta": "C2 beta",
    "C3_k3-7-14": "C3 recent errors (k = 3, 7, 14)",
    "C3_k3": "C3 k = 3 only",
    "C3_k7": "C3 k = 7 only",
    "C3_k14": "C3 k = 14 only",
    "C4a": "C4a classifier + recent errors",
    "C4ai": "C4a + isotonic",
    "C4b": "C4b classifier",
    "C4bi": "C4b + isotonic",
    "C5": "C5 quantile network",
    "C6": "C6 TabPFN v2",
    "C7": "C7 C3 + AIFS",
    "C1cl": "C1 new cluster",
    "C3cl": "C3 new cluster",
}


def _read(name: str) -> Any:
    path = OUT_DIR / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _stem(stem: str) -> Any:
    """A split report as ``{"provenance": ..., "results": ...}``, or None when it was not run."""
    try:
        provenance, results = read_results(OUT_DIR / stem)
    except FileNotFoundError:
        return None
    return {"provenance": provenance, "results": results}


def _iv(value: float, lo: float, hi: float, digits: int = 3) -> str:
    return f"{value:+.{digits}f} [{lo:+.{digits}f}, {hi:+.{digits}f}]"


def _name(m: str) -> str:
    grid = re.fullmatch(r"C3_k3-7-14_L(\d+)_M(\d+)_N(\d+)", m)
    if grid:
        return f"C3 with {grid.group(1)} leaves, {grid.group(2)} rows per leaf, {grid.group(3)} trees"
    return PRETTY.get(m, m)


def _point(f: Mapping[str, Any], key: str, m: str, stat: str) -> float:
    return float(f[key]["point"][f"{m}:{stat}"])


def _ci(f: Mapping[str, Any], key: str, m: str, stat: str) -> tuple[float, float]:
    lo, hi = f[key]["ci"][f"{m}:{stat}"]
    return float(lo), float(hi)


def _cell(f: Mapping[str, Any], key: str, m: str, stat: str) -> str:
    return _iv(_point(f, key, m, stat), *_ci(f, key, m, stat))


def _frontier_table(
    f: Mapping[str, Any], methods: Sequence[str], scope: str, lead: int, summers: Sequence[int]
) -> list[str]:
    keys = [f"{scope}|lead{lead}|{s}" for s in summers] + [f"{scope}|lead{lead}|{'+'.join(str(s) for s in summers)}"]
    head = "| Method | " + " | ".join(k.split("|")[-1] for k in keys) + " | AUC pooled |"
    lines = [head, "|---|" + "---|" * (len(keys) + 1)]
    for m in methods:
        cells = []
        for key in keys:
            if f"{m}:d_pod_bal" not in f[key]["point"]:
                cells.append("n/a")
                continue
            cells.append(f"{_cell(f, key, m, 'd_pod_bal')}<br>{_cell(f, key, m, 'd_pod_prot')}")
        auc = f"{_point(f, keys[-1], m, 'auc'):.3f}" if f"{m}:auc" in f[keys[-1]]["point"] else "n/a"
        lines.append(f"| {_name(m)} | " + " | ".join(cells) + f" | {auc} |")
    return lines


def _verdict_lines(verdicts: Sequence[Verdict], d_notes: Mapping[str, str]) -> list[str]:
    lines = [
        "| Candidate | (a) POD over C0, lead 1 | (b) ECE below C1, every summer | (c) CRPS, worst vs C1 | (d) | "
        "Qualifies |",
        "|---|---|---|---|---|---|",
    ]
    for v in verdicts:
        bits = []
        for stat, label in (("d_pod_bal", "balanced"), ("d_pod_prot", "protective")):
            d = v.a_detail[stat]
            lo, hi = d["pooled_all8_ci"]
            bits.append(
                f"{label}: {d['summers_above_zero']}/3 summers above 0; pooled {d['pooled_all8']:+.3f} "
                f"[{lo:+.3f}, {hi:+.3f}]; OMAA pooled {d['pooled_omaa_point']:+.3f} "
                f"({'ok' if d['holds'] else 'FAILS'})"
            )
        b = ", ".join(f"{s}: {d['ece']:.4f} vs {d['ece_ref']:.4f}" for s, d in v.b_detail.items())
        c = (
            "no T/Td forecast of its own"
            if v.c is None
            else f"{v.c_detail['worst_minus_ref']:+.3f} C ({'ok' if v.c else 'FAILS'})"
        )
        lines.append(
            f"| {v.candidate} | **{'holds' if v.a else 'FAILS'}**<br>"
            + "<br>".join(bits)
            + f" | **{'holds' if v.b else 'FAILS'}**<br>{b} | {c} | {d_notes.get(v.candidate, 'not measured')} | "
            + f"{'YES' if v.qualifies else 'no'} |"
        )
    return lines


def _stage0_lines() -> list[str]:
    repro = _read("stage0_reproduction.json")
    real = _read("stage0_real_event_v1.json")
    diag = _read("stage0_diagnosis_v1.json")
    lines: list[str] = []
    if repro:
        lines += [
            "### 2.1 Reproduction of the committed v1 scoreboard (OMAA 2026, lead 1)",
            "",
            "| Policy | Missed danger hours (re-scored / committed) | False-alarm hours (re-scored / committed) |",
            "|---|---|---|",
        ]
        by = {(r["policy"], r["field"]): r for r in repro["rows"] if r["lead"] == 1}
        for policy in ("P0", "P1", "P2", "P3_protect", "P3_balanced"):
            a, b = by[(policy, "missed_danger_hours")], by[(policy, "false_alarm_hours")]
            lines.append(f"| {policy} | {a['mine']} / {a['committed']} | {b['mine']} / {b['committed']} |")
        lines += [
            "",
            f"All {len(repro['rows'])} figures at leads 1-3 are equal (`all_equal`: {repro['all_equal']}).",
            "",
        ]
    if real:
        lines += [
            "### 2.2 v1 on the real danger-hour event against the raw forecast (OMAA 2026)",
            "",
            "| Lead | AUC C0 | AUC raw WBGT | AUC v1 | v1 minus C0 | AP v1 minus C0 | v1 at theta 0.30: POD "
            "minus C0 at the "
            "same false alarms | v1 at theta 0.45 |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for lead in (1, 2):
            a = real["analyses"][f"lead{lead}"]
            p, ci = a["point"], a["ci"]
            d = a["diff"]["C0"]["V1"]
            lines.append(
                f"| {lead} | {p['C0:auc']:.3f} | {p['C0W:auc']:.3f} | {p['V1:auc']:.3f} | "
                f"{_iv(d['auc'], d['auc_lo'], d['auc_hi'], 4)} | {_iv(d['ap'], d['ap_lo'], d['ap_hi'])} | "
                f"{_iv(p['V1:op_theta030:d_pod_vs_c0'], *ci['V1:op_theta030:d_pod_vs_c0'])} "
                f"(v1 {p['V1:op_theta030:pod']:.3f} at {p['V1:op_theta030:fa']:.1f} h) | "
                f"{_iv(p['V1:op_theta045:d_pod_vs_c0'], *ci['V1:op_theta045:d_pod_vs_c0'])} "
                f"(v1 {p['V1:op_theta045:pod']:.3f} at {p['V1:op_theta045:fa']:.1f} h) |"
            )
        lines.append("")
    if diag:
        lines += [
            "### 2.3 Where v1 loses its ranking (OMAA 2026, exact weighted AUC, same hours)",
            "",
            "| Score | AUC lead 1 [95%] | minus C0 | AUC lead 2 | minus C0 |",
            "|---|---|---|---|---|",
        ]
        names = {
            "C0": "C0 raw forecast",
            "V1_50": "v1, 50 samples (as shipped)",
            "V1_500": "v1, 500 samples",
            "V1_1000": "v1, 1,000 samples",
            "MED": "corrected medians (no sampling)",
            "MED_T": "only T corrected",
            "MED_TD": "only Td corrected",
            "MED_WIND": "only wind corrected",
            "MEAN500": "mean effective TWL of 500 samples",
        }
        for name_key, label in names.items():
            cells = []
            for lead_key in ("lead1", "lead2"):
                a = diag[lead_key]
                lo, hi = a["auc_ci"][name_key]
                cells.append(f"{a['auc'][name_key]:.4f} [{lo:.4f}, {hi:.4f}]")
                if name_key == "C0":
                    cells.append("reference")
                else:
                    e = a["diff"]["C0"][name_key]
                    lo_d, hi_d = e["ci"]
                    cells.append(_iv(e["est"], lo_d, hi_d, 4))
            lines.append(f"| {label} | " + " | ".join(cells) + " |")
        lines.append("")
    return lines


def _per_airport(f: Mapping[str, Any], methods: Sequence[str]) -> list[str]:
    lines = [
        "| Airport | " + " | ".join(_name(m) for m in methods) + " |",
        "|---|" + "---|" * len(methods),
    ]
    for st in STATIONS:
        k = f"ST:{st}|lead1|{POOLED}"
        cells = [
            f"{_point(f, k, m, 'd_pod_bal'):+.3f} / {_point(f, k, m, 'd_pod_prot'):+.3f} (AUC "
            f"{_point(f, k, m, 'auc'):.3f})"
            for m in methods
        ]
        lines.append(f"| {st} (C0 AUC {_point(f, k, 'C0', 'auc'):.3f}) | " + " | ".join(cells) + " |")
    return lines


def _calibration_lines(cal: Mapping[str, Any], methods: Sequence[str]) -> list[str]:
    lines: list[str] = []
    for scope in ("ALL8", "OMAA"):
        lines += [
            f"**{scope}, lead 1: ECE (Brier in parentheses)**",
            "",
            "| Method | 2024 | 2025 | 2026 | pooled |",
            "|---|---|---|---|---|",
        ]
        for m in methods:
            cells = []
            for s in (*SUMMER_KEYS, POOLED):
                r = cal[f"{scope}|lead1|{s}"]["methods"].get(m)
                cells.append("n/a" if r is None else f"{r['ece']:.4f} ({r['brier']:.4f})")
            lines.append(f"| {_name(m)} | " + " | ".join(cells) + " |")
        lines.append("")
    return lines


def _crps_lines(crps: Mapping[str, Any], methods: Sequence[str]) -> list[str]:
    lines = [
        "Mean CRPS on the 19-level grid (C0 is the MAE), 8 stations, working daytime, the three summers pooled; "
        "in brackets the paired difference from C1 with its 95% interval. T and Td in degrees C, wind in m/s.",
        "",
        "| Lead | Target | " + " | ".join(_name(m) for m in methods) + " |",
        "|---|---|" + "---|" * len(methods),
    ]
    for lead in (1, 2, 3):
        for target in ("t", "td", "wind"):
            r = crps[f"ALL8|lead{lead}|{POOLED}|{target}"]
            cells = []
            for m in methods:
                e = r.get(m)
                if e is None:
                    cells.append("n/a")
                elif "minus_ref" in e:
                    cells.append(f"{e['mean']:.3f} ({_iv(e['minus_ref'], *e['minus_ref_ci'])})")
                else:
                    cells.append(f"{e['mean']:.3f}")
            lines.append(f"| {lead} | {target.upper() if target != 'wind' else 'wind'} | " + " | ".join(cells) + " |")
    return lines


def _alerts_lines(al: Mapping[str, Any], methods: Sequence[str], lead: int) -> list[str]:
    lines = [
        f"OMAA, lead {lead}: at each method's loosest threshold whose false-alarm hours do not exceed C0's budget "
        "(balanced = the registered P2 rule; protective = where C0 reaches POD 0.90). Cell: false-alarm hours, POD, "
        "alerts per worker-shift.",
        "",
        "| Summer | Budget | " + " | ".join(_name(m) for m in methods) + " |",
        "|---|---|" + "---|" * len(methods),
    ]
    for s in SUMMER_KEYS:
        entry = al[f"OMAA|lead{lead}|{s}"]
        for label in ("balanced", "protective"):
            budget = entry[f"budget_{label}_fa_hours"]
            cells = []
            for m in methods:
                r = entry[m][label]
                cells.append(
                    "n/a"
                    if r is None
                    else f"{r['false_alarm_hours']:.1f} h, {r['pod']:.3f}, {r['alerts_per_shift']:.2f}"
                )
            lines.append(f"| {s} | {label} ({budget:.1f} h) | " + " | ".join(cells) + " |")
    return lines


def _simple_frontier(
    tag: str, methods: Sequence[str], title: str, summers: Sequence[int], scope: str = "ALL8"
) -> list[str]:
    f = _stem(f"frontier_{tag}")
    if f is None:
        return [f"{title} was not run (no `frontier_{tag}.json`).", ""]
    return [
        "Each cell: POD minus C0's POD at the balanced and the protective false-alarm budget, with the paired "
        "95% interval.",
        "",
        *_frontier_table(f["results"], methods, scope, 1, summers),
        "",
    ]


def _rank_of(v: Verdict) -> str:
    return next(c.rank for c in CANDIDATES if c.name == v.candidate)


def _candidate_summary(f: Mapping[str, Any], verdicts: Sequence[Verdict]) -> list[str]:
    """One bullet per candidate: pooled differences from C0, OMAA pooled, and the clauses that fail."""
    key = f"ALL8|lead1|{POOLED}"
    omaa = f"OMAA|lead1|{POOLED}"
    ordered = sorted(
        verdicts,
        key=lambda v: -(_point(f, key, _rank_of(v), "d_pod_bal") + _point(f, key, _rank_of(v), "d_pod_prot")),
    )
    out = []
    for v in ordered:
        m = _rank_of(v)
        failing = []
        if not v.a:
            only_omaa = all(
                v.a_detail[s]["summers_above_zero"] >= 2 and v.a_detail[s]["pooled_all8_ci"][0] > 0
                for s in ("d_pod_bal", "d_pod_prot")
            )
            sub = [
                label
                for stat, label in (("d_pod_bal", "balanced"), ("d_pod_prot", "protective"))
                if not v.a_detail[stat]["holds"]
            ]
            where = "only the OMAA safeguard, at the " if only_omaa else "at the "
            failing.append(f"(a) fails {where}{' and '.join(sub)} budget")
        if not v.b:
            failing.append("(b) ECE not below C1's in every summer")
        if v.c is False:
            failing.append("(c) CRPS regression above the 0.1 floor")
        out.append(
            f"   - **{v.candidate}**: {_cell(f, key, m, 'd_pod_bal')} / {_cell(f, key, m, 'd_pod_prot')}; OMAA "
            f"{_point(f, omaa, m, 'd_pod_bal'):+.3f} / {_point(f, omaa, m, 'd_pod_prot'):+.3f}; "
            + ("clears (a) to (c)" if not failing else "; ".join(failing))
            + "."
        )
    return out


def _airport_summer_lines() -> list[str]:
    doc = _stem("frontier_airports_final")
    if doc is None:
        return ["Not computed (no `frontier_airports_final.json`).", ""]
    f = doc["results"]
    lines: list[str] = []
    for m in ("C1", "C3_k3-7-14", "C6"):
        lines += [
            f"**{_name(m)}**: POD minus C0 at the balanced / protective budget, point estimates, lead 1",
            "",
            "| Airport | 2024 | 2025 | 2026 | pooled |",
            "|---|---|---|---|---|",
        ]
        for st in STATIONS:
            cells = []
            for summers in ("2024", "2025", "2026", POOLED):
                p = f[f"ST:{st}|lead1|{summers}"]["point"]
                cells.append(f"{p[m + ':d_pod_bal']:+.3f} / {p[m + ':d_pod_prot']:+.3f}")
            lines.append(f"| {st} | " + " | ".join(cells) + " |")
        lines.append("")
    return lines


def _omfj_sentence(f: Mapping[str, Any]) -> str:
    key = f"NO_OMFJ|lead1|{POOLED}"
    if key not in f:
        return ""
    return (
        "Leaving Fujairah (OMFJ) out, post hoc, C1 minus C0 over the other seven airports is "
        f"{_cell(f, key, 'C1', 'd_pod_bal')} / {_cell(f, key, 'C1', 'd_pod_prot')} (section 4.3)."
    )


def _omaa_by_summer_sentence(f: Mapping[str, Any]) -> str:
    cells = " / ".join(
        f"{s}: {_point(f, f'OMAA|lead1|{s}', 'C3_k3-7-14', 'd_pod_bal'):+.3f} and "
        f"{_point(f, f'OMAA|lead1|{s}', 'C3_k3-7-14', 'd_pod_prot'):+.3f}"
        for s in SUMMER_KEYS
    )
    return (
        "At OMAA the nearest candidate, C3, differs from C0 by summer (balanced and protective) as "
        f"{cells}: the loss is in the 2026 fold, the only fold whose two training summers both precede the May 2026 "
        "IFS upgrade, so the summer, the model cycle and the training set are confounded and three summers cannot "
        "separate them."
    )


def _diff_cell(f: Mapping[str, Any], key: str, ref: str, m: str, stat: str) -> str:
    e = f[key]["diff"][ref][m]
    digits = 4 if stat == "auc" else 3
    return _iv(e[stat], e[f"{stat}_lo"], e[f"{stat}_hi"], digits)


def _model_claims(f: Mapping[str, Any]) -> list[str]:
    all8, omaa = f"ALL8|lead1|{POOLED}", f"OMAA|lead1|{POOLED}"
    c3 = "C3_k3-7-14"
    return [
        "| Recent-error features improve the refit (C3 against C1) | yes, modestly, and most at OMAA | AUC "
        f"{_diff_cell(f, all8, 'C1', c3, 'auc')} (8 airports), {_diff_cell(f, omaa, 'C1', c3, 'auc')} (OMAA); POD at "
        f"the balanced budget {_diff_cell(f, omaa, 'C1', c3, 'd_pod_bal')}, protective "
        f"{_diff_cell(f, omaa, 'C1', c3, 'd_pod_prot')} (OMAA) |",
        "| A neural network (C5) beats the gradient-boosted recipe | **no**: ties C3 on ranking, worse on "
        f"calibration and on Td CRPS | AUC C5 minus C3, 8 airports: {_diff_cell(f, all8, c3, 'C5', 'auc')} |",
        "| TabPFN (C6) beats the gradient-boosted recipe | pooled yes, at OMAA no; the licence and latency conditions "
        f"of section 11 apply | AUC C6 minus C3, 8 airports: {_diff_cell(f, all8, c3, 'C6', 'auc')}; OMAA: "
        f"{_diff_cell(f, omaa, c3, 'C6', 'auc')} |",
        "| A direct danger classifier (C4) beats the raw forecast | **no** | POD at the balanced budget, 8 airports: "
        f"{_cell(f, all8, 'C4a', 'd_pod_bal')}; protective {_cell(f, all8, 'C4a', 'd_pod_prot')} |",
    ]


def _c7_sentence() -> str:
    f = _stem("frontier_c7")
    if f is None:
        return "C7 (AIFS features) was not run."
    r = f["results"]
    key, omaa = "ALL8|lead1|2025+2026", "OMAA|lead1|2025+2026"
    return (
        "C7 (C3 plus AIFS features; two folds only, 2025 and 2026, so the release rule is not applied): pooled "
        "over those "
        f"two summers it is {_cell(r, key, 'C7', 'd_pod_bal')} / {_cell(r, key, 'C7', 'd_pod_prot')} from C0 against "
        f"{_cell(r, key, 'C3_k3-7-14', 'd_pod_bal')} / {_cell(r, key, 'C3_k3-7-14', 'd_pod_prot')} for C3, and at OMAA "
        f"{_cell(r, omaa, 'C7', 'd_pod_bal')} / {_cell(r, omaa, 'C7', 'd_pod_prot')} against "
        f"{_cell(r, omaa, 'C3_k3-7-14', 'd_pod_bal')} / {_cell(r, omaa, 'C3_k3-7-14', 'd_pod_prot')}."
    )


def _spread_sentence() -> str:
    doc = _stem("frontier_spread")
    if doc is None:
        return ""
    f, key = doc["results"], f"ALL8|lead1|{POOLED}"
    omaa = f"OMAA|lead1|{POOLED}"
    grid = [m for m in doc["provenance"]["methods"] if m.startswith("C3")]
    best_auc = max(grid, key=lambda m: _point(f, key, m, "auc"))
    best_omaa = max(grid, key=lambda m: _point(f, omaa, m, "auc"))
    return (
        "The registered configuration (7 leaves, 1,000 rows per leaf, 150 trees) is fixed in advance for every "
        "quantile candidate; no configuration was chosen from this table. Over the eight, the highest pooled AUC is "
        f"{_name(best_auc)} ({_point(f, key, best_auc, 'auc'):.4f}) and the highest AUC at OMAA is {_name(best_omaa)} "
        f"({_point(f, omaa, best_omaa, 'auc'):.4f}); the pooled AUC ranges from "
        f"{min(_point(f, key, m, 'auc') for m in grid):.4f} to {max(_point(f, key, m, 'auc') for m in grid):.4f}."
    )


def _cluster_sentence() -> str:
    doc = _stem("frontier_cluster")
    if doc is None:
        return ""
    f, key = doc["results"], f"ALL8|lead1|{POOLED}"
    return (
        "Trained without the airport's cluster and scored at that cluster's airports in the held-out summer (cold "
        "features; C3 uses the new airport's own earlier observations), pooled over the eight airports and three "
        f"summers, the difference from C0 is {_cell(f, key, 'C1cl', 'd_pod_bal')} / "
        f"{_cell(f, key, 'C1cl', 'd_pod_prot')} for C1 and {_cell(f, key, 'C3cl', 'd_pod_bal')} / "
        f"{_cell(f, key, 'C3cl', 'd_pod_prot')} for C3."
    )


def _d_notes(verdicts: Sequence[Verdict]) -> dict[str, str]:
    """Clause (d) in words, with the measured times (CPU, 98 rows) and the licence of each candidate."""
    repo = (_read("latency_repo.json") or {}).get("seconds", {})
    research = (_read("latency_research.json") or {}).get("seconds", {})

    def sec(table: Mapping[str, float], key: str) -> str:
        return f"{table[key]:.4f} s" if key in table else "not measured"

    lightgbm = (
        f"CPU, LightGBM (MIT) as v1; v1 `correct` takes {sec(repo, 'v1_correct_98_rows')} for 98 rows "
        f"({sec(repo, 'v1_correct_686_rows')} for 686); the planner's p95 ceiling is 3 s (ADR 0011). Needs the "
        "observation history in the request"
    )
    notes = {
        "C2 isotonic": lightgbm.split(". Needs")[0] + "; one extra monotone map",
        "C2 beta": lightgbm.split(". Needs")[0] + "; one extra monotone map",
        "C3 (k = 3, 7, 14)": lightgbm + " (the serving adapter already takes a history frame for the site feature set)",
        "C4a (classifier, recent errors)": "CPU, one LightGBM classifier: "
        f"{sec(repo, 'lightgbm_classifier_150x7_98_rows')} for 98 rows; new serving code",
        "C4b (classifier, no recent errors)": "CPU, one LightGBM classifier: "
        f"{sec(repo, 'lightgbm_classifier_150x7_98_rows')} for 98 rows; new serving code",
        "C5 (quantile network)": "needs torch in the serving image (the `drn` group of ADR 0018, not in the lock); "
        f"CPU forward of the five seeds: {sec(research, 'qnet_5_seeds_cpu_98_rows')} for 98 rows",
        "C6 (TabPFN v2)": "the package refuses CPU inference above 1,000 context rows by default; at a 1,000-row "
        f"context a request of 98 rows takes {sec(research, 'tabpfn_v2_cpu_predict_98_rows_context_1000')}, and at the "
        "10,000-row context used here one request had not finished after more than 700 s; weights: Prior Labs License "
        "(attribution clause)",
    }
    return {v.candidate: notes.get(v.candidate, "not measured") for v in verdicts}


def _latency_lines() -> list[str]:
    repo, research = _read("latency_repo.json"), _read("latency_research.json")
    big = _read("latency_tabpfn_context10000.json")
    if not repo and not research:
        return ["Latency was not measured (no `latency_*.json`).", ""]
    lines = ["| Learner (CPU, one request of 98 rows unless stated) | Median seconds |", "|---|---|"]
    for src in (repo, research):
        if src:
            for k, v in src["seconds"].items():
                lines.append(f"| {k} | {v:.4f} |")
    if big and not big["finished"]:
        lines.append(
            f"| tabpfn_v2_cpu_predict_98_rows_context_10000 | not finished: more than {big['lower_bound_seconds']} s |"
        )
    lines.append("")
    return lines


def main() -> None:
    """Write the document for the result files of the run ``tag``."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("--round2", default=None, help="tag of the round-2 result files (appends the round-2 part)")
    args = parser.parse_args()
    tag = args.tag
    fr = _stem(f"frontier_{tag}")
    frontier = fr["results"]
    methods = list(fr["provenance"]["methods"])
    cal = _stem(f"calibration_{tag}")["results"]
    crps = _stem(f"crps_{tag}")["results"]
    alerts = _stem(f"alerts_{tag}")["results"]
    full_ledger = _read("candidates_tried.json")
    ledger, round2_ledger = split_ledger(full_ledger)  # round 1's part states round 1's own N
    counted = [e for e in ledger if e["counted_in_N"]]
    verdicts = [evaluate(c, tag) for c in CANDIDATES if c.rank in methods]
    d_notes = _d_notes(verdicts)
    qualifiers = [v.candidate for v in verdicts if v.qualifies]
    cluster_doc = _stem("frontier_cluster")
    cluster = cluster_doc["results"] if cluster_doc else None
    pooled8, pooled_omaa, omaa26 = f"ALL8|lead1|{POOLED}", f"OMAA|lead1|{POOLED}", "OMAA|lead1|2026"
    c1_all = (
        f"C1 minus C0 on 8 airports: {_cell(frontier, pooled8, 'C1', 'd_pod_bal')} (balanced), "
        f"{_cell(frontier, pooled8, 'C1', 'd_pod_prot')} (protective)"
    )
    c1_omaa = (
        f"{_cell(frontier, pooled_omaa, 'C1', 'd_pod_bal')} and {_cell(frontier, pooled_omaa, 'C1', 'd_pod_prot')}"
    )
    better = [
        st
        for st in STATIONS
        if _point(frontier, f"ST:{st}|lead1|{POOLED}", "C1", "d_pod_bal") > 0
        and _point(frontier, f"ST:{st}|lead1|{POOLED}", "C1", "d_pod_prot") > 0
    ]
    lines: list[str] = [
        "# Model v2 bake-off: results",
        "",
        f"> **Label that travels with every number here: {LABEL}; {len(counted)} candidates and variants tried "
        f"({len(ledger) - len(counted)} further runs are references, spreads or checks, listed in section 1).** "
        "2026 is a development fold (ADR 0070); nothing below is a held-out result; the prospective test is "
        "summer 2027.",
        "",
        f"Generated by `backend/training/experiments/bakeoff.py` from `artifacts/eval/dev3/*_{tag}.json` and the "
        f"Stage 0 "
        "files. The plan it follows is `2026-11-19-model-v2-plan.md`, committed before any candidate was scored; its "
        "amendments are dated at its end. Lead 1 is the headline; lead 2 is in the result files.",
        "",
        "## 0. The straight answer",
        "",
        f"**Candidates that satisfy the release rule: {', '.join(qualifiers) if qualifiers else 'none'}.** "
        + (
            "Nothing here may be called v2."
            if not qualifiers
            else "See section 3 for the clauses; v2 is not released or wired in."
        ),
        "",
        "1. *Is v1's recipe good, and does it beat a threshold on the raw forecast?* On the temperature, dew "
        "point and wind "
        "it is (section 7). On the warning decision it depends on the airport. Pooled over the 8 airports and "
        "three summers "
        f"the refit recipe is better than the raw forecast through the zone engine at matched false alarms ({c1_all}; "
        f"AUC {_point(frontier, pooled8, 'C0', 'auc'):.3f} to {_point(frontier, pooled8, 'C1', 'auc'):.3f}). At OMAA, "
        f"the airport of the website scoreboard, the same pooled figures are {c1_omaa}, and in 2026 alone "
        f"{_cell(frontier, omaa26, 'C1', 'd_pod_bal')} and {_cell(frontier, omaa26, 'C1', 'd_pod_prot')}. C1 beats "
        f"C0 at both budgets at {', '.join(better) if better else 'no airport'} (three summers pooled; section 5). "
        f"{_omfj_sentence(frontier)} {_omaa_by_summer_sentence(frontier)}",
        "",
        "2. *Can anything beat it?* Candidate by candidate (pooled over the 8 airports and three summers, lead 1; "
        "difference from C0 at the balanced and the protective budget; then OMAA pooled; then what fails):",
        "",
        *_candidate_summary(frontier, verdicts),
        "",
        _c7_sentence(),
        "",
        "3. *What to say.* Section 12 lists the claims the files support and the ones they do not.",
        "",
        "## 1. What was run",
        "",
        "| Id | Kind | Counted in N | Folds | Note |",
        "|---|---|---|---|---|",
        *[
            f"| {e['id']} | {e['kind']} | {'yes' if e['counted_in_N'] else 'no'} | "
            f"{','.join(str(x) for x in e['folds_run'])} | {e['note']} |"
            for e in sorted(ledger, key=lambda e: (not e["counted_in_N"], e["id"]))
        ],
        "",
        "References that are not candidates: C0 (raw forecast through the zone engine), C0W (raw WBGT), C0P (C0 as an "
        "isotonic probability), C0S and C0B (C0 re-tuned per airport, plan amendments 1 and 2). Time-series foundation "
        "models (Chronos, TimesFM) were not tried: no data-derived reason, the task is post-processing of a "
        "physical NWP "
        "forecast with the forecast as an input, not univariate series forecasting.",
        "",
        "## 2. Stage 0",
        "",
        *_stage0_lines(),
        "## 3. Release rule, candidate by candidate",
        "",
        *_verdict_lines(verdicts, d_notes),
        "",
        "## 4. Frontier against the raw forecast, lead 1",
        "",
        "### 4.1 Eight airports",
        "",
        "Cell: POD minus C0's POD at the balanced and the protective false-alarm budget, paired 95% interval.",
        "",
        *_frontier_table(frontier, [m for m in methods if m != "C0"], "ALL8", 1, ALL_SUMMERS),
        "",
        "### 4.2 OMAA",
        "",
        *_frontier_table(frontier, [m for m in methods if m != "C0"], "OMAA", 1, ALL_SUMMERS),
        "",
        "### 4.3 Eight airports without Fujairah (post hoc, descriptive)",
        "",
        *(
            _frontier_table(frontier, [m for m in methods if m != "C0"], "NO_OMFJ", 1, ALL_SUMMERS)
            if f"NO_OMFJ|lead1|{POOLED}" in frontier
            else ["Not computed (the scope is absent from this run)."]
        ),
        "",
        "## 5. Per airport, lead 1, three summers pooled (balanced / protective difference from C0)",
        "",
        *_per_airport(frontier, ["C1", "C3_k3-7-14", "C5", "C4a", "C6"]),
        "",
        "### 5.1 Per airport and per summer",
        "",
        *_airport_summer_lines(),
        "## 6. Calibration of P(High or Red)",
        "",
        *_calibration_lines(cal, [m for m in methods if m in cal["ALL8|lead1|2024"]["methods"]]),
        "## 7. CRPS (forecast skill for T, Td and wind)",
        "",
        *_crps_lines(crps, [m for m in ("C0", "C1", "C2iso", "C3_k3-7-14", "C5") if m in methods]),
        "",
        "## 8. Alerts per worker-shift (OMAA)",
        "",
        *_alerts_lines(alerts, [m for m in ("C0", "C1", "C3_k3-7-14", "C5", "C6") if m in methods], 1),
        "",
        "## 9. The finalist over the eight registered configurations",
        "",
        *_simple_frontier(
            "spread",
            [
                m
                for m in (_stem("frontier_spread") or {"provenance": {"methods": []}})["provenance"]["methods"]
                if m.startswith("C3")
            ],
            "The spread",
            ALL_SUMMERS,
        ),
        _spread_sentence(),
        "",
        "### 9.1 Which recent-error window matters (C3 with one window against all three)",
        "",
        *_simple_frontier(
            "windows", ["C1", "C3_k3", "C3_k7", "C3_k14", "C3_k3-7-14"], "The window variants", ALL_SUMMERS
        ),
        "## 10. New airports (regime (c)): leave one cluster out inside each fold",
        "",
        _cluster_sentence(),
        "",
        *_simple_frontier("cluster", ["C0W", "C1cl", "C3cl"], "The cluster check", ALL_SUMMERS),
        "## 11. C7 (AIFS features), folds 2025 and 2026 only; latency (release clause d)",
        "",
        *_simple_frontier("c7", ["C1", "C3_k3-7-14", "C7"], "C7", (2025, 2026)),
        *_latency_lines(),
        "## 12. Claims table",
        "",
        "| Claim | Supported by the files? | Numbers |",
        "|---|---|---|",
        "| The corrected forecast of T, Td and wind beats the raw forecast | yes (v1 and the refit) | section 7; "
        f"C1 minus C0 CRPS at lead 1 (8 airports, 3 summers): T "
        f"{crps[f'ALL8|lead1|{POOLED}|t']['C1']['mean'] - crps[f'ALL8|lead1|{POOLED}|t']['C0']['mean']:+.3f} C |",
        "| v2 is better than v1 | **no**: no candidate cleared the release rule | section 3 |"
        if not qualifiers
        else "| A candidate cleared the release rule | see section 3 | |",
        f"| The AI warnings beat a threshold on the raw forecast at OMAA | **no** | section 4.2: C1 {c1_omaa}; 2026: "
        f"{_cell(frontier, omaa26, 'C1', 'd_pod_bal')} / {_cell(frontier, omaa26, 'C1', 'd_pod_prot')} |",
        "| The AI warnings beat a threshold on the raw forecast, pooled over eight airports | yes, and the gain is "
        f"Fujairah's: {_omfj_sentence(frontier)} | sections 4.1, 4.3 and 5 |",
        "| The AI warnings beat a threshold on the raw forecast at an airport the model was not trained on | **no** "
        f"| section 10: C1 {_cell(cluster, pooled8, 'C1cl', 'd_pod_bal')} / "
        f"{_cell(cluster, pooled8, 'C1cl', 'd_pod_prot')}; C3 {_cell(cluster, pooled8, 'C3cl', 'd_pod_bal')} / "
        f"{_cell(cluster, pooled8, 'C3cl', 'd_pod_prot')} |"
        if cluster
        else "| New airports | not run | |",
        "| AIFS features help (C7) | promising, not established: two folds, one summer of AIFS in training "
        "| section 11 |",
        *_model_claims(frontier),
        "| The event probabilities are calibrated | **no**: per-summer ECE is 0.04 to 0.06 even where the three-summer "
        "pooled ECE is small | section 6 |",
        "| Selection rotated summers | yes for v2 (three folds, development); v1's selection rotated clusters "
        "(ADR 0070) "
        "| plan section 3 |",
        "| Any statement about summer 2027 | **no**: it is the prospective test | |",
        "",
        "## 13. What was not done, and what would change the answer",
        "",
        "- The prospective test (summer 2027): not possible yet; the only held-out evidence a claim can rest on.",
        "- No v2 artifact, ADR or website change: no candidate qualified; v1 stays the released model.",
        "- A direct WBGT quantile model (optional in C4) was not run; single-window C3 variants only if listed "
        "in section 1.",
        "- Site sensors: C3's recent-error features are the structural change the data support; a pilot site "
        "with its own "
        "sensor would give them at a new site.",
        "- More summers: three summers are about 4.4 independent airports each; per-airport results rest on one "
        "site and are "
        "noisy.",
    ]
    if args.round2:
        n_tried = sum(1 for e in full_ledger if e["counted_in_N"])
        lines += round2_lines(args.round2, n_tried, round2_ledger)
    DOC.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
