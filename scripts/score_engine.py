"""Scoring engine for the industry-bottleneck revaluation model."""
from __future__ import annotations

from typing import Any, Dict, List


def clamp(x: float, lo: float = 0, hi: float = 100) -> float:
    return max(lo, min(hi, x))


def norm_growth(x, good=50, great=100):
    if x is None:
        return 50.0
    try: x = float(x)
    except Exception: return 50.0
    return clamp(50 + (x - good) / (great - good) * 30, 0, 100)


def score_one(f: Dict[str, Any]) -> Dict[str, Any]:
    trend = float(f.get("trend_score", 50) or 50)
    bottleneck = float(f.get("bottleneck_score", 50) or 50)
    order = float(f.get("order_score", 50) or 50)
    performance = float(f.get("performance_score", 50) or 50)
    policy = float(f.get("policy_score", 50) or 50)
    style = float(f.get("a_share_style_score", 50) or 50)
    revenue_score = norm_growth(f.get("revenue_yoy"), 30, 100)
    profit_score = norm_growth(f.get("profit_yoy"), 30, 150)
    roe = f.get("roe")
    roe_score = clamp(50 + ((roe or 8) - 8) * 3) if roe is not None else 50
    financial_score = clamp(0.35 * revenue_score + 0.45 * profit_score + 0.20 * roe_score)
    rel = f.get("rel_industry_60")
    industry_rs_score = 50 if rel is None else clamp(50 + rel * 200)
    ret60 = f.get("ret60")
    ret120 = f.get("ret120")
    ma_dev20 = f.get("ma_dev20")
    trend_score = 50
    if ret60 is not None: trend_score += ret60 * 120
    if ret120 is not None: trend_score += ret120 * 80
    if ma_dev20 is not None: trend_score += ma_dev20 * 60
    trend_score = clamp(trend_score)
    event_s = f.get("event_score") or 0
    event_score = clamp(50 + event_s * 0.5)
    data_quality = float(f.get("data_quality", 70) or 70)
    base_logic = clamp(0.18 * trend + 0.24 * bottleneck + 0.22 * order + 0.18 * performance + 0.10 * policy + 0.08 * style)
    certainty = clamp(0.40 * order + 0.35 * financial_score + 0.15 * data_quality + 0.10 * max(0, event_score))
    elasticity = clamp(0.35 * bottleneck + 0.25 * trend + 0.20 * style + 0.20 * trend_score)
    risk = 0.0
    pos52w = f.get("pos52w")
    pe = f.get("pe_ttm")
    vol60 = f.get("vol60")
    maxdd60 = f.get("maxdd60")
    ret250 = f.get("ret250")
    # Non-linear overheating penalty.
    if pos52w is not None and pos52w > 0.88: risk += (pos52w - 0.88) * 120
    if ret250 is not None and ret250 > 1.5: risk += min(20, (ret250 - 1.5) * 10)
    if ret120 is not None and ret120 > 0.8: risk += min(15, (ret120 - 0.8) * 15)
    if pe is not None and pe > 80: risk += min(20, (pe - 80) / 5)
    if ma_dev20 is not None and ma_dev20 > 0.18: risk += min(12, (ma_dev20 - 0.18) * 50)
    if vol60 is not None and vol60 > 0.75: risk += min(10, (vol60 - 0.75) * 20)
    if maxdd60 is not None and maxdd60 < -0.25: risk += min(10, abs(maxdd60 + 0.25) * 25)
    if order < 55: risk += 8
    if financial_score < 55: risk += 8
    if event_s < -30: risk += 10
    if data_quality < 70: risk += (70 - data_quality) * 0.25
    comprehensive = clamp(0.28 * base_logic + 0.24 * financial_score + 0.15 * industry_rs_score + 0.12 * event_score + 0.13 * trend_score + 0.08 * data_quality - risk)
    opportunity = clamp(0.55 * comprehensive + 0.25 * certainty + 0.20 * elasticity - max(0, risk - 10) * 0.5)
    up_probability = clamp(35 + (opportunity - 50) * 0.75, 5, 90)
    if opportunity >= 72 and risk < 25:
        status = "重点跟踪"
    elif base_logic >= 72 and risk >= 25:
        status = "等回调"
    elif opportunity >= 58:
        status = "观察"
    else:
        status = "剔除/低优先级"
    return {
        **f,
        "base_logic_score": round(base_logic, 2),
        "financial_score": round(financial_score, 2),
        "industry_rs_score": round(industry_rs_score, 2),
        "event_signal_score": round(event_score, 2),
        "technical_score": round(trend_score, 2),
        "certainty_score": round(certainty, 2),
        "elasticity_score": round(elasticity, 2),
        "risk_penalty": round(risk, 2),
        "comprehensive_score": round(comprehensive, 2),
        "opportunity_score": round(opportunity, 2),
        "up_probability": round(up_probability, 2),
        "status": status,
    }


def score_factors(factors: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows = [score_one(f) for f in factors]
    rows.sort(key=lambda r: r.get("opportunity_score", 0), reverse=True)
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return rows
