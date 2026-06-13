from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import yfinance as yf

from calculate_dividend_payout import build_result as build_payout_result
from common import (
    clean_for_json,
    first_available_row,
    latest_value,
    normalize_hk_symbol,
    save_json,
    scalar_float,
)


DEFAULT_FIELD_SELECTION = {
    "operating_cash_inflow": ["Operating Cash Flow"],
    "maintenance_or_growth_capex": ["Capital Expenditure"],
    "one_off_cash_inflow": ["Sale Of Investment", "Sale Of Business", "Sale Of PPE", "Sale Of Intangibles"],
    "necessary_cash_outflow": [],
    "cash_reserve": [
        "Cash Cash Equivalents And Short Term Investments",
        "Cash And Cash Equivalents",
        "Cash Financial",
        "Cash Equivalents",
    ],
    "notes": ["Default heuristic selection. Prefer AI field-selection JSON for company-specific analysis."],
}


def load_field_selection(path: str | None) -> tuple[dict[str, Any], str]:
    if not path:
        return DEFAULT_FIELD_SELECTION, "default_heuristic"
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data, "ai_or_user_json"


def row_value(frame: pd.DataFrame, field: str, period: Any) -> float | None:
    if frame is None or frame.empty or field not in frame.index or period not in frame.columns:
        return None
    return scalar_float(frame.loc[field, period])


def sum_signed(frame: pd.DataFrame, fields: list[str], period: Any) -> tuple[float, dict[str, float]]:
    total = 0.0
    used = {}
    for field in fields:
        value = row_value(frame, field, period)
        if value is not None:
            total += value
            used[field] = value
    return total, used


def sum_abs(frame: pd.DataFrame, fields: list[str], period: Any) -> tuple[float, dict[str, float]]:
    total = 0.0
    used = {}
    for field in fields:
        value = row_value(frame, field, period)
        if value is not None:
            total += abs(value)
            used[field] = value
    return total, used


def sum_positive(frame: pd.DataFrame, fields: list[str], period: Any) -> tuple[float, dict[str, float]]:
    total = 0.0
    used = {}
    for field in fields:
        value = row_value(frame, field, period)
        if value is not None and value > 0:
            total += value
            used[field] = value
    return total, used


def first_balance_value(balance_sheet: pd.DataFrame, fields: list[str]) -> tuple[str | None, str | None, float | None]:
    for field in fields:
        period, value = latest_value(first_available_row(balance_sheet, [field]))
        if value is not None:
            return field, period, value
    return None, None, None


def pessimistic_net_income(income: pd.DataFrame) -> dict[str, Any]:
    series = first_available_row(
        income,
        [
            "Net Income",
            "Normalized Income",
            "Net Income Common Stockholders",
            "Net Income From Continuing Operation Net Minority Interest",
        ],
    )
    if series.empty:
        return {"value": None, "status": "missing_net_income"}

    ordered = series.dropna().sort_index()
    recent = ordered.tail(3)
    latest_period = recent.index[-1]
    latest = float(recent.iloc[-1])
    if len(recent) >= 2 and latest < float(recent.iloc[0]):
        base = latest
        rule = "declining_recent_profit_latest_year"
    else:
        base = min(latest, float(recent.mean()))
        rule = "min_latest_or_recent_3y_average"

    return {
        "value": base * 0.8,
        "base_before_20pct_discount": base,
        "latest_net_income": latest,
        "latest_period": latest_period.date().isoformat() if isinstance(latest_period, pd.Timestamp) else str(latest_period),
        "rule": rule,
        "status": "complete",
    }


def market_snapshot(ticker: yf.Ticker) -> dict[str, Any]:
    info = ticker.info
    fast_info = dict(ticker.fast_info)
    market_cap = info.get("marketCap") or fast_info.get("market_cap")
    current_price = (
        fast_info.get("last_price")
        or info.get("currentPrice")
        or info.get("regularMarketPrice")
        or info.get("previousClose")
    )
    shares = info.get("sharesOutstanding") or info.get("impliedSharesOutstanding")
    if not shares and market_cap and current_price:
        shares = float(market_cap) / float(current_price)
    return {
        "currency": info.get("currency"),
        "market_cap": scalar_float(market_cap),
        "current_price": scalar_float(current_price),
        "shares_outstanding": scalar_float(shares),
        "short_name": info.get("shortName"),
        "long_name": info.get("longName"),
        "sector": info.get("sector"),
        "industry": info.get("industry"),
    }


