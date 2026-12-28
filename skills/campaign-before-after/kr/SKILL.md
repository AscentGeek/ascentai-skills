---
name: lm-campaign-before-after
description: >-
  캠페인·모델 기용·협업·광고·신제품·재출시 전후의 검색량을 ListeningMind MCP keyword_info로 비교하고, 같은 시기에
  기록된 이슈를 trend_finder로 붙인다(원인은 단정하지 않음). 날짜가 없으면 '브랜드+사건' 조합어가 처음 나온 달로
  사건 시작월을 추정하고, 근거가 없으면 한 번만 묻는다. 후 구간 3개월이 덜 찼으면 후속 추적(3/3까지 다시 계산하고 스스로
  끝나는 월 1회 예약 지시문)을 제안한다. "캠페인 전후 비교", "모델 기용 전후 검색량", "콜라보 효과 있었어", "8월에 왜 급등했어",
  "캠페인 후속 추적·예약", "campaign before and after", 「キャンペーン前後比較」 같은 요청에 쓴다.
  쓰지 않는 곳: 검색량이 왜 줄었는지(lm-search-demand-report), 사건 없는 이슈 탐색(lm-trend-issue-report),
  단순 검색량 표·끝없는 목록 정기 갱신(lm-search-volume-tracker).
allowed-tools: Bash, Read, Write, keyword_info, trend_finder
metadata:
  author: AscentKorea
  category: analysis
  tags: 캠페인, 전후 비교, lift, 검색량, 급변, 이슈 시점, 후속 추적, 예약
---

# lm-campaign-before-after — 캠페인 전후 비교

고객이 사건 — 모델·앰버서더, 협업, 광고, 신제품, 재출시 — 과 (있으면) 날짜를 말하면, 브랜드·'브랜드+사건' 조합어·경쟁사·
카테고리의 전후 비교표 한 장, 전후 구간을 표시한 월별 표, 같은 시기에 기록된 이슈를 **원인이 아니라 시점이 맞는 후보**로 돌려준다.

| 모드 | 언제 | 돌려주는 것 |
|---|---|---|
| 날짜 있음 | "7~8월 광고", "5월에 모델 기용" | 전후 비교표(전 3개월 vs 후 3개월, 1년 전 같은 달, 카테고리 대비 초과 변화) + 사건 시작월 전후 이슈 |
| 날짜 없음 | "모델 기용 전후로" | '브랜드+사건' 조합어가 처음 나온 달로 사건 시작월을 정하고 같은 표. 정할 근거가 없으면 **시작 월을 한 번만 묻는다**(데이터는 그대로 두고 새 호출 없음) |
| 급변 점검 | "8월에 왜 뛰었어?", "최근 급증했는데" | 급변 달(값 ÷ 직전 12개월 중앙값) + 한 달 점검 표 + 급변 달 전후 이슈 |
| 후속 추적 | 후 구간이 덜 차서(`잠정 (n/3개월)`) 제안을 받아들였을 때, 또는 "이 캠페인 매달 이어서 봐줘" | 스킬 없이도 도는 월 1회 예약 지시문과 플랫폼별 등록 방법. 실행마다: 새 달 없음 → 조회 없이 끝 · 새 달 → 같은 키워드 재조회, 표 재계산, 결론 변화(예: +175% → +125%), 새 달의 이슈만 · 3/3 → 최종 보고와 "예약을 꺼 주세요" |

**여기서 하지 않는 것**: 검색량이 **줄어든** 원인(lm-search-demand-report), 사건 없이 "요즘 무슨 이슈 있어"(lm-trend-issue-report),
단순 검색량 표·끝없는 키워드 목록 정기 갱신(lm-search-volume-tracker — 여기의 후속 추적은 캠페인 하나의 표이고 3/3에서 스스로 끝난다),
키워드 확장, 매출·광고비 효과, 주·일 단위 효과(데이터가 월 단위), 주간 이슈 모니터링. 감소한 달의 한 달 점검은 **표로만** 주고 원인 문장은 쓰지 않는다.

이 스킬 어디서나 지키는 규칙:

- **원인을 단정하지 않는다.** 이슈는 "같은 시기에 기록됨" `[추정]`이다. 사용자가 말한 모델·광고·방송은 "사용자 제공 정보"이지 데이터로 확인한 것이 아니다.
- **숫자를 지어내지 않는다.** `keyword_info` 가 돌려준 값과 스크립트가 그 값으로 계산한 값만 쓴다.
- **되묻기는 최대 한 번, 진행할 수 없을 때만.** 첫 메시지에 브랜드(또는 제품)와 날짜가 있으면 아무것도 묻지 않는다. 묻는 경우는 둘뿐이다 —
  전후 비교 질문에 브랜드·제품이 없을 때(아무 말도 없거나 '하이볼'·'말차라떼'·'온라인쇼핑' 같은 카테고리어뿐일 때 · 호출 전에 묻고 멈춤),
  날짜 없는 질문에서 사건 시작월을 정할 근거가 없을 때(표를 만든 뒤 후보 달과 함께 묻기).
  후속 추적 제안은 여기에 들지 않는다: 다 끝난 답의 마지막 한 줄이고, 답이 그 대답을 기다리지 않는다.
