# lm-data-reading-guide 변경 이력

## 1.0.0 · 초안 (미배포)
- 리스닝마인드 MCP 검색 데이터를 읽는 규칙 8줄 · keyword_info 필드 뜻 · 기준 줄 (시험을 거친 문장 그대로)
- 상황별 참고 문서 5개: 키워드 작업 · 캠페인 전후 · 브랜드 비교 · 성별·연령 · 도구별 주의
- `scripts/compare.py` 기준 월 전후 계산 + 엑셀(요약표 · 월별 원자료 · 계산식 · 조회기록)
- `scripts/check_answer.py` 답의 숫자를 응답과 대조 (내부 검사용)
- `tests/` 실제 응답에서 추린 fixture 로 두 스크립트를 실행하는 unittest

## 1.0.0 · 초안 수정 (실행 시험 반영 · 미배포)
- 다른 리포트 스킬과 함께 실행될 때의 절 추가: 그 스킬이 정한 호출(도구·입력·횟수·is_skills 등)을 그대로 따르고, 이 스킬 때문에 추가·시험 호출을 하지 않는다. 최신 달을 받지 않았으면 기준 줄에 "가장 최근 달은 이번 응답에서 확인하지 않음". lm-search-context 와 함께 켠 실행에서 keyword_info 를 일부 키워드로 먼저 부르고 전체로 다시 부르는 일이 3회 중 2회 있었다(보조 스킬 없이는 6회 중 0회). 규칙 1~8 문장은 그대로다
- `compare.py`: `--baseline YYYY-MM:YYYY-MM`(구간 월평균 · 결측 월은 분모에서 빼고 표시) · `--months` 비교 월 여러 개 · 비교 월마다 기준 대비·전월비·전년 동월비(구글/네이버/합계) · 묶음도 같은 방식 · 계절성(과거 연도의 같은 달 ÷ 같은 기준 구간, 과거 범위 안/밖) · 엑셀에 최근 24개월 · 계절성 시트 추가(앞 네 시트는 그대로) · 같은 키워드가 여러 파일에 있으면 한 번만 · 키워드가 많으면 채팅 표는 `--md-max` 개까지만
- `check_answer.py`: 월·연도 범위("6~8월", "9→10월", "2024·2025년"), 날짜("10/14", "10/15~20"), 경로 시점("3m"), "N행" 을 거른다 · 근처에 적힌 기준 구간 대비 증감률·배수로도 맞춘다 · "1.52·1.84·1.24배" 처럼 목록 끝 단위를 앞 숫자에 붙인다 · 범위 요약·여러 해 요약·다른 도구 숫자는 `unverifiable` 로 따로 낸다 · 줄에 키워드가 없으면 표 머리글·같은 문단의 키워드로 범위를 좁힌다

## 1.0.0 · 초안 수정 (사실 확인 반영 · 미배포)
- references/tool-cautions.md: 이슈 점수는 검색량이 아닌 상대 점수(같은 조회 안 순위용, 계산식 비공개) · path_finder 시점 값은 날짜를 정할 수 없어 행사일에 맞춘 직전·직후 비교를 만들 수 없다고 이유를 밝혀 고침 · cluster_finder 는 과거 시점 조회가 가능하니 변화를 말하려면 과거 시점과 키워드로 비교
- references/gender-age.md: 한국 한정·네이버 원천은 유지, "구글 검색과 통합하여 산출" 문장이 있어 반영 매체는 단정하지 않음
- SKILL.md: keyword_info 필드 뜻에 nv_code=1 한 줄 · 계산 스크립트를 언제 쓰는지(파일 요청이면 반드시 엑셀, 여러 키워드·여러 달은 compare.py, 짧은 질문은 직접 답하고 엑셀 안내 한 줄)

## 1.0.0 · 초안 수정 (본 시험 부작용 · 미배포)
- description 첫머리: "Read this BEFORE calling any ListeningMind MCP tool … whether … or while another lm-* report skill is running" → "When an lm-* report skill handles the request, start that skill first and follow its steps in order, including asking the user for market and language; these rules then only govern how numbers are read and written. Otherwise read this before calling …". 쿼리파인더와 함께 켠 시험에서 이 스킬을 먼저 읽은 실행 5회 중 4회가 시장·언어를 묻지 않고 intent_finder 를 불렀다(보조 스킬 없이는 6회 중 1회)
- SKILL.md 함께 실행 절: 그 스킬의 확인·되묻기 단계를 건너뛰지 않고 첫 단계부터 · 시장·언어를 짐작하지 않음 · 호출은 한 번에 하나씩(동시에 보내 한 번 거절되고 재호출한 4회 사례)
- tool-cautions: cluster_finder 묶음 크기·비중은 data_type all/communities 로 묶음 정보를 받아 키워드 수 기준으로 내고 "검색량 비중이 아니다"라고 밝힌다. "묶음 번호가 아니라 키워드로" 는 시점 비교에만 해당한다고 범위를 좁힘

## 1.0.0 · 초안 수정 (description 순서 · 미배포)
- description 을 "무엇에 쓰고 언제 읽는지(리포트 스킬 없이 7개 도구 중 어느 것이든 부르기 전 · 검색량·경로·클러스터·이슈·검색 결과·AI 개요 질문)"로 시작하고, 리포트 스킬 예외 문장을 뒤로 옮김. 트리거에 "검색 경로", "클러스터", "묶음", "이슈", "화제", "검색 결과", "AI 개요" 추가, 길이 제한 때문에 "검색량 알려줘" 를 뺌. 046dd01 재시험에서 스킬 없는 숫자 질문 중 검색량이 아닌 도구 문항의 읽힘이 23/23 → 17/23 으로 줄었던 것을 되돌리려는 것

