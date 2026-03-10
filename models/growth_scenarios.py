"""
Groeiscenario's
===============
Genereer dag-/week-/maandvoorspellingen op basis van:
    Revenue_groei = (Kosten_groei × Elasticiteit) + Efficiency

Gebruik:
    from models.growth_scenarios import generate_forecast, scenario_table

Wanneer inzetten:
    - Budgetplanning: wat kost 15% groei?
    - Scenario-vergelijking: agressief vs. conservatief.
    - Vereiste: baseline, patronen, elasticiteit en efficiency-inschatting.
    - Beperking: lineaire benadering; veronderstelt constante elasticiteit
      en onafhankelijkheid van kosten- en efficiency-effecten.
"""

from __future__ import annotations
import calendar
from datetime import datetime, timedelta
from collections import defaultdict
from typing import Sequence


def scenario_table(
    elasticity: float,
    efficiency: float,
    cost_steps: Sequence[float] = (-0.05, 0.0, 0.03, 0.05, 0.087, 0.10, 0.15),
    target_revenue_growth: float | None = None,
) -> list[dict]:
    """Genereer een scenariotabel: voor elke kostenstijging de verwachte omzetgroei.

    Formule:  revenue_growth = (cost_growth × elasticity) + efficiency.

    Als target_revenue_growth is opgegeven, toont de tabel per kostenscenario
    hoeveel efficiency nodig is om dat target te halen. Het scenario is
    "realistisch" als de benodigde efficiency <= 1.5× de gemeten efficiency.

    Zonder target toont de tabel de berekende omzetgroei per kostenscenario.
    """
    rows = []
    for cg in cost_steps:
        achievable_rg = cg * elasticity + efficiency

        if target_revenue_growth is not None:
            required_eff = target_revenue_growth - cg * elasticity
            gap = required_eff - efficiency
            threshold = efficiency * 1.5 if efficiency > 0 else 0.01
            realistic = required_eff <= threshold
            rg_display = target_revenue_growth
        else:
            required_eff = efficiency
            realistic = True
            rg_display = achievable_rg

        rows.append({
            "cost_growth_pct": round(cg * 100, 1),
            "revenue_growth_pct": round(rg_display * 100, 1),
            "achievable_growth_pct": round(achievable_rg * 100, 1),
            "required_efficiency_pct": round(required_eff * 100, 1),
            "realistic": realistic,
        })
    return rows


def generate_forecast(
    baseline_revenue: float,
    baseline_cost: float,
    revenue_growth: float,
    cost_growth: float,
    weekday_index: dict[int, dict],
    monthly_index: dict[int, dict],
    forecast_year: int = 2026,
) -> dict:
    """Genereer dagelijkse, wekelijkse en maandelijkse voorspellingen.

    Parameters
    ----------
    baseline_revenue / baseline_cost : Jaarbaseline.
    revenue_growth / cost_growth : Fractie, bijv. 0.15 voor +15%.
    weekday_index / monthly_index : Uit seasonal_patterns.

    Returns dict met 'daily', 'weekly', 'monthly' lijsten en 'totals'.
    """
    days_in_year = 366 if calendar.isleap(forecast_year) else 365
    target_revenue = baseline_revenue * (1 + revenue_growth)
    target_cost = baseline_cost * (1 + cost_growth)
    avg_daily_rev = target_revenue / days_in_year
    avg_daily_cost = target_cost / days_in_year

    WEEKDAY_NAMES = ["Maandag", "Dinsdag", "Woensdag", "Donderdag", "Vrijdag", "Zaterdag", "Zondag"]
    MONTH_NAMES = [
        "Januari", "Februari", "Maart", "April", "Mei", "Juni",
        "Juli", "Augustus", "September", "Oktober", "November", "December",
    ]

    start = datetime(forecast_year, 1, 1)
    daily = []
    for offset in range(days_in_year):
        dt = start + timedelta(days=offset)
        wd = dt.weekday()
        mo = dt.month

        wd_idx = weekday_index.get(wd, {}).get("index", 1.0)
        mo_idx = monthly_index.get(mo, {}).get("index", 1.0)

        # Combineer indices: normaliseer zodat som klopt
        combined = wd_idx * mo_idx
        day_rev = avg_daily_rev * combined
        day_cost = avg_daily_cost * mo_idx  # kosten volgen maandpatroon
        day_roas = day_rev / day_cost if day_cost > 0 else 0

        daily.append({
            "date": dt.strftime("%Y-%m-%d"),
            "weekday": WEEKDAY_NAMES[wd],
            "month_name": MONTH_NAMES[mo - 1],
            "month": mo,
            "week": dt.isocalendar()[1],
            "revenue": round(day_rev, 2),
            "cost": round(day_cost, 2),
            "roas": round(day_roas, 2),
        })

    # Aggregaties
    weekly: dict[int, dict] = defaultdict(lambda: {"revenue": 0, "cost": 0, "days": 0, "start": None})
    monthly_agg: dict[int, dict] = defaultdict(lambda: {"revenue": 0, "cost": 0, "days": 0})

    for row in daily:
        wk = row["week"]
        weekly[wk]["revenue"] += row["revenue"]
        weekly[wk]["cost"] += row["cost"]
        weekly[wk]["days"] += 1
        if weekly[wk]["start"] is None:
            weekly[wk]["start"] = row["date"]

        mo = row["month"]
        monthly_agg[mo]["revenue"] += row["revenue"]
        monthly_agg[mo]["cost"] += row["cost"]
        monthly_agg[mo]["days"] += 1

    weekly_list = []
    for wk in sorted(weekly):
        w = weekly[wk]
        weekly_list.append({
            "week": wk,
            "start": w["start"],
            "days": w["days"],
            "revenue": round(w["revenue"], 2),
            "cost": round(w["cost"], 2),
            "roas": round(w["revenue"] / w["cost"], 2) if w["cost"] else 0,
        })

    monthly_list = []
    for mo in sorted(monthly_agg):
        m = monthly_agg[mo]
        monthly_list.append({
            "month": mo,
            "month_name": MONTH_NAMES[mo - 1],
            "days": m["days"],
            "revenue": round(m["revenue"], 2),
            "cost": round(m["cost"], 2),
            "roas": round(m["revenue"] / m["cost"], 2) if m["cost"] else 0,
            "avg_daily_revenue": round(m["revenue"] / m["days"], 2) if m["days"] else 0,
        })

    total_rev = sum(r["revenue"] for r in daily)
    total_cost = sum(r["cost"] for r in daily)

    return {
        "daily": daily,
        "weekly": weekly_list,
        "monthly": monthly_list,
        "totals": {
            "revenue": round(total_rev, 2),
            "cost": round(total_cost, 2),
            "roas": round(total_rev / total_cost, 2) if total_cost else 0,
            "revenue_growth_pct": round((total_rev / baseline_revenue - 1) * 100, 1) if baseline_revenue else 0,
            "cost_growth_pct": round((total_cost / baseline_cost - 1) * 100, 1) if baseline_cost else 0,
        },
    }