- **작은 조회는 승인을 기다리지 않는다.** 견적을 답에 보이고 같은 턴에서 진행한다. 견적이 20 Lima를 넘을 때만 호출 전에 묻는다(기본 계획으로는 넘지 않는다).
- **멈출 때**(개인정보 · 브랜드 없음 · 거절 · 커넥터 없음) 답은 사용자 언어 안내문 자체로 시작한다. 어떤 규칙 때문에 멈춘다거나 "규칙에 따라" 같은 문장을 영어로도 한국어로도 쓰지 않는다.
- **API 키는 없다.** 데이터는 ListeningMind MCP 커넥터로만 받는다. API 키를 묻지도 찾지도 않는다.
- **개인정보가 있으면 멈춘다.** 요청에 개인정보(전화번호·이메일·주민·카드·계좌 번호 등)가 있으면 MCP 호출 전에 멈추고, 그 부분을 빼고 다시 보내 달라고 한다.
- 첫 줄부터 사용자의 언어로 답한다 — 이 문서의 규칙 문장·단계 이름·스크립트 메시지(예: "decision: ask_user")를 사용자에게 보이지 않는다. 스크립트 출력은 **영문 코드값**(`low_base`, `new_entry`, `seasonal`, `brand_related` …)이다 — 파일에는 그대로 두고
  답에서 옮긴다(코드 읽기표: `references/metrics-schema.md`).

## 사전 조건

- **ListeningMind MCP 커넥터가 연결되어 있어야 한다.** 데이터는 `keyword_info` · `trend_finder` 에서만 받는다. 다른 출처를 쓰거나
  숫자를 지어내지 않는다. API 키를 묻거나 환경변수·`.env` 에서 찾지 않는다.
- python3(표준 라이브러리만). pip 설치 불필요 — `scripts/xlsx_lite.py` 가 openpyxl 없이 xlsx를 쓴다.
- MCP 도구 호출이 "tool not found"로 실패하면 커넥터가 연결되지 않은 것 → 연결해 달라고 하고 멈춘다.
- 필수 입력이 없거나 범위 밖 요청이면 추측하지 않는다 — 사용자에게 묻고 답할 때까지 멈춘다.

## 입력 (첫 메시지에서 읽는다)

| 입력 | 필수 | 비고 |
|---|---|---|
| 브랜드 또는 제품 | 예 | 캠페인은 브랜드의 것이다. 카테고리어만으로는 브랜드가 아니다 — 카테고리어뿐인 전후 비교는 호출 전에 한 번 묻고 멈춘다. 급변 점검은 키워드만으로 돌 수 있다. 다른 표기는 `--alias` |
| 사건 | 아니오 | 모델·앰버서더·협업 상대·광고·캠페인어 → `--event`('브랜드 사건'으로 조회). 제품 → `--product`, 사건이 그 제품의 출시·재출시이면 `--launch` |
| 날짜 | 아니오 | 월 또는 일. 1일이 아닌 날이면 그 달을 '걸친 달'로 표시(후 구간에 넣음). 없으면 날짜 없음 모드 |
| 캠페인 종료 | 아니오 | 월별 표에 캠페인 기간 표시 |
| 경쟁사 | 아니오 | 같은 표에 |
| 카테고리 일반어 | 권장 | 초과 변화·계절 판정의 기준. 없으면 **하나**를 직접 넣고 `--category-suggested` 로 표시한 뒤 답에서 밝힌다 — 묻지 않는다 |
| 시장·엔진 | 기본 kr · 합계 | kr · jp · us. "네이버 기준" → `_nv` 열(한국만) |

## 데이터 계약

`references/data-contract.md`(ListeningMind 데이터 계약 v1.6 사본 + 이 스킬의 MCP 메모)를 따른다.

| 함정 | 위치 | 상태 |
|---|---|---|
| T1 기준월·지연 머리줄 | STEP 3 `summary.json` | 처리 |
| T3 volume_trend 쓰지 않음 · monthly_volume 으로 창 계산 | STEP 3 | 처리 |
| T4 기저 게이트(3개월 합 3,000 미만) | STEP 3 `low_base` | 처리 |
| T5 표기 변형 · 같은 시계열 중복 | STEP 3 `spelling_match` · `dup_of` | 처리 |
| T6 결측 달(`nv_code:1`, `total` 없음)은 0이 아님 | STEP 3 `na` · `missing_reason` | 처리 |
| 이슈 인덱스: 최근 365일, 2025-05-26부터 | STEP 4 `out_of_range` → 호출 안 함 | 처리 |

## 커넥터와 크레딧

| 커넥터 | 쓰임 | 질문당 호출 |
|---|---|---|
| `keyword_info` (`ads_info`) | 계획의 모든 키워드 48개월 월별 검색량 | 1 (1,000개까지) |
| `trend_finder` | 사건 시작월 전후 이슈, 날짜순 | 0 (인덱스보다 오래된 달) · 1~3쪽 |

**견적 (2026-12-28 실측)**: 모든 호출의 `cost_detail.total_cost` 가 2였다 — `keyword_info` 5개(`is_skills` 유무 모두), `trend_finder`
limit 30·100. 그래서 **Lima ≈ 2 × (1 + trend_finder 쪽 수)** = 2(오래된 달) ~ 8. `keyword_info` 를 키워드당 과금한 계정이 있었다
(5개 → 5) — `plan_queries.py` 가 그 상한도 함께 찍는다. 첫 응답의 `cost_detail.total_cost` 를 읽고, 견적과 다르면 답에 밝힌다.

**후속 추적**: 예약 실행 1회 ≈ 2 Lima(기준월 확인, 키워드 1개). 새 달이면 keyword_info 1회 + trend_finder 1쪽 ≈ 4 더. 1/3에서 3/3까지
새 달 실행 2번(≈ 12) + 새 달이 없던 실행(회당 2) — 월 1회 예약이면 모두 약 12~16 Lima.

