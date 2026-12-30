---
name: lm-search-volume-tracker
description: >-
  검색량 표·수치 확인 스킬. 키워드 목록(문장 속 나열·붙여넣기·CSV·엑셀)을 받아 ListeningMind MCP keyword_info로
  장표에 바로 붙일 월별 검색량 표 — 입력 순서·반환 여부·기준월·출처, 12개월 합·월 평균·비교 월을 적은 전년 대비·정점 월·
  구글/네이버 분리 — 를 CSV·xlsx로 내고, 문서·장표 속 수치를 검색 데이터와 대조한다. 부가 기능으로 등록한 목록을 다시 뽑아
  지난번 대비 변화를 붙인다.
  "이 키워드들 검색량 뽑아줘" · "전년 대비 얼마야" · "월별로 표로 정리해줘" · "매달 갱신해줘" · "장표 수치 맞는지
  확인해줘" · "검색 볼륨은?" · "검색이 많아지는 시즌은 언제야" · "성별·연령 검색 비중은?" 같은 요청에 쓴다. 영어 —
  "search volume for these keywords", "year over year", "update this list every month", "check the numbers in this deck" —
  일본어 — 「検索ボリュームを表で」「前年比は」「毎月更新して」「資料の数値を確認して」 — 도 같다. 리포트 요청이 없으면 시즌·가설
  질문도 표로 답한다. 쓰지 않는 곳: 검색 여정·경로, 니즈·CEP, 광고 카피, 원인 분석, 키워드 확장 — lm-pathfinder-report,
  lm-search-context, lm-search-ad, lm-queryfinder-report를 쓰고, 시즌 리포트는 lm-season-trend-report를 쓴다.
allowed-tools: Bash, Read, Write, keyword_info
metadata:
  author: AscentKorea
  category: output
  tags: 검색량, 키워드 표, 장표, 전년 대비, 수치 검증, 엑셀, 정기 갱신
---

# lm-search-volume-tracker — 검색량 표·수치 확인

> 사내 시범판 `check-search-numbers` v0.2.0(한국어)을 이어받았다. 기능·계산·검증 규칙은 같고 이름·문서 언어(배포판은 영어, 이 판은 한국어)·SaaS 호출 규약만 바뀌었다.
> 판 번호는 빌드가 `skill.yaml`에서 frontmatter `metadata.version`에 넣는다. 변경 이력은 `CHANGELOG.md`.
>
> 사용자 안내: ChatGPT 등 다른 플랫폼에서 이 스킬이 불리지 않고 검색량만 바로 나오면(출처 라벨·구글/네이버 분리 열이 없으면) 요청 끝에 "검색량 표 스킬로"라고 덧붙여 달라.

무엇에 쓰나: 제안서·보고서를 쓰는 마케터가 키워드 몇 개~수백 개를 주면 **장표에 바로 옮길 표**(같은 표를 xlsx·CSV로)를 받는다.
기준월·출처·미반환이 표시돼 있다. 제출 전에 기존 장표와 남이 낸 숫자(다른 AI가 준 숫자 포함)를 대조한다.
숫자는 `keyword_info`를 바로 불러도 같다 — 이 스킬이 더하는 것은 장표 모양과 표기(기준월·조회일·미반환 ≠ 0·전년 대비마다 비교한 달)다.

| 모드 | 언제 | 내는 것 |
|---|---|---|
| 한 번 (대표) | 목록을 주고 숫자를 물을 때 | 장표용 표(입력 순서·반환 여부·출처·기준월) + 전체 표 + CSV·xlsx |
| 검증 (대표) | 문서·장표 속 숫자가 맞는지 물을 때 | 주장별 맞음·다름·확인 불가 + 근거 숫자·기간·출처 라벨 |
| 정기 (부가) | "등록한 목록 업데이트"·"매달 갱신해줘" | 새 달이면 지난번 대비 표, 아니면 첫 줄에 "새 데이터 없음"을 알리고 끝. 예약은 선택 |

**하지 않는 것**: 키워드 확장(목록에 없는 말을 찾아 넣기), 리포트 작성, 주·일 단위 검색량(데이터가 월 단위),
원인 설명("뉴스 때문", "경쟁사 때문"). 원인을 물으면 숫자만 보여 주고 "원인 판단은 이 스킬 범위 밖"이라고 적는다.

이 스킬 전체에 걸리는 규칙:

- **수치를 지어내지 않는다.** `keyword_info`가 준 값과 스크립트가 그 값으로 계산한 값만 쓴다. 데이터가 받치지 않는 결론을 말하지 않는다 —
  "오를 것이다"가 아니라 "최근 4년간 10월에 올랐다"로 쓴다.
- **필수 입력이 없거나 범위 밖 요청이면 추측하지 않고 사용자에게 묻고, 답을 받을 때까지 멈춘다.** 빠진 입력은 데이터 호출 전에 한 번에 모아 묻는다.
- **API 키를 묻지 않는다.** 데이터는 ListeningMind MCP 커넥터로만 받는다. API 키를 묻지도 찾지도 않는다.
- **개인정보가 있으면 멈춘다.** 요청에 전화번호·이메일·신분/카드/계좌 번호 같은 개인정보가 있으면 MCP를 부르기 전에 멈추고, 그 부분을 빼고 다시 요청해 달라고 한다.

## 사전 조건

- **ListeningMind MCP 커넥터가 연결돼 있어야 한다.** 데이터는 `keyword_info`에서만 받는다. 다른 출처를 쓰지 않고 수치를 지어내지 않는다.
  API 키를 묻거나 환경변수·`.env`에서 찾지 않는다.
- python3(표준 라이브러리만). pip 설치 없음 — 엑셀은 `scripts/xlsx_lite.py`가 openpyxl 없이 쓰고 읽는다.
- `keyword_info` 호출이 "tool not found"로 실패하면 커넥터가 연결되지 않은 것 → 연결해 달라고 하고 멈춘다.
- 필수 입력이 없거나 범위 밖 요청이면 추측하지 않고 묻고 멈춘다.
- 정기 모드에서 드라이브 저장을 쓰려면 파일을 만들 수 있는 구글 드라이브 커넥터가 필요하다.

## 입력 (STEP 0에서 채팅으로 묻는다)

| 입력 | 필수 | 비고 |
|---|---|---|
| 키워드 목록 | 예 | 문장 속 나열·붙여넣기·CSV·xlsx. 없으면 묻는다. 목록을 늘리지 않는다 |
| 시장 `gl` | 예 · 기본 kr | kr · jp · us 중 하나. 한국어 요청에 시장 말이 없으면 kr. 여러 나라면 나라별로 따로. 애매하면(영어 요청에 시장 없음 등) 묻는다 |
| 기간 | 아니오 | 기본: 월별 12개월, 비교는 최근 3개월 전년 대비(마지막 달 제외). 요청 기간이 있으면 그대로 |
| 성·연령 | 아니오 | 물을 때만 `all`. 한국만 값이 온다 |
| 견적 확인 | 예 | STEP 1 견적(호출 수·크레딧)을 보여 주고 "진행할까요?"로 확인받는다. 정기 실행은 등록 때 받은 확인으로 갈음 |
| 정기 모드: 등록 이름·저장 위치·변화 기준·예약 여부(주기는 예약할 때만)·긴 형식 CSV 여부 | 등록할 때 예 | «정기 모드 ① 처음 등록». 기본은 예약 없음·긴 형식 CSV 없음 |
| 검증 모드: 주장마다 기간·시장·엔진·단위 | 예 | 문서에 없으면 묻는다. 추측해 채우지 않는다 |

**한 번에 모아서** 데이터 호출 전에 묻는다. 스스로 정하지 않는다.

## 데이터 계약

`references/data-contract.md`(정본 사본 v1.6)를 따른다. 확장은 해도 뒤집지 않는다.

| 함정 | 처리 위치 | 상태 |
|---|---|---|
| T1 기준월·지연 3종 표기 | STEP 4 `check_refmonth.py` → 표 머리 | 처리 |
| T2 마지막 달 완결성 점검 | STEP 4 `last_month_flag` · 비교 기본값은 마지막 달 제외 | 처리 |
| T3 volume_trend 대신 전년 동기 비교 | STEP 4 `monthly_volume`으로 직접 계산 | 처리 |
| T4 기저 볼륨 게이트 | STEP 4 전년 3개월 합 < 3,000 → 증감 생략 | 처리 |
| T5 표기변형 canonical 정규화 | STEP 3 매칭 · STEP 4 중복·하한/상한 | 처리 |
| T6 결측 월 처리 | STEP 4 `nv_code:1` 달은 결측, 창에 있으면 계산 불가 | 처리 |

## 커넥터와 크레딧

| 커넥터 | 용도 | 크레딧 |
|---|---|---|
| `keyword_info` (`ads_info`) | 월별 검색량 48개월 + 광고 지표 | MCP: 호출당 2 (아래) |
| `keyword_info` (`all`) | 위 + 성·연령 비중. 성·연령을 물을 때만 · 한국만 | MCP: 호출당 2 (아래) |

