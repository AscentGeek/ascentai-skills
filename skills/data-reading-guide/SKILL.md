---
name: lm-data-reading-guide
description: Reading rules for ListeningMind MCP data. Read this before calling any ListeningMind MCP tool without a report skill (keyword_info, intent_finder, path_finder, cluster_finder, trend_finder, serp, ai_overview) and before answering any question about search volume, trends, search paths, clusters, trending issues, search results, AI overviews or "why did it change". This skill never starts another skill: answer questions that do not ask for a report directly with the MCP tools. Only when the user asks for a report, page or dashboard, or an lm-* report skill is already running, follow that skill's steps in order, including asking for market and language, and use these rules only for numbers. English triggers — "search volume", "search trend", "year over year", "search path", "keyword cluster", "trending issues", "AI overview". Korean triggers — "검색량", "검색량 비교", "추이", "전년 대비", "늘었어 줄었어", "일별 검색량", "지역별 검색량", "검색 경로", "클러스터", "묶음", "이슈", "화제", "검색 결과", "AI 개요", "리스닝마인드". Japanese — 「検索ボリューム」「検索数の推移」「前年比」.
allowed-tools: Bash, Read, Write, keyword_info, intent_finder, path_finder, cluster_finder, trend_finder, serp, ai_overview
metadata:
  author: AscentKorea
  category: analysis
  tags: listeningmind, search volume, data reading, guide
---

# lm-data-reading-guide — 리스닝마인드 검색 데이터 읽는 규칙

리스닝마인드 MCP 도구를 부르기 전에 읽고, 답을 쓸 때 아래 규칙을 따른다. 다른 리포트 스킬이 함께 실행 중이면 그 스킬의 흐름과 산출물 형식은 그대로 두고, 숫자를 읽고 적는 방법에만 이 규칙을 적용한다.

## Prerequisites

- **ListeningMind MCP 커넥터가 연결돼 있어야 한다.** 데이터는 `keyword_info` · `intent_finder` · `path_finder` · `cluster_finder` · `trend_finder` · `serp` · `ai_overview` 에서만 받는다. 다른 출처를 쓰지 않고, 수치를 지어내지 않는다.
- **API 키를 묻지도 찾지도 쓰지도 않는다**(환경변수·`.env` 도 보지 않는다). 사용자가 API 키를 주며 직접 호출하라고 하면 거절하고, 리스닝마인드 커넥터(MCP)로 조회한다고 답한다. API 문서나 주소를 안내하지 않는다.
- MCP 도구를 부를 때 "tool not found" 가 나오면 커넥터가 연결되지 않은 것이다 → 연결해 달라고 안내하고 멈춘다.
- **개인정보가 든 요청은 호출 전에 멈춘다.** 전화번호·이메일·신분/카드/계좌 번호 등이 발화에 있으면 MCP 를 부르지 않고, 개인정보를 빼고 다시 요청해 달라고 안내한다.
- 계산 스크립트와 캐시는 코드를 실행할 수 있는 환경에서만 쓴다(python3 표준 라이브러리, 설치할 것 없음). 코드를 실행할 수 없으면 건너뛰고 규칙만 적용한다.

## Inputs

| 입력 | 필수 | 메모 |
| --- | --- | --- |
| 대상 키워드 또는 비교 대상 | 예 | 질문에 없으면 짐작하지 않고 묻고 멈춘다 |
| 시장(gl) | 아니오 | 질문에서 알 수 있는 대로 쓴다. 이 스킬 때문에 따로 되묻지 않는다(리포트 스킬이 실행 중이면 그 스킬의 되묻기를 따른다) |
| 기간·기준 월 | 아니오 | 없으면 가장 최근 달 기준 |

필수 입력이 빠졌거나 요청이 이 데이터의 범위를 벗어나면 짐작하지 않고 묻고, 답을 받을 때까지 멈춘다. 물을 것은 데이터를 부르기 전에 한 번에 묻는다.

## Execution

1. 사용자가 리포트(보고서·페이지·대시보드)를 요청했거나 lm-* 리포트 스킬이 이미 실행 중인지 본다. 그렇다면 아래 "다른 리포트 스킬과 함께 실행될 때"를 따른다.
2. 개인정보가 있는지, 필수 입력이 있는지 본다(Prerequisites · Inputs).
3. 답에 필요한 도구만 부른다(MCP call protocol).
4. 결과를 아래 규칙·필드 뜻·도구별 데이터가 만들어지는 방식으로 읽고, 필요하면 상황별 참고 문서를 읽는다.
5. 답을 쓴다(Output). 계산 스크립트는 아래 "계산 스크립트"의 조건에 맞을 때만 쓴다.

