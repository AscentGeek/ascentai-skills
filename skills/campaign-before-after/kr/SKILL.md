---
name: lm-campaign-before-after
description: >-
  캠페인·모델 기용·협업·광고·신제품·재출시 전후의 검색량을 ListeningMind MCP keyword_info로 비교하고, 같은 시기에
  기록된 이슈를 trend_finder로 붙인다(원인은 단정하지 않음). 날짜가 없으면 웹 검색으로 찾고, 못 찾으면 한 번 묻는다.
  사건 시작월은 후 구간에 넣지 않고 따로 적으며, 계절이 섞이는 구간은 예년 같은 구간과 견준다. "캠페인 전후 비교",
  "모델 기용 전후 검색량", "콜라보 효과 있었어", "8월에 왜 급등했어", "출시 전후 검색 반응", "campaign before and after",
  「キャンペーン前後比較」 같은 요청에 쓴다. 쓰지 않는 곳: 검색량이 왜 줄었는지(lm-search-demand-report), 사건 없는 이슈
  탐색(lm-trend-issue-report), 단순 검색량 표·목록 정기 갱신(lm-search-volume-tracker), 일·주 단위 효과.
allowed-tools: Bash, Read, Write, WebSearch, WebFetch, keyword_info, trend_finder
metadata:
  author: AscentKorea
  category: analysis
  tags: 캠페인, 전후 비교, 검색 반응, 검색량, 급변, 이슈 시점, 계절
---

# lm-campaign-before-after — 캠페인 전후 검색 반응

고객이 사건 — 모델·앰버서더, 협업, 광고, 신제품, 재출시 — 과 (있으면) 날짜를 말하면, 브랜드·'브랜드+사건' 조합어·제품·경쟁사·
카테고리의 **전후 검색 반응** 표 한 장, 전후 구간을 표시한 월별 표, 같은 시기에 기록된 이슈를 **원인이 아니라 시점이 맞는 후보**로 돌려준다.

| 모드 | 언제 | 돌려주는 것 |
|---|---|---|
| 날짜 있음 | "7월 24일부터 광고", "5월에 모델 기용" | 전후 표: 전 3개월 vs 후 3개월(사건 시작월은 1일 시작이 아니면 따로), 1년 전 같은 달, 예년 같은 구간, 카테고리 대비 + 사건 시작월 전후 이슈 |
| 날짜 없음 | "모델 기용 전후로" | 호스트가 웹 검색을 할 수 있으면 **웹에서 날짜를 찾는다**(기사·공식 페이지). 못 찾으면 호출 전에 **한 번 묻는다**. 답할 사람이 없을 때(예약·일괄 실행)만 데이터로 달을 추정하고 «추정 월»로 표시한다 |
| 급변 점검 | "8월에 왜 뛰었어?", "최근 급증했는데" | 급변 달(값 ÷ 직전 12개월 중앙값) + 한 달 점검 표 + 급변 달 전후 이슈 |
| 시기상조 | 사건 다음 달이 아직 데이터에 없음("배너 2주 지났는데") | 바로 한 번에: 이 데이터로는 아직 판단할 수 없음(월 단위·약 1개월 지연)과 언제부터 볼 수 있는지. 호출 없음 |

**여기서 하지 않는 것**: 검색량이 **줄어든** 원인(lm-search-demand-report), 사건 없이 "요즘 무슨 이슈 있어"(lm-trend-issue-report),
단순 검색량 표·키워드 목록 정기 갱신(lm-search-volume-tracker), 키워드 확장, 매출·광고비 효과, **일·주 단위 효과와 SNS 언급량**
(이 데이터는 월별 검색량이다), 예약 후속 추적. 감소한 달의 한 달 점검은 **표로만** 주고 원인 문장은 쓰지 않는다.

이 스킬 어디서나 지키는 규칙:

- **원인을 단정하지 않는다.** 이슈는 "같은 시기에 기록됨" `[추정]`이다. 사용자가 말한 모델·광고·방송은 "사용자 제공 정보"이지
  데이터로 확인한 것이 아니다. 표는 전후 **검색 반응**이다 — 캠페인 '효과'라고 부르지 않는다.
- **숫자를 지어내지 않는다.** `keyword_info` 가 돌려준 값과 스크립트가 그 값으로 계산한 값만 쓴다.
- **물어볼 사람이 있으면 데이터로 사건 날짜를 정하지 않는다.** 웹에서 찾거나 묻는다. 오르는 곡선에서 읽은 달은 곡선이지
  사건이 아니다(실측: 브랜드 상승으로 2026-01로 잡은 재출시가 실제로는 2026-04-17).
- **되묻기는 최대 한 번, 진행할 수 없을 때만** — 호출 전에, 필요한 것을 한 질문에: 브랜드·제품이 없을 때('하이볼'·'말차라떼' 같은
  카테고리어뿐일 때), 그리고/또는 웹에서도 날짜를 못 찾았을 때. 첫 메시지에 브랜드(또는 제품)와 날짜가 있으면 아무것도 묻지 않는다.
