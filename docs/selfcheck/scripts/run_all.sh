#!/usr/bin/env bash
# run_all.sh · 브라우저 점검을 돌리고 채점한다.
#
#   EVAL_DIR=<평가 폴더> SKILL_DIR=<스킬 zip 또는 폴더> ./run_all.sh
#
# 필요: python3 · (브라우저 점검을 할 때만) node 18+ · playwright chromium
# 브라우저 점검은 로컬에서만 돈다 — 어드민 배치 서버에는 playwright 가 없다.
set -e
cd "$(dirname "$0")"
EVAL_DIR="${EVAL_DIR:-$(cd .. && pwd)}"
export EVAL_DIR
mkdir -p "$EVAL_DIR/grading"

if command -v node >/dev/null && [ -f "$EVAL_DIR/cases.json" ]; then
  python3 - "$EVAL_DIR/cases.json" <<'PY' | while IFS=$'\t' read -r n d k; do
import json, sys, os
cfg = json.load(open(sys.argv[1], encoding="utf-8"))
art = cfg.get("spec", {}).get("artifact", "report.html")
for c in cfg.get("cases", []):
    if c.get("dir"):
        print("\t".join([c["n"], os.path.join(c["dir"], art), c.get("search", "")]))
PY
    [ -f "$d" ] && node ui_test.js "$n" "$d" "$k" || echo "  $n · 산출물 없음 · 건너뜀"
  done
else
  echo "node 가 없거나 cases.json 이 없어 브라우저 점검을 건너뜁니다 (Q1 은 skip)"
fi

python3 checks.py
