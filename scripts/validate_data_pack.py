from __future__ import annotations

import sys
from schema import load_json, validate_pack_structure


def main(path: str):
    pack = load_json(path)
    errors = validate_pack_structure(pack)
    if errors:
        print("Data pack validation failed:")
        for e in errors:
            print("-", e)
        raise SystemExit(1)
    print(f"OK: {path}")
    print("stocks:", len(pack.get("stocks", [])))
    print("daily_prices:", len(pack.get("daily_prices", [])))
    print("scores:", len(pack.get("scores", [])))

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/latest_data_pack.json")
