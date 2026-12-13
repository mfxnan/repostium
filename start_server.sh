#!/usr/bin/env bash
# Jalankan Repostium Interactive Web Studio di background + tampilkan live log.
# Menekan Ctrl+C HANYA menghentikan tampilan log; server tetap berjalan di background.
# Untuk menghentikan server, jalankan: ./stop_server.sh

set -u
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR" || exit 1

RUNTIME_DIR="$SCRIPT_DIR/.studio"
PID_FILE="$RUNTIME_DIR/server.pid"
LOG_FILE="$RUNTIME_DIR/server.log"
mkdir -p "$RUNTIME_DIR"

PY_BIN=""
if [ -x "$SCRIPT_DIR/.venv/bin/python" ]; then
  PY_BIN="$SCRIPT_DIR/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PY_BIN="$(command -v python3)"
elif command -v python >/dev/null 2>&1; then
  PY_BIN="$(command -v python)"
else
  echo "[ERROR] Python tidak ditemukan. Jalankan setup terlebih dahulu."
  exit 1
fi

is_alive() {
  local p="$1"
  [ -n "$p" ] && kill -0 "$p" 2>/dev/null
}

PID=""
if [ -f "$PID_FILE" ]; then
  OLD_PID="$(tr -d '[:space:]' < "$PID_FILE" 2>/dev/null || true)"
  if is_alive "$OLD_PID"; then
    PID="$OLD_PID"
    echo "[INFO] Server Repostium Studio sudah berjalan di background (PID: $PID)."
  else
    rm -f "$PID_FILE"
  fi
fi

if [ -z "$PID" ]; then
  : > "$LOG_FILE"
  PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8 nohup "$PY_BIN" -u "$SCRIPT_DIR/studio_web.py" --pid-file "$PID_FILE" "$@" >> "$LOG_FILE" 2>&1 </dev/null &
  PID=$!
  echo "$PID" > "$PID_FILE"

  # Tunggu sebentar untuk memastikan server berhasil hidup
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    if ! is_alive "$PID"; then
      echo "[ERROR] Server gagal dijalankan. Log terakhir:"
      cat "$LOG_FILE"
      rm -f "$PID_FILE"
      exit 1
    fi
    if grep -q "berjalan di" "$LOG_FILE" 2>/dev/null; then
      break
    fi
    sleep 0.25
  done
  echo "[OK] Server berjalan di background (PID: $PID) -> http://127.0.0.1:8765"
fi

echo "-------------------------------------------------------------------"
echo "Menampilkan live log (.studio/server.log)..."
echo "  • Tekan Ctrl+C untuk berhenti melihat log (server TETAP berjalan)."
echo "  • Jalankan ./stop_server.sh untuk menghentikan server background."
echo "-------------------------------------------------------------------"

TAIL_PID=""
cleanup_tail() {
  if [ -n "$TAIL_PID" ] && kill -0 "$TAIL_PID" 2>/dev/null; then
    kill "$TAIL_PID" 2>/dev/null || true
    wait "$TAIL_PID" 2>/dev/null || true
  fi
  echo ""
  echo "[INFO] Tampilan log dihentikan. Server TETAP berjalan di background (PID: $PID)."
  echo "[INFO] Jalankan ./stop_server.sh untuk menghentikan server."
  exit 0
}
trap cleanup_tail INT TERM

tail -n 30 -f "$LOG_FILE" &
TAIL_PID=$!
wait "$TAIL_PID" 2>/dev/null || true
