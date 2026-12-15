#!/usr/bin/env bash
# lm-regular-check 샘플 재현 · MCP 를 부르지 않는다 (12/15 테스트 원자료)
#   월간: sample/ (keywords.csv + raw/ + notes.json) → 표·요약·상태 파일 → 검사
#   주간: weekly-sample/ (raw/ + weekly.json + ko_terms.json) → 페이지 → 검사
#   흐름: simulation/ · 11/1 첫 실행(기준 달 10월) → 주간 4회(상태 파일에 쌓임) → 12/3 월간 보고(기준 달 11월)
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
Z="$HERE/simulation"
rm -rf "$Z/out" "$Z/requests" "$Z"/state*.json
python3 "$S/rc.py" ingest --in "$Z/keywords.csv" --brand 새미네부엌 --workdir "$Z"
python3 "$S/rc.py" build  --workdir "$Z" --base-month 2026-10 --run-at 2026-11-01 --notes "$Z/notes-first.json"
python3 "$S/verify.py" --workdir "$Z" "$Z/out/새미네부엌/check_2026-10.html" --stamp
for n in 1 2 3 4; do
  python3 "$S/weekly.py" render --workdir "$Z" --spec "$Z/weekly-$n.json" --lang kr
done
for f in "$Z"/out/새미네부엌/weekly_*.html; do python3 "$S/verify.py" --workdir "$Z" "$f" --stamp; done
# 달 마지막 주에는 그 달 월간 보고를 만들 수 없다 · 막혀야 정상
if python3 "$S/rc.py" build --workdir "$Z" --run-at 2026-11-28 2>/dev/null; then echo "✗ 시점 검사가 막지 못함"; exit 1; fi
python3 "$S/rc.py" build  --workdir "$Z" --run-at 2026-12-03 --actions "$Z/actions.csv"
python3 "$S/verify.py" --workdir "$Z" "$Z/out/새미네부엌/check_2026-11.html" --stamp
"$HERE/trends-export/check.sh"
echo "✓ 샘플 재현 · 월간·주간·흐름·CSV 입력 검사 통과"
