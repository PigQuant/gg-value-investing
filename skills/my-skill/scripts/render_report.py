from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def money(value: Any, currency: str | None = None) -> str:
    if value is None:
        return "N/A"
    prefix = f"{currency} " if currency else ""
    try:
        return f"{prefix}{float(value):,.2f}"
    except Exception:
        return str(value)


def percent(value: Any) -> str:
    if value is None:
        return "N/A"
    try:
        return f"{float(value) * 100:.2f}%"
    except Exception:
        return str(value)


def render(metrics: dict[str, Any]) -> str:
    company = metrics.get("company", {})
    payout = metrics.get("minimum_payout_ratio", {})
    net_income = metrics.get("pessimistic_net_income", {})
    through = metrics.get("through_return", {})
    cash = metrics.get("disposable_cash", {})
    currency = company.get("currency")

    lines = [
        f"# {metrics.get('symbol')} GG Value Metrics",
        "",
        f"- Company: {company.get('long_name') or company.get('short_name') or 'N/A'}",
        f"- Sector / Industry: {company.get('sector') or 'N/A'} / {company.get('industry') or 'N/A'}",
        f"- Market cap: {money(company.get('market_cap'), currency)}",
        f"- Current price: {money(company.get('current_price'), currency)}",
        "",
        "## Through Return",
        "",
        f"- Minimum payout ratio: {percent(payout.get('value'))} ({payout.get('source') or 'N/A'})",
        f"- Manual review required: {payout.get('manual_review_required')}",
        f"- Pessimistic net income: {money(net_income.get('value'), currency)}",
        f"- Through-return rate: {percent(through.get('value'))}",
        f"- Passes 4% threshold: {through.get('passes_threshold')}",
        f"- 4% target market cap: {money(through.get('target_market_cap_at_4pct'), currency)}",
        f"- 4% target buy price: {money(through.get('target_buy_price_at_4pct'), currency)}",
        "",
        "## Disposable Cash",
        "",
        f"- Period: {cash.get('period') or 'N/A'}",
        f"- Operating disposable cash profit: {money(cash.get('operating_disposable_cash_profit'), currency)}",
        f"- Total disposable cash profit: {money(cash.get('total_disposable_cash_profit'), currency)}",
        f"- Cash reserve: {money(cash.get('cash_reserve'), currency)}",
        f"- Readily disposable cash: {money(cash.get('readily_disposable_cash'), currency)}",
        f"- Field selection source: {cash.get('field_selection_source') or 'N/A'}",
    ]

    flags = metrics.get("review_flags") or []
    if flags:
        lines.extend(["", "## Review Flags", ""])
        lines.extend(f"- {flag}" for flag in flags)

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Render GG value metrics JSON as Markdown.")
    parser.add_argument("metrics_json", help="Metrics JSON produced by calculate_value_metrics.py")
    parser.add_argument("--output", help="Write Markdown to this path.")
    args = parser.parse_args()

    metrics = json.loads(Path(args.metrics_json).read_text(encoding="utf-8"))
    report = render(metrics)
    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(report, encoding="utf-8")
        print(args.output)
    else:
        print(report)


if __name__ == "__main__":
    main()
