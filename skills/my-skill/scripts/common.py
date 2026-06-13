from __future__ import annotations

import json
import math
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd


def normalize_hk_symbol(raw: str) -> str:
    symbol = raw.strip().upper()
    if symbol.endswith(".HK"):
        code = symbol[:-3]
        return f"{code.zfill(4)}.HK" if code.isdigit() else symbol
    if symbol.isdigit():
        return f"{symbol.zfill(4)}.HK"
    return symbol


def json_default(value: Any) -> Any:
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat()
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:
            pass
    return str(value)


def clean_for_json(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): clean_for_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [clean_for_json(item) for item in value]
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat()
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    if pd.isna(value) if not isinstance(value, (dict, list, tuple, set)) else False:
        return None
    if hasattr(value, "item"):
        try:
            return clean_for_json(value.item())
        except Exception:
            pass
    return value


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(clean_for_json(data), ensure_ascii=False, indent=2, default=json_default),
        encoding="utf-8",
    )


def dataframe_to_records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    if frame is None or frame.empty:
        return []
    output = frame.copy()
    output.index.name = output.index.name or "index"
    output = output.reset_index()
    output.columns = [column.isoformat() if isinstance(column, pd.Timestamp) else str(column) for column in output.columns]
    return output.to_dict(orient="records")


def save_dataframe_bundle(output_dir: Path, name: str, frame: pd.DataFrame) -> dict[str, Any]:
    csv_dir = output_dir / "csv"
    json_dir = output_dir / "json"
    if frame is None or frame.empty:
        return {"rows": 0, "columns": 0, "saved": False}

    csv_dir.mkdir(parents=True, exist_ok=True)
    json_dir.mkdir(parents=True, exist_ok=True)
    csv_path = csv_dir / f"{name}.csv"
    json_path = json_dir / f"{name}.json"

    output = frame.copy()
    output.index.name = output.index.name or "index"
    output.to_csv(csv_path, encoding="utf-8-sig")
    save_json(json_path, dataframe_to_records(output))
    return {
        "rows": int(frame.shape[0]),
        "columns": int(frame.shape[1]),
        "csv": str(csv_path),
        "json": str(json_path),
        "saved": True,
    }


def first_available_row(frame: pd.DataFrame, row_names: list[str]) -> pd.Series:
    if frame is None or frame.empty:
        return pd.Series(dtype=float)
    for row_name in row_names:
        if row_name in frame.index:
            return frame.loc[row_name].dropna()
    return pd.Series(dtype=float)


def scalar_float(value: Any) -> float | None:
    try:
        if value is None or pd.isna(value):
            return None
        return float(value)
    except Exception:
        return None


def latest_value(series: pd.Series) -> tuple[str | None, float | None]:
    if series is None or series.empty:
        return None, None
    cleaned = series.dropna()
    if cleaned.empty:
        return None, None
    key = cleaned.index[0]
    key_text = key.date().isoformat() if isinstance(key, pd.Timestamp) else str(key)
    return key_text, scalar_float(cleaned.iloc[0])