**견적 식 (MCP, 2026-12-23 실측)** — 호출 수 = ⌈키워드 수 ÷ 1,000⌉, 크레딧 ≈ 2 × 호출 수. **미반환 키워드가 있으면 다른 표기
재조회 1회(+2)가 더 든다**(STEP 3.5 · 한 번·검증 모드만). 견적에 두 숫자를 같이 보여 준다 — 예: "2크레딧(미반환이 있으면 재조회로 4)".
3개·14개·1,000개 요청 모두 `cost_detail.total_cost` 2였다(`ads_info`·`all` 같음). 그래서 견적은 키워드 수가 아니라 호출 횟수로 잡는다.
키워드 수 기준 단가(계약 §1의 `ads_info` 확인 전 상한 10 × 키워드)는 DaaS API 기준이라 MCP에는 쓰지 않는다.
그래도 환경마다 다를 수 있으므로 **첫 응답의 `cost_detail`을 기록하고**, 견적과 다르면 다음 호출 전에 사용자에게 다시 알린다.
정기 모드 비용은 **실행당과 월간을 나눠** 알린다(`diff_previous.py register`·`status`·`request`가 «견적» 줄로 찍는다):
- 실행당: 새 달 없음 2(기준월 확인만) · 새 달 2 + 2 × ⌈목록 ÷ 1,000⌉
- 월간(주 1회 예약 = 월 4회 확인, 그중 새 달 1회): 2 × 4 + 2 × ⌈목록 ÷ 1,000⌉ — 465개면 실행당 2 또는 4, 월 약 10
- 예약 없음(`--no-schedule`로 등록, 사용자가 부를 때만): 월 1회 기준 2 + 2 × ⌈목록 ÷ 1,000⌉ — 465개면 약 4
- 한 번 모드로 같은 목록을 다시 뽑으면 기준월이 그대로여도 첫 조회와 같은 값(1,000개당 2)이 든다 — 그래서 STEP 6에서 "새 데이터 없음"을 먼저 알린다

## 번들 자산

| 파일 | 하는 일 | 쓰는 곳 |
|---|---|---|
| `scripts/parse_input.py` | 목록 정리(소문자·공백·중복)·키워드 열·그룹 열 판단·1,000개 분할·견적 | STEP 1 |
| `scripts/cache_params.py` | 배치마다 캐시 키 `params_N.json`(keywords·gl·data_type) 작성 | STEP 2 · 정기 ② |
| `scripts/mcp_cache.py` | 대화창 단위 응답 캐시(호출 전 lookup · 호출 후 store) | STEP 2 · 정기 ② |
| `scripts/fetch_download.py` | `download_url` 파일 내려받기 + sha256·크기 대조 | STEP 2 |
| `scripts/retry_variants.py` | 미반환 키워드만: 표기 후보(말·문자 경계 띄어쓰기, 같은 말의 흔한 표기) → 재조회 배치 `params_r1.json` (실행당 1회 · 키워드당 3개 이하) | STEP 3.5 |
| `scripts/merge_responses.py` | 응답 병합(봉투 JSON·배열만 둘 다), sha256 기록, 비용 parts | STEP 3 |
| `scripts/build_table.py` | 매칭·계산·표 조립 → `deck.csv`(장표용)·`table.csv`·`monthly.csv`(세로형)·`matching.csv`·`groups.csv`·`same_period.csv`·`table.xlsx` · `--previous`면 기준월이 그대로일 때 «새 데이터 없음» | STEP 4~5 |
| `scripts/diff_previous.py` | 정기 모드 등록(설정 저장 · `--no-schedule` · `--long-csv`)·request 재구성·기준월 확인·지난번 대비(임계값·급등·연속 미반환)·데이터 창고용 긴 형식 CSV(선택)·목록 변경·실행 기록(새 파일만 만든다) | 정기 모드 |
| `scripts/verify_claims.py` | 주장 대조(기간·시장·엔진·단위 고정, 비율은 방향 + 5%p) | 검증 모드 |
| `scripts/xlsx_lite.py` | 표준 라이브러리 xlsx 쓰기·읽기(openpyxl 불필요, 같은 입력이면 같은 파일) · 열 너비·굵은 머리줄·천 단위 쉼표·꺾은선 차트(빈칸은 끊긴 점, 0이 아님) | STEP 5 · STEP 1 |
| `scripts/check_refmonth.py` · `trend_yoy.py` · `series_dedup.py` · `metrics_check.py` | 공유 사본(`shared-asset: lm-skills/shared`) — 기준월·창 합계·결측·중복 | STEP 4 |
| `references/metrics.json` | 표 숫자마다 구분·출처·산술식 | 출력 열 해석 |
| `references/metrics-schema.md` | 정의서 형식 + **이 스킬의 출력 열 설명**(table·monthly·changes·verdicts) | 출력 열 해석 |
| `references/schedule-prompt-template.md` | 정기 실행 예약 지시문 틀(스킬 없는 환경에서도 도는 완결 지시문) | 정기 모드 예약 등록 |
| `references/platform-schedules.md` | 플랫폼별 예약 실행 위치·켜 둘 것 | 정기 모드 |
| `references/data-contract.md` | 데이터 계약(정본 사본 v1.6) — keyword_info 동작·필드 창·함정·라벨·한계 | 모든 모드 |

기능 시험(`selftest*.py`·테스트셋)은 저장소 `tests/`에 있고 배포 zip에는 싣지 않는다.

모든 명령은 `{SKILL_DIR}/scripts/`를 가리키고(`SKILL_DIR` 찾는 법은 «MCP 호출 규약»), 입출력 파일은 **사용자의 현재 작업 폴더 안에 만든 작업 폴더**(`./svt_work/<YYYYMMDD-HHMM>/`, 대화마다 새 폴더)에 둔다. **시스템 임시 폴더나 세션 스크래치패드에 두지 않는다** — 사용자가 내려받은 응답·`table.csv`·`table.xlsx`·`changes_*.csv`·`verdicts.csv`를 가져가야 하는데 그 폴더는 지워진다. 정기 모드 로컬 저장(B)이어도 작업 폴더는 저장 폴더와 따로 두고, 저장 폴더에는 «올릴 파일»만 넣는다.

## 사전 확인 (위 «입력»의 세부)

1. **시장 하나** — `gl`은 kr · jp · us 중 하나. 말이 없으면 kr. 여러 나라를 한 번에 물으면 나라별로 따로 돌린다.
2. **목록** — 키워드가 없으면 묻는다. 이 스킬은 목록을 늘리지 않는다. 오타로 보이는 말(예: `참두립`)도 고치지 않고 그대로 조회한 뒤 미반환이면 알려 준다.
3. **기간** — 기본: 월별 표 12개월, 비교는 최근 3개월 전년 대비(마지막 달 제외). "25년 1월~26년 9월", "3개년", "48개월", "3개년 동기간"이면 그대로 따른다.
   "1~8월 vs 전년 동기", "7~9월 기준", "분기"처럼 창을 주면 `--from/--to`로 그 창의 합·평균·전년 대비(`custom_*`)까지 낸다.
   요청 끝이 기준월보다 늦으면(예: 12월까지인데 기준월 11월) 자르지 않는다 — 그 달은 «미반영»으로 남기고 STEP 6 둘째 줄에 알린다.
4. **성·연령** — 물을 때만 `all`. 한국만 값이 온다. 응답이 커진다고 미리 알린다.
5. **견적 확인** — STEP 1 결과(호출 수·크레딧)를 보여 주고 "진행할까요?"로 확인받는다. 정기 실행(사람 없음)은 등록 때 받은 확인으로 갈음한다.

## 실행 — 한 번 모드

### STEP 1 · 입력 해석

```bash
python3 {SKILL_DIR}/scripts/parse_input.py --text "귤, 감귤" --gl kr -o request.json
python3 {SKILL_DIR}/scripts/parse_input.py --file 목록.xlsx --gl kr --months 36 -o request.json
python3 {SKILL_DIR}/scripts/parse_input.py --file 시트.csv --col 검색어 --group-col 분류 -o request.json   # 열을 직접 지정
```

- **파일 열 판단**(v0.2.0): 머리줄에 `키워드`·`검색어`·`keyword`·`query` 등이 있으면 그 열이 키워드다. 그룹은 머리 이름이 `그룹`·`분류`·`카테고리`·`group` 등일 때만 읽는다.
  머리줄이 없으면 둘째 열은 **숫자가 아니고 같은 값이 되풀이될 때만** 그룹으로 본다. `키워드,검색량,비고` 같은 시트의 검색량·비고는 그룹이 아니다.
  애매하면 그룹 없이 진행하고 스크립트가 찍는 «안내:» 줄을 사용자에게 그대로 전한다(그룹이면 `--group-col`로 다시).

- 같은 대상의 여러 이름(예: 붕어빵·잉어빵·슈크림붕어빵)을 한 묶음으로 보라는 요청이면
  `--groups '{"붕어빵류": {"kind": "same", "members": [...]}}'` — 묶음 합을 하한·상한으로 낸다.
  서로 다른 검색 묶음(예: 3월 제철 나물)은 `"kind": "distinct"` — 합 하나로 낸다.
- 기간: `--from 2025-01 --to 2026-09` · `--months 48` · `--same-period-years 3` · 엔진 분리 강조 `--engine-split`.
  "올해 1~8월 vs 전년 동기" = `--from 2026-01 --to 2026-08`(→ `custom_sum`·`custom_sum_prev_year`·`custom_yoy`). 여러 해 같은 달 구간은 STEP 4에 `--same-period-years 3 --same-months 01-08`.
- 출력의 `estimate.formula`를 그대로 사용자에게 보여 준다.
- **전에 뽑은 목록을 다시 뽑을 때**("다시 뽑아줘", "숫자 업데이트", 이 스킬로 만든 표를 주며): 지난번 결과 — 같은 목록·시장의
  `./svt_work/*/out/table.csv`나 `summary.json`, 또는 사용자가 붙인 표 — 를 찾아 STEP 4에 `--previous`로 넘긴다.
  기준월이 그대로면 답 첫 줄에 그렇게 알린다(STEP 6).

### STEP 2 · 조회 (MCP `keyword_info`)

캐시 키를 먼저 깐다: `python3 {SKILL_DIR}/scripts/cache_params.py request.json` → `params_1.json`, `params_2.json` …
그다음 `request.json`의 `batches`마다 한 번씩, 순서대로 **하나씩** 부른다(동시 호출 금지 — 계정은 한 번에 하나만 허용한다).

