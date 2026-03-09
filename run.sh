#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────
#  AI Fitness & Nutrition Planner — startup script
#  Usage: ./run.sh [--port PORT]  (default: 8501)
# ─────────────────────────────────────────────────────────────
set -euo pipefail

# ── Change to the project directory ─────────────────────────
cd "$(dirname "$0")"

PORT=8501
while [[ $# -gt 0 ]]; do
  case $1 in
    --port) PORT="$2"; shift 2 ;;
    *) echo "Unknown argument: $1"; exit 1 ;;
  esac
done

# ── 1. Check .env file ───────────────────────────────────────
if [[ ! -f .env ]]; then
  if [[ -f .env.example ]]; then
    cp .env.example .env
    echo "✅ Created .env from .env.example. Please fill in ANTHROPIC_API_KEY and re-run."
    exit 1
  else
    echo "❌ Missing .env file. Please create one and set ANTHROPIC_API_KEY."
    exit 1
  fi
fi

# ── 2. Check API Key ─────────────────────────────────────────
# Keep startup resilient when key is absent in .env under `set -euo pipefail`.
KEY=$(grep -E "^ANTHROPIC_API_KEY=" .env | cut -d= -f2- | xargs || true)
if [[ -z "$KEY" || "$KEY" == "sk-ant-your-key-here" ]]; then
  echo "⚠️  Warning: ANTHROPIC_API_KEY is not set or still has a placeholder value."
  echo "   AI features will be unavailable. Edit .env and restart to enable them."
  echo ""
fi

# ── 3. Install / sync dependencies (uv) ─────────────────────
if ! command -v uv &>/dev/null; then
  echo "❌ uv not found. Install it from: https://docs.astral.sh/uv/getting-started/installation/"
  exit 1
fi

if [[ ! -d .venv ]]; then
  echo "📦 First run — creating virtual environment and installing dependencies..."
  uv sync
else
  # Re-sync if uv.lock is newer than the venv (dependencies changed)
  if [[ ! -f .venv/pyvenv.cfg ]]; then
    echo "📦 Existing .venv looks incomplete, re-syncing..."
    uv sync
  elif [[ -f uv.lock && uv.lock -nt .venv/pyvenv.cfg ]]; then
    echo "📦 Dependencies updated, syncing..."
    uv sync
  fi
fi

# ── 4. Start Streamlit ───────────────────────────────────────
echo ""
echo "🚀 Starting AI Fitness & Nutrition Planner → http://localhost:${PORT}"
echo "   Press Ctrl+C to stop"
echo ""

uv run streamlit run app.py \
  --server.port "$PORT" \
  --server.headless false \
  --browser.gatherUsageStats false