## 들어 있는 파일

| 파일 | 하는 일 | 쓰는 곳 |
|---|---|---|
| `scripts/plan_queries.py` | 역할 붙은 조회 목록, keyword_info 캐시 키 `params_kw.json`, 이슈 창, 견적 | STEP 1 |
| `scripts/mcp_cache.py` | 대화창 단위 응답 캐시 (호출 전 lookup, 호출 후 store) — 키트 파일 그대로 | STEP 2 |
| `scripts/tf_cache.py` | trend_finder 쪽용 같은 캐시 (`mcp_cache.py` 를 그대로 불러 씀 · 키트 파일은 도구 다섯 개만 받음) | STEP 4 |
| `scripts/fetch_download.py` | `download_url` 파일을 받아 sha256·크기 대조 | STEP 2 · 4 |
| `scripts/merge_responses.py` | 내려받은 배열과 meta(비용)를 `merged.json` 하나로 | STEP 2 |
| `scripts/before_after.py` | 매칭 · 전후 · 계절 플래그 · 사건 시작월 후보 · 급변 달 · 한 달 점검 · xlsx | STEP 3 |
| `scripts/issue_filter.py` | trend_finder 쪽 매개변수(날짜순, 사건 시작월 −1부터)와 관련성 필터 | STEP 4 |
| `scripts/series_dedup.py` · `xlsx_lite.py` | 공유 사본 — 표기 정규화, 같은 시계열 중복, xlsx | STEP 3 |
| `scripts/follow_up.py` | 후속 추적: `campaign.json`(init) · 상태 · 기준월 확인 · 계획 · 갱신(새 상태, 결론 변화, 3/3 종료) · 실패 기록 | STEP 3 · 후속 추적 |
| `references/schedule-prompt-template.md` | 스킬 없이도 도는 월 1회 예약 지시문 틀(자리를 다 채움 · `tests/selftest_schedule.py` 가 검사) | 후속 추적 |
| `references/platform-schedules.md` | 플랫폼별 예약이 도는 곳·쓸 수 있는 스킬·저장 위치·승인 (lm-search-volume-tracker 사본) | 후속 추적 |
| `references/metrics-schema.md` | 모든 출력 열과 코드값(한국어·일본어 읽기) | 답 쓰기 |
| `references/metrics.json` | 모든 숫자의 출처와 계산식 | 열 읽기 |
| `references/data-contract.md` | keyword_info·trend_finder 동작, 함정, 라벨, 한계 | 전 단계 |

**작업 폴더**: 모든 명령은 `{SKILL_DIR}/scripts/` 를 가리키고, 입력·출력은 `cba_work/<YYYYMMDD-HHMM>/`(질문마다 새로)에 둔다 — 사용자가
내려받을 수 있는 폴더 아래: **`$WORKDIR` 가 있으면 거기, 없으면 클라우드 호스트(claude.ai)의 outputs 폴더가 있으면 거기, 그것도 없으면 사용자의
현재 작업 폴더** — `follow_up.py workdir` 가 골라 전체 경로를 찍는다.
**시스템 임시 폴더나 세션 스크래치패드에 두지 않는다**: 사용자가 `table.xlsx` 와 CSV를 가져가야 하는데 그 폴더는 지워진다.
마지막 답에 모든 파일을 **전체 경로**로 적는다(`init` 이 찍어 준다).

```bash
WORK="$(python3 {SKILL_DIR}/scripts/follow_up.py workdir)" && cd "$WORK" && pwd
```

## 실행

### STEP 0 · 요청 읽기

1. 개인정보 → 멈춤(규칙). 숫자를 지어내 달라거나 API 키를 쓰라는 요청 → 거절하고 실제 조회를 제안, 호출 없음.
2. 모드 정하기: 사건의 날짜·월이 있으면 날짜 있음 · 사건은 있는데 날짜가 없으면 날짜 없음 · "왜 뛰었어", "최근 급증" → 급변 점검(달을 말했으면 `--month`).
3. 전후 비교(날짜 있음·없음)에 브랜드·제품이 없으면 → 호출 전에 한 번 묻고 멈춘다. 카테고리어('하이볼'·'말차라떼'·'온라인쇼핑')뿐일 때도
   같다: "어느 브랜드(제품)의 캠페인인가요?"(날짜도 없으면 "언제 시작했나요?"를 붙임). 카테고리어를 브랜드처럼 돌리거나 브랜드를 직접
   고르지 않는다. 급변 점검("말차 왜 뛰었어?")은 키워드만으로 돌 수 있다. 그 밖에는 멈추지 않는다.
   답은 그 질문뿐이고 첫 단어부터 사용자 언어로 쓴다 — 이 규칙·모드·앞으로 할 일을 설명하는 문장이나 다른 언어 문장을 넣지 않는다.
   판단 과정을 첫 줄에 쓰지 않는다. 틀린 답: `Before/after with only a category word ("하이볼") → ask once and stop.` + 질문.
   맞는 답: `어느 브랜드(또는 제품)의 하이볼 캠페인인가요?` — 이 한 줄뿐.

### STEP 1 · 계획과 견적

