# 도구별 주의

intent_finder · path_finder · cluster_finder · trend_finder 결과를 해석할 때 읽는다.

intent_finder·path_finder·cluster_finder는 검색량을 주지 않는다. cluster_finder에 지금 있다는 것만으로 "새로 생긴 관심"이라고 쓰지 않는다. trend_finder의 이슈 점수는 검색량이 아니다. path_finder의 기간 구분 값(curr, 3m 등)은 행사 직전·직후 비교가 아니다.

## 확인 상태

위 문장 가운데 아래 표시가 붙은 뜻은 아직 확인하지 않았다. 확인 필요인 뜻을 답에서 단정하지 않는다.

- intent_finder 응답은 키워드 문자열 목록뿐이고 검색량이 없다 — 확인됨
- path_finder 응답은 경로(키워드 나열)뿐이고 키워드별 수치가 없다 — 확인됨
- cluster_finder 응답은 묶음과 연결뿐이고 검색량·의도가 없다 — 확인됨
- path_finder 의 curr · 3m · 6m · 9m · 12m 은 그 시점의 경로 스냅샷이고, 기간 합계가 아니다 — 확인됨
- path_finder 의 3m 등이 정확히 어느 기간의 데이터로 만든 스냅샷인지 — 확인 필요
- cluster_finder 를 curr 말고 과거 시점으로 불러 비교할 수 있는지 — 확인 필요
- trend_finder 이슈 점수의 정의(무엇으로 계산하는지) — 확인 필요. 검색량은 keyword_info 로 따로 받는다는 것까지만 확인됨