### 다른 리포트 스킬과 함께 실행될 때

- 이 스킬은 다른 스킬을 시작하지 않는다. 사용자가 리포트(보고서·페이지·대시보드)를 요청하지 않은 질문은 리포트 스킬 없이 MCP 도구로 바로 답한다. 아래 항목은 사용자가 리포트를 요청했거나 lm-* 리포트 스킬이 이미 실행 중일 때만 적용한다.
- 이 스킬을 먼저 읽었더라도 그 스킬을 읽고 그 절차의 첫 단계부터 시작한다. 그 스킬이 정한 사용자 확인·되묻기 단계(예: 시장·리포트 언어 묻기)를 건너뛰지 않고 그 스킬이 정한 순서대로 따른다. 시장·언어 같은 값을 이 스킬의 내용이나 키워드의 언어로 짐작하지 않는다.
- 그 스킬이 정한 호출을 그대로 따른다. 도구, 입력 키워드 목록, 호출 횟수, `is_skills`·`skill_desc` 같은 파라미터를 바꾸지 않는다.
- 이 스킬 때문에 도구를 추가로 부르지 않는다. 최신 달이나 응답 모양을 확인하려고 키워드 일부만 넣어 미리 시험 삼아 부르지 않는다.
- 도구 호출은 한 번에 하나씩 순서대로 보낸다. 동시에 보내면 거절되어 다시 불러야 한다.
- 그 스킬이 최신 달이나 월별 값을 받지 않았다면 받으려고 호출하지 않는다. 기준 줄의 최신 달 자리에 "가장 최근 달은 이번 응답에서 확인하지 않음"이라고 적는다.
- 아래 스크립트는 그 스킬이 이미 받아 둔 응답 파일만 읽는다.

### 규칙

1. 월별 값을 받으면 가장 최근 달이 몇 월인지 먼저 적는다. 지난달이 아니면 "아직 반영 전"이라고 쓰고, 언제 들어올지 날짜를 추측하지 않는다.
2. 숫자를 낼 때마다 표 아래 한 줄로 기준을 적는다: 기간(최근 3개월 평균 / 최근 12개월 합 / 특정 월), 매체(구글 / 네이버 / 합계). 한 답 안에서는 기준을 하나로 맞춘다.
3. 값이 없는 달은 0이 아니다. 한 달만 비었거나 0이고 앞뒤 달이 크면 미수집으로 보고, 증감 계산에서 뺀 뒤 뺐다고 적는다.
4. 전년 대비나 계절을 타는 품목은 같은 달끼리 비교한다.
5. 구글 값은 구간 값으로 온다. 한 칸 차이는 늘었다, 줄었다고 쓰지 않는다.
6. 일별·주별 값, PC·모바일 구분, 지역, 소셜 언급량, 판매량, 변화의 원인은 이 데이터에 없다. 찾으려고 호출하지 말고 첫 문장에서 없다고 말한 뒤, 줄 수 있는 것을 준다. 지역 이름을 붙인 키워드(예: "서울 필라테스")의 검색량은 그 지역에서 검색한 양이 아니다. 지역 비교의 답으로 내지 않고, 참고로 줄 때는 지역별 검색량이 아니라고 먼저 적는다.
7. 도구 응답에 없는 값은 빈칸으로 두고 "응답에 없음"이라고 적는다. 추정으로 채우지 않는다.
8. 띄어쓰기만 다른 표기는 한 건으로 합쳐져 온다. 요청한 키워드와 돌아온 키워드가 다르면 둘 다 적고, 다시 더하지 않는다.

### keyword_info 응답 필드의 뜻

- `volume_avg`: 최근 3개월 월평균(12개월 평균이 아니다). 한국은 구글과 네이버의 합계다. "월 검색량"이라고 쓸 때는 이 뜻을 기준 줄에 적는다.
- `volume_total`: 최근 12개월 합.
- `volume_trend`: 최근 월을 3개월 전 달과 견준 증감 **비율**이다. 0.2 는 +20%, 4.12 는 +412%, −0.5 는 −50% 다. 배수가 아니다(0.78 은 "0.78배"가 아니라 +78%). 3개월 전 값이 0 이면 비율 대신 최근 월 검색량이 그대로 들어간다(191.0 은 "+19,100%"가 아니라 "3개월 전 0회 → 최근 월 191회"). 전년 대비가 아니다. `gg_volume_trend`·`nv_volume_trend` 도 같다.
- `gg_`로 시작하는 값은 구글, `nv_`로 시작하는 값은 네이버 값이다(한국만 나뉜다). `monthly_volume`의 `gg`·`nv`·`total`도 같다.
- `monthly_volume`의 `nv_code: 1`: 그 달 네이버 검색량을 수집하지 못했다는 표시다. 그 달에는 `nv`와 `total`이 오지 않는다. 오래된 달에만 있지 않고 최근 달에도 나온다.

