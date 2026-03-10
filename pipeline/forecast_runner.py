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
5. Correlatie- en elasticiteitsanalyse (totaal + per platform)
6. Elasticiteit & efficiency uit data → groei-afleiding
7. Forecast genereren per scenario
8. Validatie (backtest)
9. Rapportage exporteren (CSV + Markdown)
"""

from __future__ import annotations
import argparse
import csv
import os
import statistics
import sys
from collections import defaultdict
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pipeline.data_loader import load_daily_data, load_platform_data, extract_series
from models.correlation import correlation_matrix
from models.elasticity import elasticity_simple, elasticity_loglog, calculate_efficiency
from models.seasonal_patterns import weekday_index, monthly_index, year_on_year
from models.baseline import calculate_baseline
from models.growth_scenarios import generate_forecast, scenario_table
from models.outlier_correction import correct_outliers, detect_outliers
from models.validation import accuracy_metrics


# ──────────────────────────────────────────────────────────────────────────────
# YAML parser (lightweight, no external dependency)
# ──────────────────────────────────────────────────────────────────────────────

def load_config(path: str) -> dict:
    """Laad YAML config (simpele parser, geen externe dependency)."""
    config: dict = {}
    current_section: str | None = None
    current_subsection: str | None = None

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            stripped = line.rstrip()
            if not stripped or stripped.lstrip().startswith("#"):
                continue
            indent = len(line) - len(line.lstrip())

            if indent == 0 and ":" in stripped:
                key = stripped.split(":")[0].strip()
                val = _strip_inline_comment(stripped.split(":", 1)[1])
                if val:
                    config[key] = _parse_val(val)
                else:
                    config[key] = {}
                    current_section = key
                    current_subsection = None
            elif indent == 2 and current_section and ":" in stripped:
                key = stripped.split(":")[0].strip()
                val = _strip_inline_comment(stripped.split(":", 1)[1])
                if val:
                    config[current_section][key] = _parse_val(val)
                else:
                    config[current_section][key] = {}
                    current_subsection = key
            elif indent == 4 and current_section and current_subsection and ":" in stripped:
                key = stripped.split(":")[0].strip()
                val = _strip_inline_comment(stripped.split(":", 1)[1])
                config[current_section][current_subsection][key] = _parse_val(val)

    return config


def _strip_inline_comment(raw: str) -> str:
    """Strip inline YAML comments, respecting quoted strings and lists."""
    s = raw.strip()
    if not s:
        return s
    if s[0] in ('"', "'"):
        quote = s[0]
        end = s.find(quote, 1)
        if end != -1:
            return s[1:end]  # return unquoted content
    if s.startswith("["):
        end = s.find("]")
        if end != -1:
            return s[: end + 1]
    idx = s.find(" #")
    if idx > 0:
        return s[:idx].rstrip()
    if s.startswith("#"):
        return ""
    return s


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


def _resolve_path(config_dir: str, path_value: str) -> str:
    """Resolve a config path relative to the config file's directory."""
    if not path_value or os.path.isabs(path_value):
        return path_value
    return os.path.normpath(os.path.join(config_dir, path_value))


# ──────────────────────────────────────────────────────────────────────────────
# Pipeline
# ──────────────────────────────────────────────────────────────────────────────

