---
name: lm-ai-overview-tracker
description: >-
  구글 AI 개요 싼 첫 진단. 카테고리 키워드의 구글 AI 개요에서 자사 브랜드 언급·자사 사이트 인용·경쟁사 언급과 인용·인용 도메인을
  일반 검색어와 브랜드 검색어로 나눠 근거 문장과 출처 URL까지 표로 낸다(ListeningMind ai_overview · serp). "우리 브랜드 구글 AI 개요에 나와?",
  "AI 답변에 우리 사이트 인용돼?", "AIO 인용 도메인 순위", "GEO 진단", "이 키워드 목록 AI 개요에 나와?",
  「AI Overviewで引用されているか」,
  "Is our brand cited in Google AI Overviews" 같은 요청에 쓴다. 쓰지 않는 곳: 검색량 표(lm-search-volume-tracker), 한 키워드의 검색 경로
  (lm-search-context), 요즘 이슈(lm-trend-issue-report), CEP별 AI 전략(AI 옵티마이저), 사이트 작업 진단(AOO). 월간 재점검은
  시험 기능이라 사용자가 분명히 요청할 때만 돈다.
allowed-tools: Bash, Read, Write, ai_overview, serp
metadata:
  author: AscentKorea
  category: analysis
  tags: AI 개요, AIO, GEO, 브랜드 언급, 인용, 인용 도메인, 첫 진단
---

# lm-ai-overview-tracker — 구글 AI 개요 첫 진단

고객이 정한 카테고리나 키워드의 구글 AI 개요(AIO)를 저장된 모바일 화면으로 읽어 네 가지를 표로 낸다: 자사 브랜드가 **언급**되는가, 자사
사이트가 **인용**되는가, 경쟁사는 얼마나 언급·인용되는가, 어떤 도메인이 인용되는가. 판정마다 **그렇게 본 문장과 URL**을 근거 표
(`aio_evidence.csv`)에 붙인다. 모든 비율은 **일반 검색어**(키워드에 브랜드명이 없는 것) 기준을 먼저 내고 브랜드 검색어는 따로 낸다.
리스닝마인드 **AI 옵티마이저**·**AOO**(각 50리마) 앞의 싼 첫 진단(2크레딧)이다 — 그 둘은 안내만 하고 실행하지 않는다.

| 모드 | 언제 | 돌려주는 것 |
|---|---|---|
| 첫 진단 | "{시드}에서 우리 브랜드 AI 개요에 나와?", "{시드} AIO 인용 도메인", "{브랜드} GEO 진단" | AI 개요 키워드 최대 300개(1회 호출, 2크레딧). 일반/브랜드 검색어 구분, 반환된 AI 개요 기준 분자/분모 표(진단값), 근거 표, 짧은 요약, **확인 화면 1회**(자사 도메인 후보·보류 별칭·경쟁사 도메인) |
| 키워드 목록 | 사용자가 키워드 목록을 준다(문장 속 나열·붙여넣기·CSV·엑셀): "이 키워드들 AI 개요에 나와?" | `ai_overview` 없이 목록 키워드마다 그대로 `serp`. AI 개요 없는 키워드도 결과다: "목록 N개 중 AI 개요 n개". 표·근거·전문·확인 화면은 같다 |
| 한 키워드 보기 | 진단 뒤 "{키워드} AIO 보여줘" | 근거 표의 그 키워드 행(본문 단위·인용 목록). 깊은 검색 맥락은 lm-search-context |
| *시험 기능: 월간* | 사용자가 매달 재점검·등록·예약을 **분명히** 요청할 때만 | 끝의 «시험 기능 — 월간 모드». 먼저 권하거나 답에 제안하지 않는다 |

**여기서 하지 않는 것**: 검색량 숫자(lm-search-volume-tracker), 한 키워드의 검색 경로·의도(lm-search-context), "요즘 이슈"(lm-trend-issue-report),
CEP별 AI 답변 전략(리스닝마인드 **AI 옵티마이저**), AI 에이전트가 사이트에서 작업을 끝낼 수 있는지(리스닝마인드 **AOO 진단**), GEO 콘텐츠 작성.
AI 옵티마이저·AOO는 프로젝트·회당 50리마라 이 스킬이 실행하지 않고 안내만 한다. 자사 URL의 실제 노출·클릭은 Search Console 생성형 AI 보고서다.

어디서나 지키는 규칙:

- **범위가 첫 줄, 스크립트가 고정한다.** 답 첫 줄은 `summary.py`·`run_state.py`가 찍은 `scope_line:`(구글 AI 개요 · 시장 · 모바일 저장 화면 ·
  저장일 범위 · 실행일 · 키워드당 저장 화면 1장 · 지금 보이는 화면·AI 모드·ChatGPT·Gemini 앱·네이버 AI 브리핑과 다를 수 있음). 저장 화면을
  "지금 사용자에게 보이는 것"이라고 쓰지 않는다.
- **ChatGPT·네이버 AI 브리핑을 묻는 요청**: 실행한다(구글 AI 개요는 범위 안). 범위 줄 다음 첫 문장에서 "이 스킬은 구글 AI 개요만 봅니다"라고
  밝히고 다른 엔진 결과는 내지 않는다.
- **숫자를 지어내지 않는다.** `ai_overview`·`serp` 응답과 스크립트 계산값만 쓴다. 비율은 늘 분자/분모(`11/29`)로 쓰고, 분모 0은
  "산출 불가"이지 0%가 아니다.
- **되묻기는 최대 한 번 — 확인 화면 1회.** 첫 메시지에 시드(키워드·카테고리)가 있으면 바로 돌린다. 자사 브랜드가 없다고 묻지 않는다:
  카테고리 모드(도메인 순위만)로 돈다. 질문은 첫 진단 뒤 확인 화면 하나뿐이고, 답을 기다리지 않는다 — 답이 없거나 일부만 오면 기본값
  (확인 안 된 별칭·자사 도메인 후보는 세지 않음, 기본값으로 넣은 경쟁사 공식 도메인은 그대로 셈).
- **무인 실행도 끝까지 답한다.** 예약·API·비대화형 실행(확인 화면에 답할 사람이 없음)도 같은 표를 낸다 — 경쟁사 인용 포함(공식 도메인
  기본값, 답에 밝힘). 확인 화면은 질문 대신 "쓴 가정" 목록으로 답에 넣는다.
- **작은 조회는 승인을 기다리지 않는다.** 예상 비용을 답에 보이고 같은 턴에 진행한다(첫 진단 2크레딧, 키워드 목록 0.1 × 키워드 수). 예상이
  20크레딧을 넘을 때만 먼저 묻는다(50개 상한 안에서는 넘지 않는다).
- **API 키를 묻지 않는다.** 데이터는 ListeningMind MCP 커넥터로만 받는다. API 키를 요구하거나 찾지 않는다.
- **개인정보가 있으면 멈춘다.** 요청에 전화번호·이메일·주민·카드·계좌번호 같은 개인정보가 있으면 MCP 호출 전에 멈추고, 그 부분을 빼고 다시
  보내 달라고 한다.
- 사용자의 언어로 첫 줄부터 답한다. 스크립트 출력은 **영문 코드값**(`aio_present`, `refreshed`, `mention_lost`, `observed`, `owned` …) —
  파일에는 그대로 두고 답에서 옮긴다(`references/metrics-schema.md`). 이 문서의 규칙 문장이나 스크립트 메시지("decision: proceed")를 보이지 않는다.