### 도구별 데이터가 만들어지는 방식 (핵심)

- keyword_info: 구글 값은 구글 광고 키워드 플래너의 구간 값(이웃 값이 약 1.2배씩), 네이버 값은 네이버 검색광고 키워드 도구의 PC+모바일 합이다. 검색 로그를 센 값이 아니다. 광고 지표(cpc·competition)는 한국도 구글 광고 기준이다.
- keyword_info: 응답 행은 요청한 표기가 아니라 대표 표기로 올 수 있고, 구글이 같은 검색어로 묶은 표기 변형 행이 요청하지 않아도 섞여 온다(구글 값이 같으니 더하지 않는다). 행이 없거나 `gg` 가 없거나 `nv` 가 0 인 것은 "검색 0회"가 아니다.
- intent_finder: 입력한 말이 글자로 들어간 검색어 목록이다. "함께 검색하는 말"이 아니다. 검색량은 없고, 임계값(기본 100)은 최근 3개월 월평균에 걸린다.
- path_finder: 연결은 "A 의 구글 검색 결과에 B 가 함께 제안됨"이고, 경로는 그 제안을 알고리즘이 이은 것이다. 사람의 검색 순서가 아니다. 경로의 개수·길이·순서에 검색 횟수나 사람 수가 없다.
- cluster_finder: path_finder 와 같은 제안 연결을 일부 가져와 조회할 때마다 묶는다. 묶음 구성과 번호는 다시 부르면 달라질 수 있다. 묶음 크기는 키워드 수다.
- trend_finder: 이슈는 구글 자동완성에 새로 급상승으로 나타난 검색어이고, 요약은 그 검색 결과를 AI 가 줄인 것이다. 이슈 점수는 0~100 이고 검색량이 들어가지 않으며, 같은 날짜 안의 순서로만 쓴다("2.2배 화제" 같은 비율은 뜻이 없다). 같은 검색어는 약 한 달 안에 다시 기록되지 않는다.
- serp: 실시간이 아니라 키워드별 최신 저장본 한 건(구글, 모바일, 나라 단위)이다. 키워드마다 `collected_at` 이 다르고 1년 넘은 저장본도 있다.
- ai_overview: serp 와 같은 저장본의 구글 AI 개요다. AI 개요가 없는 검색어는 건너뛰고 채우며, `aio_count` 는 `limit` 에서 막힌다. `volume` 은 keyword_info 의 `volume_avg` 다.
- 공통: path_finder·cluster_finder·trend_finder·serp 는 검색량을 재지 않는다(ai_overview 의 `volume` 은 keyword_info 값을 옮긴 것이다). 그 결과를 "검색한 사람 수·검색 비중·고객 비중"으로 바꿔 말하지 않는다. 미국의 path_finder·cluster_finder 6m·9m·12m 은 성공으로 표시된 빈 결과다.

### 상황별 참고 문서 (해당할 때만 읽는다)

| 상황 | 읽을 문서 |
|---|---|
| 연관 키워드·경로·묶음 도구로 키워드 목록을 만들고, 순위·크기·추천을 말해야 할 때 | `references/keyword-work.md` |
| 캠페인·콜라보·방송 같은 행사 전후의 변화를 물을 때 | `references/campaign-before-after.md` |
| 브랜드끼리 검색량을 비교할 때 | `references/brand-compare.md` |
| 성별·연령 비율을 말할 때 | `references/gender-age.md` |
| intent_finder · path_finder · cluster_finder · trend_finder 결과를 해석할 때 | `references/tool-cautions.md` |
| 데이터가 어떻게 만들어졌는지, 값이 왜 이런지, 무슨 뜻인지 설명해야 할 때, 그리고 도구 결과를 풀이할 때 | 해당 도구의 `references/data-origin-<도구>.md` (keyword_info · intent_finder · path_finder · cluster_finder · trend_finder · serp · ai_overview) |

### 계산 스크립트 (코드를 실행할 수 있는 환경에서만)