- **작은 조회는 승인을 기다리지 않는다.** 견적을 답에 보이고 같은 턴에서 진행한다. 견적이 20 Lima를 넘을 때만 호출 전에 묻는다(기본 계획으로는 넘지 않는다).
- **답에 필요한 조회는 한다.** 조심하느라 조회를 건너뛰지 않는다: 미반환 제품은 한 번 다시 조회하고(STEP 3.5) 이슈 쪽도 받는다(STEP 4).
- **API 키는 없다.** 데이터는 ListeningMind MCP 커넥터로만 받는다. API 키를 묻지도 찾지도 않는다.
- **개인정보가 있으면 멈춘다.** 요청에 개인정보(전화번호·이메일·주민·카드·계좌 번호 등)가 있으면 MCP 호출 전에 멈추고, 그 부분을 빼고 다시 보내 달라고 한다.
- 첫 줄부터 사용자의 언어로 답한다 — 이 문서의 규칙 문장·단계 이름·스크립트 메시지(예: "decision: ask_user")를 사용자에게 보이지
  않는다. 스크립트 출력은 **영문 코드값**(`low_base`, `new_entry`, `seasonal`, `brand_related` …)이다 — 파일에는 그대로 두고
  답에서 옮긴다(코드 읽기표: `references/metrics-schema.md`). 스크립트가 찍는 `first_line` · `table_title` · `event_line` ·
  `estimated_line` · `multi_event_line` · `not_judgeable_line` · `confirm_line` 은 이미 사용자 언어(`--lang`)다 — 그대로 옮긴다.
- **멈출 때**(개인정보 · 브랜드 없음 · 거절 · 커넥터 없음 · 시기상조) 답은 사용자 언어 안내문 자체로 시작한다. 어떤 규칙 때문에
  멈춘다거나 "규칙에 따라" 같은 문장을 영어로도 한국어로도 쓰지 않는다.

## 사전 조건

- **ListeningMind MCP 커넥터가 연결되어 있어야 한다.** 숫자는 `keyword_info` · `trend_finder` 에서만 받는다. 숫자에 다른 출처를 쓰거나
  지어내지 않는다. API 키를 묻거나 환경변수·`.env` 에서 찾지 않는다.
- 웹 검색 도구는 **사건 날짜를 찾을 때만** 쓴다(STEP 0). 없으면 사용자에게 날짜를 묻는다.
- python3(표준 라이브러리만). pip 설치 불필요 — `scripts/xlsx_lite.py` 가 openpyxl 없이 xlsx를 쓴다.
- MCP 도구 호출이 "tool not found"로 실패하면 커넥터가 연결되지 않은 것 → 연결해 달라고 하고 멈춘다.

## 입력 (첫 메시지에서 읽는다)

| 입력 | 필수 | 비고 |
|---|---|---|
| 브랜드 또는 제품 | 예 | 캠페인은 브랜드의 것이다. 카테고리어만으로는 브랜드가 아니다: 카테고리어뿐인 전후 비교 → 호출 전에 한 번 묻고 멈춤. 급변 점검은 키워드만으로 돈다. 브랜드 다른 표기는 `--alias` |
| 사건 | 아니오 | 모델·앰버서더·협업 상대·광고·캠페인어 → `--event`("브랜드 사건"으로 조회). 제품 → `--product`; 사건이 *그 제품의 출시·재출시*면 `--launch` |
| 날짜 | 전후 비교는 예 | 알면 일까지(`--base 2026-10-24`). 사건 시작월은 1일에 시작했을 때만 후 구간에 든다. 없으면 웹 검색, 그다음 묻기(STEP 0) |
| 같은 사건의 다른 날짜 | 아니오 | 프리뷰·오픈·전시·팝업 → `--extra-event YYYY-MM-DD:라벨` («날짜가 여럿일 때» 참고) |
| 캠페인 종료 | 아니오 | 월별 표에 캠페인 달을 표시 |
| 경쟁사 | 아니오 | 같은 표 |
| 카테고리어 | 권장 | 초과 변화와 계절 판정의 기준. 없으면 뻔한 카테고리어 **하나**를 `--category-suggested` 로 직접 넣고 답에 그렇다고 적는다 — 묻지 않는다 |
| 시장·엔진 | 기본 kr · 합계 | kr · jp · us. "네이버 기준" → `_nv` 열(한국만) |

## 데이터 계약

`references/data-contract.md`(공용 ListeningMind 데이터 계약 v1.6의 keyword_info·trend_finder 부분, §8에 데이터 읽기 규칙의 캠페인 규칙)를 따른다.

| 함정 | 어디서 | 상태 |
|---|---|---|
| T1 기준월·지연 머리줄 | STEP 3 `summary.json` 머리줄 · `first_line` | 처리 |
| T3 volume_trend 쓰지 않기 · monthly_volume로 구간 계산 | STEP 3 | 처리 |
| T4 기저 게이트(3개월 합 < 3,000) | STEP 3 `low_base` | 처리 |
| T5 표기 변형 · 같은 시계열 중복 · 미반환 표기 | STEP 3 `spelling_match` · `dup_of` · STEP 3.5 `retry_match` | 처리 |
| T6 결측 달(`nv_code:1`, `total` 없음)은 0이 아니다 | STEP 3 `na` · `missing_reason` | 처리 |
| 사건 시작월이 반은 전, 반은 후 | STEP 1 · 3 `event_in_post` · `event_line` | 처리 |
| 전 구간이 성수기·비수기에 걸림 | STEP 3 `lift_vs_past_pp` · `own_past_years_shift` | 처리 |
| 이슈 인덱스: 최근 365일, 2025-05-26부터 | STEP 4 `out_of_range` → 호출 안 함 | 처리 |

