"""Guard: numbers-extended.json must contain every entry of numbers.json unchanged (it only adds development entries).

    python -I check_ledger_extension.py ../numbers.json ../numbers-extended.json

The 2026 ledger numbers.json is built from the committed 2026 result files and is never edited by hand. The extended
ledger adds the development slots (dev.*) and the current-history commit; templates render and lint against it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    base = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["entries"]
    ext = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))["entries"]
    bad = [k for k in base if ext.get(k) != base[k]]
    if bad:
        print(
            f"extended ledger disagrees with the base ledger on {len(bad)} entries, e.g. {bad[:3]}"
        )
        return 1
    print(
        f"extended ledger ok: {len(ext)} entries = {len(base)} base + {len(ext) - len(base)} added"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
