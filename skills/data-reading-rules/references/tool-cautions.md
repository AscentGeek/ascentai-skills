# 도구별 주의

intent_finder · path_finder · cluster_finder · trend_finder 결과를 해석할 때 읽는다.

intent_finder·path_finder·cluster_finder는 검색량을 주지 않는다. 검색량은 keyword_info 로 따로 받는다.

## trend_finder 이슈 점수

이슈 점수(issue_score)는 검색량이 아니다. 높을수록 이슈성이 크다는 상대 점수이고 상한이 없어서, 같은 조회 결과 안에서 순위를 볼 때만 쓴다. 다른 키워드나 다른 기간의 점수와 크기를 견주지 않고, "몇 배 더 화제"처럼 풀지 않는다. 계산식은 공개돼 있지 않으므로 점수가 무엇으로 정해지는지 지어 쓰지 않는다. 규모는 keyword_info 검색량으로 따로 확인한다.

## path_finder 시점 값

time_point 는 curr(현재)와 3m·6m·9m·12m(조회일 기준 3·6·9·12개월 전 시점) 가운데 하나다. 날짜나 기간을 직접 정할 수 없으므로 행사일에 맞춘 직전·직후 비교는 만들 수 없다. 두 시점 사이에 행사가 끼어 있으면 "그 시점과 지금의 경로가 이렇게 다르다"까지만 말하고, 그 차이가 행사 때문이라고 쓰지 않는다. 각 시점 결과가 어느 기간의 데이터로 만들어졌는지는 적지 않는다(응답에 기준 날짜가 없다).

## cluster_finder 시점 값

cluster_finder 에 지금 있다는 것만으로 "새로 생긴 관심"이라고 쓰지 않는다. 변화를 말하려면 time_point(curr, 3m, 6m, 9m, 12m)로 과거 시점을 한 번 더 조회해 현재와 비교한다(호출마다 비용이 든다). 비교할 때는 limit·hop 을 같게 두고, 묶음 번호가 아니라 묶음에 든 키워드로 견준다. 묶음 번호가 시점 사이에 같은 묶음을 가리킨다는 근거는 없다. 지금 결과에만 있는 키워드는 "그 과거 시점 결과에는 없었다"까지만 말하고, 검색량이 늘었다는 말은 keyword_info 월별 값으로 확인한 뒤에 쓴다.

## 확인 상태

- intent_finder · path_finder · cluster_finder 응답에 검색량이 없다 — 확인됨
- trend_finder 이슈 점수는 검색량이 아닌 상대 점수이고 같은 조회 안 순위용이다 — 확인됨
- trend_finder 이슈 점수의 계산식 — 확인 필요 (공개 문서에 없다)
- path_finder · cluster_finder 의 time_point 값의 뜻과 날짜 지정 불가 — 확인됨
- path_finder · cluster_finder 의 각 시점 결과가 어느 기간의 데이터인지 — 확인 필요 (문서마다 다르다)
- cluster_finder 를 과거 시점으로 조회할 수 있다 — 확인됨
