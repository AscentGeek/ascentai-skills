---
name: lm-search-cluster
description: >-
  Search Cluster 분석 · 한 키워드(시드)와 함께 검색되는 키워드를 ListeningMind MCP(cluster_finder · keyword_info · serp)로
  클러스터(함께 검색되는 묶음)로 나눠, 짧은 요약과 마케팅 관점의 할 일, 그리고 클러스터 맵 페이지를 만든다. 사용자는 맵에서
  클러스터를 고르고, 페이지 안에서 바로 그 클러스터의 검색 목적을 SERP(AI 개요 + 검색 결과 1~3위) 근거로 분석·저장한다.
  "서치 클러스터", "Search Cluster 분석", "검색 클러스터 맵", "클러스터 맵", "함께 검색되는 키워드 묶음", "이 키워드랑 같이 뭘 검색해?",
  "클러스터별 검색 목적", "클러스터 분석해줘" 같은 요청, 영어("search cluster analysis", "search cluster map", "co-search clusters") ·
  일본어(「検索クラスタ分析」「検索クラスタマップ」「一緒に検索されるキーワード」)로 물을 때 반드시 사용한다.
  카드형 클러스터 지형 리포트(허브 요약 표 · From→To 흐름)만 원하면 lm-clusterfinder-report를 쓴다.
allowed-tools: Bash, Read, Write, cluster_finder, keyword_info, serp
metadata:
  author: AscentKorea
  category: output
  tags: report, search cluster, search intent, serp
---

# lm-search-cluster — Search Cluster 분석

한 키워드와 함께 검색되는 키워드는 서로 다른 목적을 가진 여러 무리로 나뉜다. 이 스킬은 **시드**와 함께 검색되는
키워드 그래프를 클러스터(같은 사람들이 함께 검색하는 묶음)로 보여 주고, 클러스터마다 SERP 근거와 함께 검색 목적을 해석한다.
데이터를 가져오는 방법은 lm-clusterfinder-report를, 구동 방식(짧은 결과물 + 맵 + 페이지 안 분석 · 실행 도구별 HTML)은 lm-search-context를 따른다.

## 전제 조건

- **ListeningMind MCP 커넥터가 연결돼 있어야 한다** — 데이터는 `cluster_finder` · `keyword_info` · `serp`
  세 도구에서만 온다. 도구 호출이 "tool not found"로 실패하면 커넥터 연결을 요청하고 멈춘다.
- python3(표준 라이브러리)만 쓴다. pip 설치가 필요 없다.
- **API 키를 묻지 않는다.** 사용자가 API 키를 주어도 쓰지 않는다. **데이터를 지어내지 않는다.**
- 요청에 개인정보(전화번호 · 이메일 · 신분증·카드·계좌 번호 등)가 있으면 MCP를 부르기 전에 멈추고 다시 요청받는다(아래 「user_query」).

## 실행

요청이 들어오면 **먼저 `references/workflow.md`를 Read**하고 Step 0부터 순서대로 실행한다.
`{SKILL_DIR}`는 이 SKILL.md가 있는 폴더의 절대 경로다.

## 무엇을 만드나

- **현재 시점 하나만** 본다. 과거와의 비교는 하지 않는다.
- 결과물은 내용을 적게: **요약(2~3문장) + 마케팅 관점에서 할 일(3~5개) + 클러스터 맵**. 클러스터 이름은 페이지에서 바꿀 수 있다(문자 A·B…는 그대로). 그 아래 **키워드 상세 표**(검색량 조회 키워드의 월 평균 · 연간 · 증감률 · 12개월 트렌드 · CPC · 광고 경쟁도 · 인텐트)가 붙고, 섹션마다 접을 수 있다.
- `cluster_finder`는 **한 번에 최대치(limit 10,000)** 로 받는다. limit을 올려도 비용은 같고, 그래프에 없는 관계가 생기지는 않는다.
- 검색량은 `keyword_info`로 그래프의 **키워드를 모두** 조회한다. 한 번에 최대 1,000개라 **1,000개마다 1회씩, 한 번에 하나씩 차례로** 부른다
  (`scl.py enrich-plan`이 묶음을 만든다 · 시드 · 허브 · 클러스터 상위 키워드가 첫 묶음에 먼저 들어간다).
  키워드 배열은 파일 내용을 그대로 붙여 넣고, 묶음마다 `scl.py check-sent`로 응답에 빠진 키워드가 없는지 확인해 빠진 것만 다시 부른다.
