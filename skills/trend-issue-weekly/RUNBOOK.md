# 주간 이슈 · 예약 실행 절차 (RUNBOOK)

이 문서는 클라우드 예약 실행의 **프롬프트로 그대로 붙여 쓰도록** 썼다. 위에서부터 순서대로
한다. 매번 빈 컴퓨터에서 시작하므로, 기록은 게시된 페이지 한 장에서 꺼내고 같은 주소로
다시 올려서 잇는다.

## 0. 이번 실행의 입력 (예약 작업을 만들 때 채운다)

| 이름 | 예 | 뜻 |
|---|---|---|
| `ARTIFACT_URL` | `https://claude.ai/...` | 지난주에 게시한 주간 이슈 페이지. **첫 주는 비워 둔다** |
| `BRAND` | `하늘 AI` | 페이지 제목에 쓰는 이름 |
| `GEO` / `GL` | `KR` / `kr` | 구글 트렌드 나라 / trend_finder 나라 |
| `POOL_TSV` | `pool.tsv` | 첫 주에만 쓰는 키워드 풀 (열: keyword · group · category · brand · market · aliases). 둘째 주부터는 페이지 기록의 풀을 쓴다 |
| `CATEGORY` | `기술` | 풀의 추정 카테고리 (TSV 에 없을 때) |

리마 상한: 한 주에 `plan.json` 의 `lima_estimate` 까지만 쓴다 (기본 씨앗 8개 × 2리마 = 16리마 이하).

## 준비

```bash
git clone <이 저장소> repo && cd repo
SKILL_DIR="$PWD/skills/trend-issue-weekly"
W="python3 $SKILL_DIR/scripts/weekly.py"
WORK="$PWD/_work" && mkdir -p "$WORK/raw" "$WORK/out"
```

파이썬 표준 라이브러리만 쓴다. 설치할 것은 없다.

## (가) 지난 기록 꺼내기

1. `ARTIFACT_URL` 이 있으면 Artifact 도구 `action: "read"` 로 읽는다. 결과에 적힌 저장 파일
   (게시된 페이지 전체 HTML)을 `$WORK/prev.html` 로 복사한다.
2. 기록을 꺼낸다.

```bash
$W state-extract --page "$WORK/prev.html" --out "$WORK/state.json"
# OK state v2 weeks=N pool=M last=YYYY-MM-DD ...
```

- `FAIL 3 페이지에 <pre id="state"> 가 없음` → 그 주소가 이 페이지가 맞는지 확인한다. 맞는데도
  없으면 **멈추고 알린다**(기록을 잃은 채 새로 시작하지 않는다).
- 첫 주(`ARTIFACT_URL` 없음)는 이 단계를 건너뛰고, 아래 명령에서 `--state` 대신
  `--pool "$POOL_TSV" --category "$CATEGORY"` 를 쓴다.

아래에서 `STATE_OR_POOL` 은 둘째 주부터 `--state $WORK/state.json`, 첫 주는
`--pool $POOL_TSV --category $CATEGORY` 를 뜻한다.

## (나) 급상승 받기 → 고르기 → 씨앗 정하기

