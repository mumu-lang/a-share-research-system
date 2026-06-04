from __future__ import annotations

import argparse

from prediction_engine import build_predictions
from schema import load_json, write_json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pack", nargs="?", default="data/latest_data_pack.json")
    parser.add_argument("--asof-date", default=None)
    parser.add_argument("--train-start-date", default=None)
    args = parser.parse_args()
    pack = load_json(args.pack)
    pack = build_predictions(pack, asof_date=args.asof_date, train_start_date=args.train_start_date)
    write_json(args.pack, pack)
    model = pack.get("prediction_model", {})
    print(f"Updated predictions in {args.pack}: {len(pack.get('predictions', []))} rows")
    print(f"Model: {model.get('model_type')} train_rows={model.get('train_rows')} validation_rows={model.get('validation_rows')}")
    for row in pack.get("predictions", [])[:10]:
        print(
            row.get("prediction_rank"),
            row.get("code"),
            row.get("name"),
            row.get("prediction_score"),
            row.get("ml_probability"),
            row.get("risk_level"),
            row.get("model_action"),
        )


if __name__ == "__main__":
    main()
