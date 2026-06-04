from __future__ import annotations

import sys
from schema import load_json, write_json
from factor_engine import compute_factors
from score_engine import score_factors


def main(path: str):
    pack=load_json(path)
    factors=compute_factors(pack)
    scores=score_factors(factors)
    pack["factors"]=factors
    pack["scores"]=scores
    write_json(path, pack)
    print(f"Updated scores in {path}: {len(scores)} rows")
    for r in scores[:10]:
        print(r.get("rank"), r.get("code"), r.get("name"), r.get("opportunity_score"), r.get("status"))

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv)>1 else "data/latest_data_pack.json")
