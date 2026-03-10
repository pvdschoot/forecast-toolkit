#!/usr/bin/env python3
"""
Forecast Runner - Orchestratie
==============================
Draai de volledige forecast-pipeline vanuit de command line:

    python -m pipeline.forecast_runner --config config/config.yaml

Stappen:
1. Data laden
2. Outliercorrectie (voor patronen)
3. Baseline bepalen
4. Patronen berekenen (weekdag, maand)
5. Correlatie- en elasticiteitsanalyse
6. Forecast genereren per scenario
7. Validatie (backtest)
8. Rapportage exporteren
"""

from __future__ import annotations
import argparse
import csv
import os
import sys

# Voeg root toe aan path zodat imports werken
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pipeline.data_loader import load_daily_data, extract_series
from models.correlation import correlation_matrix
from models.elasticity import elasticity_simple, elasticity_loglog
from models.seasonal_patterns import weekday_index, monthly_index, year_on_year
from models.baseline import calculate_baseline
from models.growth_scenarios import generate_forecast, scenario_table
from models.outlier_correction import correct_outliers, detect_outliers
from models.validation import accuracy_metrics


def load_config(path: str) -> dict:
    """Laad YAML config (simpele parser, geen externe dependency)."""
    config = {}
    current_section = None
    current_subsection = None

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            stripped = line.rstrip()
            if not stripped or stripped.startswith("#"):
                continue
            indent = len(line) - len(line.lstrip())

            if indent == 0 and ":" in stripped:
                key = stripped.split(":")[0].strip()
                val = stripped.split(":", 1)[1].strip()
                if val:
                    config[key] = _parse_val(val)
                else:
                    config[key] = {}
                    current_section = key
                    current_subsection = None
            elif indent == 2 and current_section and ":" in stripped:
                key = stripped.split(":")[0].strip()
                val = stripped.split(":", 1)[1].strip()
                if val:
                    config[current_section][key] = _parse_val(val)
                else:
                    config[current_section][key] = {}
                    current_subsection = key
            elif indent == 4 and current_section and current_subsection and ":" in stripped:
                key = stripped.split(":")[0].strip()
                val = stripped.split(":", 1)[1].strip()
                config[current_section][current_subsection][key] = _parse_val(val)

    return config


def _parse_val(val: str):
    """Parse YAML-waarde naar Python type."""
    val = val.strip().strip('"').strip("'")
    if val.lower() in ("true", "yes"):
        return True
    if val.lower() in ("false", "no"):
        return False
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1]
        return [_parse_val(v.strip()) for v in inner.split(",") if v.strip()]
    try:
        if "." in val:
            return float(val)
        return int(val)
    except ValueError:
        return val


