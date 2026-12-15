#!/usr/bin/env bash
# 由 src/ 組裝 Claude 版與 Gemini 版，執行 skill_check.py 後打包到 dist/
set -euo pipefail
N=design-alkali-activated-slag-mix
ROOT="$(cd "$(dirname "$0")" && pwd)"
B="$ROOT/.build"
rm -rf "$B" && mkdir -p "$B/claude/$N" "$B/gemini/$N" "$ROOT/dist"
for P in claude gemini; do
  cp -r "$ROOT/src/scripts" "$ROOT/src/references" "$B/$P/$N/"
  cp "$ROOT/src/SKILL_$P.md" "$B/$P/$N/SKILL.md"
done
find "$B" \( -name __pycache__ -o -name .DS_Store -o -name '*.pyc' \) -prune -exec rm -rf {} +
python3 "$ROOT/tools/skill_check.py" "$B/claude/$N" --zip "$ROOT/dist/$N.skill"
python3 "$ROOT/tools/skill_check.py" "$B/gemini/$N" --gemini --zip "$ROOT/dist/$N.zip"
rm -rf "$B"
