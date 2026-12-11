"""PyTorch tabular autoencoder trained on legitimate transactions for reconstruction error e(x)."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset


class TabularAutoencoder(nn.Module):
    """Symmetric MLP autoencoder for tabular anomaly/reconstruction error."""

    def __init__(self, in_dim: int, hidden_dims: Sequence[int] = (64, 32, 16)) -> None:
        super().__init__()
        enc_layers: list[nn.Module] = []
        prev = in_dim
        for h in hidden_dims:
            enc_layers.extend([nn.Linear(prev, h), nn.LayerNorm(h), nn.SiLU()])
            prev = h
        self.encoder = nn.Sequential(*enc_layers)

        dec_layers: list[nn.Module] = []
        rev = list(reversed(hidden_dims[:-1])) + [in_dim]
        for idx, h in enumerate(rev):
            dec_layers.append(nn.Linear(prev, h))
            if idx < len(rev) - 1:
                dec_layers.extend([nn.LayerNorm(h), nn.SiLU()])
            prev = h
        self.decoder = nn.Sequential(*dec_layers)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.decoder(self.encoder(x))

    @torch.no_grad()
    def reconstruction_error(self, X: np.ndarray, batch_size: int = 2048) -> np.ndarray:
        """Compute per-row MSE reconstruction error e(x)."""
        self.eval()
        device = next(self.parameters()).device
        errs = np.empty(len(X), dtype=np.float32)
        for start in range(0, len(X), batch_size):
            xb = torch.as_tensor(X[start : start + batch_size], dtype=torch.float32, device=device)
            recon = self(xb)
            mse = torch.mean((recon - xb) ** 2, dim=1)
            errs[start : start + batch_size] = mse.cpu().numpy()
        return errs


def train_autoencoder(
    X_train: np.ndarray,
    y_train: np.ndarray,
    hidden_dims: Sequence[int] = (64, 32, 16),
    epochs: int = 30,
    batch_size: int = 512,
    lr: float = 1e-3,
    seed: int = 0,
) -> TabularAutoencoder:
    """Train autoencoder strictly on legitimate (y_train == 0) rows."""
    torch.manual_seed(seed)
    np.random.seed(seed)

    legit_X = X_train[y_train == 0].astype(np.float32)
    device = torch.device("cpu")
    model = TabularAutoencoder(in_dim=X_train.shape[1], hidden_dims=hidden_dims).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    loss_fn = nn.MSELoss()

    ds = TensorDataset(torch.from_numpy(legit_X))
    loader = DataLoader(ds, batch_size=batch_size, shuffle=True, drop_last=False)

    model.train()
    for _ in range(epochs):
        for (xb,) in loader:
            xb = xb.to(device)
            optimizer.zero_grad(set_to_none=True)
            loss = loss_fn(model(xb), xb)
            loss.backward()
            optimizer.step()

    model.eval()
    return model