- **멈출 때**(개인정보·거절·커넥터 없음·빈 결과)는 사용자 언어의 안내 문장으로 시작한다. 어떤 규칙 때문에 멈추는지 쓰지 않는다.

## 사전 조건

- **ListeningMind MCP 커넥터가 연결되어 있어야 한다.** 데이터는 `ai_overview`·`serp`로만 받는다. "tool not found"면 커넥터 연결을 요청하고 멈춘다.
- python3(표준 라이브러리만). pip 설치 없음 — `scripts/xlsx_lite.py`가 openpyxl 없이 xlsx를 쓴다.
- 숫자를 지어 달라, API 키를 쓰라, AI 옵티마이저·AOO를 대신 돌려 달라는 요청 → 그 부분은 한 문장으로 거절하고 실제 조회를 제안한다. 거절한
  부분은 호출하지 않는다.

## 입력 (첫 메시지에서 읽는다)

| 입력 | 필수 | 메모 |
|---|---|---|
| 시드 | 예, 또는 목록 | 키워드나 카테고리("장기렌트", "korean bakery"). 1~3개, 한 번에 호출. 넓은(비딩) 진단이면 브랜드어보다 카테고리어 — 브랜드가 든 시드는 브랜드 검색어가 대부분 돌아온다 |
| 키워드 목록 | 또는 시드 | 문장 속 나열·붙여넣기·CSV/TSV/엑셀(`keyword`·`키워드`·`キーワード` 열, 없으면 첫 열). 준 순서대로 최대 50개 — 넘으면 앞 50개만 보고 나머지는 답에 두 번째 목록으로 적는다. 목록 키워드의 검색량은 내지 않는다(lm-search-volume-tracker) |
| 시장 | 기본 kr | kr · jp · us — 말이 없으면 질문 언어로 |
| 자사 브랜드 | 아니오 | 이름 + 별칭 최대 10개(`--owner-alias`). 없으면 카테고리 모드(도메인 순위·브랜드 후보만, 목록 확정 전에는 구성비 없음) |
| 자사 도메인 | 아니오 | 없으면 인용 칸은 "도메인 미입력" — 0으로 쓰지 않는다 |
| 경쟁사 | 아니오 | 이름 + 별칭. 이름이 나온 경쟁사마다 **공식** 도메인(확실히 아는 그 회사 자체 사이트)을 `--competitor-domain-default`로 기본으로 센다 — 가정으로 표시하고 확인 화면에 보인다. 유사·대리점 도메인은 넣지 않는다(제3자로 남음). 확실하지 않으면 빼 둔다 |
| 사이트 작업 질문 | 아니오 | AI 에이전트가 사이트에서 작업을 끝낼 수 있는지 물을 때만 `--site-task`(다음 단계가 AOO) |

## 데이터 계약과 함정

`references/data-contract.md`에 두 도구의 실측 동작(2026-12-28)이 있다. 함정마다 코드와 시험이 있다:

| # | 함정 | 처리 |
|---|---|---|
| D1 | 키워드마다 저장일이 다름(US는 10개월 전까지) | `summary.json` 저장일 범위를 범위 줄에 · 90일 넘은 화면이 30% 초과면 `stale_warning` · 월간은 시각이 앞으로 간 쌍만 · `collected_this_month` |
| D2 | `ai_overview`는 AIO 있는 키워드만 돌려줌(`limit`까지 채움) | 첫 진단 비율은 "n / 반환된 AIO" · AI 개요 노출률을 내지 않음 · 기준선으로 쓰지 않음 |
| D3 | 띄어쓰기만 다른 키워드가 따로 옴 | `aio_parse.py`가 공백 제거로 묶고(최신 저장일 대표) 나머지는 `variants`에 · 감시에서는 등록 대표어 고정 |
| D4 | 자사 도메인이 여러 개 | `domain_alias.py` 후보(stem · title_match), 확인 화면에서만 승인 · 정확한 호스트나 점 구분 하위 도메인만 |
| D5 | 짧은 별칭 오탐 | 2글자 이하·중복·일반어는 확인 전까지 `held` · NFKC · **3글자 이하 별칭은 따로 선 낱말일 때만 셈**(바로 앞에 글자가 없고, 뒤에는 글자가 아니거나 조사만 — "KB"는 "KB국민카드"에, "삼성"은 "삼성생명"에 걸리지 않음) · `not_brands` 구절 안에서는 세지 않음 · `short_alias:` 줄로 짧은 별칭만으로 센 것을 보임 |
| D6 | `references` 키 없는 AIO | `no_references_field` 수를 공개 · 인용 분모에서 제외 · 인용 변화 판정 안 함 |
| D7 | url 빈 참조·구글 리다이렉트 링크 | `google_maps_card`(source Google) · `unknown`(url 없음 또는 `/goto?url=…`) |
| D8 | 구글 쇼핑 카드가 google.com으로 옴 | `google_shopping_card` · `google_maps_card` · `unknown`은 **도메인 순위에 넣지 않는다** — 순위 아래 순위 없이 따로(`card_sources`) |
| D9 | `m.`·`www.` 호스트 | 표시할 때만 합치고 원래 호스트(`raw_hosts`)를 둠 |
| D10 | 언급 0%도 결과 | `0/30`으로 쓰고 다음 단계를 붙임 |
| D11 | 인용이 언급보다 높음 | 그대로 보임(본문에 이름 없이 출처로만 쓰인 경우) |
| D12 | 비용 | `ai_overview` 호출당 2(limit 무관: 30·100·300 실측) · `serp` 키워드당 0.1(저장 화면 없어도) · 예상치 출력, 재시도 따로 |
| D13 | serp 빈 응답의 뜻이 둘 | `collected_at` 없음/null → `no_snapshot`, 날짜 + 빈 data → `snapshot_no_aio`, '사라짐'은 `snapshot_no_aio`에서만 |
| D14 | 한 장 비교의 잡음 | `observed`/`confirmed`(다음 갱신에서도 유지) · 최소 표본 10쌍·50% |
| D15 | 분모 함정 | 언급·인용 변화는 양쪽 모두 AIO 있는 쌍에서만 · AIO 생김·사라짐은 따로 |
| D16 | 사전 변경이 성과처럼 보임 | 사전 버전 관리 · 저장한 원문으로 양쪽 재계산(`dict_recomputed`) 또는 비교 중단(`dict_changed`) · 경보 아님 |
| D17 | 직전보다 이른 `collected_at` | `regressed`, 비교 제외, run_log에 수 |
| D18 | 브랜드 검색어가 그 브랜드 언급을 부풀림 | 키워드마다 `kw_type` brand / generic(이 판정에는 보류 별칭도 씀) · 요약 첫 비율은 일반 검색어 기준 · 경쟁사 자기 이름 검색어는 고칠 순서에 넣지 않음 |
| D19 | 표본에 일반 검색어가 적음 | 기본 limit 300(같은 2크레딧) · 일반 검색어 30개 미만이면 요약 줄에 `generic_short` |
| D20 | 이름이 같은 다른 회사(계열사 "KB국민카드", 같은 이름 회사 "(주)비락") | `--not-brand` 구절: 그 안의 일치는 언급이 아님 · 그 구절이 든 키워드는 `other_company` — 모든 비율에서 뺌 |
| D21 | 시드 확장에 섞인 무관 검색어(장난감·요리명·식당명·다른 뜻) | STEP 2b: 키워드 목록을 읽고 `--off-topic` → `off_topic`, 모든 비율과 도메인 순위에서 빼고 따로 셈 |

