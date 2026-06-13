from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Callable

import pandas as pd
import yfinance as yf

from common import normalize_hk_symbol, save_dataframe_bundle, save_json


def collect_table(name: str, getter: Callable[[], pd.DataFrame], output_dir: Path, manifest: dict) -> None:
    try:
        manifest["tables"][name] = save_dataframe_bundle(output_dir, name, getter())
    except Exception as exc:
        manifest["tables"][name] = {"saved": False, "error": f"{type(exc).__name__}: {exc}"}


def fetch_symbol(symbol: str, output_root: Path) -> Path:
    normalized = normalize_hk_symbol(symbol)
    ticker = yf.Ticker(normalized)
    output_dir = output_root / normalized.replace(".", "_")
    output_dir.mkdir(parents=True, exist_ok=True)

    manifest = {
        "symbol": normalized,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "objects": {},
        "tables": {},
    }

    object_getters = {
        "info": lambda: ticker.info,
        "fast_info": lambda: dict(ticker.fast_info),
        "calendar": lambda: ticker.calendar,
    }
    for name, getter in object_getters.items():
        try:
            data = getter()
            path = output_dir / "json" / f"{name}.json"
            save_json(path, data)
            manifest["objects"][name] = {"saved": True, "json": str(path)}
        except Exception as exc:
            manifest["objects"][name] = {"saved": False, "error": f"{type(exc).__name__}: {exc}"}

    table_getters = {
        "income_stmt_annual": lambda: ticker.income_stmt,
        "income_stmt_quarterly": lambda: ticker.quarterly_income_stmt,
        "balance_sheet_annual": lambda: ticker.balance_sheet,
        "balance_sheet_quarterly": lambda: ticker.quarterly_balance_sheet,
        "cashflow_annual": lambda: ticker.cashflow,
        "cashflow_quarterly": lambda: ticker.quarterly_cashflow,
        "dividends": lambda: ticker.dividends.to_frame(name="Dividends"),
        "actions": lambda: ticker.actions,
        "history_10y": lambda: ticker.history(period="10y", auto_adjust=False, actions=True),
    }
    for name, getter in table_getters.items():
        collect_table(name, getter, output_dir, manifest)

    save_json(output_dir / "manifest.json", manifest)
    return output_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch original yfinance data for Hong Kong stocks.")
    parser.add_argument("symbols", nargs="+", help="HK tickers, e.g. 1 0001 0700.HK")
    parser.add_argument("--output-dir", default="output/yfinance_hk_raw", help="Directory for fetched data.")
    args = parser.parse_args()

    output_root = Path(args.output_dir)
    for symbol in args.symbols:
        path = fetch_symbol(symbol, output_root)
        print(f"saved {normalize_hk_symbol(symbol)} -> {path}")


if __name__ == "__main__":
    main()
