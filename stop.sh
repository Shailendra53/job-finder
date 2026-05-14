#!/usr/bin/env bash
# Stop the Job Finder web server (fallback if UI shutdown button is unavailable).

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$DIR/.server.pid"

if [ ! -f "$PID_FILE" ]; then
    echo "No PID file found — server may not be running."
    exit 0
fi

PID=$(cat "$PID_FILE")

if kill -0 "$PID" 2>/dev/null; then
    echo "Stopping server (PID $PID)..."
    kill "$PID"
    rm -f "$PID_FILE"
    echo "Server stopped."
else
    echo "Process $PID not found — already stopped."
    rm -f "$PID_FILE"
fi
