"""C2: C1 plus recalibration of P(High or Red), isotonic and beta, fitted only on nested out-of-fold predictions.

For the outer held-out summer ``s`` with training summers ``a`` and ``b``, the calibrator is fitted on the predictions
of the model trained on ``a`` alone for ``b`` and of the model trained on ``b`` alone for ``a`` (each scored on the
scored hours with their ban weights and the real danger label), never on ``s`` and never on in-sample predictions. The
map is then applied to C1's outer predictions for ``s``. Both maps are monotone, so they cannot add ranking skill;
they test whether the overstated probabilities are fixable cheaply.

Beta calibration (Kull, Silva Filho and Flach 2017) is the logistic regression of the event on ``ln p`` and ``-ln(1
- p)``; ``p`` is clipped to [0.001, 0.999]. A fitted map that is not monotone (a negative coefficient) is reported,
  not used.
"""

import argparse
from typing import Final

import numpy as np
import polars as pl
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

from training.experiments.common import log, provenance, write_json
from training.experiments.foldrun import CACHE, FOLDS, Context, FoldSpec, load_context, record_candidate, run_fold
from training.experiments.report import OUT, scoring_all

__all__ = ["main", "run_c2"]

_CLIP: Final = 1e-3
_KEYS: Final = ["station", "valid_time", "lead_days"]


def _beta_features(p: np.ndarray) -> np.ndarray:
    q = np.clip(p, _CLIP, 1.0 - _CLIP)
    return np.column_stack([np.log(q), -np.log1p(-q)])


def run_c2(ctx: Context) -> dict[str, object]:
    """Fit the nested calibrators for every outer fold and write the two per-row caches (``C2iso``, ``C2beta``)."""
    scoring = scoring_all(ctx).filter(pl.col("base_ok")).select(*_KEYS, "danger", "w")
    report: dict[str, object] = {}
    for outer in FOLDS:
        inner_parts = []
        for held in outer.train:
            trainer = tuple(s for s in outer.train if s != held)
            inner_parts.append(run_fold("C1", FoldSpec(held, trainer), ctx).select(*_KEYS, "p_high"))
        oof = (
            pl.concat(inner_parts)
            .join(scoring, on=_KEYS, how="inner", validate="1:1")
            .filter(pl.col("p_high").is_finite())
        )
        outer_rows = run_fold("C1", outer, ctx)
        iso_p = np.full(outer_rows.height, np.nan)
        beta_p = np.full(outer_rows.height, np.nan)
        lead = outer_rows["lead_days"].to_numpy()
        p_outer = outer_rows["p_high"].to_numpy().astype(np.float64)
        finite = np.isfinite(p_outer)
        coefficients: dict[str, object] = {}
        for ld in (1, 2, 3):
            part = oof.filter(pl.col("lead_days") == ld)
            p, y, w = (part[c].to_numpy().astype(np.float64) for c in ("p_high", "danger", "w"))
            iso = IsotonicRegression(y_min=0.0, y_max=1.0, increasing=True, out_of_bounds="clip").fit(
                p, y, sample_weight=w
            )
            beta = LogisticRegression(C=1e6, max_iter=2000).fit(_beta_features(p), y.astype(int), sample_weight=w)
            a, b = (float(c) for c in beta.coef_[0])
            monotone = a >= 0.0 and b >= 0.0
            coefficients[f"lead{ld}"] = {
                "a": a,
                "b": b,
                "c": float(beta.intercept_[0]),
                "monotone": monotone,
                "n_oof": part.height,
            }
            sel = finite & (lead == ld)
            iso_p[sel] = iso.predict(p_outer[sel])
            beta_p[sel] = beta.predict_proba(_beta_features(p_outer[sel]))[:, 1] if monotone else np.nan
        for tag, values in (("C2iso", iso_p), ("C2beta", beta_p)):
            path = CACHE / f"{tag}__{outer.held_out}__train{'-'.join(str(s) for s in outer.train)}.parquet"
            outer_rows.with_columns(pl.Series("p_high", values)).write_parquet(path)
        report[str(outer.held_out)] = coefficients
        log(f"C2 outer fold {outer.held_out}: calibrators fitted on {oof.height} nested OOF rows")
    record_candidate(
        "C2", "isotonic", "candidate", "C1 plus isotonic recalibration of P(High), nested OOF on the training summers"
    )
    record_candidate(
        "C2", "beta", "candidate", "C1 plus beta recalibration of P(High), nested OOF on the training summers"
    )
    return report


def main() -> None:
    """Run C2 and write ``stage1_c2_calibrators.json``."""
    argparse.ArgumentParser(description=__doc__).parse_args()
    ctx = load_context()
    report = run_c2(ctx)
    write_json(OUT / "stage1_c2_calibrators.json", {"provenance": provenance(), "calibrators": report})


if __name__ == "__main__":
    main()