def run(config_path: str) -> None:
    """Hoofdfunctie: draai de volledige pipeline."""
    print("=" * 80)
    print("FORECAST TOOLKIT - Pipeline")
    print("=" * 80)

    config_path = os.path.abspath(config_path)
    config_dir = os.path.dirname(config_path)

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

    report: dict = {
        "project": project_name,
        "baseline_year": baseline_year,
        "forecast_year": forecast_year,
    }

    # ── Stap 1: Data laden ──────────────────────────────────────────────
    print("\n[1/9] Data laden...")
    daily_csv = _resolve_path(config_dir, data_cfg.get("daily_csv", ""))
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

    all_dates, all_rev, all_cost = extract_series(records)
    base_dates, base_rev, base_cost = extract_series(records, year=baseline_year)
    print(f"  {len(base_dates)} dagen in {baseline_year}")
    report["total_records"] = len(records)
    report["baseline_days"] = len(base_dates)

    # ── Stap 2: Outlier detectie & correctie ────────────────────────────
    print("\n[2/9] Outliercorrectie...")
    method = outlier_cfg.get("method", "manual")
    outliers_detected = []
    if outlier_cfg.get("enabled", True):
        outliers_detected = detect_outliers(base_dates, base_rev, method="zscore")
        print(f"  {len(outliers_detected)} outliers gedetecteerd (z-score)")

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
    report["outliers"] = len(outliers_detected)
    report["outlier_method"] = method

    # ── Stap 3: Baseline ────────────────────────────────────────────────
    print("\n[3/9] Baseline bepalen...")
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
    report["baseline"] = bl

    # ── Stap 4: Patronen ────────────────────────────────────────────────
    print("\n[4/9] Seizoenspatronen berekenen...")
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

    report["weekday_index"] = wd_idx
    report["monthly_index"] = mo_idx
    report["yoy"] = yoy

    # ── Stap 5: Correlatie & elasticiteit ───────────────────────────────
    print("\n[5/9] Correlatie- en elasticiteitsanalyse...")
    data_for_corr: dict[str, list[float]] = {"Revenue": list(base_rev), "Cost": list(base_cost)}

    # Per-platform correlatie als platform_csv beschikbaar is
    platform_csv = _resolve_path(config_dir, data_cfg.get("platform_csv", ""))
    platform_corr_results: list[dict] = []
    if platform_csv and os.path.exists(platform_csv):
        print("  Platform-data laden...")
        plat_records = load_platform_data(
            platform_csv,
            date_col=data_cfg.get("date_column", "Date"),
            date_fmt=data_cfg.get("date_format", "%Y-%m-%d"),
            encoding=data_cfg.get("encoding", "utf-8-sig"),
            decimal_sep=data_cfg.get("decimal_separator", ","),
        )
        plat_base = [r for r in plat_records if r["date"].year == baseline_year]
        per_platform: dict[str, dict[str, list[float]]] = defaultdict(
            lambda: {"cost": [], "revenue": [], "clicks": []}
        )
        for r in plat_base:
            per_platform[r["source"]]["cost"].append(r["cost"])
            per_platform[r["source"]]["revenue"].append(r["revenue"])
            per_platform[r["source"]]["clicks"].append(r["clicks"])

        for src, vals in sorted(per_platform.items()):
            if len(vals["revenue"]) < 10:
                continue
            pdata = {"Revenue": vals["revenue"], "Cost": vals["cost"]}
            if any(v > 0 for v in vals["clicks"]):
                pdata["Clicks"] = vals["clicks"]
            pcorr = correlation_matrix(pdata, "Revenue")
            for cr in pcorr:
                cr["platform"] = src
                platform_corr_results.append(cr)
            print(f"  Platform {src}: {len(vals['revenue'])} records, "
                  f"correlatie(Cost→Rev)={pcorr[0]['r'] if pcorr else 'n/a'}")
    else:
        if platform_csv:
            print(f"  Platform-bestand niet gevonden: {platform_csv} (overgeslagen)")

    corr_results = correlation_matrix(data_for_corr, "Revenue")
    for cr in corr_results:
        print(f"  Totaal - {cr['variable']}: r={cr['r']}, p={cr['p']}, {cr['interpretation']}")

    el_simple = elasticity_simple(base_cost, base_rev)
    print(f"\n  Elasticiteit (dag-over-dag): mean={el_simple['mean']}, median={el_simple['median']}")

    el_loglog = None
    try:
        el_loglog = elasticity_loglog(base_cost, base_rev)
        print(f"  Elasticiteit (log-log): beta={el_loglog['beta_elasticity']}, "
              f"R²={el_loglog['r_squared']}, {el_loglog['interpretation']}")
    except ValueError as e:
        print(f"  Log-log regressie: {e}")

    report["correlation"] = corr_results
    report["platform_correlation"] = platform_corr_results
    report["elasticity_simple"] = el_simple
    report["elasticity_loglog"] = el_loglog

    # ── Stap 6: Elasticiteit & efficiency uit data ──────────────────────
    print("\n[6/9] Elasticiteit & efficiency afleiden uit data...")
    el_val = el_loglog["beta_elasticity"] if el_loglog else el_simple["median"]
    print(f"  Gebruikte elasticiteit: {el_val:.4f} (bron: {'log-log' if el_loglog else 'simple median'})")

    eff_result = calculate_efficiency(all_dates, all_rev, all_cost)
    eff_val = eff_result["efficiency"]
    print(f"  Berekende efficiency: {eff_val:.4f} ({eff_result['method']})")
    print(f"    ROAS periode 1: {eff_result['roas_period_1']:.4f}")
    print(f"    ROAS periode 2: {eff_result['roas_period_2']:.4f}")
    print(f"    Ruwe ROAS-verbetering: {eff_result['raw_roas_improvement']:.4f}")
    print(f"    Conservatief (×{eff_result['conservative_factor']}): {eff_val:.4f}")

    cost_growth = targets.get("cost_growth", 0.087)
    calculated_rev_growth = cost_growth * el_val + eff_val
    print(f"\n  Groeiformule: revenue_growth = cost_growth × elasticiteit + efficiency")
    print(f"  Berekend: {cost_growth:.3f} × {el_val:.4f} + {eff_val:.4f} = {calculated_rev_growth:.4f} ({calculated_rev_growth*100:.1f}%)")

    config_rev_growth = targets.get("revenue_growth")
    if config_rev_growth is not None:
        rev_growth = config_rev_growth
        delta = abs(config_rev_growth - calculated_rev_growth)
        if delta > 0.02:
            print(f"\n  ⚠ Config-target ({config_rev_growth*100:.1f}%) wijkt af van berekende groei "
                  f"({calculated_rev_growth*100:.1f}%). Config-waarde wordt als target gebruikt.")
        else:
            print(f"  Config-target ({config_rev_growth*100:.1f}%) komt overeen met berekende groei.")
    else:
        rev_growth = calculated_rev_growth
        print(f"  Geen revenue_growth in config; berekende waarde ({rev_growth*100:.1f}%) wordt gebruikt.")

    config_eff = targets.get("efficiency_gain")
    if config_eff is not None:
        delta_eff = abs(config_eff - eff_val)
        if delta_eff > 0.01:
            print(f"  ⚠ Config efficiency_gain ({config_eff*100:.1f}%) wijkt af van berekende "
                  f"({eff_val*100:.1f}%). Berekende waarde wordt gebruikt.")

    report["elasticity_used"] = el_val
    report["efficiency"] = eff_result
    report["cost_growth"] = cost_growth
    report["calculated_revenue_growth"] = calculated_rev_growth
    report["revenue_growth_used"] = rev_growth

    # ── Stap 7: Forecast genereren ──────────────────────────────────────
    print(f"\n[7/9] Forecast genereren (rev +{rev_growth*100:.1f}%, cost +{cost_growth*100:.1f}%)...")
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

    target_for_table = config_rev_growth if config_rev_growth is not None else None
    scenarios = scenario_table(el_val, eff_val, target_revenue_growth=target_for_table)
    print("\n  Scenariotabel:")
    if target_for_table is not None:
        print(f"  (target: {target_for_table*100:.1f}% revenue growth)")
    print(f"  {'Kosten %':>10} {'Haalbaar %':>12} {'Eff. nodig':>12} {'Realistisch':>14}")
    for s in scenarios:
        marker = "v" if s["realistic"] else "x"
        print(f"  {s['cost_growth_pct']:>+9.1f}% {s['achievable_growth_pct']:>+11.1f}%  "
              f"{s['required_efficiency_pct']:>+10.1f}%  {marker:>12}")

    report["forecast"] = fc
    report["scenarios"] = scenarios

    # ── Stap 8: Validatie (backtest) ────────────────────────────────────
    print("\n[8/9] Validatie (backtest)...")
    validation_result = _run_backtest(base_dates, base_rev, corrected_rev, wd_idx, mo_idx)
    if validation_result:
        tm = validation_result["test_metrics"]
        print(f"  Train: {validation_result['train_days']} dagen | Test: {validation_result['test_days']} dagen")
        print(f"  MAE:  EUR {tm['mae']:,.2f}")
        print(f"  MAPE: {tm['mape_pct']:.1f}%")
        print(f"  RMSE: EUR {tm['rmse']:,.2f}")
        print(f"  Bias: EUR {tm['bias']:,.2f}")
        print(f"  Totaalfout: {validation_result['total_error_pct']:+.1f}%")
        print(f"  Beoordeling: {tm['interpretation']}")
    else:
        print("  Onvoldoende data voor backtest (< 9 maanden)")
    report["validation"] = validation_result

    # ── Stap 9: Export ──────────────────────────────────────────────────
    print("\n[9/9] Exporteren...")
    out_dir = _resolve_path(config_dir, output_cfg.get("directory", "output"))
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

    report_path = os.path.join(out_dir, f"Forecast_{forecast_year}_Report.md")
    _generate_report(report, report_path)

    print(f"  CSV-bestanden en rapport opgeslagen in {out_dir}/")
    print(f"  Rapport: {report_path}")

    print("\n" + "=" * 80)
    print("PIPELINE VOLTOOID")
    print("=" * 80)