## 커넥터와 크레딧

| 커넥터 | 쓰임 | 질문당 호출 |
|---|---|---|
| `keyword_info` (`ads_info`) | 계획의 키워드마다 48개월 월별 검색량 | 1(최대 1,000개) + 미반환 재조회 최대 1 |
| `trend_finder` | 사건 시작월 전후에 기록된 이슈, 날짜순 | 0(인덱스보다 오래된 달) · 1~3쪽 |

**견적(2026-12-28 실측)**: 모든 호출이 `cost_detail.total_cost` 2였다 — `keyword_info` 5개(`is_skills` 있음·없음), `trend_finder`
limit 30·100. 그래서 **Lima ≈ 2 × (1 + 재조회 0~1 + trend_finder 쪽 수)** = 2(오래된 달·미반환 없음) ~ 10. 어떤 계정은 `keyword_info` 를
키워드당 과금했다(5개 → 5) — `plan_queries.py` 가 그 상한도 찍는다. 응답마다 `cost_detail.total_cost` 를 읽고, 견적과 다르면 답에 적는다.
날짜를 찾는 웹 검색에는 Lima가 들지 않는다.

## 들어 있는 파일

| 파일 | 하는 일 | 쓰는 곳 |
|---|---|---|
| `scripts/workdir.py` | 사용자가 내려받을 수 있는 새 작업 폴더를 찍는다 | 시작 |
| `scripts/plan_queries.py` | 역할이 붙은 조회 목록, 사건 시작월과 후 구간 시작, `not_judgeable` 멈춤, keyword_info 캐시 키 `params_kw.json`, 이슈 창, 견적 | STEP 1 |
| `scripts/mcp_cache.py` | 대화창 단위 응답 캐시(호출 전 lookup, 호출 후 store) — 키트 파일 그대로 | STEP 2 |
| `scripts/tf_cache.py` | trend_finder 쪽의 같은 캐시(`mcp_cache.py` 를 그대로 씀 · 키트 파일은 도구 다섯 개만 받음) | STEP 4 |
| `scripts/fetch_download.py` | `download_url` 파일을 받아 sha256·크기 대조 | STEP 2 · 3.5 · 4 |
| `scripts/merge_responses.py` | 다운로드(배열)와 meta(비용)를 `merged.json` 하나로 — 재조회 부분은 마지막 | STEP 2 · 3.5 |
| `scripts/before_after.py` | 매칭 · 전후 · 예년 같은 구간 · 계절 플래그 · 후보 달 · 급변 · 한 달 점검 · 고객용 표 · 답 문장 · xlsx | STEP 3 |
| `scripts/retry_variants.py` | 미반환 키워드만: 같은 대상의 다른 표기 → 재조회 한 묶음 `params_r1.json` | STEP 3.5 |
| `scripts/issue_filter.py` | trend_finder 쪽 매개변수(날짜순, 사건 시작월−1부터)와 관련성 필터 | STEP 4 |
| `scripts/xlsx_report.py` | 사용자 언어의 고객용 엑셀 `table.xlsx`: 요약 시트가 처음, 읽히는 시트들, 추이 차트 · 한 엔진 급변 점검 | STEP 3 · 5 |
| `scripts/series_dedup.py` · `xlsx_lite.py` | 공용 사본 — 정규형, 같은 시계열 중복, xlsx(이 스킬 사본은 열 너비·꺾은선 차트를 더함) | STEP 3 |
| `references/metrics-schema.md` | 출력 열과 코드값 전부(한국어·일본어 읽기) | 답 |
| `references/metrics.json` | 숫자마다 출처와 계산식 | 열 읽기 |
| `references/data-contract.md` | keyword_info·trend_finder 동작, 함정, 라벨, 한계, 캠페인 읽기 규칙 | 모든 단계 |

**작업 폴더**: 모든 명령은 `{SKILL_DIR}/scripts/` 를 가리키고, 입력·출력은 질문마다 새로 만드는 `cba_work/<YYYYMMDD-HHMM>/` 에 둔다 —
사용자가 내려받을 수 있는 폴더 아래: **`$WORKDIR` 이 있으면 거기, 없으면 클라우드 호스트의 outputs 폴더(claude.ai), 그것도 없으면
현재 작업 폴더**. **시스템 임시 폴더나 세션 스크래치패드는 쓰지 않는다**: 사용자가 `table.xlsx` 와 CSV를 가져가야 하는데 그 폴더들은
지워진다. 마지막 답에 모든 파일을 **전체 경로**로 적는다.

```bash
WORK="$(python3 {SKILL_DIR}/scripts/workdir.py)" && cd "$WORK" && pwd
```

