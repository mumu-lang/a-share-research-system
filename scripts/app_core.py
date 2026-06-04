"""Core local app helpers.

This module is deliberately standard-library only so the H5 viewer and export
server can open even before pandas/numpy/live data dependencies are installed.
"""
from __future__ import annotations

import csv
import io
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List


PROJECT_ROOT = Path(os.getenv("A_SHARE_PROJECT_ROOT") or Path(__file__).resolve().parents[1]).resolve()
DATA_PACK_PATH = PROJECT_ROOT / "data" / "latest_data_pack.json"
FRONTEND_PACK_PATH = PROJECT_ROOT / "data" / "latest_data_pack.js"


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def load_data_pack() -> Dict[str, Any]:
    if not DATA_PACK_PATH.exists():
        raise FileNotFoundError(f"missing data pack: {DATA_PACK_PATH}")
    return json.loads(DATA_PACK_PATH.read_text(encoding="utf-8"))


def save_frontend_pack(pack: Dict[str, Any]) -> None:
    FRONTEND_PACK_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(pack, ensure_ascii=False, separators=(",", ":"))
    FRONTEND_PACK_PATH.write_text("window.__A_SHARE_DATA_PACK__ = " + payload + ";\n", encoding="utf-8")


def ranked_rows(pack: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows = pack.get("predictions") or pack.get("scores") or []
    return rows if isinstance(rows, list) else []


def data_status(pack: Dict[str, Any] | None = None) -> Dict[str, Any]:
    if pack is None and DATA_PACK_PATH.exists():
        pack = load_data_pack()
    pack = pack or {}
    model = pack.get("prediction_model") or {}
    bt = (pack.get("prediction_backtests") or [{}])[0] if isinstance(pack.get("prediction_backtests"), list) else {}
    return {
        "ok": bool(pack),
        "project": "A_share_prediction_model_V1_20260603",
        "server_time": now_str(),
        "data_pack": str(DATA_PACK_PATH),
        "data_pack_exists": DATA_PACK_PATH.exists(),
        "frontend_pack_exists": FRONTEND_PACK_PATH.exists(),
        "stocks": len(pack.get("stocks") or []),
        "daily_prices": len(pack.get("daily_prices") or []),
        "predictions": len(ranked_rows(pack)),
        "model_type": model.get("model_type"),
        "train_rows": model.get("train_rows"),
        "validation_rows": model.get("validation_rows"),
        "prediction_backtest_months": (bt.get("metrics") or {}).get("months"),
    }


def export_rows_csv(rows: Iterable[Dict[str, Any]]) -> str:
    rows = list(rows)
    if not rows:
        return ""
    preferred = [
        "prediction_rank", "code", "name", "industry", "prediction_score",
        "ml_probability", "rule_opportunity_score", "risk_level",
        "model_action", "status", "risk_penalty", "data_quality",
    ]
    seen = set()
    columns = []
    for key in preferred + list(rows[0].keys()):
        if key not in seen and any(key in row for row in rows):
            columns.append(key)
            seen.add(key)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buf.getvalue()


def export_predictions_csv() -> str:
    return export_rows_csv(ranked_rows(load_data_pack()))


def export_data_pack_json() -> str:
    return json.dumps(load_data_pack(), ensure_ascii=False, indent=2)


def ensure_frontend_pack() -> None:
    if DATA_PACK_PATH.exists():
        save_frontend_pack(load_data_pack())