# ──────────────────────────────────────────────────────────────────────────────
# Backtest
# ──────────────────────────────────────────────────────────────────────────────

def _run_backtest(
    dates: list[date],
    revenues: list[float],
    corrected_revenues: list[float],
    wd_idx: dict,
    mo_idx: dict,
    split_month: int = 9,
) -> dict | None:
    """Run een simpele backtest: train op data vóór split_month, voorspel de rest."""
    months_present = {d.month for d in dates}
    if split_month not in months_present or len(months_present) < 9:
        return None

    train_dates, train_vals = [], []
    test_dates, test_vals = [], []

    for d, v in zip(dates, revenues):
        if d.month < split_month:
            train_dates.append(d)
            train_vals.append(v)
        else:
            test_dates.append(d)
            test_vals.append(v)

    if not test_vals or not train_vals:
        return None

    train_mean = statistics.mean(train_vals)
    predicted = []
    for d in test_dates:
        wd_factor = wd_idx.get(d.weekday(), {}).get("index", 1.0)
        mo_factor = mo_idx.get(d.month, {}).get("index", 1.0)
        predicted.append(train_mean * wd_factor * mo_factor)

    metrics = accuracy_metrics(test_vals, predicted)
    actual_total = sum(test_vals)
    predicted_total = sum(predicted)

    return {
        "split_month": split_month,
        "train_days": len(train_dates),
        "test_days": len(test_dates),
        "test_metrics": metrics,
        "actual_total": round(actual_total, 2),
        "predicted_total": round(predicted_total, 2),
        "total_error_pct": round(
            (predicted_total - actual_total) / actual_total * 100, 2
        ) if actual_total != 0 else 0,
    }