```bash
# ① 캐시 먼저 · exit 0 = 적중(part_N.json이 생김, 호출 건너뜀) · exit 2 = 미적중
python3 {SKILL_DIR}/scripts/mcp_cache.py lookup keyword_info --params-file params_N.json --out part_N.json
```

② 미적중이면 배치 값 그대로 + 규약 필드를 붙여 부른다(«MCP 호출 규약»):

```json
{"keywords": ["<params_N.json의 배치 그대로>"], "gl": "<gl>", "data_type": "<ads_info|all>",
 "response_format": "download_url",
 "user_query": "<사용자 발화 원문 그대로>", "is_skills": true,
 "skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}}
```

- 응답 본문의 `download.browser_download_url`·`sha256`·`size_bytes`로 내려받는다:
  `python3 {SKILL_DIR}/scripts/fetch_download.py "<url>" --sha256 <sha256> --size <size_bytes> -o part_1.json`
- **내려받은 파일에는 `data` 배열만 있다.** `cost_detail`·`request_detail`·`version`은 도구 응답 본문에만 있으므로
  배치마다 `meta_1.json`에 `{"request_detail": {"gl", "data_type"}, "cost_detail": {...}, "download": {"sha256", "size_bytes", "item_count"}, "request_at"}`를 적어 둔다.
  `request_detail.keywords`는 meta에 옮기지 않는다 — 요청 목록은 `request.json`에 이미 있다. 캐시 적중이면 `{"cost_detail": {"total_cost": 0, "note": "cache hit"}}`를 적는다.
- ③ 캐시에 넣는다: `python3 {SKILL_DIR}/scripts/mcp_cache.py store keyword_info --params-file params_N.json --file part_N.json --expect <item_count>`
- **링크는 8시간 뒤 만료된다.** 받기 전에 끊기면 같은 배치를 다시 부른다(비용이 다시 든다 — 사용자에게 알림).
- **응답 본문 주의**: `download_url`이어도 도구 응답 `request_detail.keywords`에 요청 목록 전체(최대 1,000개, 순서 섞임)가 되돌아와 대화 맥락에 들어간다.
  그래서 ① 응답 본문을 요약·나열하지 않는다 ② 큰 목록은 배치당 한 번만 부르고 결과는 파일로만 다룬다 ③ 대화에는 STEP 6의 상위 10행만 보인다.
- **내려받기가 막힐 때**(네트워크 차단 플랫폼): 30개 이하면 `response_format: "json"`으로 받아 응답 본문 JSON을 그대로 `part_1.json`에 저장하고 이어 간다.
  그 이상이면 30개씩 나눠 받을지, 내려받기가 되는 환경(Claude Desktop·Code 등)에서 돌릴지 사용자에게 묻는다.
- 실패 사유(`Insufficient Lima` · `Account Locked` · `Too Many Requests` 등)는 도구가 준 문장 그대로 전한다. 추측하지 않는다. `Too Many Requests`는 잠시 뒤 같은 배치를 한 번 다시 부른다(동시 호출하지 않는다).

### STEP 3 · 응답 병합·매칭

```bash
python3 {SKILL_DIR}/scripts/merge_responses.py part_1.json [part_2.json …] --request request.json --meta meta_1.json [meta_2.json …] -o merged.json
```

- 계약 «응답 병합»대로 data를 잇고, 비용은 `cost_detail.parts`에 남긴다. meta가 없으면 비용은 «미기록»으로 남긴다(지어내지 않는다).
- 요청↔응답 매칭은 build_table.py가 canonical(공백 제거·소문자·NFKC, `series_dedup.canon`)로 한다:
  - **표기 매칭** — 응답은 띄어쓰기를 넣어 올 때가 많다(`털장갑` → `털 장갑`). 붙여서 같으면 같은 키워드다.
  - **미반환** — 요청했는데 응답에 없다. 0건이 아니다 `[데이터 공백]`. 과금은 됐다. 보고하기 전에 다른 표기로 한 번 다시 조회한다(STEP 3.5).
  - **추가 반환** — 요청하지 않은 행(대개 오타·표기 변형: `딸기쨈`, `장갑 추천`). 표에 남기고 빼지 않는다.
    미반환 키워드와 글자가 비슷하면 `possible_match`, 반환된 요청어와 비슷하면 `similar_to`에 **후보로만** 적는다. **자동으로 합치지 않는다** — 사람이 확인한다.
  - 요청 두 개(`호떡믹스`·`호떡 믹스`)가 응답 한 행에 붙으면 그 행은 한 번만 센다(`requested_as`에 둘 다).

### STEP 3.5 · 미반환 키워드를 다른 표기로 한 번 다시 조회

`keyword_info`는 붙여 쓴 요청(`거울셀피`)에는 행을 주지 않고 띄어 쓴 요청(`거울 셀피`)에만 줄 때가 많다. 그래서 미반환을 첫 호출만으로
«데이터 없음»으로 끝내지 않는다. STEP 4를 한 번 돌린 뒤:

```bash
python3 {SKILL_DIR}/scripts/retry_variants.py plan --request request.json --matching out/matching.csv \
    --add '{"거울셀피": ["거울 셀피"], "반려동물증명사진": ["반려동물 증명사진"]}'
```

- 스크립트가 문자 종류 경계 띄어쓰기(`아이돌ai프롬프트` → `아이돌 ai 프롬프트`)와 띄어 쓴 요청의 붙여 쓴 표기를 스스로 만든다.
  `--add`에는 **미반환 키워드에 한해** 코드가 못 하는 것만 준다 — 말의 경계 띄어쓰기(`플레이리스트커버` → `플레이리스트 커버`),
  같은 말의 흔한 표기(외래어 표기, `쨈`/`잼`, 영문 대소문자). **동의어·상위어·하위어·다른 대상은 안 된다**(`거울셀피`에 `거울사진`,
  `반려동물증명사진`에 `강아지 증명사진` ✗) — 그건 키워드 확장이다.
- 한도(고정): **실행당 재조회 1회(한 호출)**, 키워드당 후보 3개 이하, 후보 전체 1,000개 이하. «재조회 없음»이 찍히면(미반환 없음·후보 없음)
  지금 STEP 4 결과로 간다.
- 그 밖에는 `request.json`에 `retry`, 옆에 `params_r1.json`이 생긴다. STEP 2와 같은 3단계로 `params_r1.json`을 조회하고(`part_r1.json`·`meta_r1.json`),
  재조회 부분을 **맨 뒤에** 두고 다시 병합·조립한다:

```bash
python3 {SKILL_DIR}/scripts/merge_responses.py part_1.json [part_2.json …] part_r1.json --request request.json \
    --meta meta_1.json [meta_2.json …] meta_r1.json -o merged.json
python3 {SKILL_DIR}/scripts/build_table.py merged.json --request request.json --queried-at <오늘> --outdir out --xlsx
```

- 재조회로 찾은 행은 `match_status` «재조회 매칭», `retry_query`에 **찾은 표기**가 들어간다. 표와 답에 그대로 적는다
  (예: `거울셀피 (조회 표기: 거울 셀피)`). canonical이 다른 표기로 찾았으면 «재조회 매칭(다른 표기)»이고 라벨에 같은 대상인지 확인하라는
  말이 붙는다 — 답에도 그렇게 적는다. 재조회로도 없으면 «미반환» `[데이터 공백]` 그대로 두고, `retry_query`에 시도한 표기가 남는다. 다른 데서 채우지 않는다.
- 정기 모드는 재조회하지 않는다(예약 실행은 등록한 표기를 그대로 쓴다). 등록 목록이 미반환이면 한 번 모드에서 찾은 표기로 다시 등록하자고 안내한다.

### STEP 4 · 점검·계산 (STEP 4.5 기준월 확인 포함)

```bash
python3 {SKILL_DIR}/scripts/build_table.py merged.json --request request.json --queried-at <오늘 YYYY-MM-DD> --outdir out --xlsx \
    [--previous <지난번 table.csv · summary.json · snapshot_*.csv>] [--notes notes.json] [--ads]
```

- **`--ads`**: 사용자가 CPC·광고 경쟁도·입찰가·광고비를 물으면 붙인다 — 엑셀에 «광고 지표» 시트(`ads_metrics`의 구글 광고 경쟁도·지수·CPC·상단 입찰가 범위,
  응답에 없는 값은 빈칸)가 들어간다. 호출은 늘지 않는다. 따로 CSV 를 만들지 않는다.

- **«요약» 시트(table.xlsx 첫 시트)**: 첫 실행 뒤 `notes.json`을 쓴다 — `{"answer": [사용자 질문에 대한 답 3~5줄], "implications": [시사점 2~4줄]}`.
  숫자는 `table.csv`·`summary.json`에 있는 것만 쓰고 달을 적는다. 원인은 말하지 않는다. 그다음 같은 명령을 `--notes notes.json`으로 다시 돌린다
  (다시 조회하지 않는다). `--notes`가 없으면 표의 숫자로 만든 자동 문장이 들어간다. 시트는 한국어다.

- **순서**: 표는 사용자가 준 목록 순서(`input_row`, 1 = 첫 줄)를 따른다. 추가 반환은 맨 뒤.
- **기준월 확인(T1)**: 공유 사본 `check_refmonth.py`가 응답의 `monthly_volume`에서 기준월을 읽는다. 기준월은 행마다 마지막 달 중 가장 이른 달(모든 행이 가진 달, 계약 v1.6)이다.
  조회일과 다르다. 표 머리에 `기준월 / 조회일 / 지연`을 반드시 적는다(예: `기준월 2026-11 / 조회일 2026-12-23 / 지연 1개월`).
