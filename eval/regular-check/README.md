# lm-regular-check · 샘플 재현

MCP 를 부르지 않고 스킬 스크립트를 끝까지 돌려 보는 자료다. `./run.sh` 한 줄로 월간·주간 페이지를
만들고 검사까지 한다. 원자료는 12/15 테스트 데이터(가상의 고객 "샘표", 한국 시장)다.

| 폴더 | 들어 있는 것 |
|---|---|
| `sample/` | `keywords.csv`(입력 예시 50키워드 · 제품라인 3개) · `raw/` · `notes.json`(LLM 이 쓰는 파일의 예시) |
| `weekly-sample/` | `raw/`(급상승 목록 · 검색 경로 · 클러스터) · `weekly.json` · `ko_terms.json` · `keywords.json` |
| `trends-export/` | Google Trends 급상승 "내보내기 → CSV" 시험 파일 두 개(12/15 · 한국·지난 7일 · 식음료 17행, 전체 1,047행) · `check.sh` 가 `weekly.py import-trends` → `filter` → `add-news` → `render` → 검사를 돈다 |
| `simulation/` | 가상의 새미네부엌 김치양념 담당자의 2026년 11월 · `keywords.csv`(고민 묶음 2개 포함 52키워드) · `raw/` · 첫 실행용 `notes-first.json` · 주간 `weekly-1~4.json` · 12월 초 `notes.json` · `actions.csv`(가정한 행사) |

원자료 출처 · 사내 리뷰용 샘플(월간 정기 점검 · 주간 이슈 5판)의 `raw/` 에서 가져왔다. 두 가지만 손댔다.

- `sample/raw/ki_main_01.json` 은 등록 키워드 50개의 `keyword_info` 레코드를 원본 네 파일에서 모은 것이다
  (레코드 내용은 그대로). 실제 실행에서는 한 번의 호출 결과가 이 이름으로 저장된다.
- `weekly-sample/raw/ki_cluster_*.json` 은 클러스터에 든 키워드만 남기고 `ads_metrics` 를 뺐다 (용량).

`simulation/` 은 11/1 첫 실행(기준 달 10월) → 주간 4회(판정이 `state.json` 에 쌓임) → 11/28 월간 시도(막혀야
정상) → 12/3 월간 보고 순서로 돈다. 원자료는 시뮬레이션 폴더의 것을 그대로 썼고(`ki_persona.json` →
`ki_main_01.json` 으로 이름만 바꿈 · `data_type=all` 이라 연령·성별이 있다), 사내 로그 통계 파일은 넣지 않았다.
주간 `weekly-*.json` 은 시뮬레이션의 주차별 판정을 스킬 형식으로 옮긴 것이고, 한 일 기록은 가정한 행사다.

결과는 `*/out/` 에 생기고 커밋하지 않는다. 같은 월간·주간 결과를 `examples/lm-regular-check/` 에 둔다
(주간은 사내 리뷰용 5판 샘플 원본 · 스크립트 출력은 이 폴더에서 재현된다).