```bash
$W fetch --geo "$GEO" --out-dir "$WORK/raw"          # 한 번만. 되풀이하지 않는다
GT=$(ls -t "$WORK"/raw/gt_*_168h_*.json | head -1)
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
- 묶음이 틀렸으면 `group` 으로 바꾼다 (우리 · 경쟁 · 카테고리 · 지켜봄 · 고민).
- `keep` 후보도 틀렸으면 `drop` 할 수 있다. 지난주에 남긴 이슈는 자동으로 `keep` 된다.

```json
{"keep": ["뮤즈"], "drop": ["카카오"], "aliases": [["뮤즈", "muse"]], "group": {"뮤즈": "경쟁"}}
```

```bash
# 위 내용을 $WORK/decisions.json 으로 저장한 뒤
$W select --gt "$GT" $STATE_OR_POOL --decisions "$WORK/decisions.json" --out "$WORK/selected.json"
$W plan --selected "$WORK/selected.json" --gl "$GL" --out "$WORK/plan.json"
```

`plan` 이 `FAIL 3 판정 대기` 를 내면 남은 후보를 decisions 에 넣고 다시 돌린다.
이슈가 0건이면 (다)를 건너뛰고 빈 notes(`"issues": []`)로 (마)를 한다 — "이번 주 이슈 없음"도 기록이다.

### (나-2) 구글 트렌드가 막힌 주

```bash
$W plan --fallback $STATE_OR_POOL --gl "$GL" --out "$WORK/plan.json"
```

풀의 우리·경쟁 묶음에서 브랜드·제품·경쟁사 이름을 씨앗으로 고른다. (다)대로 조회한 뒤,
결과에서 이번 주 실제로 일이 있었던 것(이슈 기록 날짜가 이번 주에 몰린 것)만 이슈로 삼는다.
notes 의 이슈에는 `gt` 를 쓰지 않고, notes 에 `"captured_at": "<실행 시각 ISO>"` 를 넣고, (마)에서 `--gt` 대신 `--no-gt` 를 준다. 페이지에는
"급상승 목록 없음 · 이슈 기록으로만" 으로 표시되고, 검색 수·평소 대비 칸은 비어 나온다.

## (다) 씨앗별 trend_finder 조회

`plan.json` 의 `seeds` 를 위에서부터 하나씩:

1. `call` 객체를 **그대로** `trend_finder` 파라미터로 보낸다 (`is_skills`, `skill_desc` 포함).
   `user_query` 에는 이 예약 작업의 프롬프트 첫 줄을 넣는다.
2. 응답 원문을 가공 없이 `$WORK/raw/<file>` 에 JSON 으로 저장한다 (`file` 은 plan 이 정한 이름).
3. 다음 씨앗으로. **한 응답에 MCP 호출 두 개를 넣지 않는다.**

- `Too Many Requests` · `Internal Server Error` · `Service Unavailable` → 5초 뒤, 다시 15초 뒤
  같은 호출 (최대 2번). 그래도 안 되면 그 씨앗은 건너뛰고 notes 의 `next` 에 "조회 못 함"을 적는다.
- `Insufficient Lima` · `Account Locked` · `Credit Limit Exceeded` · `Invalid API Key` ·
  `Not Authenticated` → 즉시 멈추고 사유를 그대로 알린다. 페이지는 올리지 않는다.
- `plan.json` 에 없는 씨앗을 더 조회하지 않는다. 다른 ListeningMind 도구는 쓰지 않는다.

## (라) notes.json 쓰기

`$WORK/notes.json`. 모양과 자리표시 목록은 `references/notes.md` 에 있다. 핵심 규칙:

**이슈 목록** — `selected.json` 의 `keep` 후보마다 하나. `name` 은 후보 이름, `gt` 는 후보의
`merged`, `tf` 는 plan 의 파일 이름(기본값과 같으면 생략 가능).

**판정(`verdict`)** — 넷 중 하나:

| 판정 | 언제 |
|---|---|
| 직접 | 우리 브랜드·제품·서비스 자체가 이슈다 (출시, 장애, 행사, 보도) |
| 경쟁 출시 | 경쟁사·대체재가 새로 나왔거나 크게 바뀌어 우리 자리를 직접 건드린다 |
| 비교 대상 | 사람들이 우리 또는 새 서비스와 나란히 놓고 찾는다 (함께 묶인 검색어·이슈 기록의 비교 검색어가 근거) |
| 지켜봄 | 관계는 있지만 겹치는 자리가 작다 (다른 고객층, 유료·업무용 등) |

**글 (`line` · `why` · `lead` · `todos` · `next`)**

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

**이슈 기록 거르기 (`tf_match` · `tf_exclude`)** — 씨앗 결과에는 다른 일이 섞인다. 기본은 이슈
이름과 합친 검색어가 들어간 기록만 센다. 서비스 별칭·채널 이름 등을 더 세려면 `tf_match`, 이름만
같은 다른 일(동명 연예인 등)을 빼려면 `tf_exclude` 에 적는다. 무엇을 넣고 뺐는지 `why` 에 남긴다.

## (마) 비교 → 페이지 만들기

```bash
$W diff --current "$WORK/selected.json" --state "$WORK/state.json" --out "$WORK/diff.json"   # 첫 주는 생략
$W build --gt "$GT" --notes "$WORK/notes.json" $STATE_OR_POOL --raw "$WORK/raw" \
  --out-dir "$WORK/out" --name page.html
# 구글 트렌드가 막힌 주: --gt "$GT" 대신 --no-gt
```

- `diff` 는 확인용이다 (계속 / 새로 뜸 / 잦아듦 / 사라짐). build 도 같은 규칙으로 페이지에 넣는다.
- `build` 의 `warn` 줄을 읽는다. `모르는 자리표시` · `숫자를 직접 씀` 은 notes 를 고쳐 다시 build,
  `trend_finder 파일 없음` 은 (다)에서 빠진 씨앗이다.
- `--strict` 를 주면 경고가 하나라도 있을 때 실패한다.
- 만든 뒤 한 번 더 확인: `$W state-extract --page "$WORK/out/page.html" --out "$WORK/state_new.json"`
  이 `OK` 이고 weeks 가 지난주보다 하나 많은지(같은 주 재실행이면 같은지).

## (바) 같은 주소로 다시 게시

- Artifact 도구로 `$WORK/out/page.html` 을 게시한다. **`url` 에 `ARTIFACT_URL` 을 넣어 같은 주소를
  갱신한다.** 새 주소로 올리면 다음 주가 기록을 못 찾는다.
- 첫 주는 `url` 없이 새로 게시하고, 받은 주소를 실행 결과 맨 위에 적는다 — 예약 작업의
  `ARTIFACT_URL` 에 넣어야 한다.
- 게시가 충돌로 거절되면(다른 곳에서 고친 판이 있음) 돌려받은 판에서 state 를 다시 꺼내
  (가)부터 다시 한다. `force` 로 덮어쓰지 않는다.

## 끝나면 남길 것 (실행 결과)

- 페이지 주소, 이번 주 이슈 수와 이름, 지난주 대비 요약(계속·새로 뜸·잦아듦·사라짐 건수)
- 판정으로 남기거나 뺀 후보와 이유 한 줄씩
- 쓴 trend_finder 호출 수와 리마(응답의 `cost_detail.total_cost` 합)
- build 경고가 남았으면 그 목록