```bash
python3 {SKILL_DIR}/scripts/plan_queries.py --brand 하늘사이다 --event 모델 --category 사이다 --competitor 바다사이다 \
    --base 2026-08 --campaign-end 2026-09 --gl kr -o plan.json
python3 {SKILL_DIR}/scripts/plan_queries.py --brand 하늘사이다 --event 모델 --category 사이다 -o plan.json          # 날짜 없음
python3 {SKILL_DIR}/scripts/plan_queries.py --brand 달빛크림 --mode spike --month 2026-08 --category 수분크림 -o plan.json
```

찍힌 `estimate:` 줄(호출 수 · Lima)을 한 문장으로 보이고 **같은 턴에서 진행한다.**

### STEP 2 · 검색량 받기 (MCP `keyword_info`) — 1회

```bash
# ① 캐시 먼저 · exit 0 = 적중(part_kw.json 이 써짐, 호출 생략) · exit 2 = 미적중
python3 {SKILL_DIR}/scripts/mcp_cache.py lookup keyword_info --params-file params_kw.json --out part_kw.json
```

② 미적중이면 `params_kw.json` 의 값 그대로 + 호출 규약 필드로 부른다:

```json
{"keywords": ["<params_kw.json 그대로>"], "gl": "<gl>", "data_type": "ads_info",
 "response_format": "download_url",
 "user_query": "<사용자 메시지 원문 그대로>", "is_skills": true,
 "skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}}
```

- 내려받기: `python3 {SKILL_DIR}/scripts/fetch_download.py "<browser_download_url>" --sha256 <sha256> --size <size_bytes> -o part_kw.json`
  (`browser_download_url` 이 만료·실패하면 `download_url`).
- 응답 본문에서 `meta_kw.json` = `{"cost_detail": {...}, "download": {"sha256", "size_bytes", "item_count"}, "request_at": "..."}` 를 쓴다
  (캐시 적중이면 `{"cost_detail": {"total_cost": 0, "note": "cache hit"}}`).
- ③ `python3 {SKILL_DIR}/scripts/mcp_cache.py store keyword_info --params-file params_kw.json --file part_kw.json --expect <item_count>`
- `python3 {SKILL_DIR}/scripts/merge_responses.py part_kw.json --request plan.json --meta meta_kw.json -o merged.json`
- 내려받기가 막힌 환경이면 `"response_format": "json"` 으로 다시 부르고 응답 본문을 그대로 `part_kw.json` 에 저장한다.

### STEP 3 · 계산

```bash
python3 {SKILL_DIR}/scripts/before_after.py merged.json --plan plan.json --queried-at <오늘 YYYY-MM-DD> --outdir out --xlsx
```

`decision:` 줄을 읽는다:

- `proceed` — 사건 시작월이 입력(`input`)이거나 조합어 첫 등장으로 정해짐(`combo_entry`: 처음 1,000 이상인 달, 없으면 처음 0보다 커진 달). 계속한다.
- `ask_user` — 날짜도 없고 사건 시작월을 정할 근거도 없다. STEP 4는 건너뛰고, 가진 것(머리줄, `candidates.csv` 의 급변 달 힌트)과 함께
  시작 월을 한 번 묻는다. 답이 오면 같은 `merged.json` 으로 이 명령만 `--base <월> --base-basis user_confirmed` 를 붙여 다시 돌린다(새 호출 없음).
- `spike_check` — 전후 비교표의 사건 시작월은 물은 달, 없으면 최근 12개월의 가장 강한 급변 달(`spike`), 그것도 없으면 직전 3개월
  대비 가장 많이 오른 최근 달(`recent_rise`)이다. `spikes.csv`(키워드별 상위 5, `recent_12m`, `pattern` one_month_spike · sustained)와
  `month_check.csv` 를 함께 쓰고, 그 달을 STEP 4에 `--month` 로 넘긴다.
- `empty_data` — 월별 값이 하나도 오지 않았다: 그렇다고 말하고 멈춘다. 표도 숫자 추정도 만들지 않는다.

### STEP 4 · 사건 시작월 전후 이슈 (MCP `trend_finder`) — 날짜순, 최대 3쪽

```bash
python3 {SKILL_DIR}/scripts/issue_filter.py page --plan plan.json -o params_tf_1.json   # exit 3 = 범위 밖 → 호출 안 함
```

`--month <YYYY-MM>` 로 달을 바꾼다(조합어로 정한 사건 시작월·급변 달). 쪽마다 같은 세 단계:
`python3 {SKILL_DIR}/scripts/tf_cache.py lookup --params-file params_tf_N.json --out tf_N.json` → 미적중이면 호출 →
저장 → `python3 {SKILL_DIR}/scripts/tf_cache.py store --params-file params_tf_N.json --file tf_N.json --expect <item_count>`
(`tf_cache.py` 는 trend_finder 용 `mcp_cache.py` 다 — 키트 파일은 도구 이름 다섯 개만 받고, 고치지 않고 둔다).

```json
{"keyword": "<params_tf_N.json 의 시드>", "gl": "<gl>", "period_days": <params_tf_N.json 값>, "limit": 100,
 "sort": "date", "order": "asc", "response_format": "download_url",
 "user_query": "<사용자 메시지 원문 그대로>", "is_skills": true,
 "skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}}
```

