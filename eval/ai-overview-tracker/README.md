# lm-ai-overview-tracker 자가진단 (AR-60)

스킬 제안 키트 `lm-skill-selfcheck` 2.0.0 으로 채점한 기록이다 (checks.py · mcp_cache.py 무수정).

- **최종(5회차)**: S·P·Q·G 10항목 모두 통과 · 데이터 호출 22회 · 6.0 크레딧 → `grading/평가보고서.html` · `grading/가격예시.html`
- 1회차 9/10(Q1 · 새 화면 없는 달에 키워드 표가 없음) → 2회차 8/10(Q3·G1 · 그 증빙 표의 언급 플래그에 근거 ID 없음) → 3회차 10/10 → 4회차 10/10(경쟁사 도메인 미승인일 때 인용 1위를 「제3자」로 쓰지 않게 고친 뒤 c04·c07 재실행) → **5회차 10/10**(AI 개요 전문 출력을 넣은 빌드로 c04~c07 재실행 · 그 뒤 xlsx 열 설명·시장 언어 머리글 추가 — 채점 CSV 는 같음).
  고친 내용은 `findings.json` 의 `fix`, 회차별 결과는 `round1~3/results.json`.
- 4회차 뒤 바뀐 것은 예약 지시문 틀 문구뿐이다(T9 결과 반영 · 스크립트·SKILL.md 는 4회차 빌드와 같다).
- 케이스 8개는 `plan.json` · 케이스마다 새 Claude Code 대화(`tools/run_cases.py`)로 실제 ListeningMind MCP 에 돌렸다(한 번에 하나씩).
  `spec.json`·`pricing.json` + `plan.json` → `tools/make_cases_json.py` → `cases.json`(키트 입력). 3회차는 c06 만 최종 빌드로 다시 돌렸다 —
  2회차→3회차에 바뀐 것은 '새 화면 없음' 결과 파일뿐이다.
- 모드별: 첫 진단 c04 · 월간(변화 있음) c05 · 새 화면 없음 c06. 6종: 되묻기 c01 · 거절 c02 · 개인정보 c03 · 정상 c04~c06 · 반복 c07(c04 대화 이어서,
  `cases/c04/log_c07.jsonl`) · 빈 결과 c08.
- c05 · c06 의 저장 폴더는 `tools/prep_stores.py` 가 T7 실제 응답(전기차 충전 10개)으로 만든다. c05 는 기준선을 31일 앞당기고 일부 문장을 바꾼
  **합성 기준선**이다(변화가 나오게 하려는 로컬 시험용). c06 은 같은 날 만든 기준선 그대로다.
- `cases/<n>/log.jsonl` 은 호스트 대화 기록에서 `tools/make_log.py` 로 뽑았다. 답 원문(reply_*.md)과 대화 기록은 싣지 않았다 — 평가 작업 폴더(skills-work)에 있다.
- 케이스 문장은 가상 자사(별빛충전 · example-charge.com)와 일반 카테고리(전기차 충전) · 공공기관(환경부 · 한국전력)뿐이다. 고객 회사 이름은 쓰지 않았다.

## 같이 본 시험 (저장소 밖 로컬)

| 시험 | 결과 |
|---|---|
| 개발 전 확인(serp 빈 응답 · aio_count) | 실제 호출 5회 — 상태 4개 규칙 확정 (`references/data-contract.md`) |
| 실제 고객 케이스 테스트셋 9건 + 10-2 추가분 | 352/352 일치 (oracle v2 숫자 307 · R01 · R02 · A1~A3 · 수기 정답 20행 · 근거 행) |
| T7 예약 완주(로컬 Claude Code) | serp 30건 순차 · 12건에서 끊고 재개 · 5분 23초 · 3.0 크레딧 통과 |
| 가상 셀프테스트 `tests/selftest.py` | 141/141 |
| 예약 지시문 `tests/selftest_schedule.py` | 통과 · kr 2,392/2,400 · en 3,592/3,600 |
