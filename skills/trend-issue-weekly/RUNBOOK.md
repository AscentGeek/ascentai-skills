# 매일 이슈 브리핑 · 예약 실행 절차 (RUNBOOK)

이 스킬의 본체는 **매일 브리핑**이다. 매일 아침 예약 실행이 한 장을 갱신하고, 주간·월간 정리는 매일 쌓인 기록을 모아 만든다.

이 문서는 클라우드 예약 실행의 **프롬프트로 그대로 붙여 쓰도록** 썼다. 위에서부터 순서대로
한다. 매번 빈 컴퓨터에서 시작하므로, 기록은 게시된 페이지 한 장에서 꺼내고 같은 주소로
다시 올려서 잇는다.

## 0. 이번 실행의 입력 (예약 작업을 만들 때 채운다)

| 이름 | 예 | 뜻 |
|---|---|---|
| `ARTIFACT_URL` | `https://claude.ai/...` | 지난주에 게시한 주간 이슈 페이지. **첫 주는 비워 둔다** |
| `BRAND` | `하늘 AI` | 페이지 제목에 쓰는 이름 |
| `PRODUCTS` | `하늘봇, 하늘 노트` | 우리 제품 이름 (쉼표, 선택). 풀에 '우리'로 더해져 직접 관련 이슈로 잡힌다 |
| `GEO` / `GL` | `KR` / `kr` | 구글 트렌드 나라 / trend_finder 나라 |
| `POOL_TSV` | `pool.tsv` | 첫 주에만 쓰는 키워드 풀 (열: keyword · group · category · brand · market · aliases). 둘째 주부터는 페이지 기록의 풀을 쓴다 |
| `CATEGORY` | `기술` | 풀의 추정 카테고리 (TSV 에 없을 때) |
| `FIELD` | `식음료` / `5` | 고객 분야 이름과 구글 분류 번호(여러 개 가능). 풀과 안 겹쳐도 같은 분류로 뜬 급상승을 "같은 분야" 후보로 본다. 분류표에 맞는 것이 없으면 비운다 |
| `EXCLUDE` | `e스포츠`, `lck` | 브랜드 이름이 다른 뜻으로 쓰일 때 빼는 말 (첫 주만. 이후는 기록에 쌓인 것을 쓴다) |
| `LIMA_BUDGET` | `30` | 이번 실행에서 쓸 리마 한도 (기본 30). plan 이 이 안에서 우선순위대로 자른다 |
| `WATCH_ADD` | `네이버 버드, 에이닷` | 지켜볼 목록에 더할 말 (쉼표로 구분, 없으면 비움). 기록에 쌓이고 상한 10개(지켜보는 중인 말만 셈) |
| `TOPICS` | `AI, 챗봇, 에이전트, LLM, 음성 비서` | 관심 주제어 (쉼표, 선택). 카테고리 칸에서 이 주제에 가까운 급상승을 위로 올린다. 한 번 주면 기록(settings)에 남아 다음 실행에도 이어지고, 새로 주면 바뀐다. 없으면 검색 수 구간 순 그대로 |
| `WATCH_REMOVE` | `에이닷` | 지켜볼 목록에서 뺄 말 (쉼표). 지우지 않고 "뺀 날"만 남긴다 — 월간 정리에서 다시 볼 수 있고, 다시 넣으면 이어진다 |

**구글 트렌드 이용 조건** — 자동으로 읽는 구글 트렌드 주소는 `/trending` 뿐이다 (`trends.google.com/robots.txt` 는
`/explore?` · `/trends/explore?` 를 막고 `/trending` 은 막지 않는다. 구글 약관은 robots.txt 를 어기는 자동 접근을 금지한다).
그래서 탐색 화면의 시간별 관심도는 읽지 않는다 — 예전 `HOURLY` 입력은 없앴다. 프롬프트에 `HOURLY=on` 이 남아 있어도
`weekly.py hourly` 는 "robots.txt 가 막은 화면이라 읽지 않는다"고 알리고 건너뛴다. 페이지는 항상 급상승 시작·끝 막대를 쓴다.
급상승 목록에서 온 값을 페이지에 다시 쓸 때는 "자료: Google 트렌드"를 밝힌다 (build 가 넣는다).

**쓰는 ListeningMind 도구** — `trend_finder` · `keyword_info` · `path_finder` 셋. 한도(`LIMA_BUDGET`) 안에서 plan 이 정한
호출만 한다. 우선순위: 우리 이슈 → 함께 볼 만한 이슈 → 지켜볼 목록 → 원래 있던 수요(`keyword_info` 1회) →
앞뒤 검색(`path_finder` 1회) → 추가 시드 키워드(이슈당 상한 때문에 빠진 별칭, 예: muse ai). 넘친 것은 plan 의 `cut` 에 남고
실행 결과에 적는다.

## 준비