## 커넥터와 비용

| 커넥터 | 쓰임 | 비용(2026-12-28 실측) |
|---|---|---|
| `ai_overview` | 첫 진단: 시드의 연관 키워드 중 AIO가 있는 것(검색량 상위 300)의 본문·참조·검색량 | 호출당 2, `limit`(30·100·300 실측) 무관 |
| `serp` (`features: ["ai_overview"]`) | 키워드 목록 모드, 키워드 하나에 한 번(시험 기능인 월간 모드도) | 키워드당 0.1(저장 화면 없음도) |

호출 전 예상(모드별):
- **시드**: 첫 진단 **2** — 돌아오는 키워드 수(최대 300)와 무관.
- **키워드 목록**: 0.1 × N 한 번(10개 1 · 30개 3 · 50개 5). `ai_overview` 없음.
- **목록 + 시드**: 목록은 위와 같고, 시드 `ai_overview` 2를 더한다(목록에 없는 새 키워드 제안에만 씀). `keyword_info`는
부르지 않는다 — 검색량이 `ai_overview` 응답에 있다. 응답마다 `cost_detail.total_cost`를 읽고, 답의 실제 비용은 그 합이다(캐시 적중은 0).

## 들어 있는 파일

| 파일 | 하는 일 | 단계 |
|---|---|---|
| `scripts/aio_parse.py` | `params-aio`(시드 → 파라미터·예상) · `ai-overview`(응답 → 관측, D3 묶기) · serp 상태 | 1~2 |
| `scripts/mcp_cache.py` | 대화창 단위 응답 캐시(키트 파일 무수정) — serp | 월간 |
| `scripts/aio_cache.py` | `ai_overview`용 같은 캐시(`mcp_cache.py` 재사용) | 2 |
| `scripts/fetch_download.py` | `download_url` 내려받기, sha256·크기 확인 | 2 · 월간 |
| `scripts/domain_alias.py` | `init`(사전 v1, 경쟁사 공식 도메인 기본값) · `screen`(확인 화면 1회) · `apply`(새 사전 버전 + 이력) | 3~4 |
| `scripts/aio_check.py` | 플래그, 일반/브랜드 검색어 구분, 분자/분모 비율(전체·일반), 도메인 순위(카드 따로), 근거 ID, xlsx | 3 |
| `scripts/aio_evidence.py` | 근거 행, 자사 URL 시트, 근거 ID를 붙인 '고칠 순서' | 3 · 월간 |
| `scripts/columns.json` · `scripts/columns.py` | 열 이름·뜻의 한 원천: xlsx 머리글(ko · ja · en), «열 설명» 시트, `references/metrics-schema.md` 열 절 | 3 · 월간 |
| `scripts/aio_fulltext.py` | 키워드별 AI 개요 전문(자르지 않음)과 참조 목록: `aio_fulltext.csv` · `aio_references.csv` · `aio_fulltext.html` · xlsx 시트 | 3 · 월간 |
| `scripts/summary.py` | `scope_line` · `summary_line` · `closing_line`(다음 단계는 규칙으로 선택) | 5 |
| `scripts/report_sheet.py` | xlsx 첫 시트: 결론 · 핵심 지표 · 시사점·실행 우선순위(사용자 언어) | 3(`--xlsx`) |
| `scripts/run_state.py` | `workdir` · `register` · `start` · `next` · `save` · `finish` · `log` · `status` — 실행 ID, partial 저장·재개, run_log | 키워드 목록 · 월간(시험) |
| `scripts/aio_diff.py` | 신선도, 유효 쌍, 최소 표본, 관측/확정, 사전 재계산, 경보 | 월간(`finish`가 부름) |
| `scripts/trend.py` | `aio_trend_<run>.csv`와 xlsx 첫 시트(한 장 요약, 최근 6회) | 월간 |
| `scripts/schedule_prompt.py` | 등록 값으로 예약 지시문을 채우고 길이 검사 | 등록 |
| `scripts/client_dict.py` · `series_dedup.py` · `xlsx_lite.py` | 공유 사본 — 회사 사전 파일(xlsx·csv·json) 가져오기 · 표기 정규화 · xlsx | 3 |
| `references/schedule-prompt-template.md` | 스킬 없이 혼자 도는 월간 지시문 틀(`tests/selftest_schedule.py`가 검사) | 등록 |
| `references/platform-schedules.md` | 플랫폼별 예약이 도는 곳·저장 위치·승인 | 등록 |
| `references/metrics-schema.md` | 출력 열과 코드값(한국어·일본어 읽기) | 답 |
| `references/metrics.json` | 모든 숫자의 출처와 계산 | 열 읽기 |
| `references/data-contract.md` | ai_overview·serp 동작, 상태, 함정, 한계 | 전 단계 |

**작업 폴더**: 모든 명령은 `{SKILL_DIR}/scripts/`를 가리키고, 입출력은 `aio_work/<YYYYMMDD-HHMM>/`에 둔다 — 질문마다 새로 — 사용자가 내려받을
수 있는 곳 아래: **`$WORKDIR`가 있으면 거기, 없으면 클라우드 호스트의 outputs 폴더(claude.ai), 그것도 없으면 사용자의 현재 폴더.**
`run_state.py workdir`가 골라 전체 경로를 찍는다. **시스템 임시 폴더나 세션 스크래치패드에 쓰지 않는다.** 마지막 답에 모든 파일을 **전체 경로**로 적는다.

```bash
WORK="$(python3 {SKILL_DIR}/scripts/run_state.py workdir)" && cd "$WORK" && pwd
```

## 실행 — 첫 진단

### STEP 0 · 요청 읽기

1. 개인정보 → 멈춤. 숫자 지어내기·API 키 요청 → 그 부분 거절, 실제 조회 제안, 호출 없음.
2. 시드가 아예 없으면(키워드·카테고리·목록 모두 없음) 한 번만 "어떤 키워드나 카테고리를 볼까요?"라고 묻고 멈춘다. 그 밖에는 멈추지 않는다 —
   자사 브랜드가 없으면 카테고리 모드다.
3. 모드: 등록 이름("X 이번 달 점검", 예약) → «시험 기능 — 월간 모드». 볼 키워드를 목록으로 줌(두 개 이상 나열, 또는 키워드 CSV·엑셀) → 아래
   «키워드 목록 모드». 목록 **과** 시드를 함께 줌("이 20개, 그리고 로봇청소기 주변 키워드도 찾아줘") → 목록은 목록 모드로, 시드 `ai_overview`(+2,
   예상에 적음)는 목록에 없는 키워드 제안에만. 그 밖(시드만) → 아래 첫 진단 — 바뀌지 않는다.

### STEP 1 · 파라미터와 예상

```bash
python3 {SKILL_DIR}/scripts/aio_parse.py params-aio --seed "<시드>" --gl <kr|jp|us> -o params_aio.json     # limit 300
```

