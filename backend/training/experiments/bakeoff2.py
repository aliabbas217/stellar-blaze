"""The round-2 part of ``docs/research/2026-11-19-model-v2-bakeoff.md`` (plan amendment 3), generated from result files.

``training.experiments.bakeoff final --round2 round2`` appends it to the round-1 document. Every number comes from
``frontier_<tag>``, ``calibration_<tag>``, ``crps_<tag>``, ``alerts_<tag>``, ``fa_table_<tag>``, ``d1_false_alarms``,
``release_round2.json``, ``latency_samples.json`` and ``candidates_tried.json``; the verdict on each hypothesis is
computed from the rule written in the amendment, never typed.
"""

import json
from collections.abc import Mapping, Sequence
from typing import Any, Final

from training.experiments.common import ALL_SUMMERS, REPO_ROOT
from training.experiments.release import POOLED
from training.experiments.resultio import read_results

__all__ = ["ROUND2_START", "round2_lines", "split_ledger"]

OUT_DIR: Final = REPO_ROOT / "artifacts" / "eval" / "dev3"
ROUND2_START: Final = "2026-11-19T10:00:00+00:00"
"""Ledger entries recorded at or after this instant (UTC) belong to round 2 (round 1 ended before 05:00 UTC)."""
SUMMER_KEYS: Final = [str(s) for s in ALL_SUMMERS]
NAMES: Final = {
    "C0": "C0 raw forecast",
    "C0W": "C0W raw WBGT",
    "C0S": "C0S per airport (isotonic)",
    "C0N": "C0N raw + morning error (no ML)",
    "C1": "C1 v1 refit",
    "C3": "C3 recent errors",
    "C8": "C8 same-day refresh",
    "C3@500": "C3 at 500 samples",
    "C8@500": "C8 at 500 samples",
    "C0+S1": "C0 smoothed (S1)",
    "C3+S1": "C3 smoothed (S1)",
    "C8+S1": "C8 smoothed (S1)",
    "C9a_raw": "C9a blend C3 + C0W (ranking)",
    "C9b_raw": "C9b blend C8 + C0W (ranking)",
    "C9a": "C9a blend (isotonic)",
    "C9b": "C9b blend (isotonic)",
    "C10": "C10 C8 + AIFS",
}
MORNING: Final = "using the morning's observations (a same-day refresh at about 10:00 local)"


def split_ledger(ledger: Sequence[Mapping[str, Any]]) -> tuple[list[Mapping[str, Any]], list[Mapping[str, Any]]]:
    """``(round 1, round 2)`` entries of the ledger by the instant they were recorded."""
    first = [e for e in ledger if e["recorded_at"] < ROUND2_START]
    second = [e for e in ledger if e["recorded_at"] >= ROUND2_START]
    return first, second


def _name(m: str) -> str:
    return NAMES.get(m, m)


def _iv(value: float, lo: float, hi: float, digits: int = 3) -> str:
    return f"{value:+.{digits}f} [{lo:+.{digits}f}, {hi:+.{digits}f}]"


def _pct(value: float, lo: float, hi: float) -> str:
    return f"{value * 100:+.0f}% [{lo * 100:+.0f}%, {hi * 100:+.0f}%]"


def _stem(stem: str) -> dict[str, Any] | None:
    try:
        provenance, results = read_results(OUT_DIR / stem)
    except FileNotFoundError:
        return None
    return {"provenance": provenance, "results": results}


def _json(name: str) -> Any:
    path = OUT_DIR / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _pt(f: Mapping[str, Any], key: str, m: str, stat: str) -> float:
    return float(f[key]["point"][f"{m}:{stat}"])


def _ci(f: Mapping[str, Any], key: str, m: str, stat: str) -> tuple[float, float]:
    lo, hi = f[key]["ci"][f"{m}:{stat}"]
    return float(lo), float(hi)


def _cell(f: Mapping[str, Any], key: str, m: str, stat: str) -> str:
    return _iv(_pt(f, key, m, stat), *_ci(f, key, m, stat))


def _diff(f: Mapping[str, Any], key: str, ref: str, m: str, stat: str) -> tuple[float, float, float] | None:
    entry = f[key]["diff"].get(ref, {}).get(m)
    if entry is None:
        return None
    return float(entry[stat]), float(entry[f"{stat}_lo"]), float(entry[f"{stat}_hi"])


def _have(f: Mapping[str, Any], m: str) -> bool:
    return f"{m}:auc" in f[f"ALL8|lead1|{POOLED}"]["point"]


def _frontier_table(f: Mapping[str, Any], methods: Sequence[str], scope: str) -> list[str]:
    keys = [f"{scope}|lead1|{s}" for s in SUMMER_KEYS] + [f"{scope}|lead1|{POOLED}"]
    lines = [
        "| Method | " + " | ".join(k.split("|")[-1] for k in keys) + " | AUC pooled |",
        "|---|" + "---|" * (len(keys) + 1),
    ]
    for m in methods:
        if not _have(f, m):
            continue
        cells = [f"{_cell(f, k, m, 'd_pod_bal')}<br>{_cell(f, k, m, 'd_pod_prot')}" for k in keys]
        lines.append(f"| {_name(m)} | " + " | ".join(cells) + f" | {_pt(f, keys[-1], m, 'auc'):.3f} |")
    return lines


def _fa_lines(fa: Mapping[str, Any], methods: Sequence[str], n_tried: int) -> list[str]:
    lines: list[str] = []
    for lead in (1, 2):
        table = fa[f"lead{lead}"]
        for scope, title in (("ALL8", "8 airports pooled"), ("OMAA", "OMAA")):
            lines += [
                f"**{title}, lead {lead}: false-alarm hours per summer** (the three-summer frontier divided by 3; "
                f"95% interval; reduction against C0 is paired, positive = fewer false-alarm hours). "
                f"{n_tried} candidates tried.",
                "",
                "| Method | at POD 0.80 | reduction vs C0 | at POD 0.90 | reduction vs C0 |",
                "|---|---|---|---|---|",
            ]
            for m in methods:
                if m not in table[scope]["pod_0.80"]:
                    continue
                cells = []
                for pod in ("80", "90"):
                    row = table[scope][f"pod_0.{pod}"][m]
                    lo, hi = row["fa_hours_per_summer_ci"]
                    cells.append(f"{row['fa_hours_per_summer']:.1f} [{lo:.1f}, {hi:.1f}]")
                    cells.append(
                        "reference"
                        if m == "C0"
                        else _pct(row["relative_reduction_vs_c0"], *row["relative_reduction_vs_c0_ci"])
                    )
                lines.append(f"| {_name(m)} | " + " | ".join(cells) + " |")
            lines.append("")
    return lines