## 실행

### STEP 0 · 요청 읽기

1. 개인정보 → 멈춤(규칙 참고). 숫자를 지어내라거나 API 키를 쓰라는 요청 → 거절하고 실제 조회를 제안, 호출 없음.
2. 일·주 단위나 SNS 언급량을 묻는 요청("일자별·주차별", "언급량", "첫 2주"): **첫 문장**에서 이 데이터는 월별 검색량이고 약 1개월
   늦게 들어오며 일·주 단위 값과 SNS 언급량은 없다고 말한다. 그다음 월 단위로 줄 수 있는 것(전후 달, 작년 같은 달)을 주거나,
   그것도 이르면 멈춘다(5번).
3. 모드 고르기: 사건 날짜·달이 있으면 날짜 있음, 사건만 있고 날짜가 없으면 날짜 없음, "왜 뛰었어", "최근 급증" → 급변 점검
   (달을 말했으면 `--month`).
4. **날짜 없음(전후 비교)** — 이 순서로, 물어볼 사람이 있으면 데이터로 정하지 않는다:
   1. 호스트에 웹 검색 도구가 있으면 사건 날짜를 찾는다(예: `<브랜드> <모델> 광고 공개`, `<브랜드> <제품> 출시일`, `<브랜드> <제품> 発売日`).
      날짜가 적힌 페이지(기사, 브랜드 공식 페이지·보도자료)에 나온 날을 쓴다. `--base YYYY-MM-DD --base-basis web_found --base-source <url>`
      로 돌리고, 날짜를 어디서 찾았는지 답에 적는다. 페이지마다 날짜가 다르면 가장 이른 공개일(«날짜가 여럿일 때»).
   2. 못 찾았거나 웹 검색이 없으면 **호출 전에 한 번 묻는다** — "캠페인은 언제 시작했나요(알면 날짜까지)?" — 브랜드도 없으면 같은
      질문에 함께. 멈추고 기다린다.
   3. 답할 사람이 없을 때만 — 요청이 묻지 말라고 했거나 예약·일괄 실행일 때 — `--base` 없이 `--non-interactive` 로 돌린다:
      `before_after.py` 가 데이터로 달을 추정하고(조합어 첫 등장, 없으면 가장 강한 급변 달) 표 제목에 «추정 월»이 붙는다(`table_title`).
      추정이라고 말하고 `estimated_line` 을 주며, 실제 날짜처럼 쓰지 않는다.
5. **시기상조**: 사건 시작 다음 달이 아직 데이터에 없다(오늘 달 − 1이 마지막 달 · "2주 전" → 오늘 − 14일). `plan_queries.py` 가
   `decision: not_judgeable` 을 찍고 exit 5로 끝난다 — 사용자 언어로 바로 답한다: 이 데이터로는 아직 판단할 수 없다(월 단위·약 1개월
   지연 · 데이터는 X월까지 · 첫 후 달 Y는 Z월 이후에 볼 수 있다). 호출하지 않는다.
6. 전후 비교인데 브랜드·제품이 없으면 → 호출 전에 한 번 묻고 멈춘다 — 카테고리어('하이볼', '말차라떼', '온라인쇼핑')뿐일 때도:
   "어느 브랜드(또는 제품)의 캠페인인가요?"(날짜도 못 찾았으면 "언제 시작했나요?"를 덧붙임). 카테고리어를 브랜드처럼 돌리지 않고,
   브랜드를 직접 고르지 않는다. 급변 점검("말차 왜 뛰었어?")은 키워드만으로 돈다.
   답은 그 질문 하나뿐이고, 첫 단어부터 사용자 언어다 — 이 규칙·모드·할 일을 설명하는 문장도, 다른 언어도 없다. 판단을 첫 줄에 쓰지 않는다.
   틀린 답: `Before/after with only a category word ("하이볼") → ask once and stop.` + 질문.
   맞는 답(한국어 사용자): `어느 브랜드(또는 제품)의 하이볼 캠페인인가요?` — 이것뿐.

### 날짜가 여럿일 때 (한 사건)

한 캠페인의 프리뷰·오픈·전시·팝업처럼 날짜가 여럿이면(예: 브랜드 매장의 프리뷰·오픈·전시가 몇 주씩 떨어짐):

- `--base` 는 **가장 이른 공개일**(발표·프리뷰·오픈 중 사람들이 처음 알 수 있었던 날)이다. 나머지는 `--extra-event YYYY-MM-DD:라벨`.
  `--base` 가 그중 하나보다 늦으면 스크립트가 거부한다.
- 나머지 날짜는 `monthly.csv` 의 `event_mark` 에 표시된다. 하나라도 후 구간에 들면 `multi_event_line` 을 쓴다: 후 구간에 그 날짜들이
  섞여 있어 **날짜 하나의 몫을 따로 나눌 수 없다**.
- 사용자가 묻지 않으면 날짜마다 표를 만들지 않는다. 물으면 같은 `merged.json` 으로 `--base <그 날짜>` 로 STEP 3만 다시 돌리고(새 호출 없음)
  구간이 겹친다고 말한다.

### STEP 1 · 계획과 견적

