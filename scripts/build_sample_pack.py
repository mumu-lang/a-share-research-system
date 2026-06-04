"""Build a deterministic sample data pack for local testing and H5 preview."""
from __future__ import annotations

import math
from datetime import datetime, timedelta
from pathlib import Path
import random

from schema import write_json, now_str, event_hash
from backtest_engine import run_monthly_backtest
from prediction_engine import build_predictions, run_prediction_backtest

random.seed(7)

STOCKS = [
    {"code": "688676", "name": "金盘科技", "industry": "AI电力设备", "concept": "数据中心电力/海外订单"},
    {"code": "300054", "name": "鼎龙股份", "industry": "半导体材料", "concept": "CMP材料/国产替代"},
    {"code": "300580", "name": "贝斯特", "industry": "人形机器人", "concept": "丝杠/精密传动"},
    {"code": "688630", "name": "芯碁微装", "industry": "AI PCB", "concept": "直写光刻/先进封装"},
    {"code": "688629", "name": "华丰科技", "industry": "高速连接器", "concept": "高速背板/服务器连接器"},
    {"code": "688519", "name": "南亚新材", "industry": "AI PCB", "concept": "高频高速CCL"},
    {"code": "002922", "name": "伊戈尔", "industry": "AI电力设备", "concept": "变压器/海外数据中心"},
]

SNAP = {
    "688676": (88, 82, 78, 76, 70, 68),
    "300054": (84, 86, 75, 72, 78, 66),
    "300580": (80, 85, 65, 62, 72, 75),
    "688630": (90, 88, 76, 74, 70, 72),
    "688629": (86, 80, 70, 68, 70, 78),
    "688519": (88, 76, 72, 80, 68, 70),
    "002922": (86, 80, 78, 78, 68, 70),
}


def make_price_series(code, start="2024-01-02", days=900, base=30, drift=0.001):
    start_dt = datetime.strptime(start, "%Y-%m-%d")
    rows = []
    price = base
    for i in range(days):
        d = start_dt + timedelta(days=i)
        if d.weekday() >= 5:
            continue
        shock = random.gauss(0, 0.018)
        price *= max(0.85, 1 + drift + shock)
        high = price * (1 + abs(random.gauss(0.01, 0.008)))
        low = price * (1 - abs(random.gauss(0.01, 0.008)))
        open_ = (high + low) / 2 * (1 + random.gauss(0, 0.006))
        rows.append({
            "code": code, "trade_date": d.strftime("%Y-%m-%d"), "open": round(open_,2), "high": round(high,2), "low": round(low,2), "close": round(price,2),
            "volume": int(1000000 * (1 + random.random()*4)), "amount": int(price * 1000000 * (1 + random.random()*4)), "pct_chg": None, "adjust": "hfq", "source": "sample"
        })
    return rows


def build():
    daily_prices=[]; daily_basic=[]; financials=[]; industry_prices=[]; events=[]; research=[]
    drifts = {"688676":0.003,"300054":0.0022,"300580":0.0015,"688630":0.0035,"688629":0.0026,"688519":0.0028,"002922":0.0025}
    bases = {"688676":35,"300054":22,"300580":18,"688630":55,"688629":42,"688519":18,"002922":14}
    for s in STOCKS:
        code=s["code"]
        daily_prices += make_price_series(code, base=bases[code], drift=drifts[code])
        trend,bott,order,perf,pol,style = SNAP[code]
        for m in ["2024-12-31", "2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31"]:
            research.append({"code": code, "asof_date": m, "trend_score": trend, "bottleneck_score": bott, "order_score": order, "performance_score": perf, "policy_score": pol, "a_share_style_score": style, "note": "sample snapshot"})
        for q, ann, ry, py in [("2024-12-31","2025-04-25",20,35),("2025-03-31","2025-04-28",35,55),("2025-06-30","2025-08-25",42,65),("2025-09-30","2025-10-28",48,76),("2025-12-31","2026-04-25",55,88),("2026-03-31","2026-04-29",60,95)]:
            financials.append({"code": code,"report_date": q,"ann_date": ann,"revenue_yoy": ry + random.randint(-8,8),"profit_yoy": py+ random.randint(-12,12),"gross_margin": 25+random.random()*15,"net_margin": 8+random.random()*8,"roe": 8+random.random()*8,"debt_ratio": 35+random.random()*20,"operating_cf": 1+random.random()*2,"source":"sample"})
        # basics from price dates every 10 trading days
        for row in daily_prices[-300::10]:
            if row["code"] == code:
                daily_basic.append({"code": code,"trade_date": row["trade_date"],"pe_ttm": 35+random.random()*55,"pb": 2+random.random()*6,"ps_ttm": 3+random.random()*8,"total_mv": 1000000+random.random()*5000000,"circ_mv": 900000+random.random()*4000000,"turnover_rate": 1+random.random()*8,"volume_ratio": 0.8+random.random()*1.5,"source":"sample"})
        title = "公司发布重大合同/订单进展公告" if code in ["688676","688630","002922"] else "公司发布业绩增长相关公告"
        events.append({"code": code,"event_date":"2026-05-15","event_type":"重大合同" if "合同" in title else "业绩预增","title":title,"sentiment":75,"strength":80,"source":"sample","url":"","event_hash":event_hash(code,"2026-05-15",title)})
    industries = sorted({s["industry"] for s in STOCKS})
    for industry in industries:
        rows = make_price_series("000000", base=3000, drift=0.0015)
        for r in rows:
            industry_prices.append({"industry": industry, "trade_date": r["trade_date"], "close": r["close"], "pct_chg": r["pct_chg"], "source":"sample"})
    pack={"meta":{"version":"codex-pack-v1","update_time":now_str(),"mode":"sample","adjust":"hfq","warning":"sample data for testing only"},"stocks":STOCKS,"daily_prices":daily_prices,"daily_basic":daily_basic,"financials":financials,"events":events,"industry_prices":industry_prices,"research_snapshots":research,"limit_status":[]}
    pack=build_predictions(pack, asof_date="2026-06-01", train_start_date="2024-08-01")
    pack["backtests"]=[run_monthly_backtest(pack, start_date="2025-01-01", end_date="2026-06-01", top_n=3)]
    pack["prediction_backtests"]=[run_prediction_backtest(pack, start_date="2025-01-01", end_date="2026-06-01", top_n=3, min_prediction_score=58)]
    write_json("data/latest_data_pack.json", pack)
    hist = Path("data/history"); hist.mkdir(parents=True, exist_ok=True)
    write_json(hist/"2026-06-01.json", pack)
    print("Wrote data/latest_data_pack.json")

if __name__ == "__main__":
    build()