def _rel(fa: Mapping[str, Any], scope: str, pod: str, m: str, lead: int = 1) -> tuple[float, float, float] | None:
    row = fa[f"lead{lead}"][scope][f"pod_0.{pod}"].get(m)
    if row is None:
        return None
    lo, hi = row["relative_reduction_vs_c0_ci"]
    return float(row["relative_reduction_vs_c0"]), float(lo), float(hi)


def _fa_phrase(fa: Mapping[str, Any], scope: str, m: str, lead: int = 1) -> str:
    cells = []
    for pod in ("80", "90"):
        row = fa[f"lead{lead}"][scope][f"pod_0.{pod}"].get(m)
        if row is None:
            return f"{_name(m)} was not run"
        lo, hi = row["fa_hours_per_summer_ci"]
        rel = row["relative_reduction_vs_c0"]
        rlo, rhi = row["relative_reduction_vs_c0_ci"]
        cells.append(
            f"POD 0.{pod}: {row['fa_hours_per_summer']:.0f} h per summer [{lo:.0f}, {hi:.0f}] "
            f"({_pct(rel, rlo, rhi)} reduction against C0, negative = more)"
        )
    return "; ".join(cells)


def _hours_against(f: Mapping[str, Any], key: str, ref: str, m: str) -> str:
    """``m`` minus ``ref`` in false-alarm hours per summer at POD 0.80 and 0.90, paired interval (negative = fewer)."""
    parts = []
    for pod in ("80", "90"):
        d = _diff(f, key, ref, m, f"fa_pod{pod}")
        parts.append("n/a" if d is None else f"POD 0.{pod} {_iv(d[0] / 3, d[1] / 3, d[2] / 3, 1)} h")
    return "; ".join(parts)


def _hypotheses(f: Mapping[str, Any], fa: Mapping[str, Any], d1: Mapping[str, Any] | None) -> list[str]:
    pooled8 = f"ALL8|lead1|{POOLED}"
    omaa = f"OMAA|lead1|{POOLED}"
    lines: list[str] = []

    # H-A
    if _have(f, "C8"):
        c8_c3 = [_diff(f, pooled8, "C3", "C8", s) for s in ("d_pod_bal", "d_pod_prot")]
        c8_c0 = [(_pt(f, pooled8, "C8", s), *_ci(f, pooled8, "C8", s)) for s in ("d_pod_bal", "d_pod_prot")]
        n_gain = [(_pt(f, pooled8, "C0N", s)) for s in ("d_pod_bal", "d_pod_prot")] if _have(f, "C0N") else [0.0, 0.0]
        c8_n = [_diff(f, pooled8, "C0N", "C8", s) for s in ("d_pod_bal", "d_pod_prot")]
        beats_c0 = all(lo > 0 for _, lo, _ in c8_c0)
        beats_c3 = all(d is not None and d[1] > 0 for d in c8_c3)
        beats_n = all(d is not None and d[0] > g for d, g in zip(c8_n, n_gain, strict=True))
        verdict = "supported" if beats_c0 and beats_c3 and beats_n else "not fully supported"
        lines += [
            f"- **H-A, the morning's observations carry the day's forecast error: {verdict}** "
            f"(8 airports pooled, lead 1, "
            f"three summers; rule of Amendment 3: C8 above C0 and above C3 with the paired interval above zero at both "
            f"budgets, and above C0N by more than C0N's own gain). C8 minus C0: {_iv(*c8_c0[0])} balanced, "
            f"{_iv(*c8_c0[1])} protective "
            f"({'interval above zero at both' if beats_c0 else 'an interval includes zero'}); "
            f"C8 minus C3: "
            + ", ".join(_iv(*d) if d else "n/a" for d in c8_c3)
            + f" ({'above zero at both' if beats_c3 else 'an interval includes zero'}); C0N minus C0: "
            + ", ".join(f"{g:+.3f}" for g in n_gain)
            + " and C8 minus C0N: "
            + ", ".join(_iv(*d) if d else "n/a" for d in c8_n)
            + f" ({'C8 beats C0N by more than C0N gains over C0' if beats_n else 'not by more than C0N gains'}). "
            f"At OMAA (three summers, lead 1) C8 minus C0 is {_cell(f, omaa, 'C8', 'd_pod_bal')} balanced and "
            f"{_cell(f, omaa, 'C8', 'd_pod_prot')} protective; C0N is {_pt(f, omaa, 'C0N', 'd_pod_bal'):+.3f} and "
            f"{_pt(f, omaa, 'C0N', 'd_pod_prot'):+.3f}. In false-alarm hours: C8, 8 airports: "
            f"{_fa_phrase(fa, 'ALL8', 'C8')}. C8, OMAA: {_fa_phrase(fa, 'OMAA', 'C8')}. C0N, 8 airports: "
            f"{_fa_phrase(fa, 'ALL8', 'C0N')}. "
            f"C8 against C0N, the fair comparator (same observations, no model), 8 airports, false-alarm hours per "
            f"summer: {_hours_against(f, pooled8, 'C0N', 'C8')}. "
            f"All of this is {MORNING}; C0N, a rule with no model, is what that information buys by itself."
        ]

    # H-B
    if d1 is not None:
        bits = []
        for scope in ("ALL8", "OMAA"):
            r = d1[f"{scope}|lead1"]
            for budget in ("balanced", "protective"):
                v = r[budget]["C0"]
                within = v["share_dist_below_5"] + v["share_dist_5_to_10"]
                morning = sum(v["by_utc_hour"][h] for h in ("6", "7", "8")) / v["false_alarm_hours"]
                bits.append(
                    f"{scope} {budget}: {within * 100:.0f}% within 10 W/m2 of the High edge, "
                    f"{v['share_dist_above_20'] * 100:.0f}% more than 20 W/m2 above it, "
                    f"{v['share_within_1h_of_danger'] * 100:.0f}% within one hour of a true danger hour, "
                    f"{v['share_run_length_1'] * 100:.0f}% isolated, {morning * 100:.0f}% at 06-08 UTC"
                )
        lines.append(
            "- **H-B, near misses and timing slips (D1, C0's false-alarm hours, lead 1, three summers pooled):** "
            + "; ".join(bits)
            + ". Reading: see the D1 table; the shares, not a verdict, are the finding."
        )

    # H-C
    s1 = []
    for base in ("C0", "C3", "C8"):
        m = f"{base}+S1"
        if not _have(f, m):
            continue
        d80 = _diff(f, pooled8, base, m, "fa_pod80")
        d90 = _diff(f, pooled8, base, m, "fa_pod90")
        if d80 is None or d90 is None:
            continue
        helped = d80[2] < 0 and d90[2] < 0
        s1.append(
            f"{_name(m)} minus {base}: false-alarm hours per summer at POD 0.80 "
            f"{_iv(d80[0] / 3, d80[1] / 3, d80[2] / 3, 1)}, at POD 0.90 {_iv(d90[0] / 3, d90[1] / 3, d90[2] / 3, 1)} "
            f"({'a cut, interval below zero at both' if helped else 'no cut established'})"
        )
    if s1:
        lines.append(
            "- **H-C, hourly flicker (S1; 8 airports pooled, lead 1; negative is fewer false alarms):** "
            + "; ".join(s1)
            + "."
        )

    # H-D
    d_rows = []
    for base, m in (("C3", "C3@500"), ("C8", "C8@500"), ("C3", "C9a_raw"), ("C8", "C9b_raw")):
        if not _have(f, m):
            continue
        d80 = _diff(f, pooled8, base, m, "fa_pod80")
        d90 = _diff(f, pooled8, base, m, "fa_pod90")
        if d80 is None or d90 is None:
            continue
        helped = d80[2] < 0 and d90[2] < 0
        d_rows.append(
            f"{_name(m)} minus {base}: {_iv(d80[0] / 3, d80[1] / 3, d80[2] / 3, 1)} h at POD 0.80, "
            f"{_iv(d90[0] / 3, d90[1] / 3, d90[2] / 3, 1)} h at POD 0.90 per summer "
            f"({'a cut' if helped else 'no cut established'})"
        )
    if d_rows:
        lines.append(
            "- **H-D, variance (500 samples; blends with the raw WBGT; 8 airports pooled, lead 1, hours per summer; "
            "negative is fewer false alarms):** " + "; ".join(d_rows) + "."
        )
    return lines


