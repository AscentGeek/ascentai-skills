# Search Cluster · 실행 절차

현재 시점 하나만 본다. 결과물은 **요약 + 마케팅 할 일 + 클러스터 맵**이고, 클러스터 분석은 사용자가 맵에서 클러스터를 골라
**페이지 안에서** 실행한다(사용자의 Claude와 ListeningMind 커넥터 사용, 결과 저장). 숫자는 `scripts/scl.py`가 계산하고,
당신(LLM)은 Step 5에서 요약과 마케팅 할 일만 쓴다.

모든 Bash 명령 맨 앞에서 SKILL.md 방법으로 `SKILL_DIR`를 찾는다. MCP 호출은 SKILL.md 「MCP 호출 프로토콜」을 따른다
(`user_query` 원문 · `"is_skills": true` · `skill_desc` · 캐시 lookup → 호출 → store · **한 번에 하나씩**).

## Step 0 — 입력 확인 + 작업 폴더
**개인정보 확인이 먼저다** · 사용자 메시지에 전화번호 · 이메일 · 신분증·카드·계좌 번호 같은 개인정보가 있으면 여기서 멈추고,
개인정보를 뺀 문장으로 다시 보내 달라고 요청한다(MCP 0회 · SKILL.md 「user_query」).
**HOST를 정한다** · 당신이 Claude면 `claude`, ChatGPT면 `chatgpt`. 사용자에게 묻지 않는다.
**커넥터 이름(`LM_SERVER`)** · 이 대화의 도구 목록에 보이는 ListeningMind 커넥터의 표시 이름. 도구가 `mcp__<이름>__serp`로 보이면 `<이름>`의 밑줄을 띄어쓰기로 읽는다(예: `ListeningMind MCP Server`). Step 6 · 7에 같은 값을 넘긴다.
필요한 입력: 시드(키워드 하나) · TARGET MARKET(`gl`) · REPORT LANGUAGE(`lang`). 시장과 언어가 분명하지 않으면 한 번에 묻는다. 기본값은 없다.
비용을 짧게 알린다: 「리포트 약 5 Lima(키워드가 1,000개를 넘으면 1,000개마다 약 2 Lima 추가) · 클러스터 분석은 SERP 1개당 0.1 Lima」. 호출 내역은 나열하지 않는다.

```bash
SAFE=$(echo "<SEED>" | tr ' /\\:*?"<>|' '_')
WORKDIR="$PWD/tmp/reports/listeningmind-search-cluster-${SAFE}-$(date +%Y%m%d-%H%M%S)"; mkdir -p "$WORKDIR/serp"
```

## Step 1 — 클러스터 그래프 (cluster_finder × 1)
`cluster_finder`는 **클러스터(communities)와 연결(rels)** 을 함께 준다(`data_type: all`). 검색량·의도는 없다.
```bash
python3 "$SKILL_DIR/scripts/mcp_cache.py" lookup cluster_finder \
  --params '{"keyword":"<SEED>","gl":"<MARKET>","data_type":"all","hop":2,"limit":10000,"orientation":"UNDIRECTED","time_point":"curr"}' \
  --out "{WORKDIR}/lm_cluster.json"
```
미적중이면 `cluster_finder`를 같은 파라미터 + `"response_format":"download_url"` + `user_query` + `"is_skills":true` + `skill_desc`로 부르고,
```bash
python3 "$SKILL_DIR/scripts/fetch_download.py" --url "<download.browser_download_url>" --sha256 "<download.sha256>" --out "{WORKDIR}/lm_cluster.json"
python3 "$SKILL_DIR/scripts/mcp_cache.py" store cluster_finder --params '<① 과 같은 JSON>' --file "{WORKDIR}/lm_cluster.json"
```
- `--expect`는 넘기지 않는다(`download.item_count`는 연결 수만 세고, 파일은 연결 + 클러스터라 수가 다르다).
- `limit` 10,000은 상한일 뿐이다. 비용은 limit과 관계없이 같으니 **나눠 부르거나 낮추지 않는다.**
- `communities`가 비어 있으면 멈추고 알린다(시드를 넓히자고 제안한다). 데이터를 지어내지 않는다.

## Step 2 — 검색량 (keyword_info × 키워드 1,000개마다 1회)
```bash
python3 "$SKILL_DIR/scripts/scl.py" enrich-plan --cluster "{WORKDIR}/lm_cluster.json" --gl <MARKET> --seed "<SEED>" --out "{WORKDIR}/kw_params.json"
```
`enrich-plan`은 그래프의 **키워드를 모두** 1,000개씩 나눠 `kw_params_1.json`, `kw_params_2.json` … 을 만들고, 호출 횟수와 응답 파일 이름을 출력한다.
순서는 시드 → 클러스터마다 허브(가장 많이 이어진 키워드) → 클러스터마다 연결 많은 순 6개 → 나머지 연결 많은 순이라, 첫 묶음에 중요한 키워드가 먼저 들어간다.