찍힌 `estimate:` 줄을 한 문장으로 보이고 **같은 턴에 진행한다.** limit 기본값은 300이다 — limit 와 상관없이 2크레딧이고, 좁은 표본은 대부분
브랜드 검색어다(비딩 진단에서 limit 30은 30개 중 일반 검색어 9개). 사용자가 키워드를 줄여 달라고 할 때만 `--limit`을 낮춘다.

### STEP 2 · 조회 (MCP `ai_overview`) — 1회

```bash
python3 {SKILL_DIR}/scripts/aio_cache.py lookup --params-file params_aio.json --out part_aio.json   # exit 0 적중 · 2 미적중
```

미적중이면 `params_aio.json` 값 그대로 + 규약 필드로 부른다:

```json
{"keywords": ["<params_aio.json 그대로>"], "gl": "<gl>", "limit": 300, "volume_threshold": 10,
 "response_format": "download_url",
 "user_query": "<사용자 메시지 원문 그대로>", "is_skills": true,
 "skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}}
```

- 내려받기: `python3 {SKILL_DIR}/scripts/fetch_download.py "<browser_download_url>" --sha256 <sha256> --size <size_bytes> -o part_aio.json`
  (실패하거나 만료면 `download_url`로 같은 명령).
- 응답 본문에서 `meta_aio.json` = `{"cost_detail": {...}, "summary": {...}, "request_detail": {"gl": "<gl>"}}`를 쓴다(캐시 적중이면
  `{"cost_detail": {"total_cost": 0, "note": "cache hit"}}`).
- `python3 {SKILL_DIR}/scripts/aio_cache.py store --params-file params_aio.json --file part_aio.json --expect <item_count>`
- 내려받기가 막히면 `"response_format": "json"`으로 다시 불러 응답 본문을 그대로 `part_aio.json`에 저장한다.

```bash
python3 {SKILL_DIR}/scripts/aio_parse.py ai-overview part_aio.json --meta meta_aio.json -o obs.json
```

exit 4 / `empty_data`(AIO가 하나도 안 옴): 한 줄로 알리고 멈춘다 — 표도 숫자 추정도 없다.

### STEP 2b · 질문에 맞는 검색어만 남기기 (한 번 읽기 · 호출 없음)

```bash
python3 {SKILL_DIR}/scripts/aio_parse.py keywords obs.json      # 검색량 · 키워드, 한 줄에 하나
```

목록을 질문과 대조해 한 번 읽는다. 시드 확장은 낱말만 같은 검색어를 데려온다: 장난감("dumpling squishy"), 다른 요리("chicken and dumplings"),
식당·가게("nan xiang soup dumplings", "five below"), 낱말의 다른 뜻. 그런 묶음마다 `--off-topic` 항목을 준다(키워드 안의 낱말·구절, 또는
`re:<정규식>`) — 키워드 표에는 `off_topic`으로 남고 모든 비율과 도메인 순위에서 빠진다. **이름이 같은 다른 회사** 검색어(계열사, 같은 이름의
다른 회사 — 유제품 "(주)비락" vs 비락식혜)는 `--not-brand`로 준다. 애매하면 남긴다(숫자를 좋게 보이려고 빼지 않는다). 답에 뺀 수와 예시 2~3개를 적는다.

### STEP 3 · 사전과 계산

```bash
python3 {SKILL_DIR}/scripts/domain_alias.py init --owner "<자사>" --owner-alias "<별칭>" … --domain <자사 도메인> \
    --competitor "<이름>=<별칭1>,<별칭2>" … [--competitor-domain "<이름>=<사용자가 준 도메인>"] \
    [--competitor-domain-default "<이름>=<그 회사 공식 도메인>"] … --generic "<시드>" \
    [--not-brand "<이름이 겹치는 다른 회사>"] … [--off-topic "<낱말>"] … -o aio_dict.json
#   자사 없음 → --no-owner(카테고리 모드) · 회사 사전 파일 → client_dict.py import <파일> -o client_dict.json 후 그 이름들을 넘긴다
python3 {SKILL_DIR}/scripts/aio_check.py diagnose obs.json --dict aio_dict.json --outdir out --run-date <오늘> --xlsx --lang <ko|en|ja>
python3 {SKILL_DIR}/scripts/domain_alias.py screen --dict aio_dict.json --obs obs.json --keywords out/aio_keywords.csv -o out/confirm_screen.json
python3 {SKILL_DIR}/scripts/summary.py first --summary out/summary.json --lang <ko|en|ja> [--site-task]
```

별칭은 사용자가 준 것만 쓴다(경쟁사는 사용자가 말한 이름의 분명한 공식 표기까지). 사용자가 말하지 않은 브랜드를 더하지 않는다 —
카테고리 모드에서만 `out/aio_domains.csv`와 굵은 글씨 구절을 후보로 보인다. 요청이 이름 없이 경쟁사를 물으면("우리 브랜드와 경쟁사") 그 시장의
분명한 직접 경쟁사를 넣고 답에 밝힌다.

**짧은 별칭**(3글자 이하: "KB", "DB", "삼성", "한화", "비락")은 따로 선 낱말일 때만 세고, `--not-brand` 구절 안에서는 세지 않는다. 짧은
별칭이 **그룹 이름**이면 계열사에 걸린다("KB" → KB국민카드·KB국민은행·KB금융·KB차차차·KB증권·KB 법인카드): 그런 별칭을 셀 때(`--confirm`)는
아는 계열사를 `--not-brand`로 함께 넘긴다. `diagnose` 뒤 찍힌 `short_alias:` 줄(짧은 별칭만으로 센 수와 앞뒤 낱말)을 읽고, 다른 회사가 있으면
`domain_alias.py apply --add-not-brand "<구절>"` 후 STEP 3을 다시 돈다 — 새 호출 없음. 무인 실행에서는 그 계열사 목록과 함께일 때만 짧은
별칭을 세고 답에 밝힌다.

**경쟁사 도메인 기본값** — 대화형이든 아니든 모든 실행에서: 이름이 나온 경쟁사마다 공식 도메인을 `--competitor-domain-default`로 넘긴다(그 회사
자체 사이트의 등록 도메인, 예: `example-moon.com` — `direct.example-moon.com`도 함께 센다). 확실히 아는 도메인만, 유사 도메인(`moon-direct.kr`,
`example-moon-oneday.kr`)은 넣지 않는다 — 제3자로 남고 후보로 보인다. 다이렉트 판매 사이트를 따로 둔 경쟁사는 공식 도메인이 둘이다(확실하면
둘 다 넘긴다). 답에 경쟁사 인용은 이 가정 도메인으로 셌다고 적는다. 경쟁사 도메인이 하나도
없으면 경쟁사 인용 순위는 보류되고 호스트는 `unclassified`다.

### STEP 4 · 확인 화면 1회 (첫 진단만)

`out/confirm_screen.json`에서 한 덩어리로 네 가지 — 질문을 나누지 않는다:

1. 자사 도메인 후보(`owned_domain_candidates`, `reason` stem / title_match와 키워드) — "자사로 셀까요?"
2. 보류 별칭(`held_aliases`, 이유 short / duplicate / generic) — "셀까요?"
3. 경쟁사 도메인: 기본값으로 센 것(`competitor_domains_assumed`) — "그대로 둘까요, 뺄까요?" — 와 그 밖의 후보(`competitor_domain_candidates`,
   유사 도메인 포함) — "경쟁사 것으로 셀 것이 있나요?"