- **마지막 달(T2)**: 월별 표는 기준월까지 다 보여 준다. 비교 지표 기본값 `yoy_3m`은 마지막 달을 뺀 3개월(기준월의 전달로 끝나는 3개월)이고, 포함한 값은 `yoy_3m_incl_last`(참고).
  마지막 달 미완결이 의심되면 `last_month_flag`에 적는다 — 공유 규칙(전월 대비 하락이 전년보다 30%p 이상 큼)에 더해, 전년 같은 달에 급등이 있던 키워드를 잡는 배율 규칙(마지막 달 전년 동월 대비 배율이 전달의 70% 미만) `[가정]`.
- **전년 동기 비교(T3)**: 응답의 `volume_trend`는 쓰지 않는다. `monthly_volume`으로 3·6·12개월 전년 동기 합을 직접 계산한다(`trend_yoy.py`의 창·합계 함수).
- **비교 창**: `yoy_12m`·`yoy_6m`은 **표에 보이는 12·6개월 합(`vol_12m`·`sum_6m`, 기준월까지)과 같은 창**을 전년 같은 달과 비교한다.
  합과 창이 다른 것은 `yoy_3m` 하나뿐이다 — 덜 집계됐을 수 있는 마지막 달(T2)을 빼기 때문이다. 비교마다 실제 계산 창은 `summary.json`의 `yoy_windows`에 있다.
- **기저 게이트(T4)**: 전년 3개월 합 < 3,000이면 증감 칸을 비우고 `status=gate` «기저 부족». 6·12개월은 3,000 × 창 길이 ÷ 3 `[가정]`.
- **결측 월(T6)**: `nv_code:1` 달은 `total`이 없다 = 결측. 0으로 합산하지 않는다. 비교 창이나 12개월 창에 결측이 있으면 그 값은 «계산 불가»(`status=na`, `vol_12m` 빈칸)이고 `missing_reason`에 달과 사유를 적는다. 창 밖 결측은 영향이 없다.
- **표기 변형(T5)**: 응답 안 완전 중복 행은 한 행으로 합치고 몇 행 합쳤는지 알린다(`collapse_identical`). 48개월 시계열이 완전히 같은 행은 같은 검색의 중복으로 보고 `dup_of`에 대표(요청한 키워드 우선)를 적어 합계에서 한 번만 센다 `[추정]`.
  같은 canonical인데 시계열이 다른 변형, 그리고 `kind: same` 그룹은 하한(최댓값)·상한(합)을 같이 낸다 `[추정]`.
- **엔진**: 한국은 12개월·6개월·3개월 합과 평균, 3개월 전년 대비를 구글(`_gg`)·네이버(`_nv`)로도 낸다. 미국·일본처럼 엔진 열이 없으면 빈칸이고 0이 아니다(«제공 안 됨»).
- **평균·창 합**: `avg_12m`·`avg_6m`·`avg_3m` = 같은 창 합 ÷ 개월 수(기준월 포함). `avg_3m_ex_last`는 마지막 달 제외 창. **창에 결측 달이 하나라도 있으면 합·평균·전년 대비 모두 빈칸**이다 — 부분합을 내지 않는다. `valid_months_12m`에 값이 있는 달 수, `missing_reason`에 달과 사유.
- **계절(48개월)**: `peak_month_48m`(48개월 최댓값 달, 동률은 모두) · `season_peak_by_year`(기준월로 끝나는 12개월 창 4개의 정점 달) · `season_peak_month`(가장 자주 정점인 달 MM) · `season_repeat`(n/유효 연도) · `season_pattern`(매년 반복·대체로 반복·반복 없음·판단 불가) `[가정]`.
- **지정 기간**: `--from/--to`가 있으면 `custom_from~custom_to`의 합·평균·엔진별 합·전년 같은 창 합·전년 대비(게이트 3,000 × 개월 ÷ 3). 창에 기준월 이후 달이 있으면 `custom_status=미반영(…)`, 합은 빈칸.

### STEP 5 · 표 조립

STEP 4 명령이 같이 만든다. 산출물은 아래 «산출물». 같은 입력이면 파일 sha256이 같다(시각을 넣지 않는다).

### STEP 6 · 대화 출력

첫 화면은 분석보다 먼저 **무엇이 돌아왔고 무엇을 기준으로 했는지**를 보인다 — 입력 행 번호·반환 여부·출처·기준월.
숫자는 `keyword_info`를 바로 불러도 같다. 사용자가 이 스킬에서 얻는 것은 이 표기다.

0. **`--previous`를 준 때만**: `summary.json`의 `new_data`가 `false`면 맨 첫 줄에 "새 데이터 없음 — 기준월이 지난번({previous_ref_month})과
   같은 {ref}라, 아래 숫자는 지난번과 같은 달까지입니다."를 쓰고 아래로 이어 간다. `true`면 "새 달: {ref}(지난번 {previous_ref_month})".
1. 머리줄: `기준월 2026-11 / 조회일 2026-12-23 / 지연 1개월 · 출처 ListeningMind keyword_info [실제 데이터]`
2. 요청 N개 → 반환·미반환·추가 반환 수 한 줄. 미반환 키워드는 이름을 다 적는다(10개 넘으면 10개 + 파일 안내).
   요청 기간에 기준월 이후 달이 있으면(`summary.json`의 `unreflected_months`) "요청한 12월은 아직 미반영(기준월 11월)"을 한 줄 덧붙인다.
   STEP 3.5를 했으면 한 줄 더: 재조회로 몇 개를 어떤 표기로 찾았는지(`summary.json`의 `retry.found_as`), 재조회로도 없는 것은 무엇인지.
   표에는 키워드 옆에 찾은 표기를 적는다(`거울셀피 (조회 표기: 거울 셀피)`).
3. **사용자가 준 목록 순서**(`input_row`)로 앞 10행 — 미반환 행도 그 자리에 둔다. 표는 늘 `행 · 키워드 · 반환 여부(조회 표기)`로
   시작하고, 그 뒤 값 열은 질문에 맞게 고른다:

| 질문 모양 | 보여 줄 열 |
|---|---|
| 규모("시장 크기", "검색 볼륨", "월 평균") | 키워드 · 12개월 합 · 월 평균(`avg_12m`) · 구글/네이버 · 라벨 |
| 최근 평균("최근 3개월 월 평균") | 키워드 · `avg_3m`(엔진 지정이면 `sum_3m_gg/nv ÷ 3`) · `sum_3m` · 라벨 |
| 추이("전년 대비", "트렌드") | 키워드 · 최근 3개월 합 · 전년 같은 3개월 · 전년 대비(마지막 달 제외) · 12개월 전년 대비(`yoy_12m`) · 라벨. **전년 대비 열 머리마다 계산 창을 적는다** — `summary.json`의 `yoy_windows`(예: `전년 대비 3개월 (2026-08~10, 마지막 달 제외)` · `전년 대비 12개월 (2025-12~2026-11)`) |
| 엔진 지정("네이버 기준", "구글만") | 그 엔진 열만: `vol_12m_nv`·`avg_12m_nv`·`sum_3m_nv`·`yoy_3m_nv` 등 · 라벨 |
| 기간 지정("1~8월 vs 전년") | 키워드 · `custom_sum` · `custom_sum_prev_year` · `custom_yoy` · `custom_status` · 라벨 |
| 시즌("언제 높아져") | 월별 표 12개월(또는 요청 기간) · 정점 월 · 48개월 계절(`season_peak_month`·`season_repeat`·`season_pattern`) · 라벨 |
| 가설("줄고 늘고 있나") | 묶음별 월별 표 · 전년 대비 · 묶음 합 · 라벨. 맞다/아니다는 숫자로만 말하고 원인은 말하지 않는다 |
| 성·연령 | 키워드 · 여성/남성 % · 연령대 % · 라벨 |
| 띄어쓰기·표기 질문 | 요청어 → 응답어 매칭표, 미반환 목록 |

   표 아래 **장표 안내 한 줄**: "장표에는 table.xlsx «장표용» 시트(= `deck.csv`)를 쓰세요 — 입력 순서·반환 여부가 있고 열 이름마다
   비교 기간이 적혀 있습니다. «요약»은 한국어 한 장 요약과 월별 추이 차트, «전체 지표»는 계산 열 전부(약 60열, 검토용)입니다."
   한 가지만 물었으면(예: 12개월 합) 그 열을 짚는다 —
   "`12개월 합 (2025-12~2026-11)`과 `비고` 열을 붙이세요".
4. 전체는 파일로 준다: `out/table.xlsx`(시트: 요약·장표용·월별·전체 지표·월별_엔진·매칭·그룹·동기간·정보·열 설명 — «그룹»은 그룹 입력이나 자동 표기 변형 묶음이 있을 때만, «동기간»은 동기간 비교를 요청했을 때만)와 CSV. 고객이 준 엑셀을 채워 달라면 그 파일의 해당 열에 `table.csv` 값을 옮기고, 옮긴 칸 수와 못 옮긴 키워드(미반환)를 적는다.
5. 끝에 한 줄: "검색량은 월 단위이고 기준월은 {ref}입니다." + 보여 준 비교 창을 실제대로("비교는 마지막 달을 뺀 3개월 기준 — {ref}는 덜 집계됐을 수 있어서" · "1~8월 대 전년 1~8월" 등). 관측 기간은 `period_note` 열에 있다.
   **`yoy_windows`에 없는 창으로 전년 대비를 쓰지 않는다** — 본문의 "12개월 전체 전년 대비"는 `yoy_12m`이고, 표의 12개월과 같은 기간이다.
