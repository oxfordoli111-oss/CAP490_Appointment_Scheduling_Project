"""Evaluate the forecasting methods on the public data, network-wide and per clinic location.

Run from Source_Code:   python -m forecasting.run_public_forecast
Train: business days up to 31 May 2016. Test: 1-8 June 2016 (6 business days).
Days with fewer than 1,000 bookings network-wide (one Saturday) are treated as closed days.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

import config
from forecasting.methods import METHODS, errors

REPORT = Path(__file__).with_name("reports")
TEST_START = pd.Timestamp("2016-06-01")


def daily_counts(path=None) -> pd.DataFrame:
    df = pd.read_csv(path or config.PUBLIC_DATA_PATH, usecols=["appointment_date", "neighbourhood"])
    df["appointment_date"] = pd.to_datetime(df["appointment_date"])
    network = df.groupby("appointment_date").size()
    open_days = network[network >= 1000].index
    table = df[df.appointment_date.isin(open_days)].groupby(["appointment_date", "neighbourhood"]).size().unstack(fill_value=0)
    return table.sort_index()


def main() -> dict:
    table = daily_counts()
    train_idx, test_idx = table.index[table.index < TEST_START], table.index[table.index >= TEST_START]
    result = {"open_days": int(len(table)), "train_days": int(len(train_idx)), "test_days": int(len(test_idx)),
              "clinic_locations": int(table.shape[1]), "network": {}, "per_clinic": {}}
    network = table.sum(axis=1)
    for name, fn in METHODS.items():
        result["network"][name] = errors(network[test_idx], fn(network[train_idx], test_idx))
    # per clinic: locations averaging at least 20 bookings a day (smaller ones are too noisy)
    big = table.columns[table.loc[train_idx].mean() >= 20]
    result["clinics_evaluated"] = int(len(big))
    for name, fn in METHODS.items():
        abs_err, actual_sum, maes = 0.0, 0.0, []
        for col in big:
            e = errors(table.loc[test_idx, col], fn(table.loc[train_idx, col], test_idx))
            abs_err += e["mae"] * e["n_days"]; actual_sum += table.loc[test_idx, col].sum(); maes.append(e["mae"])
        result["per_clinic"][name] = {"wape": abs_err / actual_sum, "mean_mae": sum(maes) / len(maes)}
    REPORT.mkdir(exist_ok=True)
    (REPORT / "forecast_report.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    r = main()
    print(f"{r['open_days']} open days, {r['clinic_locations']} locations, {r['clinics_evaluated']} evaluated per clinic")
    for m in METHODS:
        n, c = r["network"][m], r["per_clinic"][m]
        print(f"{m:20s} network MAPE {100*n['mape']:.1f}%  MAE {n['mae']:.0f}  RMSE {n['rmse']:.0f} | per-clinic WAPE {100*c['wape']:.1f}%  mean MAE {c['mean_mae']:.1f}")
