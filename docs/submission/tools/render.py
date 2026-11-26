"""Render a submission template by filling {{ledger.key}} slots from numbers.json.

    python -I render.py --ledger ../numbers.json TEMPLATE OUT

Slot syntax: {{key}}, {{key:fmt}}, {{key.lo:fmt}}, {{key.hi:fmt}} (the 95% interval ends), {{key.n:fmt}} (the count behind it).
Formats: int (thousands separators), s2 (two significant figures, for speech), d1 d2 d3 (fixed decimals), pct0 pct1 (x100), raw (text as is);
h12 (the first 12 characters of a hash); add a trailing "a" for the absolute value (d3a). An unknown key or a bad format stops the render.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

SLOT = re.compile(
    r"\{\{\s*([A-Za-z0-9_.]+?)(?:\.(lo|hi|n))?\s*(?::\s*([a-z0-9]+))?\s*\}\}"
)


def q(x: float, nd: int) -> Decimal:
    """Round half up on the shortest decimal form of x (never banker's rounding: 276.5 -> 277, 183.5 -> 184)."""
    return Decimal(repr(x)).quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP)


def fmt(v: Any, f: str | None, key: str) -> str:
    if f is None:
        if isinstance(v, str):
            return v
        if isinstance(v, int):
            return f"{v:,}"
        raise ValueError(
            f"slot {key}: a float needs an explicit format (int, d1, d2, d3, pct0, pct1)"
        )
    if f == "raw":
        return str(v)
    if (
        f == "h12"
    ):  # the first 12 characters of an identifier or hash, for display (the full value stays in the ledger and the report)
        return str(v)[:12]
    absolute = f.endswith("a") and f != "raw"
    core = f[:-1] if absolute else f
    x = abs(float(v)) if absolute else float(v)
    if core == "int":
        return f"{int(q(x, 0)):,}"
    if core == "s2":  # two significant figures, for spoken "about 250"
        if x == 0:
            return "0"
        d = 1 - math.floor(math.log10(abs(x)))
        r = q(x, d)
        return f"{int(r):,}" if d <= 0 else f"{r:.{d}f}"
    if core in ("d1", "d2", "d3"):
        return f"{q(x, int(core[1])):.{int(core[1])}f}"
    if core in ("pct0", "pct1"):
        return f"{q(x * 100, int(core[3])):.{int(core[3])}f}%"
    raise ValueError(f"slot {key}: unknown format '{f}'")


def render(text: str, entries: dict[str, dict[str, Any]]) -> str:
    def sub(m: re.Match[str]) -> str:
        key, end, f = m.group(1), m.group(2), m.group(3)
        if key not in entries:
            raise KeyError(f"unknown ledger key '{key}'")
        e = entries[key]
        if end:
            if end not in e or e[end] is None:
                raise KeyError(f"ledger key '{key}' has no {end}")
            return fmt(e[end], f, f"{key}.{end}")
        return fmt(e["value"], f, key)

    return SLOT.sub(sub, text)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", required=True, type=Path)
    ap.add_argument("template", type=Path)
    ap.add_argument("out", type=Path)
    a = ap.parse_args()
    entries = json.loads(a.ledger.read_text(encoding="utf-8"))["entries"]
    try:
        out = render(a.template.read_text(encoding="utf-8"), entries)
    except (KeyError, ValueError) as exc:
        print(f"RENDER FAILED: {exc}", file=sys.stderr)
        return 1
    a.out.write_text(out, encoding="utf-8", newline="")
    print(f"rendered {a.template.name} -> {a.out.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