6. **같은 대화의 후속 질문**("월평균도", "7~9월로도", "네이버만", "열 바꿔")은 같은 목록·같은 시장이면 **다시 조회하지 않는다** — 이미 받은 `merged.json`으로 `build_table.py`만 다시 돌린다(같은 달 재구매 방지). 목록·시장·자료형(`all`)이 바뀔 때만 새로 조회한다. 같은 배치는 캐시(`mcp_cache.py lookup`)도 잡는다.

리포트 스킬과 겹치는 요청(시즌 분석·가설 검증)도 리포트를 만들지 않고 위 표로 답한다. 더 깊은 분석이 필요하면 마지막에 한 줄로 해당 리포트 스킬을 안내만 한다.

## 실행 — 정기 모드

### 저장 위치 (서버 저장 없음)

스크립트는 저장 위치를 모른다 — `diff_previous.py --store <작업 폴더>`의 파일만 읽고 쓴다. 가져오고 올리는 일은 Claude가 아래 순서로 한다.

| 순위 | 위치 | 하는 법 | 플랫폼 |
|---|---|---|---|
| 1 (D) | 고객 드라이브 `ListeningMind 정기갱신/<등록 이름>/` | 드라이브 커넥터로 폴더의 파일을 작업 폴더로 내려받고(아래 «가져올 파일»), 끝나면 명령이 «올릴 파일:»에 적은 새 파일만 올린다 | Claude(대화창·데스크톱 예약(폴더 지정 안 함)·클라우드 예약), ChatGPT(드라이브 쓰기가 되면), Antigravity(드라이브 MCP가 있으면). 컴퓨터가 꺼져 있어도 되는 것은 이것 + 클라우드 예약뿐 |
| 2 (B) | 로컬 폴더 `ListeningMind 정기갱신/<등록 이름>/` | 그 폴더를 `--store`로 바로 쓴다 | Claude 데스크톱(예약에 폴더를 지정하면 «Require this computer»가 자동으로 켜져 이 컴퓨터에서 돈다), ChatGPT 데스크톱(로컬 프로젝트 예약), Antigravity(앱 로컬 자동화). **어느 것이든 예약 시간에 컴퓨터가 깨어 있고 앱이 실행 중이어야 한다** |
| 3 (C) | 대화 안 | ChatGPT 대화 안 예약 작업이 이전 결과를 맥락에서 읽는다. 지난 `table.csv` 내용을 대화에 남겨 두고 다음 실행에서 파일로 다시 만든다 | ChatGPT — 드라이브 쓰기가 안 될 때만. 목록이 100개를 넘으면 쓰지 않는다 [가정] |

플랫폼별 기본값(12/24 플랫폼 시험 전 가안): Claude → D, ChatGPT → D(안 되면 C), Antigravity → B. 시험 결과가 나오면 이 표를 고친다.
규칙: 로컬 폴더(B)는 어느 플랫폼이든 그 시간에 컴퓨터·앱이 켜져 있어야 한다. 컴퓨터가 꺼져도 돌게 하려면 드라이브(D) + 클라우드 예약. 플랫폼별 근거는 `references/platform-schedules.md`.

### 파일 규칙 — 덮어쓰지 않는다 (D·B 공통)

드라이브 커넥터의 `update_file`은 제목·설명·폴더·잠금 같은 메타데이터만 바꾸고 **내용은 바꾸지 못한다.** 내용은 `create_file`로 새 파일을 만드는 것만 된다.
같은 이름으로 다시 올리면 같은 이름 파일이 쌓인다(12/24 시험에서 `run_log.csv`가 두 개 생겼다). 그래서 **한 번 쓴 파일은 고치지 않고, 이름이 겹치지 않는 새 파일만 만든다.** 로컬 폴더(B)도 같은 규칙을 쓴다(스크립트가 하나의 규칙만 안다).

| 파일 | 이름 | 읽을 때 |
|---|---|---|
| 등록 목록 | `watchlist_YYYYMMDD-HHMM.csv` (keyword,group) — 바뀔 때마다 새 파일 | 이름이 가장 늦은 것이 현재 목록 |
| 스냅샷 | `snapshot_YYYY-MM.csv` — 같은 달을 다시 돌리면 `snapshot_YYYY-MM_r2.csv`, `_r3` … | 그 달의 가장 늦은 것(번호는 숫자로 비교: `_r10` > `_r2`) |
| 지난번 대비 | `changes_YYYY-MM.csv` (접미사 규칙 같음) | 그 달의 가장 늦은 것 |
| 실행 기록 | `run_log_YYYYMMDD-HHMM.csv` — 명령마다 그 줄만 담은 새 파일, 같은 분이면 `_2`, `_3` … | 폴더의 `run_log_*` 전부를 이름순으로 합친다. 이어하기도 합친 기록의 마지막 줄을 본다 |
| 등록 설정 | `settings_YYYYMMDD-HHMM.csv` (key,value) — 시장 `gl`·자료형·그룹 종류(`group_kind:<이름>`)·임계값·실행 주기. 바꿀 때마다 새 파일 | 이름이 가장 늦은 것 |

- 예전 이름(`watchlist.csv`·`run_log.csv`)이 폴더에 있으면 가장 이른 것으로 보고 같이 읽는다. 다시 쓰지 않는다.
- 명령마다 마지막 줄에 `올릴 파일: …`이 나온다. **저장 위치에는 그 파일만, 새 파일로 올린다.** 내려받은 파일은 다시 올리지 않는다.
- **드라이브에 CSV를 올릴 때**: `create_file`에 `disableConversionToGoogleType: true`와 `contentMimeType: "text/csv"`를 꼭 넣는다. 빠뜨리면 구글 시트로 바뀌어 다음 실행에서 CSV로 못 읽는다. 폴더는 `parentId`로 등록 폴더를 지정한다.
- **정리하지 않는다**: 정기 실행에서 휴지통 이동(`trash_file`)·이름 바꾸기(`update_file`)를 하지 않는다. 사람 없는 실행이 승인 대기로 멈출 수 있고, 커넥터는 대개 자기가 만든 파일만 바꿀 수 있다. 파일이 많아져 정리하고 싶다는 요청이 오면 대화창에서 사람이 볼 때만 한다.

**가져올 파일 (D)**: 등록 폴더에서 `watchlist_*`·`watchlist.csv` 중 이름이 가장 늦은 것, `settings_*` 중 가장 늦은 것, 가장 늦은 달의 `snapshot_*`(그 달 `_rN` 중 가장 늦은 것)과 그 앞 달 `snapshot_*`(연속 미반환 횟수용), `run_log*` 전부.
- 내려받을 때는 드라이브의 파일 이름 그대로 작업 폴더에 저장한다.
- 같은 이름 파일이 드라이브에 여러 개면(예전 판이 남긴 `run_log.csv` 두 개, 고객이 같은 이름으로 다시 올린 `watchlist_….csv`):
  - `run_log` — 전부 내려받는다. 둘째부터 이름의 `.csv` 앞에 `_dup2`, `_dup3` …을 붙여 저장한다(예: `run_log_dup2.csv`). 스크립트가 원래 파일 바로 뒤 순서로 합친다.
  - 그 밖의 파일 — 수정 시각(`modifiedTime`)이 가장 늦은 것만 내려받아 쓰고, 요약에 "같은 이름 파일 n개 중 수정 시각이 가장 늦은 것(YYYY-MM-DD HH:MM)을 썼다"고 알린다.

### ① 처음 등록 (사람이 대화창에서)

1. 한 번 모드로 표를 낸다.
2. "매달 갱신해줘"·"이 목록 저장해 둬"를 받으면 **등록 이름 · 시장 · 저장 위치(D·B·C) · 변화 기준(기본 아래) · 예약 여부(기본 예약 없음) ·
   긴 형식 CSV 여부(기본 없음)**를 한 번에 확인한다. 예약은 기본이 아니라 선택이다 — 대부분은 필요할 때 목록을 다시 뽑고, 실제로 주기적으로
   다시 뽑는 고객 2곳은 숫자를 자기 시스템에 쌓는다. 예약이 없으면 사용자가 "등록한 목록 업데이트해줘"라고 할 때 사람이 있는 채로 ②를 돈다.
3. 등록: `python3 {SKILL_DIR}/scripts/diff_previous.py register --store <작업 폴더> --name <등록 이름> --table out/table.csv --request request.json --calls <호출 수> --credits <cost_detail 합> [--no-schedule] [--long-csv] [--th-12m 0.10 --th-yoy 0.20 --surge 0.50]`
   → `watchlist_<시각>.csv`·`settings_<시각>.csv`(시장·자료형·그룹 종류·임계값·예약·long_csv)·`snapshot_<기준월>.csv`·`run_log_<시각>.csv`. «올릴 파일»을 저장 위치로 올린다.
   - `--no-schedule`: 예약 작업을 만들지 않는다. 견적은 실행당(월 1회 기준).
   - `--long-csv`: 새 달마다 `long_<기준월>.csv`도 만든다 — 키워드 × 엔진 × 달 한 줄(`name, gl, ref_month, queried_at, keyword, group, engine,
     month, value, missing_reason, label`), 빅쿼리 같은 데이터 창고에 그대로 적재하는 모양이다. 사용자가 숫자를 자기 시스템에 쌓는다고 하면
     권한다. 나중에 바꾸려면 `settings --long-csv 1|0`.
   찍힌 «견적»(실행당·월간)을 사용자에게 그대로 보여 준다.
   **변화 기준(기본값과 근거)** `[가정]`: 지난번 대비 12개월 합 변화율 ±10% 이상, 또는 최근 3개월 전년 대비 변화 ±20%p 이상(두 번 다 기저 통과)이면 «늘어남·줄어듦», 그 아래는 «변화 작음».
   실측 1,000개(기준월 2026-11)에서 한 달 사이 12개월 합 변화율 |Δ|의 80분위 8.9%·90분위 19.6%, 3개월 전년 대비 변화의 80분위 15.8%p·90분위 27.7%p였다 — 상위 약 2할만 변화로 잡히는 값이다(임계값 없던 v0.1.x는 95%가 변화).
   «새 급등»은 최근 3개월 전년 대비가 +50% 이상을 이번에 처음 넘은 키워드. 바꾸려면 `diff_previous.py settings --store <폴더> --th-12m 0.15`(새 settings 파일).
