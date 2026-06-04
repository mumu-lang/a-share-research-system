from __future__ import annotations

import argparse

from prediction_engine import run_prediction_backtest
from schema import load_json, write_json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pack", nargs="?", default="data/latest_data_pack.json")
    parser.add_argument("--start-date", default=None)
    parser.add_argument("--end-date", default=None)
    parser.add_argument("--top-n", type=int, default=5)
    parser.add_argument("--min-prediction-score", type=float, default=60)
    parser.add_argument("--cost-bps", type=float, default=15)
    args = parser.parse_args()
    pack = load_json(args.pack)
    result = run_prediction_backtest(
        pack,
        start_date=args.start_date,
        end_date=args.end_date,
        top_n=args.top_n,
        min_prediction_score=args.min_prediction_score,
        cost_bps=args.cost_bps,
    )
    pack["prediction_backtests"] = [result]
    write_json(args.pack, pack)
    print(result.get("metrics", result))


if __name__ == "__main__":
    main()
