"""Paths, constants, logging and the provenance block shared by every v2 experiment.

The gold pair file is read here by the experiments' own reader (ADR 0070 makes 2026 a development fold for v2;
``stellar_blaze.ml.data.load_dev_pairs`` refuses 2026 and ``load_test_pairs`` is behind the pre-registered gate, which
this work neither opens nor needs). The file is hashed before any row is read, and the hash goes into every result
file.
"""

import hashlib
import importlib.metadata
import json
import os
import platform
import shutil
import subprocess
import sys
from collections.abc import Collection, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import polars as pl

from stellar_blaze.domain.forecast.grid import MODEL_LEADS, MODELLED_HOURS_UTC
from stellar_blaze.domain.weather.models import NwpModel
from stellar_blaze.domain.weather.schemas import GOLD_PAIRS_SCHEMA, conform

__all__ = [
    "ALL_SUMMERS",
    "BOOTSTRAP_BLOCK_DAYS",
    "BOOTSTRAP_REPLICATES",
    "BOOTSTRAP_SEED",
    "DANGER_MARGIN_NOTE",
    "HEADLINE_LEADS",
    "REPO_ROOT",
    "RESEARCH_DIR",
    "SCORED_LEADS",
    "SEASON_END",
    "SEASON_START",
    "STATIONS_ORDER",
    "WORKING_HOURS_UTC",
    "data_dir",
    "file_sha256",
    "load_pairs",
    "log",
    "provenance",
    "write_json",
]

REPO_ROOT: Final = Path(__file__).resolve().parents[3]
RESEARCH_DIR: Final = Path(os.environ.get("SB_V2_RESEARCH_DIR", r"D:\dev\_research\model-v2"))

ALL_SUMMERS: Final[tuple[int, ...]] = (2024, 2025, 2026)
SEASON_START: Final = (5, 15)
SEASON_END: Final = (9, 30)
WORKING_HOURS_UTC: Final = range(6, 15)
"""Working daytime, 06:00-14:59 UTC (10:00-18:59 GST), as the scoreboards define it."""
HEADLINE_LEADS: Final[tuple[int, ...]] = (1, 2)
SCORED_LEADS: Final[tuple[int, ...]] = (1, 2, 3)
STATIONS_ORDER: Final[tuple[str, ...]] = ("OMAA", "OMAD", "OMAL", "OMDB", "OMDW", "OMFJ", "OMRK", "OMSJ")

BOOTSTRAP_BLOCK_DAYS: Final = 7
BOOTSTRAP_REPLICATES: Final = 2000
BOOTSTRAP_SEED: Final = 20261119
"""The v2 bootstrap seed fixed by the brief (the pre-registered v1 seed was 20261112)."""

DANGER_MARGIN_NOTE: Final = "truth danger = effective TWL (margin 7 W/m2, withdrawal off) in the High or Red zone"

_IFS: Final = NwpModel.ECMWF_IFS025.value
_GFS: Final = NwpModel.GFS_SEAMLESS.value
_AIFS: Final = NwpModel.ECMWF_AIFS025.value


def log(message: str) -> None:
    """One progress line on stderr (the experiments are scripts; ``print`` is banned by the lint rules)."""
    sys.stderr.write(f"[{datetime.now(UTC):%H:%M:%S}] {message}\n")
    sys.stderr.flush()


def data_dir() -> Path:
    """``SB_DATA_DIR`` (read-only for these experiments).

    Raises:
        RuntimeError: The variable is not set.
    """
    value = os.environ.get("SB_DATA_DIR")
    if not value:
        raise RuntimeError("SB_DATA_DIR is not set (D:\\dev\\sb-task11-run\\data for this work)")
    return Path(value)


def file_sha256(path: Path) -> str:
    """SHA-256 of a file's bytes."""
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def load_pairs(
    path: Path | None = None,
    *,
    summers: Collection[int] = ALL_SUMMERS,
    models: Collection[str] = (_IFS, _GFS),
) -> pl.DataFrame:
    """Gold rows of ``summers`` and ``models`` at the modelled leads (1-7) and hours (02-15 UTC).

    The filter runs inside the lazy scan and is checked again after the collect (polars #30655).

    Raises:
        ValueError: The collected frame holds a summer or a model that was not asked for.
    """
    source = path or (data_dir() / "gold" / "pairs.parquet")
    lazy = pl.scan_parquet(source, glob=False).filter(
        pl.col("summer").is_in(sorted(summers))
        & pl.col("lead_days").is_in(list(MODEL_LEADS))
        & pl.col("hour_utc").is_in(list(MODELLED_HOURS_UTC))
        & pl.col("model").is_in(sorted(models))
    )
    frame = conform(lazy.collect(), GOLD_PAIRS_SCHEMA)
    stray_summers = {int(s) for s in frame["summer"].unique().to_list()} - set(summers)
    stray_models = {str(m) for m in frame["model"].unique().to_list()} - set(models)
    if stray_summers or stray_models:
        raise ValueError(
            f"the scan returned summers {sorted(stray_summers)} / models {sorted(stray_models)} not asked for"
        )
    return frame


def _git(*args: str) -> str:
    git = shutil.which("git")
    if git is None:
        return "unknown"
    try:
        done = subprocess.run(  # noqa: S603 - fixed argv, no shell, read-only query
            [git, *args], cwd=REPO_ROOT, capture_output=True, text=True, check=True, timeout=60
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return done.stdout.strip()


def provenance(*, seed: int | None = None, extra: Mapping[str, object] | None = None) -> dict[str, object]:
    """The provenance block of a result file: git, data hash, seed, library versions, clock and the honest label."""
    path = data_dir() / "gold" / "pairs.parquet"
    versions: dict[str, str] = {}
    for name in ("lightgbm", "numpy", "polars", "scipy", "scikit-learn", "scoringrules", "torch", "tabpfn", "catboost"):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            continue
    block: dict[str, object] = {
        "label": "development, leave-one-summer-out; not pre-registered; N candidates tried (see plan and bake-off)",
        "git_sha": _git("rev-parse", "HEAD"),
        "git_dirty": bool(_git("status", "--porcelain")),
        "gold_sha256": file_sha256(path),
        "seed": BOOTSTRAP_SEED if seed is None else seed,
        "library_versions": versions,
        "python": platform.python_version(),
        "generated_at": datetime.now(UTC).isoformat(),
        "script": Path(sys.argv[0]).name if sys.argv and sys.argv[0] else "unknown",
    }
    if extra:
        block.update(extra)
    return block


def write_json(path: Path, payload: Mapping[str, object]) -> None:
    """Write ``payload`` as sorted, indented UTF-8 JSON (LF line ends), creating the directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1, sort_keys=True, default=float) + "\n", encoding="utf-8", newline="\n")