def run(config_path: str) -> None:
    """Hoofdfunctie: draai de volledige pipeline."""
    print("=" * 80)
    print("FORECAST TOOLKIT - Pipeline")
    print("=" * 80)

    cfg = load_config(config_path)
    data_cfg = cfg.get("data", {})
    targets = cfg.get("targets", {})
    outlier_cfg = cfg.get("outlier_correction", {})
    baseline_cfg = cfg.get("baseline", {})
    output_cfg = cfg.get("output", {})

    project_name = cfg.get("project", {}).get("name", "Project")
    forecast_year = cfg.get("project", {}).get("year_forecast", 2026)
    baseline_year = cfg.get("project", {}).get("year_baseline", 2025)

    print(f"\nProject: {project_name}")
    print(f"Baseline: {baseline_year} | Forecast: {forecast_year}")

    # ── Stap 1: Data laden ──────────────────────────────────────────────
    print("\n[1/7] Data laden...")
    daily_csv = data_cfg.get("daily_csv", "")
    if not daily_csv or not os.path.exists(daily_csv):
        print(f"  FOUT: Bestand niet gevonden: {daily_csv}")
        print("  Maak een config.yaml aan (kopieer example_config.yaml) en")
        print("  vul het pad naar je dagelijkse data in bij data.daily_csv.")
        return

    records = load_daily_data(
        daily_csv,
        date_col=data_cfg.get("date_column", "Date"),
        date_fmt=data_cfg.get("date_format", "%Y-%m-%d"),
        revenue_col=data_cfg.get("revenue_column", "Revenue"),
        cost_col=data_cfg.get("cost_column", "Cost"),
        transactions_col=data_cfg.get("transactions_column"),
        encoding=data_cfg.get("encoding", "utf-8-sig"),
        decimal_sep=data_cfg.get("decimal_separator", ","),
    )
    print(f"  {len(records)} records geladen")

    # Filter op baseline-jaar + eventueel eerdere jaren
    all_dates, all_rev, all_cost = extract_series(records)
    base_dates, base_rev, base_cost = extract_series(records, year=baseline_year)
    print(f"  {len(base_dates)} dagen in {baseline_year}")

    # ── Stap 2: Outlier detectie & correctie ────────────────────────────
    print("\n[2/7] Outliercorrectie...")
    method = outlier_cfg.get("method", "manual")
    if outlier_cfg.get("enabled", True):
        outliers = detect_outliers(base_dates, base_rev, method="zscore")
        print(f"  {len(outliers)} outliers gedetecteerd (z-score)")

        if method == "manual":
            mc = outlier_cfg.get("manual_corrections", {})
            corrections = {int(k): float(v) for k, v in mc.items()} if mc else {}
        else:
            corrections = {}

        corrected_rev = correct_outliers(
            base_dates, base_rev,
            method=method,
            manual_corrections=corrections,
            iqr_multiplier=outlier_cfg.get("iqr_multiplier", 1.5),
            zscore_threshold=outlier_cfg.get("zscore_threshold", 2.0),
        )
    else:
        corrected_rev = list(base_rev)
        print("  Uitgeschakeld")

    # ── Stap 3: Baseline ────────────────────────────────────────────────
    print("\n[3/7] Baseline bepalen...")
    extrap_months = baseline_cfg.get("extrapolation_months", [11, 12])
    if isinstance(extrap_months, str):
        extrap_months = [int(x) for x in extrap_months.strip("[]").split(",")]
    exclude_months = baseline_cfg.get("exclude_months_from_avg", [6, 7])
    if isinstance(exclude_months, str):
        exclude_months = [int(x) for x in exclude_months.strip("[]").split(",")]

    bl = calculate_baseline(
        base_dates, base_rev, base_cost,
        target_year=baseline_year,
        extrapolate_months=extrap_months,
        exclude_months_from_avg=exclude_months,
    )
    print(f"  Werkelijke revenue: EUR {bl['actual_revenue']:,.2f}")
    print(f"  Geschat (ontbrekend): EUR {bl['estimated_revenue']:,.2f}")
    print(f"  TOTAAL baseline: EUR {bl['total_baseline_revenue']:,.2f}")

    # ── Stap 4: Patronen ────────────────────────────────────────────────
    print("\n[4/7] Seizoenspatronen berekenen...")
    wd_idx = weekday_index(base_dates, corrected_rev)
    mo_idx = monthly_index(base_dates, corrected_rev)
    yoy = year_on_year(all_dates, all_rev)

    for wd in sorted(wd_idx):
        d = wd_idx[wd]
        print(f"  {d['weekday_name']}: index {d['index']:.3f} (n={d['count']})")
    print()
    for mo in sorted(mo_idx):
        d = mo_idx[mo]
        print(f"  {d['month_name']}: index {d['index']:.3f} (n={d['count']})")

    # ── Stap 5: Correlatie & elasticiteit ───────────────────────────────
    print("\n[5/7] Correlatie- en elasticiteitsanalyse...")
    data_for_corr = {"Revenue": base_rev, "Cost": base_cost}
    corr_results = correlation_matrix(data_for_corr, "Revenue")
    for cr in corr_results:
        print(f"  {cr['variable']}: r={cr['r']}, p={cr['p']}, {cr['interpretation']}")

    el_simple = elasticity_simple(base_cost, base_rev)
    print(f"\n  Elasticiteit (dag-over-dag): mean={el_simple['mean']}, median={el_simple['median']}")

    try:
        el_loglog = elasticity_loglog(base_cost, base_rev)
        print(f"  Elasticiteit (log-log): beta={el_loglog['beta_elasticity']}, "
              f"R²={el_loglog['r_squared']}, {el_loglog['interpretation']}")
    except ValueError as e:
        el_loglog = None
        print(f"  Log-log regressie: {e}")

    # ── Stap 6: Forecast genereren ──────────────────────────────────────
    print("\n[6/7] Forecast genereren...")
    rev_growth = targets.get("revenue_growth", 0.15)
    cost_growth = targets.get("cost_growth", 0.087)

    fc = generate_forecast(
        baseline_revenue=bl["total_baseline_revenue"],
        baseline_cost=bl["total_baseline_cost"],
        revenue_growth=rev_growth,
        cost_growth=cost_growth,
        weekday_index=wd_idx,
        monthly_index=mo_idx,
        forecast_year=forecast_year,
    )
    totals = fc["totals"]
    print(f"  Revenue {forecast_year}: EUR {totals['revenue']:,.2f} ({totals['revenue_growth_pct']:+.1f}%)")
    print(f"  Kosten {forecast_year}: EUR {totals['cost']:,.2f} ({totals['cost_growth_pct']:+.1f}%)")
    print(f"  ROAS: {totals['roas']}")

    # Scenariotabel
    eff = targets.get("efficiency_gain", 0.044)
    el_val = el_loglog["beta_elasticity"] if el_loglog else el_simple["mean"]
    scenarios = scenario_table(el_val, eff)
    print("\n  Scenariotabel:")
    print(f"  {'Kosten %':>10} {'Revenue %':>12} {'Realistisch':>14}")
    for s in scenarios:
        marker = "v" if s["realistic"] else "x"
        print(f"  {s['cost_growth_pct']:>+9.1f}% {s['revenue_growth_pct']:>+11.1f}%  {marker:>12}")

    # ── Stap 7: Export ──────────────────────────────────────────────────
    print("\n[7/7] Exporteren...")
    out_dir = output_cfg.get("directory", "output")
    os.makedirs(out_dir, exist_ok=True)

    _export_csv(
        os.path.join(out_dir, f"Forecast_{forecast_year}_Daily.csv"),
        fc["daily"],
        ["date", "weekday", "month_name", "week", "revenue", "cost", "roas"],
    )
    _export_csv(
        os.path.join(out_dir, f"Forecast_{forecast_year}_Weekly.csv"),
        fc["weekly"],
        ["week", "start", "days", "revenue", "cost", "roas"],
    )
    _export_csv(
        os.path.join(out_dir, f"Forecast_{forecast_year}_Monthly.csv"),
        fc["monthly"],
        ["month", "month_name", "days", "revenue", "cost", "roas", "avg_daily_revenue"],
    )
    print(f"  Bestanden opgeslagen in {out_dir}/")

    print("\n" + "=" * 80)
    print("PIPELINE VOLTOOID")
    print("=" * 80)


def _export_csv(filepath: str, rows: list[dict], fieldnames: list[str]) -> None:
    with open(filepath, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Forecast Toolkit Pipeline")
    parser.add_argument("--config", default="config/config.yaml", help="Pad naar config.yaml")
    args = parser.parse_args()
    run(args.config)