```bash
python3 {SKILL_DIR}/scripts/plan_queries.py --brand 하늘사이다 --event 모델 --category 사이다 --competitor 바다사이다 \
    --base 2026-08-17 --campaign-end 2026-09 --gl kr -o plan.json
python3 {SKILL_DIR}/scripts/plan_queries.py --brand 하늘사이다 --product 제로 --launch --category 사이다 \
    --base 2026-06-03 --base-basis web_found --base-source https://example.com/news -o plan.json      # 웹에서 찾은 날짜
python3 {SKILL_DIR}/scripts/plan_queries.py --brand 하늘사이다 --event 모델 --category 사이다 --non-interactive -o plan.json  # 물을 사람 없음
python3 {SKILL_DIR}/scripts/plan_queries.py --brand 달빛크림 --mode spike --month 2026-08 --category 수분크림 -o plan.json
```

구간을 찍는다(`pre … · event month … (reported on its own) · post from …`). exit 5 = `not_judgeable`(STEP 0의 5).
찍힌 `estimate:` 줄(호출 수·Lima)을 한 문장으로 보이고 **같은 턴에서 진행한다**.

### STEP 2 · 검색량 받기 (MCP `keyword_info`) — 1회

```bash
# ① 캐시 먼저 · exit 0 = 적중(part_kw.json 생성, 호출 생략) · exit 2 = 미적중
python3 {SKILL_DIR}/scripts/mcp_cache.py lookup keyword_info --params-file params_kw.json --out part_kw.json
```

② 미적중이면 `params_kw.json` 의 값 그대로에 프로토콜 필드를 붙여 부른다:

```json
{"keywords": ["<params_kw.json 그대로>"], "gl": "<gl>", "data_type": "ads_info",
 "response_format": "download_url",
 "user_query": "<사용자 메시지 원문 그대로>", "is_skills": true,
 "skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}}
```

- 내려받기: `python3 {SKILL_DIR}/scripts/fetch_download.py "<browser_download_url>" --sha256 <sha256> --size <size_bytes> -o part_kw.json`
  (`browser_download_url` 이 실패·만료면 `download_url`).
- 응답 본문에서 `meta_kw.json` = `{"cost_detail": {...}, "download": {"sha256", "size_bytes", "item_count"}, "request_at": "..."}` 를 쓴다
  (캐시 적중이면 `{"cost_detail": {"total_cost": 0, "note": "cache hit"}}`).
- ③ `python3 {SKILL_DIR}/scripts/mcp_cache.py store keyword_info --params-file params_kw.json --file part_kw.json --expect <item_count>`
- `python3 {SKILL_DIR}/scripts/merge_responses.py part_kw.json --request plan.json --meta meta_kw.json -o merged.json`
- 다운로드가 막혀 있으면 `"response_format": "json"` 으로 다시 부르고 응답 본문을 그대로 `part_kw.json` 에 저장한다.

### STEP 3 · 계산

```bash
python3 {SKILL_DIR}/scripts/before_after.py merged.json --plan plan.json --queried-at <오늘 YYYY-MM-DD> --outdir out --xlsx \
    --lang <ko|en|ja — 사용자 언어>
```

`decision:` 줄을 읽는다:

- `proceed` — 사건 시작월을 안다(`input` · `web_found` · `user_confirmed`, 또는 답할 사람이 없어 추정). 진행. `retry_needed` 가 찍혔으면
  STEP 3.5 먼저.
- `ask_user` — 물어볼 사람이 있는데 날짜 없이 스크립트까지 왔다(STEP 0의 4를 건너뜀): 데이터에서 달을 읽지 않는다. 시작 날짜를 한 번
  묻고(`candidates.csv` 의 달은 참고로 보여도 됨), 답이 오면 같은 `merged.json` 으로 `--base <날짜> --base-basis user_confirmed` 를 붙여
  이 명령만 다시 돌린다(새 호출 없음).
- `need_date` — 답할 사람도 없고 데이터로도 정할 수 없다: 월별 표를 주고 시작 날짜가 필요하다고 말한다.
- `not_judgeable` — 후 구간에 아직 데이터 달이 없다: `first_line` 과 `not_judgeable_line` 으로 답한다. 표는 없다.
- `spike_check` — 전후 표의 중심은 물은 달, 없으면 최근 12개월 중 가장 강한 급변 달(`spike`), 그것도 없으면 직전 3개월 대비 가장 많이
  오른 최근 달(`recent_rise`). 물은 달 자체가 대상이라 후 구간에 넣는다. `spikes.csv`(키워드마다 상위 5, `recent_12m`, `pattern`
  one_month_spike · sustained)와 `month_check.csv` 를 함께 쓴다. 그 달을 STEP 4에 `--month` 로 넘긴다.
- `empty_data` — 월별 값이 하나도 오지 않았다: 그렇다고 말하고 멈춘다. 표도 숫자 추정도 만들지 않는다.

스크립트는 답 문장(`--lang`), `xlsx_sheets:`, `reply_files:` 도 찍는다 — STEP 5에 쓴다.

