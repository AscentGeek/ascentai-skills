# lm-campaign-before-after — 변경 이력

판 번호의 정본은 `skill.yaml` 의 `version` 한 줄이다. 빌드가 zip 안 SKILL.md `metadata.version` 에 넣는다 (소스 SKILL.md 에는 적지 않는다).

## v1.0.0 (2026-12-28) — 첫 배포판 (AR-59)

캠페인·모델 기용·협업·광고·신제품·재출시 같은 사건의 **전후 검색량 비교**와, 같은 시기에 기록된 이슈를 **원인이 아닌
시점이 맞는 후보**로 붙이는 스킬. 계획(2026-12-23 초안)과 검토 문서(2026-12-28)의 13개 방향을 반영해 처음부터 SaaS 규약으로 만들었다.

### 모드와 범위

- 세 모드: 날짜 있음 · 날짜 없음(조합어 첫 등장으로 기준월 추정, 없으면 한 번 묻기) · 급변 점검(급변 달 + 한 달 점검 표).
- **뺀 것**: 감소 원인 분석 모드 — "검색량이 왜 줄었지"는 lm-search-demand-report 몫. 한 달 점검은 원인 문장 없이 표로만 남겼다.
  사건 없는 이슈 탐색은 lm-trend-issue-report 몫. 둘 다 description 의 '쓰지 않는 곳'에 적었다.
- **1.1 로 미룬 것**: 후속 추적(정기 실행·예약 지시문). 1.0.0 은 후 구간이 덜 찼으면 `provisional_2of3`(잠정 2/3개월)만 표시한다.

### 결정과 근거

- **trend_finder 는 날짜순(오름차순)으로, 기준월 한 달 전부터** 부른다 · 2026-12-28 직접 호출(일반 키워드, 동시 1개)에서
  점수순 365일 상위 30건 중 기준월은 1건, 날짜 내림차순은 최근 2주뿐이었다. 날짜 오름차순 + `period_days` = 오늘 − (B-1 첫날) 은
  기준월 창이 시간순으로 오고, 다음 쪽은 마지막 기록일부터 이어진다(최대 3쪽). 같은 시드에서 브랜드 관련 이슈가 1건 → 7건.
- **관련성 필터**: 브랜드가 이슈 키워드·핵심 구절에 **온전한 단어**로 있고 맥락어(카테고리·사건·제품어 또는 광고·콜라보·출시·매출 등)가
  함께 있어야 `brand_related`. 이름만 있으면 `mention_only`(동명이인 등), 다른 단어의 일부면 `partial_match`.
- **비용**: 실측 `cost_detail.total_cost` 는 호출당 2 (keyword_info 5개 · is_skills 유무 · trend_finder limit 30/100 모두).
  어드민 검수 환경에서 keyword_info 5개가 5였던 기록이 있어, 견적에 키워드당 과금일 때의 상한도 함께 보인다.
- **되묻기는 최대 한 번**: 브랜드·키워드가 없을 때(호출 전), 또는 날짜 없는 질문에서 기준월을 정할 근거가 없을 때(표를 만든 뒤, 같은 데이터로 재계산).
  작은 조회(20 Lima 이하)는 견적만 보이고 승인을 기다리지 않는다.
- **출력 값은 영문 코드값**(`low_base` · `new_entry` · `category_peak_in_pre` · `brand_related` …). 한국어·일본어 읽기는 `references/metrics-schema.md`.
- 작업 폴더는 `./cba_work/<YYYYMMDD-HHMM>/` 고정 · 임시 폴더·스크래치패드 금지 · 마지막 답에 전체 경로.

### 코드

- 새로 쓴 것: `tf_cache.py`(위) · `plan_queries.py`(조회 목록·역할·견적·이슈 창) · `before_after.py`(전후·계절 플래그·기준월 후보·급변 달·한 달 점검·xlsx) ·
  `issue_filter.py`(이슈 쪽 매개변수·관련성 필터).
- 복사한 것: lm-search-volume-tracker 1.0.0 의 `fetch_download.py` · `merge_responses.py`(출력 문구만 영문 코드로) · `series_dedup.py` · `xlsx_lite.py`.
  `mcp_cache.py` 는 스킬 제안 키트 원본 그대로. 키트 파일은 도구 이름 다섯 개(intent_finder · keyword_info · cluster_finder ·
  path_finder · serp)만 받아 trend_finder 를 캐시하지 못한다 → 고치지 않고 `tf_cache.py` 가 그 함수를 그대로 불러 trend_finder 만 더한다
  (같은 캐시 폴더·키 규칙). 3개국 예시 실행에서 드러났다.
- 시험: `tests/selftest.py` · 가상 사례 10건(`tests/testset`, 가상 브랜드·가상 사건, 기대값은 독립 구현 `oracle.py`) ·
  `--testset <폴더>` 로 같은 구조의 다른 테스트셋도 돈다. 실제 요청·고객 브랜드가 든 테스트셋은 저장소에 두지 않는다.