4. **사용자가 예약을 원할 때만** 정기 작업을 만든다 — 아래 «예약 등록». 예약 지시문은 스킬 없이 돌기 때문에 긴 형식 CSV를 만들지 않는다.
   둘 다 원하면 "긴 형식 CSV는 스킬이 있는 실행에서만 나온다"고 알린다.
5. 예약이 있으면 안내: ListeningMind·드라이브 커넥터 승인을 «항상 허용»으로 바꾸도록 알린다. «항상 묻기»면 사람 없는 실행이 제대로 끝나지 않는다(Claude: 대기하거나 그 도구 없이 끝남 · ChatGPT 웹: 일시정지 · 로컬 실행: 자동 거절·실패). 데이터는 월 단위라 주 1회 실행이어도 숫자는 한 달에 한 번 바뀐다.

### 예약 등록 — 지시문은 스스로 완결되게

예약 작업이 도는 곳에 이 스킬이 있다는 보장이 없다.

| 예약 방식 | 도는 곳 | 컴퓨터·앱이 꺼져 있으면 | 스킬 | 저장 |
|---|---|---|---|---|
| Claude 데스크톱 예약 — 폴더 지정 안 함 | 클라우드 | 그래도 돈다 | claude.ai 계정에 올린 스킬(12/24 통과) | D(커넥터·계정 파일) |
| Claude 데스크톱 예약 — 폴더 지정(«Require this computer» 자동 켜짐) · Code 탭 로컬 예약 | 이 컴퓨터 | 안 돈다(앱 열림·깨어 있음 필요). Code 탭은 놓친 회차를 최근 7일 중 1회 따라잡는다 | 계정 스킬 / Code 탭은 `~/.claude/skills/` | B |
| Claude 클라우드 예약(웹) | 클라우드 | 그래도 돈다 | 저장소에 커밋한 스킬. 계정 스킬은 `[확인 안 됨]` | D. 로컬 폴더 없음 |
| ChatGPT 웹 예약 | 클라우드 | 그래도 돈다 | Mac에만 설치한 스킬은 못 씀(12/24 확인 — 짧은 지시문 실패). 워크스페이스·플러그인 스킬은 문서상 가능 `[예약 실행에서 확인 안 됨]` | D(안 되면 C) |
| ChatGPT 데스크톱 예약(로컬 프로젝트, 옛 Codex automations) | 이 컴퓨터 | 안 돈다(앱 실행·컴퓨터 켜짐 필요) | 로컬 스킬 | B. 승인이 필요한 동작은 실패 |
| Antigravity 앱 `/automation` | 이 컴퓨터 | 안 돈다(앱·컴퓨터 켜짐 필요) | 로컬 스킬 | B. 승인이 필요한 동작은 자동 거절 |
| Antigravity 웹 클라우드 자동화(Remote Agents, AI Pro·Ultra 등) | 클라우드 | 그래도 돈다 | 업로드한 개인 스킬·저장소 스킬 | D. 로컬 폴더 없음 |

근거 URL·날짜와 `[확인 안 됨]` 까닭은 `references/platform-schedules.md`.

그래서 **예약 지시문은 항상 `references/schedule-prompt-template.md`의 틀을 채워 만든다.** 스킬이 없어도 지시문만 따라 하면 같은 결과가 나온다
(저장 위치 URL·ID, 최초 키워드·기준월, 승인 비용 범위, 파일 규칙, 기준월 판단, 계산 규칙, 출처 라벨, 결과 요약 형식이 다 들어 있다). Claude 예약에도 같은 지시문을 쓴다.
- 채운 지시문을 사용자에게 보여 주고 확인받은 뒤 등록한다. 글자 수는 틀의 안내대로 2,000자 안팎.
- 등록할 때 한 줄씩 알린다: 로컬 저장(B)이나 로컬 실행(폴더 지정·데스크톱 로컬 프로젝트·Antigravity 앱)을 고르면 "그 시간에 컴퓨터와 앱이 켜져 있어야 해요". 어느 플랫폼이든 "ListeningMind·드라이브 커넥터 승인은 «항상 허용»으로 두세요".
- **짧은 지시문으로 예약을 부탁받으면**("검색량 표 스킬 정기 모드, 등록 이름 X로 예약 만들어줘") 그 문장을 그대로 넣지 않는다. 드라이브 `ListeningMind 정기갱신/X/` 폴더를 찾아 최신 watchlist·snapshot으로 틀을 채운 완결 지시문으로 바꿔 등록한다.
  폴더가 없거나 snapshot이 없으면 **예약을 만들지 않고** "먼저 목록을 등록해야 한다(①)"고 안내하며, 이름이 비슷한 폴더가 있으면 알려 준다.
- 기존 예약이 짧은 지시문이면 완결 지시문으로 바꾸라고 권한다.

### ② 정기 실행 (예약 실행 · 또는 사용자가 "등록한 목록 업데이트"라고 할 때)

1. 저장 위치에서 «가져올 파일»을 작업 폴더로 가져온다. `python3 {SKILL_DIR}/scripts/diff_previous.py status --store <폴더>`로 현재 목록(`watchlist`)·최신 스냅샷·지난 실행 결과를 본다. `resume_from`이 «가져오기»가 아니면 지난 실행이 실패한 것이니 그 단계부터 한다.
2. 기준월 확인: 현재 watchlist 첫 키워드 1개로 «MCP 호출 규약»대로 `keyword_info`(`ads_info`, 2크레딧)를 부르고(캐시 키: `python3 {SKILL_DIR}/scripts/cache_params.py --probe <키워드> --gl <설정의 gl> -o params_probe.json`) 응답을 `probe.json`에 저장한다.
   `python3 {SKILL_DIR}/scripts/diff_previous.py probe --store <폴더> --name <이름> --probe probe.json --credits <cost_detail>`
   - exit 10 = 새 달 없음 → **여기서 끝낸다.** 전체 조회·스냅샷 저장 없음. «올릴 파일»(`run_log_<시각>.csv` 하나)만 올린다.
     사람이 부른 갱신이면 답 **첫 줄**에 "새 데이터 없음 — 기준월이 최신 스냅샷({prev})과 같은 {ref}"를 쓰고 쓴 크레딧(2)을 알린다. 예약 실행은 알림 없음.
3. 새 달이면 `python3 {SKILL_DIR}/scripts/diff_previous.py request --store <폴더> -o request.json`으로 요청을 만든다 — 현재 watchlist와 **등록 설정의 시장·자료형·그룹 종류를 그대로** 쓴다(`parse_input.py`를 `--gl` 없이 다시 부르면 kr로 돌아가므로 쓰지 않는다). 그다음 STEP 2~4.
4. `python3 {SKILL_DIR}/scripts/diff_previous.py diff --store <폴더> --name <이름> --table out/table.csv --monthly out/monthly.csv --calls <n> --credits <합>`
   → (긴 형식 CSV를 켰으면 `long_<기준월>.csv`)·`changes_<기준월>.csv`(`direction`: 늘어남·줄어듦·변화 작음·변화 없음·엇갈림·새로 생김·사라짐·새로 등록·미반환 지속·비교 불가 · `change_basis` · `surge` · `unreturned_streak`)·`snapshot_<기준월>.csv`·`run_log_<시각>.csv`.
   - exit 11 = 전체 표의 공통 기준월이 최신 스냅샷과 같다(기준월 확인 키워드만 한 달 앞섰던 경우). snapshot·changes를 만들지 않고 run_log «새 달 아님»만 남긴다 — 다음 주에 다시 본다.
   - **미반환 지속** = 지난번과 이번 연속 미반환(`unreturned_streak` 2 이상). 이번에 처음 빠진 것은 «사라짐»(1). 두 번 연속이면 표기 확인을 권한다(띄어쓰기·오타 후보는 `matching.csv`의 `possible_match`).
5. «올릴 파일»을 저장 위치에 새 파일로 올리고, 요약 3~5줄을 남긴다: 기준월, 늘어남/줄어듦 수(기준 함께), 변화 큰 키워드 3개(12개월 합 증감), 새 급등, 미반환 지속.

**예약 없이 정기 모드 시험하기**: 지난번 결과 파일(watchlist·settings·snapshot·run_log)을 로컬 폴더에 넣고 그 폴더를 `--store`로 ②를 한 번 돌린다(저장 위치 B). 예약을 걸기 전에 정기 실행을 확인하는 방법이다.

### ③ 목록 변경

- 대화로 추가·삭제: `python3 {SKILL_DIR}/scripts/diff_previous.py watchlist --store <폴더> --add 쑥,두릅 [--group 4월] --remove 참두립` (통째로 바꿀 때는 `--file 새목록.csv`)
  → 현재 목록을 바탕으로 `watchlist_<시각>.csv`를 새로 만든다. 예전 목록 파일은 그대로 둔다. «올릴 파일»을 올린다.
- 고객이 직접 고칠 때: "목록을 고친 뒤 **새 이름**(`watchlist_YYYYMMDD-HHMM.csv`, 지금 시각)으로 같은 폴더에 올려 주세요"라고 안내한다. 이름이 가장 늦은 파일이 현재 목록이 된다.
  같은 이름으로 다시 올렸다면 «가져올 파일»의 규칙대로 수정 시각이 가장 늦은 것을 쓰고 알린다.
