# 기록(state) v2

페이지 안 `<pre class="state" id="state" hidden>` 에 JSON 한 덩어리로 들어간다 (HTML 이스케이프).
`weekly.py state-extract` 가 꺼내고, `weekly.py build` 가 이번 주를 붙여 다시 넣는다.
코드: `scripts/wklib/state.py`.

```json
{
 "version": 2,
 "brand": "하늘 AI",
 "market": "kr",
 "pool": [
  {"keyword": "하늘 ai", "group": "우리", "category": "기술", "brand": "하늘 AI", "market": "kr", "aliases": [], "origin": "직접 넣음"},
  {"keyword": "갈아타영", "group": "경쟁", "brand": "하늘 AI", "market": "kr", "aliases": [], "origin": "이슈에서 추가됨",
   "added": "2026-12-16", "why": "경쟁사가 연 행사 이름"}
 ],
 "exclude": [{"word": "e스포츠", "why": "같은 이름의 프로게임단 소식"}],
 "field": {"name": "식음료", "gt_categories": [5]},
 "aliases": [["뮤즈", "muse", "meta muse"]],
 "weeks": [
  {
   "start": "2026-12-09", "end": "2026-12-16",
   "captured_at": "2026-12-16T15:37+09:00",
   "gt_total": 1045,
   "source": "google_trends",
   "issues": [
    {"id": "muse", "name": "뮤즈", "group": "경쟁", "verdict": "경쟁 출시",
     "bucket": "5만+", "volume": 50000, "growth": 1000,
     "start": "2026-12-10T07:30+09:00", "end": "", "active": true,
     "tf_count": 36, "merged": ["뮤즈", "muse", "meta muse"],
     "status": "계속", "check": ["뮤즈", "muse"]}
   ]
  }
 ],
 "last_volume_month": "2026-11",
 "volumes": {"하늘 ai": 37790},
 "max_weeks": 26,
 "updated_at": "2026-12-16T08:40:00+00:00"
}
```

## 칸

| 칸 | 뜻 |
|---|---|
| `pool[]` | 키워드 풀. 키워드 · 묶음(우리/경쟁/카테고리/지켜봄/고민) · 추정 카테고리 · 브랜드 · 대응 시장 · 별칭(음역 등 맞추기용). 첫 주에 TSV 에서 들어오고, 이후에는 기록이 출처다 |
| `pool[].origin` | 만든 방법: 연관 검색어에서 / 직접 넣음 / 이슈에서 추가됨. 이슈에서 추가된 것은 `added`(주 끝 날짜)·`why` 가 붙는다. 옛 기록에 없으면 "직접 넣음"으로 읽는다 |
| `exclude[]` | 빼는 말. 브랜드 이름이 다른 뜻으로 쓰일 때(보험사 이름 ↔ 같은 이름의 e스포츠 팀) select 와 이슈 기록 세기에서 뺀다. notes 의 `exclude` 로 쌓인다 |
| `field` | 고객 분야 이름과 구글 분류 번호. 풀과 겹치지 않아도 같은 분류로 뜬 급상승을 "같은 분야" 후보(판정 대기)로 올린다. 분류표(gt-reader/categories.json)에 맞는 것이 없으면 빈 목록 |
| `watch[]` | 지켜볼 목록 `{"term", "added", "why", "removed"?, "readded"?}`. 풀과 따로, 지켜보는 중인 말 상한 10개(기본). 뺀 말은 지우지 않고 `removed`(뺀 날)만 남긴다. `WATCH_ADD`·`WATCH_REMOVE`·notes 의 `watch_add`/`watch_remove` 로 넣고 뺀다 |
| `settings` | 페이지 설정(기준 키워드 · 검색자 키워드 · 앞뒤 검색 시드 키워드 · 검색어 묶기 기준 등). notes 에 없으면 여기서 가져오고, 다음 실행의 plan 이 keyword_info·path_finder 호출을 이 값으로 만든다 |
| `issues[].related` | 이슈 묶음의 묶인 검색어(12개까지). 다음 실행에서 이 말이 따로 급상승 줄로 오르면 새 이름 후보가 된다 |
| `archive[]` | 쌓인 급상승 파일 목록 `{"date", "geo", "rows", "path"}`. 파일 자체는 페이지에 딸린 자료 파일 `data/gt/<나라>/<날짜>.csv` 로 있고, state 에는 목록만 둔다. 다음 실행이 `archive-list` 로 읽을 경로를 뽑는다 |
| `aliases[]` | 같은 이슈로 합친 이름 묶음. select·diff 가 다음 주부터 같은 이슈로 본다. 이슈의 `merged` 가 둘 이상이면 자동으로 쌓인다 |
| `weeks[]` | 주마다 한 칸. 같은 `end` 로 다시 돌리면 바꿔 끼운다(재실행해도 늘지 않음) |
| `weeks[].source` | `google_trends` 또는 `trend_finder_only`(구글 트렌드가 막힌 주) |
| `issues[].bucket` · `volume` | 급상승 검색 수 구간 (구간 값. 월 검색량과 비교하지 않는다) |
| `issues[].growth` | 평소 대비(%). 내보내기 CSV 로 받은 주는 `null` |
| `issues[].start` · `end` · `active` | 급상승 시작·끝 시각, 진행 여부 |
| `issues[].tf_count` | 이슈 기록(trend_finder) 가운데 이 이슈로 센 건수 |
| `issues[].status` | 지난주 대비: 계속 / 새로 뜸 / 잦아듦 / 비교 없음(첫 주) |
| `issues[].check` | 다음 달 검색량이 들어오면 확인할 검색어 (2단계 월간 정리에서 씀) |
| `last_volume_month` · `volumes` | 마지막으로 본 월 검색량 달과 풀 키워드의 그 달 값. 실행마다 keyword_info 로 확인하고, 새 달이 들어오면 build 가 `NEW_MONTH` 를 알리며 이 값이 바뀐다 (월간 정리의 방아쇠). 2단계에서 "이슈가 월 검색량에 잡혔나"의 기준 |
| `max_weeks` | 주 수 상한 (기본 26). 넘으면 오래된 주부터 지운다 |

## 넣지 않는 것

- 급상승 목록 원본(주당 1,000건 안팎). 이슈로 고른 것만 넣는다.
- trend_finder 원문. 페이지 화면에 필요한 요약(상위 기록 3건·검색어 24개·출처 4개)은 페이지
  데이터에만 있고 기록에는 건수만 남는다.

크기: 이슈 5건·풀 47개 한 주가 약 8.5KB. 풀이 대부분이라 26주를 채워도 30KB 안팎이다.

## v1 에서 올리기

손으로 만든 첫 페이지는 스크립트 안 `const D = {...}` 의 `D.state`
(`{"version":1,"weeks":[{"week":[시작,끝],"issues":[{name,group,verdict,volume,active}]}]}`)에
기록을 두었다. `state-extract` 는 `<pre id="state">` 가 비어 있으면 이것을 찾아 v2 로 올린다.
이때 풀은 비어 있으므로 첫 v2 실행에는 `--pool` 을 함께 준다.