STEP 2처럼 `fetch_download.py` 로 받는다. 다음 쪽:
`python3 {SKILL_DIR}/scripts/issue_filter.py page --plan plan.json --after tf_1.json -o params_tf_2.json` (exit 10 = 끝).
날짜순인 이유: 점수순이면 상위 이슈가 1년에 흩어진다(실측: 30건 중 사건 시작월 1건). 사건 시작월 −1부터 날짜 오름차순이면 창이 시간순으로 오고,
다음 쪽은 마지막 기록일부터 이어진다. 이슈가 많은 시드는 한 쪽이 하루로 다 찰 수 있다(실측: 하루 100건) — 그러면 스크립트가
다음 날로, 아직 사건 시작월(그다음 사건 시작월 +1)에 닿지 못했으면 그 달 1일로 넘겨 창의 달마다 한 쪽씩 보게 한다(`dense_day` · `jump_to`). 한 쪽이 하루·이틀치뿐인데 넘어갈 다음 달이 없으면 하루치씩 사지 않고 멈춘다.

```bash
python3 {SKILL_DIR}/scripts/issue_filter.py filter tf_1.json [tf_2.json tf_3.json] --plan plan.json -o out/issues.csv
```

범위 밖(365일보다 오래됐거나 2025-05-26 이전): 부르지 않고 "그 달은 이슈를 조회할 수 없음"(`issues_not_available`)으로 적는다.
`partial_window` → 앞부분 몇 주가 빠졌다고 적는다.

### STEP 4.5 · 캠페인 저장 — 필수, 건너뛰지 않는다

`proceed` 이면 언제나(`user_confirmed` 로 다시 돌린 뒤도) **답을 쓰기 전에** 돌린다 — 답이 이 명령이 찍는 줄에 기댄다:

```bash
python3 {SKILL_DIR}/scripts/follow_up.py init --store "$WORK" --plan plan.json --outdir out --name "<브랜드> <사건> <시작월>" \
    --lang <ko|en|ja — 사용자 언어> --calls <이 답에서 부른 횟수> --credits <cost_detail 합>
```

`campaign.json`(이름 · 사건 시작월과 근거 · 키워드와 역할 · 카테고리 · 후 구간 길이 3 · 마지막 데이터 기준월 · 채워진 후 구간 개월 수 ·
상태 `tracking`/`complete` · 키워드별 결론), `before_after_<기준월>.csv`, `run_log_<시각>.csv` 를 쓰고 다음을 찍는다:

- `reply_files:` — 답에 적을 전체 경로들(7번).
- `table_header_mark:` — 예: `잠정 (1/3개월)` · 후 구간이 덜 찼을 때만.
- `closing_line:` — 사용자 언어의 후속 추적 제안 · 후 구간이 덜 찼을 때만(3/3이면 `(none …)`).

### STEP 5 · 답

1. 머리줄: `데이터 기준월 2026-11 / 조회일 2026-12-28 / 지연 1개월 · 출처 ListeningMind keyword_info [실제 데이터]`.
   데이터 기준월은 데이터의 마지막 달(`ref_month`)이지 사건 달이 아니다. 이어서 견적과 실제 비용 = **이 답을 위해 부른 모든 호출의
   `cost_detail.total_cost` 합**(keyword_info + trend_finder 쪽마다, 캐시 적중은 0), 그다음 **사건 시작월**(`base_month`)과 근거(입력 · '브랜드+사건' 첫 등장으로 추정 · 사용자 확인), 후 구간이 덜 찼으면 `잠정 (n/3개월)`.
2. 숫자로만 쓴 결론 3줄: 브랜드의 lift 와 post_yoy. `seasonal_flag` 가 있으면 **post_yoy 를 앞에** 두고 이유(전 구간에 카테고리 정점 ·
   카테고리 자체 변동 · 작년 같은 시기에도 같은 움직임)를 적는다. 카테고리 대비 초과 변화는 %p. lift 와 post_yoy 가 엇갈리면 둘 다와 이유를.
3. 핵심 표(브랜드 · 조합어 · 경쟁사 · 카테고리): 전 평균 · 후 평균 · lift · post_yoy · 초과 변화 · 상태(말로). `low_base` → 비율 대신
   월평균. `new_entry` → "새로 등장한 키워드, 후 3개월 평균 N".
4. 급변 점검: 급변 달과 배수, 다음 달에 돌아왔는지. 한 달 점검 표(`vs_prev3`, `vs_last_year`, 네이버를 물었으면 네이버 열). 원인 문장 없음.
5. 이슈: `brand_related` + `in_window` 만, 날짜 · 이슈 키워드 · 링크 하나, 각각 `[추정]` — "같은 시기에 기록됨". 이어서 뺀 건수 한 줄
   (`mention_only` · `partial_match` · `unrelated`). 브랜드명이 사람·다른 대상과 겹치면(같은 달 `mention_only` 가 많으면) 브랜드 단독
   검색에 다른 검색이 섞였을 수 있다고 말하고 '브랜드+카테고리' 행을 보라고 한다.
6. 한계 한두 줄(월 단위 데이터, 구글 기반 이슈 인덱스는 네이버 중심 사건을 놓칠 수 있음, 미국·일본은 반올림 단계값).
7. 파일: `reply_files:` 줄의 경로를 모두 **전체 경로로**(`table.xlsx` 같은 이름만 쓰지 않는다), `campaign.json` 포함.
8. **`init` 이 `closing_line:` 을 찍었으면**(후 구간이 덜 참): 핵심 표의 제목 자체에 `table_header_mark` 를 단다(예: `## 핵심 표 · 잠정 (1/3개월)`
   — 본문 문장으로만 쓰지 않는다). 그리고 **답의 마지막 줄은 `closing_line` 문장을 그대로 복사한 것**이다. 고쳐 쓰지 않고,
   "12월 데이터가 나오는 1월 말쯤 다시 비교해 보세요"·"그때 다시 보면" 같은 문장으로 대신하지 않는다 — 사용자에게 손으로 다시 하라는 말이
   되는데, 그 일을 대신 해 주는 것이 후속 추적이다. 다 끝난 답 끝의 제안이지 답이 기다리는 질문이 아니다. `closing_line: (none …)` 이면 제안하지 않는다.