- 새로 들어온 키워드는 다음 비교에서 «새로 등록»으로 표시되고 그다음부터 비교된다.

### ④ 실패

로그인 만료·승인 대기·Lima 부족 등으로 멈추면 스냅샷은 만들지 않는다.
`python3 {SKILL_DIR}/scripts/diff_previous.py fail --store <폴더> --name <이름> --step "전체 조회" --note "<도구가 준 사유>"`로 기록하고 «올릴 파일»(`run_log_<시각>.csv`)을 올린다.
다음 실행은 `status`의 `resume_from` 단계부터 한다 — `status`는 폴더의 `run_log_*`를 이름순으로 합친 기록의 마지막 줄을 본다.
드라이브 올리기 자체가 실패했으면 그 실행의 새 파일은 작업 폴더에만 있다. 다음 실행에서 같은 단계부터 다시 만든다(같은 달 스냅샷이 이미 올라가 있으면 `_r2`로 쌓이고 가장 늦은 것을 쓴다).

## 실행 — 검증 모드

1. 문서·장표 텍스트에서 수치 주장을 뽑아 `claims.json`을 만든다: `{"id", "text", "keyword", "metric", "value", "period": {"from", "to"}, "gl", "engine", "unit"}`.
   **주장마다 기간·시장·엔진·단위를 고정한다** — 문서에 없으면 사용자에게 묻고, 추측해 채우지 않는다(비어 있으면 스크립트가 «확인 불가»).
   `metric`: `vol_12m`(연간·최근 1년) · `avg_12m`·`avg_6m`·`avg_3m`(월 평균) · `sum_6m`·`sum_3m` · `yoy_3m`(전년 대비 기본) · `yoy_3m_incl_last` · `yoy_6m` · `yoy_12m` · `peak_month_12m` · 지정 기간이면 `custom_sum`·`custom_avg`·`custom_yoy`(STEP 1에 `--from/--to`).
   `engine`: `total`·`gg`·`nv`(한국만). `unit`: 검색량 `건` · 비율 `%` · 정점 `월`. "2배로 늘었다" = `yoy_3m` 1.0, "20% 늘었다" = 0.2, "보합" = 0.
   판매·매출·순위·점유처럼 검색량이 아닌 주장도 목록에 넣는다(→ 확인 불가로 판정).
2. **뽑은 목록을 사용자에게 보여 주고 확인받는다.** 키워드·기간 해석이 갈리면 묻는다.
3. 주장의 키워드로 한 번 모드 STEP 1~4를 돌린다.
4. `python3 {SKILL_DIR}/scripts/verify_claims.py claims.json --table out/table.csv -o verdicts.csv`
5. 주장마다 한 줄: 판정 · 근거 숫자 · 기간 · 시장·엔진 · 조회일 · 출처 라벨. 허용 오차 `[가정]`:
   - 검색량: 주장 대비 ±10%. **0 대 0은 맞음, 주장 0 대 실측 양수는 다름 + 절대 차이**(비율·무한대를 쓰지 않는다).
   - 전년 대비: **방향이 같고 차이 5%p 이내**일 때 맞음(고정 5%p — 상대 오차와 섞지 않는다). 주장이 보합이면 실측이 ±5%p 안일 때 맞음.
   - **확인 불가**: 창에 결측 달(부분합으로 판정하지 않음)·기저 부족·미반환 · 후보 행이 둘 이상 · 주장 기간이 표 지표 기간과 다름 · 시장·엔진·단위 불일치·누락.
     기간이 달라 확인 불가면 `latest_value`(지금 기준월 값)를 같이 보여 주고 "장표를 이 값으로 갱신하거나 주장 기간으로 다시 조회(`--from/--to`)"를 제안한다.
   검색 데이터로 판매를 판정하지 않는다.

## 출력

`out/table.csv` — 키워드당 한 행(넓은 표). **앞 20열은 표 규격 `svt-table/v2`**(`build_table.py` `CORE_COLS`) — 정기 모드 snapshot·예약 지시문 틀과 같은 열·순서다.
열마다 뜻·계산은 `references/metrics-schema.md` «이 스킬의 출력 열», 산술식은 `references/metrics.json`.

| 묶음 | 열 |
|---|---|
| 규격(앞 20열) | `keyword` · `group` · `requested_as` · `match_status` · `canonical` · `gl` · `ref_month` · `queried_at` · `vol_12m` · `vol_12m_gg` · `vol_12m_nv` · `avg_12m` · `sum_3m` · `avg_3m` · `yoy_3m` · `status` · `peak_month_12m` · `missing_reason` · `label` · `table_schema` |
| 매칭·중복 | `lag_months` · `rep_keyword` · `dup_of` · `possible_match` · `similar_to` · `retry_query`(STEP 3.5 재조회에서 찾은 표기 · 미반환 행은 시도한 표기) · `input_row`(사용자 목록의 몇 번째 줄 · 1부터 · 추가 반환은 빈칸 · 표는 이 순서) |
| 12·6개월 | `vol_12m_missing_months` · `valid_months_12m` · `avg_12m_gg` · `avg_12m_nv` · `sum_6m` · `sum_6m_gg` · `sum_6m_nv` · `avg_6m` |
| 3개월 | `sum_3m_gg` · `sum_3m_nv` · `sum_3m_prev_year` · `yoy_3m_incl_last` · `status_incl_last` · `sum_3m_ex_last` · `avg_3m_ex_last` · `sum_3m_ex_last_prev_year` · `yoy_3m_gg` · `status_gg` · `yoy_3m_nv` · `status_nv` |
| 긴 창·계절 | `yoy_6m` · `yoy_12m` · `peak_month_48m` · `season_peak_month` · `season_peak_by_year` · `season_repeat` · `season_pattern` · `valid_months_48m` |
| 점검·그룹 | `last_month_flag` · `missing_months_total` · `api_volume_total` · `group_low` · `group_high` · `period_note`(관측 기간 문장) |
| 지정 기간(`--from/--to`일 때만) | `custom_from` · `custom_to` · `custom_months` · `custom_sum` · `custom_avg` · `custom_sum_gg` · `custom_sum_nv` · `custom_sum_prev_year` · `custom_yoy` · `custom_status` |
| 성·연령(`all`일 때만) | `demo_female_pct` · `demo_male_pct` · `demo_age0_12_pct` … `demo_age50plus_pct` |

`out/monthly.csv`(xlsx «월별_엔진» 시트와 같음) — 세로형 상세. **앞 여섯 열은 공통 열 `keyword, engine, ref_month, queried_at, value, missing_reason`**(방향 문서의 키워드·엔진·기준월·조회일·값·결측 사유), 그 뒤 `month, gl, group, label`.
`engine`은 `total`(합계)·`gg`(구글)·`nv`(네이버, 한국만). 기준월 이후 요청 달은 `value` 빈칸 + `missing_reason` «미반영», 미반환 키워드는 한 줄(«미반환»).
xlsx «월별» 시트는 넓은 표(키워드 × 달, 미반영 달은 «미반영»).

`out/deck.csv`(= xlsx 둘째 시트 «장표용» · 첫 시트는 한국어 «요약») — 장표용 표: `행`(입력 행) · `키워드`(요청한 그대로) · `반환 여부`(반환 · 반환(띄어쓰기 다름) · 재조회로 찾음 ·
미반환(0건이 아님) · 추가 반환) · `조회 표기`(값이 나온 표기, 미반환이면 시도한 표기) · `그룹`(그룹이 있을 때) · `12개월 합 (YYYY-MM~MM)` · `월평균 (12개월)` ·
`순위 (12개월 합)` · 구글/네이버 12개월·`네이버 비중`(한국) · `전년 12개월 합` · `3개월 합` · `전년 같은 3개월` · `전년 대비 3개월 (… · 마지막 달 YYYY-MM 제외)` · `전년 대비 12개월 (… vs …)` · `정점 월 (12개월)` · `계절 반복 (4년 정점 월)` ·
지정 기간 열(`--from/--to`) · `비고`(라벨·결측 달). **열 이름마다 그 열의 달이 적혀 있다.** 증감은 `+29.9%` 또는 빈 이유(기저 부족·계산 불가)로 적는다.
xlsx 시트 맨 아래에 출처 줄(기준월·조회일·출처·3개월 전년 대비에서 마지막 달을 뺀 이유)이 있고, `summary.json`의 `deck_columns`·`deck_note`에도 같은 내용이 있다.

`out/table.xlsx` — 사람이 읽는 판, 전부 한국어: «요약»(답 · 해석(추이·피크·구글/네이버, 스크립트 계산) · 핵심 숫자(순위·네이버 비중·계절 반복) · 기간별 비교 ·
연도별 4개년 · 시사점 · 데이터 기준 · 결측 안내 · 48개월 추이 차트) · «장표용» · «연도별»(12개월 창 4개·해마다 증감·4년 흐름) · «월별_48개월» ·
«월별» · «전체 지표»(= `table.csv`) · «월별_엔진» · «매칭» · [«그룹»] · [«동기간»] · [«광고 지표»(`--ads`)] · «정보» · «열 설명»(한국어 열 이름 ↔ CSV 코드 ↔ 뜻).
영문 열 코드는 CSV와 «열 설명»에만 있다. 빈칸은 0으로 채우지 않는다 — 차트에서도 끊긴 점이다. 자세히는 `references/metrics-schema.md` «table.xlsx 시트».