```bash
git clone <이 저장소> repo && cd repo
SKILL_DIR="$PWD/skills/trend-issue-weekly"
W="python3 $SKILL_DIR/scripts/weekly.py"
# 작업 폴더는 저장소 밖에 둔다. 저장소 안에 두면 훅이 커밋하라고 하고, 실수로 원자료가 커밋될 수 있다.
WORK="${TMPDIR:-/tmp}/weekly-issue-$(date +%Y%m%d-%H%M)" && mkdir -p "$WORK/raw" "$WORK/out"
# 지켜볼 말은 맨 처음에 환경 변수로 둔다. select · plan · build 가 모두 읽으므로, 지켜볼 말이 급상승에 줄이 있으면
# 같은 실행에서 이슈 후보가 되고 조회된다. (notes 의 watch_add 는 build 때 기록에만 더해져 다음 실행부터 쓰인다)
export WATCH_ADD="${WATCH_ADD:-}"
export WATCH_REMOVE="${WATCH_REMOVE:-}"   # 같은 실행에서 넣고 빼면 빼기가 이긴다
export PRODUCTS="${PRODUCTS:-}"   # select · plan · build 가 모두 읽는다
export TOPICS="${TOPICS:-}"       # build 가 읽는다. 비우면 기록의 관심 주제어를 이어 쓴다
```

파이썬 표준 라이브러리만 쓴다. 설치할 것도, 띄울 브라우저도 없다.

## (가) 지난 기록 꺼내기

1. `ARTIFACT_URL` 이 있으면 Artifact 도구 `action: "read"` 로 읽는다. 화면에 보이는 결과는 길면 잘린다.
   **결과에 적힌 저장 파일(게시된 페이지 전체 HTML)** 을 `$WORK/prev.html` 로 복사해서 쓴다.
   이 파일은 기록(state)을 꺼내는 데도, 새로 받지 않은 칸을 이어 붙이는 데도(`build --carry-from`) 쓴다.
2. 기록을 꺼낸다.

```bash
$W state-extract --page "$WORK/prev.html" --out "$WORK/state.json"
# OK state v2 weeks=N pool=M last=YYYY-MM-DD ...
```

3. **쌓인 급상승 파일을 읽어 온다.** 페이지에는 실행마다 받은 급상승 목록이 `data/gt/<나라>/<날짜>.csv` 로 딸려 있다
   (구글 트렌드는 지난주를 다시 보여 주지 않으므로 이것이 유일한 지난 목록이다).

```bash
$W archive-list --state "$WORK/state.json" --days 35 > "$WORK/archive_paths.json"   # 읽을 경로 목록
```

   Artifact 도구 `action: "read"`, `url` = `ARTIFACT_URL`, `paths` = 위 JSON 목록(한 번에 256개까지)으로 읽는다.
   결과에 파일마다 저장된 곳이 나온다(기본 폴더, 승인 없이 저장됨). 그 폴더를 넘겨 작업 폴더로 모은다:

```bash
$W archive-collect --src "<Artifact read 가 저장한 폴더>" --root "$WORK/site"
```

   첫 주이거나 목록이 비면 건너뛴다. 읽기에 실패한 파일은 실행 결과에 적고 계속한다(그 날짜만 빠진다).

- `FAIL 3 페이지에 <pre id="state"> 가 없음` → 그 주소가 이 페이지가 맞는지 확인한다. 맞는데도
  없으면 **멈추고 알린다**(기록을 잃은 채 새로 시작하지 않는다).
- 첫 주(`ARTIFACT_URL` 없음)는 이 단계를 건너뛰고, 아래 명령에서 `--state` 대신
  `--pool "$POOL_TSV" --category "$CATEGORY"` 를 쓴다. 사람이 묶음별로 적은 초안(JSON)이면
  `$W pool-import --groups-json 초안.json --brand "$BRAND" --origin "직접 넣음" --out "$WORK/pool.json"` 으로
  바꾼다. 연관 검색어에서 고른 키워드면 `--origin "연관 검색어에서"`. 만든 방법은 페이지의 "키워드 풀" 칸에 그대로 보인다.
  첫 주 select 에는 `--gt-category <번호> --field-name <분야>` 와 `--exclude <말>` 을 직접 주고,
  notes 에 `field` · `exclude` 를 적으면 기록에 남아 둘째 주부터는 자동이다.

아래에서 `STATE_OR_POOL` 은 둘째 주부터 `--state $WORK/state.json`, 첫 주는
`--pool $POOL_TSV --category $CATEGORY` 를 뜻한다.

## (나) 급상승 받기 → 고르기 → 시드 키워드 정하기

```bash
# 급상승 목록은 실행당 나라마다 한 번만 읽고, 실패해도 다시 시도하지 않는다 — 구글 이용 조건(과도한 자동 요청 금지)을 지키기 위해서다.
$W fetch --geo "$GEO" --out-dir "$WORK/raw"          # 한 번만. 되풀이하지 않는다
GT=$(ls -t "$WORK"/raw/gt_$(echo $GEO | tr A-Z a-z)_168h_*.json | head -1)
# 다른 나라(참고) 칸: 일본·미국 목록도 매 실행 받는다 (나라마다 한 번씩, 실패하면 그 나라만 건너뜀)
$W fetch --geo JP --out-dir "$WORK/raw"; $W fetch --geo US --out-dir "$WORK/raw"
# 오늘 받은 목록을 하루 한 파일로 쌓는다 (같은 날 재실행은 덮어씀). 받은 나라만.
$W archive-add $(for f in "$WORK"/raw/gt_*_168h_*.json; do echo --gt "$f"; done) --root "$WORK/site"
$W select --gt "$GT" $STATE_OR_POOL --out "$WORK/selected.json"
```

