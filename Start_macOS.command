#!/bin/zsh
set -u

PROJECT_DIR="${0:A:h}"
SERVER_SCRIPT="$PROJECT_DIR/scripts/local_server.py"
INDEX_FILE="$PROJECT_DIR/index.html"
RUNTIME_DIR="/tmp/A_share_prediction_model_runtime"

cd "$PROJECT_DIR" || exit 1

echo "正在启动 A股预测选股模型..."
echo "项目目录：$PROJECT_DIR"
echo

PYTHON_BIN=""
PYTHON_CANDIDATES=(
  "/opt/homebrew/bin/python3"
  "/usr/local/bin/python3"
  "$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3"
  "/usr/bin/python3"
  "$(command -v python3 2>/dev/null || true)"
)

SEEN=":"
for CANDIDATE in "${PYTHON_CANDIDATES[@]}"; do
  [ -n "$CANDIDATE" ] || continue
  [ -x "$CANDIDATE" ] || continue
  case "$SEEN" in
    *":$CANDIDATE:"*) continue ;;
  esac
  SEEN="${SEEN}${CANDIDATE}:"
  if "$CANDIDATE" -c 'import sys; print(sys.version.split()[0])' >/dev/null 2>&1; then
    PYTHON_BIN="$CANDIDATE"
    break
  fi
done

if [ -z "$PYTHON_BIN" ]; then
  echo "未找到可用 Python，改为打开静态页面。"
  /usr/bin/open "$INDEX_FILE"
  read -r "?按回车关闭窗口..."
  exit 0
fi

PYTHON_VERSION="$("$PYTHON_BIN" -c 'import sys; print(sys.version.split()[0])' 2>/dev/null || echo unknown)"
echo "Python：$PYTHON_BIN ($PYTHON_VERSION)"
echo

SERVER_ARGS=()
if [ "${A_SHARE_NO_OPEN:-0}" != "1" ]; then
  SERVER_ARGS+=(--open)
fi

run_direct() {
  "$PYTHON_BIN" "$SERVER_SCRIPT" "${SERVER_ARGS[@]}"
}

prepare_runtime_copy() {
  rm -rf "$RUNTIME_DIR"
  mkdir -p "$RUNTIME_DIR/scripts" "$RUNTIME_DIR/assets" "$RUNTIME_DIR/data"
  cp "$PROJECT_DIR/index.html" "$RUNTIME_DIR/index.html"
  cp "$PROJECT_DIR/assets/app.js" "$RUNTIME_DIR/assets/app.js"
  cp "$PROJECT_DIR/assets/styles.css" "$RUNTIME_DIR/assets/styles.css"
  cp "$PROJECT_DIR/data/latest_data_pack.json" "$RUNTIME_DIR/data/latest_data_pack.json"
  cp "$PROJECT_DIR/data/latest_data_pack.js" "$RUNTIME_DIR/data/latest_data_pack.js"
  cp "$PROJECT_DIR/scripts/local_server.py" "$RUNTIME_DIR/scripts/local_server.py"
  cp "$PROJECT_DIR/scripts/app_core.py" "$RUNTIME_DIR/scripts/app_core.py"
}

run_runtime_copy() {
  echo
  echo "项目目录下启动受限，切换到临时运行目录继续启动..."
  prepare_runtime_copy
  cd "$RUNTIME_DIR" || exit 1
  "$PYTHON_BIN" "$RUNTIME_DIR/scripts/local_server.py" "${SERVER_ARGS[@]}"
}

if [ "${A_SHARE_FORCE_RUNTIME_COPY:-0}" = "1" ]; then
  run_runtime_copy
  STATUS=$?
else
  run_direct
  STATUS=$?
  if [ "$STATUS" -ne 0 ]; then
    run_runtime_copy
    STATUS=$?
  fi
fi

if [ "$STATUS" -ne 0 ]; then
  echo
  echo "本地后台仍未启动，正在打开静态页面兜底..."
  /usr/bin/open "$INDEX_FILE"
  echo
  echo "若仍无法使用，请在 系统设置 > 隐私与安全性 > 文件和文件夹 中允许 Terminal 和 Python 访问 Documents。"
  read -r "?按回车关闭窗口..."
fi

exit "$STATUS"