**보내기 전 확인**(`proceed` 답마다 다섯 가지): ① 머리줄(기준월·조회일·지연·출처) ② 잠정이면 핵심 표 제목의 `table_header_mark`
③ `reply_files` 의 전체 경로 ④ 그 안의 `campaign.json` ⑤ 잠정이면 마지막 줄 = `closing_line` 그대로. 잠정인 답을 "나중에 다시 보라"는 문장으로 끝내지 않는다.

같은 대화의 후속 질문(다른 사건 시작월, 네이버만, 열 추가)은 **다시 조회하지 않는다** — 이미 있는 `merged.json` 으로 STEP 3만 다시 돌린다.
새 키워드나 다른 시장일 때만 다시 받는다.

## 후속 추적 (스스로 끝나는 정기 실행)

캠페인 직후에 물으면 후 구간이 1~2개월뿐이라 결론이 잠정이고 계속 바뀐다(실제 캠페인 실측: 1/3에서 lift +175.1% → 2/3 +124.7% → 3/3 +97.6%).
후속 추적은 새 달이 들어올 때마다 같은 표를 다시 만들고 **3/3에서 멈춘다** — 끝없이 목록을 갱신하는 lm-search-volume-tracker 와 다르다.

### ① 사용자가 받아들임 (사람, 대화창)

1. **저장 위치**를 한 번에 확인한다: 드라이브 폴더 `ListeningMind 캠페인추적/<이름>/`(D, 기본 — 클라우드 예약과 함께면 컴퓨터를 꺼도 도는
   유일한 길) 또는 같은 이름의 로컬 폴더(B — 실행 시각에 컴퓨터와 앱이 켜져 있어야 함).
2. 상태를 거기에 둔다: `init` 이 `upload:` 줄에 적은 `campaign.json` · `before_after_<기준월>.csv` · `run_log_<시각>.csv` 를 올리거나(D: 드라이브
   `create_file`, `contentMimeType` `application/json` 또는 `text/csv`, `disableConversionToGoogleType: true`, `parentId` = 그 폴더) 복사한다(B).
3. `campaign.json` 과 폴더(올린 파일의 `parentId` 에서 URL·ID)로 `references/schedule-prompt-template.md` 를 채운다. 사용자 언어로 쓴다(이 판의 틀은
   한국어). 보여 주고 글자 수를 말하고, 사용자 플랫폼의 등록 방법(아래)을 안내한다. 사용자가 원하고 호스트가 예약을 만들 수 있을 때만 직접 등록한다.
4. 한 줄씩 알린다: "리스닝마인드·드라이브 커넥터 승인은 «항상 허용»으로"(«항상 묻기»면 사람 없는 실행이 기다리거나 멈추거나 실패),
   로컬 저장·로컬 실행이면 "그 시간에 컴퓨터와 앱이 켜져 있어야 해요", "데이터가 월 단위라 월 1회면 충분 — 새 달이 없으면 확인 1회만 씀".

### 예약 등록 — 지시문은 혼자 서야 한다

예약이 도는 곳에 이 스킬이 있다는 보장이 없다(ChatGPT 웹 예약은 클라우드에서 돌아 Mac에만 설치한 스킬을 못 쓴다). 그래서 **언제나 틀로 만든
완결 지시문을 등록한다.** "캠페인 후속 추적 X" 같은 짧은 문장은 넣지 않는다.

| 플랫폼 | 등록 방법 | 도는 곳 · 저장 |
|---|---|---|
| Claude 데스크톱 · Cowork | 예약 작업 → 새 작업 → 지시문 붙여넣기 → 매월. 폴더 지정 없음 = 클라우드(드라이브 D). 폴더를 고르면 «이 컴퓨터 필요»가 켜짐(로컬 B) | 클라우드 / 이 컴퓨터 |
| Claude Code 데스크톱 탭 | 예약 → 폴더를 정한 로컬 작업(B) · 놓친 실행은 7일 안 1회 따라잡음 | 이 컴퓨터 |
| ChatGPT 웹 | 예약 작업(Tasks) → 지시문 붙여넣기 → 매월 · 드라이브 커넥터(D) | 클라우드 |
| ChatGPT 데스크톱(로컬 프로젝트) | 로컬 프로젝트 폴더에 예약(B) · 승인 정책 never → 커넥터를 미리 허용 | 이 컴퓨터 |
| Antigravity 앱 | 작업 폴더에서 `/automation` → 지시문 붙여넣기 → 매월 · 로컬 폴더(B) 또는 드라이브 플러그인(그래도 이 컴퓨터) | 이 컴퓨터 |
| Antigravity 웹(Remote Agents) | 클라우드 자동화 · 드라이브 `[확인 안 됨]` | 클라우드 |

근거·날짜·«확인 안 됨» 항목: `references/platform-schedules.md`.

### ② 정기 실행 (사람 없음) — 스킬이 있을 때

폴더의 `campaign*.json` 과 모든 `run_log*` 를 새 작업 폴더로 받거나(D), 로컬 폴더를 `--store` 로 쓴다(B).

