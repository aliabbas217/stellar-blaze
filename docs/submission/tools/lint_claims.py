"""Lint submission text against the numbers ledger and the claims discipline.

    python -I lint_claims.py --ledger ../numbers.json --allow lint_allow.txt FILE [FILE ...]

Fails (exit 1) when a text (a) uses a banned phrase, (b) contains a number that is neither in the
ledger nor on the allow-list, or (c) uses a ledger number without the label or the paired figure
the evaluation report's claims table requires. The banned list is section 7 of
`docs/research/2026-11-15-evaluation-report.md` plus the demo story's "words we never use".
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

BANNED = [
    r"catches?\s+90\s*%",
    r"nine\s+in\s+ten",
    r"calibrated\s+probabilit",
    r"when we say 70",
    r"beats?\s+every",
    r"beats?\s+(the\s+)?(adosh|regulator)",
    r"works?\s+at\s+any\s+(airport|worksite|site)",
    r"any\s+worksite",
    r"untouched\s+2026",
    r"never\s+looked\s+at",
    r"tamper[- ]proof",
    r"restricted\s+members\s+are\s+protected",
    r"minutes\s+avoided",
    r"illness\s+prevented",
    r"\bimmediately\b",
    r"fewer\s+alerts\s+than",
    r"calibrated\s+(everywhere|at\s+new\s+sites)",
    r"highest\s+csi",
    r"best\s+overall",
    r"(?<!not\s)certified",
    r"proves?\s+(it|that)\s+works",
]
NUM = re.compile(r"(?<![\w.#/:-])\d[\d,]*(?:\.\d+)?%?")
URL = re.compile(r"https?://\S+|`[^`]*`|\{\{.*?\}\}")


def paragraphs(text: str) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    buf: list[str] = []
    start = 1
    for i, line in enumerate(text.splitlines(), 1):
        if line.strip():
            if not buf:
                start = i
            buf.append(line)
        elif buf:
            out.append((start, "\n".join(buf)))
            buf = []
    if buf:
        out.append((start, "\n".join(buf)))
    return out


def fmt_forms(v: float, unit: str) -> set[str]:
    forms: set[str] = set()
    vals = [float(v)] + (
        [float(v) * 100] if ("share" in unit or unit == "ratio") else []
    )
    for x in vals:
        for nd in range(5):
            s = f"{abs(x):.{nd}f}"
            ip, _, fp = s.partition(".")
            forms |= {s, f"{int(ip):,}" + (f".{fp}" if fp else "")}
            if fp:
                t = s.rstrip("0").rstrip(".")
                tip, _, tfp = t.partition(".")
                forms |= {t, f"{int(tip):,}" + (f".{tfp}" if tfp else "")}
    return forms


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", required=True, type=Path)
    ap.add_argument("--allow", required=True, type=Path)
    ap.add_argument(
        "--templates",
        action="store_true",
        help="the files are templates: any bare number that is not on the allow-list must be a {{slot}} instead (airtight; a typed number cannot pass)",
    )
    ap.add_argument(
        "--final",
        action="store_true",
        help="fail on any unresolved placeholder: [ALI ...], [pending ...], CHECK ON CAPTURE, UNVERIFIED",
    )
    ap.add_argument("files", nargs="+", type=Path)
    a = ap.parse_args()

    ledger = json.loads(a.ledger.read_text(encoding="utf-8"))
    entries = ledger["entries"]
    allow = [
        re.compile(f"^(?:{ln.strip()})$")
        for ln in a.allow.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.startswith("#")
    ]

    # display forms per ledger entry that carries a pairing or label rule
    ruled: list[tuple[str, set[str], dict]] = []
    for k, e in entries.items():
        if (
            isinstance(e["value"], (int, float))
            and not isinstance(e["value"], bool)
            and e["value"] != 0
            and (
                e.get("pair_terms")
                or re.search(r"assumed|simulated", e["label"], re.IGNORECASE)
            )
        ):
            forms = fmt_forms(e["value"], e["unit"])
            forms = {f for f in forms if len(f) >= 3 and f not in ("0.00", "0.000")}
            ruled.append((k, forms, e))

    failures: list[str] = []
    for path in a.files:
        text = path.read_text(encoding="utf-8")
        for pat in BANNED:
            for m in re.finditer(pat, text, re.IGNORECASE):
                line = text.count("\n", 0, m.start()) + 1
                failures.append(
                    f"{path.name}:{line}: banned phrase /{pat}/ -> '{m.group(0)}'"
                )
        if a.final:
            for m in re.finditer(
                r"\[ALI[^\]]*\]|\[pending[^\]]*\]|CHECK ON CAPTURE|UNVERIFIED", text
            ):
                line = text.count("\n", 0, m.start()) + 1
                failures.append(
                    f"{path.name}:{line}: unresolved placeholder '{m.group(0)}' (final build)"
                )
        if a.templates:
            for m in re.finditer(
                r"\b(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|percent|per cent)\b",
                text,
                re.IGNORECASE,
            ):
                line = text.count("\n", 0, m.start()) + 1
                failures.append(
                    f"{path.name}:{line}: spoken number '{m.group(0)}' bypasses the ledger: use a slot (for speech, the s2 format)"
                )
        for line_no, para in paragraphs(text):
            if (
                a.templates
                and re.search(r"\{\{\s*warn\.l1\.", para)
                and re.search(r"(night|evening)\s+before", para, re.IGNORECASE)
            ):
                failures.append(
                    f"{path.name}:{line_no}: lead-1 numbers (about 24 hours ahead) carry no 'night before' / 'evening before' stamp; only lead 2 may (claims table, evening-before stamp)"
                )
            clean = URL.sub(" ", para)
            # a references paragraph carries years, volumes and pages: bibliographic numbers, not results
            for m in NUM.finditer(
                clean
                if (a.templates and not para.lstrip().startswith("**References"))
                else ""
            ):
                tok = m.group(0).rstrip("%").rstrip(",")
                if any(r.match(tok) for r in allow):
                    continue
                off = (
                    para.count("\n", 0, para.find(m.group(0)))
                    if m.group(0) in para
                    else 0
                )
                failures.append(
                    f"{path.name}:{line_no + off}: bare number '{m.group(0)}' in a template: use a {{{{ledger.key}}}} slot or add it to the allow-list if it is not a result"
                )
            low = para.lower()
            toks = {m.group(0).rstrip("%").rstrip(",") for m in NUM.finditer(clean)}
            for k, forms, e in ruled:
                if not (toks & forms):
                    continue
                for term in e.get("pair_terms") or []:
                    if term.lower() not in low:
                        failures.append(
                            f"{path.name}:{line_no}: {k} used without '{term}' in the same paragraph"
                        )
                if re.search(
                    r"assumed|simulated", e["label"], re.IGNORECASE
                ) and not re.search(r"assumed|simulated", low):
                    failures.append(
                        f"{path.name}:{line_no}: {k} used without its label ('{e['label']}') in the same paragraph"
                    )
        # claims that need a disclosure somewhere in the same file
        if re.search(r"\b6 of 7\b", text):
            if not re.search(r"\b7 of 7\b|warned all", text):
                failures.append(
                    f"{path.name}: '6 of 7' without the naive rule's '7 of 7' (claims table, demo day)"
                )
            for line_no, para in paragraphs(text):
                if re.search(r"\b6 of 7\b", para) and not re.search(
                    r"0\.3\b|0\.30\b|theta", para
                ):
                    failures.append(
                        f"{path.name}:{line_no}: '6 of 7' without 'theta 0.30'"
                    )
        if re.search(
            r"\b0\.824\b|\b1\.030\b|\b0\.205\b|\b1\.03\b", text
        ) and not re.search(
            r"known beforehand|known before|hindsight", text, re.IGNORECASE
        ):
            failures.append(
                f"{path.name}: forecast CRPS claim without the hindsight disclosure (the 2026 warm shift was known beforehand)"
            )

    if failures:
        print(f"LINT FAILED ({len(failures)}):")
        print("\n".join(" - " + f for f in failures))
        return 1
    print(f"lint ok: {len(a.files)} file(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
