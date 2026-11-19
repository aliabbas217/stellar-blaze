"""C6 learner: TabPFN v2 as an in-context classifier of the danger hour (research venv, CUDA).

Reads the context rows (at most 10,000: the published row limit of the v2 checkpoint) and the test rows that
``stage2_c6`` exported, fits ``TabPFNClassifier.create_default_for_version(ModelVersion.V2)`` (the checkpoint whose
weights carry the Prior Labs License, Apache 2.0 with an attribution clause; the v2.5 to v3.5 checkpoints are
non-commercial and are NOT used) and writes P(danger) for the test rows.
"""

# mypy: disable-error-code="import-not-found,misc"
# (torch and tabpfn live in the research venv, not in the repo-compatible one)
import argparse
import json
import time
from pathlib import Path

import numpy as np
from tabpfn import TabPFNClassifier
from tabpfn.constants import ModelVersion

CHUNK = 4000


def main() -> None:
    """Fit on the context rows, predict the test rows in chunks, write ``p`` and a small diagnostics file."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("npz")
    parser.add_argument("out")
    args = parser.parse_args()
    data = np.load(args.npz)
    started = time.time()
    clf = TabPFNClassifier.create_default_for_version(ModelVersion.V2, device="cuda", random_state=20261119)
    clf.fit(data["x_ctx"], data["y_ctx"])
    probabilities = np.concatenate(
        [clf.predict_proba(data["x_test"][i : i + CHUNK])[:, 1] for i in range(0, data["x_test"].shape[0], CHUNK)]
    )
    np.save(args.out, probabilities)
    Path(args.out + ".json").write_text(
        json.dumps(
            {
                "context_rows": int(data["x_ctx"].shape[0]),
                "test_rows": int(data["x_test"].shape[0]),
                "seconds": time.time() - started,
                "model_path": str(getattr(clf, "model_path", "")),
            }
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
