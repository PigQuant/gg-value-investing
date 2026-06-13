from __future__ import annotations

import argparse
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
import yfinance as yf

from common import clean_for_json, first_available_row, normalize_hk_symbol, save_json, scalar_float


def annual_dividends(ticker: yf.Ticker, include_current_year: bool) -> pd.Series:
    dividends = ticker.dividends
    if dividends is None or dividends.empty:
        return pd.Series(dtype=float)
    grouped = dividends.groupby(dividends.index.year).sum().sort_index()
    if not include_current_year:
        grouped = grouped[grouped.index < date.today().year]
    return grouped


def values_by_year(series: pd.Series) -> dict[int, float]:
    output: dict[int, float] = {}
    if series is None or series.empty:
        return output
    for period, value in series.dropna().items():
        year = period.year if isinstance(period, pd.Timestamp) else int(str(period)[:4])
        numeric = scalar_float(value)
        if numeric is not None:
            output[year] = numeric
    return output


def payout_summary(series: pd.Series) -> dict[str, float] | None:
    if series.empty:
        return None
    return {
        "min": float(series.min()),
        "p25": float(series.quantile(0.25)),
        "median": float(series.median()),
        "mean": float(series.mean()),
        "max": float(series.max()),
    }


def latest_recent(series: pd.Series, max_years: int) -> pd.Series:
    if series.empty:
        return series
    return series.sort_index().tail(max_years)


def build_result(symbol: str, max_years: int, include_current_year: bool) -> dict[str, Any]:
    normalized = normalize_hk_symbol(symbol)
    ticker = yf.Ticker(normalized)
    income = ticker.income_stmt
    cashflow = ticker.cashflow

    dividends_by_year = annual_dividends(ticker, include_current_year)
    net_income_by_year = values_by_year(
        first_available_row(
            income,
            [
                "Net Income",
                "Normalized Income",
                "Net Income Common Stockholders",
                "Net Income From Continuing Operation Net Minority Interest",
            ],
        )
    )
    eps_by_year = values_by_year(first_available_row(income, ["Diluted EPS", "Basic EPS"]))
    shares_by_year = values_by_year(first_available_row(income, ["Diluted Average Shares", "Basic Average Shares"]))
    dividends_paid_by_year = values_by_year(
        first_available_row(cashflow, ["Cash Dividends Paid", "Common Stock Dividend Paid"])
    )

    methods: dict[str, dict[int, float]] = {"eps": {}, "cashflow_total": {}, "shares_total": {}}
    for year, dividend_per_share in dividends_by_year.items():
        eps = eps_by_year.get(int(year))
        if eps and eps > 0:
            methods["eps"][int(year)] = float(dividend_per_share / eps)

        shares = shares_by_year.get(int(year))
        net_income = net_income_by_year.get(int(year))
        if shares and shares > 0 and net_income and net_income > 0:
            methods["shares_total"][int(year)] = float(dividend_per_share * shares / net_income)

    for year, dividends_paid in dividends_paid_by_year.items():
        net_income = net_income_by_year.get(year)
        if net_income and net_income > 0:
            methods["cashflow_total"][year] = float(abs(dividends_paid) / net_income)

    method_series = {
        name: latest_recent(pd.Series(values, dtype=float), max_years)
        for name, values in methods.items()
        if values
    }
    summaries = {
        name: payout_summary(series)
        for name, series in method_series.items()
        if payout_summary(series) is not None
    }

    recommended_method = None
    recommended_ratio = None
    for candidate in ("cashflow_total", "eps", "shares_total"):
        series = method_series.get(candidate)
        if series is not None and not series.empty:
            recommended_method = candidate
            recommended_ratio = float(series.quantile(0.25))
            break

    return {
        "symbol": normalized,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "include_current_year": include_current_year,
        "max_years": max_years,
        "annual_dividends_per_share": {str(k): float(v) for k, v in dividends_by_year.items()},
        "inputs": {
            "net_income": {str(k): v for k, v in sorted(net_income_by_year.items())},
            "eps": {str(k): v for k, v in sorted(eps_by_year.items())},
            "average_shares": {str(k): v for k, v in sorted(shares_by_year.items())},
            "cash_dividends_paid": {str(k): v for k, v in sorted(dividends_paid_by_year.items())},
        },
        "methods": {
            name: {str(k): float(v) for k, v in series.sort_index().items()}
            for name, series in method_series.items()
        },
        "summaries": summaries,
        "recommended": {
            "method": recommended_method,
            "ratio": recommended_ratio,
            "rule": "recent complete-year 25th percentile; prefer cashflow_total, then eps, then shares_total",
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Estimate HK stock historical dividend payout ratios.")
    parser.add_argument("symbol", help="HK ticker, e.g. 0001.HK")
    parser.add_argument("--max-years", type=int, default=5, help="Recent complete years used in estimates.")
    parser.add_argument("--include-current-year", action="store_true", help="Include current calendar year dividends.")
    parser.add_argument("--output", help="Write JSON result to this path.")
    args = parser.parse_args()

    result = build_result(args.symbol, args.max_years, args.include_current_year)
    if args.output:
        save_json(Path(args.output), result)
        print(args.output)
    else:
        print(json.dumps(clean_for_json(result), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
