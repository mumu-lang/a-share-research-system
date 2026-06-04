from __future__ import annotations

import argparse
from schema import load_json, write_json
from backtest_engine import run_monthly_backtest


def main():
    p=argparse.ArgumentParser()
    p.add_argument("pack", nargs="?", default="data/latest_data_pack.json")
    p.add_argument("--start-date", default=None)
    p.add_argument("--end-date", default=None)
    p.add_argument("--top-n", type=int, default=10)
    p.add_argument("--min-score", type=float, default=55)
    p.add_argument("--cost-bps", type=float, default=15)
    args=p.parse_args()
    pack=load_json(args.pack)
    bt=run_monthly_backtest(pack, args.start_date, args.end_date, args.top_n, args.min_score, args.cost_bps)
    pack["backtests"]=[bt]
    write_json(args.pack, pack)
    print(bt.get("metrics", bt))

if __name__ == "__main__":
    main()
