#!/usr/bin/env bash
# expected/ 는 oracle.py(독립 구현)로 만든다 · 스킬 스크립트를 쓰지 않는다
set -euo pipefail
cd "$(dirname "$0")"
O() { python3 oracle.py "$@" >/dev/null; }
O fixtures/v01_tax.json --base 2026-07 --category "세금 환급" -o expected/v01_base2026-07.csv
O fixtures/v02_soda.json --base 2026-05 --category 사이다 -o expected/v02_base2026-05.csv
O fixtures/v02_soda.json --base 2026-10 --category 사이다 -o expected/v02_base2026-10.csv
O fixtures/v02_soda.json --detect -o expected/v02_detect.csv
O fixtures/v03_razor.json --detect -o expected/v03_detect.csv
O fixtures/v04_kw.json --detect -o expected/v04_detect.csv
O fixtures/v04_kw.json --base 2026-08 -o expected/v04_base2026-08.csv
O fixtures/v04_kw.json --base 2026-08 --spike -o expected/v04_spike2026-08.csv
O fixtures/v05_old.json --base 2024-03 -o expected/v05_base2024-03.csv
O fixtures/v06_messy.json --base 2026-06 -o expected/v06_base2026-06.csv
O fixtures/v08_month.json --month 2026-08 -o expected/v08_month2026-08.csv
O fixtures/v09_us.json --detect -o expected/v09_detect.csv
O fixtures/v09_us.json --base 2026-04 --category "toner pads" -o expected/v09_base2026-04.csv
O fixtures/v11_kw.json --extra fixtures/v11_retry.json --base 2026-06 --day 1 --category 라면 -o expected/v11_base2026-06.csv
O fixtures/v14_water.json --base 2026-10 --category 생수 -o expected/v14_base2026-10.csv
echo "expected: $(ls expected | wc -l | tr -d ' ') files"
