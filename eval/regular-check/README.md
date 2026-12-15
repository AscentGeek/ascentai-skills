# lm-regular-check · 샘플 재현

MCP 를 부르지 않고 스킬 스크립트를 끝까지 돌려 보는 자료다. `./run.sh` 한 줄로 월간·주간 페이지를
만들고 검사까지 한다. 원자료는 12/15 테스트 데이터(가상의 고객 "샘표", 한국 시장)다.

| 폴더 | 들어 있는 것 |
|---|---|
| `sample/` | `keywords.csv`(입력 예시 50키워드 · 제품라인 3개) · `raw/` · `notes.json`(LLM 이 쓰는 파일의 예시) |
| `weekly-sample/` | `raw/`(급상승 목록 · 검색 경로 · 클러스터) · `weekly.json` · `ko_terms.json` · `keywords.json` |

원자료 출처 · 사내 리뷰용 샘플(월간 정기 점검 · 주간 이슈 5판)의 `raw/` 에서 가져왔다. 두 가지만 손댔다.

- `sample/raw/ki_main_01.json` 은 등록 키워드 50개의 `keyword_info` 레코드를 원본 네 파일에서 모은 것이다
  (레코드 내용은 그대로). 실제 실행에서는 한 번의 호출 결과가 이 이름으로 저장된다.
- `weekly-sample/raw/ki_cluster_*.json` 은 클러스터에 든 키워드만 남기고 `ads_metrics` 를 뺐다 (용량).

결과는 `*/out/` 에 생기고 커밋하지 않는다. 같은 월간·주간 결과를 `examples/lm-regular-check/` 에 둔다
(주간은 사내 리뷰용 5판 샘플 원본 · 스크립트 출력은 이 폴더에서 재현된다).
