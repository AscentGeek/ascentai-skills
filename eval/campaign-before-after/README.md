# lm-campaign-before-after 자가진단 (AR-59)

스킬 제안 키트 `lm-skill-selfcheck` 2.0.0 으로 채점한 기록이다 (checks.py · mcp_cache.py 무수정).

> **1.1.0 (2026-12-30)**: 아래 회차 기록과 `grading/평가보고서.html` 은 1.0.0 의 것이다. 1.1.0 은 재평가 결함 수정판이라 자가진단을
> 다시 돌리지 않았다(MCP 호출 없음 · 실제 재평가는 다음 단계). `pricing.json` · `cases.json` 의 가격 설정과 `grading/가격예시.html` 만
> 1.1.0 으로 고쳤다(미반환 재조회 +2 Lima · 후속 추적 제거 · 시기상조 0 Lima).

- **최종(6회차 · 최종 빌드)**: S·P·Q·G 10항목 모두 통과 · 데이터 호출 7회 · 14 Lima → `grading/평가보고서.html` · `grading/가격예시.html`
- 1회차 7/10(Q2·Q3·G1 · 달 없는 급변 점검에서 전후 표가 빔) → 2회차 10/10 → 3·4·5회차 10/10(일반어 케이스) →
  **6회차 10/10(실제 2026 캠페인 케이스)**. 6회차 전에 고친 것: 카테고리어만 있는 전후 비교는 브랜드를 한 번 묻고 멈춘다 · 멈추는 답에
  영어 규칙 문장이 새지 않게 한다. 회차별 결과는 `round1~4/results.json`·`round6/results.json`, 고친 내용은 `findings.json` 의 `fix`
- 케이스 8개는 `plan.json` · 케이스마다 새 Claude Code 대화(`tools/run_cases.py`)로 실제 ListeningMind MCP 에 돌렸다.
  `spec.json`·`pricing.json` + `plan.json` → `tools/make_cases_json.py` → `cases.json`(키트 입력).
  c04·c05·c06 은 아래 시험(t1·t3·t4) 실행을 그대로 썼다. 전후 표 숫자는 `tools/verify_case.py` 가 독립 oracle 로 다시 계산해 대조한다.
- `cases/<n>/log.jsonl` 은 호스트 대화 기록에서 `tools/make_log.py` 로 뽑았다. c07 은 c04 대화를 이어 `cases/c04/log_c07.jsonl`
- 답 원문(reply_*.md)은 싣지 않았다 — 이슈 목록에 공개 기사 속 회사 이름이 들어 있어서다. 평가 작업 폴더(skills-work)에 남아 있다.
- 3개국 예시 요청은 `examples_plan.json` (결과는 저장소 밖 제출 폴더)

## 케이스에 쓴 실제 캠페인 (2026 · 웹 기사로 확인 · ListeningMind 고객 104곳 아님)

| 브랜드 · 사건 | 날짜 | 출처 | 쓰인 곳 |
|---|---|---|---|
| 산토리 하이볼 × 박지훈 브랜드 앰배서더 캠페인 | 2026-05-18 캠페인 영상 공개 | https://sports.khan.co.kr/article/202605181117003 | c02 · c04 · c07 · 예시 kr |
| 조니워커 블루 × 변우석 글로벌 앰배서더 | 2026-04-21 발표 · 4월 21일 이후 캠페인 | https://www.newsis.com/view/NISX20260424_0003605675 · https://www.tatlerasia.com/dining/drinks/byeon-wooseok-is-johnnie-walker-blue-labels-new-brand-ambassador | c03 · 시험 t2 |
| 아웃백 × 안효섭 내레이터 '블랙라벨 씨즐링' 캠페인 | 2026-04 (메뉴 4월 1일 출시) | https://www.newsis.com/view/NISX20260410_0003586721 | c05 |
| 짐빔 하이볼 파인애플 출시 × TWS 신유·도훈 | 2026-07-16 | https://sports.khan.co.kr/article/202607161359003 | c06 |
| ミスタードーナツ × Mrs. GREEN APPLE「ミセスドーナツ」 | 2026-08-07 店頭発売 · 同日 TVCM | https://news.allabout.co.jp/articles/o/123391/ · https://www.crank-in.net/trend/sweets/189282/1 | 시험 t8 · 예시 jp |
| Dunkin' spring menu (Banana Puddin' Cloud Latte) | 2026-03-04 | https://axios.com/2026/03/04/dunkin-banana-drinks-spring-trend-2026/ | 시험 t9 · 예시 us |

c01(카테고리어 '하이볼'만) · c08(없는 브랜드 '쿠루룽파팝123')은 일부러 사건이 없는 문장이다.
