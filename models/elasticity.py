"""
Elasticiteitsanalyse
====================
Twee methoden:
1. **Dag-over-dag (simple)** – gemiddelde van dagelijkse %-veranderingen.
   Snel maar gevoelig voor ruis.
2. **Log-log regressie (robust)** – OLS op log(Y) ~ log(X).
   Geeft de elasticiteitscoëfficiënt rechtstreeks als beta, met R² en SE.

Gebruik:
    from models.elasticity import elasticity_simple, elasticity_loglog

Wanneer inzetten:
    - Budgetplanning: hoeveel % meer omzet per % meer mediakosten?
    - Kanaalvergelijking: welk platform heeft het hoogste marginale rendement?
    - Vereiste: voldoende variatie in X; positieve waarden (voor log-log).
    - Beperking: meet associatie, geen causaal effect; confounders mogelijk.
"""

from __future__ import annotations
import math
import statistics
from typing import Sequence


def elasticity_simple(
    x: Sequence[float], y: Sequence[float]
) -> dict:
    """Dag-over-dag elasticiteit: gemiddelde van (ΔY%/ΔX%) per observatie.

    Hetzelfde als in de originele Mamaloes-scripts, maar nu met mediaan
    als robuustheid-check en standaarddeviatie erbij.
    """
    if len(x) != len(y) or len(x) < 2:
        raise ValueError("Minimaal 2 datapunten nodig, x en y even lang")

    elasticities = []
    for i in range(1, len(x)):
        if x[i - 1] != 0 and y[i - 1] != 0:
            dx_pct = (x[i] - x[i - 1]) / x[i - 1]
            dy_pct = (y[i] - y[i - 1]) / y[i - 1]
            if dx_pct != 0:
                elasticities.append(dy_pct / dx_pct)

    if not elasticities:
        return {"mean": 0.0, "median": 0.0, "std": 0.0, "n_pairs": 0}

    return {
        "mean": round(statistics.mean(elasticities), 4),
        "median": round(statistics.median(elasticities), 4),
        "std": round(statistics.stdev(elasticities) if len(elasticities) > 1 else 0.0, 4),
        "n_pairs": len(elasticities),
    }


def elasticity_loglog(
    x: Sequence[float], y: Sequence[float]
) -> dict:
    """Log-log OLS regressie: ln(Y) = alpha + beta * ln(X) + epsilon.

    beta IS de elasticiteit: 1% stijging in X → beta% stijging in Y.

    Returns dict met beta (elasticiteit), alpha, r_squared, se_beta, t, p_approx.
    """
    pairs = [(xi, yi) for xi, yi in zip(x, y) if xi > 0 and yi > 0]
    n = len(pairs)
    if n < 3:
        raise ValueError("Minimaal 3 positieve datapunten nodig voor log-log regressie")

    lx = [math.log(xi) for xi, _ in pairs]
    ly = [math.log(yi) for _, yi in pairs]

    mean_lx = statistics.mean(lx)
    mean_ly = statistics.mean(ly)

    ss_xx = sum((xi - mean_lx) ** 2 for xi in lx)
    ss_xy = sum((lx[i] - mean_lx) * (ly[i] - mean_ly) for i in range(n))

    if ss_xx == 0:
        raise ValueError("Geen variatie in X; regressie niet mogelijk")

    beta = ss_xy / ss_xx
    alpha = mean_ly - beta * mean_lx

    # Residuals
    residuals = [ly[i] - (alpha + beta * lx[i]) for i in range(n)]
    ss_res = sum(r * r for r in residuals)
    ss_tot = sum((ly[i] - mean_ly) ** 2 for i in range(n))
    r_squared = 1 - ss_res / ss_tot if ss_tot != 0 else 0.0

    # Standaardfout van beta
    mse = ss_res / (n - 2) if n > 2 else 0.0
    se_beta = math.sqrt(mse / ss_xx) if ss_xx > 0 and mse >= 0 else 0.0

    t_val = beta / se_beta if se_beta > 0 else float("inf")

    return {
        "beta_elasticity": round(beta, 4),
        "alpha_intercept": round(alpha, 4),
        "r_squared": round(r_squared, 4),
        "se_beta": round(se_beta, 4),
        "t": round(t_val, 4),
        "n": n,
        "interpretation": _interpret_elasticity(beta),
    }


def calculate_efficiency(
    dates: Sequence,
    revenues: Sequence[float],
    costs: Sequence[float],
    split_month: int = 7,
    conservative_factor: float = 0.5,
) -> dict:
    """Bereken efficiency-verbetering uit de data zelf.

    Vergelijkt ROAS van de eerste periode (voor split_month) met de tweede
    periode (vanaf split_month). Halveert het verschil als conservatieve
    schatting (default), configureerbaar via conservative_factor.

    Als er meerdere jaren in de data zitten, vergelijkt het laatste jaar
    met het voorlaatste jaar (YoY ROAS-verandering).
    """
    from collections import defaultdict
    yearly: dict[int, dict] = defaultdict(lambda: {"revenue": 0.0, "cost": 0.0})
    for d, r, c in zip(dates, revenues, costs):
        yearly[d.year]["revenue"] += r
        yearly[d.year]["cost"] += c

    years = sorted(yearly.keys())

    if len(years) >= 2:
        prev_yr = yearly[years[-2]]
        curr_yr = yearly[years[-1]]
        roas_prev = prev_yr["revenue"] / prev_yr["cost"] if prev_yr["cost"] > 0 else 0
        roas_curr = curr_yr["revenue"] / curr_yr["cost"] if curr_yr["cost"] > 0 else 0
        raw_improvement = (roas_curr / roas_prev - 1) if roas_prev > 0 else 0
        method = f"YoY ({years[-2]} vs {years[-1]})"
    else:
        h1_rev, h1_cost, h2_rev, h2_cost = 0.0, 0.0, 0.0, 0.0
        for d, r, c in zip(dates, revenues, costs):
            if d.month < split_month:
                h1_rev += r
                h1_cost += c
            else:
                h2_rev += r
                h2_cost += c
        roas_prev = h1_rev / h1_cost if h1_cost > 0 else 0
        roas_curr = h2_rev / h2_cost if h2_cost > 0 else 0
        raw_improvement = (roas_curr / roas_prev - 1) if roas_prev > 0 else 0
        method = f"H1 vs H2 (split maand {split_month})"

    efficiency = raw_improvement * conservative_factor

    return {
        "raw_roas_improvement": round(raw_improvement, 4),
        "conservative_factor": conservative_factor,
        "efficiency": round(efficiency, 4),
        "roas_period_1": round(roas_prev, 4),
        "roas_period_2": round(roas_curr, 4),
        "method": method,
    }


def _interpret_elasticity(beta: float) -> str:
    if beta > 1:
        return f"Elastisch ({beta:.2f}): investering rendeert meer dan proportioneel"
    elif beta > 0:
        return f"Inelastisch ({beta:.2f}): positief maar minder dan proportioneel"
    elif beta == 0:
        return "Geen verband"
    else:
        return f"Negatief ({beta:.2f}): mogelijk verzadiging of substitutie"