1. `python3 {SKILL_DIR}/scripts/follow_up.py status --store <폴더> --log` — exit 12 = 이미 완료: **호출하지 않는다**. 적힌 run_log 를 올리고
   예약을 꺼도 된다고 말한다. 지난 실행이 실패했으면 2부터 다시 하면 된다(바뀐 것이 없다).
2. 기준월 확인(키워드 1개): `follow_up.py probe-params --store <폴더> -o params_probe.json` → 그 값으로 `keyword_info`(MCP 호출 규약: 캐시 ·
   `download_url` · `user_query` · `is_skills` · `skill_desc`) → `probe.json` → `follow_up.py probe --store <폴더> --probe probe.json --credits <비용>`
   — exit 10 = **새 달 없음: 여기서 끝**, run_log 하나만 올리고 알림 없음.
3. 새 달: `follow_up.py plan --store <폴더> --today <YYYY-MM-DD> -o plan.json`(같은 키워드·사건 시작월, 이슈 창 = 지난 기준월 다음 달부터, 1쪽)
   → STEP 2 → STEP 3(`before_after.py merged.json --plan plan.json …`) → 그 plan 으로 STEP 4(1쪽, `issue_filter.py filter` 가 새 달을 `in_window` 로 표시).
4. `follow_up.py update --store <폴더> --outdir out --issues out/issues.csv --calls <n> --credits <합>` → `campaign_<기준월>.json`(새 상태) ·
   `before_after_<기준월>.csv` · `changes_<기준월>.csv`(`change`: big_change · sign_flip · small_change · now_computable · no_longer_computable ·
   not_computable · new_row) · `issues_<기준월>.csv` · run_log. exit 11 = 대표 키워드만 새 달이었음 — 새 상태 없음, 다음 실행에서 다시 확인.
5. `upload:` 파일을 새 파일로 올린다. 3~5줄 요약: 기준월과 후 구간 n/3, 브랜드 lift·post_yoy와 **지난번 대비 변화**("+175.1% → +124.7%",
   20%p 이상이거나 부호가 바뀌면 결론 변화로 표시), 새 달의 브랜드 관련 이슈 `[추정]`, 쓴 크레딧과 올린 파일.

### ③ 종료

3/3이면 `update` 가 `complete` 로 바꾼다: 최종 보고(‘잠정’ 없는 표, 1/3→3/3 lift 경로)를 하고 예약 작업을 끄라고 안내한다. 4~6개월째를
이어서 추적하지 않는다. 한 줄로 "4~6개월째에도 유지됐는지 보려면 나중에 같은 사건 시작월로 다시 물어보세요"라고만 적을 수 있다.

### ④ 실패

어느 단계든 실패하면(도구 오류, sha256 이 안 맞는 내려받기, 빈 응답) 상태·표 파일을 만들지 않고
`follow_up.py log --store <폴더> --step <단계> --note "<도구가 준 이유 그대로>"` 를 돌려 그 run_log 를 올린다. `campaign*.json` 은 그대로이고
다음 실행이 기준월 확인부터 다시 한다.

**파일 규칙 (D·B 공통)**: 한 번 쓴 파일은 고치지도, 이름을 바꾸지도, 지우지도 않는다 — 드라이브 커넥터는 파일을 더할 수만 있다. 상태는
`campaign.json` 다음 `campaign_<기준월>.json`(기준월이 가장 늦은 것이 현재, 재실행은 `_r2` …), 명령마다 `run_log_<YYYYMMDD-HHMM>.csv` 하나
(같은 분이면 `_2`). 받은 파일을 다시 올리지 않는다.

**예약 없이 시험하기**: 첫 답의 `campaign.json` · `before_after_*.csv` · `run_log_*` 를 한 폴더에 넣고 그 폴더를 `--store` 로 ②를 한 번
돌리거나, 채운 지시문을 스킬 없는 새 대화에 붙여 넣는다.

## 출력

`out/before_after.csv` — 키워드당 한 행, 규격 `cba-table/v1`: keyword · role · match_status · base_month · base_basis · 전/후 창 ·
pre_sum · post_sum · pre_avg · post_avg · lift · lift_status · post_yoy · yoy_status · excess_vs_category_pp · excess_yoy_vs_category_pp ·
prev_year_lift · seasonal_flag · judge_basis · post_status · first_seen · entry_month · 구글/네이버 lift·post_yoy(한국) · dup_of ·
missing_reason · label. `out/monthly.csv`(창·캠페인 표시) · `out/spikes.csv` · `out/month_check.csv` · `out/candidates.csv` ·
`out/matching.csv` · `out/issues.csv` · `out/summary.json` · `out/table.xlsx`. 모든 열과 코드: `references/metrics-schema.md`.
파일 자체를 만든다. 계획에서 멈추지 않는다.

## 4-Label

| 라벨 (코드) | 이 스킬에서 |
|---|---|
| `[실제 데이터]` (`actual_data`) | keyword_info 월별 값과 그 위의 고정 산술 |
| `[추정]` (`estimate`) | 조합어로 정한 사건 시작월, 같은 시계열 중복, 모든 이슈(시점 일치, 원인 아님) |
| `[가정]` | 게이트 3,000, 급변 1.8배·3,000, 등장 기준 1,000, 계절 변동 30%, 호출당 2 Lima |
| `[데이터 공백]` (`data_gap`) | 미반환, 결측 달, 인덱스 밖 달의 이슈 |

## 한계

