"""Fraud-aware SupCon + reconstruction encoder (d -> k in [0, pi]^k) and PCA baseline."""

from __future__ import annotations

import numpy as np
import torch
from sklearn.decomposition import PCA
from torch import nn
from torch.utils.data import DataLoader, TensorDataset


class SupConEncoderNet(nn.Module):
    """MLP encoder mapping d features into k latents in [0, pi]^k + reconstruction head."""

    def __init__(self, in_dim: int, k: int = 8, hidden_dim: int = 64) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.SiLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.SiLU(),
            nn.Linear(hidden_dim, k),
        )
        self.decoder = nn.Sequential(
            nn.Linear(k, hidden_dim),
            nn.SiLU(),
            nn.Linear(hidden_dim, in_dim),
        )

    def encode(self, x: torch.Tensor) -> torch.Tensor:
        # Map into [0, pi]^k via sigmoid * pi
        return torch.sigmoid(self.net(x)) * np.pi

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        z = self.encode(x)
        x_hat = self.decoder(z)
        return z, x_hat


def _supcon_loss(z: torch.Tensor, y: torch.Tensor, temperature: float = 0.1) -> torch.Tensor:
    """Supervised contrastive loss on normalized latent vectors."""
    z_norm = nn.functional.normalize(z, dim=1)
    sim = (z_norm @ z_norm.T) / temperature
    n = z.shape[0]
    mask_self = torch.eye(n, dtype=torch.bool, device=z.device)
    y_col = y.view(-1, 1)
    pos_mask = (y_col == y_col.T) & (~mask_self)

    # Numerically stable log-softmax excluding self
    sim_masked = sim.masked_fill(mask_self, -1e9)
    log_prob = sim_masked - torch.logsumexp(sim_masked, dim=1, keepdim=True)

    pos_counts = pos_mask.sum(dim=1)
    valid = pos_counts > 0
    if not torch.any(valid):
        return torch.tensor(0.0, device=z.device)
    mean_log_prob_pos = (pos_mask.float() * log_prob).sum(dim=1)[valid] / pos_counts[valid]
    return -mean_log_prob_pos.mean()


class FraudAwareEncoder:
    """SupCon + reconstruction encoder producing angle-ready latents in [0, pi]^k."""

    def __init__(self, k: int = 8, supcon_weight: float = 0.5, temperature: float = 0.1) -> None:
        self.k = k
        self.supcon_weight = supcon_weight
        self.temperature = temperature
        self.model: SupConEncoderNet | None = None

    def fit(
        self,
        X: np.ndarray,
        y: np.ndarray,
        epochs: int = 40,
        batch_size: int = 128,
        lr: float = 1e-3,
        seed: int = 0,
    ) -> FraudAwareEncoder:
        torch.manual_seed(seed)
        self.model = SupConEncoderNet(in_dim=X.shape[1], k=self.k)
        opt = torch.optim.AdamW(self.model.parameters(), lr=lr, weight_decay=1e-4)
        mse_fn = nn.MSELoss()

        ds = TensorDataset(
            torch.as_tensor(X, dtype=torch.float32),
            torch.as_tensor(y, dtype=torch.long),
        )
        loader = DataLoader(ds, batch_size=batch_size, shuffle=True, drop_last=False)

        self.model.train()
        for _ in range(epochs):
            for xb, yb in loader:
                opt.zero_grad(set_to_none=True)
                z, x_hat = self.model(xb)
                loss_rec = mse_fn(x_hat, xb)
                loss_sc = _supcon_loss(z, yb, temperature=self.temperature)
                loss = loss_rec + self.supcon_weight * loss_sc
                loss.backward()
                opt.step()
        self.model.eval()
        return self

    @torch.no_grad()
    def transform(self, X: np.ndarray) -> np.ndarray:
        if self.model is None:
            raise RuntimeError("FraudAwareEncoder must be fit before transform.")
        self.model.eval()
        xb = torch.as_tensor(X, dtype=torch.float32)
        return self.model.encode(xb).numpy().astype(np.float64)


class PCALatentEncoder:
    """PCA baseline reducer (Arm D) scaled to [0, pi]^k via min-max on train."""

    def __init__(self, k: int = 8) -> None:
        self.k = k
        self.pca = PCA(n_components=k, random_state=0)
        self._min: np.ndarray | None = None
        self._span: np.ndarray | None = None

    def fit(self, X: np.ndarray, y: np.ndarray | None = None) -> PCALatentEncoder:
        Z = self.pca.fit_transform(X)
        self._min = np.min(Z, axis=0)
        self._span = np.maximum(np.max(Z, axis=0) - self._min, 1e-8)
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        if self._min is None or self._span is None:
            raise RuntimeError("PCALatentEncoder must be fit before transform.")
        Z = self.pca.transform(X)
        Z_01 = np.clip((Z - self._min) / self._span, 0.0, 1.0)
        return Z_01 * np.pi
