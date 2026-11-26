"""Build the submission numbers ledger from the committed 2026 result files.

Reads only. Every headline number used in the deck, the video script, the form text and the
documents must come from `numbers.json`; nothing is typed by hand. Run:

    python -I build_numbers.py --eval-dir D:/dev/stellar-blaze-int/artifacts/eval/2026 --out ..

Writes `numbers.json` (machine) and `numbers.md` (human) into --out. Exits non-zero if a
spot-check against the independently re-computed evaluation report fails, so a wrong cell can
never reach the ledger silently.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

POLICIES = ("P0", "P1", "P2", "P3_protect", "P3_balanced")
PLANS = ("naive", "ban_only", "rule_raw", "rule_corrected")
TARGETS = ("t", "td", "wbgt", "wind")
LEADS = (1, 2, 3)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


class Ledger:
    def __init__(self) -> None:
        self.entries: dict[str, dict[str, Any]] = {}

    def add(
        self,
        key: str,
        value: Any,
        *,
        unit: str,
        label: str,
        source: str,
        lo: float | None = None,
        hi: float | None = None,
        n: int | None = None,
        derived: str | None = None,
        pair_terms: list[str] | None = None,
        note: str | None = None,
    ) -> None:
        if key in self.entries:
            raise KeyError(f"duplicate ledger key {key}")
        e: dict[str, Any] = {
            "value": value,
            "unit": unit,
            "label": label,
            "source": source,
        }
        if lo is not None:
            e["lo"] = lo
        if hi is not None:
            e["hi"] = hi
        if n is not None:
            e["n"] = n
        if derived:
            e["derived"] = derived
        if pair_terms:
            e["pair_terms"] = pair_terms
        if note:
            e["note"] = note
        self.entries[key] = e

    def metric(
        self,
        key: str,
        m: dict[str, Any],
        *,
        unit: str,
        label: str,
        source: str,
        **kw: Any,
    ) -> None:
        ci = m.get("ci") or {}
        self.add(
            key,
            m["value"],
            unit=unit,
            label=label,
            source=source,
            lo=ci.get("lo"),
            hi=ci.get("hi"),
            n=m.get("n"),
            **kw,
        )


def table_rows(tbl: dict[str, Any]) -> list[dict[str, Any]]:
    cols = tbl["columns"]
    return [dict(zip(cols, r, strict=True)) for r in tbl["rows"]]


def build(
    eval_dir: Path, facts_path: Path | None = None
) -> tuple[Ledger, dict[str, str]]:
    led = Ledger()
    files = {
        n: eval_dir / n
        for n in (
            "policy_scoreboard.json",
            "plan_scoreboard.json",
            "demo_day.json",
            "forecast_skill.json",
            "run_meta.json",
        )
    }
    for p in files.values():
        if not p.exists():
            raise FileNotFoundError(p)
    hashes = {n: sha256(p) for n, p in files.items()}

    # ---- Warnings (OMAA, 2026) -------------------------------------------------------------
    ps = load(files["policy_scoreboard.json"])
    wl = ps["provenance"]["label"]
    led.add(
        "season.start",
        ps["season_start"],
        unit="date",
        label=wl,
        source="policy_scoreboard.json:season_start",
    )
    led.add(
        "season.end",
        ps["season_end"],
        unit="date",
        label=wl,
        source="policy_scoreboard.json:season_end",
    )
    led.add(
        "warn.days",
        ps["n_days"],
        unit="days",
        label=wl,
        source="policy_scoreboard.json:n_days",
    )
    led.add(
        "warn.margin_w_m2",
        ps["margin_w_m2"],
        unit="W/m2",
        label="ASSUMED (margin)",
        source="policy_scoreboard.json:margin_w_m2",
    )
    led.add(
        "crew.size",
        ps["assumed_crew_size"],
        unit="workers",
        label=ps["assumed_crew_label"],
        source="policy_scoreboard.json:assumed_crew_size",
    )
    for lead in ps["leads"]:
        ld = lead["lead_days"]
        if ld not in (1, 2):
            continue
        pre = f"warn.l{ld}"
        src = f"policy_scoreboard.json:leads[lead_days={ld}]"
        led.metric(
            f"{pre}.truth_danger_hours",
            lead["truth_danger_hours"],
            unit="hours",
            label=wl,
            source=f"{src}.truth_danger_hours",
        )
        for row in lead["rows"]:
            p = row["policy"]
            if row.get("theta") is not None:
                led.add(
                    f"{pre}.{p}.theta",
                    row["theta"],
                    unit="threshold",
                    label=wl,
                    source=f"{src}.rows[policy={p}].theta",
                )
            for fld, unit in (
                ("missed_danger_hours", "hours"),
                ("false_alarm_hours", "hours"),
                ("pod", "ratio"),
                ("far", "ratio"),
                ("csi", "ratio"),
                ("alerts_per_shift", "alerts per worker-shift"),
            ):
                m = row.get(fld)
                if not isinstance(m, dict):
                    continue
                led.metric(
                    f"{pre}.{p}.{fld}",
                    m,
                    unit=unit,
                    label=wl,
                    source=f"{src}.rows[policy={p}].{fld}",
                    note="warning policy (the trade: misses against false alarms)"
                    if fld == "missed_danger_hours"
                    else None,
                )

    for v in ps.get("verdicts", []):
        for c in v["comparisons"]:
            led.metric(
                f"warn.{v['id']}.{c['subject']}_vs_{c['baseline']}.{c['metric']}",
                c["difference"],
                unit="difference (hours)",
                label=wl,
                source=f"policy_scoreboard.json:verdicts[{v['id']}]",
                note=f"outcome: {v['outcome']}",
            )

    # ---- Demo day --------------------------------------------------------------------------
    dd = load(files["demo_day.json"])
    dl = dd["provenance"]["label"]
    for k in (
        "date",
        "candidates",
        "high_hours",
        "high_hours_outside_ban",
        "raw_hits",
        "p3_hits",
        "score",
    ):
        led.add(
            f"demo.{k}",
            dd[k],
            unit="date" if k == "date" else "count",
            label=dl,
            source=f"demo_day.json:{k}",
        )
    h0 = dd["hours"][0]
    zone_key = next((k for k in h0 if k in ("truth_zone", "zone", "truth")), None)
    warned_key = next((k for k in h0 if k in ("warned_by", "warned")), None)
    if zone_key and warned_key:
        high = [h for h in dd["hours"] if str(h[zone_key]).lower() in ("high", "red")]
        p1 = sum(1 for h in high if "P1" in h[warned_key])
        led.add(
            "demo.p1_hits",
            p1,
            unit="count",
            label=dl,
            source=f"demo_day.json:hours[{zone_key},{warned_key}]",
            derived="count of truth High-or-Red hours warned by P1",
            pair_terms=["naive", "P1"],
            note="must be shown beside p3_hits",
        )
    else:
        print(
            f"WARNING: demo_day.json hours keys not recognised ({list(h0)}); demo.p1_hits not built",
            file=sys.stderr,
        )

    # ---- Plans (OMAA, 2026, simulated crew) -----------------------------------------------
    pl = load(files["plan_scoreboard.json"])
    pll = pl["provenance"]["label"]
    led.add(
        "plan.days",
        pl["n_days"],
        unit="days",
        label=pll,
        source="plan_scoreboard.json:n_days",
    )
    led.add(
        "plan.crew",
        pl["crew_label"],
        unit="text",
        label=pll,
        source="plan_scoreboard.json:crew_label",
    )
    mins = [
        int(a) * 60 + int(b) for a, b in re.findall(r"(\d{2}):(\d{2})", pl["roster"])
    ]
    if len(mins) % 2 != 0:
        raise ValueError(f"roster not parseable: {pl['roster']}")
    shift_min = sum(mins[i + 1] - mins[i] for i in range(0, len(mins), 2))
    led.add(
        "plan.shift_minutes_per_day",
        shift_min,
        unit="minutes",
        label=pll,
        source="plan_scoreboard.json:roster",
        derived=f"sum of the roster windows in {pl['roster']}",
    )
    sched = shift_min * pl["n_days"]
    led.add(
        "plan.scheduled_minutes",
        sched,
        unit="minutes",
        label=pll,
        source="plan_scoreboard.json:roster x n_days",
        derived="shift minutes per day x scored days",
    )
    by_plan = {r["plan"]: r for r in pl["rows"]}
    for p in PLANS:
        r = by_plan[p]
        for fld, unit in (
            (
                "violation_minutes_per_season",
                "crew-plan minutes summed over the scored days",
            ),
            ("rest_minutes_added_vs_naive", "minutes"),
            ("missed_protection_ticks", "ticks"),
            ("high_cycled_share", "ratio"),
        ):
            led.metric(
                f"plan.{p}.{fld}",
                r[fld],
                unit=unit,
                label=pll,
                source=f"plan_scoreboard.json:rows[plan={p}].{fld}",
                pair_terms=["rest"] if fld == "violation_minutes_per_season" else None,
                note="ban_only and naive are identical by construction"
                if p in ("naive", "ban_only")
                else None,
            )
    for p in ("rule_raw", "rule_corrected"):
        rest = by_plan[p]["rest_minutes_added_vs_naive"]["value"]
        led.add(
            f"plan.{p}.rest_share",
            rest / sched,
            unit="share of scheduled minutes",
            label=pll,
            source="plan_scoreboard.json (derived)",
            derived="rest_minutes_added_vs_naive / scheduled_minutes",
        )
    for v in pl["verdicts"]:
        for c in v["comparisons"]:
            led.metric(
                f"plan.{v['id']}.{c['subject']}_vs_{c['baseline']}.{c['metric']}",
                c["difference"],
                unit="difference",
                label=pll,
                source=f"plan_scoreboard.json:verdicts[{v['id']}]",
                note=f"outcome: {v['outcome']}",
            )

    # ---- Forecast (regime a, 8 stations, 2026) --------------------------------------------
    fs = load(files["forecast_skill.json"])
    fl = fs["provenance"]["label"]
    rows = table_rows(fs["regimes"]["a"]["skill"])
    working = {
        (r["target"], r["lead_days"]): r for r in rows if r["hour_block"] == "working"
    }
    for t in TARGETS:
        for ld in LEADS:
            r = working[(t, ld)]
            src = f"forecast_skill.json:regimes.a.skill[target={t},lead={ld},block=working]"
            led.add(
                f"fc.{t}.l{ld}.crps_corrector",
                r["crps_corrector"],
                unit="degC (CRPS)" if t != "wind" else "m/s (CRPS)",
                label=fl,
                source=f"{src}.crps_corrector",
                n=r["n_rows"],
            )
            led.add(
                f"fc.{t}.l{ld}.crps_b2d",
                r["crps_b2d"],
                unit="CRPS",
                label=fl,
                source=f"{src}.crps_b2d",
                pair_terms=["static"],
            )
            led.add(
                f"fc.{t}.l{ld}.crps_diff_b2d",
                r["crps_diff_b2d"],
                unit="CRPS difference (negative favours the corrector)",
                label=fl,
                source=f"{src}.crps_diff_b2d",
                lo=r["crps_diff_b2d_lo"],
                hi=r["crps_diff_b2d_hi"],
                note="the 2026 warm shift was known before the corrector was built; say so",
            )
    cov = [
        r["cov_90"] for r in rows if r["lead_days"] in LEADS and r["cov_90"] is not None
    ]
    led.add(
        "fc.cov90.min",
        min(cov),
        unit="ratio",
        label=fl,
        source="forecast_skill.json:regimes.a.skill (leads 1-3, all blocks)",
        n=len(cov),
        derived="minimum of cov_90 over the strata",
    )
    led.add(
        "fc.cov90.max",
        max(cov),
        unit="ratio",
        label=fl,
        source="forecast_skill.json:regimes.a.skill (leads 1-3, all blocks)",
        n=len(cov),
        derived="maximum of cov_90 over the strata",
    )
    for ld in LEADS:
        r = working[("wbgt", ld)]
        for ev in (30, 32):
            led.add(
                f"fc.wbgt.l{ld}.bss_vs_clim_{ev}",
                r[f"bss_c_clim_{ev}"],
                unit="Brier skill score",
                label=fl,
                source=f"forecast_skill.json:regimes.a.skill[wbgt,lead={ld},working].bss_c_clim_{ev}",
                note="ranks hours well; probabilities are overstated, never call them calibrated",
            )

    # regime (c): held-out airport clusters, a new summer. Coverage of the 90% pair per stratum (leads 1-3, all blocks)
    rows_c = table_rows(fs["regimes"]["c"]["skill"])
    cov_c = [
        r["cov_90"]
        for r in rows_c
        if r["lead_days"] in LEADS and r["cov_90"] is not None
    ]
    led.add(
        "fc.regime_c.cov90.min",
        min(cov_c),
        unit="ratio",
        label=fl,
        source="forecast_skill.json:regimes.c.skill (leads 1-3, all blocks)",
        n=len(cov_c),
        derived="minimum of cov_90 over the strata",
    )
    led.add(
        "fc.regime_c.cov90.below_85",
        sum(1 for c in cov_c if c < 0.85),
        unit="strata",
        label=fl,
        source="forecast_skill.json:regimes.c.skill (leads 1-3, all blocks)",
        n=len(cov_c),
        derived="number of strata with cov_90 below 0.85",
    )
    rel = load(eval_dir / "reliability.json")
    qb = rel["regimes"]["a"]["quoted_bin"]
    led.add(
        "rel.q.obs_freq",
        qb["obs_freq"],
        unit="ratio",
        label=fl,
        source="reliability.json:regimes.a.quoted_bin",
        n=qb["n"],
        note="the corrector's event probabilities are overstated: never 'calibrated'",
    )
    edges = rel["regimes"]["a"]["selection"]["edges"]
    led.add(
        "rel.q.bin_lo",
        qb["bin_lo"],
        unit="ratio",
        label=fl,
        source="reliability.json:regimes.a.quoted_bin.bin_lo",
    )
    led.add(
        "rel.q.bin_hi",
        next(e for e in edges if e > qb["bin_lo"]),
        unit="ratio",
        label=fl,
        source="reliability.json:regimes.a.selection.edges",
        derived="the next bin edge above bin_lo",
    )
    led.add(
        "rel.q.mean_p",
        qb["mean_p"],
        unit="ratio",
        label=fl,
        source="reliability.json:regimes.a.quoted_bin",
        n=qb["n"],
    )
    led.add(
        "rel.q.count",
        qb["n"],
        unit="forecasts",
        label=fl,
        source="reliability.json:regimes.a.quoted_bin",
    )

    # ---- Run record ------------------------------------------------------------------------
    rm = load(files["run_meta.json"])
    for k in (
        "model_id",
        "protocol_sha256",
        "protocol_commit",
        "go_sha256",
        "gold_sha256",
    ):
        led.add(
            f"run.{k}", rm[k], unit="id", label="record", source=f"run_meta.json:{k}"
        )
    led.add(
        "run.amendments",
        len(rm["amendments"]),
        unit="count",
        label="record",
        source="run_meta.json:amendments",
    )

    # ---- Dependency licence scan (tools/scan_licences.py writes facts.json) ------------------
    if facts_path is not None and facts_path.exists():
        f = load(facts_path)
        for side in ("backend", "frontend"):
            for k in ("direct", "closure", "mpl"):
                if k in f[side]:
                    led.add(
                        f"fact.{side}.{k}",
                        f[side][k],
                        unit="packages",
                        label="SCAN",
                        source=f"facts.json:{side}.{k}",
                    )
    return led, hashes


def spot_checks(led: Ledger) -> list[str]:
    """Compare against the independently re-computed evaluation report (2026-11-15). Returns failures."""
    e = led.entries
    checks: list[tuple[str, Any, Any]] = [
        ("fc.t.l1.crps_corrector", 0.824, 3),
        ("fc.t.l1.crps_b2d", 1.030, 3),
        ("fc.t.l1.crps_diff_b2d", -0.205, 3),
        ("fc.td.l1.crps_diff_b2d", -0.350, 3),
        ("warn.l1.truth_danger_hours", 252.5, 1),
        ("warn.l1.P1.missed_danger_hours", 19.0, 1),
        ("warn.l1.P1.false_alarm_hours", 276.5, 1),
        ("warn.l1.P3_protect.missed_danger_hours", 45.5, 1),
        ("warn.l1.P3_protect.false_alarm_hours", 183.5, 1),
        ("warn.l1.P3_protect.pod", 0.820, 3),
        ("plan.ban_only.violation_minutes_per_season", 33875, 0),
        ("plan.rule_corrected.violation_minutes_per_season", 2140, 0),
        ("plan.rule_corrected.rest_minutes_added_vs_naive", 31680, 0),
        ("plan.rule_raw.rest_minutes_added_vs_naive", 13560, 0),
        ("plan.rule_corrected.rest_share", 0.478, 3),
        ("plan.rule_raw.rest_share", 0.205, 3),
        ("fc.cov90.min", 0.8594, 4),
        ("fc.cov90.max", 0.9302, 4),
        ("demo.p3_hits", 6, 0),
        ("fc.regime_c.cov90.min", 0.7415, 4),
        ("fc.regime_c.cov90.below_85", 23, 0),
        ("rel.q.obs_freq", 0.5852, 4),
        ("rel.q.count", 769, 0),
        ("demo.raw_hits", 5, 0),
        ("demo.high_hours", 7, 0),
    ]
    bad: list[str] = []
    for key, want, nd in checks:
        if key not in e:
            bad.append(f"{key}: missing")
            continue
        got = e[key]["value"]
        if round(float(got), nd) != round(float(want), nd):
            bad.append(f"{key}: ledger {got} != report {want}")
    if "demo.p1_hits" in e and e["demo.p1_hits"]["value"] != 7:
        bad.append(f"demo.p1_hits: ledger {e['demo.p1_hits']['value']} != report 7")
    return bad


def variants(value: Any, unit: str) -> set[str]:
    """Every display form of a number that the lint accepts."""
    out: set[str] = set()
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return out
    nums = [float(value)]
    if "share" in unit or unit == "ratio":
        nums.append(float(value) * 100)
    for v in nums:
        for nd in range(5):
            s = f"{abs(v):.{nd}f}"
            out.add(s)
            if "." in s:
                out.add(s.rstrip("0").rstrip("."))
            ip, _, fp = s.partition(".")
            out.add(f"{int(ip):,}" + (f".{fp}" if fp else ""))
            if "." in s:
                t = s.rstrip("0").rstrip(".")
                tip, _, tfp = t.partition(".")
                out.add(f"{int(tip):,}" + (f".{tfp}" if tfp else ""))
    return out


def write(led: Ledger, hashes: dict[str, str], out: Path, eval_dir: Path) -> None:
    tokens: set[str] = set()
    for e in led.entries.values():
        for k in ("value", "lo", "hi", "n"):
            if k in e:
                tokens |= variants(e[k], e["unit"])
    doc = {
        "generated_from": str(eval_dir).replace("\\", "/"),
        "source_file_sha256": hashes,
        "entries": led.entries,
        "number_tokens": sorted(tokens, key=lambda s: (len(s), s)),
    }
    (out / "numbers.json").write_text(
        json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    lines = [
        "# Numbers ledger (generated; do not edit)",
        "",
        f"Built from `{doc['generated_from']}`. Source file hashes: "
        + ", ".join(f"`{k}` {v[:12]}" for k, v in hashes.items()),
        "",
        "| Key | Value | 95% interval | Unit | Label | Source |",
        "|---|---|---|---|---|---|",
    ]
    for k, e in led.entries.items():
        v = e["value"]
        vs = f"{v:,.4g}" if isinstance(v, float) else str(v)
        ci = (
            f"[{e['lo']:,.4g}, {e['hi']:,.4g}]"
            if "lo" in e and "hi" in e and e["lo"] is not None
            else ""
        )
        lines.append(
            f"| `{k}` | {vs} | {ci} | {e['unit']} | {e['label']} | {e['source']} |"
        )
    (out / "numbers.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval-dir", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    led, hashes = build(a.eval_dir, a.out / "facts.json")
    bad = spot_checks(led)
    if bad:
        print("SPOT CHECK FAILED:\n  " + "\n  ".join(bad), file=sys.stderr)
        return 1
    write(led, hashes, a.out, a.eval_dir)
    print(f"ledger ok: {len(led.entries)} entries; spot checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
