"""Classical front: PyTorch autoencoder, GBDT, isotonic calibrator, and band router."""

from resqfraud.classical.band import BandRouter, BandSpec, sweep_band_coverage
from resqfraud.classical.calibrate import IsotonicCalibrator, expected_calibration_error

try:
    from resqfraud.classical.autoencoder import TabularAutoencoder, train_autoencoder
except ImportError:  # Optional torch dependency omitted in lightweight serving builds
    TabularAutoencoder = None  # type: ignore[assignment,misc]
    train_autoencoder = None  # type: ignore[assignment]

__all__ = [
    "BandRouter",
    "BandSpec",
    "IsotonicCalibrator",
    "TabularAutoencoder",
    "expected_calibration_error",
    "sweep_band_coverage",
    "train_autoencoder",
]
