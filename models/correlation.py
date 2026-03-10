"""
Correlatie-analyse
==================
Pearson-correlatie met significantietoets (t-toets) en betrouwbaarheidsinterval.

Gebruik:
    from models.correlation import correlation_matrix, pearson

Wanneer inzetten:
    - Verkenning: welke marketing-metrics hangen samen met omzet?
    - Vereiste: minimaal ~30 observaties; lineair verband.
    - Beperking: correlatie != causaliteit; confounders (bijv. seizoen) kunnen
      een schijnverband opleveren.
"""

from __future__ import annotations
import math
from typing import Sequence


def pearson(x: Sequence[float], y: Sequence[float]) -> dict:
    """Bereken Pearson r, t-waarde, p-waarde (tweezijdig) en 95%-CI.

    Returns dict met keys: r, t, p, ci_low, ci_high, n, interpretation.
    """
    if len(x) != len(y):
        raise ValueError("x en y moeten even lang zijn")
    n = len(x)
    if n < 3:
        raise ValueError("Minimaal 3 datapunten nodig")

    sx = sum(x)
    sy = sum(y)
    sxy = sum(xi * yi for xi, yi in zip(x, y))
    sx2 = sum(xi * xi for xi in x)
    sy2 = sum(yi * yi for yi in y)

    num = n * sxy - sx * sy
    den = math.sqrt((n * sx2 - sx * sx) * (n * sy2 - sy * sy))
    r = num / den if den != 0 else 0.0

    # t-toets
    if abs(r) >= 1.0:
        t_val = float("inf")
    else:
        t_val = r * math.sqrt((n - 2) / (1 - r * r))

    p_val = _t_to_p_approx(t_val, n - 2)

    # Fisher-z 95%-CI
    ci_low, ci_high = _fisher_z_ci(r, n, alpha=0.05)

    return {
        "r": round(r, 4),
        "t": round(t_val, 4),
        "p": round(p_val, 6),
        "ci_low": round(ci_low, 4),
        "ci_high": round(ci_high, 4),
        "n": n,
        "interpretation": _interpret(r, p_val),
    }


def correlation_matrix(
    data: dict[str, Sequence[float]], target_key: str
) -> list[dict]:
    """Bereken correlatie van elke variabele met de target.

    Parameters
    ----------
    data : dict met key=variabele-naam, value=lijst floats (alle even lang).
    target_key : naam van de target-variabele (bijv. 'Revenue').

    Returns
    -------
    Lijst dicts gesorteerd op |r| aflopend.
    """
    target = data[target_key]
    results = []
    for key, values in data.items():
        if key == target_key:
            continue
        try:
            result = pearson(values, target)
            result["variable"] = key
            results.append(result)
        except ValueError:
            continue
    results.sort(key=lambda d: abs(d["r"]), reverse=True)
    return results


# ---------------------------------------------------------------------------
# Hulpfuncties
# ---------------------------------------------------------------------------

def _interpret(r: float, p: float) -> str:
    """Kwalitatieve interpretatie van Pearson r."""
    abs_r = abs(r)
    if abs_r >= 0.7:
        strength = "Zeer sterk"
    elif abs_r >= 0.5:
        strength = "Sterk"
    elif abs_r >= 0.3:
        strength = "Matig"
    elif abs_r >= 0.1:
        strength = "Zwak"
    else:
        strength = "Verwaarloosbaar"
    direction = "positief" if r >= 0 else "negatief"
    sig = "significant" if p < 0.05 else "niet significant"
    return f"{strength} {direction} ({sig}, p={p:.4f})"


def _fisher_z_ci(r: float, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Fisher-z transformatie voor betrouwbaarheidsinterval."""
    if n < 4:
        return (-1.0, 1.0)
    r_clamped = max(-0.9999, min(0.9999, r))
    z = 0.5 * math.log((1 + r_clamped) / (1 - r_clamped))
    se = 1.0 / math.sqrt(n - 3)
    z_crit = 1.96 if alpha == 0.05 else 2.576
    z_low = z - z_crit * se
    z_high = z + z_crit * se
    r_low = (math.exp(2 * z_low) - 1) / (math.exp(2 * z_low) + 1)
    r_high = (math.exp(2 * z_high) - 1) / (math.exp(2 * z_high) + 1)
    return (r_low, r_high)


def _t_to_p_approx(t: float, df: int) -> float:
    """Benadering tweezijdige p-waarde uit t en df (geen scipy nodig)."""
    if df <= 0:
        return 1.0
    x = df / (df + t * t)
    p_one_tail = 0.5 * _regularized_incomplete_beta(df / 2, 0.5, x)
    return min(2 * p_one_tail, 1.0)


def _regularized_incomplete_beta(a: float, b: float, x: float) -> float:
    """Lentz's continued-fraction voor I_x(a,b). Voldoende nauwkeurig voor p-waarden."""
    if x < 0 or x > 1:
        return 0.0
    if x == 0 or x == 1:
        return x

    lbeta = math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)
    front = math.exp(a * math.log(x) + b * math.log(1 - x) - lbeta) / a

    # Modified Lentz
    TINY = 1e-30
    f = TINY
    c = TINY
    d = 0.0
    for m in range(200):
        if m == 0:
            num = 1.0
        elif m % 2 == 0:
            k = m // 2
            num = k * (b - k) * x / ((a + 2 * k - 1) * (a + 2 * k))
        else:
            k = (m - 1) // 2 + 1
            num = -(a + k) * (a + b + k) * x / ((a + 2 * k) * (a + 2 * k + 1))
        d = 1.0 + num * d
        if abs(d) < TINY:
            d = TINY
        d = 1.0 / d
        c = 1.0 + num / c
        if abs(c) < TINY:
            c = TINY
        delta = c * d
        f *= delta
        if abs(delta - 1.0) < 1e-10:
            break
    return front * f
