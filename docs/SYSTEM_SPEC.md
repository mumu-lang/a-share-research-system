# 系统规格说明

## 1. 架构

本系统采用静态站点 + 云端定时数据包架构：

```text
scripts/update_data_pack.py       # Python 抓数、清洗、生成数据包
.github/workflows/update_data.yml # GitHub Actions 定时运行
scripts/local_server.py           # 本地启动、数据读取、后端导出
index.html + assets/app.js        # GitHub Pages H5 前端
data/latest_data_pack.js          # 直接打开 index.html 的内嵌数据兜底
```

不使用本地 FastAPI。前端优先读取本地后台 `/api/data-pack`，其次读取静态 JSON，最后使用内嵌 JS 数据兜底；前端不直接接触任何付费数据源 Token。

## 2. 模块

| 模块 | 文件 | 说明 |
|---|---|---|
| 数据源 | scripts/data_sources.py | AKShare/Tushare/CSV 抓取与映射 |
| Schema | scripts/schema.py | 字段规范、日期和代码标准化 |
| 因子 | scripts/factor_engine.py | 技术、财务、行业、事件因子 |
| 评分 | scripts/score_engine.py | 产业链瓶颈重估模型 |
| 预测 | scripts/prediction_engine.py | 历史月末样本训练、预测排序、预测回测 |
| 回测 | scripts/backtest_engine.py | 月度滚动回测 |
| 本地后台 | scripts/local_server.py | 一键打开、健康检查、数据读取、CSV/JSON 导出 |
| 核心服务 | scripts/app_core.py | 标准库核心读写和导出工具 |
| 数据包 | scripts/update_data_pack.py | 生成 latest_data_pack.json |
| 前端 | index.html, assets/app.js | H5 展示与交互 |

## 2.1 启动和导出接口

推荐入口：

```text
Start_macOS.command
```

本地后台接口：

```text
GET /api/health
GET /api/data-pack
GET /api/export/predictions.csv
GET /api/export/latest_data_pack.json
GET /api/export/frontend-pack.js
```

## 3. 核心建模目标

目标不是预测明天涨跌，而是给候选池做可复盘排序：

- 未来一个月相对同股票池中位数是否跑赢；
- 规则机会分与机器学习概率是否相互确认；
- 高分股票是否存在过热、波动、估值或数据质量风险；
- 预测选股组合在月度滚动回测中的收益、回撤和胜率。

## 4. 专业约束

- 使用后复权日线；
- 使用历史估值而非当前估值；
- 财报按公告日可见；
- 公告事件去重；
- 行业体系统一；
- 回测加入交易限制；
- 输出概率、赔率和风险，不承诺收益。