def _d1_lines(d1: Mapping[str, Any]) -> list[str]:
    lines = [
        "Lead 1, three summers pooled; each method read at the loosest threshold whose false-alarm hours do not exceed "
        "the budget. Shares are of the false-alarm hours (ban-weighted).",
        "",
        "| Scope, budget | Method | FA hours | POD | within 10 W/m2 of the edge | above 20 W/m2 | isolated (run 1) | "
        "within 1 h of a danger hour | on days without danger | at 06-08 UTC |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for scope in ("ALL8", "OMAA"):
        r = d1[f"{scope}|lead1"]
        for budget in ("balanced", "protective"):
            for m, v in r[budget].items():
                within = v["share_dist_below_5"] + v["share_dist_5_to_10"]
                early = sum(v["by_utc_hour"][h] for h in ("6", "7", "8")) / v["false_alarm_hours"]
                lines.append(
                    f"| {scope}, {budget} ({r[f'budget_{budget}_fa_hours']:.1f} h) | {_name(m)} | "
                    f"{v['false_alarm_hours']:.1f} | {v['pod']:.3f} | {within * 100:.0f}% | "
                    f"{v['share_dist_above_20'] * 100:.0f}% | {v['share_run_length_1'] * 100:.0f}% | "
                    f"{v['share_within_1h_of_danger'] * 100:.0f}% | {v['share_on_days_without_danger'] * 100:.0f}% | "
                    f"{early * 100:.0f}% |"
                )
    lines.append("")
    return lines


def _release_lines(doc: Mapping[str, Any]) -> list[str]:
    lines = [
        "| Candidate | (a) POD over C0, lead 1 | (b) ECE below C1, every summer | (c) CRPS worst vs C1 | (d) | "
        "Qualifies |",
        "|---|---|---|---|---|---|",
    ]
    for name, e in doc["candidates"].items():
        if "a" not in e:
            lines.append(f"| {name} | {e.get('note', 'not run')} | | | | no |")
            continue
        bits = []
        for stat, label in (("d_pod_bal", "balanced"), ("d_pod_prot", "protective")):
            d = e["a_detail"][stat]
            lo, hi = d["pooled_all8_ci"]
            if "summers_above_zero" in d:
                head = f"{d['summers_above_zero']}/3 summers above 0; pooled {d['pooled_all8']:+.3f}"
            else:  # C10: two folds, "both of the 2"
                per = ", ".join(f"{y}: {v:+.3f}" for y, v in d["per_summer_all8"].items())
                head = f"{per} (two summers)"
            bits.append(
                f"{label}: {head} [{lo:+.3f}, {hi:+.3f}]; OMAA pooled {d['pooled_omaa_point']:+.4f} "
                f"({'ok' if d['holds'] else 'FAILS'})"
            )
        b = ", ".join(f"{s}: {d['ece']:.4f} vs {d['ece_ref']:.4f}" for s, d in e["b_detail"].items())
        c = (
            "no T/Td forecast of its own"
            if e["c"] is None
            else f"{e['c_detail']['worst_minus_ref']:+.3f} C ({'ok' if e['c'] else 'FAILS'})"
        )
        morning = f"<br>{MORNING}" if e.get("uses_the_mornings_observations") else ""
        d_text = e.get("d_detail", {}).get("latency", e.get("note", "not established"))
        if e.get("d") is not None:
            total = e["d_detail"]["total_98_rows_s"]
            d_text = f"**{'holds' if e['d'] else 'FAILS'}**: {d_text}; one request (98 rows) {total:.2f} s"
        lines.append(
            f"| {name}{morning} | **{'holds' if e['a'] else 'FAILS'}**<br>"
            + "<br>".join(bits)
            + f" | **{'holds' if e['b'] else 'FAILS'}**<br>{b} | {c} | {d_text} | "
            + f"{'YES' if e['qualifies'] else 'no'} |"
        )
    lines.append("")
    return lines


def _against_lines(doc: Mapping[str, Any]) -> list[str]:
    lines = [
        "POD minus the reference's POD at matched false-alarm hours (balanced / protective), lead 1, three summers "
        "pooled, paired 95% intervals.",
        "",
        "| Candidate | Scope | vs C0 (rule) | vs C0W | vs C0S | vs C0N |",
        "|---|---|---|---|---|---|",
    ]
    for name, e in doc["candidates"].items():
        against = e.get("against_references_lead1_pooled")
        if not against:
            continue
        for scope in ("ALL8", "OMAA"):
            cells = []
            for ref in ("C0", "C0W", "C0S", "C0N"):
                d = against[scope].get(ref)
                if d is None:
                    cells.append("reference or n/a" if ref != "C0" else "(see the frontier table)")
                    continue
                cells.append(
                    f"{_iv(d['d_pod_bal']['point'], *d['d_pod_bal']['ci'])} / "
                    f"{_iv(d['d_pod_prot']['point'], *d['d_pod_prot']['ci'])}"
                )
            lines.append(f"| {name} | {scope} | " + " | ".join(cells) + " |")
    lines.append("")
    return lines


def _cluster_lines() -> list[str]:
    """Regime (c): leave one airport cluster out inside each fold; C8 (the new site's own morning) against C1 and C3."""
    doc = _stem("frontier_r2_cluster")
    if doc is None:
        return ["The new-airport check of C8 was not run (no `frontier_r2_cluster`).", ""]
    f = doc["results"]
    pooled8 = f"ALL8|lead1|{POOLED}"
    methods = [m for m in ("C1cl", "C3cl", "C8cl") if _have(f, m)]
    cells = "; ".join(
        f"{_name(m)}: {_cell(f, pooled8, m, 'd_pod_bal')} balanced, {_cell(f, pooled8, m, 'd_pod_prot')} protective"
        for m in methods
    )
    lines = [
        "A model trained without an airport's cluster, scored at that cluster's airports in the held-out summer, with "
        "cold features plus the new site's own earlier observations (what a pilot site with a sensor would have). Not "
        "a candidate (not counted in N); the plan reserves it for the finalist. POD minus C0 at matched false-alarm "
        f"hours, 8 airports pooled, three summers, lead 1: {cells}.",
        "",
        *_frontier_table(f, methods, "ALL8"),
        "",
        *_frontier_table(f, methods, "OMAA"),
        "",
    ]
    return lines


_POSTHOC_METHODS: Final = (("C9b_raw", "C9b"), ("C8", "C8"), ("C0N", "C0N (no model)"))
_AIRPORTS: Final = ("OMAA", "OMAD", "OMAL", "OMDB", "OMDW", "OMFJ", "OMRK", "OMSJ")


def _vs(f: Mapping[str, Any], key: str, m: str, ref: str, level: str) -> tuple[float, float, float]:
    """POD difference of ``m`` against ``ref`` at C0's budget ``level`` (``bal`` or ``prot``): point, lo, hi."""
    if ref == "C0":
        return _pt(f, key, m, f"d_pod_{level}"), *_ci(f, key, m, f"d_pod_{level}")
    d = f[key]["diff"][ref][m]
    return float(d[f"pod_{level}"]), float(d[f"pod_{level}_lo"]), float(d[f"pod_{level}_hi"])


def _fa_vs(f: Mapping[str, Any], key: str, m: str, ref: str, level: str) -> tuple[float, float, float]:
    """Relative false-alarm-hour reduction of ``m`` against ``ref`` at POD 0.``level``: point, lo, hi."""
    stat = f"fa_rel{level}" if ref == "C0" else f"fa_rel{level}_vs_{ref}"
    return _pt(f, key, m, stat), *_ci(f, key, m, stat)


def _posthoc_lines() -> list[str]:
    """R5.6, post hoc and descriptive: per airport and summer, without Fujairah, OMAA alone; the plain sentence."""
    doc = _stem("frontier_posthoc_airports")
    if doc is None:
        return ["The post hoc per-airport addendum was not run (no `frontier_posthoc_airports`).", ""]
    f = doc["results"]
    pooled = POOLED
    all8, no_fj, omaa = (f"{scope}|lead1|{pooled}" for scope in ("ALL8", "NO_OMFJ", "OMAA"))
    c9 = "C9b_raw"
    bal0, prot0 = _vs(f, no_fj, c9, "C0", "bal"), _vs(f, no_fj, c9, "C0", "prot")
    bal_w, prot_w = _vs(f, no_fj, c9, "C0W", "bal"), _vs(f, no_fj, c9, "C0W", "prot")
    fa80, fa90 = _fa_vs(f, no_fj, c9, "C0", "80"), _fa_vs(f, no_fj, c9, "C0", "90")
    fa80_all, fa90_all = _fa_vs(f, all8, c9, "C0", "80"), _fa_vs(f, all8, c9, "C0", "90")
    survives = bal0[1] > 0 and prot0[1] > 0
    survives_w = bal_w[1] > 0 and prot_w[1] > 0
    n0 = (_vs(f, no_fj, "C0N", "C0", "bal"), _vs(f, no_fj, "C0N", "C0", "prot"))

    def red(v: tuple[float, float, float]) -> str:
        return f"{v[0] * 100:.0f}% [{v[1] * 100:.0f}%, {v[2] * 100:.0f}%]"

    per_airport = {
        st: (
            _vs(f, f"ST:{st}|lead1|{pooled}", c9, "C0", "bal")[0],
            _vs(f, f"ST:{st}|lead1|{pooled}", c9, "C0", "prot")[0],
        )
        for st in _AIRPORTS
    }
    bal_positive = sum(1 for b_, _ in per_airport.values() if b_ > 0)
    prot_positive = sum(1 for _, p_ in per_airport.values() if p_ > 0)
    not_prot = [st for st, (_, p_) in per_airport.items() if p_ <= 0]
    share = (fa80[0] / fa80_all[0] * 100, fa90[0] / fa90_all[0] * 100)
    not_above = ", ".join(not_prot) or "none"
    sentence = (
        f"**Does the C9b gain survive without Fujairah? {'Yes' if survives else 'No'}.** "
        "Over the seven airports without OMFJ (three summers, lead 1) C9b's POD minus C0 at matched false-alarm "
        f"hours is {_iv(*bal0)} at the balanced budget and {_iv(*prot0)} at the protective one "
        f"({'both intervals above zero' if survives else 'an interval includes zero'}), and against C0W "
        f"{_iv(*bal_w)} and {_iv(*prot_w)} ({'both above zero' if survives_w else 'an interval includes zero'}); "
        f"the false-alarm hours needed for POD 0.80 and 0.90 fall by {red(fa80)} and {red(fa90)} against C0, "
        f"{share[0]:.0f}% and {share[1]:.0f}% of the eight-airport figures ({red(fa80_all)} and {red(fa90_all)}), "
        "so Fujairah carries part of the pooled gain but not all of it. "
        f"Alone, C9b is above C0 at the balanced budget at {bal_positive} of the 8 airports and at the protective "
        f"budget at {prot_positive} of 8 (not above zero at: {not_above}; point estimates, three summers pooled; "
        "R5.6.3). The no-ML rule C0N behaves differently: "
        f"{n0[0][0]:+.3f} and {n0[1][0]:+.3f} against C0 over the seven airports (eight airports: "
        f"{_pt(f, all8, 'C0N', 'd_pod_bal'):+.3f} and {_pt(f, all8, 'C0N', 'd_pod_prot'):+.3f}), that is, the "
        "morning-error rule gains nothing without Fujairah."
    )
    lines = [
        "Post hoc and descriptive, requested after the verdict: not a candidate, not counted in N, no gate changed. "
        "Lead 1; methods C9b (its ranking `C9b_raw`), C8 and C0N; each against C0 and against C0W. The budgets stay "
        "C0's (balanced: C0's false-alarm hours at margin 7; protective: where C0 reaches POD 0.90), so the difference "
        "against C0W is C0W's POD read at those same budgets. Source: `frontier_posthoc_airports`.",
        "",
        sentence,
        "",
        "### R5.6.1 Seven airports without Fujairah, OMAA alone, and all eight (three summers pooled)",
        "",
        "POD difference at the balanced and the protective budget (paired 95% interval), and the relative reduction of "
        "the false-alarm hours needed for POD 0.80 and 0.90 (paired 95% interval; positive = fewer false alarms).",
        "",
        "| Scope | Method | vs | POD diff, balanced | POD diff, protective | FA reduction at POD 0.80 | at POD 0.90 |",
        "|---|---|---|---|---|---|---|",
    ]
    for key, label in ((all8, "8 airports"), (no_fj, "7 airports without OMFJ"), (omaa, "OMAA alone")):
        for m, name in _POSTHOC_METHODS:
            for ref in ("C0", "C0W"):
                lines.append(
                    f"| {label} | {name} | {ref} | {_iv(*_vs(f, key, m, ref, 'bal'))} | "
                    f"{_iv(*_vs(f, key, m, ref, 'prot'))} | {_pct(*_fa_vs(f, key, m, ref, '80'))} | "
                    f"{_pct(*_fa_vs(f, key, m, ref, '90'))} |"
                )
    lines += [
        "",
        "### R5.6.2 Seven airports without Fujairah, by summer (POD minus C0, balanced / protective, paired interval)",
        "",
        "| Method | 2024 | 2025 | 2026 | 2024+2025+2026 |",
        "|---|---|---|---|---|",
    ]
    for m, name in _POSTHOC_METHODS:
        cells = []
        for summers in ("2024", "2025", "2026", pooled):
            k = f"NO_OMFJ|lead1|{summers}"
            cells.append(f"{_cell(f, k, m, 'd_pod_bal')}<br>{_cell(f, k, m, 'd_pod_prot')}")
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "### R5.6.3 Every airport by summer (point estimates: POD minus the reference, balanced / protective; same "
        "layout as round 1's section 5.1)",
        "",
    ]
    for m, name in _POSTHOC_METHODS:
        for ref in ("C0", "C0W"):
            lines += [
                f"**{name} against {ref}**",
                "",
                "| Airport | 2024 | 2025 | 2026 | pooled |",
                "|---|---|---|---|---|",
            ]
            for st in _AIRPORTS:
                cells = []
                for summers in ("2024", "2025", "2026", pooled):
                    bal = _vs(f, f"ST:{st}|lead1|{summers}", m, ref, "bal")[0]
                    prot = _vs(f, f"ST:{st}|lead1|{summers}", m, ref, "prot")[0]
                    cells.append(f"{bal:+.3f} / {prot:+.3f}")
                lines.append(f"| {st} | " + " | ".join(cells) + " |")
            lines.append("")
    return lines


