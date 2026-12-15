#!/usr/bin/env bash
# lm-regular-check 샘플 재현 · MCP 를 부르지 않는다 (12/15 테스트 원자료)
#   월간: sample/ (keywords.csv + raw/ + notes.json) → 표·요약·상태 파일 → 검사
#   주간: weekly-sample/ (raw/ + weekly.json + ko_terms.json) → 페이지 → 검사
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
S="$HERE/../../skills/regular-check/scripts"
M="$HERE/sample"
rm -rf "$M/out" "$M"/state*.json
python3 "$S/rc.py" ingest  --in "$M/keywords.csv" --brand 샘표 --workdir "$M"
python3 "$S/rc.py" plan    --workdir "$M"
python3 "$S/rc.py" changes --workdir "$M" > "$M/changes.json"
python3 "$S/rc.py" build   --workdir "$M" --run-at 2026-12-15
python3 "$S/verify.py" --workdir "$M" "$M/out/샘표/check_2026-11.html" --stamp
W="$HERE/weekly-sample"
rm -rf "$W/out"
python3 "$S/weekly.py" filter --workdir "$W" --gt "$W/raw/gt_food_kr.json" > /dev/null
python3 "$S/weekly.py" render --workdir "$W" --spec "$W/weekly.json" --lang kr --terms "$W/ko_terms.json"
python3 "$S/verify.py" --workdir "$W" "$W/out/샘표/weekly_2026-12-08_2026-12-14.html" --stamp
echo "✓ 샘플 재현 · 월간·주간 검사 통과"
