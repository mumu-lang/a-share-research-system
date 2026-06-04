"""Shared schema helpers for the static A-share research system."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

DATE_FMT = "%Y-%m-%d"


def normalize_code(value: Any) -> str:
    """Return 6-digit A-share code from values like 688676.SH or SZ000001."""
    if value is None:
        return ""
    s = str(value).strip().upper()
    m = re.search(r"(\d{6})", s)
    return m.group(1) if m else s


def to_ts_code(code: str) -> str:
    code = normalize_code(code)
    if not code:
        return code
    if code.startswith(("6", "9")):
        return f"{code}.SH"
    if code.startswith(("0", "2", "3")):
        return f"{code}.SZ"
    if code.startswith(("4", "8")):
        return f"{code}.BJ"
    return code


def normalize_date(value: Any) -> Optional[str]:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.strftime(DATE_FMT)
    s = str(value).strip()
    if not s:
        return None
    s = s.replace("/", "-").replace(".", "-")
    if re.fullmatch(r"\d{8}", s):
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    # Try pandas-like timestamp strings without importing pandas.
    if " " in s:
        s = s.split(" ")[0]
    return s


def safe_float(value: Any, default: Optional[float] = None) -> Optional[float]:
    if value is None or value == "":
        return default
    try:
        if isinstance(value, str):
            value = value.replace(",", "").replace("%", "")
        return float(value)
    except Exception:
        return default


def event_hash(code: Any, event_date: Any, title: Any) -> str:
    base = f"{normalize_code(code)}|{normalize_date(event_date) or ''}|{str(title).strip()}"
    return hashlib.md5(base.encode("utf-8")).hexdigest()


def read_csv(path: str | Path):
    import pandas as pd
    return pd.read_csv(path, encoding="utf-8-sig")


def write_json(path: str | Path, data: Dict[str, Any]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    if path.name == "latest_data_pack.json" and path.parent.name == "data":
        js_path = path.with_suffix(".js")
        payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        js_path.write_text(
            "window.__A_SHARE_DATA_PACK__ = " + payload + ";\n",
            encoding="utf-8",
        )


def load_json(path: str | Path) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


REQUIRED_TOP_KEYS = [
    "meta", "stocks", "daily_prices", "daily_basic", "financials",
    "events", "industry_prices", "research_snapshots", "limit_status",
]


def validate_pack_structure(pack: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    for key in REQUIRED_TOP_KEYS:
        if key not in pack:
            errors.append(f"missing top-level key: {key}")
    if "daily_prices" in pack:
        for i, row in enumerate(pack["daily_prices"][:20]):
            for k in ("code", "trade_date", "close"):
                if k not in row or row[k] in (None, ""):
                    errors.append(f"daily_prices[{i}] missing {k}")
    return errors