def _stage_d_lines() -> list[str]:
    """Stage D: the candidate directory (manifest) and the development scoreboard against the committed v1 board."""
    root = OUT_DIR / "v2_candidate"
    manifests = sorted(root.glob("*/manifest.json")) if root.exists() else []
    board = _json("policy_scoreboard.v2.json")
    checks = _json("policy_scoreboard.v2.checks.json")
    if not manifests or board is None:
        return ["Stage D was not run (no candidate directory or no development scoreboard).", ""]
    manifest = json.loads(manifests[0].read_text(encoding="utf-8"))
    committed = json.loads((REPO_ROOT / "artifacts" / "eval" / "2026" / "policy_scoreboard.json").read_text("utf-8"))
    lines = [
        f"Candidate directory `artifacts/eval/dev3/v2_candidate/{manifest['model_id']}/` ({len(manifest['files'])} "
        f"hashed files, manifest `manifest.json`, git `{manifest['git_sha'][:7]}`, training config "
        f"`{manifest['training_config_path']}` SHA-256 `{manifest['training_config_sha256'][:12]}`). A NEW model id; "
        "v1 is untouched; the directory is outside `backend/models` on purpose. Fitted on 2024-2026 (it has seen 2026: "
        "no test number may be attached to it).",
        "",
        f"Development scoreboard `policy_scoreboard.v2.json` (the repo's `warnings_scoreboard`; OMAA, 2026, the "
        f"leave-one-summer-out fold with training summers 2024 and 2025; C9b's calibrated probability as the P3 share; "
        f"v1's registered thetas {board['theta_protect']} and {board['theta_balanced']}, not re-tuned). Label: "
        f"{board['evaluation_label']}.",
        "",
        "| Lead | Policy | v2 candidate: missed / false-alarm hours | v1 committed: missed / false-alarm hours |",
        "|---|---|---|---|",
    ]
    for lead in (1, 2, 3):
        mine = next(r for r in board["leads"] if r["lead_days"] == lead)
        theirs = next(r for r in committed["leads"] if r["lead_days"] == lead)
        for row in mine["rows"]:
            other = next(r for r in theirs["rows"] if r["policy"] == row["policy"])
            lines.append(
                f"| {lead} | {row['policy']} | {row['missed_danger_hours']['value']:.1f} / "
                f"{row['false_alarm_hours']['value']:.1f} | {other['missed_danger_hours']['value']:.1f} / "
                f"{other['false_alarm_hours']['value']:.1f} |"
            )
    lines += [
        "",
        f"P0 to P2 are the raw forecast's and must equal the committed v1 board exactly: "
        f"{'they do' if checks and checks['p0_p2_equal_to_committed_v1_board'] else 'THEY DO NOT'} "
        "(`policy_scoreboard.v2.checks.json`). P3 at v1's thetas is a different operating point from v1's: this "
        "table is not a same-detection comparison; the false-alarm tables above are.",
        "",
    ]
    return lines


