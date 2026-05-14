#!/usr/bin/env bash
# Start the Job Agent web server in the background.

set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$DIR/.server.pid"
LOG_FILE="$DIR/logs/server.log"
ENV_FILE="$DIR/.env"

# Load .env if present
if [ -f "$ENV_FILE" ]; then
    set -a
    # shellcheck disable=SC1090
    source "$ENV_FILE"
    set +a
fi

HOST="${SERVER_HOST:-127.0.0.1}"
PORT="${SERVER_PORT:-8000}"
LLM_BACKEND="${LLM_BACKEND:-ollama}"

if [ "$LLM_BACKEND" = "lmstudio" ]; then
    LLM_MODEL="${LM_STUDIO_MODEL:-local-model}"
    LLM_API="${LM_STUDIO_BASE_URL:-http://localhost:1234/v1}"
else
    LLM_MODEL="${OLLAMA_MODEL:-qwen2.5:14b}"
    LLM_API=""
fi

MAX_MEM="${MAX_MEMORY_MB:-256}"

# Check if already running
if [ -f "$PID_FILE" ]; then
    OLD_PID=$(cat "$PID_FILE")
    if kill -0 "$OLD_PID" 2>/dev/null; then
        echo ""
        echo "  ! Server is already running (PID $OLD_PID)"
        echo "    Open : http://$HOST:$PORT"
        echo "    Stop : Shutdown button in the UI, or ./stop.sh"
        echo ""
        exit 0
    else
        rm -f "$PID_FILE"
    fi
fi

# Ensure logs directory exists
mkdir -p "$DIR/logs"

# Activate venv if present
if [ -f "$DIR/venv/bin/activate" ]; then
    # shellcheck disable=SC1091
    source "$DIR/venv/bin/activate"
fi

# ── Banner ────────────────────────────────────────────────────────────────────
_row() { printf "  %-12s %s\n" "$1" "$2"; }
DIV="  ----------------------------------------"

echo ""
echo "  Job Finder -- Starting Up"
echo "$DIV"
_row "URL:"        "http://$HOST:$PORT"
_row "LLM:"        "$LLM_BACKEND"
_row "Model:"      "$LLM_MODEL"
if [ -n "$LLM_API" ]; then
    _row "API:"    "$LLM_API"
fi
_row "Memory cap:" "${MAX_MEM} MB"
_row "Logs:"       "logs/server.log"
echo "$DIV"
echo "  Stop: Shutdown button in the UI, or ./stop.sh"
echo ""
# ─────────────────────────────────────────────────────────────────────────────

# Resolve python binary — PYTHON_BIN in .env takes priority, then venv, then system
if [ -n "${PYTHON_BIN:-}" ]; then
    PYTHON="$PYTHON_BIN"
elif [ -n "${VIRTUAL_ENV:-}" ]; then
    PYTHON="$VIRTUAL_ENV/bin/python"
else
    PYTHON=$(command -v python || command -v python3)
fi

# Start server in background, redirect stdout/stderr to log
nohup "$PYTHON" "$DIR/run_web.py" >> "$LOG_FILE" 2>&1 &
SERVER_PID=$!
echo $SERVER_PID > "$PID_FILE"

echo "  Server started  PID $SERVER_PID"
echo "  Open http://$HOST:$PORT in your browser."
echo ""
