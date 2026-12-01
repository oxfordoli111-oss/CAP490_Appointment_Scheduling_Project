"""Score bookings with the saved logistic regression model.

The model is stored as plain JSON (intercept, one weight per feature, risk-band cut-offs), so it
loads on any computer without depending on the scikit-learn version used for training.
A score is a *prediction*: it never books, cancels or blocks an appointment.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

import config
from machine_learning.features import FEATURE_NAMES, PLAIN_REASON, build_matrix


class NoShowModel:
    def __init__(self, spec: dict):
        if spec.get("features") != FEATURE_NAMES:
            raise ValueError("model file does not match the current feature list; retrain the model")
        self.spec = spec
        self.version = spec["version"]
        self.intercept = float(spec["intercept"])
        self.weights = np.array([spec["coefficients"][f] for f in FEATURE_NAMES], dtype=float)
        self.means = np.array([spec["feature_means"][f] for f in FEATURE_NAMES], dtype=float)
        self.high_cut = float(spec["bands"]["high_from"])
        self.medium_cut = float(spec["bands"]["medium_from"])

    @classmethod
    def load(cls, path: Path | str | None = None) -> "NoShowModel":
        return cls(json.loads(Path(path or config.MODEL_PATH).read_text(encoding="utf-8")))

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        x = build_matrix(df).to_numpy()
        return 1.0 / (1.0 + np.exp(-(self.intercept + x @ self.weights)))

    def band(self, risk: float) -> str:
        return "High" if risk >= self.high_cut else "Medium" if risk >= self.medium_cut else "Low"

    def reasons(self, df: pd.DataFrame, top: int = 3) -> list[list[str]]:
        """Plain-language reasons: the features that push this booking's risk up the most,
        compared with an average booking. Gender is never shown as a reason."""
        x = build_matrix(df).to_numpy()
        contrib = (x - self.means) * self.weights
        out = []
        for row, xrow in zip(contrib, x):
            idx = [i for i in np.argsort(-row) if row[i] > 0.05 and FEATURE_NAMES[i] != "female"
                   and not (FEATURE_NAMES[i] != "prior_visits" and xrow[i] == 0)]
            out.append([PLAIN_REASON[FEATURE_NAMES[i]] for i in idx[:top]] or ["No strong risk factors"])
        return out

    def score(self, df: pd.DataFrame) -> pd.DataFrame:
        risk = self.predict(df)
        return pd.DataFrame({"risk": risk, "risk_band": [self.band(r) for r in risk],
                             "reasons": ["; ".join(r) for r in self.reasons(df)]}, index=df.index)


@lru_cache(maxsize=4)
def get_model(path: str | None = None) -> NoShowModel:
    return NoShowModel.load(path)
