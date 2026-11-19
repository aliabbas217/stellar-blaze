"""C5 learner: a multi-output quantile network (torch, CUDA), five seeds, early stopping on an inner time block.

Runs in the research venv (torch, numpy only); it reads the matrices ``variant_nn.export_fold`` wrote and writes error
quantile grids ``(n, 3, 19)`` (T, Td and wind; truth minus forecast; sorted along the 19 levels) for the calibration
and test rows. Everything after the learner (conformal offsets, copulas, joint samples, TWL) happens in the repo venv.

Design, fixed before any fold was scored: inputs are the C3 features standardized on the fit rows (NaN filled with the
mean, plus a missing-indicator column for every feature that has a NaN), a 4-dimensional station embedding, two hidden
layers (128, 64) with SiLU and dropout 0.1, and 57 outputs: per target a median and eight positive increments up and
eight down (softplus, cumulated), so the 19 quantiles never cross. Loss: pinball loss over the 19 levels, each target
scaled by its standard deviation on the fit rows. AdamW (learning rate 2e-3, weight decay 1e-4), batches of 4,096, at
most 80 epochs, patience 8 on the validation block (fit rows of 8 to 28 August of each summer, which are not trained
on). The final grid is the mean of the five seeds' quantiles (Vincentization).
"""

# mypy: disable-error-code="import-not-found,misc"
# (torch and tabpfn live in the research venv, not in the repo-compatible one)
import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch
from torch import nn

LEVELS = torch.tensor([round(0.05 * k, 2) for k in range(1, 20)], dtype=torch.float32)
SEEDS = (20261119, 20261120, 20261121, 20261122, 20261123)


class QuantileNet(nn.Module):
    """MLP with a station embedding and a non-crossing 19-quantile head per target."""

    def __init__(self, n_in: int, n_stations: int) -> None:
        super().__init__()
        self.embedding = nn.Embedding(n_stations, 4)
        self.trunk = nn.Sequential(
            nn.Linear(n_in + 4, 128), nn.SiLU(), nn.Dropout(0.1), nn.Linear(128, 64), nn.SiLU(), nn.Dropout(0.1)
        )
        self.head = nn.Linear(64, 3 * 19)

    def forward(self, x: torch.Tensor, station: torch.Tensor) -> torch.Tensor:
        h = self.trunk(torch.cat([x, self.embedding(station)], dim=1))
        o = self.head(h).view(-1, 3, 19)
        median = o[..., :1]
        up = torch.cumsum(nn.functional.softplus(o[..., 1:10]), dim=-1)
        down = torch.cumsum(nn.functional.softplus(o[..., 10:19]), dim=-1)
        return torch.cat([(median - down).flip(-1), median, median + up], dim=-1)


def pinball(pred: torch.Tensor, y: torch.Tensor, levels: torch.Tensor) -> torch.Tensor:
    """Mean pinball loss of ``pred`` ``(n, 3, 19)`` against ``y`` ``(n, 3)``; rows or targets with a NaN truth
    count 0."""
    valid = torch.isfinite(y)
    err = torch.where(valid, y, torch.zeros_like(y)).unsqueeze(-1) - pred
    loss = torch.maximum(levels * err, (levels - 1.0) * err) * valid.unsqueeze(-1)
    return loss.sum() / (valid.sum() * pred.shape[-1]).clamp(min=1)


def prepare(data: dict[str, np.ndarray]) -> tuple[dict[str, torch.Tensor], np.ndarray]:
    """Standardize on the fit rows, fill NaN, add missing indicators; return tensors on the GPU and the target
    scales."""
    fit = data["fit_x"]
    mean = np.nanmean(fit, axis=0)
    std = np.nanstd(fit, axis=0)
    std = np.where(std < 1e-6, 1.0, std)
    has_nan = np.isnan(fit).any(axis=0) | np.isnan(data["cal_x"]).any(axis=0) | np.isnan(data["test_x"]).any(axis=0)
    out: dict[str, torch.Tensor] = {}
    scale = np.nanstd(data["fit_y"], axis=0)
    for role in ("fit", "cal", "test"):
        x = data[f"{role}_x"]
        z = (x - mean) / std
        extra = np.isnan(x[:, has_nan]).astype(np.float64)
        z = np.concatenate([np.nan_to_num(z, nan=0.0), extra], axis=1)
        out[f"{role}_x"] = torch.tensor(z, dtype=torch.float32, device="cuda")
        out[f"{role}_s"] = torch.tensor(data[f"{role}_station"].astype(np.int64), device="cuda")
        out[f"{role}_y"] = torch.tensor(data[f"{role}_y"] / scale, dtype=torch.float32, device="cuda")
    return out, scale


