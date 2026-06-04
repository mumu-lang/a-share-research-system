"""Build latest_data_pack.json from live sources and manual CSV.

Usage:
    python scripts/update_data_pack.py --mode sample
    python scripts/update_data_pack.py --mode live --start-date 2023-01-01 --end-date 2026-06-03
"""
from __future__ import annotations

import argparse
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

from schema import write_json, now_str, event_hash
from data_sources import (
    load_stocks_csv, load_research_snapshots_csv, load_manual_events_csv,
    fetch_akshare_daily, fetch_tushare_daily, fetch_tushare_daily_basic,
    fetch_tushare_financials, fetch_tushare_announcements, fetch_akshare_industry,
)
from backtest_engine import run_monthly_backtest
from prediction_engine import build_predictions, run_prediction_backtest


def dedupe(rows: List[Dict[str, Any]], keys: List[str]) -> List[Dict[str, Any]]:
    seen = set(); out=[]
    for r in rows:
        k = tuple(r.get(x) for x in keys)
        if k in seen: continue
        seen.add(k); out.append(r)
    return out


def build_live(start_date: str, end_date: str, adjust: str, stocks_file: str, output: str):
    stocks = load_stocks_csv(stocks_file)
    if not stocks:
        raise RuntimeError(f"no stocks loaded from {stocks_file}")
    provider_order = os.getenv("DATA_PROVIDER", "tushare,akshare,manual").split(",")
    daily_prices=[]; daily_basic=[]; financials=[]; events=[]; industry_prices=[]
    for s in stocks:
        code=s["code"]
        rows=[]
        if "tushare" in provider_order:
            rows = fetch_tushare_daily(code, start_date, end_date, adjust)
        if not rows and "akshare" in provider_order:
            rows = fetch_akshare_daily(code, start_date, end_date, adjust)
        daily_prices += rows
        daily_basic += fetch_tushare_daily_basic(code, start_date, end_date)
        financials += fetch_tushare_financials(code, start_date, end_date)
        events += fetch_tushare_announcements(code, start_date, end_date)
    events += load_manual_events_csv("data/manual_events.csv")
    # Deduplicate announcements.
    for e in events:
        e.setdefault("event_hash", event_hash(e.get("code"), e.get("event_date"), e.get("title")))
    events = dedupe(events, ["event_hash"])
    # Industries.
    industries = sorted({s.get("industry") for s in stocks if s.get("industry")})
    for ind in industries:
        industry_prices += fetch_akshare_industry(ind, start_date, end_date)
    research_snapshots = load_research_snapshots_csv("data/research_snapshots.csv")
    daily_prices = dedupe(daily_prices, ["code", "trade_date", "adjust"])
    daily_basic = dedupe(daily_basic, ["code", "trade_date"])
    financials = dedupe(financials, ["code", "report_date", "ann_date"])
    industry_prices = dedupe(industry_prices, ["industry", "trade_date"])
    pack = {
        "meta": {"version": "codex-pack-v1", "update_time": now_str(), "mode": "live", "adjust": adjust, "sources": provider_order},
        "stocks": stocks,
        "daily_prices": daily_prices,
        "daily_basic": daily_basic,
        "financials": financials,
        "events": events,
        "industry_prices": industry_prices,
        "research_snapshots": research_snapshots,
        "limit_status": [],
    }
    pack = build_predictions(pack)
    pack["backtests"] = [run_monthly_backtest(pack, top_n=10, min_score=55)]
    pack["prediction_backtests"] = [run_prediction_backtest(pack, top_n=10, min_prediction_score=60)]
    write_json(output, pack)
    hist = Path("data/history"); hist.mkdir(parents=True, exist_ok=True)
    hist_file = hist / f"{datetime.now().strftime('%Y-%m-%d')}.json"
    write_json(hist_file, pack)
    print(f"Wrote {output} and {hist_file}")


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--mode", choices=["sample", "live"], default="live")
    p.add_argument("--start-date", default=os.getenv("A_SHARE_START_DATE", "2023-01-01"))
    p.add_argument("--end-date", default=os.getenv("A_SHARE_END_DATE") or datetime.now().strftime("%Y-%m-%d"))
    p.add_argument("--adjust", default=os.getenv("A_SHARE_ADJUST", "hfq"))
    p.add_argument("--stocks-file", default=os.getenv("A_SHARE_STOCKS_FILE", "data/stocks.csv"))
    p.add_argument("--output", default=os.getenv("A_SHARE_OUTPUT", "data/latest_data_pack.json"))
    args=p.parse_args()
    if args.mode == "sample":
        import build_sample_pack
        build_sample_pack.build()
    else:
        build_live(args.start_date, args.end_date, args.adjust, args.stocks_file, args.output)

if __name__ == "__main__":
    main()