- **클러스터 맵은 덩어리 지도**로 그린다(「클러스터 파인더 Test 1123」 실험실 화면 형태): 클러스터 하나 = 색 덩어리 하나.
  ① 클러스터 안을 ForceAtlas2(gravity 0.65 · strongGravity · scalingRatio 10)로 배치한 뒤, 중심에서의 순위로 원 안을 고르게 펴서(각도 유지) 허브 둘레의 고리 대신 꽉 찬 덩어리로 만든다
  ② 덩어리를 원으로 보고 연결 수로 당기며 거의 붙도록 촘촘히 놓는다(시드 클러스터는 가운데). 같은 클러스터 선은 점 위에 어둡게 그려 허브의 별 모양이 보이고,
  클러스터 이름은 덩어리 가운데에 클러스터 색으로 쓴다. 시드에 따로 테두리를 두르지 않는다.
  맵 머리 「클러스터 크기」로 덩어리 크기와 목록 순서를 **키워드 수**(기본) 또는 **검색량**(조회한 키워드의 합, 면적 ∝ √검색량)으로 바꿔 볼 수 있다.
  「선택한 클러스터만 크게」를 켜고 클러스터를 고르면 그 클러스터만 화면에 맞춰 확대하고, 다른 클러스터와 클러스터 밖으로 나가는 선은 그리지 않는다.
- **주 기능은 맵에서 클러스터를 골라 분석하는 것**이다. 키워드나 클러스터(오른쪽 목록)를 누르면 그 클러스터가 선택되고,
  「클러스터 분석」을 누르면 페이지가 허브와 검색량 상위 키워드(최대 5개)의 SERP를 불러와 **사용자의 Claude로 바로 분석**해 보여 준다.
  맵 아래 「질문·클러스터 분석」 채팅에서 클러스터 데이터에 대해 바로 질문할 수도 있다. 분석 결과는 「저장된 분석」에 남아 다시 볼 수 있고, 채팅에는 지금 대화만 보인다.
  질문 답은 두 가지다: **빠른 답**(페이지 안 Claude가 필요하면 `serp`를 직접 조회 · 질문당 새 키워드 최대 3번 · 0.1 Lima씩)과
  **깊은 답**(「대화창에서 웹검색으로 묻기」로 요청문을 복사 → 옆 대화창의 Claude가 웹검색으로 답하고 같은 답을 이 아티팩트 저장소 `deepAsk/<요청 ID>`에 db_write → 페이지가 받아 보여 줌).
- **실행 도구에 맞춰 HTML을 만든다** (`render --host`, workflow.md Step 0·6·7):
  - `claude` · Claude.ai에 게시하면 페이지가 사용자의 Claude와 ListeningMind 커넥터로 클러스터 분석·질문에 바로 답하고 저장한다.
  - `chatgpt` · 페이지가 LLM을 직접 부를 수 없으므로, 「클러스터 분석 요청 복사」와 질문 입력이 클러스터 데이터를 담은 **요청문을 복사**하고
    사용자는 ChatGPT 대화창에 붙여 넣는다(SERP는 ChatGPT에 연결된 ListeningMind 커넥터가 조회). Claude 연결 안내·저장 기능은 나오지 않는다.
- 필수 기능 목록은 `references/report-features.md`, 확인은 `scripts/check_report.py`.