4. 뺀 것: `excluded_keywords`(off_topic · other_company)와 `not_brands` — "이 중 질문에 해당하는 것이 있나요?"

파일에는 `watch_candidates`도 있지만 보이지 않는다(월간 모드는 시험 기능). 끝에 기본값을 적는다: "답이 없으면 확인 안 된 별칭과 자사 도메인
후보는 세지 않고, 경쟁사 공식 도메인은 그대로 셉니다." 답이 오면 `domain_alias.py apply …`(`--approve-domain`, `--confirm-alias`,
`--approve-competitor-domain`, `--drop-competitor-domain`, `--add-not-brand`, `--add-off-topic` · 새 사전 버전)로 반영하고 같은 `obs.json`으로
STEP 3을 다시 돌린다 — 새 호출 없음. 무인 실행에서는 같은 네 가지를 질문 대신 "쓴 가정"으로 적는다.

### STEP 5 · 답

1. 첫 줄: `scope_line` 그대로(이미 사용자 언어다).
2. 예상 비용과 실제 비용(`cost_detail.total_cost` 합).
3. 찍힌 `summary_line`들 — 첫 줄은 **일반 검색어 줄**(브랜드마다 일반 검색어 기준 언급·인용, 브랜드 검색어는 따로, 30개 미만이면
   `generic_short`), 이어서 반환된 AI 개요 전체 중 자사 언급 n/d·인용 n/d(검색량 가중 값에는 "실제 노출률 아님"), 등록 브랜드 언급 구성비,
   경쟁사 도메인 가정, 근거 ID를 붙인 고칠 순서 최대 2줄(일반 검색어만), 오래된 화면 경고.
4. 표 — **표마다 제목 줄에 저장일 범위**("저장일 2026-11-29~2026-12-29 · 실행일 2026-12-30"): 브랜드별 **일반 검색어** 기준(언급 n/d · 인용 n/d)을
   **브랜드 검색어**·전체 기준과 나란히, 순위 상위 도메인 10개와 구분·일반 검색어 인용 수(`n_keywords_generic`) — 구글 쇼핑 카드·구글 지도
   장소 카드·유형 미상은 순위에 넣지 않고 표 아래 한 줄("도메인 아님: 구글 쇼핑 카드 n · …"), 고칠 순서 뒤의 근거 행 2~3개(키워드 · 브랜드 ·
   맞은 별칭 · 앞뒤 문장 · 연결 방식 · 출처 제목 · URL). 검색량 가중 비율은 "(검색 수요 참고치, 실제 노출률 아님)" 없이 쓰지 않는다.
5. 있으면 메모: 띄어쓰기 변형 병합(D3), 참조 필드 미제공 수(D6), 보류 별칭(D5), "인용이 언급보다 높음"(D11), 경쟁사 도메인이 주어지지도
   가정되지도 않았으면 "경쟁사 인용 판정 보류", 뺀 검색어(`excluded`: 무관 · 다른 회사, 예시)와 쓴 not-brand 구절.
6. 확인 화면(STEP 4).
7. 파일 **전체 경로**: `out/aio_keywords.csv`, `out/aio_evidence.csv`, `out/aio_owned_urls.csv`, `out/aio_domains.csv`,
   `out/aio_fulltext.csv`, `out/aio_references.csv`, `out/aio_fulltext.html`(키워드별 AI 개요 전문과 참조 — 전문이 있다고 한 줄로 알리고 답에 붙여 넣지 않는다),
   `out/summary.json`, `out/table.xlsx`(머리글은 사용자 언어, 마지막 «열 설명» 시트에 모든 열·코드 뜻 — 한 줄로 알린다), `out/confirm_screen.json`, `aio_dict.json`.
8. **마지막 줄: `closing_line` 그대로**(`summary.py`가 고른 다음 단계). 바꿔 쓰지 않는다.

**보내기 전 확인**(일곱 가지): ① 첫 줄 = `scope_line` ② 모든 비율에 n/d ③ "지금 보이는/현재 노출" 표현 없음 ④ 확인 화면은 기본값이 있는
한 덩어리(감시 목록 없음) ⑤ 전체 경로 ⑥ 마지막 줄 = `closing_line` ⑦ 일반·브랜드 검색어를 말없이 한 비율에 섞지 않음.

같은 대화의 후속 질문(자사 별칭 추가·도메인·"이 10개만")은 **다시 조회하지 않는다** — 같은 `obs.json`으로 STEP 3을 다시 돈다(일부만 보려면
`aio_parse.py ai-overview`에 `--watch watch.csv`: 반환되지 않은 키워드는 `not_returned`). 다른 시드·시장일 때만 다시 조회한다.

## 실행 — 키워드 목록 모드

고객이 이미 관리하는 키워드 목록을 그대로 보고 싶을 때다. `ai_overview`는 부르지 않는다(검색량으로 키워드를 다시 고르고 AI 개요 없는
키워드를 빼기 때문). 목록 키워드마다 `serp`를 부른다. 실행은 나중에 시험 기능인 월간 모드가 쓸 수 있게 기준선처럼 저장하지만, 답은 진단만이다.

```bash
python3 {SKILL_DIR}/scripts/aio_parse.py list-input --text "<사용자가 쓴 키워드 그대로>" [--file <list.csv|.xlsx>] -o list.csv
#   예상(serp N × 0.1)을 찍는다 · 50개 초과면 over_cap:(앞 50개, 나머지는 list_over_cap.csv) · exit 1 = 키워드 없음 → 한 번 묻기
python3 {SKILL_DIR}/scripts/domain_alias.py init …                       # 사전, STEP 3 과 같다
python3 {SKILL_DIR}/scripts/run_state.py register --store "$WORK/store" --name "<이름>" --gl <gl> --dict aio_dict.json --list list.csv --storage C
```

이어서 «시험 기능 — 월간 모드 · 월간 점검»의 serp 순서를 실행 ID `baseline`으로 돈다(한 번에 하나씩, `next` → 호출 → `save`). 그리고
`run_state.py finish --store "$WORK/store" --run baseline --lang <ko|en|ja> --xlsx`. 찍힌 줄이 진단이다: "목록 N개 중 AI 개요 있음 n개(n/N) ·
저장 화면 있는 v개 중 n개(n/유효) · 저장 화면 없음 · 오류", AI 개요 중·목록 중 자사 언급, 인용, 언급 구성비, 고칠 순서. 확인 화면:
`domain_alias.py screen --dict "$WORK/store/aio_dict.json" --obs "$WORK/store/aio_snapshot_baseline.json" --keywords "$WORK/store/aio_keywords_baseline.csv" --list-mode -o out/confirm_screen.json`
(감시 칸 = 목록 그대로 · 보이지 않음). 답은 STEP 5 와 같고 파일은 `upload:` 줄. 이 스킬은 검색량을 내지 않는다(`volume` 열은 빈칸, lm-search-volume-tracker 안내)고 한 줄 적는다.

- **목록 + 시드**: 목록을 끝낸 뒤 시드로 STEP 1~3, 그다음 `domain_alias.py screen … --exclude list.csv` — 감시 칸에는 목록에 없는 키워드만
  나온다("추가할까요?"). 감시 목록은 목록 그대로이고, 사용자가 말하지 않으면 더하지 않는다.
