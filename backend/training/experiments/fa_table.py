"""The plain table Ali asked for: false-alarm hours at the same detection rate, per method, from a frontier result file.

For each scope (OMAA, the 8 airports pooled), lead and POD target (0.80, 0.90): the false-alarm hours per summer (the
three-summer frontier divided by 3, and each summer's own frontier), and the relative reduction against C0 with its
paired 95% block-bootstrap interval. Everything comes from ``frontier_<tag>`` (written by ``round2``); the markdown is
generated here so that no number is typed by hand.

``python -m training.experiments.fa_table <tag> --methods C0,C0N,C3,C8 [--append-progress "heading"]``
"""

import argparse
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Final

from training.experiments.common import ALL_SUMMERS, RESEARCH_DIR, provenance
from training.experiments.report import OUT
from training.experiments.resultio import read_results, write_split

__all__ = ["fa_markdown", "fa_table", "main"]

POOLED: Final = "+".join(str(s) for s in ALL_SUMMERS)
LABEL: Final = "development, leave-one-summer-out; not pre-registered; N candidates tried"


def fa_table(frontier: Mapping[str, Any], methods: Sequence[str], *, lead: int = 1) -> dict[str, Any]:
    """``{scope: {pod: {method: {...}}}}`` of false-alarm hours and relative reductions (see the module docstring)."""
    out: dict[str, Any] = {}
    n_summers = len(ALL_SUMMERS)
    for scope in ("OMAA", "ALL8"):
        pooled = frontier[f"{scope}|lead{lead}|{POOLED}"]
        by_summer = {s: frontier[f"{scope}|lead{lead}|{s}"] for s in ALL_SUMMERS}
        scope_out: dict[str, Any] = {}
        for pod in ("80", "90"):
            rows: dict[str, Any] = {}
            for m in methods:
                fa = float(pooled["point"][f"{m}:fa_pod{pod}"])
                lo, hi = pooled["ci"][f"{m}:fa_pod{pod}"]
                rel = float(pooled["point"][f"{m}:fa_rel{pod}"])
                rel_lo, rel_hi = pooled["ci"][f"{m}:fa_rel{pod}"]
                rows[m] = {
                    "fa_hours_per_summer": fa / n_summers,
                    "fa_hours_per_summer_ci": [lo / n_summers, hi / n_summers],
                    "fa_hours_by_summer": {
                        str(s): float(by_summer[s]["point"][f"{m}:fa_pod{pod}"]) for s in ALL_SUMMERS
                    },
                    "relative_reduction_vs_c0": rel,
                    "relative_reduction_vs_c0_ci": [rel_lo, rel_hi],
                }
            scope_out[f"pod_0.{pod}"] = rows
        out[scope] = scope_out
    return out


def _signed(value: float) -> str:
    return f"{value * 100:+.0f}%"


def fa_markdown(table: Mapping[str, Any], methods: Sequence[str], *, lead: int, n_tried: int | None) -> list[str]:
    """Markdown lines of the table (one block per scope and POD target)."""
    tried = "?" if n_tried is None else str(n_tried)
    label = LABEL.replace("N candidates tried", f"{tried} candidates tried")
    lines = [f"*{label}; lead {lead}; false-alarm hours per summer; reduction against C0 positive = fewer.*", ""]
    for scope, name in (("OMAA", "OMAA"), ("ALL8", "8 airports pooled")):
        lines += [
            f"{name}:",
            "",
            "| method | h at POD 0.80 | reduction vs C0 | h at POD 0.90 | reduction vs C0 |",
            "|---|---|---|---|---|",
        ]
        for m in methods:
            cells = []
            for pod in ("80", "90"):
                row = table[scope][f"pod_0.{pod}"][m]
                lo, hi = row["fa_hours_per_summer_ci"]
                cells.append(f"{row['fa_hours_per_summer']:.1f} [{lo:.1f}, {hi:.1f}]")
                if m == "C0":
                    cells.append("reference")
                else:
                    rlo, rhi = row["relative_reduction_vs_c0_ci"]
                    cells.append(f"{_signed(row['relative_reduction_vs_c0'])} [{_signed(rlo)}, {_signed(rhi)}]")
            lines.append(f"| {m} | {cells[0]} | {cells[1]} | {cells[2]} | {cells[3]} |")
        lines.append("")
    return lines


def main() -> None:
    """Write ``fa_table_<tag>`` and, optionally, append the markdown to the progress log."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("--methods", required=True)
    parser.add_argument("--append-progress", default=None, help="heading of the block appended to progress.md")
    parser.add_argument("--progress-methods", default=None, help="the subset of methods shown in that block")
    args = parser.parse_args()
    methods = [m for m in args.methods.split(",") if m]
    _, frontier = read_results(OUT / f"frontier_{args.tag}")
    ledger = (OUT / "candidates_tried.json").read_text(encoding="utf-8")
    n_tried = sum(1 for e in json.loads(ledger) if e["counted_in_N"])
    results = {f"lead{lead}": fa_table(frontier, methods, lead=lead) for lead in (1, 2)}
    write_split(OUT / f"fa_table_{args.tag}", provenance(extra={"methods": methods, "n_tried": n_tried}), results)
    if args.append_progress:
        block = ["", f"### {args.append_progress}", ""]
        for lead in (1, 2):
            shown = [m for m in (args.progress_methods or args.methods).split(",") if m]
            block += fa_markdown(results[f"lead{lead}"], shown, lead=lead, n_tried=n_tried)
        path = Path(RESEARCH_DIR) / "progress.md"
        with path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write("\n".join(block) + "\n")


if __name__ == "__main__":
    main()
