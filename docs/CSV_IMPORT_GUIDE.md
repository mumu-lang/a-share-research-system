# CSV 导入说明

## 1. Wind 日线字段映射

| Wind | 系统 |
|---|---|
| S_INFO_WINDCODE | code |
| TRADE_DT | trade_date |
| S_DQ_ADJOPEN | open |
| S_DQ_ADJHIGH | high |
| S_DQ_ADJLOW | low |
| S_DQ_ADJCLOSE | close |
| S_DQ_VOLUME | volume |
| S_DQ_AMOUNT | amount |
| S_DQ_PCTCHANGE | pct_chg |

## 2. Choice / 同花顺常见字段

| 导出字段 | 系统字段 |
|---|---|
| 证券代码 / 股票代码 / 代码 | code |
| 日期 / 交易日期 | trade_date |
| 开盘价 / 后复权开盘价 | open |
| 最高价 / 后复权最高价 | high |
| 最低价 / 后复权最低价 | low |
| 收盘价 / 后复权收盘价 | close |
| 成交量 | volume |
| 成交额 | amount |
| 涨跌幅 | pct_chg |

## 3. 注意事项

- 日线必须统一后复权；
- 不要把前复权/不复权/后复权混在一起；
- 百分数字段统一用 12.3 表示 12.3%，不是 0.123；
- 股票代码统一为 6 位；
- 日期统一为 YYYY-MM-DD；
- 行业名称必须和行业指数名称一致。
