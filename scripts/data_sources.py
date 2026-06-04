"""Data source adapters.

These functions are intentionally defensive: if a live data source is unavailable,
they return an empty list instead of stopping the whole pipeline.
"""
from __future__ import annotations

import os
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional

import pandas as pd

from schema import normalize_code, normalize_date, safe_float, to_ts_code, event_hash


def _rows_from_df(df: pd.DataFrame) -> List[Dict[str, Any]]:
    if df is None or df.empty:
        return []
    df = df.replace({pd.NA: None})
    return df.to_dict("records")


def load_stocks_csv(path: str = "data/stocks.csv") -> List[Dict[str, Any]]:
    df = pd.read_csv(path, encoding="utf-8-sig")
    rename = {"证券代码": "code", "股票代码": "code", "代码": "code", "简称": "name", "名称": "name", "行业": "industry"}
    df = df.rename(columns={c: rename.get(c, c) for c in df.columns})
    for c in ["code", "name", "industry"]:
        if c not in df.columns:
            df[c] = ""
    df["code"] = df["code"].map(normalize_code)
    return _rows_from_df(df)


def load_research_snapshots_csv(path: str = "data/research_snapshots.csv") -> List[Dict[str, Any]]:
    if not os.path.exists(path):
        return []
    df = pd.read_csv(path, encoding="utf-8-sig")
    df["code"] = df.get("code", "").map(normalize_code)
    if "asof_date" in df.columns:
        df["asof_date"] = df["asof_date"].map(normalize_date)
    return _rows_from_df(df)


def load_manual_events_csv(path: str = "data/manual_events.csv") -> List[Dict[str, Any]]:
    if not os.path.exists(path):
        return []
    df = pd.read_csv(path, encoding="utf-8-sig")
    rename = {"证券代码": "code", "股票代码": "code", "代码": "code", "公告日期": "event_date", "日期": "event_date", "标题": "title", "公告标题": "title"}
    df = df.rename(columns={c: rename.get(c, c) for c in df.columns})
    for c in ["code", "event_date", "title"]:
        if c not in df.columns:
            df[c] = ""
    df["code"] = df["code"].map(normalize_code)
    df["event_date"] = df["event_date"].map(normalize_date)
    if "event_hash" not in df.columns:
        df["event_hash"] = df.apply(lambda r: event_hash(r.get("code"), r.get("event_date"), r.get("title")), axis=1)
    if "source" not in df.columns:
        df["source"] = "manual_csv"
    return _rows_from_df(df)


def fetch_akshare_daily(code: str, start_date: str, end_date: str, adjust: str = "hfq") -> List[Dict[str, Any]]:
    try:
        import akshare as ak
        df = ak.stock_zh_a_hist(
            symbol=normalize_code(code),
            period="daily",
            start_date=start_date.replace("-", ""),
            end_date=end_date.replace("-", ""),
            adjust=adjust,
        )
    except Exception as exc:
        print(f"[WARN] AKShare daily failed for {code}: {exc}")
        return []
    if df is None or df.empty:
        return []
    rename = {"日期": "trade_date", "开盘": "open", "收盘": "close", "最高": "high", "最低": "low", "成交量": "volume", "成交额": "amount", "涨跌幅": "pct_chg"}
    df = df.rename(columns={c: rename.get(c, c) for c in df.columns})
    df["code"] = normalize_code(code)
    df["trade_date"] = df["trade_date"].map(normalize_date)
    df["adjust"] = adjust
    df["source"] = "akshare"
    keep = ["code", "trade_date", "open", "high", "low", "close", "volume", "amount", "pct_chg", "adjust", "source"]
    for c in keep:
        if c not in df.columns:
            df[c] = None
    return _rows_from_df(df[keep])


def fetch_tushare_daily(code: str, start_date: str, end_date: str, adjust: str = "hfq") -> List[Dict[str, Any]]:
    token = os.getenv("TUSHARE_TOKEN", "").strip()
    if not token:
        return []
    try:
        import tushare as ts
        ts.set_token(token)
        df = ts.pro_bar(
            ts_code=to_ts_code(code),
            adj=adjust,
            start_date=start_date.replace("-", ""),
            end_date=end_date.replace("-", ""),
        )
    except Exception as exc:
        print(f"[WARN] Tushare pro_bar failed for {code}: {exc}")
        return []
    if df is None or df.empty:
        return []
    rename = {"ts_code": "code", "trade_date": "trade_date", "vol": "volume"}
    df = df.rename(columns={c: rename.get(c, c) for c in df.columns})
    df["code"] = normalize_code(code)
    df["trade_date"] = df["trade_date"].map(normalize_date)
    df["adjust"] = adjust
    df["source"] = "tushare"
    keep = ["code", "trade_date", "open", "high", "low", "close", "volume", "amount", "pct_chg", "adjust", "source"]
    for c in keep:
        if c not in df.columns:
            df[c] = None
    return _rows_from_df(df[keep])


def fetch_tushare_daily_basic(code: str, start_date: str, end_date: str) -> List[Dict[str, Any]]:
    token = os.getenv("TUSHARE_TOKEN", "").strip()
    if not token:
        return []
    try:
        import tushare as ts
        pro = ts.pro_api(token)
        df = pro.daily_basic(
            ts_code=to_ts_code(code),
            start_date=start_date.replace("-", ""),
            end_date=end_date.replace("-", ""),
            fields="ts_code,trade_date,pe_ttm,pb,ps_ttm,total_mv,circ_mv,turnover_rate,volume_ratio",
        )
    except Exception as exc:
        print(f"[WARN] Tushare daily_basic failed for {code}: {exc}")
        return []
    if df is None or df.empty:
        return []
    df["code"] = normalize_code(code)
    df["trade_date"] = df["trade_date"].map(normalize_date)
    df["source"] = "tushare"
    keep = ["code", "trade_date", "pe_ttm", "pb", "ps_ttm", "total_mv", "circ_mv", "turnover_rate", "volume_ratio", "source"]
    for c in keep:
        if c not in df.columns:
            df[c] = None
    return _rows_from_df(df[keep])


