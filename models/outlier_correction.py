"""
Outliercorrectie
================
Drie methoden:
1. **Manual** – vaste correctiefactoren per maand (zoals originele scripts).
2. **IQR** – interkwartielafstand: waarden buiten Q1-1.5*IQR / Q3+1.5*IQR
   worden getrimd naar de grens.
3. **Z-score** – waarden met |z| > threshold worden vervangen door
   maandgemiddelde (excl. outliers).

Gebruik:
    from models.outlier_correction import correct_outliers

Wanneer inzetten:
    - Data-opschoning voor patronen (niet voor baseline!).
    - Wanneer een maand structureel afwijkt door incidenten.
    - Beperking: manual vereist domeinkennis; IQR/zscore kunnen legitieme
      pieken (bijv. Black Friday) onterecht afvlakken.
"""

from __future__ import annotations
import statistics
from collections import defaultdict
from datetime import date
from typing import Sequence


def correct_outliers(
    dates: Sequence[date],
    values: Sequence[float],
    method: str = "manual",
    manual_corrections: dict[int, float] | None = None,
    iqr_multiplier: float = 1.5,
    zscore_threshold: float = 2.0,
) -> list[float]:
    """Corrigeer outliers en retourneer gecorrigeerde waardenlijst.

    Parameters
    ----------
    method : 'manual' | 'iqr' | 'zscore'
    manual_corrections : dict maandnummer -> correctiefactor (bijv. {6: 1.25})
    """
    if method == "manual":
        return _correct_manual(dates, values, manual_corrections or {})
    elif method == "iqr":
        return _correct_iqr(dates, values, iqr_multiplier)
    elif method == "zscore":
        return _correct_zscore(dates, values, zscore_threshold)
    else:
        raise ValueError(f"Onbekende methode: {method}")


def detect_outliers(
    dates: Sequence[date],
    values: Sequence[float],
    method: str = "zscore",
    zscore_threshold: float = 2.0,
    iqr_multiplier: float = 1.5,
) -> list[dict]:
    """Detecteer outliers zonder ze te corrigeren. Handig voor rapportage."""
    monthly: dict[int, list[tuple[int, float]]] = defaultdict(list)
    for i, (d, v) in enumerate(zip(dates, values)):
        monthly[d.month].append((i, v))

    outliers = []
    for month, items in monthly.items():
        vals = [v for _, v in items]
        if len(vals) < 4:
            continue

        if method == "zscore":
            mean = statistics.mean(vals)
            std = statistics.stdev(vals)
            if std == 0:
                continue
            for idx, v in items:
                z = (v - mean) / std
                if abs(z) > zscore_threshold:
                    outliers.append({
                        "index": idx, "date": dates[idx], "value": v,
                        "month": month, "z_score": round(z, 2),
                    })
        elif method == "iqr":
            sorted_vals = sorted(vals)
            q1 = sorted_vals[len(sorted_vals) // 4]
            q3 = sorted_vals[3 * len(sorted_vals) // 4]
            iqr = q3 - q1
            lower = q1 - iqr_multiplier * iqr
            upper = q3 + iqr_multiplier * iqr
            for idx, v in items:
                if v < lower or v > upper:
                    outliers.append({
                        "index": idx, "date": dates[idx], "value": v,
                        "month": month, "lower": lower, "upper": upper,
                    })
    return outliers


def _correct_manual(
    dates: Sequence[date], values: Sequence[float], corrections: dict[int, float]
) -> list[float]:
    return [
        v * corrections.get(d.month, 1.0)
        for d, v in zip(dates, values)
    ]


def _correct_iqr(
    dates: Sequence[date], values: Sequence[float], multiplier: float
) -> list[float]:
    monthly: dict[int, list[float]] = defaultdict(list)
    for d, v in zip(dates, values):
        monthly[d.month].append(v)

    bounds = {}
    for month, vals in monthly.items():
        if len(vals) < 4:
            bounds[month] = (min(vals), max(vals))
            continue
        sorted_vals = sorted(vals)
        q1 = sorted_vals[len(sorted_vals) // 4]
        q3 = sorted_vals[3 * len(sorted_vals) // 4]
        iqr = q3 - q1
        bounds[month] = (q1 - multiplier * iqr, q3 + multiplier * iqr)

    return [
        max(bounds[d.month][0], min(v, bounds[d.month][1]))
        for d, v in zip(dates, values)
    ]


def _correct_zscore(
    dates: Sequence[date], values: Sequence[float], threshold: float
) -> list[float]:
    monthly: dict[int, list[float]] = defaultdict(list)
    for d, v in zip(dates, values):
        monthly[d.month].append(v)

    stats = {}
    for month, vals in monthly.items():
        if len(vals) < 3:
            stats[month] = (statistics.mean(vals), 0)
        else:
            stats[month] = (statistics.mean(vals), statistics.stdev(vals))

    result = []
    for d, v in zip(dates, values):
        mean, std = stats[d.month]
        if std > 0 and abs((v - mean) / std) > threshold:
            result.append(mean)
        else:
            result.append(v)
    return result