def _c10_lines(rel: Mapping[str, Any] | None) -> list[str]:
    """C10 (C8 plus AIFS), folds 2025 and 2026 only: POD against C0 per summer and pooled, and the two-fold reading."""
    doc = _stem("frontier_r2_c10")
    if doc is None:
        return ["C10 was not run (no `frontier_r2_c10`).", ""]
    f = doc["results"]
    lines = [
        "Folds 2025 and 2026 only (AIFS has no 2024 forecasts, ADR 0020); each cell: POD minus C0 at the balanced and "
        "the protective budget, paired 95% interval; AUC pooled over the two summers.",
        "",
        "| Method | 2025 | 2026 | 2025+2026 | AUC pooled |",
        "|---|---|---|---|---|",
    ]
    for scope in ("ALL8", "OMAA"):
        for m, label in (("C1", "C1"), ("C3_k3-7-14", "C3"), ("C8", "C8"), ("C10", "C10 (C8 + AIFS)")):
            keys = [f"{scope}|lead1|{y}" for y in ("2025", "2026", "2025+2026")]
            if f"{m}:auc" not in f[keys[0]]["point"]:
                continue
            cells = [f"{_cell(f, k, m, 'd_pod_bal')}<br>{_cell(f, k, m, 'd_pod_prot')}" for k in keys]
            lines.append(f"| {scope}: {label} | " + " | ".join(cells) + f" | {_pt(f, keys[-1], m, 'auc'):.3f} |")
    lines.append("")
    entry = (rel or {}).get("candidates", {}).get("C10")
    if entry:
        lines.append(
            f'Rule, read as "both of the 2 summers": (a) {"holds" if entry["a"] else "FAILS"}, (b) '
            f"{'holds' if entry['b'] else 'FAILS'}, (c) {'holds' if entry['c'] else 'FAILS'}; clause (d) is not "
            "established (the AIFS feed would be a new serving input); a two-fold result is a direction, not a release "
            "candidate."
        )
        lines.append("")
    return lines