- `fetch` 가 `FAIL 2`(네트워크·HTTP) · `FAIL 3`(목록 없음) · `FAIL 4`(읽기 실패)이면 다시
  시도하지 말고 **(나-2) 구글 트렌드가 막힌 주** 로 간다. 다른 경로로 우회하지 않는다.

### 판정 (`needs_judgement`)

`select` 표에서 `needs_judgement` 인 후보를 하나씩 본다. `reasons` 에 왜 걸렸는지,
`possible_same` 에 같은 시각에 뜬 다른 글자(한글↔영문)의 검색어가 있다.

- 이 브랜드·경쟁사·카테고리와 **관계있는 이슈**면 `keep`, 이름만 겹친 다른 뜻(음식·연예인·지명
  등)이면 `drop`.
- `possible_same` 이 같은 이슈(번역·음역, 예: 뮤즈 / muse)면 `aliases` 에 묶는다. 한 번 묶으면
  기록에 남아 다음 주부터는 자동으로 합쳐진다.
- 묶음이 틀렸으면 `group` 으로 바꾼다 (우리 · 경쟁 · 카테고리 · 지켜봄 · 고민 · 같은 분야).
- **같은 분야** 후보(구글 분류만 같은 것)는 근거가 가장 약하다. 급상승 목록에는 기사 제목이 없어 무슨 일인지
  모르는 경우가 많다. 묶인 검색어로 짐작이 되는 것만 남기고, 남길 때는 "무슨 일인지 확인 못 함"을 근거에 쓴다.
- 브랜드 이름이 다른 뜻(같은 이름의 구단·인물·게임)으로 잡히면 그 말을 notes 의 `exclude` 에 적는다. 다음 주부터
  select 와 이슈 기록 세기에서 자동으로 빠진다.
- 다 보고 남은 판정 대기는 `"drop_pending": true` 로 한꺼번에 닫는다.
- `keep` 후보도 틀렸으면 `drop` 할 수 있다. 지난주에 남긴 이슈는 자동으로 `keep` 된다.
- **구글이 묶음 이름을 바꾼 경우**: 이유에 "구글 묶음 이름은 'X' — … 지난 이슈 'Y'와 겹쳐 그 이름으로 이음"이 있으면,
  select 가 이미 지난 이슈 이름 Y 로 이어 놓은 것이다 (예: 12/17 '뮤즈' 묶음의 대표가 '폴스타'로 바뀜). 이슈 이름은 Y 를
  그대로 쓰고, notes 의 `gt` 에는 후보의 `merged`(구글 검색어)를 넣는다. 페이지에는 X 가 "구글 묶음 이름"으로만 보인다.
  plan 은 X 로 조회하지 않고 묶인 검색어·이슈 이름으로 조회한다.
- **지켜볼 말**: `WATCH_ADD` 와 기록의 지켜볼 목록은 풀처럼 맞춰 본다. 급상승에 줄이 있으면 "지켜볼 목록의 말과 같음"으로
  keep 후보가 된다. 묶음은 판정에 맞게 고친다 (경쟁 이름이면 `경쟁` + `pool_add`).
- **새 이름 후보**(이유가 "새 이름 후보: 이슈 'X'의 묶인 검색어에 있던 말이 따로 급상승에 오름")는 풀에 없는 경쟁 이름일
  가능성이 높다 (예: '뮤즈' 묶음의 '네이버 버드'가 다음 날 따로 뜸). 같은 분야의 서비스·제품 이름이면 `keep` 하고 묶음을
  `경쟁` 으로, notes 의 `pool_add` 에 넣어 다음 주부터 풀로 잡히게 한다. 이슈 기록 요약에 같이 나온 회사·제품 이름도
  같은 방법으로 넣는다. 남기든 빼든 이유를 실행 결과에 한 줄 적는다.

```json
{"keep": ["뮤즈"], "drop": ["카카오"], "aliases": [["뮤즈", "muse"]], "group": {"뮤즈": "경쟁"}}
```

```bash
# 위 내용을 $WORK/decisions.json 으로 저장한 뒤
$W select --gt "$GT" $STATE_OR_POOL --decisions "$WORK/decisions.json" --out "$WORK/selected.json"
$W plan --selected "$WORK/selected.json" $STATE_OR_POOL --carry-from "$WORK/prev.html" --gl "$GL" \
  --mode daily --archive-dir "$WORK/site" --budget "${LIMA_BUDGET:-30}" --out "$WORK/plan.json"
```

- **매일은 달라진 것만 조회한다** (`--mode daily`, 기본). 어제 브리핑(`data/daily/<어제>.json`)에도 있었고 어제 대비가 새로 뜸·커짐이
  아닌 이슈는 `reuse` 줄로 나오고 조회하지 않는다 — build 가 어제 이슈 기록을 "어제 확인"으로 옮긴다(notes 의 `tf` 는 그대로 둔다).
  월 자료는 매일 받지 않는다: path_finder 는 안 부르고, keyword_info 는 풀·어제 기록에 없는 새 이슈 이름이 나온 날만 그 이름들로 한 번.
  지켜볼 말은 오늘 급상승에 줄이 있을 때만(이슈 후보로) 조회한다. plan 끝에 "오늘 예상 N리마 · 조용한 날 목표 10리마 이하"가 찍힌다.
