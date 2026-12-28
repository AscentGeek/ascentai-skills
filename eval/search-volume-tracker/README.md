# lm-search-volume-tracker 자가진단 (AR-56)

스킬 제안 키트 `lm-skill-selfcheck` 2.0.0 으로 채점한 기록이다 (checks.py 무수정).

- 최종(3회차): S·P·Q·G 10항목 모두 통과 · 데이터 호출 5회 · 10 Lima → `grading/평가보고서.html` · `grading/가격예시.html`
- 1회차 8/10 (P2·Q1 · 작업 폴더가 세션 스크래치패드에 만들어짐) → 문서 수정 → 2회차 10/10 → 시험 자산·예시를 가상 데이터로 바꾼 최종 빌드로 3회차 10/10.
  회차별 결과는 `round1/results.json` · `round2/results.json`, 고친 내용은 `findings.json` 의 `fix`
- 케이스 8개는 `plan.json`(요청 문장은 모두 가상) · 케이스마다 새 Claude Code 대화(`run_cases.py`)로 실제 ListeningMind MCP 에 돌렸다 · 검증 케이스 장표는 `deck.txt`
- `cases/<n>/log.jsonl` 은 호스트 대화 기록에서 `make_log.py` 로 뽑았다 (실제로 나간 인자·받은 봉투) · `reply_*.md` 는 턴별 답
