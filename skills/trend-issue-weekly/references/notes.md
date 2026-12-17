# notes.json

에이전트가 쓰는 유일한 입력. 숫자는 쓰지 않고 자리표시로 쓴다. 예시는 `tests/fixtures/notes_sample.json`.

```json
{
 "brand": "하늘 AI",
 "market": "kr",
 "lead": "\"{our.name}\"가 {our.start}부터 급상승에 올라 {our.bucket}까지 갔어요.",
 "issues": [
  {"name": "하늘 ai", "gt": ["하늘 ai"], "group": "우리", "verdict": "직접",
   "tf": "tf_ia61da886.json", "tf_match": ["하늘 ai", "하늘봇"], "tf_exclude": [],
   "line": "한 문장: 우리에게 무슨 뜻인가",
   "why": "근거: 이슈 기록 요약·묶인 검색어·시작 시각",
   "check": ["하늘 ai", "하늘봇"]}
 ],
 "aliases": [["노바", "nova"]],
 "intents": [{"name": "설치·내려받기", "keys": ["설치", "다운"]}],
 "own_domains": ["haneul.example.kr"],
 "base_keywords": ["하늘 ai", "ai 비서"],
 "tile_base_keyword": "ai 비서",
 "demo_keyword": "ai 비서",
 "journey_seed": "ai 비서",
 "ref": {"jp": [["nova", "노바"]]},
 "todos": [{"t": "할 일 제목", "b": "근거 문장 {our.tf_total}"}],
 "next": ["다음 주에 볼 것"]
}
```

| 칸 | 필수 | 뜻 |
|---|---|---|
| `issues[].name` | ○ | 이슈 이름 (selected 후보 이름) |
| `issues[].gt` | | 급상승 목록에서 찾을 검색어 = 후보의 `merged`. 없으면 `[name]`. 구글 트렌드가 막힌 주는 쓰지 않음 |
| `issues[].group` · `verdict` | ○ | 묶음 · 판정(직접 / 경쟁 출시 / 비교 대상 / 지켜봄) |
| `issues[].tf` | | trend_finder 파일. 없으면 `tf_<slug(name)>.json` (plan 의 `file` 과 같음). 목록이면 여러 시드 키워드를 합쳐 봄(같은 검색어·같은 날은 한 번), `null` 이면 이슈 기록 없이 급상승만으로 본 이슈 |
| `issues[].tf_match` · `tf_exclude` | | 이슈 기록 거르기 (소문자 부분 일치, 기록의 keyword + topic). 기본은 이름 + 합친 검색어 |
| `issues[].check` | | 다음 달 확인할 검색어. 없으면 이름 + 합친 검색어 3개까지 |
| `issues[].id` | | 페이지 안 id. 없으면 slug(name) |
| `aliases` | | 기록에 더할 별칭 묶음 |
| `issues[].tier` | | 보통 쓰지 않음. 묶음이 우리면 "우리 이슈", 나머지는 "함께 볼 만한 이슈" |
| `pool_add` | | 판정으로 남긴 새 이름을 풀에 더함 `[{"keyword", "group", "why"}]` → origin "이슈에서 추가됨" |
| `exclude` | | 빼는 말 `[{"word", "why"}]` (기록에 쌓임) |
| `field` | | 고객 분야 `{"name", "gt_categories": [번호]}` (기록에 남음) |
| `quiet_note` | | 우리 이슈가 없거나 조용한 주일 때 그 칸에 쓸 한두 문장 |
| `footnote` | | 페이지 맨 아래 한 줄 (가상 사례 표시 등) |
| `category_drop` | | 카테고리 칸(관심 주제어에 걸린 급상승 · 고객 분야 급상승)에서 뺄 줄 `[{"name", "why"}]` 또는 이름 목록. 뺀 줄과 이유는 "이번 실행이 본 자료"에 남는다 |
| `category_feed_max` | | 카테고리 칸에 보여 줄 급상승 수 (기본 5) |
| `category_near` | | 관심 주제어에 가깝다고 보고 카테고리 칸 위로 올릴 줄 `[{"name", "why"}]` 또는 이름 목록. build 의 `category-cand` 줄(주제어에 걸린 줄 전부 + 분야 급상승 상위 20줄)에서 고른다. 글자가 안 겹쳐도 주제가 같은 것을 잡는 용도. 화면에 "관심 주제 가까움"과 이유가 붙는다 |
| `topics` | | 관심 주제어 목록 (보통 `TOPICS` 환경 변수나 `build --topics` 로 준다). 기록(`settings`)에 남아 이어진다 |
| `watch_add` · `watch_remove` | | 지켜볼 목록에 넣고 뺄 말 (`watch_add` 는 문자열 또는 `{"term", "why"}`) |

`base_keywords` · `demo_keyword` · `journey_seed` · `tile_base_keyword` · `intents` · `own_domains` · `topics` 는 한 번 적으면
기록(`settings`)에 남아, 다음 주 notes 에 안 적어도 이어진다. 다음 실행의 plan 도 이 값으로 keyword_info·path_finder 를 부른다.
| `intents` | | 우리 이슈 기록 검색어를 묶을 기준. 없으면 `config/page_defaults.json` |
| `intents_scope` | | `all`(우리 시드 키워드 결과 전부, 기본) / `matched`(이슈로 센 것만) |
| `own_domains` | | 우리 누리집. 출처에 들어 있는 기록 수를 센다 |
| `base_keywords` 등 | | keyword_info(`--ki`) · path_finder(`--pf`)를 넣은 주에만 쓰는 월 자료 설정 |
| `ref` | | 다른 나라 급상승(`--ref jp=...`)에서 보여 줄 검색어 `[원문, 한국어]`. 없으면 이슈 이름·합친 검색어·별칭과 같은 것을 자동으로 |
| `lead` · `todos` · `next` | | 글. `lead` 가 없으면 기본 문장 |
| `week` · `captured_at` | | 보통 쓰지 않음 (급상승 받은 시각으로 정함). `--no-gt` 주에는 `captured_at` 을 쓴다 |

## 자리표시

| 자리표시 | 값 |
|---|---|
| `{our.name}` `{our.bucket}` `{our.growth}` `{our.start}` | 우리 묶음 첫 이슈의 이름·검색 수 구간·평소 대비·시작 날짜 |
| `{our.tf_total}` `{our.tf_count}` | 우리 시드 키워드로 받은 기록 **전체** 수 (사람들이 친 말·출처 칸의 분모) · 그 가운데 **이슈로 센** 수 (이슈 카드의 수). 둘은 다를 수 있으니 글에서 "받은 기록 전체"와 "이슈로 센 기록"을 구분해 쓴다 |
| `{own_link_items}` | 우리 누리집이 출처에 든 기록 수 |
| `{intent.<묶음 이름>}` | 그 묶음에 든 검색어 수 (예: `{intent.사용법}`) |
| `{issue.<id>.bucket}` `.growth` `.tf_count` `.start` `.status` … | 이슈별 값 |
| `{count.verdict.<판정>}` `{names.verdict.<판정>}` | 그 판정인 이슈 수 · 이름들 |
| `{count.rivals}` | 우리 묶음이 아닌 이슈 수 |
| `{count.status.<상태>}` | 지난주 대비 상태별 수 (둘째 주부터) |
| `{gt_total}` `{pool_size}` `{kept}` `{week.start}` `{week.end}` | 급상승 건수 · 풀 크기 · 이슈 수 · 주 시작·끝 |

모르는 자리표시나 직접 쓴 숫자는 build 가 `warn` 으로 알린다. 영문자에 붙은 숫자(도메인·모델명)는
경고하지 않는다.
