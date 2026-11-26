"""Scan the production dependency licences and write `facts.json` for the numbers ledger.

    python -I scan_licences.py --backend D:/dev/stellar-blaze-int/backend --frontend D:/dev/stellar-blaze-f1/frontend --out ..

The backend scan walks the production closure of `pyproject.toml` through the installed environment. The frontend
scan reads the direct production dependencies' own `package.json`. Re-run after the Wednesday freeze and after any
late dependency bump; the image-level scan (trivy, `--scanners license`) supersedes this one for what ships.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

PERMISSIVE = re.compile(
    r"MIT|Apache|BSD|ISC|PSF|MPL|0BSD|Zlib|CC0|Python Software Foundation",
    re.IGNORECASE,
)
COPYLEFT = re.compile(r"(?<!L)GPL|AGPL|SSPL|CC-BY-NC|UNKNOWN", re.IGNORECASE)

BACKEND_PROBE = r"""
import importlib.metadata as md, json, re, tomllib, pathlib
pp = tomllib.loads(pathlib.Path("pyproject.toml").read_text(encoding="utf-8"))
norm = lambda s: re.split(r"[<>=!~;\[ (]", s, maxsplit=1)[0].lower().replace("_", "-")
direct = [norm(d) for d in pp["project"]["dependencies"]]
dists = {norm(d.metadata["Name"]): d for d in md.distributions()}
seen, stack = set(), list(direct)
while stack:
    n = stack.pop()
    if n in seen or n not in dists:
        continue
    seen.add(n)
    for r in dists[n].requires or []:
        if "extra ==" not in r:
            stack.append(norm(r))
def lic(d):
    m = d.metadata
    e = m.get("License-Expression")
    if e:
        return e
    l = m.get("License")
    if l and len(l) < 60 and "\n" not in l:
        return l
    cl = [c.split("::")[-1].strip() for c in m.get_all("Classifier") or [] if c.startswith("License ::")]
    return "; ".join(cl) if cl else "UNKNOWN"
print(json.dumps({"direct": len(direct), "closure": len(seen), "licences": {n: lic(dists[n]) for n in sorted(seen)}}))
"""


def backend(root: Path) -> dict[str, object]:
    py = root / ".venv" / "Scripts" / "python.exe"
    if not py.exists():
        py = root / ".venv" / "bin" / "python"
    out = subprocess.run(
        [str(py), "-I", "-c", BACKEND_PROBE],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    d = json.loads(out)
    lic = d["licences"]
    return {
        "direct": d["direct"],
        "closure": d["closure"],
        "mpl": sum(1 for v in lic.values() if "MPL" in v),
        "copyleft_or_unknown": [k for k, v in lic.items() if COPYLEFT.search(v)],
        "permissive_only": all(PERMISSIVE.search(v) for v in lic.values()),
    }


def frontend(root: Path) -> dict[str, object]:
    pkg = json.loads((root / "package.json").read_text(encoding="utf-8"))
    deps = sorted(pkg.get("dependencies", {}))
    licences: dict[str, str] = {}
    for d in deps:
        p = root / "node_modules" / d / "package.json"
        licences[d] = (
            str(json.loads(p.read_text(encoding="utf-8")).get("license", "UNKNOWN"))
            if p.exists()
            else "UNKNOWN"
        )
    return {
        "direct": len(deps),
        "copyleft_or_unknown": [k for k, v in licences.items() if COPYLEFT.search(v)],
        "permissive_only": all(PERMISSIVE.search(v) for v in licences.values()),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", required=True, type=Path)
    ap.add_argument("--frontend", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    be, fe = backend(a.backend), frontend(a.frontend)
    facts = {
        "scope": "direct and, for the backend, transitive production dependencies; the image-level scan supersedes this at freeze",
        "backend": be,
        "frontend": fe,
    }
    (a.out / "facts.json").write_text(
        json.dumps(facts, indent=1) + "\n", encoding="utf-8"
    )
    print(json.dumps(facts))
    return (
        0
        if be["permissive_only"]
        and fe["permissive_only"]
        and not be["copyleft_or_unknown"]
        and not fe["copyleft_or_unknown"]
        else 1
    )


if __name__ == "__main__":
    sys.exit(main())