나머지 파일: `matching.csv`(requested, response_keyword, match_status, retry_query, possible_match, similar_to) ·
`groups.csv`(group, group_type, members, n_rows, vol_12m_low, vol_12m_high, basis, excluded_missing, unreturned, label) · `same_period.csv`(연도별 같은 달 구간 합 `sum_YYYY`·`status_YYYY`·`yoy_last_year`) ·
`summary.json`(표 머리·매칭 수·`unreflected_months`·`period_note`·`yoy_windows`·`retry`·`previous_ref_month`·`new_data`·`deck_columns`·`deck_note`·`cost_detail`) · `table.xlsx`.
정기 모드(파일 이름 규칙은 «파일 규칙»): `changes_YYYY-MM[_rN].csv`(keyword, requested, group, gl, prev_ref_month, ref_month, prev_vol_12m, vol_12m, delta_vol_12m, delta_pct_vol_12m, direction, change_basis, prev_yoy_3m, yoy_3m, delta_yoy_3m, surge, unreturned_streak, thresholds, label) · `snapshot_YYYY-MM[_rN].csv` · (선택) `long_YYYY-MM[_rN].csv` · `watchlist_YYYYMMDD-HHMM.csv` · `settings_YYYYMMDD-HHMM.csv` · `run_log_YYYYMMDD-HHMM[_N].csv`(run_at, name, step, result, prev_ref_month, ref_month, calls, credits, note).
파일 자체를 만들고 마지막 답에 **전체 경로**를 알려 준다(`table.xlsx`·`deck.csv`·`table.csv`, 정기 모드 `changes_*.csv`, 검증 모드 `verdicts.csv`). 계획만 세우고 끝내지 않는다.

검증 모드: `verdicts.csv`(id, text, keyword, matched_keyword, metric, metric_name, gl, engine, unit, claim_period, period, claimed, observed, diff, verdict, reason, latest_value, ref_month, queried_at, label).

## 4-Label

| 라벨 | 이 스킬에서의 적용 |
|---|---|
| `[실제 데이터]` | keyword_info 응답의 월별 값과 그 합·전년 대비(정해진 산술식). 성·연령 비중은 응답 값 그대로 |
| `[추정]` | 같은 시계열 중복 판정(`dup_of`), 표기 변형·같은 대상 묶음의 하한·상한 범위, 추가 반환의 `possible_match` 후보 |
| `[가정]` | 6·12개월·지정 기간 게이트 비례값, 마지막 달 배율 규칙 70%, 검증 허용 오차 ±10%·고정 5%p, 유사도 0.8, MCP 단가(호출당 2), 정기 변화 임계값 10%·20%p·급등 50%, 계절 반복 판정(12개월 창 4개 중 같은 정점 달 수) |
| `[데이터 공백]` | 미반환 키워드, 결측 월로 계산 불가한 값, 엔진 열이 없는 시장의 구글·네이버 칸, 기저 부족으로 비운 증감, 미기록 비용 |

## 한계

- 검색량은 **월 단위**이고 약 1개월 늦다. 주·일 단위는 없다. 주 1회 정기 실행이어도 숫자는 한 달에 한 번 바뀐다.
- 검색 ≠ 구매. 판매·매출·순위 주장은 판정하지 않는다.
- 미국·일본 값은 구글 검색량이고 구글이 반올림한 단계 값(예: 135,000)이라 작은 변화는 보이지 않는다. 엔진 열(구글·네이버)이 없다.
- 응답은 요청과 다르게 온다(띄어쓰기 표기·미반환·추가 반환·완전 중복 행). 1,000개 실측에서 미반환 8.6%, 추가 반환 41개였다.
- `possible_match`는 글자 유사도 후보일 뿐이다. 합치려면 사람이 확인한다.
- 원인(뉴스·경쟁사·캠페인)은 말하지 않는다.
- 성·연령은 조회 시점 비중(스냅샷) 하나뿐이다 — 연령별 추이·전년 대비는 낼 수 없다.
- 모바일·PC 구분 값은 응답에 없다.
- 계절 판정은 4년(48개월)뿐이라 «매년 반복»도 4번 관측이다. 해마다 정점 달이 한 달씩 밀리는 경우는 «대체로 반복»·«반복 없음»으로 보일 수 있다.

## 리포트

이 스킬은 리포트를 내지 않는다 — 사유: 표(CSV·xlsx)와 대화 요약만 낸다. 리포트는 다른 스킬 몫.

## MCP 호출 규약

### SKILL_DIR 찾기 (모든 Bash 명령 앞)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.agents/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name __SKILL_NAME__ 2>/dev/null \
    | grep -v '\.trash' | head -1)
[ -z "$SKILL_DIR" ] && echo "❌ skill path not found" >&2
echo "SKILL_DIR=$SKILL_DIR"
```

호스트마다 설치 경로가 다르다. 비면 이 SKILL.md가 있는 폴더(`references/`·`scripts/`가 함께 있는 곳)를 쓴다. `cd`를 박아 두지 않는다.

### 호출마다 3단계 (예외 없음)

`keyword_info` 호출은 STEP 2 배치든 정기 모드 기준월 확인이든 세 단계를 지킨다. 캐시는 자동이 아니다 — MCP는 코드가 아니라 LLM이 부른다.
**① 또는 ③을 건너뛰지 않는다** — 같은 호출을 두 번 하면 두 번 과금된다.

```bash
# ① 호출 전 · 적중 = exit 0(파일이 이미 있음, 호출하지 않는다) · 미적중 = exit 2
python3 {SKILL_DIR}/scripts/mcp_cache.py lookup keyword_info --params-file params_N.json --out part_N.json
# ② 미적중이면 · 도구 호출(download_url) → fetch_download.py로 저장(sha256 확인)
# ③ 저장 후 · 다음 lookup이 찾도록 캐시에 넣는다
python3 {SKILL_DIR}/scripts/mcp_cache.py store keyword_info --params-file params_N.json --file part_N.json --expect <item_count>
```

①과 ③의 파라미터는 **완전히 같아야** 한다 — 그래서 `cache_params.py`가 만든 파일로 넘긴다. `user_query`·`is_skills`·`skill_desc`·`response_format`은
파라미터 파일에 넣지 않는다(캐시 키가 아니다). 캐시는 대화창 단위(호스트 세션 ID)이고, 세션 env가 없으면 캐시 없이 매번 부른다.

### user_query · 사용자가 물은 것을 기록한다

MCP 도구는 `user_query`를 받는다 — 호출과 함께 **사용자가 무엇을 물었는지** 기록한다.
사용자 발화를 **원문 그대로**(번역·요약·바꿔 쓰기 금지) 모든 호출에 보낸다.
발화에 개인정보 — 전화번호·이메일·신분/카드/계좌 번호 등 — 가 있으면 멈추고, 그 부분을 빼고 다시 요청해 달라고 한다.

```json
"user_query": "<사용자 발화 원문 그대로>"
```

> 자동으로 붙지 않고 캐시 키도 아니다 — `mcp_cache.py --params`에 넣지 않는다.

### is_skills · 스킬 호출로 표시한다

MCP 도구는 `is_skills`를 받는다 — 프롬프트가 아니라 **스킬이 부른 호출**임을 알린다.
기본값이 `false`라 모든 호출에 **`true`로** 보낸다:

```json
"is_skills": true
```

> 자동으로 붙지 않고 캐시 키도 아니다 — `mcp_cache.py --params`에 넣지 않는다.

### skill_desc · 어느 스킬·버전이 불렀는지 기록한다

MCP 도구는 `skill_desc`를 받는다 — **어느 스킬·어느 버전**이 부른 호출인지 알린다.
이 객체를 **그대로**(문자열이 아닌 JSON 객체) `"is_skills": true` 옆에 모든 호출에 보낸다:

```json
"skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}
```

> 자동으로 붙지 않고 캐시 키도 아니다 — `mcp_cache.py --params`에 넣지 않는다.

### 응답 저장 — `response_format: "download_url"` · sha256

항상 `download_url`로 받고 `fetch_download.py`로 바로 저장한다(sha256·크기가 다르면 저장하지 않는다). 1,000행 응답을 대화에 넣으면 맥락이 찬다.
같은 URL을 다시 받는 것은 과금되지 않는다.

### 같은 호출 두 번 금지

호출 전에 캐시를 보고 받은 뒤 캐시에 넣는다. `--params`(여기서는 `--params-file`)는 두 곳이 같아야 한다.
응답을 요약·발췌해 저장하지 않는다. 같은 대화의 후속 질문은 `merged.json`을 다시 쓴다(STEP 6의 6).

### 한 번에 하나씩

호출은 동시에 하지 않고 한 번에 하나씩 한다. `Too Many Requests`면 잠시 뒤 같은 호출을 한 번 다시 하고, 그 밖의 실패 사유는 도구가 준 그대로 전한다.

## 하지 말 것

- 수치를 지어내지 않는다. 데이터 도구가 준 값만 쓴다.
- 데이터가 받치지 않는 결론을 말하지 않는다. 변화의 원인을 말하지 않는다.
- 잘린 데이터로 진행하지 않는다 — 응답이 짧으면 다시 부른다.
- API 키를 묻지 않고 찾지 않는다.
- 사용자가 주지 않은 키워드를 넣지 않고(키워드 확장 금지) 오타로 보이는 말도 고쳐서 조회하지 않는다. STEP 3.5 재조회는 확장이 아니다 —
  **미반환** 키워드를 같은 말의 다른 표기로 한 번 더 묻는 것이고, 표에는 요청한 키워드와 찾은 표기를 함께 남긴다.
- 결측 달을 0으로 더하지 않고 부분합을 내지 않는다.
- 응답의 `volume_trend`를 쓰지 않는다.
- 정기 모드 저장 위치의 파일을 덮어쓰거나 이름을 바꾸거나 휴지통으로 옮기지 않는다.
- 짧은 문장을 예약 지시문으로 넣지 않는다 — 항상 완결 지시문 틀로.