## 1.0.0 · 초안 수정 (리포트 스킬로 보내는 조건 좁힘 · 미배포)
- description: 리포트 예외 문장을 "This skill never starts another skill: answer questions that do not ask for a report directly with the MCP tools. Only when the user asks for a report, page or dashboard, or an lm-* report skill is already running, follow that skill's steps …" 로 바꿈. 길이 때문에 설명 부분(데이터에 없는 것의 예시 등)을 줄임
- 본문 '다른 리포트 스킬과 함께 실행될 때' 첫 항목: 이 스킬은 다른 스킬을 시작하지 않고, 리포트를 요청하지 않은 질문은 MCP 도구로 바로 답하며, 아래 항목은 리포트 요청이나 리포트 스킬 실행 중일 때만 적용한다
- b1a031b 시험에서 리포트를 요청하지 않은 짧은 질문 56회 중 7회가 리포트 스킬로 넘어가 되묻고 멈췄다(보조 스킬 없이는 0회)

## 1.0.0 · 초안 수정 (도구별 데이터가 만들어지는 방식 · 미배포)
- references/data-origin-<도구>.md 7개(keyword_info · intent_finder · path_finder · cluster_finder · trend_finder · serp · ai_overview): 정의 · 원천 · 가공 · 갱신 · 필드 뜻 · 빠지는 까닭 · 틀린 풀이 → 바른 표현 · 확인되지 않은 것. 빌드가 references/ 의 하위 폴더를 싣지 않아 폴더 대신 파일 이름 앞에 data-origin- 을 붙였다
- SKILL.md: "도구별 데이터가 만들어지는 방식(핵심)" 절 · 상황표에 data-origin 행 · volume_trend 읽는 법(4.12 는 +412%, 0.78 은 +78%, 3개월 전 0 이면 최근 월 값) · volume_avg 는 12개월 평균이 아님
- tool-cautions: 이슈 점수를 "상한 없는 상대 점수"에서 "0~100, 검색량 없음, 같은 날짜 안 순서용"으로 고침 · 묶음은 조회마다 달라질 수 있음
- gender-age: 플래그의 뜻(평균보다 두드러짐, 과반 아님)과 필드 이름

## 1.0.0 · 초안 수정 (이름 변경 · 스킬 규약 · 미배포)
- 이름을 lm-data-reading-rules 에서 lm-data-reading-guide 로 바꿨다(폴더 skills/data-reading-guide). 위 이력의 옛 이름은 그때의 이름이다
- 스킬 개발 가이드 규약에 맞춤: frontmatter(allowed-tools 에 MCP 도구 7종, category analysis), Prerequisites · Inputs · Execution · Output · MCP call protocol · Don'ts 절. 기존 규칙·필드 뜻·도구별 사실·기준 줄·참고 문서 표·계산 스크립트는 문장을 바꾸지 않고 이 절들 안으로 옮겼다
- 새 규칙: 개인정보가 든 요청은 호출 전에 멈춤 · API 키를 묻지도 쓰지도 않고 직접 호출 요청은 거절 · 대상 키워드가 없으면 묻고 멈춤(시장은 따로 되묻지 않음) · 지어내지 않음 · 답에 도구 이름과 비용을 적지 않음
- 호출 규약: user_query · is_skills · skill_desc 세 블록, 캐시(scripts/mcp_cache.py, 표준본 그대로) lookup → 호출 → store
- description: 영어 발동 문구를 넣고, 길이 때문에 설명 문장 하나("It covers …")를 뺐다

## 1.0.0 · 초안 수정 (본문 영어화 · 미배포)
- SaaS 규약대로 SKILL.md 와 references 본문을 영어로 옮겼다. 뜻은 바꾸지 않았다
- 답은 사용자의 언어로 쓴다고 적었다. 기준 줄 서식과 고정 문구("아직 반영 전", "응답에 없음", "가장 최근 달은 이번 응답에서 확인하지 않음", "검색량 미확인", "판단 유보", 엑셀 안내 한 줄, 계산 스크립트의 표시·시트 이름)는 한국어를 그대로 두고 뜻을 함께 적었다. 일본어·영어 사용자에게는 같은 뜻으로 옮겨 쓴다

## 1.0.0 · 초안 수정 (description · API 키 규칙 · 미배포)
- description 을 시험 판(desc8)으로 바꿨다: 리포트 스킬이 없을 때 첫 호출 전에 반드시 읽고, API 키 질문에도 읽도록 했다. 발동 문구를 조정했다(1,022자). 시험에서 읽힘 58/62 → 62/62, 무관한 질문 0/10, 리포트 요청 18/18
- API 키: 키를 주거나 직접 호출하라고 하면 그 턴에는 어떤 도구도 부르지 않는다. 붙여 넣은 키는 폐기(재발급)를 권하고, 커넥터로 대신 조회할지 물은 뒤 동의하면 조회한다(시험 3/3)

## 1.0.0 · 초안 수정 (답에서 피할 표현 · 미배포)
- "Wording to avoid in the answer" 절을 더했다: "함께 검색되는" 대신 성격을 밝힌 표현 · 경로를 사람의 행동으로 쓰지 않음 · 이슈 점수 1위를 "가장 큰 이슈"라 하지 않고 점수를 나누거나 더하지 않음 · 기록일을 "발생일"로 쓰지 않음 · 키워드 수로 수요를 말하지 않음 · 수집일 없이 "노출됩니다"라고 쓰지 않음. 다시 판정한 20문항에서 데이터를 틀리게 풀이한 답이 7/20 → 0/20
