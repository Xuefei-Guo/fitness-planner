#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────
#  AI 健身营养助手 — 一键启动脚本
#  用法: ./run.sh [--port 端口号]  (默认 8501)
# ─────────────────────────────────────────────────────────────
set -euo pipefail

# ── 切换到脚本所在目录（fitness-planner/） ──────────────────
cd "$(dirname "$0")"

PORT=8501
while [[ $# -gt 0 ]]; do
  case $1 in
    --port) PORT="$2"; shift 2 ;;
    *) echo "未知参数: $1"; exit 1 ;;
  esac
done

# ── 1. 检查 .env 文件 ────────────────────────────────────────
if [[ ! -f .env ]]; then
  if [[ -f .env.example ]]; then
    cp .env.example .env
    echo "✅ 已从 .env.example 创建 .env，请先填写 OPENAI_API_KEY 后重新运行。"
    exit 1
  else
    echo "❌ 缺少 .env 文件，请创建并配置 OPENAI_API_KEY。"
    exit 1
  fi
fi

# ── 2. 检查 API Key 是否已配置 ───────────────────────────────
KEY=$(grep -E "^OPENAI_API_KEY=" .env | cut -d= -f2- | xargs)
if [[ -z "$KEY" || "$KEY" == "sk-your-key-here" ]]; then
  echo "⚠️  警告: OPENAI_API_KEY 未配置或仍为示例值。"
  echo "   AI 生成功能将不可用。如需使用，请编辑 .env 后重启。"
  echo ""
fi

# ── 3. 安装/同步依赖（使用 uv） ──────────────────────────────
if [[ ! -d .venv ]]; then
  echo "📦 首次运行，正在创建虚拟环境并安装依赖..."
  if command -v uv &>/dev/null; then
    uv sync
  else
    echo "❌ 未找到 uv。请先安装: https://docs.astral.sh/uv/getting-started/installation/"
    exit 1
  fi
else
  # 检查 uv.lock 是否比 .venv 新（依赖有变更则重新同步）
  if [[ -f uv.lock && uv.lock -nt .venv/pyvenv.cfg ]]; then
    echo "📦 依赖有更新，正在同步..."
    uv sync
  fi
fi

# ── 4. 启动 Streamlit ────────────────────────────────────────
echo ""
echo "🚀 启动 AI 健身营养助手 → http://localhost:${PORT}"
echo "   按 Ctrl+C 停止服务"
echo ""

.venv/bin/streamlit run app.py \
  --server.port "$PORT" \
  --server.headless false \
  --browser.gatherUsageStats false
