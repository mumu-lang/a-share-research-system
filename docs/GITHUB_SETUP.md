# GitHub Actions + Pages 部署说明

## 1. 创建仓库

把本文件包解压后推送到 GitHub 仓库。

```bash
git init
git add .
git commit -m "init a-share static research system"
git branch -M main
git remote add origin https://github.com/<your-name>/<repo>.git
git push -u origin main
```

## 2. 配置 Tushare Token

进入 GitHub 仓库：

```text
Settings → Secrets and variables → Actions → New repository secret
```

新增：

```text
TUSHARE_TOKEN = 你的Token
```

## 3. 启用 GitHub Pages

进入：

```text
Settings → Pages → Build and deployment → Source: Deploy from a branch
```

选择：

```text
Branch: main
Folder: /root
```

## 4. 手动运行抓数

进入：

```text
Actions → update-a-share-data → Run workflow
```

系统会生成：

```text
data/latest_data_pack.json
data/history/YYYY-MM-DD.json
```

## 5. 定时任务

`.github/workflows/update_data.yml` 默认设置为工作日北京时间 18:30 左右运行。GitHub cron 使用 UTC 时间，请按需要调整。
