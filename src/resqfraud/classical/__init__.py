"""Classical front: PyTorch autoencoder, GBDT, isotonic calibrator, and band router."""

from resqfraud.classical.autoencoder import TabularAutoencoder, train_autoencoder
from resqfraud.classical.band import BandRouter, BandSpec, sweep_band_coverage
from resqfraud.classical.calibrate import IsotonicCalibrator, expected_calibration_error

__all__ = [
    "BandRouter",
    "BandSpec",
    "IsotonicCalibrator",
    "TabularAutoencoder",
    "expected_calibration_error",
    "sweep_band_coverage",
    "train_autoencoder",
]
