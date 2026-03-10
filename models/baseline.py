"""
Baseline-bepaling
=================
Berekent de jaarbaseline op basis van werkelijke data, met optionele
extrapolatie voor ontbrekende maanden (bijv. nov/dec).

Gebruik:
    from models.baseline import calculate_baseline

Wanneer inzetten:
    - Startpunt van elke forecast: wat is het referentiejaar?
    - Vereiste: dagelijkse data voor minimaal ~10 maanden van het basisjaar.
    - Beperking: extrapolatie met gemiddelden negeert seizoenseffecten;
      gebruik maandpatronen uit historical_patterns voor betere schatting.
"""

from __future__ import annotations
import calendar
import statistics
from collections import defaultdict
from datetime import date
from typing import Sequence


def calculate_baseline(
    dates: Sequence[date],
    revenues: Sequence[float],
    costs: Sequence[float],
    target_year: int,
    extrapolate_months: list[int] | None = None,
    exclude_months_from_avg: list[int] | None = None,
    monthly_indices: dict[int, dict] | None = None,
) -> dict:
    """Bereken de jaarbaseline (werkelijke data + geschatte ontbrekende maanden).

    Parameters
    ----------
    monthly_indices : optioneel; als beschikbaar, gebruik seizoensindex
        voor extrapolatie i.p.v. vlak gemiddelde.

    Returns dict met actual_revenue, estimated_revenue, total_baseline, etc.
    """
    exclude = set(exclude_months_from_avg or [])
    extrap = set(extrapolate_months or [])

    month_data: dict[int, dict] = defaultdict(lambda: {"revenue": [], "cost": [], "days": 0})
    for d, r, c in zip(dates, revenues, costs):
        if d.year != target_year:
            continue
        month_data[d.month]["revenue"].append(r)
        month_data[d.month]["cost"].append(c)
        month_data[d.month]["days"] += 1

    actual_revenue = sum(sum(m["revenue"]) for m in month_data.values())
    actual_cost = sum(sum(m["cost"]) for m in month_data.values())

    # Gemiddelde dagcijfer (excl. outlier-maanden) voor vlakke extrapolatie
    daily_revs = [
        r for d, r in zip(dates, revenues)
        if d.year == target_year and d.month not in exclude
    ]
    daily_costs = [
        c for d, c in zip(dates, costs)
        if d.year == target_year and d.month not in exclude
    ]
    avg_daily_rev = statistics.mean(daily_revs) if daily_revs else 0.0
    avg_daily_cost = statistics.mean(daily_costs) if daily_costs else 0.0

    estimated_revenue = 0.0
    estimated_cost = 0.0
    month_details = []

    feb_days = 29 if calendar.isleap(target_year) else 28
    DAYS_IN_MONTH = {1: 31, 2: feb_days, 3: 31, 4: 30, 5: 31, 6: 30,
                     7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}

    for month in range(1, 13):
        md = month_data.get(month)
        total_days = DAYS_IN_MONTH[month]

        if md and md["days"] > 0:
            existing_days = md["days"]
            missing_days = max(0, total_days - existing_days)
        else:
            existing_days = 0
            missing_days = total_days if month in extrap else 0

        if missing_days > 0 and month in extrap:
            if monthly_indices and month in monthly_indices:
                idx = monthly_indices[month]["index"]
                est_rev = avg_daily_rev * idx * missing_days
                est_cost = avg_daily_cost * idx * missing_days
            else:
                est_rev = avg_daily_rev * missing_days
                est_cost = avg_daily_cost * missing_days
            estimated_revenue += est_rev
            estimated_cost += est_cost
            month_details.append({
                "month": month,
                "existing_days": existing_days,
                "estimated_days": missing_days,
                "estimated_revenue": round(est_rev, 2),
                "estimated_cost": round(est_cost, 2),
            })

    total_baseline_revenue = actual_revenue + estimated_revenue
    total_baseline_cost = actual_cost + estimated_cost

    return {
        "year": target_year,
        "actual_revenue": round(actual_revenue, 2),
        "actual_cost": round(actual_cost, 2),
        "estimated_revenue": round(estimated_revenue, 2),
        "estimated_cost": round(estimated_cost, 2),
        "total_baseline_revenue": round(total_baseline_revenue, 2),
        "total_baseline_cost": round(total_baseline_cost, 2),
        "avg_daily_revenue": round(avg_daily_rev, 2),
        "avg_daily_cost": round(avg_daily_cost, 2),
        "baseline_roas": round(total_baseline_revenue / total_baseline_cost, 2) if total_baseline_cost else 0,
        "month_estimates": month_details,
    }
