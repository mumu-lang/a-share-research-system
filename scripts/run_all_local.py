from __future__ import annotations

import subprocess, sys

cmds = [
    [sys.executable, "scripts/build_sample_pack.py"],
    [sys.executable, "scripts/validate_data_pack.py", "data/latest_data_pack.json"],
    [sys.executable, "scripts/score_model.py", "data/latest_data_pack.json"],
    [sys.executable, "scripts/predict_model.py", "data/latest_data_pack.json", "--train-start-date", "2024-08-01"],
    [sys.executable, "scripts/backtest_monthly.py", "data/latest_data_pack.json", "--top-n", "3"],
    [sys.executable, "scripts/backtest_prediction.py", "data/latest_data_pack.json", "--top-n", "3", "--min-prediction-score", "58"],
]
for c in cmds:
    print("RUN", " ".join(c))
    subprocess.check_call(c)
print("All local tasks completed.")
