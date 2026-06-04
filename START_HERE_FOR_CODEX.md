# START HERE

请把本仓库作为 Codex 的工作目录。第一步阅读 `CODEX_MASTER_PROMPT.md`。

用户正常打开时优先双击：

```text
Start_macOS.command
```

该启动器优先调用 Homebrew Python `/opt/homebrew/bin/python3`。如果 macOS 对 Documents 目录拦截导致 `Operation not permitted`，启动器会复制最小运行包到 `/tmp/A_share_prediction_model_runtime` 后继续启动。

开发验证时运行：

```bash
pip install -r requirements.txt
python scripts/run_all_local.py
python -m pytest -q
python scripts/local_server.py --open
```

浏览器打开：

```text
http://127.0.0.1:8080
```

如果页面能通过本地后台打开，`index.html` 直接打开也能显示内嵌数据，并且页面出现“预测排序”和“训练与验证摘要”，再开始接入真实 AKShare/Tushare 数据。

## Codex 应优先完成的事项

1. 校验并更新 AKShare/Tushare 接口字段映射；
2. 增强 CSV 导入和字段别名识别；
3. 加入 daily_basic 历史估值完整抓取；
4. 严格使用 ann_date 控制财报可见性；
5. 检查 `scripts/prediction_engine.py` 的训练样本、标签和时序切分；
6. 保持 `scripts/local_server.py` 的本地打开和导出接口可用；
7. 完善预测回测的交易限制；
8. 增强 H5 的权重调节、数据上传和图表展示；
9. 完善 GitHub Actions 运行日志和错误提示。