## 실행 도구 (HOST) · 묻지 않고 스스로 정한다

이 스킬을 실행하는 당신이 어떤 LLM 도구인지가 HOST다. Claude(claude.ai · Claude Code 등)면 `claude`, ChatGPT면 `chatgpt`.
사용자에게 묻지 않는다. Step 6 `render`에 `--host`로 반드시 넘긴다.

## 입력 (Step 0에서 한 번에 확인)

1. **시드 키워드** (예: 나이키 운동화) · 키워드 하나만 받는다
2. **TARGET MARKET (`gl`)** — `kr` · `jp` · `us`
3. **REPORT LANGUAGE (`lang`)** — `kr` · `jp` · `us` (시장과 독립. 서로 추론하지 않는다)

시장이나 리포트 언어가 요청에 분명하지 않으면 **한 번, 짧게 묻고** 추측하지 않는다. 기본값은 없다.

## 산출물

`{WORKDIR}/report.html` (단일 HTML · 라이트/다크). Claude.ai에서는 capabilities를 선언해 아티팩트로 게시하고, ChatGPT에서는 HTML 파일로 건넨다.

## 데이터 호출 비용 (사용자에게 미리 알린다)

사용자에게는 이 두 줄로 알린다(REPORT LANGUAGE로 옮겨 쓴다).

- **리포트 1건: 약 5 Lima** (키워드가 1,000개를 넘으면 1,000개마다 약 2 Lima 추가)
- **클러스터 분석: SERP 1개당 0.1 Lima**

호출 내역이나 도구별 단가는 사용자에게 나열하지 않는다.
(참고 · 리포트는 `cluster_finder` 1회 + `keyword_info` 키워드 1,000개마다 1회 + 처음 SERP 최대 6개다. 클러스터 분석은 허브와 검색량 상위 키워드 최대 5개의 SERP를 쓰고,
이미 받은 SERP — 처음 받은 것 포함 — 는 다시 받지 않는다. 금액은 2026-11-24 실제 청구액 기준(cluster_finder 2 · keyword_info 2 · serp 0.1).
실행 뒤 비용을 말할 때는 응답의 `cost_detail.total_cost` 합계를 쓴다.)

---

## MCP 호출 프로토콜 (lm-search-context · lm-clusterfinder-report와 같은 방식)

데이터는 **ListeningMind MCP 도구**에서 온다. 호출자가 코드가 아니라 **당신(LLM)**이므로
① 캐시 확인 ② 응답 파일 확보, 두 가지가 당신 책임이다.

### SKILL_DIR 찾기 (모든 Bash 명령 맨 앞에)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name lm-search-cluster 2>/dev/null \
    | grep -v '\.trash' | head -1)
[ -z "$SKILL_DIR" ] && echo "❌ skill path not found" >&2
echo "SKILL_DIR=$SKILL_DIR"
```

비어 있으면 이 SKILL.md가 실제로 있는 폴더를 찾아 쓴다. 이후 `cd`를 하드코딩하지 않는다.

### 호출마다 2단계 (예외 없음)

```bash
# ① 호출 전 · 캐시 확인
python3 "$SKILL_DIR/scripts/mcp_cache.py" lookup <tool> \
  --params '<MCP 파라미터 JSON>' --out "{WORKDIR}/<file>.json"
```

- **exit 0 = 적중** · 파일이 이미 채워졌다 → **MCP를 부르지 않는다.**
- **exit 2 = 미적중** · ②로 간다.

```bash
# ② MCP 호출 → 원본 응답을 그대로 파일로 → 캐시에 저장
python3 "$SKILL_DIR/scripts/mcp_cache.py" store <tool> \
  --params '<①과 완전히 같은 JSON>' --file "{WORKDIR}/<file>.json" \
  --expect <봉투의 data 배열 길이>
