"""
Seizoens- en weekdagpatronen
============================
Berekent gemiddelden en multiplicatieve indexen per weekdag, maand en
kwartaal over meerdere jaren. Optioneel: trend-seizoen-decompositie.

Gebruik:
    from models.seasonal_patterns import weekday_index, monthly_index, decompose

Wanneer inzetten:
    - Forecast bouwen: realistische dagelijkse verdeling binnen een jaar.
    - Benchmarking: welke maanden/dagen zijn structureel sterk/zwak?
    - Vereiste: minimaal 1 volledig jaar data (beter: 2-3 jaar).
    - Beperking: neemt aan dat patronen stabiel zijn; verschuivingen
      (bijv. Black Friday verplaatsing) worden niet automatisch opgepikt.
"""

from __future__ import annotations
import statistics
from collections import defaultdict
from datetime import date
from typing import Sequence


def weekday_index(
    dates: Sequence[date], values: Sequence[float]
) -> dict[int, dict]:
    """Bereken gemiddelde en multiplicatieve index per weekdag (0=ma, 6=zo).

    Returns dict: weekday -> {mean, index, count, weekday_name}
    Index = gemiddelde_weekdag / overall_gemiddelde.
    """
    weekday_values: dict[int, list[float]] = defaultdict(list)
    for d, v in zip(dates, values):
        weekday_values[d.weekday()].append(v)

    overall_mean = statistics.mean(values) if values else 1.0
    names = ["Maandag", "Dinsdag", "Woensdag", "Donderdag", "Vrijdag", "Zaterdag", "Zondag"]

    result = {}
    for wd in range(7):
        vals = weekday_values.get(wd, [])
        if not vals:
            continue
        m = statistics.mean(vals)
        result[wd] = {
            "weekday_name": names[wd],
            "mean": round(m, 2),
            "index": round(m / overall_mean, 4) if overall_mean else 1.0,
            "count": len(vals),
        }
    return result


def monthly_index(
    dates: Sequence[date], values: Sequence[float]
) -> dict[int, dict]:
    """Bereken gemiddelde en multiplicatieve index per maand (1-12).

    Returns dict: month -> {mean, index, total, count, month_name}
    """
    month_values: dict[int, list[float]] = defaultdict(list)
    for d, v in zip(dates, values):
        month_values[d.month].append(v)

    overall_mean = statistics.mean(values) if values else 1.0
    names = [
        "Januari", "Februari", "Maart", "April", "Mei", "Juni",
        "Juli", "Augustus", "September", "Oktober", "November", "December",
    ]

    result = {}
    for m in range(1, 13):
        vals = month_values.get(m, [])
        if not vals:
            continue
        mean_val = statistics.mean(vals)
        result[m] = {
            "month_name": names[m - 1],
            "mean": round(mean_val, 2),
            "index": round(mean_val / overall_mean, 4) if overall_mean else 1.0,
            "total": round(sum(vals), 2),
            "count": len(vals),
        }
    return result


def quarterly_summary(
    dates: Sequence[date], values: Sequence[float]
) -> dict[int, dict]:
    """Kwartaaloverzicht: Q1-Q4."""
    quarter_values: dict[int, list[float]] = defaultdict(list)
    for d, v in zip(dates, values):
        q = (d.month - 1) // 3 + 1
        quarter_values[q].append(v)

    result = {}
    for q in range(1, 5):
        vals = quarter_values.get(q, [])
        if vals:
            result[q] = {
                "quarter": f"Q{q}",
                "mean": round(statistics.mean(vals), 2),
                "total": round(sum(vals), 2),
                "count": len(vals),
            }
    return result


def year_on_year(
    dates: Sequence[date], values: Sequence[float]
) -> list[dict]:
    """Jaar-op-jaar groei op basis van gemiddeld dagcijfer."""
    yearly: dict[int, list[float]] = defaultdict(list)
    for d, v in zip(dates, values):
        yearly[d.year].append(v)

    years_sorted = sorted(yearly.keys())
    results = []
    for i, year in enumerate(years_sorted):
        avg = statistics.mean(yearly[year])
        entry = {"year": year, "days": len(yearly[year]), "avg_daily": round(avg, 2)}
        if i > 0:
            prev_avg = statistics.mean(yearly[years_sorted[i - 1]])
            entry["yoy_growth_pct"] = round((avg / prev_avg - 1) * 100, 2) if prev_avg else None
        results.append(entry)
    return results


def decompose(
    dates: Sequence[date],
    values: Sequence[float],
    period: str = "month",
) -> dict:
    """Eenvoudige multiplicatieve decompositie: Waarde = Trend × Seizoen × Rest.

    Parameters
    ----------
    period : 'month' of 'weekday'

    Returns dict met trend (rolling average), seasonal_index, residuals.
    """
    if period == "month":
        idx_fn = monthly_index
    else:
        idx_fn = weekday_index

    indices = idx_fn(dates, values)
    overall_mean = statistics.mean(values) if values else 1.0

    trend = []
    seasonal = []
    residuals = []
    for d, v in zip(dates, values):
        key = d.month if period == "month" else d.weekday()
        s_idx = indices.get(key, {}).get("index", 1.0)
        t = overall_mean  # vereenvoudigd; voor echte trend: moving average
        seasonal.append(s_idx)
        expected = t * s_idx
        residuals.append(round(v / expected, 4) if expected else 1.0)
        trend.append(round(t, 2))

    return {
        "indices": indices,
        "trend": trend,
        "seasonal": seasonal,
        "residuals": residuals,
    }