`table.xlsx` 는 고객이 가져가는 파일이고 `--lang` 언어다(`ko` 면 시트 이름도 한국어): **요약**(제목 · 데이터 줄 · 사건 날짜와 근거 · 비교한 달 ·
잠정/추정 표시 · 결론 3~5줄 — 전후, 계절·카테고리를 뺀 뒤, 한 줄 판단 · 엔진 주의 · 시사점 · 이 데이터로 알 수 없는 것 · 확정 시점) ·
**전후 표**(= `report.csv`) · **월별 추이**(월 × 키워드와 구간, 꺾은선 차트) · **월별 원자료**(구글/네이버, 결측 사유, 구간, 사건 표시를 말로) ·
급변 달 · 한 달 점검 · 후보 달 · 키워드 매칭 · 정보. 내부 값(gate, 상태 코드, 소수 비율)은 넣지 않는다 — 전체 표는 `before_after.csv` 에 있다.
답(STEP 5)을 쓴 뒤 그 «보고서에 쓸 수 있는 문장»과 쓴 시사점을 한 줄에 하나씩 텍스트 파일에 넣고 `--notes notes.txt` 를 붙여 이 명령을
다시 돌린다(새 호출 없음) — 요약 시트에 들어간다.

### STEP 3.5 · 미반환 키워드를 다른 표기로 한 번 다시 조회

`keyword_info` 는 제품의 한 표기에는 행을 주지 않고 다른 표기에는 주는 일이 잦다(실측: «메치니코프 오곡 씨리얼» 미반환, «메치니코프 오곡»
반환 · 월 최대 910). 그래서 미반환 브랜드·제품·조합어를 첫 호출 뒤 «데이터 없음»으로 끝내지 **않는다**:

```bash
python3 {SKILL_DIR}/scripts/retry_variants.py plan --plan plan.json --matching out/matching.csv \
    --add '{"메치니코프 오곡 씨리얼": ["메치니코프 오곡", "메치니코프 오곡 시리얼"]}'
```

- `--add` 에는 **미반환 키워드에만**, **같은 대상**의 다른 이름을 준다: 말의 경계 띄어쓰기, 같은 말의 흔한 표기(씨리얼/시리얼, 외래어,
  대소문자), 브랜드를 붙인 제품의 줄인 이름. **다른 제품, 상위어·하위어, 동의어는 안 된다** — 그건 키워드 확장이다. 띄어쓰기·붙여 쓰기는
  스크립트가 더한다.
- 한도(고정): **질문당 재조회 1회**, 키워드당 후보 3개 이하, 카테고리어·경쟁사는 재조회하지 않는다. `retry: none` → STEP 4로.
- 아니면 `params_r1.json` 으로 STEP 2와 같은 3단계로 `keyword_info` 를 부르고(`part_r1.json` · `meta_r1.json`), 재조회 부분을 **마지막에**
  두어 합친 뒤 STEP 3을 다시 돌린다:

```bash
python3 {SKILL_DIR}/scripts/merge_responses.py part_kw.json part_r1.json --request plan.json --meta meta_kw.json meta_r1.json -o merged.json
python3 {SKILL_DIR}/scripts/before_after.py merged.json --plan plan.json --queried-at <오늘> --outdir out --xlsx --lang <lang>
```

- 재조회로 찾은 행은 `match_status` `retry_match`, `retry_query` = 찾은 표기다. 표와 답에 보인다("다른 표기로 찾음: «메치니코프 오곡»").
  그래도 없으면 `unreturned` `[데이터 공백]` 이고 시도한 표기를 적는다.

### STEP 4 · 사건 시작월 전후 이슈 (MCP `trend_finder`) — 날짜순, 최대 3쪽

```bash
python3 {SKILL_DIR}/scripts/issue_filter.py page --plan plan.json -o params_tf_1.json   # exit 3 = 범위 밖 → 호출 안 함
```

`--month <YYYY-MM>` 은 달을 바꾼다(확인·추정한 달, 급변 달). 쪽마다 같은 3단계:
`python3 {SKILL_DIR}/scripts/tf_cache.py lookup --params-file params_tf_N.json --out tf_N.json` → 미적중이면 도구 호출 → 저장 →
`python3 {SKILL_DIR}/scripts/tf_cache.py store --params-file params_tf_N.json --file tf_N.json --expect <item_count>`
(`tf_cache.py` 는 trend_finder 용 `mcp_cache.py` 다 — 키트 파일은 도구 이름 다섯 개만 받고 고치지 않는다).

```json
{"keyword": "<params_tf_N.json 의 시드>", "gl": "<gl>", "period_days": <params_tf_N.json 값>, "limit": 100,
 "sort": "date", "order": "asc", "response_format": "download_url",
 "user_query": "<사용자 메시지 원문 그대로>", "is_skills": true,
 "skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}}
```