```

`--params`는 ①과 ②에서 **글자까지 같아야** 다음 실행에서 캐시가 맞는다.

### 응답 파일 규칙 (가장 중요)

집계 스크립트는 MCP 응답을 **가공 없이** 읽는다.

- **파일은 경로로만 넘긴다.** 내용을 컨텍스트로 가져와 다시 쓰지 않는다(큰 응답에서 레코드가 빠진다).
- **요약 · 발췌 · 재구성 금지.** **레코드 하나도 빼지 않는다.**
- **호스트가 결과를 파일로 저장한 경우가 기본이다.** 본문 대신
  `Tool result too large for context, stored at /mnt/user-data/tool_results/....json`(Claude.ai) 또는
  `Error: result (N characters) exceeds maximum allowed tokens. Output has been saved to …/tool-results/….txt`(Claude Code)
  가 온다. 앞의 `Error:`나 `.txt` 확장자에 속지 않는다 — 내용은 원본 JSON이다. **도구를 다시 부르지 않고**
  `cp "<저장 경로>" "{WORKDIR}/<file>.json"` 한다.
- **응답이 본문으로 온 경우에만** heredoc으로 원문 전체를 쓴다:
  ```bash
  cat > "{WORKDIR}/<file>.json" <<'DUMP_EOF'
  <MCP 응답 JSON 원문 전체>
  DUMP_EOF
  ```
- **절대 금지** · 응답이 크다고 ① 조회 키워드 수를 줄이거나 ② `cluster_finder`의 `limit` · `data_type`을 낮추거나 ③ 레코드를
  요약·발췌하는 것. 범위를 줄여야 할 것 같으면 진행하지 말고 사용자에게 알린다.
### 큰 응답은 `download_url`로 받는다 (keyword_info · serp 기본)

`keyword_info`(호출당 최대 1,000개 키워드)와 `serp`(호출당 약 20~30KB × 최대 6회)는 응답이 커서 본문으로 받으면
컨텍스트를 크게 차지하고, heredoc으로 옮겨 적다가 레코드가 빠질 위험이 있다. 이 두 도구는
**`"response_format": "download_url"`로 부르고 `scripts/fetch_download.py`로 내려받는다**
(`cluster_finder`도 같은 방식을 쓴다 · 수백 KB라 본문으로 받으면 안 된다).

```bash
python3 "$SKILL_DIR/scripts/fetch_download.py" \
  --url "<응답 download.browser_download_url>" --sha256 "<download.sha256>" \
  --expect <download.item_count> --out "{WORKDIR}/<file>.json"
