#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
RES="$ROOT/ios/RepostiumStudio/Resources"

mkdir -p "$RES/fonts" "$RES/sounds"
cp -f "$ROOT/assets/repostium_textbox.png" "$RES/repostium_textbox.png"
if [ -f "$ROOT/assets/logo.png" ]; then
  cp -f "$ROOT/assets/logo.png" "$RES/logo.png"
fi
cp -f "$ROOT/assets/fonts/PlusJakartaSans-ExtraBold.ttf" "$RES/fonts/"
cp -f "$ROOT/assets/fonts/NotoSans-Bold.ttf" "$RES/fonts/"
cp -f "$ROOT/assets/sounds/"*.m4a "$RES/sounds/"

echo "[OK] Asset Repostium disalin ke ios/RepostiumStudio/Resources/"