# ──────────────────────────────────────────────────────────────────────────────
# Markdown rapport
# ──────────────────────────────────────────────────────────────────────────────

def _generate_report(report: dict, filepath: str) -> None:
    """Genereer een samenvattend markdown-rapport."""
    lines = [
        f"# Forecast Rapport — {report['project']}",
        "",
        f"**Baseline jaar:** {report['baseline_year']}  ",
        f"**Forecast jaar:** {report['forecast_year']}  ",
        f"**Aantal records:** {report['total_records']}  ",
        f"**Dagen in baseline:** {report['baseline_days']}  ",
        "",
        "---",
        "",
        "## 1. Baseline",
        "",
    ]

    bl = report.get("baseline", {})
    if bl:
        lines += [
            f"| Metric | Waarde |",
            f"|--------|--------|",
            f"| Werkelijke revenue | EUR {bl['actual_revenue']:,.2f} |",
            f"| Geschat (ontbrekend) | EUR {bl['estimated_revenue']:,.2f} |",
            f"| **Totaal baseline revenue** | **EUR {bl['total_baseline_revenue']:,.2f}** |",
            f"| Totaal baseline kosten | EUR {bl['total_baseline_cost']:,.2f} |",
            "",
        ]

    lines += [
        "## 2. Outliers",
        "",
        f"Methode: **{report.get('outlier_method', 'n/a')}** | "
        f"Gedetecteerd: **{report.get('outliers', 0)}** outliers",
        "",
        "## 3. Seizoenspatronen",
        "",
        "### Weekdagen",
        "",
        "| Dag | Index | N |",
        "|-----|-------|---|",
    ]
    for wd in sorted(report.get("weekday_index", {})):
        d = report["weekday_index"][wd]
        lines.append(f"| {d['weekday_name']} | {d['index']:.3f} | {d['count']} |")

    lines += [
        "",
        "### Maanden",
        "",
        "| Maand | Index | N |",
        "|-------|-------|---|",
    ]
    for mo in sorted(report.get("monthly_index", {})):
        d = report["monthly_index"][mo]
        lines.append(f"| {d['month_name']} | {d['index']:.3f} | {d['count']} |")

    yoy = report.get("yoy", [])
    if yoy:
        lines += [
            "",
            "### Jaar-op-jaar",
            "",
            "| Jaar | Dagen | Gem. dagelijks | YoY groei |",
            "|------|-------|----------------|-----------|",
        ]
        for y in yoy:
            g = f"{y['yoy_growth_pct']:+.1f}%" if "yoy_growth_pct" in y else "—"
            lines.append(f"| {y['year']} | {y['days']} | EUR {y['avg_daily']:.2f} | {g} |")

    lines += [
        "",
        "## 4. Correlatie & Elasticiteit",
        "",
    ]
    for cr in report.get("correlation", []):
        lines.append(f"- **{cr['variable']}**: r={cr['r']}, p={cr['p']}, "
                      f"95%-CI [{cr.get('ci_low', '?')}, {cr.get('ci_high', '?')}] — {cr['interpretation']}")

    if report.get("platform_correlation"):
        lines += ["", "### Per platform", ""]
        for cr in report["platform_correlation"]:
            lines.append(f"- **{cr['platform']}** — {cr['variable']}: r={cr['r']}, p={cr['p']}")

    el_s = report.get("elasticity_simple", {})
    el_l = report.get("elasticity_loglog")
    lines += [
        "",
        f"**Elasticiteit (dag-over-dag):** mean={el_s.get('mean')}, median={el_s.get('median')}, "
        f"std={el_s.get('std')}, n={el_s.get('n_pairs')}",
    ]
    if el_l:
        lines.append(
            f"**Elasticiteit (log-log):** beta={el_l['beta_elasticity']}, "
            f"R²={el_l['r_squared']}, SE={el_l['se_beta']} — {el_l['interpretation']}"
        )

    lines += [
        "",
        "## 5. Groei-afleiding",
        "",
        f"- **Elasticiteit (gebruikt):** {report.get('elasticity_used', '?')}",
    ]
    eff = report.get("efficiency", {})
    if eff:
        lines += [
            f"- **Efficiency ({eff.get('method', '?')}):** {eff.get('efficiency', '?')} "
            f"(ruwe ROAS-verbetering: {eff.get('raw_roas_improvement', '?')}, "
            f"conservatief ×{eff.get('conservative_factor', '?')})",
        ]
    lines += [
        f"- **Kostengroei:** {report.get('cost_growth', 0)*100:.1f}%",
        f"- **Berekende omzetgroei:** {report.get('calculated_revenue_growth', 0)*100:.1f}%",
        f"- **Gebruikte omzetgroei:** {report.get('revenue_growth_used', 0)*100:.1f}%",
        "",
    ]

    fc = report.get("forecast", {})
    totals = fc.get("totals", {})
    if totals:
        lines += [
            f"## 6. Forecast {report['forecast_year']}",
            "",
            f"| Metric | Waarde |",
            f"|--------|--------|",
            f"| Revenue | EUR {totals['revenue']:,.2f} ({totals['revenue_growth_pct']:+.1f}%) |",
            f"| Kosten | EUR {totals['cost']:,.2f} ({totals['cost_growth_pct']:+.1f}%) |",
            f"| ROAS | {totals['roas']} |",
            "",
        ]

    scenarios = report.get("scenarios", [])
    if scenarios:
        lines += [
            "### Scenariotabel",
            "",
            "| Kosten % | Haalbaar % | Eff. nodig | Realistisch |",
            "|----------|------------|------------|-------------|",
        ]
        for s in scenarios:
            marker = "Ja" if s["realistic"] else "Nee"
            lines.append(
                f"| {s['cost_growth_pct']:+.1f}% | {s['achievable_growth_pct']:+.1f}% | "
                f"{s['required_efficiency_pct']:+.1f}% | {marker} |"
            )
        lines.append("")

    val = report.get("validation")
    if val:
        tm = val["test_metrics"]
        lines += [
            "## 7. Validatie (backtest)",
            "",
            f"Split: maand {val['split_month']} | Train: {val['train_days']} dagen | Test: {val['test_days']} dagen",
            "",
            "| Metric | Waarde |",
            "|--------|--------|",
            f"| MAE | EUR {tm['mae']:,.2f} |",
            f"| MAPE | {tm['mape_pct']:.1f}% |",
            f"| RMSE | EUR {tm['rmse']:,.2f} |",
            f"| Bias | EUR {tm['bias']:,.2f} |",
            f"| Totaalfout | {val['total_error_pct']:+.1f}% |",
            f"| Beoordeling | {tm['interpretation']} |",
            "",
        ]
    else:
        lines += [
            "## 7. Validatie",
            "",
            "Onvoldoende data voor backtest.",
            "",
        ]

    lines += [
        "---",
        f"*Gegenereerd door Forecast Toolkit*",
    ]

    with open(filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


# ──────────────────────────────────────────────────────────────────────────────
# CSV export
# ──────────────────────────────────────────────────────────────────────────────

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
