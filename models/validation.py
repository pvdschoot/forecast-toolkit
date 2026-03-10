"""
Model-validatie (Backtest)
==========================
Splits de data in een trainingsperiode en testperiode, voorspel de
testperiode, en meet de fout (MAE, MAPE, RMSE).

Gebruik:
    from models.validation import temporal_backtest, accuracy_metrics

Wanneer inzetten:
    - Na het bouwen van een forecast: klopt het model op bekende data?
    - Vereiste: voldoende data om een zinvolle train/test-split te maken.
    - Beperking: slechts 1 split-punt (geen volledige cross-validation);
      als seizoenspatroon verandert, is de test niet representatief.
"""

from __future__ import annotations
import math
import statistics
from datetime import date
from typing import Sequence, Callable


def accuracy_metrics(
    actual: Sequence[float], predicted: Sequence[float]
) -> dict:
    """Bereken MAE, MAPE, RMSE en bias."""
    if len(actual) != len(predicted) or len(actual) == 0:
        raise ValueError("Actual en predicted moeten even lang en niet-leeg zijn")

    n = len(actual)
    errors = [predicted[i] - actual[i] for i in range(n)]
    abs_errors = [abs(e) for e in errors]
    pct_errors = [
        abs(e) / actual[i] * 100 for i, e in enumerate(errors)
        if actual[i] != 0
    ]

    mae = statistics.mean(abs_errors)
    mape = statistics.mean(pct_errors) if pct_errors else float("inf")
    rmse = math.sqrt(statistics.mean([e * e for e in errors]))
    bias = statistics.mean(errors)

    return {
        "mae": round(mae, 2),
        "mape_pct": round(mape, 2),
        "rmse": round(rmse, 2),
        "bias": round(bias, 2),
        "n": n,
        "interpretation": _interpret_mape(mape),
    }


def temporal_backtest(
    dates: Sequence[date],
    actuals: Sequence[float],
    forecast_fn: Callable[[Sequence[date], Sequence[float]], Sequence[float]],
    split_month: int = 9,
    split_year: int | None = None,
) -> dict:
    """Splits op maand, train op eerdere data, voorspel de rest.

    Parameters
    ----------
    forecast_fn : Functie(train_dates, train_values) -> predicted_values
        Moet een lijst floats retourneren, even lang als de testperiode.
    split_month : Maand waar de testperiode begint (default 9 = september).
    split_year : Optioneel; als None, pak het meest recente jaar in de data.

    Returns dict met train_metrics, test_metrics, split_info.
    """
    if split_year is None:
        split_year = max(d.year for d in dates)

    train_dates, train_vals = [], []
    test_dates, test_vals = [], []

    for d, v in zip(dates, actuals):
        if d.year < split_year or (d.year == split_year and d.month < split_month):
            train_dates.append(d)
            train_vals.append(v)
        elif d.year == split_year and d.month >= split_month:
            test_dates.append(d)
            test_vals.append(v)

    if not test_vals:
        raise ValueError("Geen testdata na split-punt")

    predicted = forecast_fn(train_dates, train_vals)

    if len(predicted) != len(test_vals):
        raise ValueError(
            f"forecast_fn retourneerde {len(predicted)} waarden, "
            f"maar testperiode heeft {len(test_vals)} dagen"
        )

    test_metrics = accuracy_metrics(test_vals, predicted)

    return {
        "split_year": split_year,
        "split_month": split_month,
        "train_days": len(train_dates),
        "test_days": len(test_dates),
        "test_metrics": test_metrics,
        "actual_total": round(sum(test_vals), 2),
        "predicted_total": round(sum(predicted), 2),
        "total_error_pct": round(
            (sum(predicted) - sum(test_vals)) / sum(test_vals) * 100, 2
        ) if sum(test_vals) != 0 else 0,
    }


def _interpret_mape(mape: float) -> str:
    if mape < 10:
        return "Uitstekend (MAPE < 10%)"
    elif mape < 20:
        return "Goed (MAPE 10-20%)"
    elif mape < 30:
        return "Redelijk (MAPE 20-30%)"
    else:
        return f"Matig tot slecht (MAPE {mape:.0f}%)"
