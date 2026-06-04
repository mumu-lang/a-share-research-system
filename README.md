# A股预测选股模型 V1.0

本项目参考 `A_share_codex_autobuild_pack_V1_20260603` 制作，在原有规则评分、数据包、回测和 H5 页面基础上，新增一层可复盘的预测模型：

- 使用月末可见因子生成历史训练样本；
- 用轻量逻辑回归预测“未来一个月相对同池股票中位数跑赢概率”；
- 输出预测分、跑赢概率、风险等级和模型动作；
- 同时保留原规则机会分，便于对照；
- H5 页面可离线预览，也可部署到 GitHub Pages。

## 快速开始

推荐方式：双击项目根目录的 `Start_macOS.command`。它会自动启动本地后台并打开页面。

```text
Start_macOS.command
```

启动后浏览器会打开类似地址：

```text
http://127.0.0.1:8780
```

如果端口被占用，程序会自动尝试后续端口。

macOS 启动器会优先调用 Homebrew Python：

```text
/opt/homebrew/bin/python3
```

如果 Homebrew 的 `Python.app` 被 macOS 隐私权限拦住，启动器会自动复制前端、数据包和本地后台到 `/tmp/A_share_prediction_model_runtime`，继续用 Homebrew Python 启动，避免卡在 `Operation not permitted`。

备用方式：

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/run_all_local.py
python scripts/local_server.py --open
```

也可以直接打开 `index.html`。页面会使用 `data/latest_data_pack.js` 里的内嵌数据兜底，但导出接口和后台状态只在 `Start_macOS.command` 或 `scripts/local_server.py` 启动后可用。

## 程序结构

### 1. 前端启动

- `Start_macOS.command`：macOS 双击入口；
- `scripts/local_server.py`：本地 H5 后台，负责打开页面、提供数据和导出接口；
- `index.html` + `assets/app.js`：前端页面；
- `data/latest_data_pack.js`：直接打开 `index.html` 时的兜底数据。

### 2. 核心程序

- `scripts/factor_engine.py`：因子计算；
- `scripts/score_engine.py`：规则机会分；
- `scripts/prediction_engine.py`：训练样本、预测模型、预测回测；
- `scripts/run_all_local.py`：本地一键重建样本包、评分、预测和回测。

### 3. 后端导出

本地后台提供以下接口：

```text
GET /api/health
GET /api/data-pack
GET /api/export/predictions.csv
GET /api/export/latest_data_pack.json
GET /api/export/frontend-pack.js
```

前端的“导出预测CSV”和“导出数据包”会优先走这些接口；如果只是直接打开 HTML，则自动退回前端本地导出。

## 常用命令

生成样本数据包：

```bash
python scripts/build_sample_pack.py
```

刷新规则评分：

```bash
python scripts/score_model.py data/latest_data_pack.json
```

训练并生成预测排行：

```bash
python scripts/predict_model.py data/latest_data_pack.json --train-start-date 2024-08-01
```

运行预测模型月度回测：

```bash
python scripts/backtest_prediction.py data/latest_data_pack.json --top-n 5 --min-prediction-score 60
```

只启动页面和导出后台：

```bash
python scripts/local_server.py --open
```

## 真实数据

维护股票池：

```text
data/stocks.csv
data/research_snapshots.csv
data/manual_events.csv
```

配置 `.env` 或 GitHub Secrets：

```text
TUSHARE_TOKEN=你的Token
DATA_PROVIDER=tushare,akshare,manual
A_SHARE_START_DATE=2023-01-01
A_SHARE_ADJUST=hfq
```

更新真实数据包：

```bash
python scripts/update_data_pack.py --mode live --start-date 2023-01-01
```

## 输出字段

核心结果写入 `data/latest_data_pack.json`：

- `scores` / `predictions`：预测排序结果；
- `prediction_score`：综合预测分；
- `ml_probability`：未来一个月相对同池中位数跑赢概率；
- `rule_opportunity_score`：原规则机会分；
- `risk_level`：低 / 中 / 高；
- `model_action`：重点候选 / 观察等待买点 / 逻辑强但风险高 / 暂不纳入 / 数据不足；
- `prediction_model`：训练摘要、验证指标、模型权重；
- `prediction_backtests`：按预测分选股的月度滚动回测。

## 重要声明

本项目用于投研建模、候选池筛选和复盘，不构成投资建议。模型不能保证预测准确，也不能替代实时公告、财报核验、流动性检查、仓位控制和个人风险判断。