STEP 2처럼 `fetch_download.py` 로 내려받는다. 다음 쪽:
`python3 {SKILL_DIR}/scripts/issue_filter.py page --plan plan.json --after tf_1.json -o params_tf_2.json` (exit 10 = 끝).
날짜순인 이유: 점수순이면 상위 이슈가 1년에 흩어진다(실측: 30건 중 대상 달 1건). 사건 시작월−1부터 날짜 오름차순이면 창이 시간순으로 오고
다음 쪽은 마지막 기록일부터 이어진다. 이슈가 몰린 시드는 한 쪽이 하루로 찰 수 있다(실측: 하루 100건) — 그러면 다음 날로, 쪽이 아직 사건
시작월(그다음 +1)에 닿지 않았으면 그 달 첫날로 넘어간다(`dense_day` · `jump_to`). 한 쪽이 하루·이틀뿐이고 넘어갈 다음 창 달이 없으면
하루치를 사지 않고 멈춘다.

```bash
python3 {SKILL_DIR}/scripts/issue_filter.py filter tf_1.json [tf_2.json tf_3.json] --plan plan.json -o out/issues.csv
```

범위 밖(365일보다 오래됐거나 2025-05-26 이전): 부르지 않고 "그 달의 이슈는 조회할 수 없다"고 쓴다(`issues_not_available`).
`partial_window` → 첫 몇 주가 빠졌다고 말한다.

### STEP 5 · 답

데이터가 보여 주는 것과 보여 주지 못하는 것을 나눈다. 이 순서로:

1. **`first_line`** — 찍힌 그대로(월 단위, 약 1개월 지연, 일·주 단위 값과 SNS 언급량 없음).
2. 머리줄: `데이터 기준월 2026-11 / 조회일 2026-12-28 / 지연 1개월 · 출처 ListeningMind keyword_info [실제 데이터]`. 기준월은 데이터의
   마지막 달(`ref_month`)이지 사건 시작월이 아니다. 이어서 견적과 실제 비용 = **이 답을 위해 한 모든 호출의 `cost_detail.total_cost` 합**
   (keyword_info + 재조회 + trend_finder 쪽마다 · 캐시 적중은 0). 그다음 사건 날짜와 근거(입력 · 웹에서 찾음(페이지 링크) · 사용자 확인 ·
   추정), 사건 시작월을 따로 둘 때 `event_line`, 추정이면 `estimated_line`.
3. **세 부분, 숫자만**:
   - **확인된 변화** — 브랜드의 앞세울 숫자(`judge_basis`): 계절 플래그가 있으면 **예년 같은 구간 대비를 앞세운다**(`lift_vs_past_pp`:
     "7~9월 → 11월이 지난 2년 −7.2%·−20.7% 움직였으니 −24.9%는 평소 계절보다 −10.9%p" — 예년 구간은 늘
     올해 후 구간과 같은 달·같은 길이이고 열 머리에 그 달을 적는다: 올해 후 1개월이면 예년도 1개월), 없으면 전후 변화; 작년 같은 달 대비; 카테고리 대비 %p.
     서로 다르면 둘 다와 이유를 적는다.
   - **아직 판단할 수 없는 변화** — 잠정 달, `low_base` 행, 미반환 행, 추정 월.
   - **보고서에 쓸 수 있는 문장** — 마케터가 붙여 쓸 한두 문장, 숫자와 근거, 원인 없이.
4. **핵심 표** — 제목은 **`table_title` 그대로**(예: `## 캠페인 전후 검색 반응 · 잠정 (1/3개월)` · "캠페인 효과" 금지). 열은 `report.csv`
   와 같다(전 평균 · 사건 시작월 · 후 평균 · 전후 변화 · 작년 같은 달 대비 · 예년 같은 구간 대비 · 카테고리 대비 · 비고) — **내부 값 없이**:
   `gate`, `judge_basis`, 소수 넷째 자리 비율, 영문 코드를 보이지 않는다. `low_base` → 월평균만. `new_entry` → "새 키워드, 후 3개월 평균 N".
5. 월별 보기: 날이 아니라 달로 쓴다 — "4월 9일 이후 효과"가 아니라 "출시 월(4월)". 사건 시작월을 표시한다.
6. 급변 점검: 급변 달과 배율, 다음 달에 돌아갔는지; 한 달 점검 표(`vs_prev3`, `vs_last_year`, 물으면 네이버 열). 원인 문장 없음.
7. 이슈: `brand_related` + `in_window` 만, 날짜·이슈 키워드·링크 하나, 모두 `[추정]` — "같은 시기에 기록됨", "그날 처음 상승 검색어로 잡힘"
   (사건이 일어난 날이 아님). 이어서 뺀 건수 한 줄(`mention_only` · `partial_match` · `unrelated`). 브랜드 이름이 사람이나 다른 것과 같아
   (같은 달 `mention_only` 가 많으면) 브랜드 단독에 다른 검색이 섞일 수 있다고 말하고 브랜드+카테고리 행을 가리킨다.
8. **이 데이터로 알 수 없는 것** 한두세 줄: 월 단위(한 달 안의 효과는 나눌 수 없음), 검색은 관심이지 매출이 아님, 같은 사건의 다른
   날짜가 후 구간에 있으면 `multi_event_line`(날짜 하나의 몫을 나눌 수 없음), 구글 기반 이슈 인덱스는 네이버만의 일을 놓칠 수 있음,
   미국·일본은 반올림 단계값.
   **한 엔진이 합계를 끌 때**(한국, `before_after.csv` 의 `engine_note`, 예: `post_yoy_gg_swing`): 그 숫자 옆에 밝힌다 — "작년 11월 대비
   −48.3%는 대부분 구글 급변(구글 −86.6%)이 끈 값이고, 네이버만 보면 −4.4%". 이 표시가 있으면 합계 변화만 쓰지 않는다.
