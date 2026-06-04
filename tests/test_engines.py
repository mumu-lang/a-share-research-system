import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from schema import normalize_code, normalize_date, event_hash
from score_engine import score_one
from build_sample_pack import build
from schema import load_json
from prediction_engine import build_training_frame, build_predictions, run_prediction_backtest
from app_core import export_rows_csv, ranked_rows


def test_schema_helpers():
    assert normalize_code("688676.SH") == "688676"
    assert normalize_date("20260603") == "2026-06-03"
    assert len(event_hash("688676", "2026-06-03", "重大合同")) == 32


def test_score_one_basic():
    row = {"trend_score":80,"bottleneck_score":85,"order_score":75,"performance_score":70,"policy_score":65,"a_share_style_score":70,"revenue_yoy":40,"profit_yoy":80,"ret60":0.2,"ret120":0.3,"pos52w":0.7,"data_quality":90,"event_score":30}
    s = score_one(row)
    assert 0 <= s["opportunity_score"] <= 100
    assert "status" in s


def test_build_sample_pack(tmp_path, monkeypatch):
    monkeypatch.chdir(Path(__file__).resolve().parents[1])
    build()
    pack = load_json("data/latest_data_pack.json")
    assert len(pack["stocks"]) > 0
    assert len(pack["scores"]) > 0
    assert len(pack["backtests"]) > 0
    assert len(pack["prediction_backtests"]) > 0
    assert "prediction_model" in pack
    assert "prediction_score" in pack["scores"][0]
    assert Path("data/latest_data_pack.js").exists()


def test_prediction_training_and_backtest(monkeypatch):
    monkeypatch.chdir(Path(__file__).resolve().parents[1])
    build()
    pack = load_json("data/latest_data_pack.json")
    frame = build_training_frame(pack, start_date="2024-08-01", end_date="2026-06-01")
    assert len(frame) >= 20
    predicted = build_predictions(pack, asof_date="2026-06-01", train_start_date="2024-08-01")
    top = predicted["predictions"][0]
    assert 0 <= top["ml_probability"] <= 100
    assert 0 <= top["prediction_score"] <= 100
    assert top["risk_level"] in {"低", "中", "高"}
    result = run_prediction_backtest(pack, start_date="2025-01-01", end_date="2026-06-01", top_n=3)
    assert "metrics" in result
    assert result["metrics"]["months"] > 0


def test_backend_export_helpers(monkeypatch):
    monkeypatch.chdir(Path(__file__).resolve().parents[1])
    build()
    pack = load_json("data/latest_data_pack.json")
    rows = ranked_rows(pack)
    csv_text = export_rows_csv(rows)
    assert "prediction_rank,code,name" in csv_text
    assert rows[0]["code"] in csv_text