묶음마다(**한 번에 하나씩 차례로**):
```bash
python3 "$SKILL_DIR/scripts/mcp_cache.py" lookup keyword_info --params-file "{WORKDIR}/kw_params_<N>.json" --out "{WORKDIR}/lm_keyword_info_<N>.json"
```
미적중이면 `kw_params_<N>.json` 내용 그대로 + `"response_format":"download_url"` + `user_query` + `"is_skills":true` + `skill_desc`로 부르고,
`fetch_download.py … --expect <download.item_count> --out "{WORKDIR}/lm_keyword_info_<N>.json"`로 받은 뒤
`mcp_cache.py store keyword_info --params-file "{WORKDIR}/kw_params_<N>.json" --file "{WORKDIR}/lm_keyword_info_<N>.json"`. 키워드 수를 줄이지 않는다.
- **키워드 배열은 손으로 다시 쓰지 않는다.** `kw_params_<N>.json`을 Read해서 `keywords` 배열을 글자 그대로 붙여 넣는다(오타 · 빠짐이 생기면 그 키워드는 검색량을 잃는다).
- **묶음마다 전달 확인**(캐시 적중이어도):
  ```bash
  python3 "$SKILL_DIR/scripts/scl.py" check-sent --params "{WORKDIR}/kw_params_<N>.json" --resp "{WORKDIR}/lm_keyword_info_<N>.json" --out "{WORKDIR}/kw_params_<N>r.json"
  ```
  ⚠가 나오면 `kw_params_<N>r.json`(응답에 없던 키워드만)을 같은 방식으로 한 번 더 부르고 `lm_keyword_info_<N>r.json`으로 받는다. 그래도 빠지면 진행하고 몇 개가 빠졌는지 알린다.
- 첫 묶음이 실패하면 리포트를 만들 수 없으니 멈춘다. 둘째 묶음부터 실패하면 SKILL.md 「실패한 호출」대로 한 번 더 부르고, 그래도 실패하면 받은 묶음만으로 진행하고 알린다.

## Step 3 — 계획
`--info`에는 받은 `lm_keyword_info_<N>.json`(다시 부른 `…_<N>r.json` 포함)을 **모두** 쉼표로 이어 넘긴다(묶음이 하나면 하나만).
```bash
python3 "$SKILL_DIR/scripts/scl.py" plan --cluster "{WORKDIR}/lm_cluster.json" --info "{WORKDIR}/lm_keyword_info_1.json,{WORKDIR}/lm_keyword_info_2.json" \
  --seed "<SEED>" --gl <MARKET> --lang <REPORT_LANGUAGE> --date <YYYY-MM-DD> --out "{WORKDIR}/plan.json"
```
- 클러스터를 키워드 수 큰 순으로 A, B, C…로 부르고, 허브 · 키워드 수 · 검색량 합 · 이어진 클러스터를 계산한다.
- SERP를 볼 키워드(E1 = 시드, E2… = 검색량 합이 큰 클러스터의 허브, 최대 6개)를 출력한다.
- 시드 표기가 그래프와 띄어쓰기만 다르면 그래프 표기로 맞추고 알린다.

## Step 4 — SERP (serp × E 개수, 하나씩 차례로)
코드마다 `{WORKDIR}/serp/serp_<코드>.json`. `serp`를 `{"keyword":…,"gl":…,"num":10,"response_format":"download_url","user_query":…,"is_skills":true,"skill_desc":{"name":"lm-search-cluster","version":"1.9.1"}}`로
**하나씩 차례로** 부르고 `fetch_download.py … --collected-at "<응답 collected_at>"`로 받는다(같은 대화에 이미 받은 같은 키워드 파일이 있으면 복사).
```bash
python3 "$SKILL_DIR/scripts/scl.py" serp-trim --plan "{WORKDIR}/plan.json" --serp-dir "{WORKDIR}/serp" --out "{WORKDIR}/evidence.json"
python3 "$SKILL_DIR/scripts/scl.py" brief --plan "{WORKDIR}/plan.json" --evidence "{WORKDIR}/evidence.json" --out "{WORKDIR}/brief.md"
```

## Step 5 — 요약 + 마케팅 할 일 (LLM) → `marketing_raw.json`
brief.md를 Read하고 **짧게** 쓴다. 사용자는 내용이 많은 것을 원하지 않는다.
- `summary`: 2~3문장. 이 시드와 함께 검색하는 사람들이 어떤 무리(클러스터)로 나뉘는지, 큰 무리가 무엇을 찾고 어디로 이어지는지.
- `actions`: 3~5개. 마케터가 바로 할 수 있는 일. 각 항목은 `title`(한 줄), `why`(클러스터 이름(A·B…)·연결·SERP 근거 1~2문장, `E2-AI` `E3-1` 같은 번호 포함),
  `how`(구체 실행 1~2문장: 콘텐츠, SERP 노출, 상품 페이지, 광고 키워드 등), `keywords`(brief.md에 있는 키워드 그대로 1~4개).