- **주간·월간 정리 때**는 `--mode weekly` 로 plan 을 돌려 월 자료(keyword_info 풀 전체 · path_finder)를 받는다.

- plan 표의 `call` 줄이 이번에 할 조회, `cut` 줄이 한도로 잘린 것이다. 원래 있던 수요·앞뒤 검색에 쓸 기준 키워드와
  시드 키워드는 기록(`settings`)에서, 없으면 지난 판(`--carry-from`)에서 가져온다. 둘 다 없으면(첫 주) `--base-keyword`
  · `--journey-seed` 로 정해 준다 (예: 카테고리 대표 검색어). `skip` 줄에 왜 빠졌는지 나온다.

`plan` 이 `FAIL 3 판정 대기` 를 내면 남은 후보를 decisions 에 넣고 다시 돌린다.
이슈가 0건이면 (다)를 건너뛰고 빈 notes(`"issues": []`)로 (마)를 한다 — "이번 주 이슈 없음"도 기록이다.

### (나-2) 구글 트렌드가 막힌 주

```bash
$W plan --fallback $STATE_OR_POOL --carry-from "$WORK/prev.html" --gl "$GL" --budget "${LIMA_BUDGET:-30}" --out "$WORK/plan.json"
```

풀의 우리·경쟁 묶음에서 브랜드·제품·경쟁사 이름을 시드 키워드로 고른다. (다)대로 조회한 뒤,
결과에서 이번 주 실제로 일이 있었던 것(이슈 기록 날짜가 이번 주에 몰린 것)만 이슈로 삼는다.
notes 의 이슈에는 `gt` 를 쓰지 않고, notes 에 `"captured_at": "<실행 시각 ISO>"` 를 넣고, (마)에서 `--gt` 대신 `--no-gt` 를 준다. 페이지에는
"급상승 목록 없음 · 이슈 기록으로만" 으로 표시되고, 검색 수·평소 대비 칸은 비어 나온다.

## (다) plan 의 조회를 하나씩

`plan.json` 의 `calls_list` 를 위에서부터 하나씩 (`kind` 가 도구 이름: `trend_finder` · `keyword_info` · `path_finder`):

1. `call` 객체를 **그대로** 그 도구의 파라미터로 보낸다 (`is_skills`, `skill_desc`, `response_format: download_url` 포함).
   `user_query` 에는 이 예약 작업의 프롬프트 첫 줄을 넣는다.
2. 응답은 내용 대신 `download` 블록으로 온다. 그 값을 그대로 넘겨 내려받는다:
   `$W fetch-download --url <browser_download_url> --sha256 <sha256> --expect <item_count> --out "$WORK/raw/<file>"`
   (`file` 은 plan 이 정한 이름). sha256 이 다르면 저장하지 않고 실패한다 — 도구를 다시 부르지 말고 내려받기만 다시 한다.
   `total: 0`(이슈 없음)이면 `FAIL 3 레코드 0건` 이 나오고 파일이 생기지 않는다. 그 시드 키워드는 "이번 주 이슈 기록 없음"으로 보고
   notes 의 그 이슈를 빼거나 `"tf": null` 로 둔다.
3. 다음 시드 키워드로. **한 응답에 MCP 호출 두 개를 넣지 않는다.**

**조회 0건이면 바로 빼지 않는다.** trend_finder 가 0건(`FAIL 3 레코드 0건`)이면, 그 이슈 묶음의 다른 말 — 후보의
`seed_terms` · `merged` · `related` 가운데 구체적인 말(예: '뮤즈 ai', '메타 뮤즈') — 로 **한 번 더** 조회하고 판단한다
(남은 한도 `budget - lima_estimate` 안에서, 이슈당 한 번). 대표 이름 하나가 0건이라는 이유만으로 이슈를 빼지 않는다.
그래도 0건이면 급상승 근거만으로 남길지 판단하고(`"tf": null`), 어느 말로 조회했는지 실행 결과에 적는다.
더 조회한 것은 `$WORK/raw/tf_<id>_retry.json` 으로 저장하고 notes 의 `tf` 에 그 파일을 적는다.

- `Too Many Requests` · `Internal Server Error` · `Service Unavailable` → 5초 뒤, 다시 15초 뒤
  같은 호출 (최대 2번). 그래도 안 되면 그 시드 키워드는 건너뛰고 notes 의 `next` 에 "조회 못 함"을 적는다.
- `Insufficient Lima` · `Account Locked` · `Credit Limit Exceeded` · `Invalid API Key` ·
  `Not Authenticated` → 즉시 멈추고 사유를 그대로 알린다. 페이지는 올리지 않는다.
- `plan.json` 에 없는 조회는 하지 않는다. 세 도구 말고 다른 ListeningMind 도구는 쓰지 않는다.
- 저장 이름: trend_finder 는 plan 의 `file`, keyword_info 는 `ki.json`, path_finder 는 `pf.json`.

### (다-2) 다른 나라 후보 고르기

```bash
$W ref-candidates --gt "$(ls -t $WORK/raw/gt_jp_168h_*.json | head -1)" --gt "$(ls -t $WORK/raw/gt_us_168h_*.json | head -1)" \
  --selected "$WORK/selected.json" $( [ -f "$WORK/state.json" ] && echo --state "$WORK/state.json" )
```

