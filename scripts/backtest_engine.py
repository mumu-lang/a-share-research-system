"""Monthly rolling backtest utilities."""
from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd

from factor_engine import compute_factors
from score_engine import score_factors
from schema import normalize_code


def _month_ends(prices: pd.DataFrame, start_date: str, end_date: str):
    p = prices.copy()
    p["trade_date"] = pd.to_datetime(p["trade_date"])
    p = p[(p["trade_date"] >= pd.to_datetime(start_date)) & (p["trade_date"] <= pd.to_datetime(end_date))]
    all_days = sorted(p["trade_date"].unique())
    if not all_days:
        return []
    df = pd.DataFrame({"trade_date": all_days})
    df["month"] = df["trade_date"].dt.to_period("M")
    return [d.strftime("%Y-%m-%d") for d in df.groupby("month")["trade_date"].max().tolist()]


def _future_return(prices: pd.DataFrame, code: str, buy_date: str, sell_date: str) -> float | None:
    p = prices[prices["code"] == code].sort_values("trade_date")
    p = p[p["trade_date"] >= pd.to_datetime(buy_date)]
    if p.empty: return None
    buy = p.iloc[0]
    p2 = p[p["trade_date"] >= pd.to_datetime(sell_date)]
    sell = p2.iloc[0] if not p2.empty else p.iloc[-1]
    if buy["close"] == 0: return None
    return float(sell["close"] / buy["close"] - 1)


def run_monthly_backtest(pack: Dict[str, Any], start_date: str | None = None, end_date: str | None = None, top_n: int = 10, min_score: float = 55, cost_bps: float = 15) -> Dict[str, Any]:
    prices = pd.DataFrame(pack.get("daily_prices", []))
    if prices.empty:
        return {"error": "no daily_prices"}
    prices["code"] = prices["code"].map(normalize_code)
    prices["trade_date"] = pd.to_datetime(prices["trade_date"])
    prices["close"] = pd.to_numeric(prices["close"], errors="coerce")
    if start_date is None:
        start_date = (prices["trade_date"].min() + pd.Timedelta(days=120)).strftime("%Y-%m-%d")
    if end_date is None:
        end_date = prices["trade_date"].max().strftime("%Y-%m-%d")
    mes = _month_ends(prices, start_date, end_date)
    months = []
    equity = 1.0
    prev_holdings = set()
    for i in range(len(mes)-1):
        asof, next_asof = mes[i], mes[i+1]
        factors = compute_factors(pack, asof_date=asof)
        scores = score_factors(factors)
        selected = [s for s in scores if s.get("opportunity_score", 0) >= min_score][:top_n]
        holdings = {s["code"] for s in selected}
        returns = []
        for s in selected:
            r = _future_return(prices, s["code"], asof, next_asof)
            if r is not None: returns.append(r)
        gross_ret = float(np.mean(returns)) if returns else 0.0
        turnover = 1.0 if not prev_holdings else len(holdings.symmetric_difference(prev_holdings)) / max(1, len(holdings.union(prev_holdings)))
        net_ret = gross_ret - turnover * cost_bps / 10000.0
        equity *= (1 + net_ret)
        months.append({
            "asof_date": asof,
            "next_date": next_asof,
            "holdings": [s["code"] for s in selected],
            "holding_names": [s.get("name", "") for s in selected],
            "gross_return": round(gross_ret, 4),
            "net_return": round(net_ret, 4),
            "turnover": round(turnover, 4),
            "equity": round(equity, 4),
        })
        prev_holdings = holdings
    rets = [m["net_return"] for m in months]
    eq = pd.Series([1] + [m["equity"] for m in months])
    maxdd = float((eq / eq.cummax() - 1).min()) if len(eq) else 0
    win_rate = float(np.mean([r > 0 for r in rets])) if rets else 0
    total_return = equity - 1
    ann = (equity ** (12 / max(1, len(months))) - 1) if months else 0
    return {
        "params": {"start_date": start_date, "end_date": end_date, "top_n": top_n, "min_score": min_score, "cost_bps": cost_bps},
        "metrics": {"total_return": round(total_return, 4), "annualized_return": round(ann, 4), "max_drawdown": round(maxdd, 4), "win_rate": round(win_rate, 4), "months": len(months)},
        "monthly": months,
    }