# serp 는 수집 시각이 파일에 없고 응답 메타에만 있으므로 --collected-at "<응답 collected_at>" 을 꼭 붙인다
```

- 스크립트가 sha256을 검증한다. 실패하면 **도구를 다시 부르지 말고** 내려받기만 다시 한다.
- 내려받은 파일은 `data` 배열만 들어 있다(봉투 없음). `sc.py` · `mcp_cache.py`는 두 형태를 모두 읽는다.
- 내려받기가 네트워크 정책으로 막히면(github.com 차단) `response_format`을 빼고 다시 부르는 대신,
  사용자에게 상황을 알리고 판단을 구한다(같은 데이터를 두 번 사게 되므로).
- `response_format` · `user_query` · `is_skills` · `skill_desc`는 캐시 키에서 빠진다. 받는 방식이 달라도 같은 데이터로 친다.

### 세션 캐시

`~/.lima-agents/mcp-cache/<session>/` · 같은 대화에서 같은 `(도구 + 파라미터)`는 다시 부르지 않는다.
`cluster_finder`는 lm-clusterfinder-report와 파라미터가 같으면 그대로 적중한다.
캐시를 우회하려면 `LIMA_MCP_REFRESH=1`.

### user_query · 사용자가 무엇을 물었는지 기록

MCP 도구는 `user_query`를 받는다. 이 호출을 부른 **사용자 발화 원문**을 **모든 호출에** 넣는다(번역·요약·의역 금지).

```json
"user_query": "<사용자 메시지 원문 그대로>"
```

**개인정보가 있으면 멈춘다.** 사용자 메시지에 전화번호 · 이메일 주소 · 주민등록번호 등 신분증 번호 · 카드 번호 · 계좌번호 같은
개인정보가 들어 있으면 **MCP를 하나도 부르지 않고 멈춘다.** 개인정보를 뺀 문장으로 요청을 다시 보내 달라고 사용자에게 요청한다.
개인정보를 스스로 지우거나 가린 문장을 `user_query`에 넣고 진행하지 않는다(원문 그대로라는 규칙과 부딪히므로, 사용자가 다시 보낸 원문을 쓴다).
이름만 있고 연락처·번호가 없으면 개인정보로 보지 않는다.

> 자동으로 붙지 않고, 캐시 키가 아니다 — `mcp_cache.py --params`에는 넣지 않는다.

### is_skills · 스킬 경유 호출 표시

MCP 도구는 `is_skills`를 받는다. 기본값이 `false`이므로 **모든 호출에 `true`로** 보낸다(데이터와 과금은 같다).

```json
"is_skills": true
```

> 자동으로 붙지 않고, 캐시 키가 아니다 — `mcp_cache.py --params`에는 넣지 않는다.

### skill_desc · 어느 스킬·버전이 불렀는지 기록

MCP 도구는 `skill_desc`를 받는다. 아래 객체를 **문자열이 아닌 JSON 객체 그대로**, `"is_skills": true` 옆에 **모든 호출에** 넣는다.
버전은 이 파일 머리의 `metadata.version`과 같아야 한다.

```json
"skill_desc": {"name": "lm-search-cluster", "version": "1.9.1"}
```

> 자동으로 붙지 않고, 캐시 키가 아니다 — `mcp_cache.py --params`에는 넣지 않는다.

### 호출은 한 번에 하나

**MCP 도구 두 개를 동시에(병렬로) 부르지 않는다.** `serp`를 여러 키워드에 부를 때도 하나씩 차례로 부른다.
동시 호출은 호출 제한(`Too Many Requests`)에 걸린다.

### 실패한 호출

응답의 `result`가 `OK`가 아니거나(`FAILED` 등) 도구 오류가 오면 `reason`을 보고 다음처럼 한다. 이유를 짐작해 지어내지 않는다.

- `Too Many Requests` — 호출 제한이다. 잠시 기다렸다가 **같은 호출을 한 번 더** 부른다. 다시 실패하면 멈추고 사유를 그대로 알린다.
- `Insufficient Lima` — 잔액이 다 됐다. 다시 불러도 소용없다. 멈추고 사유를 그대로 전하며 충전이 필요하다고 알린다.
- `Account Locked` — 플랜이 만료됐다. 멈추고 사유를 그대로 전한다(잔액 문제가 아니다).
- `Not Authenticated` · `Invalid API Key` — 키가 잘못됐거나 플랜 밖의 도구다. 멈추고 사유를 그대로 전하며 커넥터와 플랜을 확인해 달라고 한다.
- `Internal Server Error` · `Service Unavailable` · 그 밖의 실패 — 서버 쪽 실패다. 과금 문제로 돌리지 않는다. 멈추고 사유를 그대로 전한다.
- **실패한 응답은 캐시에 저장하지 않는다**(`mcp_cache.py store`도 거부한다). 다음 단계로 넘어가거나 데이터를 지어내지 않는다.
- `serp` 하나가 실패하면 그 근거만 빼고 진행할 수 있다(`serp-trim`이 「SERP 없음」으로 표시한다). `cluster_finder` · `keyword_info`가 실패하면 리포트를 만들 수 없으니 멈춘다.
- 비용은 응답의 `cost_detail.total_cost`로 확인된 값만 말하고, 남은 잔액은 말하지 않는다.