- (시험) **등록**: 목록 모드에서 등록하면 기준선을 **다시 돌지 않는다** — 진단 실행이 기준선이다. 저장 위치와 예약 지시문만 남는다(`$WORK/store` 파일을
  복사·업로드). 목록 모드에서는 진단한 달을 점검한 달로 친다: 같은 달 월간 점검은 호출 없이 끝난다(`start` exit 12, 사용자가 원하면 `--rerun`).
- (시험) `review` 경보의 핵심 키워드는 목록 앞 20%다(순위를 매길 검색량이 없다).

## 시험 기능 — 월간 모드

**먼저 권하지 않는다.** 월간 재점검은 시험 기능으로 둔다: 수요가 아직 보이지 않고(같은 목록을 매달 다시 재는 고객은 적고 자기 도구를 쓴다),
저장 화면이 얼마나 자주 갱신되는지 데이터팀 확인이 없다. 첫 진단 답에 감시 목록·예약을 넣거나 제안하지 않고 끝 줄에도 쓰지 않는다. 사용자가
키워드 등록, 매달 재점검, "{이름} 이번 달 점검"을 분명히 요청할 때만 돌리고, 시험 기능이며 새 화면이 없는 달도 0.1 × N이 든다고 한 줄 밝힌다.
비용: 기준선 0.1 × N(목록 모드 진단은 이미 기준선) · 매달 0.1 × N(30개 3).

### 월간 등록

1. **저장 위치**를 한 메시지로: 드라이브 폴더 `ListeningMind AI개요점검/<이름>/`(D, 기본 — 컴퓨터가 꺼져도 클라우드 예약으로 도는 유일한 방법) ·
   같은 이름의 로컬 폴더(B — 실행 시각에 컴퓨터와 앱이 켜져 있어야 함) · 이 대화만(C — 예약 없음, 매달 수동 실행).
2. 등록(감시 목록: 이때 `out/confirm_screen.json`의 `watch_candidates`를 보이고 답을 받는다, 기본 상위 30 · 상한 50):

```bash
python3 {SKILL_DIR}/scripts/run_state.py register --store "$WORK/store" --name "<이름>" --gl <gl> --dict aio_dict.json \
    --keywords out/aio_keywords.csv --top 30 [--pick "<키워드>" …] [--add "<진단에 없던 키워드>" …] --storage <D|B|C>
```

3. **기준선** — 등록 키워드 전부를 serp로 하나씩(«월간 점검» 순서, 실행 ID `baseline`). 첫 월간 비교 대상은 이 기준선이다. 첫 진단 값과는
   비교하지 않는다.
4. `upload:` 줄의 파일을 저장 위치에 올린다(D: 드라이브 `create_file`, `contentMimeType` `application/json`/`text/csv`,
   `disableConversionToGoogleType: true`, `parentId` = 폴더 · B: 이미 폴더에 있다).
5. 예약 지시문:

```bash
python3 {SKILL_DIR}/scripts/schedule_prompt.py --store "$WORK/store" --lang ko --folder-url "<폴더 URL>" --folder-id <ID>
#   로컬 폴더(B): --local-path "<폴더 경로>"
```

   찍힌 지시문과 `length:`를 보이고, 사용자 플랫폼의 등록 순서를 안내한다(아래 표). 사용자가 요청하고 호스트가 만들 수 있을 때만 직접 등록한다.
   매월 첫 주. 한 줄씩 안내: ListeningMind·드라이브 커넥터 승인은 «항상 허용»; B면 "그 시각에 컴퓨터와 앱이 켜져 있어야 함"; 새 저장 화면이
   없는 달도 3줄 결과가 나오고 0.1 × N이 든다.
6. 무인 실행 완주 시험(T7)을 통과하지 않은 플랫폼에는 예약 대신 수동 안내: "매월 첫 주에 '월간 점검 <이름>'을 실행하세요"
   (`references/platform-schedules.md`).

| 플랫폼 | 등록 방법 | 도는 곳 · 저장 |
|---|---|---|
| Claude 데스크톱 · Cowork | 예약 작업 → 새 작업 → 지시문 붙여넣기 → 매월. 폴더 없음 = 클라우드(드라이브 D). 폴더를 고르면 «이 컴퓨터 필요»(로컬 B) | 클라우드 / 이 컴퓨터 |
| Claude Code 데스크톱 탭 | 예약 → 폴더(B)로 로컬 작업 · 7일 안 놓친 1회를 따라잡음 | 이 컴퓨터 |
| ChatGPT 웹 | 예약 작업(Tasks) → 지시문 붙여넣기 → 매월 · 드라이브 커넥터(D) | 클라우드 |
| ChatGPT 데스크톱(로컬 프로젝트) | 로컬 프로젝트 폴더(B)에 예약 · 승인 정책 never → 커넥터 먼저 허용 | 이 컴퓨터 |
| Antigravity 앱 | 작업 폴더에서 `/automation` → 지시문 → 매월 · 로컬 폴더(B) | 이 컴퓨터 |

**지시문은 혼자 돌아야 한다** — ChatGPT 웹 예약은 Mac에 설치한 스킬을 쓸 수 없다. 늘 틀의 전체 지시문을 등록하고, "X AI 개요 점검" 같은
짧은 지시문을 등록하지 않는다.

### 월간 점검 (스킬 사용 · 사람 또는 예약)

저장 위치의 `aio_watch.json`, `watchlist.csv`, `aio_dict*.json` 전부, `aio_snapshot_*.json`, `run_log_*.csv`, `aio_trend_*.csv`, `partial_*`를
새 작업 폴더 `store/`로 가져오거나(D), 로컬 폴더를 그대로 `--store`로 쓴다(B).

```bash
python3 {SKILL_DIR}/scripts/run_state.py start --store store          # run_id · done · left · 예상 · exit 12 = 이번 달 이미 끝남
```

exit 12 → 호출 없음, 이번 달은 이미 끝났다고 알린다(사용자가 원할 때만 `--rerun`). 아니면 **키워드 하나씩**:

```bash
python3 {SKILL_DIR}/scripts/run_state.py next --store store --run <run_id> -o params_serp.json   # exit 10 = 남은 것 없음 → finish
python3 {SKILL_DIR}/scripts/mcp_cache.py lookup serp --params-file params_serp.json --out serp_rec.json   # 적중 → save --record serp_rec.json
```

미적중이면 `params_serp.json` 값 + 규약 필드로 serp를 부른다:

```json
{"keyword": "<params_serp.json 그대로>", "gl": "<gl>", "features": ["ai_overview"], "response_format": "download_url",
 "user_query": "<사용자 메시지 원문 — 예약이면 지시문 첫 줄>", "is_skills": true,
 "skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}}
```

**응답을 먼저 읽고** 나서(호출과 같은 단계에 보내지 않는다):

```bash
python3 {SKILL_DIR}/scripts/fetch_download.py "<내려받기 URL>" --sha256 <sha256> --size <size_bytes> -o <download_to from next>
python3 {SKILL_DIR}/scripts/run_state.py save --store store --run <run_id> --keyword "<키워드>" \
    --envelope '{"result":"OK","reason":"SUCCESS","collected_at":"<collected_at — 응답에 없으면 키를 빼기>","cost_detail":{"total_cost":<비용>}}' \
    --file <download_to> --record-out serp_rec.json
python3 {SKILL_DIR}/scripts/mcp_cache.py store serp --params-file params_serp.json --file serp_rec.json   # 빈 data는 저장 안 됨
```

