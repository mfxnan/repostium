#!/usr/bin/env bash
# Shortcut menghentikan proses background Repostium Interactive Web Studio.

set -u
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUNTIME_DIR="$SCRIPT_DIR/.studio"
PID_FILE="$RUNTIME_DIR/server.pid"

stopped=0

stop_pid() {
  local p="$1"
  [ -z "$p" ] && return 1
  if ! kill -0 "$p" 2>/dev/null; then
    return 1
  fi
  kill "$p" 2>/dev/null || true
  for _ in 1 2 3 4 5 6 7 8 9 10 11 12; do
    if ! kill -0 "$p" 2>/dev/null; then
      return 0
    fi
    sleep 0.25
  done
  kill -9 "$p" 2>/dev/null || true
  return 0
}

if [ -f "$PID_FILE" ]; then
  PID="$(tr -d '[:space:]' < "$PID_FILE" 2>/dev/null || true)"
  if stop_pid "$PID"; then
    echo "[OK] Server Repostium Studio dihentikan (PID: $PID)."
    stopped=1
  fi
  rm -f "$PID_FILE"
fi

# Fallback: cek jika ada proses Python studio_web.py lain yang tersisa
if command -v pgrep >/dev/null 2>&1; then
  STRAY_PIDS="$(pgrep -f "python[0-9.]* .*studio_web\.py" 2>/dev/null || true)"
  for sp in $STRAY_PIDS; do
    if [ "$sp" = "$$" ] || [ "$sp" = "$PPID" ]; then
      continue
    fi
    if stop_pid "$sp"; then
      echo "[OK] Proses studio_web.py tambahan dihentikan (PID: $sp)."
      stopped=1
    fi
  done
fi

if [ "$stopped" -eq 0 ]; then
  echo "[INFO] Tidak ada server Repostium Studio yang sedang berjalan."
fi
