"""Result files that fit the repository's 500 KB file limit: compact, rounded, split into numbered parts.

A report (frontier, calibration, CRPS, alerts) is one dictionary of results keyed by ``scope|lead|summers``. It is
written as ``<stem>.1.json``, ``<stem>.2.json`` ... each holding the provenance block and a share of the keys, every
part below ``MAX_BYTES`` of compact JSON with floats rounded to six significant digits (the intervals are bootstrap
percentiles: more digits would be noise). ``read_results`` puts the parts back together; it also reads a single
``<stem>.json``.
"""

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Final

__all__ = ["MAX_BYTES", "compact", "read_results", "write_split"]

MAX_BYTES: Final = 430_000


def compact(value: Any) -> Any:
    """``value`` with every float rounded to six significant digits (recursively)."""
    if isinstance(value, float):
        return float(f"{value:.6g}")
    if isinstance(value, dict):
        return {k: compact(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [compact(v) for v in value]
    return value


def _dump(document: Mapping[str, Any]) -> str:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"


def write_split(stem: Path, provenance: Mapping[str, Any], results: Mapping[str, Any]) -> list[Path]:
    """Write ``results`` as numbered parts of ``stem``; returns the paths. Old parts of the stem are removed first.

    Raises:
        ValueError: One key alone is larger than ``MAX_BYTES``.
    """
    stem.parent.mkdir(parents=True, exist_ok=True)
    for old in stem.parent.glob(f"{stem.name}.*.json"):
        old.unlink()
    rounded = compact(dict(results))
    base = len(_dump({"provenance": compact(dict(provenance)), "results": {}}))
    parts: list[dict[str, Any]] = [{}]
    size = base
    for key in sorted(rounded):
        item = len(json.dumps({key: rounded[key]}, sort_keys=True, separators=(",", ":"))) + 1
        if item + base > MAX_BYTES:
            raise ValueError(f"the result {key!r} alone is {item} bytes, above the {MAX_BYTES} byte limit")
        if size + item > MAX_BYTES and parts[-1]:
            parts.append({})
            size = base
        parts[-1][key] = rounded[key]
        size += item
    paths = []
    for number, part in enumerate(parts, start=1):
        path = stem.parent / f"{stem.name}.{number}.json"
        path.write_text(
            _dump({"provenance": compact(dict(provenance)), "part": number, "of": len(parts), "results": part}),
            encoding="utf-8",
            newline="\n",
        )
        paths.append(path)
    return paths


def read_results(stem: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """The ``(provenance, results)`` of a stem: the numbered parts joined, or a single ``<stem>.json``.

    Raises:
        FileNotFoundError: Neither the parts nor the single file exist.
    """
    parts = sorted(stem.parent.glob(f"{stem.name}.*.json"), key=lambda p: int(p.stem.rsplit(".", 1)[1]))
    if not parts:
        single = stem.parent / f"{stem.name}.json"
        document = json.loads(single.read_text(encoding="utf-8"))
        return dict(document["provenance"]), dict(document["results"])
    provenance: dict[str, Any] = {}
    results: dict[str, Any] = {}
    for path in parts:
        document = json.loads(path.read_text(encoding="utf-8"))
        provenance = provenance or dict(document["provenance"])
        results.update(document["results"])
    return provenance, results