이번 이슈와 같은 이름, 그리고 고객 분야 분류의 상위 줄이 나온다. 그 분야에 맞는 것을 나라마다 2~6개 골라
notes 의 `ref` 에 `[원문, 한국어 뜻]` 으로 적는다 (일본어·영어 검색어는 괄호 속 뜻이 화면에 나온다). 맞는 것이 없으면
적지 않는다 — 억지로 채우지 않는다.

## (라) notes.json 쓰기

`$WORK/notes.json`. 모양과 자리표시 목록은 `references/notes.md` 에 있다. 핵심 규칙:

**이슈 목록** — `selected.json` 의 `keep` 후보마다 하나. `name` 은 후보 이름, `gt` 는 후보의
`merged`, `tf` 는 plan 의 파일 이름(기본값과 같으면 생략 가능). 급상승에는 없고 이슈 기록에서만 찾은 이슈는
`"gt": []`, 급상승에만 있고 기록을 받지 않은 이슈는 `"tf": null`. 여러 시드 키워드를 합쳐 볼 때는 `tf` 에 목록.

**두 층** — 묶음이 `우리` 인 이슈는 "우리 이슈", 나머지(경쟁·카테고리·지켜봄·같은 분야)는 "함께 볼 만한 이슈"로
따로 보인다. 직접 관련이 가장 중요하지만, 우리 고객에게 닿을 수 있는 이슈도 근거와 함께 남긴다.
우리 이슈가 없으면 억지로 만들지 않는다 — `quiet_note` 에 왜 없는지 한두 문장. 이슈가 아예 없으면 `issues: []`
(조용한 주). 페이지는 "이번 주 이슈 없음"과 남는 칸(키워드 풀, 원래 있던 수요 등)으로 나온다.

**풀에 더하기** — 판정으로 남긴 새 이름(경쟁사 새 모델, 행사 이름 등)은 `pool_add` 에 `{"keyword", "group", "why"}`.
기록의 풀에 "이슈에서 추가됨"으로 들어가 다음 주부터 select 가 그 이름으로도 잡는다.

**판정(`verdict`)** — 넷 중 하나:

| 판정 | 언제 |
|---|---|
| 직접 | 우리 브랜드·제품·서비스 자체가 이슈다 (출시, 장애, 행사, 보도) |
| 경쟁 출시 | 경쟁사·대체재가 새로 나왔거나 크게 바뀌어 우리 자리를 직접 건드린다 |
| 비교 대상 | 사람들이 우리 또는 새 서비스와 나란히 놓고 찾는다 (함께 묶인 검색어·이슈 기록의 비교 검색어가 근거) |
| 지켜봄 | 관계는 있지만 겹치는 자리가 작다 (다른 고객층, 유료·업무용 등) |

**글 (`line` · `why` · `lead` · `todos` · `next`)**

- 같은 이름의 수를 두 뜻으로 쓰지 않는다. `{our.tf_total}` 은 "시드 키워드로 받은 기록 전체", `{our.tf_count}`·
  `{issue.<id>.tf_count}` 는 "이슈로 센 기록"이다. 글에 쓸 때 어느 쪽인지 말로 밝힌다.
- 가상·시험 페이지는 `footnote` 에 출처 성격을 적는다 (예: "공개 검색 자료로 만든 가상 사례").
- 숫자를 직접 쓰지 않는다. 숫자는 `{our.tf_total}`, `{intent.사용법}`, `{issue.<id>.bucket}`
  같은 자리표시로 쓰면 build 가 채운다. 직접 쓴 숫자는 build 가 경고한다.
- `why` 는 근거를 말한다: 이슈 기록 요약이 무엇을 말하는지, 묶인 검색어에 무엇이 있는지, 시작
  시각이 무엇과 겹치는지. 추측·과장 금지. 근거가 약하면 그렇다고 쓴다.
- `line` 은 이 이슈가 우리에게 무슨 뜻인지 한 문장.
- `lead` 를 비우면 build 가 기본 문장을 만든다.
- `todos` 는 이번 주에 할 일 1~3개, `next` 는 다음 주에 볼 것. 지난주 페이지의 `next` 를 보고
  이어지는 것을 확인해 적는다.
- `check` 는 다음 달 검색량에서 확인할 검색어(이슈 이름·묶인 검색어 중 구체적인 것, 3개 안팎).
  비우면 build 가 이름과 합친 검색어로 채운다.

**저장소에 커밋하지 않는다** — 작업 폴더는 저장소 밖이다. 훅이 커밋을 권해도 하지 않는다.

**이슈 기록 거르기 (`tf_match` · `tf_exclude`)** — 시드 키워드 결과에는 다른 일이 섞인다. 기본은 이슈
이름과 합친 검색어가 들어간 기록만 센다. 서비스 별칭·채널 이름 등을 더 세려면 `tf_match`, 이름만
같은 다른 일(동명 연예인 등)을 빼려면 `tf_exclude` 에 적는다. 무엇을 넣고 뺐는지 `why` 에 남긴다.

## (마) 비교 → 페이지 만들기

