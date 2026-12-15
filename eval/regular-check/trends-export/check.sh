#!/usr/bin/env bash
# Google Trends 급상승 "내보내기 → CSV" 파일 두 개(12/15 시험)로 weekly.py 의 CSV 입력 경로를 확인한다
#   식음료 분야 17행 · 전체 분야 1,047행 (한국 · 지난 7일)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
S="$HERE/../../../skills/regular-check/scripts"
rm -rf "$HERE/raw" "$HERE/weekly" "$HERE/out" "$HERE/state.json"
python3 "$S/weekly.py" import-trends --workdir "$HERE" --csv "$HERE/export/trending_KR_7d_20261215-1802.csv" --category food
python3 "$S/weekly.py" import-trends --workdir "$HERE" --csv "$HERE/export/trending_KR_7d_20261215-1803.csv" --category all
python3 - "$HERE" <<'PY'
import json, sys
from pathlib import Path
h = Path(sys.argv[1])
food = json.loads((h / "raw/gt_food_kr_20261215.json").read_text())
allr = json.loads((h / "raw/gt_all_kr_20261215.json").read_text())
assert len(food["items"]) == 17, len(food["items"])
assert len(allr["items"]) == 1047, len(allr["items"])
assert food["week"] == "2026-12-09~2026-12-15", food["week"]
first = allr["items"][0]
assert first["start"] == "2026-12-14T06:50+09:00", first["start"]
assert first["ongoing"] and first["end"] is None
assert first["related"] == ["약", "미프지미소"]
assert first["explore_url"].startswith("https://trends.google.com/trends/explore?q=")
assert sum(i["ongoing"] for i in allr["items"]) == 78
assert all(i["news_url"] is None for i in allr["items"])
assert all(not str(i["start"]).startswith("2026년") for i in allr["items"]), "시각을 못 읽은 행이 있다"
assert (h / "weekly/2026-12-09_2026-12-15/trending_KR_7d_20261215-1803.csv").exists()
print("✓ CSV 읽기 · 17행 / 1,047행 · 시각·진행 중·묶인 검색어·탐색 링크")
PY
F=$(python3 "$S/weekly.py" filter --workdir "$HERE" --gt "$HERE/raw/gt_food_kr_20261215.json")
echo "$F" | python3 -c "import json,sys; d=json.load(sys.stdin); k=[x['keyword'] for x in d['kept']]; assert '김치찌개' in k and '순두부' in k, k; print('✓ 식음료 분야에서 남은 행:', k)"
A=$(python3 "$S/weekly.py" filter --workdir "$HERE" --gt "$HERE/raw/gt_all_kr_20261215.json" || true)
echo "$A" | python3 -c "import json,sys; d=json.load(sys.stdin); print('✓ 전체 분야 1,047행 중 남은 행', len(d['kept']), [x['keyword'] for x in d['kept']][:10])"
# 남은 행에 한해 상세 화면을 열고 뉴스 링크를 적는다 · 여기서는 탐색 링크로 대신한다
U=$(python3 -c "import json;print([x for x in json.load(open('$HERE/raw/gt_food_kr_20261215.json'))['items'] if x['keyword']=='김치찌개'][0]['explore_url'])")
python3 "$S/weekly.py" add-news --workdir "$HERE" --gt "$HERE/raw/gt_food_kr_20261215.json" --keyword 김치찌개 --url "$U" --title "Google Trends 상세"
python3 "$S/weekly.py" render --workdir "$HERE" --spec "$HERE/weekly.json" --lang kr
python3 "$S/verify.py" --workdir "$HERE" "$HERE/out/샘표/weekly_2026-12-09_2026-12-15.html" --stamp
echo "✓ CSV 입력 경로 검사 통과"
