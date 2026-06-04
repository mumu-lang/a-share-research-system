"""Convert Wind/Choice/iFinD CSV files into standard templates.

Example:
    python scripts/convert_vendor_csv.py input.csv data/templates/daily_hfq_converted.csv --kind daily
"""
from __future__ import annotations

import argparse
import pandas as pd
from schema import normalize_code, normalize_date

MAPS = {
    "daily": {
        "S_INFO_WINDCODE":"code", "TRADE_DT":"trade_date", "S_DQ_ADJOPEN":"open", "S_DQ_ADJHIGH":"high", "S_DQ_ADJLOW":"low", "S_DQ_ADJCLOSE":"close", "S_DQ_VOLUME":"volume", "S_DQ_AMOUNT":"amount", "S_DQ_PCTCHANGE":"pct_chg",
        "证券代码":"code", "股票代码":"code", "代码":"code", "日期":"trade_date", "交易日期":"trade_date", "开盘价":"open", "后复权开盘价":"open", "最高价":"high", "后复权最高价":"high", "最低价":"low", "后复权最低价":"low", "收盘价":"close", "后复权收盘价":"close", "成交量":"volume", "成交额":"amount", "涨跌幅":"pct_chg",
    },
    "financials": {"证券代码":"code", "股票代码":"code", "代码":"code", "报告期":"report_date", "公告日期":"ann_date", "营业收入同比":"revenue_yoy", "营收同比":"revenue_yoy", "归母净利润同比":"profit_yoy", "净利润同比":"profit_yoy", "毛利率":"gross_margin", "净利率":"net_margin", "ROE":"roe", "资产负债率":"debt_ratio"},
}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("input")
    p.add_argument("output")
    p.add_argument("--kind", choices=list(MAPS), default="daily")
    p.add_argument("--source", default="vendor_csv")
    args=p.parse_args()
    df=pd.read_csv(args.input, encoding="utf-8-sig")
    mp=MAPS[args.kind]
    df=df.rename(columns={c: mp.get(c,c) for c in df.columns})
    if "code" in df.columns: df["code"]=df["code"].map(normalize_code)
    for c in ["trade_date","report_date","ann_date"]:
        if c in df.columns: df[c]=df[c].map(normalize_date)
    df["source"]=args.source
    if args.kind == "daily": df["adjust"]="hfq"
    df.to_csv(args.output, index=False, encoding="utf-8-sig")
    print("wrote", args.output)

if __name__ == "__main__":
    main()