def disposable_cash_metrics(
    cashflow: pd.DataFrame,
    balance_sheet: pd.DataFrame,
    field_selection: dict[str, Any],
    field_selection_source: str,
) -> dict[str, Any]:
    if cashflow is None or cashflow.empty:
        return {"status": "missing_cashflow"}

    period = cashflow.columns[0]
    period_text = period.date().isoformat() if isinstance(period, pd.Timestamp) else str(period)

    operating, operating_used = sum_signed(cashflow, field_selection.get("operating_cash_inflow", []), period)
    capex, capex_used = sum_abs(cashflow, field_selection.get("maintenance_or_growth_capex", []), period)
    one_off, one_off_used = sum_positive(cashflow, field_selection.get("one_off_cash_inflow", []), period)
    necessary, necessary_used = sum_abs(cashflow, field_selection.get("necessary_cash_outflow", []), period)
    cash_field, cash_period, cash_reserve = first_balance_value(balance_sheet, field_selection.get("cash_reserve", []))

    operating_profit = operating - capex - necessary
    total_profit = operating + one_off - capex - necessary
    return {
        "status": "complete" if operating_used else "missing_operating_cash_flow",
        "period": period_text,
        "field_selection_source": field_selection_source,
        "operating_disposable_cash_profit": operating_profit,
        "total_disposable_cash_profit": total_profit,
        "cash_reserve": cash_reserve,
        "readily_disposable_cash": total_profit + cash_reserve if cash_reserve is not None else None,
        "components": {
            "operating_cash_inflow": operating,
            "required_capex": capex,
            "one_off_cash_inflow": one_off,
            "necessary_cash_outflow": necessary,
        },
        "used_fields": {
            "operating_cash_inflow": operating_used,
            "maintenance_or_growth_capex": capex_used,
            "one_off_cash_inflow": one_off_used,
            "necessary_cash_outflow": necessary_used,
            "cash_reserve": {cash_field: cash_reserve} if cash_field else {},
        },
        "notes": field_selection.get("notes", []),
    }


def build_metrics(
    symbol: str,
    business_score: int | None,
    manual_payout_ratio: float | None,
    field_selection_path: str | None,
    max_years: int,
) -> dict[str, Any]:
    normalized = normalize_hk_symbol(symbol)
    ticker = yf.Ticker(normalized)
    income = ticker.income_stmt
    cashflow = ticker.cashflow
    balance_sheet = ticker.balance_sheet

    snapshot = market_snapshot(ticker)
    payout_result = build_payout_result(normalized, max_years=max_years, include_current_year=False)
    payout_ratio = manual_payout_ratio if manual_payout_ratio is not None else payout_result["recommended"]["ratio"]
    payout_source = "manual" if manual_payout_ratio is not None else payout_result["recommended"]["method"]

    net_income = pessimistic_net_income(income)
    field_selection, field_selection_source = load_field_selection(field_selection_path)
    cash_metrics = disposable_cash_metrics(cashflow, balance_sheet, field_selection, field_selection_source)

    market_cap = snapshot["market_cap"]
    shares = snapshot["shares_outstanding"]
    pessimistic_income_value = net_income.get("value")

    through_return = None
    target_market_cap = None
    target_buy_price = None
    if payout_ratio is not None and pessimistic_income_value is not None and market_cap and market_cap > 0:
        through_return = payout_ratio * pessimistic_income_value / market_cap
        target_market_cap = payout_ratio * pessimistic_income_value / 0.04
        if shares and shares > 0:
            target_buy_price = target_market_cap / shares

    review_flags = []
    if manual_payout_ratio is None and (business_score is None or business_score < 4):
        review_flags.append("historical_payout_used_without_confirmed_business_score_at_least_4")
    if payout_ratio is None:
        review_flags.append("missing_minimum_payout_ratio")
    if through_return is None:
        review_flags.append("through_return_incomplete")

    return {
        "symbol": normalized,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "company": snapshot,
        "business_score": business_score,
        "minimum_payout_ratio": {
            "value": payout_ratio,
            "source": payout_source,
            "manual_review_required": manual_payout_ratio is None and (business_score is None or business_score < 4),
            "payout_estimation": payout_result,
        },
        "pessimistic_net_income": net_income,
        "through_return": {
            "value": through_return,
            "threshold": 0.04,
            "passes_threshold": through_return >= 0.04 if through_return is not None else None,
            "target_market_cap_at_4pct": target_market_cap,
            "target_buy_price_at_4pct": target_buy_price,
        },
        "disposable_cash": cash_metrics,
        "review_flags": review_flags,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Calculate GG value metrics for a Hong Kong stock.")
    parser.add_argument("symbol", help="HK ticker, e.g. 0001.HK")
    parser.add_argument("--business-score", type=int, help="0-5 business model score. Historical payout requires >=4.")
    parser.add_argument("--manual-payout-ratio", type=float, help="Manual minimum payout ratio, e.g. 0.3.")
    parser.add_argument("--field-selection", help="AI/user JSON that classifies original yfinance fields.")
    parser.add_argument("--max-years", type=int, default=5, help="Recent years for payout estimation.")
    parser.add_argument("--output", help="Write JSON result to this path.")
    args = parser.parse_args()

    result = build_metrics(
        args.symbol,
        business_score=args.business_score,
        manual_payout_ratio=args.manual_payout_ratio,
        field_selection_path=args.field_selection,
        max_years=args.max_years,
    )
    if args.output:
        save_json(Path(args.output), result)
        print(args.output)
    else:
        print(json.dumps(clean_for_json(result), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
