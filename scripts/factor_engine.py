"""Factor engine for static A-share research data packs."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from schema import normalize_code, normalize_date, safe_float


def _date(s: Any) -> pd.Timestamp:
    return pd.to_datetime(normalize_date(s))


def latest_visible_financial(financials: pd.DataFrame, code: str, asof_date: str) -> Optional[Dict[str, Any]]:
    if financials.empty:
        return None
    f = financials[financials["code"] == code].copy()
    if f.empty:
        return None
    f["visible_date"] = pd.to_datetime(f["ann_date"].fillna(f["report_date"]))
    # Conservative fallback if ann_date missing: use report_date + 60 days.
    missing = f["ann_date"].isna() | (f["ann_date"] == "")
    if missing.any():
        f.loc[missing, "visible_date"] = pd.to_datetime(f.loc[missing, "report_date"]) + pd.Timedelta(days=60)
    f = f[f["visible_date"] <= pd.to_datetime(asof_date)]
    if f.empty:
        return None
    f = f.sort_values("visible_date")
    return f.iloc[-1].to_dict()


def latest_research_snapshot(snapshots: pd.DataFrame, code: str, asof_date: str) -> Dict[str, float]:
    defaults = {
        "trend_score": 50, "bottleneck_score": 50, "order_score": 50,
        "performance_score": 50, "policy_score": 50, "a_share_style_score": 50,
    }
    if snapshots.empty:
        return defaults
    s = snapshots[snapshots["code"] == code].copy()
    if s.empty or "asof_date" not in s.columns:
        return defaults
    s["asof_date_dt"] = pd.to_datetime(s["asof_date"])
    s = s[s["asof_date_dt"] <= pd.to_datetime(asof_date)]
    if s.empty:
        return defaults
    row = s.sort_values("asof_date_dt").iloc[-1].to_dict()
    for k in defaults:
        defaults[k] = float(row.get(k, defaults[k]) or defaults[k])
    return defaults


def event_score(events: pd.DataFrame, code: str, asof_date: str, lookback_days: int = 180) -> float:
    if events.empty:
        return 0.0
    e = events[events["code"] == code].copy()
    if e.empty:
        return 0.0
    e["event_date_dt"] = pd.to_datetime(e["event_date"])
    asof = pd.to_datetime(asof_date)
    e = e[(e["event_date_dt"] <= asof) & (e["event_date_dt"] >= asof - pd.Timedelta(days=lookback_days))]
    if e.empty:
        return 0.0
    age = (asof - e["event_date_dt"]).dt.days.clip(lower=0)
    decay = np.exp(-age / 60.0)
    sentiment = pd.to_numeric(e.get("sentiment", 0), errors="coerce").fillna(0)
    strength = pd.to_numeric(e.get("strength", 50), errors="coerce").fillna(50) / 100.0
    score = float((sentiment * strength * decay).sum() / max(1.0, decay.sum()))
    return max(-100.0, min(100.0, score))


def compute_factors(pack: Dict[str, Any], asof_date: Optional[str] = None) -> List[Dict[str, Any]]:
    stocks = pd.DataFrame(pack.get("stocks", []))
    prices = pd.DataFrame(pack.get("daily_prices", []))
    basics = pd.DataFrame(pack.get("daily_basic", []))
    financials = pd.DataFrame(pack.get("financials", []))
    events = pd.DataFrame(pack.get("events", []))
    industry_prices = pd.DataFrame(pack.get("industry_prices", []))
    snapshots = pd.DataFrame(pack.get("research_snapshots", []))
    if stocks.empty or prices.empty:
        return []
    prices["code"] = prices["code"].map(normalize_code)
    prices["trade_date"] = pd.to_datetime(prices["trade_date"])
    prices["close"] = pd.to_numeric(prices["close"], errors="coerce")
    if asof_date is None:
        asof = prices["trade_date"].max()
        asof_date = asof.strftime("%Y-%m-%d")
    asof_ts = pd.to_datetime(asof_date)
    rows: List[Dict[str, Any]] = []
    for stock in stocks.to_dict("records"):
        code = normalize_code(stock.get("code"))
        sp = prices[(prices["code"] == code) & (prices["trade_date"] <= asof_ts)].sort_values("trade_date")
        if sp.empty or len(sp) < 20:
            rows.append({"code": code, "asof_date": asof_date, "data_quality": 20, "error": "insufficient prices"})
            continue
        close = sp["close"].astype(float)
        last = close.iloc[-1]
        def ret(n: int) -> Optional[float]:
            return float(last / close.iloc[-n] - 1) if len(close) >= n and close.iloc[-n] else None
        ret20, ret60, ret120, ret250 = ret(20), ret(60), ret(120), ret(250)
        pct_rank_52w = None
        if len(close) >= 60:
            window = close.iloc[-min(250, len(close)):]
            lo, hi = window.min(), window.max()
            pct_rank_52w = float((last - lo) / (hi - lo)) if hi > lo else 0.5
        ma20 = close.iloc[-20:].mean()
        ma_dev20 = float(last / ma20 - 1) if ma20 else 0.0
        daily_ret = close.pct_change().dropna()
        vol60 = float(daily_ret.iloc[-60:].std() * np.sqrt(252)) if len(daily_ret) >= 20 else None
        roll = close.iloc[-min(60, len(close)):]
        maxdd60 = float((roll / roll.cummax() - 1).min()) if len(roll) else None
        latest_basic = None
        if not basics.empty:
            b = basics[basics["code"].map(normalize_code) == code].copy()
            if not b.empty and "trade_date" in b.columns:
                b["trade_date_dt"] = pd.to_datetime(b["trade_date"])
                b = b[b["trade_date_dt"] <= asof_ts].sort_values("trade_date_dt")
                if not b.empty:
                    latest_basic = b.iloc[-1].to_dict()
        fin = latest_visible_financial(financials, code, asof_date) if not financials.empty else None
        snap = latest_research_snapshot(snapshots, code, asof_date) if not snapshots.empty else latest_research_snapshot(pd.DataFrame(), code, asof_date)
        ev_score = event_score(events, code, asof_date) if not events.empty else 0.0
        ind_ret60 = None
        industry = stock.get("industry")
        if industry and not industry_prices.empty:
            ip = industry_prices[industry_prices["industry"] == industry].copy()
            if not ip.empty:
                ip["trade_date"] = pd.to_datetime(ip["trade_date"])
                ip["close"] = pd.to_numeric(ip["close"], errors="coerce")
                ip = ip[ip["trade_date"] <= asof_ts].sort_values("trade_date")
                if len(ip) >= 60:
                    ind_ret60 = float(ip["close"].iloc[-1] / ip["close"].iloc[-60] - 1)
        rel_industry_60 = None if (ret60 is None or ind_ret60 is None) else float(ret60 - ind_ret60)
        data_quality = 100
        if latest_basic is None: data_quality -= 10
        if fin is None: data_quality -= 15
        if len(sp) < 120: data_quality -= 20
        if ind_ret60 is None: data_quality -= 10
        rows.append({
            "code": code,
            "name": stock.get("name", ""),
            "industry": industry,
            "asof_date": asof_date,
            "close": last,
            "ret20": ret20, "ret60": ret60, "ret120": ret120, "ret250": ret250,
            "pos52w": pct_rank_52w,
            "ma_dev20": ma_dev20,
            "vol60": vol60,
            "maxdd60": maxdd60,
            "pe_ttm": safe_float((latest_basic or {}).get("pe_ttm")),
            "pb": safe_float((latest_basic or {}).get("pb")),
            "turnover_rate": safe_float((latest_basic or {}).get("turnover_rate")),
            "revenue_yoy": safe_float((fin or {}).get("revenue_yoy")),
            "profit_yoy": safe_float((fin or {}).get("profit_yoy")),
            "gross_margin": safe_float((fin or {}).get("gross_margin")),
            "roe": safe_float((fin or {}).get("roe")),
            "debt_ratio": safe_float((fin or {}).get("debt_ratio")),
            "event_score": ev_score,
            "industry_ret60": ind_ret60,
            "rel_industry_60": rel_industry_60,
            "data_quality": max(0, data_quality),
            **snap,
        })
    return rows