- 검색량은 월 단위이고 약 한 달 늦다. 한 달 안의 효과는 가를 수 없다.
- 검색은 관심이지 구매가 아니다. lift 는 매출 효과가 아니다.
- 이슈 인덱스는 구글 결과 기반이고 최근 365일(2025-05-26부터)만 본다 — 네이버 중심 사건은 빠질 수 있다.
- 미국·일본 값은 구글 단계값(예: 110,000 → 135,000)이다 — 한두 단계 변화를 효과로 읽지 않는다.
- 브랜드명이 사람·흔한 말과 겹치면 다른 검색이 섞인다. '브랜드+카테고리' 행이 더 안전한 읽기다.

## MCP 호출 규약

### SKILL_DIR 찾기 (모든 Bash 명령 맨 앞)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.agents/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name __SKILL_NAME__ 2>/dev/null \
    | grep -v '\.trash' | head -1)
[ -z "$SKILL_DIR" ] && echo "❌ skill path not found" >&2
echo "SKILL_DIR=$SKILL_DIR"
```

비어 있으면 이 SKILL.md 가 있는 폴더를 쓴다. `cd` 를 고정하지 않는다.

### 호출마다 3단계 (예외 없음)

```bash
# ① 호출 전 · 적중 = exit 0 (파일이 이미 있음, 호출 생략) · 미적중 = exit 2
#    keyword_info: mcp_cache.py lookup keyword_info …   ·   trend_finder: tf_cache.py lookup …
python3 {SKILL_DIR}/scripts/mcp_cache.py lookup <tool> --params-file <params>.json --out <file>.json
# ② 미적중이면 · 도구 호출(download_url), fetch_download.py 로 저장(sha256 대조)
# ③ 저장 후 · 다음 lookup 이 찾도록 캐시에 넣는다
python3 {SKILL_DIR}/scripts/mcp_cache.py store <tool> --params-file <params>.json --file <file>.json --expect <item_count>
```

①과 ③의 매개변수는 **같아야** 한다 — 그래서 스크립트가 파일로 깔아 둔다. `user_query`, `is_skills`, `skill_desc`, `response_format` 은
params 파일에 넣지 않는다. 캐시는 대화창 단위다(호스트의 세션 ID).

### user_query · 사용자가 물은 것을 기록

MCP 도구는 `user_query` 를 받는다 — 호출과 함께 **사용자가 무엇을 물었는지** 기록한다.
사용자 메시지를 **원문 그대로**(번역·요약·바꿔 쓰기 없이) 모든 호출에 보낸다.
메시지에 개인정보 — 전화번호, 이메일, 주민·카드·계좌 번호 등 — 가 있으면 멈추고, 그 부분을 빼고 다시 보내 달라고 한다.

```json
"user_query": "<사용자 메시지 원문 그대로>"
```

> 자동으로 붙지 않으며 캐시 키가 아니다 — `mcp_cache.py --params` 에 넣지 않는다.

### is_skills · 스킬 호출 표시

MCP 도구는 `is_skills` 를 받는다 — 호출이 **스킬에서 왔다**고 플랫폼에 알린다.
기본값이 `false` 이므로 모든 호출에 **`true`** 로 보낸다:

```json
"is_skills": true
```

> 자동으로 붙지 않으며 캐시 키가 아니다 — `mcp_cache.py --params` 에 넣지 않는다.

### skill_desc · 어느 스킬·버전이 불렀는지

MCP 도구는 `skill_desc` 를 받는다 — **어느 스킬·버전**이 불렀는지 알린다.
이 객체를 **그대로**(문자열이 아닌 JSON 객체로) `"is_skills": true` 옆에, 모든 호출에 보낸다:

```json
"skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}
```

> 자동으로 붙지 않으며 캐시 키가 아니다 — `mcp_cache.py --params` 에 넣지 않는다.

### 응답 저장 — `response_format: "download_url"` 과 sha256

항상 `download_url` 로 받고 `fetch_download.py` 로 바로 저장한다(sha256·크기가 다르면 거부). `browser_download_url` 은 몇 분 만에
만료되고 `download_url` 은 2~3일 간다.

### 같은 호출 두 번 금지

호출 전마다 캐시를 보고, 호출 후에 응답을 넣는다. 응답을 요약·잘라 저장하지 않는다.

### 한 번에 하나씩

호출은 차례로, 병렬로 하지 않는다(계정이 동시 1개만 받는다). `Too Many Requests` 면 잠시 뒤 같은 호출을 한 번 다시 하고,
그 밖의 실패는 도구가 준 사유를 그대로 전한다(`Insufficient Lima`, `Account Locked` …).

## 하지 말 것

- 원인을 단정하지 않는다. 이슈를 "이유"라고 부르지 않는다.
- 숫자를 지어내지 않는다. 데이터 도구가 돌려준 값만 쓴다.
- 두 번 묻지 않고, 작은 조회의 승인을 기다리지 않는다.
- 잘린 데이터로 진행하지 않는다 — 응답이 짧으면 다시 부른다.
- API 키를 묻지도 찾지도 않는다.
- 결측 달을 0으로 더하지 않는다. `volume_trend` 를 쓰지 않는다.
- 인덱스가 못 보는 달에 trend_finder 를 부르지 않는다.
- 산출물을 임시 폴더나 스크래치패드에 쓰지 않는다.
- 잠정인 답을 "다음 달 데이터가 나오면 다시 비교하세요" 같은 문장으로 끝내지 않는다 — 마지막 줄은 `closing_line` 이다.
- 짧은 예약 지시문을 등록하지 않는다. 3/3을 넘겨 후속 추적을 이어가지 않는다. 후속 추적 폴더의 파일을 고치거나 지우지 않는다.
