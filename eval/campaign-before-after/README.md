# lm-campaign-before-after 자가진단 (AR-59)

스킬 제안 키트 `lm-skill-selfcheck` 2.0.0 으로 채점한 기록이다 (checks.py · mcp_cache.py 무수정).

- 최종(5회차 · 최종 빌드): S·P·Q·G 10항목 모두 통과 · 데이터 호출 8회 · 16 Lima → `grading/평가보고서.html` · `grading/가격예시.html`
- 1회차 7/10(Q2·Q3·G1 · 달 없는 급변 점검에서 전후 표가 빔) → 수정 → 2회차 10/10 → 답 결함(한국어 '기준월' 혼동·비용 합계)·쪽 넘김·trend_finder 캐시를
  고칠 때마다 다시 돌려 3·4·5회차 10/10. 회차별 결과는 `round1~4/results.json`, 고친 내용은 `findings.json` 의 `fix`
- 케이스 8개는 `plan.json`(요청 문장은 모두 일반어·가상) · 케이스마다 새 Claude Code 대화(`tools/run_cases.py`)로 실제 ListeningMind MCP 에 돌렸다.
  `spec.json`·`pricing.json` + `plan.json` → `tools/make_cases_json.py` → `cases.json`(키트 입력)
- `cases/<n>/log.jsonl` 은 호스트 대화 기록에서 `tools/make_log.py` 로 뽑았다(실제로 나간 인자·받은 봉투). c07 은 c04 대화를 이어 `cases/c04/log_c07.jsonl`
- 답 원문(reply_*.md)은 싣지 않았다 — 이슈 목록에 공개 기사 속 회사 이름이 들어 있어서다. 평가 작업 폴더(skills-work)에 남아 있다.
- 3개국 예시 요청은 `examples_plan.json` (결과는 저장소 밖 제출 폴더)