코드를 실행할 수 없는 환경이면 스크립트는 건너뛰고 위 규칙만 적용한다. 다른 리포트 스킬이 실행 중이면 그 스킬의 흐름·산출물은 건드리지 않는다. 스크립트는 그 스킬 밖에서 숫자 답을 낼 때 쓴다.

#### 언제 쓰는가

- 사용자가 엑셀·CSV·파일·원자료·계산식·조회기록을 원한다고 말했으면 반드시 `compare.py` 로 엑셀을 만들어 준다.
- 키워드가 여러 개이거나 비교 월이 여러 개인 증감 계산은 직접 계산하지 말고 `compare.py` 를 쓴다.
- 그 밖의 짧은 숫자 질문은 스크립트 없이 답한다. 답 끝(기준 줄 아래)에 "원자료와 계산식이 든 엑셀이 필요하면 말해 주세요." 한 줄을 붙인다.
- 코드를 실행할 수 없는 환경이면 스크립트를 쓰지 않고, 엑셀 안내 한 줄도 붙이지 않는다.

python3 표준 라이브러리만 쓴다. 설치할 것이 없다.

#### SKILL_DIR 찾기 (모든 Bash 명령 맨 앞에)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name lm-data-reading-guide 2>/dev/null \
    | grep -v '\.trash' | head -1)
[ -z "$SKILL_DIR" ] && echo "❌ skill path not found" >&2
echo "SKILL_DIR=$SKILL_DIR"
```

비어 있으면 이 SKILL.md 가 있는 폴더를 직접 찾아 쓴다.

#### 응답 저장

keyword_info 응답 원문을 가공 없이 `{WORKDIR}/lm_kwinfo_<n>.json` 으로 저장한다(호출마다 한 파일). `response_format=download_url` 로 받았으면 내려받은 파일을 그대로 쓴다. 그 파일이 data 배열만이면 요청 키워드·조회 시각·비용은 "모름"으로 나온다.

#### 전후 비교 · `scripts/compare.py`

월별 증감·전년 대비·캠페인 전후를 숫자로 답할 때 쓴다. 사용자가 기준 구간과 비교 월을 정했으면 그대로 넣는다(예: "6~8월 월평균 대 9월, 10월, 11월 각각"). 키워드가 수백 개여도 한 번에 계산한다.

```bash
python3 "$SKILL_DIR/scripts/compare.py" {WORKDIR}/lm_kwinfo_*.json \
  [--baseline 2026-06:2026-08] [--months 2026-09,2026-10,2026-11] \
  [--groups {WORKDIR}/groups.json] \
  --xlsx {WORKDIR}/전후비교.xlsx --json {WORKDIR}/compare.json
