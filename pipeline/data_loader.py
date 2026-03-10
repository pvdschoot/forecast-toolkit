"""
Data Loader
============
Generieke CSV-inlezer die werkt met elke klant, ongeacht kolomnamen of formaat.
Configuratie via config.yaml.
"""

from __future__ import annotations
import csv
import os
from datetime import datetime, date
from typing import Any


def parse_number(value: str, decimal_sep: str = ",") -> float:
    """Parse een getal uit CSV, rekening houdend met NL/US formaat."""
    if not value or value.strip() in ("", "-", "N/A"):
        return 0.0
    cleaned = value.strip().replace("€", "").replace(" ", "")
    if decimal_sep == ",":
        cleaned = cleaned.replace(".", "").replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def load_daily_data(
    filepath: str,
    date_col: str = "Date",
    date_fmt: str = "%Y-%m-%d",
    revenue_col: str = "Revenue",
    cost_col: str = "Cost",
    transactions_col: str | None = "Transactions",
    encoding: str = "utf-8-sig",
    decimal_sep: str = ",",
) -> list[dict]:
    """Laad dagelijkse data uit CSV.

    Returns lijst dicts met keys: date, revenue, cost, transactions.
    """
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Bestand niet gevonden: {filepath}")

    records = []
    with open(filepath, "r", encoding=encoding) as f:
        reader = csv.DictReader(f, delimiter=_detect_delimiter(filepath, encoding))
        for row in reader:
            try:
                d = datetime.strptime(row[date_col].strip(), date_fmt).date()
                rec = {
                    "date": d,
                    "revenue": parse_number(row.get(revenue_col, "0"), decimal_sep),
                    "cost": parse_number(row.get(cost_col, "0"), decimal_sep),
                }
                if transactions_col and transactions_col in row:
                    rec["transactions"] = parse_number(row[transactions_col], decimal_sep)
                records.append(rec)
            except (ValueError, KeyError):
                continue
    return records


def load_platform_data(
    filepath: str,
    date_col: str = "Date",
    date_fmt: str = "%Y-%m-%d",
    source_col: str = "Traffic_source",
    clicks_col: str = "Clicks",
    cost_col: str = "Cost",
    impressions_col: str = "Impressions",
    revenue_col: str = "Revenue",
    encoding: str = "utf-8-sig",
    decimal_sep: str = ",",
) -> list[dict]:
    """Laad platform-level data (meerdere rijen per dag)."""
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Bestand niet gevonden: {filepath}")

    records = []
    with open(filepath, "r", encoding=encoding) as f:
        reader = csv.DictReader(f, delimiter=_detect_delimiter(filepath, encoding))
        for row in reader:
            try:
                d = datetime.strptime(row[date_col].strip(), date_fmt).date()
                records.append({
                    "date": d,
                    "source": row.get(source_col, "Unknown").strip(),
                    "clicks": parse_number(row.get(clicks_col, "0"), decimal_sep),
                    "cost": parse_number(row.get(cost_col, "0"), decimal_sep),
                    "impressions": parse_number(row.get(impressions_col, "0"), decimal_sep),
                    "revenue": parse_number(row.get(revenue_col, "0"), decimal_sep),
                })
            except (ValueError, KeyError):
                continue
    return records


def extract_series(
    records: list[dict],
    year: int | None = None,
) -> tuple[list[date], list[float], list[float]]:
    """Extraheer (dates, revenues, costs) uit records, optioneel gefilterd op jaar."""
    filtered = [r for r in records if (year is None or r["date"].year == year)]
    filtered.sort(key=lambda r: r["date"])
    dates = [r["date"] for r in filtered]
    revenues = [r["revenue"] for r in filtered]
    costs = [r["cost"] for r in filtered]
    return dates, revenues, costs


def _detect_delimiter(filepath: str, encoding: str) -> str:
    """Detecteer delimiter (komma, puntkomma, tab)."""
    with open(filepath, "r", encoding=encoding) as f:
        first_line = f.readline()
    if "\t" in first_line:
        return "\t"
    if first_line.count(";") > first_line.count(","):
        return ";"
    return ","