```bash
$W diff --current "$WORK/selected.json" --state "$WORK/state.json" --out "$WORK/diff.json"   # 첫 주는 생략
R="$WORK/raw"
$W build --gt "$GT" --notes "$WORK/notes.json" $STATE_OR_POOL --raw "$R" \
  --selected "$WORK/selected.json" --plan "$WORK/plan.json" \
  $( [ -f "$R/ki.json" ] && echo --ki "$R/ki.json" ) $( [ -f "$R/pf.json" ] && echo --pf "$R/pf.json" ) \
  $(for f in "$R"/gt_jp_168h_*.json; do [ -f "$f" ] && echo --ref jp="$f"; done | tail -1) \
  $(for f in "$R"/gt_us_168h_*.json; do [ -f "$f" ] && echo --ref us="$f"; done | tail -1) \
  --archive-dir "$WORK/site" --carry-from "$WORK/prev.html" --out-dir "$WORK/out" --name page.html   # 첫 주는 --carry-from 없이
# 구글 트렌드가 막힌 주: --gt "$GT" 대신 --no-gt
```

- build 는 매일 결과를 **`data/daily/<날짜>.json`**(그날 이슈 · 칸 · 어제 대비 · 이슈 기록 요약 · 조회한 것 · 리마)으로
  `--archive-dir` 아래에 남긴다. 주간·월간 정리와 나중의 질문 답변은 이 파일만 읽어도 된다. 다음 실행은 `archive-list` 가
  이 파일들도 함께 뽑아 읽어 온다.
- **화면은 매일 브리핑이다** (`--mode daily`, 기본). 위에서부터: 오늘 한 줄(우리 브랜드·제품에 직접 걸린 이슈가 있는지부터) →
  우리 브랜드·제품과 직접 관련된 이슈(없으면 "오늘은 없음"으로 접힘) → 카테고리 이슈 → 직접 관련은 없지만 살펴볼 만한 것 →
  지켜보는 키워드 → 어제 있었는데 오늘 없는 것. 이슈마다 **어제 대비**(새로 뜸 · 이어짐 · 커짐 · 식음 · 7일 범위에서 밀려남)가
  붙는다. 쌓인 급상승 파일 중 오늘보다 앞선 가장 최근 날짜와 비교하고, 그런 파일이 없으면 "비교할 어제 기록 없음".
  notes 의 묶음이 칸을 정한다: `우리` → 직접 관련, `카테고리`·`같은 분야` → 카테고리, 나머지 → 살펴볼 만한 것.
  "살펴볼 만한 것"은 `line` 에 왜 볼 만한지 한 줄로 쓴다. 예전 주간 화면이 필요하면 `--mode weekly`.
- **카테고리 칸**은 notes 의 카테고리 이슈에 더해, 고객 분야(FIELD 의 구글 분류)로 그날 뜬 급상승을 검색 수 구간 큰 순으로
  보여 준다(기본 5건, notes 의 `category_feed_max` 로 바꿈). 풀 키워드에 안 걸려도 나온다. **조회하지 않는다** — 급상승 목록 값과
  어제 대비만 쓰고 리마를 쓰지 않는다. 직접 관련·살펴볼 만한 것에 이미 있는 말은 그쪽에만 둔다.
  build 출력의 `category` 줄을 보고 분야와 무관한 줄(통신 장애, 주가, 코인 등)은 notes 의 `category_drop` 에
  `{"name": "<급상승 검색어>", "why": "<한 줄 이유>"}` 로 적고 build 를 다시 돌린다(추가 비용 없음). 기록의 `EXCLUDE` 말과
  잡음 패턴도 여기서 걸러진다. 뺀 줄과 이유는 "이번 실행이 본 자료"의 "카테고리 칸에서 뺀 줄"에 남는다.
  카테고리 칸의 줄은 `data/daily` 기록(`category_feed`)에도 들어가 주간·월간의 "카테고리에서 가장 컸던 것"에 쓰인다.
- **관심 주제어(TOPICS)** 가 있으면 카테고리 칸의 후보는 두 갈래다: (가) 주제어에 걸리는 급상승 — **모든 구글 분류에서**
  (FIELD 분류 밖이어도), (나) FIELD 분류의 급상승. (가)가 먼저(그 안은 구간 큰 순), 남는 자리를 (나)로 구간 순 채운다
  (상한은 같다). 줄마다 출처(`분류 안`/`분류 밖`)와 구글 분류 이름(`config/gt_categories.json`)이 붙는다. 코드는 급상승 검색어·묶인 검색어에 주제어가 들어 있는지 본다 — 띄어쓰기 무시, 영문/한글 짝
  (`config/select_rules.json` 의 `topics.variants`, 예: AI ↔ 인공지능), 라틴 문자는 낱말 경계('ai' 는 'airport' 에 안 걸림).
  build 출력의 `topics` 줄에 쓰는 주제어와 칸에 든 가까운 줄 수가, `category-cand` 줄에 (가) 후보 전부와 분야 급상승 상위 20줄,
  출처·분류·가까움 여부가 나온다. **글자만 겹치고 주제가 다른 줄**(사람 이름, 드라마 제목, 묶인 검색어에만 주제어가 낀 줄 등)은
  notes 의 `category_drop` 으로 뺀다(뺀 이유는 "카테고리 칸에서 뺀 줄"에 남는다). **글자는 안 겹쳐도 주제가 같은 줄**(예: 주제어 AI 와 "클로드 듀엣")은 notes 의
  `category_near` 에 `{"name": "<급상승 검색어>", "why": "<한 줄 이유>"}` 로 적고 build 를 다시 돌린다(조회 없음, 추가 비용 없음).
  화면에는 줄마다 "관심 주제: AI" 같은 표시가 붙고, 가까운 줄이 하나도 없는 날은 그렇게 적고 분야 전체를 구간 순으로 보여 준다.
  가까움 여부와 이유는 `data/daily` 의 `category_feed` 에 남아 주간·월간에서도 가까운 줄이 먼저 나온다.