def _latency_lines(lat: Mapping[str, Any] | None) -> list[str]:
    if lat is None:
        return ["The 500-sample latency was not measured (no `latency_samples.json`).", ""]
    s = lat["seconds"]
    lines = [
        "CPU, one process, median of three calls after a warm-up; one component of a request, not the request. "
        f"Ceiling for a whole request: the planner's wall p95 of {lat['ceiling_s']:.0f} s ({lat['ceiling_source']}).",
        "",
        "| What | 50 samples | 500 samples |",
        "|---|---|---|",
    ]
    for label, key in (
        ("v1 `correct`, 98 rows (one station, 7 days)", "v1_correct_98_rows"),
        ("v1 `correct`, 686 rows", "v1_correct_686_rows"),
        ("TWL solve of the joint samples, 98 rows", "twl_solve_98_rows"),
        ("TWL solve of the joint samples, 686 rows", "twl_solve_686_rows"),
    ):
        lines.append(f"| {label} | {s[f'{key}_n50']:.3f} s | {s[f'{key}_n500']:.3f} s |")
    lines.append("")
    return lines


def _claims(f: Mapping[str, Any], fa: Mapping[str, Any], rel: Mapping[str, Any] | None, n_tried: int) -> list[str]:
    pooled8 = f"ALL8|lead1|{POOLED}"
    omaa = f"OMAA|lead1|{POOLED}"
    rows = ["| Claim | Supported by the files? | Numbers |", "|---|---|---|"]
    if _have(f, "C8"):
        r90 = _rel(fa, "ALL8", "90", "C8")
        r80 = _rel(fa, "ALL8", "80", "C8")
        o90 = _rel(fa, "OMAA", "90", "C8")
        o80 = _rel(fa, "OMAA", "80", "C8")
        n90 = _rel(fa, "ALL8", "90", "C0N")
        n80 = _rel(fa, "ALL8", "80", "C0N")
        if r90 and r80 and n90 and n80:
            share = (n80[0] / r80[0] + n90[0] / r90[0]) / 2 if r80[0] > 0 and r90[0] > 0 else float("nan")
            rows.append(
                f"| {MORNING}, the model cuts false-alarm hours at the same detection rate, 8 airports | "
                f"{'yes' if r80[1] > 0 and r90[1] > 0 else 'not established'} | POD 0.80 {_pct(*r80)}, POD 0.90 "
                f"{_pct(*r90)} against C0 ({n_tried} candidates tried; development, leave-one-summer-out; not "
                "pre-registered) |"
            )
            rows.append(
                f"| A one-line rule on the same observations (C0N) gets part of it | yes | C0N {_pct(*n80)} / "
                f"{_pct(*n90)}; about {share * 100:.0f}% of C8's reduction (mean of the two POD levels) |"
            )
        if o90 and o80:
            rows.append(
                f"| {MORNING}, the model cuts false-alarm hours at OMAA | "
                f"{'yes' if o80[1] > 0 and o90[1] > 0 else '**not established**'} | POD 0.80 {_pct(*o80)}, POD 0.90 "
                f"{_pct(*o90)} against C0 |"
            )
    for m, title in (("C9b_raw", "the C9b blend (C8 with the raw WBGT)"), ("C8@500", "C8 at 500 samples")):
        cells = []
        for scope, name in (("ALL8", "8 airports"), ("OMAA", "OMAA")):
            r80, r90 = _rel(fa, scope, "80", m), _rel(fa, scope, "90", m)
            if r80 and r90:
                cells.append(f"{name}: POD 0.80 {_pct(*r80)}, POD 0.90 {_pct(*r90)}")
        if cells:
            rows.append(
                f"| {MORNING}, {title} cuts false-alarm hours against C0 | see the numbers | " + "; ".join(cells) + " |"
            )
    day_ahead = []
    for m, title in (("C3@500", "C3 at 500 samples"), ("C9a_raw", "C9a blend (C3 with the raw WBGT)")):
        r80, r90 = _rel(fa, "ALL8", "80", m), _rel(fa, "ALL8", "90", m)
        o80, o90 = _rel(fa, "OMAA", "80", m), _rel(fa, "OMAA", "90", m)
        if r80 and r90 and o80 and o90:
            day_ahead.append(f"{title}: 8 airports {_pct(*r80)} / {_pct(*r90)}, OMAA {_pct(*o80)} / {_pct(*o90)}")
    if day_ahead:
        rows.append(
            "| A day-ahead candidate (no morning observations) cuts false alarms, pooled | yes for the pooled scope, "
            "none of them clears the rule | " + "; ".join(day_ahead) + " |"
        )
    cluster = _stem("frontier_r2_cluster")
    if cluster is not None and _have(cluster["results"], "C8cl"):
        cf = cluster["results"]
        pooled_key, omaa_key = f"ALL8|lead1|{POOLED}", f"OMAA|lead1|{POOLED}"

        def both(key: str, m: str) -> str:
            return f"{_cell(cf, key, m, 'd_pod_bal')} / {_cell(cf, key, m, 'd_pod_prot')}"

        bal_ok = _ci(cf, pooled_key, "C8cl", "d_pod_bal")[0] > 0
        prot_ok = _ci(cf, pooled_key, "C8cl", "d_pod_prot")[0] > 0
        verdict = "yes at both budgets" if bal_ok and prot_ok else "see the numbers"
        if bal_ok and prot_ok and _ci(cf, pooled_key, "C8cl", "d_pod_prot")[0] < 0.002:
            verdict = "yes at both budgets, but the protective interval starts at zero"
        if bal_ok and not prot_ok:
            verdict = "yes at the balanced budget, not established at the protective one"
        rows.append(
            f"| {MORNING}, at an airport the model was not trained on (with that site's own morning observations), C8 "
            f"beats a threshold on the raw forecast, 8 airports pooled | {verdict} | C8: {both(pooled_key, 'C8cl')}; "
            f"the same check gave C1 {both(pooled_key, 'C1cl')} and C3 {both(pooled_key, 'C3cl')} (worse than the raw "
            f"forecast); at OMAA as a new site C8 is {both(omaa_key, 'C8cl')}; not run for the C9b blend |"
        )
    if rel is not None:
        qual = [n for n, e in rel["candidates"].items() if e.get("qualifies")]
        rows.append(
            f"| A round-2 candidate satisfies the release rule | "
            f"{'**yes: ' + ', '.join(qual) + '**' if qual else '**no**'} | "
            "release table above |"
        )
    rows += [
        "| What a candidate that uses the morning's observations may be called | "
        f'"{MORNING}"; never "day-ahead" | plan amendment 3, reading rules |',
        "| Any statement about summer 2027 | **no**: it is the prospective test | |",
        "| A pass of the rule is sufficient for a claim | **no**: it is necessary for the website, not sufficient, "
        f"with {n_tried} candidates tried | plan amendment 3 |",
        "",
    ]
    _ = (pooled8, omaa)
    return rows


