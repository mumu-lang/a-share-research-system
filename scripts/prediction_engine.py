"""Prediction layer for the static A-share research pack.

The model trains on month-end, point-in-time factors and predicts whether a
stock is likely to outperform the cross-sectional median in the next month.
It is intentionally lightweight: numpy logistic regression keeps the project
static-site friendly and avoids a scikit-learn dependency.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from factor_engine import compute_factors
from score_engine import score_factors
from schema import normalize_code, now_str


FEATURE_COLUMNS = [
    "base_logic_score",
    "financial_score",
    "industry_rs_score",
    "event_signal_score",
    "technical_score",
    "certainty_score",
    "elasticity_score",
    "risk_penalty",
    "opportunity_score",
    "ret20",
    "ret60",
    "ret120",
    "ret250",
    "pos52w",
    "ma_dev20",
    "vol60",
    "maxdd60",
    "pe_ttm",
    "pb",
    "turnover_rate",
    "revenue_yoy",
    "profit_yoy",
    "gross_margin",
    "roe",
    "debt_ratio",
    "event_score",
    "data_quality",
]


def clamp(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))


def _safe_float(value: Any) -> float:
    if value is None or value == "":
        return float("nan")
    try:
        return float(value)
    except Exception:
        return float("nan")


def _sigmoid(z: np.ndarray | float) -> np.ndarray | float:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35, 35)))


def _logit(p: float) -> float:
    p = min(0.98, max(0.02, p))
    return math.log(p / (1.0 - p))


def _prepare_prices(pack: Dict[str, Any]) -> pd.DataFrame:
    prices = pd.DataFrame(pack.get("daily_prices", []))
    if prices.empty:
        return prices
    prices = prices.copy()
    prices["code"] = prices["code"].map(normalize_code)
    prices["trade_date"] = pd.to_datetime(prices["trade_date"])
    prices["close"] = pd.to_numeric(prices["close"], errors="coerce")
    prices = prices.dropna(subset=["code", "trade_date", "close"])
    return prices.sort_values(["code", "trade_date"])


def _month_ends(prices: pd.DataFrame, start_date: Optional[str], end_date: Optional[str]) -> List[str]:
    if prices.empty:
        return []
    p = prices.copy()
    if start_date is None:
        start_ts = p["trade_date"].min() + pd.Timedelta(days=150)
    else:
        start_ts = pd.to_datetime(start_date)
    end_ts = pd.to_datetime(end_date) if end_date else p["trade_date"].max()
    p = p[(p["trade_date"] >= start_ts) & (p["trade_date"] <= end_ts)]
    days = sorted(p["trade_date"].unique())
    if not days:
        return []
    df = pd.DataFrame({"trade_date": days})
    df["month"] = df["trade_date"].dt.to_period("M")
    return [d.strftime("%Y-%m-%d") for d in df.groupby("month")["trade_date"].max().tolist()]


def _future_return(prices: pd.DataFrame, code: str, asof_date: str, sell_date: str) -> Optional[float]:
    p = prices[prices["code"] == normalize_code(code)].sort_values("trade_date")
    if p.empty:
        return None
    # Use the first trading day after the signal date to avoid same-close lookahead.
    entry_rows = p[p["trade_date"] > pd.to_datetime(asof_date)]
    if entry_rows.empty:
        return None
    entry = entry_rows.iloc[0]
    exit_rows = p[p["trade_date"] >= pd.to_datetime(sell_date)]
    if exit_rows.empty:
        return None
    exit_ = exit_rows.iloc[0]
    if not entry["close"]:
        return None
    return float(exit_["close"] / entry["close"] - 1.0)


def _feature_matrix(rows: List[Dict[str, Any]], model: Optional[Dict[str, Any]] = None) -> np.ndarray:
    matrix = np.array([[ _safe_float(r.get(c)) for c in FEATURE_COLUMNS ] for r in rows], dtype=float)
    if model:
        med = np.array([model["feature_medians"].get(c, 0.0) for c in FEATURE_COLUMNS], dtype=float)
        mean = np.array([model["feature_means"].get(c, 0.0) for c in FEATURE_COLUMNS], dtype=float)
        std = np.array([model["feature_stds"].get(c, 1.0) or 1.0 for c in FEATURE_COLUMNS], dtype=float)
        matrix = np.where(np.isfinite(matrix), matrix, med)
        return (matrix - mean) / std
    return matrix


def build_training_frame(
    pack: Dict[str, Any],
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> pd.DataFrame:
    prices = _prepare_prices(pack)
    if prices.empty:
        return pd.DataFrame()
    month_ends = _month_ends(prices, start_date, end_date)
    records: List[Dict[str, Any]] = []
    for i in range(len(month_ends) - 1):
        asof_date = month_ends[i]
        next_date = month_ends[i + 1]
        scores = score_factors(compute_factors(pack, asof_date=asof_date))
        month_rows: List[Tuple[Dict[str, Any], float]] = []
        for row in scores:
            future_ret = _future_return(prices, row.get("code", ""), asof_date, next_date)
            if future_ret is None or not math.isfinite(future_ret):
                continue
            month_rows.append((row, future_ret))
        if len(month_rows) < 3:
            continue
        median_return = float(np.median([r for _, r in month_rows]))
        for row, future_ret in month_rows:
            rec = {c: _safe_float(row.get(c)) for c in FEATURE_COLUMNS}
            rec.update({
                "code": row.get("code", ""),
                "name": row.get("name", ""),
                "industry": row.get("industry", ""),
                "asof_date": asof_date,
                "next_date": next_date,
                "future_return": future_ret,
                "relative_return": future_ret - median_return,
                "label": 1 if future_ret > median_return else 0,
            })
            records.append(rec)
    return pd.DataFrame(records)


def _standardize_training_matrix(df: pd.DataFrame) -> Tuple[np.ndarray, Dict[str, float], Dict[str, float], Dict[str, float]]:
    raw = df[FEATURE_COLUMNS].apply(pd.to_numeric, errors="coerce")
    medians = raw.median(numeric_only=True).fillna(0.0)
    filled = raw.fillna(medians)
    means = filled.mean(numeric_only=True).fillna(0.0)
    stds = filled.std(numeric_only=True).replace(0, 1.0).fillna(1.0)
    x = ((filled - means) / stds).to_numpy(dtype=float)
    return (
        x,
        {c: float(medians.get(c, 0.0)) for c in FEATURE_COLUMNS},
        {c: float(means.get(c, 0.0)) for c in FEATURE_COLUMNS},
        {c: float(stds.get(c, 1.0) or 1.0) for c in FEATURE_COLUMNS},
    )


def _chronological_split(df: pd.DataFrame, validation_frac: float = 0.25) -> Tuple[pd.DataFrame, pd.DataFrame]:
    if df.empty:
        return df, df
    dates = sorted(df["asof_date"].unique())
    if len(dates) < 4:
        return df, df.iloc[0:0].copy()
    val_count = max(1, int(round(len(dates) * validation_frac)))
    val_dates = set(dates[-val_count:])
    train = df[~df["asof_date"].isin(val_dates)].copy()
    valid = df[df["asof_date"].isin(val_dates)].copy()
    if train.empty:
        return df, df.iloc[0:0].copy()
    return train, valid


def _fit_logistic(x: np.ndarray, y: np.ndarray, epochs: int = 900, lr: float = 0.08, l2: float = 0.015) -> Tuple[np.ndarray, float]:
    n, m = x.shape
    if n == 0:
        return np.zeros(m), 0.0
    base_rate = float(np.mean(y)) if len(y) else 0.5
    w = np.zeros(m, dtype=float)
    b = _logit(base_rate)
    if len(set(y.astype(int).tolist())) < 2:
        return w, b
    for epoch in range(epochs):
        p = _sigmoid(x @ w + b)
        err = p - y
        grad_w = (x.T @ err) / n + l2 * w
        grad_b = float(np.mean(err))
        step = lr / math.sqrt(1 + epoch / 120)
        w -= step * grad_w
        b -= step * grad_b
    return w, float(b)


def _evaluate(y: np.ndarray, p: np.ndarray, future_returns: np.ndarray) -> Dict[str, Any]:
    if len(y) == 0:
        return {"rows": 0}
    pred = p >= 0.5
    tp = int(np.sum((pred == 1) & (y == 1)))
    fp = int(np.sum((pred == 1) & (y == 0)))
    fn = int(np.sum((pred == 0) & (y == 1)))
    acc = float(np.mean(pred == y))
    precision = tp / max(1, tp + fp)
    recall = tp / max(1, tp + fn)
    brier = float(np.mean((p - y) ** 2))
    top_n = max(1, int(math.ceil(len(p) * 0.2)))
    order = np.argsort(-p)
    top_ret = float(np.mean(future_returns[order[:top_n]])) if len(future_returns) else 0.0
    all_ret = float(np.mean(future_returns)) if len(future_returns) else 0.0
    return {
        "rows": int(len(y)),
        "accuracy": round(acc, 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "brier": round(brier, 4),
        "top20_avg_forward_return": round(top_ret, 4),
        "all_avg_forward_return": round(all_ret, 4),
        "top20_excess_forward_return": round(top_ret - all_ret, 4),
    }


def train_prediction_model(
    pack: Dict[str, Any],
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Dict[str, Any]:
    df = build_training_frame(pack, start_date=start_date, end_date=end_date)
    if len(df) < 20 or df["label"].nunique() < 2:
        base_rate = float(df["label"].mean()) if len(df) else 0.5
        return {
            "model_type": "rule_fallback_v1",
            "target": "next_month_outperform_cross_section_median",
            "feature_columns": FEATURE_COLUMNS,
            "feature_medians": {c: 0.0 for c in FEATURE_COLUMNS},
            "feature_means": {c: 0.0 for c in FEATURE_COLUMNS},
            "feature_stds": {c: 1.0 for c in FEATURE_COLUMNS},
            "weights": {c: 0.0 for c in FEATURE_COLUMNS},
            "bias": _logit(base_rate),
            "trained_at": now_str(),
            "train_rows": int(len(df)),
            "validation_rows": 0,
            "metrics": {"rows": int(len(df)), "note": "样本不足，使用规则兜底概率"},
            "is_fallback": True,
        }
    train, valid = _chronological_split(df)
    x_train, medians, means, stds = _standardize_training_matrix(train)
    y_train = train["label"].to_numpy(dtype=float)
    weights, bias = _fit_logistic(x_train, y_train)
    train_prob = _sigmoid(x_train @ weights + bias)
    train_metrics = _evaluate(
        y_train,
        train_prob,
        train["future_return"].to_numpy(dtype=float),
    )
    if valid.empty:
        valid_metrics = {"rows": 0, "note": "历史月份不足，未切分验证集"}
    else:
        valid_rows = valid.to_dict("records")
        x_valid = _feature_matrix(valid_rows, {
            "feature_medians": medians,
            "feature_means": means,
            "feature_stds": stds,
        })
        y_valid = valid["label"].to_numpy(dtype=float)
        valid_prob = _sigmoid(x_valid @ weights + bias)
        valid_metrics = _evaluate(
            y_valid,
            valid_prob,
            valid["future_return"].to_numpy(dtype=float),
        )
    return {
        "model_type": "numpy_logistic_v1",
        "target": "next_month_outperform_cross_section_median",
        "feature_columns": FEATURE_COLUMNS,
        "feature_medians": medians,
        "feature_means": means,
        "feature_stds": stds,
        "weights": {c: round(float(w), 8) for c, w in zip(FEATURE_COLUMNS, weights)},
        "bias": round(float(bias), 8),
        "trained_at": now_str(),
        "train_rows": int(len(train)),
        "validation_rows": int(len(valid)),
        "metrics": {"train": train_metrics, "validation": valid_metrics},
        "is_fallback": False,
    }


def _fallback_probability(row: Dict[str, Any]) -> float:
    opp = _safe_float(row.get("opportunity_score"))
    certainty = _safe_float(row.get("certainty_score"))
    risk = _safe_float(row.get("risk_penalty"))
    quality = _safe_float(row.get("data_quality"))
    opp = 50.0 if not math.isfinite(opp) else opp
    certainty = 50.0 if not math.isfinite(certainty) else certainty
    risk = 20.0 if not math.isfinite(risk) else risk
    quality = 70.0 if not math.isfinite(quality) else quality
    return min(0.88, max(0.12, 0.38 + (opp - 50) * 0.0055 + (certainty - 50) * 0.0025 - risk * 0.0015 + (quality - 70) * 0.001))


def _risk_level(row: Dict[str, Any]) -> str:
    risk = _safe_float(row.get("risk_penalty"))
    quality = _safe_float(row.get("data_quality"))
    vol = _safe_float(row.get("vol60"))
    pos52w = _safe_float(row.get("pos52w"))
    risk = 0.0 if not math.isfinite(risk) else risk
    quality = 100.0 if not math.isfinite(quality) else quality
    vol = 0.0 if not math.isfinite(vol) else vol
    pos52w = 0.5 if not math.isfinite(pos52w) else pos52w
    if risk >= 35 or quality < 60 or vol > 0.9 or pos52w > 0.95:
        return "高"
    if risk >= 20 or quality < 75 or vol > 0.65 or pos52w > 0.86:
        return "中"
    return "低"


def _action(row: Dict[str, Any], probability: float, prediction_score: float, risk_level: str) -> str:
    quality = _safe_float(row.get("data_quality"))
    opportunity = _safe_float(row.get("opportunity_score"))
    quality = 0.0 if not math.isfinite(quality) else quality
    opportunity = 0.0 if not math.isfinite(opportunity) else opportunity
    if quality < 55:
        return "数据不足"
    if prediction_score >= 72 and probability >= 0.58 and risk_level != "高":
        return "重点候选"
    if prediction_score >= 64 and risk_level != "高":
        return "观察等待买点"
    if opportunity >= 68 and risk_level == "高":
        return "逻辑强但风险高"
    return "暂不纳入"


def apply_prediction_model(rows: List[Dict[str, Any]], model: Dict[str, Any]) -> List[Dict[str, Any]]:
    if not rows:
        return []
    if model.get("is_fallback"):
        probabilities = np.array([_fallback_probability(r) for r in rows], dtype=float)
    else:
        x = _feature_matrix(rows, model)
        weights = np.array([model["weights"].get(c, 0.0) for c in FEATURE_COLUMNS], dtype=float)
        probabilities = _sigmoid(x @ weights + float(model.get("bias", 0.0)))
    enriched: List[Dict[str, Any]] = []
    for row, p in zip(rows, probabilities):
        probability = float(p)
        opportunity = _safe_float(row.get("opportunity_score"))
        certainty = _safe_float(row.get("certainty_score"))
        risk = _safe_float(row.get("risk_penalty"))
        opportunity = 50.0 if not math.isfinite(opportunity) else opportunity
        certainty = 50.0 if not math.isfinite(certainty) else certainty
        risk = 20.0 if not math.isfinite(risk) else risk
        prediction_score = clamp(0.55 * probability * 100 + 0.30 * opportunity + 0.15 * certainty - max(0.0, risk - 25.0) * 0.55)
        risk_level = _risk_level(row)
        new_row = {
            **row,
            "rule_opportunity_score": round(opportunity, 2),
            "ml_probability": round(probability * 100, 2),
            "prediction_score": round(prediction_score, 2),
            "risk_level": risk_level,
            "model_action": _action(row, probability, prediction_score, risk_level),
            "model_target": model.get("target", ""),
        }
        enriched.append(new_row)
    enriched.sort(key=lambda r: r.get("prediction_score", 0), reverse=True)
    for i, row in enumerate(enriched, 1):
        row["prediction_rank"] = i
    return enriched


def build_predictions(
    pack: Dict[str, Any],
    asof_date: Optional[str] = None,
    train_start_date: Optional[str] = None,
) -> Dict[str, Any]:
    prices = _prepare_prices(pack)
    if prices.empty:
        pack["prediction_model"] = {"error": "no daily_prices"}
        pack["predictions"] = []
        return pack
    if asof_date is None:
        asof_date = prices["trade_date"].max().strftime("%Y-%m-%d")
    factors = compute_factors(pack, asof_date=asof_date)
    scored = score_factors(factors)
    model = train_prediction_model(pack, start_date=train_start_date, end_date=asof_date)
    predictions = apply_prediction_model(scored, model)
    pack["factors"] = factors
    pack["scores"] = predictions
    pack["predictions"] = predictions
    pack["prediction_model"] = model
    pack.setdefault("meta", {})["prediction_asof_date"] = asof_date
    pack["meta"]["prediction_target"] = "未来一个月相对同池中位数跑赢概率"
    return pack


def run_prediction_backtest(
    pack: Dict[str, Any],
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    top_n: int = 5,
    min_prediction_score: float = 60,
    cost_bps: float = 15,
) -> Dict[str, Any]:
    prices = _prepare_prices(pack)
    if prices.empty:
        return {"error": "no daily_prices"}
    month_ends = _month_ends(prices, start_date, end_date)
    months: List[Dict[str, Any]] = []
    equity = 1.0
    prev_holdings: set[str] = set()
    for i in range(1, len(month_ends) - 1):
        asof_date = month_ends[i]
        next_date = month_ends[i + 1]
        work_pack = {**pack}
        work_pack = build_predictions(work_pack, asof_date=asof_date, train_start_date=start_date)
        rows = [
            r for r in work_pack.get("predictions", [])
            if r.get("prediction_score", 0) >= min_prediction_score and r.get("model_action") != "数据不足"
        ][:top_n]
        holdings = {r.get("code", "") for r in rows}
        returns = []
        for row in rows:
            ret = _future_return(prices, row.get("code", ""), asof_date, next_date)
            if ret is not None:
                returns.append(ret)
        gross_return = float(np.mean(returns)) if returns else 0.0
        turnover = 1.0 if not prev_holdings else len(holdings.symmetric_difference(prev_holdings)) / max(1, len(holdings.union(prev_holdings)))
        net_return = gross_return - turnover * cost_bps / 10000.0
        equity *= 1.0 + net_return
        months.append({
            "asof_date": asof_date,
            "next_date": next_date,
            "holdings": [r.get("code", "") for r in rows],
            "holding_names": [r.get("name", "") for r in rows],
            "avg_prediction_score": round(float(np.mean([r.get("prediction_score", 0) for r in rows])) if rows else 0.0, 2),
            "avg_ml_probability": round(float(np.mean([r.get("ml_probability", 0) for r in rows])) if rows else 0.0, 2),
            "gross_return": round(gross_return, 4),
            "net_return": round(net_return, 4),
            "turnover": round(turnover, 4),
            "equity": round(equity, 4),
        })
        prev_holdings = holdings
    returns = [m["net_return"] for m in months]
    eq = pd.Series([1.0] + [m["equity"] for m in months])
    maxdd = float((eq / eq.cummax() - 1).min()) if len(eq) else 0.0
    win_rate = float(np.mean([r > 0 for r in returns])) if returns else 0.0
    total_return = equity - 1.0
    annualized = equity ** (12 / max(1, len(months))) - 1.0 if months else 0.0
    return {
        "params": {
            "start_date": start_date,
            "end_date": end_date,
            "top_n": top_n,
            "min_prediction_score": min_prediction_score,
            "cost_bps": cost_bps,
            "target": "next_month_outperform_cross_section_median",
        },
        "metrics": {
            "total_return": round(total_return, 4),
            "annualized_return": round(annualized, 4),
            "max_drawdown": round(maxdd, 4),
            "win_rate": round(win_rate, 4),
            "months": len(months),
        },
        "monthly": months,
    }