- 근거 번호(E2-AI · E3-1 · E6-1~3)는 그대로 써도 된다. `render`가 화면에서 「키워드」 AI 개요 · 「키워드」 검색결과 1위 · 사이트 이름으로 바꿔 보여 준다(번호만으로는 사용자가 무슨 근거인지 알 수 없다).
- 원칙: brief.md에 없는 사실·키워드·클러스터를 지어내지 않는다. 검색량은 일부만 조회한 값이니 숫자로 단정하지 않는다. 근거가 약하면 "추정".
  클러스터의 목적을 성별·나이로 단정하지 않는다. 출력 언어 = REPORT LANGUAGE, 키워드는 원문.

```json
{"summary": "…", "actions": [{"title": "…", "why": "… (B 클러스터 · E2-AI)", "how": "…", "keywords": ["…"]}]}
```

## Step 6 — 렌더링 + 확인
```bash
python3 "$SKILL_DIR/scripts/scl.py" render --plan "{WORKDIR}/plan.json" --evidence "{WORKDIR}/evidence.json" \
  --analysis "{WORKDIR}/marketing_raw.json" --lang <REPORT_LANGUAGE> --host <HOST> --lm-server "<LM_SERVER>" --out "{WORKDIR}/report.html"
python3 "$SKILL_DIR/scripts/check_report.py" "{WORKDIR}/report.html"
```
✗가 하나라도 있으면 넘기지 않는다. `⚠ 그래프에 없는 키워드를 뺐습니다` · `⚠ 없는 클러스터`가 나오면 marketing_raw.json을 고쳐 다시 렌더링한다.

## Step 7 — 게시 (페이지 안 클러스터 분석을 켜는 단계)
클러스터 분석·저장은 **Claude.ai에 게시된 아티팩트**에서만 동작한다(사용자의 Claude, ListeningMind 커넥터, 저장소를 페이지가 씀).
- Claude.ai에서 Artifact 도구를 쓸 수 있으면: 런타임 계약(capabilities)을 확인하고, 다음 capabilities로 게시한다.
  ```json
  {"sample": {}, "mcp": {"servers": [{"server": "<LM_SERVER>", "tools": ["serp"]}]}, "db": {}, "user": {}}
  ```
  `<LM_SERVER>`는 커넥터의 표시 이름이다. 도구가 `mcp__<이름>__serp`로 보이면 `<이름>`의 밑줄을 띄어쓰기로 읽는다(예: `mcp__ListeningMind_MCP_Server__serp` → `ListeningMind MCP Server`). render의 `--lm-server`와 같은 값을 쓴다.
  새 페이지는 먼저 게시하고, 그다음 capabilities를 선언한다.
  페이지는 `serp` 응답을 `{"gl","keyword","num"}` 입력과 `payload.data[]`(type `ai_overview` · `organic_results`) 모양으로 읽는다.
- Artifact 도구가 없는 Claude 환경(Claude Code 등): HTML 파일을 건네고, 맵은 보이지만 클러스터 분석은 Claude.ai에 게시해야 동작한다고 알린다.
- **HOST = chatgpt**: 게시 단계가 없다. `report.html`을 다운로드 파일로 건넨다. 클러스터를 골라 「클러스터 분석 요청 복사」를 누르거나 질문을 입력하면
  요청문이 복사되고, 그것을 ChatGPT 대화창에 붙여 넣으면 된다고 알린다(ChatGPT에 ListeningMind 커넥터가 연결돼 있어야 SERP를 조회한다). 저장 기능은 없다.

### ChatGPT에서 실행할 때 데이터 받기
`fetch_download.py`는 github.com에서 파일을 내려받는다. ChatGPT의 코드 실행 환경은 외부 네트워크가 막혀 있을 수 있으므로,
**HOST = chatgpt면 첫 호출 전에 `python3 -c "import urllib.request;urllib.request.urlopen('https://github.com',timeout=5)"`로 확인**하고,
막혀 있으면 `cluster_finder`는 진행하지 말고 알린다(본문으로 받기엔 너무 크다). `keyword_info` · `serp`는 `response_format`을 빼고(json 본문) 불러
SKILL.md의 「응답이 본문으로 온 경우」 규칙대로 원문 전체를 파일로 쓴다.

## Step 8 — 알리기 (REPORT LANGUAGE)
요약 한두 줄과 마케팅 할 일 제목만 짧게 알리고, "맵에서 클러스터를 고른 뒤 「클러스터 분석」을 누르면 분석되고 저장된다"고 안내한다.
처음 분석할 때 Claude와 ListeningMind 사용 허용 안내가 뜬다는 점, 클러스터 분석은 SERP 1개당 0.1 Lima라는 점도 알린다.
이번 리포트에 든 비용은 응답들의 `cost_detail.total_cost` 합계로 알린다.