def train_seed(
    t: dict[str, torch.Tensor], val: np.ndarray, n_stations: int, seed: int
) -> tuple[nn.Module, dict[str, float]]:
    """Train one network; returns it (best validation epoch restored) and its diagnostics."""
    torch.manual_seed(seed)
    gen = torch.Generator(device="cuda").manual_seed(seed)
    levels = LEVELS.to("cuda")
    train_idx = torch.tensor(np.flatnonzero(~val), device="cuda")
    val_idx = torch.tensor(np.flatnonzero(val), device="cuda")
    net = QuantileNet(t["fit_x"].shape[1], n_stations).to("cuda")
    opt = torch.optim.AdamW(net.parameters(), lr=2e-3, weight_decay=1e-4)
    best, best_state, bad, epochs_run = float("inf"), None, 0, 0
    for epoch in range(80):
        net.train()
        order = train_idx[torch.randperm(train_idx.numel(), device="cuda", generator=gen)]
        for start in range(0, order.numel(), 4096):
            b = order[start : start + 4096]
            opt.zero_grad(set_to_none=True)
            loss = pinball(net(t["fit_x"][b], t["fit_s"][b]), t["fit_y"][b], levels)
            loss.backward()
            opt.step()
        net.eval()
        with torch.no_grad():
            v = float(pinball(net(t["fit_x"][val_idx], t["fit_s"][val_idx]), t["fit_y"][val_idx], levels))
        epochs_run = epoch + 1
        if v < best - 1e-5:
            best, bad = v, 0
            best_state = {k: p.detach().clone() for k, p in net.state_dict().items()}
        else:
            bad += 1
            if bad >= 8:
                break
    if best_state is not None:
        net.load_state_dict(best_state)
    net.eval()
    return net, {"best_val_pinball": best, "epochs": float(epochs_run)}


def predict(net: nn.Module, x: torch.Tensor, s: torch.Tensor) -> np.ndarray:
    with torch.no_grad():
        return np.asarray(
            torch.cat([net(x[i : i + 16384], s[i : i + 16384]) for i in range(0, x.shape[0], 16384)]).cpu()
        )


def main() -> None:
    """Train five seeds on the exported fold and write the averaged grids and diagnostics."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("npz")
    parser.add_argument("out")
    args = parser.parse_args()
    raw = np.load(args.npz)
    data = {k: raw[k] for k in raw.files}
    t, scale = prepare(data)
    started = time.time()
    n_stations = int(data["n_stations"])
    cal_sum = np.zeros((t["cal_x"].shape[0], 3, 19))
    test_sum = np.zeros((t["test_x"].shape[0], 3, 19))
    diag: list[dict[str, float]] = []
    for seed in SEEDS:
        net, d = train_seed(t, data["val"].astype(bool), n_stations, seed)
        cal_sum += predict(net, t["cal_x"], t["cal_s"]) * scale[None, :, None]
        test_sum += predict(net, t["test_x"], t["test_s"]) * scale[None, :, None]
        diag.append(d)
    cal, test = np.sort(cal_sum / len(SEEDS), axis=-1), np.sort(test_sum / len(SEEDS), axis=-1)
    np.savez_compressed(args.out, cal=cal, test=test)
    Path(args.out + ".json").write_text(
        json.dumps(
            {
                "seeds": list(SEEDS),
                "per_seed": diag,
                "seconds": time.time() - started,
                "device": torch.cuda.get_device_name(0),
            }
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
