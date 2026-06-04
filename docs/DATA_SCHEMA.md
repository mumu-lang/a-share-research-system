# 数据 Schema

## latest_data_pack.json

```json
{
  "meta": {},
  "stocks": [],
  "daily_prices": [],
  "daily_basic": [],
  "financials": [],
  "events": [],
  "industry_prices": [],
  "research_snapshots": [],
  "limit_status": [],
  "scores": [],
  "predictions": [],
  "prediction_model": {},
  "backtests": [],
  "prediction_backtests": []
}
```

同目录会同步生成：

```text
data/latest_data_pack.js
```

该文件把同一份数据写入 `window.__A_SHARE_DATA_PACK__`，用于直接打开 `index.html` 时兜底展示。

## stocks

| 字段 | 必填 | 说明 |
|---|---:|---|
| code | 是 | 6位股票代码 |
| name | 是 | 股票简称 |
| industry | 是 | 统一行业/赛道名称 |
| concept | 否 | 主题/概念 |
| watch_level | 否 | A/B/C/观察 |
| note | 否 | 研究备注 |

## daily_prices

| 字段 | 必填 | 说明 |
|---|---:|---|
| code | 是 | 6位股票代码 |
| trade_date | 是 | YYYY-MM-DD |
| open/high/low/close | 至少close | 后复权价格 |
| volume | 否 | 成交量 |
| amount | 否 | 成交额 |
| pct_chg | 否 | 涨跌幅，百分数 |
| adjust | 是 | 固定 hfq |
| source | 是 | 数据源 |

## daily_basic

| 字段 | 必填 | 说明 |
|---|---:|---|
| code | 是 | 股票代码 |
| trade_date | 是 | 日期 |
| pe_ttm | 否 | TTM 市盈率 |
| pb | 否 | 市净率 |
| ps_ttm | 否 | TTM 市销率 |
| total_mv | 否 | 总市值 |
| circ_mv | 否 | 流通市值 |
| turnover_rate | 否 | 换手率 |

## financials

| 字段 | 必填 | 说明 |
|---|---:|---|
| code | 是 | 股票代码 |
| report_date | 是 | 报告期 |
| ann_date | 强烈建议 | 公告日期，回测只能用 ann_date <= asof_date |
| revenue_yoy | 否 | 营收同比，百分数 |
| profit_yoy | 否 | 净利润同比，百分数 |
| gross_margin | 否 | 毛利率 |
| roe | 否 | ROE |
| debt_ratio | 否 | 资产负债率 |
| operating_cf | 否 | 经营现金流指标 |

## events

| 字段 | 必填 | 说明 |
|---|---:|---|
| code | 是 | 股票代码 |
| event_date | 是 | 事件日期 |
| title | 是 | 公告/事件标题 |
| event_type | 否 | 重大合同/业绩预增/减持/问询等 |
| sentiment | 否 | -100 到 100 |
| strength | 否 | 0 到 100 |
| event_hash | 是 | 去重 hash |

## research_snapshots

主观研究快照必须按 `asof_date` 保存，回测只能读取当时已经存在的快照。

| 字段 | 必填 | 说明 |
|---|---:|---|
| code | 是 | 股票代码 |
| asof_date | 是 | 研究判断日期 |
| trend_score | 是 | 产业趋势 |
| bottleneck_score | 是 | 瓶颈属性 |
| order_score | 是 | 订单/客户验证 |
| performance_score | 是 | 业绩兑现 |
| policy_score | 是 | 政策催化 |
| a_share_style_score | 是 | A股生态适配 |

## predictions / scores

`predictions` 与 `scores` 保存同一份预测排序结果，便于旧页面兼容。

| 字段 | 说明 |
|---|---|
| prediction_rank | 预测排序 |
| code/name/industry | 股票基本信息 |
| prediction_score | 综合预测分 |
| ml_probability | 未来一个月相对同池中位数跑赢概率，0-100 |
| rule_opportunity_score | 原规则机会分 |
| comprehensive_score | 原规则综合分 |
| risk_level | 低 / 中 / 高 |
| model_action | 重点候选 / 观察等待买点 / 逻辑强但风险高 / 暂不纳入 / 数据不足 |
| risk_penalty | 规则风险惩罚 |
| data_quality | 数据完整度 |

## prediction_model

| 字段 | 说明 |
|---|---|
| model_type | `numpy_logistic_v1` 或 `rule_fallback_v1` |
| target | 预测标签定义 |
| train_rows | 训练样本数 |
| validation_rows | 验证样本数 |
| metrics | 训练和验证指标 |
| feature_columns | 使用的特征列表 |
| weights | 逻辑回归权重 |

## prediction_backtests

预测模型按月滚动选股的回测结果，结构与 `backtests` 类似，额外包含每月平均预测分和平均跑赢概率。