def fetch_tushare_financials(code: str, start_date: str, end_date: str) -> List[Dict[str, Any]]:
    token = os.getenv("TUSHARE_TOKEN", "").strip()
    if not token:
        return []
    try:
        import tushare as ts
        pro = ts.pro_api(token)
        df = pro.fina_indicator(ts_code=to_ts_code(code), start_date=start_date.replace("-", ""), end_date=end_date.replace("-", ""))
    except Exception as exc:
        print(f"[WARN] Tushare fina_indicator failed for {code}: {exc}")
        return []
    if df is None or df.empty:
        return []
    rename = {
        "end_date": "report_date", "ann_date": "ann_date",
        "or_yoy": "revenue_yoy", "q_sales_yoy": "revenue_yoy",
        "netprofit_yoy": "profit_yoy", "grossprofit_margin": "gross_margin",
        "netprofit_margin": "net_margin", "roe": "roe", "debt_to_assets": "debt_ratio",
        "eps": "eps", "ocfps": "operating_cf",
    }
    df = df.rename(columns={c: rename.get(c, c) for c in df.columns})
    df["code"] = normalize_code(code)
    for c in ["report_date", "ann_date"]:
        if c in df.columns:
            df[c] = df[c].map(normalize_date)
    df["source"] = "tushare"
    keep = ["code", "report_date", "ann_date", "revenue_yoy", "profit_yoy", "gross_margin", "net_margin", "roe", "debt_ratio", "eps", "operating_cf", "source"]
    for c in keep:
        if c not in df.columns:
            df[c] = None
    return _rows_from_df(df[keep])


def classify_event(title: str) -> Dict[str, Any]:
    title = title or ""
    positive = ["重大合同", "中标", "订单", "业绩预增", "回购", "客户", "扩产", "定点"]
    negative = ["减持", "问询", "监管", "立案", "处罚", "亏损", "预减", "终止", "诉讼"]
    sentiment = 0
    strength = 30
    event_type = "其他"
    for k in positive:
        if k in title:
            sentiment = max(sentiment, 70 if k in ["重大合同", "业绩预增"] else 50)
            strength = max(strength, 80 if k in ["重大合同", "业绩预增"] else 60)
            event_type = k
    for k in negative:
        if k in title:
            sentiment = min(sentiment, -80 if k in ["立案", "处罚", "亏损", "预减"] else -50)
            strength = max(strength, 80 if k in ["立案", "处罚"] else 60)
            event_type = k
    return {"event_type": event_type, "sentiment": sentiment, "strength": strength}


def fetch_tushare_announcements(code: str, start_date: str, end_date: str) -> List[Dict[str, Any]]:
    token = os.getenv("TUSHARE_TOKEN", "").strip()
    if not token:
        return []
    try:
        import tushare as ts
        pro = ts.pro_api(token)
        df = pro.anns_d(ts_code=to_ts_code(code), start_date=start_date.replace("-", ""), end_date=end_date.replace("-", ""))
    except Exception as exc:
        print(f"[WARN] Tushare anns_d failed for {code}: {exc}")
        return []
    if df is None or df.empty:
        return []
    rename = {"ts_code": "code", "ann_date": "event_date", "title": "title", "url": "url"}
    df = df.rename(columns={c: rename.get(c, c) for c in df.columns})
    df["code"] = normalize_code(code)
    df["event_date"] = df["event_date"].map(normalize_date)
    df["source"] = "tushare_anns_d"
    rows = []
    for r in df.to_dict("records"):
        cls = classify_event(r.get("title", ""))
        rows.append({
            "code": normalize_code(r.get("code")),
            "event_date": normalize_date(r.get("event_date")),
            "title": r.get("title", ""),
            "event_type": cls["event_type"],
            "sentiment": cls["sentiment"],
            "strength": cls["strength"],
            "source": "tushare_anns_d",
            "url": r.get("url", ""),
            "event_hash": event_hash(r.get("code"), r.get("event_date"), r.get("title")),
        })
    return rows


def fetch_akshare_industry(industry: str, start_date: str, end_date: str) -> List[Dict[str, Any]]:
    try:
        import akshare as ak
        df = ak.stock_board_industry_hist_em(symbol=industry, start_date=start_date.replace("-", ""), end_date=end_date.replace("-", ""), period="日k")
    except Exception as exc:
        print(f"[WARN] AKShare industry failed for {industry}: {exc}")
        return []
    if df is None or df.empty:
        return []
    rename = {"日期": "trade_date", "收盘": "close", "涨跌幅": "pct_chg", "成交量": "volume", "成交额": "amount"}
    df = df.rename(columns={c: rename.get(c, c) for c in df.columns})
    df["industry"] = industry
    df["trade_date"] = df["trade_date"].map(normalize_date)
    df["source"] = "akshare_industry"
    keep = ["industry", "trade_date", "close", "pct_chg", "volume", "amount", "source"]
    for c in keep:
        if c not in df.columns:
            df[c] = None
    return _rows_from_df(df[keep])
