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


def _interpret_elasticity(beta: float) -> str:
    if beta > 1:
        return f"Elastisch ({beta:.2f}): investering rendeert meer dan proportioneel"
    elif beta > 0:
        return f"Inelastisch ({beta:.2f}): positief maar minder dan proportioneel"
    elif beta == 0:
        return "Geen verband"
    else:
        return f"Negatief ({beta:.2f}): mogelijk verzadiging of substitutie"
