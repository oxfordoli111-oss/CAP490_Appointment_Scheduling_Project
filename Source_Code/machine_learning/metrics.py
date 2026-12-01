"""Evaluation helpers: discrimination, operating-point metrics, calibration and fairness."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score


def flag_top(scores: np.ndarray, share: float, seed: int = 7) -> np.ndarray:
    """Flag the highest `share` of scores; ties broken at random so the count is exact."""
    n = len(scores)
    k = int(round(n * share))
    rng = np.random.default_rng(seed)
    order = np.lexsort((rng.random(n), -np.asarray(scores)))
    flags = np.zeros(n, dtype=bool)
    flags[order[:k]] = True
    return flags


def operating_point(y: np.ndarray, scores: np.ndarray, share: float = 0.25) -> dict:
    y = np.asarray(y).astype(int)
    f = flag_top(scores, share)
    tp = int((f & (y == 1)).sum()); fp = int((f & (y == 0)).sum())
    fn = int((~f & (y == 1)).sum()); tn = int((~f & (y == 0)).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"share_contacted": share, "precision": precision, "recall": recall, "f1": f1,
            "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn}}


def calibration_table(y: np.ndarray, p: np.ndarray, bins: int = 5) -> list[dict]:
    """Average predicted risk vs actual no-show rate within equal-sized risk groups."""
    order = np.argsort(p)
    out = []
    for i, idx in enumerate(np.array_split(order, bins)):
        out.append({"group": i + 1, "n": int(len(idx)), "mean_predicted": float(np.mean(p[idx])),
                    "actual_rate": float(np.mean(np.asarray(y)[idx]))})
    return out


def full_report(y: np.ndarray, p: np.ndarray, share: float = 0.25) -> dict:
    y = np.asarray(y).astype(int)
    return {"n": int(len(y)), "base_rate": float(y.mean()),
            "roc_auc": float(roc_auc_score(y, p)), "pr_auc": float(average_precision_score(y, p)),
            "brier": float(brier_score_loss(y, np.clip(p, 0, 1))) if p.min() >= 0 and p.max() <= 1 else None,
            "mean_predicted": float(np.mean(p)),
            "at_operating_point": operating_point(y, p, share),
            "calibration": calibration_table(y, p) if p.min() >= 0 and p.max() <= 1 else None}


def fairness_table(df: pd.DataFrame, group_col: str, y_col: str = "y", flag_col: str = "flag") -> list[dict]:
    """Per group: flag rate, recall (share of the group's no-shows that were flagged), precision."""
    out = []
    for g, part in df.groupby(group_col, observed=True):
        pos = part[y_col] == 1
        flagged = part[flag_col]
        out.append({"group": str(g), "n": int(len(part)), "no_show_rate": float(pos.mean()),
                    "flag_rate": float(flagged.mean()),
                    "recall": float((flagged & pos).sum() / pos.sum()) if pos.sum() else None,
                    "precision": float((flagged & pos).sum() / flagged.sum()) if flagged.sum() else None})
    return out