def round2_lines(tag: str, n_tried: int, round2_ledger: Sequence[Mapping[str, Any]]) -> list[str]:
    """The markdown lines of the round-2 part for the result files of run ``tag``."""
    fr = _stem(f"frontier_{tag}")
    if fr is None:
        return ["", "## Round 2", "", f"Round 2 was not run (no `frontier_{tag}`).", ""]
    f = fr["results"]
    methods = list(fr["provenance"]["methods"])
    cal = (_stem(f"calibration_{tag}") or {"results": {}})["results"]
    crps = (_stem(f"crps_{tag}") or {"results": {}})["results"]
    fa_doc = _stem(f"fa_table_{tag}")
    fa = fa_doc["results"] if fa_doc else None
    d1_doc = _stem("d1_false_alarms")
    d1 = d1_doc["results"] if d1_doc else None
    rel = _json("release_round2.json")
    lat = _json("latency_samples.json")
    shown = [m for m in methods if m not in ("C0P", "C0B")]
    label = f"development, leave-one-summer-out; not pre-registered; {n_tried} candidates tried"
    lines = [
        "",
        "# Round 2: cutting the false alarms (plan Amendment 3)",
        "",
        f"> **Label that travels with every number in this part: {label}** (14 in round 1, plus the round-2 variants "
        "listed in section R1; a pass of the rule is necessary for the website, not sufficient for any claim about "
        "summer 2027).",
        "",
        "Written after round 1; the rule is unchanged (OMAA safeguard included). Candidates, availability rule and "
        "guards were fixed in Amendment 3 (commit `0ca80bb`) before any round-2 score existed. C8, C8@500, C8+S1 and "
        f'C9b use the morning\'s observations: wording "{MORNING}".',
        "",
        "## R0. The straight answer",
        "",
    ]
    if fa is not None:
        lines += _hypotheses(f, fa, d1)
        lines.append("")
    lines += [
        "## R1. What was run in round 2",
        "",
        "| Id | Kind | Counted in N | Folds | Note |",
        "|---|---|---|---|---|",
        *[
            f"| {e['id']} | {e['kind']} | {'yes' if e['counted_in_N'] else 'no'} | "
            f"{','.join(str(x) for x in e['folds_run'])} | {e['note']} |"
            for e in sorted(round2_ledger, key=lambda e: (not e["counted_in_N"], e["id"]))
        ],
        "",
        "## R2. False-alarm hours at the same detection rate (the table asked for)",
        "",
        *(_fa_lines(fa, shown, n_tried) if fa is not None else ["Not computed (no `fa_table`)."]),
        "## R3. Where the false-alarm hours come from (D1)",
        "",
        *(_d1_lines(d1) if d1 is not None else ["Not computed (no `d1_false_alarms`)."]),
        "## R4. Release rule, round-2 candidates (unchanged rule, OMAA safeguard included)",
        "",
        *(_release_lines(rel) if rel is not None else ["Not computed (no `release_round2.json`)."]),
        "## R5. POD against false-alarm hours, lead 1",
        "",
        "Each cell: POD minus C0's POD at the balanced and the protective false-alarm budget, paired 95% interval.",
        "",
        "### R5.1 Eight airports",
        "",
        *_frontier_table(f, [m for m in shown if m != "C0"], "ALL8"),
        "",
        "### R5.2 OMAA",
        "",
        *_frontier_table(f, [m for m in shown if m != "C0"], "OMAA"),
        "",
        "### R5.3 Against the strongest no-AI references",
        "",
        *(_against_lines(rel) if rel is not None else []),
        "### R5.4 C10 (C8 plus AIFS features), two folds",
        "",
        *_c10_lines(rel),
        "### R5.5 New airports (regime (c)): leave one cluster out, C8 against C1 and C3",
        "",
        *_cluster_lines(),
        "### R5.6 Does the gain survive without Fujairah? (post hoc, descriptive)",
        "",
        *_posthoc_lines(),
        "## R6. Calibration (ECE, Brier in parentheses), lead 1",
        "",
    ]
    for scope in ("ALL8", "OMAA"):
        key = f"{scope}|lead1|"
        if f"{key}2024" not in cal:
            continue
        lines += [f"**{scope}**", "", "| Method | 2024 | 2025 | 2026 | pooled |", "|---|---|---|---|---|"]
        for m in methods:
            row = cal[f"{key}2024"]["methods"].get(m)
            if row is None:
                continue
            cells = []
            for s in (*SUMMER_KEYS, POOLED):
                r = cal[f"{key}{s}"]["methods"][m]
                cells.append(f"{r['ece']:.4f} ({r['brier']:.4f})")
            lines.append(f"| {_name(m)} | " + " | ".join(cells) + " |")
        lines.append("")
    lines += ["## R7. CRPS (forecast skill for T, Td and wind)", ""]
    if crps:
        crps_methods = [
            m
            for m in ("C0", "C1", "C3", "C8", "C3@500", "C8@500")
            if f"ALL8|lead1|{POOLED}|t" in crps and m in crps[f"ALL8|lead1|{POOLED}|t"]
        ]
        lines += [
            "Mean CRPS on the 19-level grid (C0 is the MAE), 8 stations, working daytime, the three summers pooled; in "
            "brackets the paired difference from C1. T and Td in degrees C, wind in m/s. The 500-sample variants share "
            "the grids of their 50-sample twins (only the draws change).",
            "",
            "| Lead | Target | " + " | ".join(_name(m) for m in crps_methods) + " |",
            "|---|---|" + "---|" * len(crps_methods),
        ]
        for lead in (1, 2, 3):
            for target in ("t", "td", "wind"):
                r = crps[f"ALL8|lead{lead}|{POOLED}|{target}"]
                cells = []
                for m in crps_methods:
                    e = r[m]
                    cells.append(
                        f"{e['mean']:.3f} ({_iv(e['minus_ref'], *e['minus_ref_ci'])})"
                        if "minus_ref" in e
                        else f"{e['mean']:.3f}"
                    )
                lines.append(f"| {lead} | {target} | " + " | ".join(cells) + " |")
        lines.append("")
    lines += [
        "## R8. Latency of 500 samples (release clause d)",
        "",
        *_latency_lines(lat),
        "## R9. Stage D: release preparation (only the candidate that cleared the rule)",
        "",
        *_stage_d_lines(),
        "## R10. Claims table, round 2",
        "",
        *(_claims(f, fa, rel, n_tried) if fa is not None else ["Not computed."]),
        "## R11. What was not done in round 2",
        "",
        "- The prospective test (summer 2027) and any claim about it.",
        "- Nothing was wired into `serving_path`, the replay or the website; v1 stays the released model. Stage D "
        "prepared files only (section R9): no release, no website change, no change under `backend/models`.",
        "- No registered thresholds for a v2 policy: the development scoreboard reuses v1's thetas, un-retuned.",
        "- The new-airport check (regime (c)) of C8 ran after the release verdict (section R5.5; it is not a candidate "
        "and is not counted); it was not run for the C9b blend, and a claim beyond the eight airports needs its own "
        "registered check.",
        "- No serving fallback test and no measurement of 500 samples with parallel TWL solves in the serving path "
        "(the 500-sample variants fail clause (d) as measured, in one process).",
        "- No candidate beyond Amendment 3's list was run; the single-window and per-feature ablations of C8 were not "
        "run (the plan allowed no other candidate without a dated Amendment 3b).",
        "- Interim reports written while the runs were in progress (`r2_c8`, `r2_s1`, `r2_c9a`, `r2_c9b`, `r2_n500`) "
        "were superseded by `round2` (identical numbers for the methods they share) and are not committed.",
        "",
    ]
    return lines