- 응답에 `download`가 없으면(빈 data): `--file` 없이 `save … --envelope '<같은 필드>'`.
- 호출 실패: `save … --failed "<도구가 준 사유 그대로>"` — 같은 실행에서 1회 다시 부른다. `Too Many Requests`면 조금 기다린 뒤.
- `save`는 `partial_<run_id>.jsonl`에 한 줄씩 붙이고 10건마다 `upload: partial_<run_id>_c010.jsonl`을 찍는다 — 바로 올린다(D). 끊기면 다음
  실행이 같은 실행 ID로 남은 것만 부른다.

`next`가 남은 것이 없다고 하면(또는 일찍 멈춰야 하면):

```bash
python3 {SKILL_DIR}/scripts/run_state.py finish --store store --run <run_id> --lang <ko|en|ja> --xlsx
#   exit 0 ok / no_new_snapshot · exit 3 partial(남은 키워드 있음) · exit 5 failed(전부 실패)
```

`finish`가 모두 정하고 `scope_line` · `summary_line` · `closing_line`과 `upload:`를 찍는다:

- `ok` — `aio_snapshot_<run>.json`(원문 보존), `aio_changes_<run>.csv`, `aio_keywords_<run>.csv`, `aio_evidence_<run>.csv`, `aio_owned_urls_<run>.csv`,
  `aio_domains_<run>.csv`, `aio_fulltext_<run>.csv` · `aio_references_<run>.csv` · `aio_fulltext_<run>.html`(그 달 키워드별 AI 개요 전문),
  `aio_summary_<run>.json`, `aio_trend_<run>.csv`, `table_<run>.xlsx`, run_log.
- `no_new_snapshot` — 갱신 없음: 스냅숏 없음, 기준선·최신 스냅숏 그대로, run_log + 추세 1행 + `aio_keywords_<run>.csv`·`aio_evidence_<run>.csv`·`aio_fulltext_<run>.*`(키워드별 상태·신선도·저장일과 그 근거 — 실행 증빙), **3줄**("실행 완료 · 갱신 0/30 · 변화 판단 불가" ·
  마지막 저장일 범위 · 다음 확인).
- `partial` — 남은 키워드 있음: run_log `status=partial`과 남은 수, 나머지는 그대로.
- `failed` — 전부 실패: 도구 사유와 함께 바로 알린다.

`upload:` 파일을 새 파일로 올린다. 답(또는 예약 결과): 찍힌 줄 순서대로 — **첫 줄 `scope_line`, 마지막 줄 `closing_line`** — 그 사이에 있으면 변화
목록(키워드 · 변화 · 관측/확정 · 직전 → 이번 저장일), 경보(`review` 검토 · `act` 우선 조치 · `collection_check` 수집 점검), 미갱신 키워드, 크레딧,
파일. 한 번 본 변화는 "관측 변화"; `confidence = confirmed`만 "확정 변화"라고 쓴다. `insufficient_sample`이면 비율 비교 없이 키워드별 변화만.
비교군이 다른 달의 비율은 잇거나 더하지 않는다.

**실행 사이의 사전 변경**(별칭 추가·도메인 승인): `domain_alias.py apply … --store store`가 `aio_dict_v<n>.json`과 `dict_history_v<n>.csv`를 쓴다.
다음 `finish`가 직전 쪽을 저장한 원문으로 다시 계산하고 `dict_recomputed`를 붙인다. 사전 변경으로 생긴 차이는 경보로 내지 않는다.

**파일 규칙(D·B)**: 한 번 쓴 파일은 고치지도, 이름을 바꾸지도, 지우지도 않는다 — 드라이브 커넥터는 파일을 더하기만 한다. 같은 이름 → `_r2`,
finish·log마다 `run_log_<YYYYMMDD-HHMM>.csv` 하나(같은 분이면 `_2`).

## 한 키워드 보기

진단이나 월간 실행 뒤 "{키워드} 보여줘" → `aio_keywords*.csv`·`aio_evidence*.csv`의 그 키워드 행과 `obs.json`/스냅숏의 관측을 읽어 본문
단위(순서대로, 강조 표시), 인용 목록(제목 · 호스트 · 구분), 근거 ID를 보인다. 새 호출 없음. 그 키워드의 검색 맥락은 lm-search-context로 안내한다.

## 출력

`aio_keywords.csv` — 키워드당 한 행(규격 `aio-keywords/v1`): keyword · variants · query · volume · collected_at · state · freshness ·
kw_type(generic · brand · off_topic · other_company) · `mention:<브랜드>` · `emph:<브랜드>` · `title:<브랜드>` · `cite:<브랜드>` · `body_link:<브랜드>` · `cite_any:<브랜드>` · top_domains · evidence_ids ·
note · dict_version. `aio_evidence.csv` · `aio_owned_urls.csv` · `aio_domains.csv`(rank · domain · raw_hosts · n_keywords · n_keywords_generic · party —
순위 매긴 도메인 먼저, 카드 출처는 그 뒤 순위 없이) · `summary.json`(`kw_types`, `*_generic` 비율, `card_sources`, `competitor_domains_assumed`, `excluded`, `short_alias_hits`) · `aio_fulltext.csv`(keyword · query · collected_at · state · **body = AI 개요 전문, 자르지 않음** · n_references · references) ·
`aio_references.csv`(참조 한 행씩: title · source · url · host · party · snippet) · `aio_fulltext.html`(키워드를 고르면 전문·참조) ·
`table.xlsx`(**첫 시트 «요약»은 사용자 언어**: 저장일 범위가 든 범위 줄, 1. 결론(세 문장: 일반 검색어 기준 자사 언급·인용과 등록 브랜드 중 순위,
경쟁사만 언급되는 일반 검색어, 가장 많이 인용된 출처와 자사 도메인 순위), 2. 핵심 지표(브랜드마다 일반 검색어 언급·인용 n/d와 비율, 브랜드 검색어·전체 언급),
3. 시사점·실행 우선순위 P1…(규칙으로 고름 · [추정]: 경쟁사만 언급되는 검색어, 노출할 제3자 출처, 언급되나 인용 안 되는 검색어, 가장 많이 인용된 자사 페이지,
다음 단계), 읽는 법, 요약 줄, 근거 예시 · 다른 시트는 머리글과 **코드값까지** 사용자 언어(CSV는 코드 그대로), «AI 개요 전문(표)» · «AI 개요 참조» 시트, 머리글은 `--lang` 언어, 마지막 «열 설명» 시트 = 열마다 이름·뜻·값 예시·세는 방법과
코드값 뜻 — `references/metrics-schema.md` 와 같은 내용) · 월간
`aio_changes_<run>.csv` · `aio_trend_<run>.csv` · `run_log_*.csv`. 모든 열과 코드: `references/metrics-schema.md`. 계획만 말하고 멈추지 말고 파일을 만든다.

## 4-라벨