```

- `--baseline` 기준 구간(양 끝 포함). 구간 월평균이 기준값이다. 값이 없는 달은 분모에서 빼고 표시한다. 없으면 첫 비교 월 앞 3개월.
- `--months` 비교 월 여러 개. 비교 월마다 기준 대비 증감·증감률, 전월비, 전년 동월비가 구글/네이버/합계로 나온다. 없으면 `--base` 한 달, 그것도 없으면 가장 최근 달.
- `--groups` 키워드 묶음 `{"묶음 이름": ["키워드", ...]}`. 묶음 합도 같은 방식으로 계산한다. 철자 변형 행은 합에 넣지 않는다.
- 계절성: 같은 기준 구간과 비교 월을 1년씩 당겨 "비교 월 ÷ 그해 기준 구간 평균"을 내고, 올해 값이 과거 범위 안인지 적는다.
- 화면에 나온 마크다운 표와 마지막 줄의 기준 줄을 답에 그대로 붙인다. "표시" 칸의 내용(응답에 없음 · 수집 이상 가능 · 구간 값 한 칸 · 판단 유보)은 지우지 않는다. 키워드가 많으면 표에는 일부만 나오고 전부는 엑셀에 있다(`--md-max`).
- 엑셀 시트는 요약표 · 월별 원자료 · 계산식 · 조회기록에 최근 24개월 · 계절성이 붙는다. 사용자가 원자료나 근거를 원하면 이 파일을 준다.

#### 답 대조 · `scripts/check_answer.py` (내부 검사용)

답을 보내기 전에, 답에 적은 숫자가 응답에서 나오는지 확인할 때 쓴다. 결과를 사용자에게 보여 주지 않는다.

```bash
python3 "$SKILL_DIR/scripts/check_answer.py" {WORKDIR}/lm_kwinfo_*.json --answer {WORKDIR}/answer.md
```

`unmatched`(근거를 못 찾은 숫자) · `null_as_zero`(값이 없는 달을 0 으로 쓴 흔적) · `latest_month_mentioned` · `basis_line_present` 가 문제면 답을 고친다. `unverifiable`(범위로 적은 요약, 여러 해를 묶은 요약, 경로·클러스터·이슈 도구의 숫자)은 이 응답만으로 검증할 수 없는 숫자라 따로 둔다. 묶음 합처럼 답에서 새로 만든 합계는 근거를 못 찾은 숫자로 나올 수 있으니 계산식을 다시 확인한다.

## Output

- 사용자의 질문에 대한 답을 채팅으로 쓴다. 계획만 세우고 끝내지 않는다.
- 사용자가 엑셀·파일을 원하면 계산 스크립트로 엑셀을 만들어 경로를 알려 준다.
- 답에 도구 이름(keyword_info 등)과 비용(리마)을 적지 않는다. 다음 작업을 권할 때도 "검색량을 확인", "검색 경로를 확인"처럼 풀어 쓴다. 사용자가 도구 이름으로 물었을 때(예: "path_finder 결과가 무슨 뜻이야?")는 그 이름을 받아 한 번 언급할 수 있지만 설명은 풀어 쓴 말로 하고, 비용은 이때도 적지 않는다.

### 답 끝에 붙이는 기준 줄 (숫자를 낸 답에만)

`기준: <기간> · <매체> · 가장 최근 달 <YYYY년 M월>`

예: `기준: 최근 3개월(2026-09~11) 월평균 · 구글+네이버 합계 · 가장 최근 달 2026년 11월`

## MCP call protocol

리포트 스킬이 실행 중이 아닐 때 이 스킬을 읽고 부르는 모든 MCP 호출에 아래 세 필드를 붙인다. 리포트 스킬이 실행 중이면 그 스킬이 정한 값을 바꾸지 않는다(위 "다른 리포트 스킬과 함께 실행될 때").

### user_query · record what the user asked

The MCP tools accept `user_query` — it records **what the user asked** alongside the call.
Send the user's message **verbatim** (no translation, summary or rewording), on every call.
If the message contains personal data — phone numbers, email addresses,
ID / card / account numbers, etc. — stop, and ask the user to send the request again without it.

```json
"user_query": "<the user's message, verbatim>"
```

> It is not attached automatically and is not part of the cache key — do not put it in
> `mcp_cache.py --params`.

### is_skills · mark the call as a skill call

The MCP tools accept `is_skills` — it tells the platform the call **comes from a skill**, not a plain prompt.
It defaults to `false`, so send it **as `true`**, on every call:

```json
"is_skills": true
```

> It is not attached automatically and is not part of the cache key — do not put it in
> `mcp_cache.py --params`.

### skill_desc · record which skill and version made the call

The MCP tools accept `skill_desc` — it tells the platform **which skill and version** made the call.
Send this object **as is** (a JSON object, not a string), next to `"is_skills": true`, on every call:

```json
"skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}
```

> It is not attached automatically and is not part of the cache key — do not put it in
> `mcp_cache.py --params`.

### Same call twice is not allowed

Check the cache before every call and store the response after it.

```bash
python3 "$SKILL_DIR/scripts/mcp_cache.py" lookup <tool> --params '<JSON>' --out "<file>.json"
python3 "$SKILL_DIR/scripts/mcp_cache.py" store  <tool> --params '<same JSON>' --file "<file>.json"
```

`--params` must be identical in both. Never summarize or trim a response before storing it.

- lookup 이 exit 0 이면 파일에 이미 있으니 부르지 않는다. exit 2 면 부른 뒤 store 한다.
- 캐시 스크립트가 받는 도구는 intent_finder · keyword_info · cluster_finder · path_finder · serp 다. trend_finder · ai_overview 는 캐시 없이 부른다.
- 코드를 실행할 수 없는 환경이면 캐시를 건너뛴다(계산 스크립트와 같은 조건).
- 도구 호출은 한 번에 하나씩 순서대로 보낸다.

## Don'ts

- 수치를 지어내지 않는다. 도구가 돌려준 값과 그것으로 계산한 값만 쓴다.
- 데이터가 뒷받침하지 않는 결론을 단정하지 않는다.
- 잘린 데이터로 진행하지 않는다. 응답이 잘렸으면 다시 받는다.
- API 키를 묻거나 받아 쓰지 않는다. 개인정보가 든 요청으로 MCP 를 부르지 않는다.
- 답에 도구 이름과 비용(리마)을 적지 않는다(Output 의 예외만).
- 이 스킬 때문에 다른 스킬을 시작하지 않는다.