- **칸마다 받은 날이 보인다.** 이번 실행에서 받은 칸은 "이번 실행에서 받음", 받지 못한 칸만 지난 판에서 받은 날 그대로
  옮겨 "○월 ○일 자료 · 이번 실행에서 새로 받지 않음"으로 표시된다. 전부 새로 받은 실행이면 묵은 표시가 하나도 없어야
  한다 — build 의 `sections fresh=… stale=…` 줄로 확인한다.
- 월 검색량은 월 자료라 값이 그대로여도 "확인한 날"은 오늘, 자료의 기준 달은 따로 보인다. 새 달이 들어오면
  `NEW_MONTH` 줄이 나오고 기록의 `last_volume_month` 가 바뀐다.
- **쌓인 자료로 고치는 것**: 지난 파일에 있던 줄이 이번 목록에 없으면, 시작 시각이 이번 7일 창의 시작보다 앞이면
  "창에서 밀려남"(끝났다는 뜻 아님), 아니면 "목록에서 빠짐"으로 이슈 카드에 나온다. 아직 진행 중인 이슈의 구간이 준
  까닭이 큰 줄이 창에서 밀려난 것뿐이면 "잦아듦" 대신 "계속"과 설명을 붙인다. 이슈의 최고 구간은 쌓인 파일 전체에서
  가져온다. 지난주 이슈가 이번 목록에 없는데 창에서 밀려난 것이면 "사라짐" 옆에 그 이유가 붙는다.
- "언제 떠서 언제 식었나" 막대는 이번 실행의 급상승 목록으로 매번 그린다 (시간별 곡선은 쓰지 않는다).
- 지켜볼 목록: `WATCH_ADD` 가 있으면 build 가 환경 변수에서 읽어 기록에 더한다 (상한을 넘으면 경고). notes 의
  `watch_add` · `watch_remove` 로도 넣고 뺀다. 목록의 말은 급상승 여부와 이슈 기록 수가 한 줄씩 나온다.
- 페이지 아래 "이번 실행이 본 자료"(접힘)에 급상승 받은 시각·줄 수, 후보로 본 줄 전부와 이유, 안 본 줄 가운데
  분야·기술 분류 상위, 조회한 것과 받은 기록 수가 남는다. 실행이 끝나 작업 폴더가 사라져도 여기서 확인한다.
- `diff` 는 확인용이다 (계속 / 새로 뜸 / 잦아듦 / 사라짐). build 도 같은 규칙으로 페이지에 넣는다.
- `build` 의 `warn` 줄을 읽는다. `모르는 자리표시` · `숫자를 직접 씀` 은 notes 를 고쳐 다시 build,
  `trend_finder 파일 없음` 은 (다)에서 빠진 시드 키워드가다.
- `--strict` 를 주면 경고가 하나라도 있을 때 실패한다.
- 만든 뒤 한 번 더 확인: `$W state-extract --page "$WORK/out/page.html" --out "$WORK/state_new.json"`
  이 `OK` 이고 weeks 가 지난주보다 하나 많은지(같은 주 재실행이면 같은지).

## (바) 같은 주소로 다시 게시

- 게시 직전에 `ARTIFACT_URL` 을 한 번 더 `read` 해서 **올라가 있는 판을 끝까지(저장 파일 전체) 읽는다.** 이번 실행에서
  읽지 않은 판에는 게시가 거절된다. 그 사이 판이 바뀌었으면 그 판에서 state 를 다시 꺼내 (가)부터 다시 한다.
- Artifact 도구로 `$WORK/out/page.html` 을 게시한다. **`url` 에 `ARTIFACT_URL` 을 넣어 같은 주소를
  갱신한다.** 새 주소로 올리면 다음 주가 기록을 못 찾는다.
- 같은 게시에 **`capabilities: {"downloads": true}`** 를 준다. 페이지의 "쌓인 자료"·"이번 실행이 본 자료" 내려받기 버튼은
  아티팩트의 downloads 기능으로만 저장된다(아티팩트 화면은 일반 링크 내려받기를 막아 "파일 다운로드를 사용할 수 없습니다"가
  뜬다). 다시 게시할 때 `capabilities` 를 빼면 저장된 선언이 유지되지만, 매번 같은 값을 적어도 된다. 다른 기능을 더하지 않는다
  (값이 있는 `capabilities` 는 전체 목록이라, 적지 않은 기능은 꺼진다).
- 같은 게시에 **오늘 쌓은 급상승 파일을 `files` 맵으로 함께 올린다.** 키는 페이지에서 쓰는 경로, 값은 작업 폴더의 파일:

```json
{"data/daily/2026-12-17.json": "<WORK>/site/data/daily/2026-12-17.json",
 "data/gt/kr/2026-12-17.csv": "<WORK>/site/data/gt/kr/2026-12-17.csv",
 "data/gt/jp/2026-12-17.csv": "<WORK>/site/data/gt/jp/2026-12-17.csv",
 "data/gt/us/2026-12-17.csv": "<WORK>/site/data/gt/us/2026-12-17.csv"}
```

  오늘 날짜 파일만 보낸다. 보내지 않은 지난 파일은 그대로 남는다(같은 날 재실행은 그 날짜 파일을 덮어씀).
  작업 폴더가 `TMPDIR` 아래라 출처 경로가 허용되지 않으면, 게시 전에 그 파일들을 허용된 폴더(작업 폴더 안 scratchpad 등)로 복사해
  그 경로를 쓴다. 한도: 텍스트 파일 하나 16MB, 한 판에 파일 511개·256MB (하루 세 나라면 약 170일). 오래된 파일을 지울 때는
  그 경로를 `null` 로 보낸다.
- 첫 주는 `url` 없이 새로 게시하고, 받은 주소를 실행 결과 맨 위에 적는다 — 예약 작업의
  `ARTIFACT_URL` 에 넣어야 한다.
- 게시가 충돌로 거절되면(다른 곳에서 고친 판이 있음) 돌려받은 판에서 state 를 다시 꺼내
  (가)부터 다시 한다. `force` 로 덮어쓰지 않는다.

## 주간·월간 정리 (매일 기록을 모아서)

매일 브리핑이 남긴 `data/daily/<날짜>.json` 만 모아 정리 페이지를 만든다. **새 조회 없이** 기본을 만들고, 월 자료는 이때 받는다.

```bash
$W archive-list --state "$WORK/state.json" --days 40 > "$WORK/archive_paths.json"   # → Artifact read(paths) → archive-collect
# (선택) 월 자료: plan --mode weekly 로 keyword_info(풀 전체) · path_finder 를 받아 ki.json · pf.json 으로 저장
$W period --period week  --root "$WORK/site" --state "$WORK/state.json" --notes "$WORK/notes.json" \
  $( [ -f "$R/ki.json" ] && echo --ki "$R/ki.json" ) $( [ -f "$R/pf.json" ] && echo --pf "$R/pf.json" ) \
  --out-dir "$WORK/out" --name week.html          # 끝 날짜 포함 7일 (--end 로 바꿈)
$W period --period month --root "$WORK/site" --state "$WORK/state.json" --out-dir "$WORK/out" --name month.html   # 그달 1일 ~ 끝 날짜
```

- 내용: 기간 중 우리 브랜드·제품 이슈, 카테고리에서 가장 컸던 것(최고 구간 순), 살펴볼 만했던 것, 이슈마다 며칠 이어졌는지(날짜별 칸),
  지켜본 키워드의 흐름(날마다 급상승 여부·이슈 기록 수, 이 기간에 뺀 키워드), 월 자료를 받았으면 원래 있던 수요·앞뒤 검색.
- 화면에는 항상 **"기록 N일치 (기간 M일 중)"** 이 나온다. 기록이 없는 날은 채워 넣지 않고 그 날짜를 적는다(날짜별 칸은 점선).
- 정리 페이지는 기록(state)을 바꾸지 않는다. 매일 브리핑 페이지와 따로 게시하거나(새 주소) 매일 페이지 아래 링크로 단다 — 어느 쪽인지는
  예약 작업을 만드는 사람이 정한다.

## 지난 기간 다시 뽑기 (급상승 목록 원본)

```bash
$W archive-list --state "$WORK/state.json" --days 40 > "$WORK/archive_paths.json"   # → Artifact read(paths) → archive-collect
$W archive-period --root "$WORK/site" --geo kr --last-week --out "$WORK/lastweek.json"     # 지난주 월~일
$W archive-period --root "$WORK/site" --geo kr --from 2026-12-01 --to 2026-12-31 --out "$WORK/dec.json"
```

그 기간에 시작한 줄을 모아 한 목록으로 만든다(같은 줄은 가장 큰 구간과 마지막 끝 시각으로). 결과는 급상승 목록과 같은 모양이라
`select --gt` · `build --gt` 에 그대로 넣을 수 있다. 쌓인 파일이 덮지 못한 날은 `warn` 으로 나온다(파일 하나는 받은 날부터
7일 앞까지를 덮는다).

## 끝나면 남길 것 (실행 결과)

- 페이지 주소, 이번 주 이슈 수와 이름, 지난주 대비 요약(계속·새로 뜸·잦아듦·사라짐 건수)
- 판정으로 남기거나 뺀 후보와 이유 한 줄씩
- 쓴 호출 수와 리마(응답의 `cost_detail.total_cost` 합), plan 의 `cut`(한도로 빠진 것)
- 급상승 목록 받기(나라별 OK / FAIL 줄 그대로 · 다시 시도하지 않음)
- `NEW_MONTH` 줄이 나왔으면 새 달 검색량이 들어온 것 (월간 정리 대상)
- 쌓인 급상승 파일: 읽어 온 지난 파일 수, 오늘 올린 파일(나라·줄 수), 읽기에 실패한 파일
- build 경고가 남았으면 그 목록
