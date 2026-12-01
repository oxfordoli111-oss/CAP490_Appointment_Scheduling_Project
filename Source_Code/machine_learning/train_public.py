"""Train and evaluate the no-show models on the public Medical Appointment No Shows data.

Run from the Source_Code folder:
    python -m machine_learning.train_public

What it does (time-based, no future information used):
  * train:       29 Apr - 24 May 2016
  * calibration: 25 May - 31 May 2016 (used only to correct the average risk level)
  * test:         1 Jun -  8 Jun 2016 (26,368 appointments, never seen during training)
Compares a no-ML rule, logistic regression, decision tree, random forest, gradient boosting
and (if installed) XGBoost. Writes machine_learning/reports/model_report.json and model_card.md,
and saves the deployed logistic regression model as JSON.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier

import config
from machine_learning.features import FEATURE_NAMES, age_band_label, build_matrix
from machine_learning.metrics import fairness_table, flag_top, full_report

REPORT_DIR = Path(__file__).with_name("reports")
CAL_START, TEST_START = pd.Timestamp("2016-05-25"), pd.Timestamp("2016-06-01")
SHARE = config.CONTACT_SHARE
SEED = 7


def load_public(path: Path | str | None = None) -> pd.DataFrame:
    df = pd.read_csv(path or config.PUBLIC_DATA_PATH)
    df["appointment_date"] = pd.to_datetime(df["appointment_date"])
    df["weekday"] = df["appointment_date"].dt.day_name()
    df["age_band"] = df["age"].apply(age_band_label)
    return df.sort_values("appointment_date").reset_index(drop=True)


def logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def intercept_shift(p_cal: np.ndarray, target_rate: float) -> float:
    """Find delta so that the average of sigmoid(logit(p) + delta) equals the recent no-show rate."""
    lo, hi, z = -3.0, 3.0, logit(p_cal)
    for _ in range(60):
        mid = (lo + hi) / 2
        if np.mean(1 / (1 + np.exp(-(z + mid)))) > target_rate:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def candidate_models() -> dict:
    models = {
        "Logistic regression": LogisticRegression(max_iter=3000, C=1.0),
        "Decision tree": DecisionTreeClassifier(max_depth=6, min_samples_leaf=200, random_state=SEED),
        "Random forest": RandomForestClassifier(n_estimators=250, max_depth=10, min_samples_leaf=50,
                                                n_jobs=-1, random_state=SEED),
        "Gradient boosting": HistGradientBoostingClassifier(max_iter=250, learning_rate=0.06, max_depth=4,
                                                            min_samples_leaf=60, l2_regularization=1.0,
                                                            random_state=SEED),
    }
    try:
        from xgboost import XGBClassifier  # optional
        models["XGBoost"] = XGBClassifier(n_estimators=300, max_depth=4, learning_rate=0.06, subsample=0.9,
                                          colsample_bytree=0.9, eval_metric="logloss", random_state=SEED)
    except ImportError:
        pass
    return models


def main(save_model: bool = True) -> dict:
    t0 = time.time()
    df = load_public()
    tr = df[df.appointment_date < CAL_START]
    cal = df[(df.appointment_date >= CAL_START) & (df.appointment_date < TEST_START)]
    te = df[df.appointment_date >= TEST_START].copy()
    Xtr, Xcal, Xte = build_matrix(tr), build_matrix(cal), build_matrix(te)
    ytr, ycal, yte = tr.no_show.values, cal.no_show.values, te.no_show.values

    report = {"generated": date.today().isoformat(), "data": {
        "rows": int(len(df)), "train_rows": int(len(tr)), "calibration_rows": int(len(cal)), "test_rows": int(len(te)),
        "train_range": [str(tr.appointment_date.min().date()), str(tr.appointment_date.max().date())],
        "calibration_range": [str(cal.appointment_date.min().date()), str(cal.appointment_date.max().date())],
        "test_range": [str(te.appointment_date.min().date()), str(te.appointment_date.max().date())],
        "no_show_rate": {"train": float(ytr.mean()), "calibration": float(ycal.mean()), "test": float(yte.mean())}},
        "share_contacted": SHARE, "features": FEATURE_NAMES, "models": {}}

    # No-ML benchmark: contact the bookings made furthest ahead first
    report["models"]["Rule: longest wait first"] = full_report(yte, te.lead_days.values.astype(float), SHARE)
    report["models"]["Rule: longest wait first"]["brier"] = None
    report["models"]["Rule: longest wait first"]["calibration"] = None
    report["models"]["Rule: longest wait first"]["mean_predicted"] = None

    fitted = {}
    for name, model in candidate_models().items():
        model.fit(Xtr, ytr)
        p = model.predict_proba(Xte)[:, 1]
        fitted[name] = model
        report["models"][name] = full_report(yte, p, SHARE)
        print(f"{name:22s} AUC {report['models'][name]['roc_auc']:.3f}  PR-AUC {report['models'][name]['pr_auc']:.3f}", flush=True)

    # Calibration correction for the deployed logistic model (uses the calibration week only)
    lr = fitted["Logistic regression"]
    delta = intercept_shift(lr.predict_proba(Xcal)[:, 1], float(ycal.mean()))
    p_raw = lr.predict_proba(Xte)[:, 1]
    p_cal = 1 / (1 + np.exp(-(logit(p_raw) + delta)))
    report["calibration_fix"] = {"method": "intercept shift fitted on the calibration week", "delta": delta,
                                 "before": full_report(yte, p_raw, SHARE), "after": full_report(yte, p_cal, SHARE)}

    # Does leaving out the SMS field cost accuracy? (it is excluded on purpose)
    Xtr_s, Xte_s = Xtr.assign(sms=tr.sms_received.values), Xte.assign(sms=te.sms_received.values)
    lr_s = LogisticRegression(max_iter=3000).fit(Xtr_s, ytr)
    report["sms_ablation"] = {"auc_without_sms": report["models"]["Logistic regression"]["roc_auc"],
                              "auc_with_sms": full_report(yte, lr_s.predict_proba(Xte_s)[:, 1], SHARE)["roc_auc"]}

    # Fairness of the deployed model on the test week
    te["y"], te["flag"] = yte, flag_top(p_cal, SHARE)
    te["scholarship_group"] = np.where(te.scholarship == 1, "Scholarship", "No scholarship")
    te["gender_group"] = np.where(te.gender == "F", "Female", "Male")
    by_site = pd.DataFrame(fairness_table(te, "neighbourhood"))
    big = by_site[by_site.n >= 300]
    report["fairness"] = {"gender": fairness_table(te, "gender_group"), "age_band": fairness_table(te, "age_band"),
                          "scholarship": fairness_table(te, "scholarship_group"),
                          "clinic_location_summary": {"locations_with_300_plus_test_rows": int(len(big)),
                                                      "recall_min": float(big.recall.min()), "recall_max": float(big.recall.max()),
                                                      "flag_rate_min": float(big.flag_rate.min()), "flag_rate_max": float(big.flag_rate.max())}}

    if save_model:
        # Deployed model: refit on train + calibration weeks, then re-centre on the latest week.
        full = pd.concat([tr, cal])
        Xfull = build_matrix(full)
        final = LogisticRegression(max_iter=3000).fit(Xfull, full.no_show.values)
        p_latest = final.predict_proba(Xcal)[:, 1]
        delta_final = intercept_shift(p_latest, float(ycal.mean()))
        p_ref = 1 / (1 + np.exp(-(logit(final.predict_proba(Xfull)[:, 1]) + delta_final)))
        spec = {"version": "noshow_logistic_v1", "trained_on": "Medical Appointment No Shows (Hoppen, n.d.), "
                f"{report['data']['train_range'][0]} to {report['data']['calibration_range'][1]}",
                "features": FEATURE_NAMES, "intercept": float(final.intercept_[0] + delta_final),
                "coefficients": dict(zip(FEATURE_NAMES, map(float, final.coef_[0]))),
                "feature_means": dict(zip(FEATURE_NAMES, map(float, Xfull.mean().values))),
                "bands": {"high_from": float(np.quantile(p_ref, 1 - SHARE)), "medium_from": float(np.quantile(p_ref, 0.5))},
                "test_metrics": {k: report["calibration_fix"]["after"][k] for k in ["roc_auc", "pr_auc", "brier"]},
                "note": "Advisory score only. Never use it to refuse, delay or cancel care."}
        Path(config.MODEL_PATH).parent.mkdir(parents=True, exist_ok=True)
        Path(config.MODEL_PATH).write_text(json.dumps(spec, indent=2), encoding="utf-8")
        report["deployed_model"] = {k: spec[k] for k in ["version", "trained_on", "bands"]}

    REPORT_DIR.mkdir(exist_ok=True)
    (REPORT_DIR / "model_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (REPORT_DIR / "model_card.md").write_text(model_card(report), encoding="utf-8")
    print(f"done in {time.time() - t0:.0f}s -> {REPORT_DIR}")
    return report


def model_card(r: dict) -> str:
    pct = lambda v: f"{100 * v:.1f}%"
    lines = ["# No-show model card", "",
             f"Data: public Medical Appointment No Shows dataset, {r['data']['rows']:,} cleaned appointments. "
             f"Test week {r['data']['test_range'][0]} to {r['data']['test_range'][1]} ({r['data']['test_rows']:,} appointments, "
             f"no-show rate {pct(r['data']['no_show_rate']['test'])}).", "",
             f"Operating point: contact the top {pct(r['share_contacted'])} of bookings.", "",
             "| Model | ROC-AUC | PR-AUC | Precision | Recall | F1 | Brier |", "|---|---|---|---|---|---|---|"]
    for name, m in r["models"].items():
        op = m["at_operating_point"]
        brier = f"{m['brier']:.3f}" if m.get("brier") is not None else "n/a"
        lines.append(f"| {name} | {m['roc_auc']:.3f} | {m['pr_auc']:.3f} | {op['precision']:.2f} | {op['recall']:.2f} | {op['f1']:.2f} | {brier} |")
    c = r["calibration_fix"]
    lines += ["", "## Calibration (logistic regression)",
              f"Before correction: average predicted {pct(c['before']['mean_predicted'])} vs actual {pct(c['before']['base_rate'])}. "
              f"After intercept shift on the calibration week: {pct(c['after']['mean_predicted'])}.", "",
              "## Fairness (deployed model, test week)", "", "| Group | n | No-show rate | Flag rate | Recall | Precision |", "|---|---|---|---|---|---|"]
    for key in ["gender", "age_band", "scholarship"]:
        for g in r["fairness"][key]:
            lines.append(f"| {g['group']} | {g['n']:,} | {pct(g['no_show_rate'])} | {pct(g['flag_rate'])} | {pct(g['recall'])} | {pct(g['precision'])} |")
    s = r["fairness"]["clinic_location_summary"]
    lines += ["", f"Across {s['locations_with_300_plus_test_rows']} clinic locations with 300+ test appointments, recall ranged "
              f"{pct(s['recall_min'])} to {pct(s['recall_max'])}.", "",
              f"SMS field excluded by design: AUC {r['sms_ablation']['auc_without_sms']:.3f} without it vs {r['sms_ablation']['auc_with_sms']:.3f} with it.",
              "", "Limits: one city, one public system, 2016, six weeks. Must be re-validated on the Network's own data before use."]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main(save_model="--no-save" not in sys.argv)
