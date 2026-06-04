# Codex 主任务说明：A股预测选股模型自动化升级

你现在接管一个 A 股预测选股模型开发包。目标是把它完善成一个**无需本地 FastAPI、可部署到 GitHub Pages、由 GitHub Actions 自动抓数并生成静态数据包**的专业投研和预测排序系统。

## 一、最终目标

开发一个可持续运行的系统：

```text
GitHub Actions 定时运行 Python 脚本
        ↓
抓取 AKShare / Tushare / 手工 CSV 数据
        ↓
清洗、去重、标准化、避免未来函数
        ↓
生成 data/latest_data_pack.json 与 data/history/YYYY-MM-DD.json
        ↓
GitHub Pages 发布 index.html
        ↓
H5 读取静态 JSON 数据包
        ↓
展示股票池、因子、评分、预测排序、单股诊断、月度滚动回测和模型审计
```

系统**不需要本地 FastAPI**，前端不直接调用 Tushare/AKShare，不暴露 Token。

---

## 二、必须实现的功能

### 1. 数据接入

优先支持：

- Tushare：`pro_bar` 后复权行情、`daily_basic` 历史估值、`fina_indicator` 财务指标、`anns_d` 公告；
- AKShare：A 股后复权日线、东方财富/同花顺行业板块历史行情；
- 手工 CSV：Wind / Choice / 同花顺 / 券商导出的标准数据；
- 股票池：`data/stocks.csv`；
- 研究快照：`data/research_snapshots.csv`；
- 行业映射：`data/industry_map.csv`。

要求：

- 支持增量更新；
- 支持失败重试；
- 支持字段别名识别；
- 支持数据源优先级；
- 支持同一数据多源合并；
- 记录 `source`、`update_time`、`adjust`。

### 2. 数据口径

必须坚持：

- 日线统一使用后复权 `hfq`；
- 历史估值必须按历史日期存储，不能用今日 PE 回测过去；
- 财报回测必须按 `ann_date <= asof_date`，不能按 `report_date` 直接可见；
- 公告事件必须用 `event_hash` 去重；
- 股票行业必须通过 `stock_industry_map` 或 `industry_map.csv` 统一映射；
- 回测不能使用未来函数。

### 3. 模型计算

实现以下模块：

```text
factors = 技术趋势 + 行业相对强弱 + 财务兑现 + 公告事件 + 研究快照 + 数据质量
score = 产业逻辑分 + 财务兑现分 + 行业相对强弱分 + 公告事件分 + 技术趋势分 + A股生态适配分 + 数据质量分 - 风险惩罚
```

输出：

- 综合分；
- 向上概率；
- 当前机会分；
- 确定性分；
- 弹性分；
- 风险惩罚；
- 数据质量分；
- 推荐状态：重点跟踪 / 等回调 / 观察 / 剔除。

同时实现预测层：

```text
历史训练样本 = 每月末可见因子 + 下一月相对同池中位数收益标签
prediction = 机器学习跑赢概率 + 规则机会分 + 确定性分 - 风险惩罚
```

输出：

- 预测分；
- 跑赢概率；
- 风险等级；
- 模型动作；
- 预测模型训练与验证指标；
- 预测模型月度滚动回测。

### 4. 回测

实现月度滚动回测：

- 每月末评分；
- 下月或未来 N 个月收益验证；
- Top N 组合；
- 交易成本；
- 行业中性可选；
- 剔除 ST、停牌、成交额过低、上市时间过短、涨停无法买入、跌停无法卖出；
- 输出累计收益、年化收益、最大回撤、胜率、Rank IC、换手率、每月持仓。

### 5. H5 前端

`index.html` + `assets/app.js` 必须实现：

- 自动读取 `data/latest_data_pack.json`；
- 支持上传 JSON 数据包；
- 支持上传 CSV 并预览；
- 展示总览仪表盘；
- 展示预测排序表；
- 展示单股诊断；
- 展示训练与验证摘要；
- 展示回测曲线与月度持仓；
- 支持导出预测 CSV；
- 支持导出当前数据包；
- 支持权重参数调整；
- 提示数据质量问题和未来函数风险。

前端不得依赖需要编译的框架。优先使用原生 HTML/CSS/JS。

---

## 三、开发顺序

### Step 1：跑通样本

```bash
pip install -r requirements.txt
python scripts/build_sample_pack.py
python scripts/validate_data_pack.py data/latest_data_pack.json
python scripts/score_model.py data/latest_data_pack.json
python scripts/predict_model.py data/latest_data_pack.json
python scripts/backtest_monthly.py data/latest_data_pack.json --top-n 3
python scripts/backtest_prediction.py data/latest_data_pack.json --top-n 3
python -m pytest -q
python -m http.server 8080
```

### Step 2：修正数据脚本

重点检查：

- `scripts/data_sources.py` 中 AKShare/Tushare 字段映射是否符合最新接口；
- 日期格式统一为 `YYYY-MM-DD`；
- `code` 统一为 6 位字符串；
- Tushare `ts_code` 内部再转换为 `.SH/.SZ/.BJ`；
- 所有网络请求加入错误处理和空数据保护。

### Step 3：增强因子和评分

完善：

- 20/60/120/250 日收益；
- 52周位置；
- 20日均线偏离；
- 60日最大回撤；
- 波动率；
- 成交额强度；
- 行业相对收益；
- 公告衰减分；
- 财报可见性；
- 数据质量分。

### Step 3.5：增强预测模型

重点检查：

- `scripts/prediction_engine.py` 是否只使用 `asof_date` 前可见数据；
- 训练标签是否来自下一月真实收益；
- 训练/验证是否按时间切分；
- 样本不足时是否显示规则兜底；
- `prediction_backtests` 是否不使用未来函数。

### Step 4：增强 H5

要求页面美观、可交互、移动端可用。保留核心投研逻辑，不要做成花哨页面。

### Step 5：配置 GitHub Actions / Pages

完善 `.github/workflows/update_data.yml`，确保：

- 可手动触发；
- 可定时触发；
- 使用 `TUSHARE_TOKEN` Secret；
- 更新 data 文件夹；
- 不泄露 Token；
- 失败时生成错误日志。

---

## 四、验收标准

1. `python -m pytest -q` 通过；
2. `python scripts/build_sample_pack.py` 能生成样本数据包；
3. `python scripts/validate_data_pack.py data/latest_data_pack.json` 通过；
4. `index.html` 能读取样本数据包并展示；
5. 评分表不为空；
6. 回测结果不为空；
7. `data/latest_data_pack.json` 包含：stocks、daily_prices、daily_basic、financials、events、industry_prices、research_snapshots、scores、predictions、prediction_model、backtests、prediction_backtests；
8. 财报因子使用 `ann_date` 可见性；
9. 历史估值使用 `daily_basic` 历史表；
10. 公告事件使用 hash 去重。

---

## 五、禁止事项

- 不要把 Tushare Token 写入前端；
- 不要用当前估值回测历史；
- 不要用未来公告/未来财报；
- 不要混用前复权、后复权、不复权价格；
- 不要把模型包装成“保证预测准确”；
- 不要为了提高回测收益而引入未来函数。

---

## 六、优先优化方向

1. 数据可靠性 > 页面好看；
2. 无未来函数 > 回测收益高；
3. 可复盘 > 主观推荐；
4. 行业相对强弱 > 个股绝对涨幅；
5. 财报兑现 + 订单事件 + 买点约束 > 单纯题材强度。

开始工作前，请先阅读 `docs/SYSTEM_SPEC.md`、`docs/DATA_SCHEMA.md` 和 `docs/PREDICTION_MODEL.md`。