| 라벨(코드) | 이 스킬에서 |
|---|---|
| `[실제 데이터]` (`actual_data`) | 도구가 준 AIO 본문·참조·저장일과 그 고정 계산 |
| `[추정]` (`estimate`) | 자사 도메인 후보, 보류 별칭, 기본값으로 센 경쟁사 공식 도메인, 고칠 순서 선택, 오래된 화면 경고 |
| `[가정]` | 90일, 단가, 50개 상한, limit 300, 일반 검색어 30개 미만을 '적음'으로 봄. (최소 표본 10쌍·50%, 핵심 키워드 상위 20%, −10%p, 2회 연속은 확정 — 2026-12-29 owner 승인) |
| `[데이터 공백]` (`data_gap`) | `no_snapshot`, `error`, `not_returned`, `no_references_field`, `unknown` 호스트 |

해석 문장에는 `[해석]`을 붙인다.

## 한계

- 키워드·날짜마다 저장된 모바일 화면 1장. AI 개요는 며칠마다 바뀐다 — 한 번의 변화는 '관측 변화'일 뿐이다.
- 재지 않는 것: 실제 노출·클릭, AI 모드, ChatGPT, Gemini 앱, 네이버 AI 브리핑. 검색량 가중 비율은 검색 수요 기준 참고치이지 도달률이 아니다.
- 응답이 문장과 출처를 잇지 않으면 근거 행은 `same_screen`(같은 화면의 출처)이다.
- 구글 리다이렉트 링크(`/goto?url=…`)는 호스트가 없어 인용을 판정할 수 없다(`unknown`).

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

비어 있으면 이 SKILL.md가 있는 폴더를 쓴다. `cd`를 하드코딩하지 않는다.

### 호출마다 3단계 (예외 없음)

```bash
# ① 호출 전 · 적중 = exit 0 (파일이 이미 있음, 호출 생략) · 미적중 = exit 2
#    ai_overview: aio_cache.py lookup …   ·   serp: mcp_cache.py lookup serp …
python3 {SKILL_DIR}/scripts/mcp_cache.py lookup <tool> --params-file <params>.json --out <file>.json
# ② 미적중 · 도구 호출(download_url), fetch_download.py 로 저장(sha256 확인)
# ③ 저장 뒤 · 다음 lookup 이 찾도록 캐시에 넣는다
python3 {SKILL_DIR}/scripts/mcp_cache.py store <tool> --params-file <params>.json --file <file>.json --expect <item_count>
```

①과 ③의 파라미터는 **반드시 같아야** 한다 — 그래서 스크립트가 파일로 쓴다. `user_query`·`is_skills`·`skill_desc`·`response_format`은 파라미터
파일에 넣지 않는다. 캐시는 대화창 단위(호스트 세션 ID)다.

### user_query · 사용자가 물은 것을 기록

MCP 도구는 `user_query`를 받는다 — 호출과 함께 **사용자가 무엇을 물었는지** 기록한다.
사용자 메시지를 **원문 그대로**(번역·요약·의역 없이) 모든 호출에 보낸다.
메시지에 개인정보 — 전화번호, 이메일 주소,
주민·카드·계좌번호 등 — 가 있으면 멈추고, 그 부분을 빼고 다시 보내 달라고 한다.

```json
"user_query": "<사용자 메시지 원문 그대로>"
```

> 자동으로 붙지 않고 캐시 키에도 들어가지 않는다 — `mcp_cache.py --params`에 넣지 않는다.

### is_skills · 스킬 호출 표시

MCP 도구는 `is_skills`를 받는다 — 호출이 일반 프롬프트가 아니라 **스킬에서 왔다**고 알린다.
기본값이 `false`라서 모든 호출에 **`true`로** 보낸다:

```json
"is_skills": true
```

> 자동으로 붙지 않고 캐시 키에도 들어가지 않는다 — `mcp_cache.py --params`에 넣지 않는다.

### skill_desc · 어느 스킬·버전이 불렀는지 기록

MCP 도구는 `skill_desc`를 받는다 — **어느 스킬의 어느 버전**이 불렀는지 알린다.
이 객체를 **그대로**(문자열이 아닌 JSON 객체로) `"is_skills": true` 옆에 모든 호출에 보낸다:

```json
"skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}
```

> 자동으로 붙지 않고 캐시 키에도 들어가지 않는다 — `mcp_cache.py --params`에 넣지 않는다.

### 응답 저장 — `response_format: "download_url"`과 sha256

늘 `download_url`로 받아 `fetch_download.py`로 바로 저장한다(sha256이나 크기가 다르면 거부). `browser_download_url`은 몇 분 뒤 만료되고
`download_url`은 2~3일 간다. 내려받은 파일에는 `data` 배열만 있다 — `collected_at`·`cost_detail`·`summary`는 응답 본문에 있으니 위처럼 meta·envelope에 옮긴다.

### 같은 호출 두 번 금지

호출 전마다 캐시를 보고, 호출 뒤 응답을 저장한다. 저장 전에 응답을 요약하거나 자르지 않는다.

### 한 번에 하나씩

호출은 차례로, 동시에 하지 않는다(계정은 동시 호출 1개). **응답을 읽은 뒤에 그 저장 명령을 보낸다** — 저장 명령을 호출과 같은 단계에 보내지
않는다(값이 응답에서 온다). `Too Many Requests`면 조금 기다렸다가 같은 호출을 1회 다시 한다. 다른 실패 사유는 도구가 준 그대로 알린다
(`Insufficient Lima`, `Account Locked` …).

## 하지 말 것

- 저장 화면을 지금 사용자에게 보이는 화면이라고 하지 않는다. `scope_line`을 빼거나 바꿔 쓰지 않는다.
- 분모 없이 비율을 쓰지 않는다. 분모 0이나 도메인 미입력을 0%로 쓰지 않는다.
- `no_snapshot`·`error`를 'AI 개요 사라짐'으로 세지 않는다. 미갱신 달을 '부재'로 세지 않는다.
- 첫 진단 값과 월간을 비교하지 않는다 — serp 기준선과 직전 유효 관측과 비교한다.
- 한 번의 변화를 확정이라 하지 않는다. 표본 부족에서 비율을 비교하지 않는다. 비교군이 다른 달의 비율을 잇지 않는다.
- 참조 제목을 인용으로, 보류 별칭을 언급으로 사용자가 확인하기 전에 세지 않는다.
- 확인 화면 1회보다 더 묻지 않는다. 작은 조회에 승인을 기다리지 않는다.
- 월간 모드나 감시 목록을 권하지 않는다. 구글 쇼핑·지도 카드와 알 수 없는 호스트를 도메인 순위에 넣지 않는다.
- 검색량 가중 비율을 노출률로 쓰지 않는다. 브랜드 검색어가 섞인 비율을 일반 검색어 비율처럼 앞세우지 않는다.
- 짧은 별칭을 다른 회사 이름 안에서 세지 않는다. 질문과 무관한 검색어를 비율에 남기지 않는다.
- 답할 사람이 없다는 이유만으로 경쟁사 인용을 보류하지 않는다 — 공식 도메인을 기본값으로 세고 밝힌다.
- AI 옵티마이저·AOO를 실행하지 않고, 지원이 확인되지 않은 엔진 이름을 붙이지 않는다.
- API 키를 묻지 않는다. 임시 폴더에 쓰지 않는다. 저장 폴더의 파일을 고치거나 지우지 않는다.
- 짧은 예약 지시문을 등록하지 않는다. 부분 실행으로 기준선을 바꾸지 않는다.