9. 파일: `reply_files:` 줄의 경로 전부를 **전체 경로**로(`table.xlsx` 처럼 이름만 쓰지 않는다).
10. **잠정일 때**(`confirm_line` 이 찍힘): **답의 마지막 줄은 `confirm_line`** 을 찍힌 그대로 — 후 구간이 언제 다 차고 같은 질문으로
    확정치를 받을 수 있는지. 다른 제안은 하지 않는다.

**보내기 전 확인**: ① 첫 줄이 `first_line` ② 머리줄 ③ 핵심 표 제목 = `table_title`(찍혔으면 «잠정»·«추정 월» 포함)이고 표에 내부 값이 없음
④ `reply_files` 의 전체 경로 ⑤ 잠정이면 마지막 줄 = `confirm_line`.

같은 대화의 후속 질문(다른 날짜, 네이버만, 열 추가)은 **다시 받지 않는다** — 이미 있는 `merged.json` 으로 STEP 3만 다시 돈다. 새 키워드나
다른 시장일 때만 다시 받는다.

## 출력

`out/table.xlsx` — 고객용 엑셀(요약 시트가 처음 · STEP 3 참고). `out/report.csv` — 사용자 언어의 고객용 표(«전후 표» 시트). `out/before_after.csv` — 키워드마다 한 행, 스키마 `cba-table/v1`:
keyword · role · match_status · retry_query · base_month · base_basis · base_estimated · event_month_value · event_in_post · 전후 구간 ·
pre_sum · post_sum · pre_avg · post_avg · lift · lift_status · post_yoy · yoy_status · excess_vs_category_pp · excess_yoy_vs_category_pp ·
prev_year_lift · prev2_year_lift · lift_vs_past_pp · seasonal_flag · judge_basis · post_status · first_seen · entry_month · 구글/네이버
lift·post_yoy(한국) · engine_note · dup_of · missing_reason · label. `out/monthly.csv`(구간·캠페인·사건 표시) · `out/spikes.csv` · `out/month_check.csv` ·
`out/candidates.csv` · `out/matching.csv` · `out/issues.csv` · `out/summary.json` · `out/table.xlsx`.
열과 코드 전부: `references/metrics-schema.md`. 계획에서 멈추지 말고 파일 자체를 만든다.

## 4-Label

| 라벨(코드) | 이 스킬에서 |
|---|---|
| `[실제 데이터]` (`actual_data`) | keyword_info 월별 값과 그 값의 고정 계산 |
| `[추정]` (`estimate`) | 데이터로 추정한 달(답할 사람이 없을 때만), 같은 시계열 중복, 모든 이슈(시점 일치, 원인 아님) |
| `[가정]` | 게이트 3,000, 급변 1.8배·3,000, 등장 기준 1,000, 계절 변동 30%, 예년 변동 10%, 데이터 지연 1개월, 단가 2 Lima |
| `[데이터 공백]` (`data_gap`) | (재조회 뒤에도) 미반환 키워드, 결측 달, 인덱스 밖 달의 이슈 |

## 한계

- 검색량은 월 단위이고 약 1개월 늦다. 한 달 안의 효과는 나눌 수 없고, 한 달이 안 된 사건은 판단할 수 없다. 일·주 단위 값과 SNS 언급량은 없다.
- 검색은 관심이지 구매가 아니다. lift는 매출 효과가 아니다.
- 1일에 시작하지 않으면 사건 시작월을 따로 두므로, 확정치는 사건 시작월 뒤 약 4개월(후 3개월 + 지연 1개월)에 나온다.
- 이슈 인덱스는 구글 결과로 만들고 최근 365일(2025-05-26부터)만 본다 — 네이버에서만 생긴 일은 빠질 수 있다.
- 미국·일본 값은 구글 단계값이다(예: 110,000 → 135,000). 한두 단계 차이를 효과로 읽지 않는다.
- 브랜드 이름이 사람·일반어와 같으면 다른 검색이 섞인다. 브랜드+카테고리 행이 더 안전한 읽기다.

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
- 물어볼 사람이 있는데 데이터로 사건 날짜를 추정하지 않는다. 추정한 달을 실제 날짜처럼 쓰지 않는다.
- 1일에 시작한 경우가 아니면 사건 시작월을 '후'로 세지 않는다.
- 계절 플래그가 있으면 단순 전후 변화를 앞세우지 않는다 — 예년 같은 구간 대비를 앞세운다.
- 표 제목을 '효과'로 쓰지 않는다. 전후 검색 반응이다.
- 답을 짧게 하려고 필요한 조회(미반환 제품 재조회, 이슈 쪽)를 건너뛰지 않는다.
- 후속 추적 예약을 제안하거나 만들지 않는다(1.1.0에서 뺌) — 대신 `confirm_line` 을 준다.
