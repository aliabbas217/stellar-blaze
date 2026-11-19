"""The real danger-hour event and the scoring frame of the v2 bake-off, built with the product's own functions.

A truth danger hour is a worked hour whose truth effective TWL (margin 7 W/m2, then the ruleset's withdrawal switch,
as ``ml.scoreboards`` does for its headline cell) is in the High or Red zone; every hour carries its ban weight
(``ban_weights``: the non-ban fraction of the hour). The raw forecast goes through the same zone engine for C0 and for
the registered P2 policy. Nothing here invents a threshold: the zone edges, the margin and the weights are the frozen
ruleset's.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Final

import numpy as np
import polars as pl

from stellar_blaze.domain.config.runtime import EffectiveParams
from stellar_blaze.domain.risk.levels import Zone, ZoneEdges, zone_of
from stellar_blaze.domain.risk.twl_samples import effective_twl, withdrawal_limits
from stellar_blaze.domain.rules.ruleset import Ruleset
from stellar_blaze.ml.eval_inputs import frozen_params, load_frozen_ruleset
from stellar_blaze.ml.scoreboards import ban_weights
from stellar_blaze.ml.twl_rows import frozen_withdrawal, raw_twl, truth_raw_twl
from training.experiments.common import WORKING_HOURS_UTC

__all__ = ["FROZEN_RULESET_ID", "Frozen", "load_frozen", "scoring_frame"]

FROZEN_RULESET_ID: Final = "ae-heat-2026.1"


@dataclass(frozen=True)
class Frozen:
    """The frozen ruleset, its effective tunables and zone edges, as the 2026 scoring used them."""

    ruleset: Ruleset
    params: EffectiveParams
    edges: ZoneEdges
    ruleset_sha256: str


def load_frozen(rulesets_dir: Path) -> Frozen:
    """The released ruleset ``ae-heat-2026.1`` of ``rulesets_dir`` with its default tunables (margin 7, Red edge 85)."""
    loaded = load_frozen_ruleset(rulesets_dir, FROZEN_RULESET_ID)
    params = frozen_params(loaded)
    return Frozen(
        ruleset=loaded.ruleset,
        params=params,
        edges=ZoneEdges.from_ruleset(loaded.ruleset, params),
        ruleset_sha256=loaded.sha256,
    )


def _col(frame: pl.DataFrame, name: str) -> np.ndarray:
    return np.asarray(frame[name].cast(pl.Float64).fill_null(float("nan")).to_numpy(), dtype=np.float64)


def scoring_frame(gold_ifs: pl.DataFrame, frozen: Frozen, *, leads: tuple[int, ...] = (1, 2, 3)) -> pl.DataFrame:
    """One row per IFS station-hour-lead of working daytime with the truth event and the raw-forecast quantities.

    Columns: ``station``, ``summer``, ``valid_time``, ``lead_days``, ``day`` (UTC date), ``w`` (ban weight),
    ``truth_twl``, ``truth_t_c``, ``danger`` (truth High or Red; false where the truth is missing), ``truth_ok``,
    ``raw_twl`` (raw forecast TWL, no margin, no cap), ``raw_twl_eff`` (margin and the ruleset's withdrawal switch
    applied, as the P2 policy reads it), ``raw_wbgt_c`` (the raw IFS WBGT, null where the gold build rejected it),
    ``base_ok`` (truth, raw TWL and raw WBGT all finite and the hour worked: the rows every candidate is scored on).

    Raises:
        ValueError: ``gold_ifs`` holds a model other than IFS.
    """
    models = set(gold_ifs["model"].unique().to_list())
    if models != {"ecmwf_ifs025"}:
        raise ValueError(f"the scoring frame is built from IFS rows only, got models {sorted(models)}")
    frame = gold_ifs.filter(
        pl.col("lead_days").is_in(list(leads)) & pl.col("valid_time").dt.hour().is_in(list(WORKING_HOURS_UTC))
    ).sort("station", "lead_days", "valid_time")
    params, ruleset, edges = frozen.params, frozen.ruleset, frozen.edges
    truth = truth_raw_twl(frame)
    raw = raw_twl(frame, "fc_t_c", "fc_td_c", "fc_wind_ms", "fc_sw_wm2", "fc_direct_wm2", "fc_pressure_hpa")
    enabled = ruleset.twl_withdrawal.enabled
    truth_eff = effective_twl(
        truth,
        margin_w_m2=params.twl_margin_w_m2,
        withdrawal=frozen_withdrawal(ruleset) if enabled else None,
        t_c=_col(frame, "obs_t_c"),
        tnwb_c=None,
    )
    raw_eff = effective_twl(
        raw,
        margin_w_m2=params.twl_margin_w_m2,
        withdrawal=withdrawal_limits(ruleset),
        t_c=_col(frame, "fc_t_c"),
        tnwb_c=None,
    )
    truth_ok = np.isfinite(truth_eff)
    danger = np.asarray(zone_of(truth_eff, edges) >= int(Zone.HIGH), dtype=np.bool_) & truth_ok
    times = frame["valid_time"].unique().sort()
    weight_of = dict(zip(times.to_list(), ban_weights(times, ruleset).tolist(), strict=True))
    w = np.array([weight_of[t] for t in frame["valid_time"].to_list()], dtype=np.float64)
    wbgt = frame.select(
        pl.when(pl.col("wbgt_fc_reject") == 0)
        .then(pl.col("wbgt_fc_c").cast(pl.Float64).fill_nan(None))
        .otherwise(None)
        .fill_null(float("nan"))
        .alias("raw_wbgt_c")
    )["raw_wbgt_c"]
    raw_wbgt = np.asarray(wbgt.to_numpy(), dtype=np.float64)
    base_ok = truth_ok & np.isfinite(raw_eff) & np.isfinite(raw_wbgt) & (w > 0.0)
    return pl.DataFrame(
        {
            "station": frame["station"],
            "summer": frame["summer"].cast(pl.Int64),
            "valid_time": frame["valid_time"],
            "lead_days": frame["lead_days"].cast(pl.Int64),
            "day": frame["valid_time"].dt.date(),
            "w": w,
            "truth_twl": truth,
            "truth_t_c": _col(frame, "obs_t_c"),
            "danger": danger,
            "truth_ok": truth_ok,
            "raw_twl": raw,
            "raw_twl_eff": raw_eff,
            "raw_wbgt_c": raw_wbgt,
            "base_ok": base_ok,
        }
    )
