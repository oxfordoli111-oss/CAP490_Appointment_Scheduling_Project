"""Booked-appointment volume forecasting by clinic.

Note on wording: these series count BOOKED appointments, which are limited by available slots.
True demand would also include requests that were turned away or wait-listed.

Methods (all work with a short history; data are business days only):
  * seasonal_naive        - same weekday last week (benchmark)
  * weekday_average       - mean of the same weekday over the last k weeks (default k = 4)
  * weekday_ses           - simple exponential smoothing applied to each weekday separately
                            (the "same-weekday SES" idea used by Luo et al., 2017)
  * holt_winters_weekly   - additive level + weekly season (needs several weeks of data)
  * sarima (optional)     - only if statsmodels is installed and the history is long enough;
                            with the 27-day public dataset it is NOT recommended (too few seasons)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MIN_DAYS_SARIMA = 140   # about 28 weeks of business days


def _weekday_groups(history: pd.Series) -> dict[int, pd.Series]:
    return {d: history[history.index.dayofweek == d] for d in range(7)}


def seasonal_naive(history: pd.Series, future_dates: pd.DatetimeIndex) -> pd.Series:
    groups = _weekday_groups(history)
    fallback = history.tail(5).mean()
    return pd.Series([groups[d.dayofweek].iloc[-1] if len(groups[d.dayofweek]) else fallback for d in future_dates],
                     index=future_dates, dtype=float)


def weekday_average(history: pd.Series, future_dates: pd.DatetimeIndex, k: int = 4) -> pd.Series:
    groups = _weekday_groups(history)
    fallback = history.tail(5).mean()
    return pd.Series([groups[d.dayofweek].tail(k).mean() if len(groups[d.dayofweek]) else fallback for d in future_dates],
                     index=future_dates, dtype=float)


def _ses_level(values: np.ndarray, alpha: float) -> float:
    level = values[0]
    for v in values[1:]:
        level = alpha * v + (1 - alpha) * level
    return float(level)


def _best_alpha(values: np.ndarray, grid=(0.1, 0.2, 0.3, 0.5, 0.7, 0.9)) -> float:
    if len(values) < 3:
        return 0.5
    errs = []
    for a in grid:
        level, e = values[0], 0.0
        for v in values[1:]:
            e += (v - level) ** 2          # one-step-ahead error
            level = a * v + (1 - a) * level
        errs.append(e)
    return float(grid[int(np.argmin(errs))])


def weekday_ses(history: pd.Series, future_dates: pd.DatetimeIndex) -> pd.Series:
    groups = _weekday_groups(history)
    fallback = history.tail(5).mean()
    out = []
    for d in future_dates:
        vals = groups[d.dayofweek].to_numpy(dtype=float)
        out.append(_ses_level(vals, _best_alpha(vals)) if len(vals) else fallback)
    return pd.Series(out, index=future_dates, dtype=float)


def holt_winters_weekly(history: pd.Series, future_dates: pd.DatetimeIndex,
                        alpha: float = 0.3, gamma: float = 0.2) -> pd.Series:
    """Additive level + day-of-week seasonal index, updated one day at a time (no trend term,
    because a few weeks of data cannot support a trend estimate)."""
    if len(history) < 10:
        return weekday_average(history, future_dates)
    season = {d: 0.0 for d in range(7)}
    first = history.iloc[: min(len(history), 10)]
    level = first.mean()
    for d, grp in _weekday_groups(first).items():
        if len(grp):
            season[d] = grp.mean() - level
    for ts, v in history.items():
        d = ts.dayofweek
        prev_level = level
        level = alpha * (v - season[d]) + (1 - alpha) * level
        season[d] = gamma * (v - prev_level) + (1 - gamma) * season[d]
    return pd.Series([level + season[d.dayofweek] for d in future_dates], index=future_dates, dtype=float)


def sarima(history: pd.Series, future_dates: pd.DatetimeIndex) -> pd.Series:
    """Seasonal ARIMA(1,0,1)(1,1,1)_5 on business days. Optional; raises if not usable."""
    if len(history) < MIN_DAYS_SARIMA:
        raise ValueError(f"SARIMA needs at least {MIN_DAYS_SARIMA} business days; got {len(history)}")
    from statsmodels.tsa.statespace.sarimax import SARIMAX  # optional dependency
    fit = SARIMAX(history.to_numpy(dtype=float), order=(1, 0, 1), seasonal_order=(1, 1, 1, 5)).fit(disp=False)
    return pd.Series(fit.forecast(len(future_dates)), index=future_dates, dtype=float)


METHODS = {
    "seasonal_naive": seasonal_naive,
    "weekday_average": weekday_average,
    "weekday_ses": weekday_ses,
    "holt_winters_weekly": holt_winters_weekly,
}
DEFAULT_METHOD = "weekday_average"


def next_business_days(last_date: pd.Timestamp, n: int) -> pd.DatetimeIndex:
    return pd.bdate_range(last_date + pd.Timedelta(days=1), periods=n)


def forecast(history: pd.Series, horizon: int = 10, method: str = DEFAULT_METHOD) -> pd.Series:
    """Forecast the next `horizon` business days from a daily series indexed by date."""
    if history.empty:
        raise ValueError("no history to forecast from")
    history = history.sort_index().astype(float)
    future = next_business_days(history.index.max(), horizon)
    fn = sarima if method == "sarima" else METHODS[method]
    return fn(history, future).clip(lower=0)


# ---------------------------------------------------------------- evaluation
def errors(actual: pd.Series, predicted: pd.Series) -> dict:
    a, p = actual.astype(float).to_numpy(), predicted.reindex(actual.index).astype(float).to_numpy()
    e = p - a
    nonzero = a != 0
    return {"mae": float(np.mean(np.abs(e))), "rmse": float(np.sqrt(np.mean(e ** 2))),
            "wape": float(np.sum(np.abs(e)) / np.sum(np.abs(a))) if np.sum(np.abs(a)) else None,
            "mape": float(np.mean(np.abs(e[nonzero] / a[nonzero]))) if nonzero.any() else None,
            "n_days": int(len(a))}


def holdout_test(series: pd.Series, test_days: int, method: str) -> dict:
    """Fit on everything before the last `test_days` days, forecast them, and score the result."""
    series = series.sort_index().astype(float)
    train, test = series.iloc[:-test_days], series.iloc[-test_days:]
    fn = METHODS[method]
    return errors(test, fn(train, test.index))
