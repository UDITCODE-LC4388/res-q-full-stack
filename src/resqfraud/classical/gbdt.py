"""Classical GBDT front (LightGBM / XGBoost / HistGradientBoosting) with OOF & Optuna."""

from __future__ import annotations

from typing import Any

import numpy as np
import optuna
from sklearn.metrics import average_precision_score

from resqfraud.data.splits import rolling_origin_folds

optuna.logging.set_verbosity(optuna.logging.WARNING)


def _build_model(backend: str, params: dict[str, Any], scale_pos_weight: float, seed: int) -> Any:
    if backend in ("lightgbm", "auto"):
        try:
            import lightgbm as lgb

            return lgb.LGBMClassifier(
                random_state=seed,
                n_jobs=-1,
                verbose=-1,
                scale_pos_weight=scale_pos_weight,
                **params,
            )
        except OSError:
            backend = "histgb"
    if backend == "xgboost":
        try:
            import xgboost as xgb

            return xgb.XGBClassifier(
                random_state=seed,
                n_jobs=-1,
                eval_metric="aucpr",
                scale_pos_weight=scale_pos_weight,
                **params,
            )
        except Exception:
            backend = "histgb"
    from sklearn.ensemble import HistGradientBoostingClassifier

    return HistGradientBoostingClassifier(
        random_state=seed,
        class_weight="balanced",
        max_iter=params.get("max_iter", params.get("n_estimators", 200)),
        learning_rate=params.get("learning_rate", 0.05),
        max_leaf_nodes=params.get("max_leaf_nodes", params.get("num_leaves", 31)),
        min_samples_leaf=params.get("min_samples_leaf", params.get("min_child_samples", 20)),
        l2_regularization=params.get("l2_regularization", 0.0),
    )


def tune_gbdt_on_val(
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_val: np.ndarray,
    y_val: np.ndarray,
    backend: str = "histgb",
    n_trials: int = 30,
    seed: int = 0,
) -> dict[str, Any]:
    """Tune GBDT hyperparameters on validation PR-AUC (<= n_trials)."""
    # For very large datasets (>100k rows), tune on the most recent 100k train rows for speed,
    # then refit the best hyperparameters on 100% of X_train.
    if len(X_train) > 100_000:
        X_tune = X_train[-100_000:]
        y_tune = y_train[-100_000:]
    else:
        X_tune = X_train
        y_tune = y_train

    n_pos = max(1, int(np.sum(y_tune == 1)))
    n_neg = max(1, int(np.sum(y_tune == 0)))
    spw = min(50.0, float(n_neg / n_pos))

    def objective(trial: optuna.Trial) -> float:
        if backend == "histgb":
            params = {
                "max_iter": trial.suggest_int("max_iter", 100, 350),
                "learning_rate": trial.suggest_float("learning_rate", 0.02, 0.15, log=True),
                "max_leaf_nodes": trial.suggest_int("max_leaf_nodes", 15, 63),
                "min_samples_leaf": trial.suggest_int("min_samples_leaf", 20, 150),
                "l2_regularization": trial.suggest_float("l2_regularization", 1e-4, 10.0, log=True),
            }
        else:
            params = {
                "n_estimators": trial.suggest_int("n_estimators", 100, 500),
                "learning_rate": trial.suggest_float("learning_rate", 0.02, 0.15, log=True),
                "num_leaves": trial.suggest_int("num_leaves", 15, 63),
                "min_child_samples": trial.suggest_int("min_child_samples", 20, 150),
                "subsample": trial.suggest_float("subsample", 0.6, 1.0),
                "colsample_bytree": trial.suggest_float("colsample_bytree", 0.6, 1.0),
            }
            if backend == "xgboost":
                params["max_depth"] = trial.suggest_int("max_depth", 3, 8)
                params.pop("num_leaves", None)
                params.pop("min_child_samples", None)
        model = _build_model(backend, params, spw, seed)
        model.fit(X_tune, y_tune)
        preds = model.predict_proba(X_val)[:, 1]
        return float(average_precision_score(y_val, preds))

    study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=seed))
    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)
    return dict(study.best_params)


class ClassicalGBDTFront:
    """GBDT trained on [x, e(x)] with time-blocked OOF predictions and SHAP explanations."""

    def __init__(self, backend: str = "lightgbm", seed: int = 0) -> None:
        self.backend = backend
        self.seed = seed
        self.best_params: dict[str, Any] = {}
        self.model: Any = None
        self._explainer: Any = None

    def fit(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        times_train: np.ndarray,
        X_val: np.ndarray,
        y_val: np.ndarray,
        n_trials: int = 30,
        n_oof_blocks: int = 5,
        purge_gap_s: float = 3600.0,
    ) -> np.ndarray:
        """Tune on val, compute time-blocked OOF predictions on train, then fit full model.

        Returns out-of-fold raw probabilities for X_train (NaN where not covered by OOF).
        """
        if n_trials <= 0:
            self.best_params = {
                "max_iter": 100,
                "learning_rate": 0.08,
                "max_leaf_nodes": 31,
                "min_samples_leaf": 50,
                "l2_regularization": 1.0,
            }
        else:
            self.best_params = tune_gbdt_on_val(
                X_train, y_train, X_val, y_val, backend=self.backend, n_trials=n_trials, seed=self.seed
            )
        n_pos = max(1, int(np.sum(y_train == 1)))
        n_neg = max(1, int(np.sum(y_train == 0)))
        spw = min(50.0, float(n_neg / n_pos))

        oof_preds = np.full(len(X_train), np.nan, dtype=np.float64)
        for tr_idx, va_idx in rolling_origin_folds(
            times_train, n_blocks=n_oof_blocks, purge_gap_s=purge_gap_s
        ):
            if np.sum(y_train[tr_idx]) == 0:
                continue
            m = _build_model(self.backend, self.best_params, spw, self.seed)
            m.fit(X_train[tr_idx], y_train[tr_idx])
            oof_preds[va_idx] = m.predict_proba(X_train[va_idx])[:, 1]

        self.model = _build_model(self.backend, self.best_params, spw, self.seed)
        self.model.fit(X_train, y_train)
        return oof_preds

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        if self.model is None:
            raise RuntimeError("ClassicalGBDTFront must be fit before predict_proba.")
        return self.model.predict_proba(X)[:, 1]

    def top_shap_features(
        self,
        x_row: np.ndarray,
        feature_names: list[str],
        top_k: int = 5,
    ) -> list[dict[str, float | str]]:
        """Return top-K SHAP attributions for a single row (for API & dashboard)."""
        import shap

        if self._explainer is None:
            self._explainer = shap.TreeExplainer(self.model)
        sv = self._explainer.shap_values(x_row.reshape(1, -1))
        if isinstance(sv, list):
            sv = sv[1]
        vals = np.asarray(sv).reshape(-1)
        order = np.argsort(np.abs(vals))[::-1][:top_k]
        return [
            {"feature": feature_names[i], "shap_value": float(vals[i])}
            for i in order
        ]
