# CHANGELOG · lm-trend-issue-weekly

## 0.1.0 (기획 중 · 배포 전)

손으로 만든 첫 주간 이슈 페이지(2026-12-16)를 사람 없이 매주 도는 코드로 묶은 1차.

- `scripts/weekly.py` 한 진입점: `state-extract` · `fetch` · `select` · `plan` · `diff` · `build` · `pool-import`
- 기록(state) v2: 페이지 안 `<pre id="state">`. 풀 · 별칭 · 주별 이슈 · 마지막 검색량 달. 최근 26주까지
- select 규칙을 `config/select_rules.json` 으로 분리 (글자 겹침 단계, 합치기, 잡음, 판정 대기)
- 페이지 템플릿 일반화: 브랜드 하드코딩 제거, 사람이 쓰던 글은 `notes.json`(자리표시)로, "지난주 대비" 칸 추가
- `RUNBOOK.md`: 예약 실행 프롬프트로 그대로 쓰는 절차 (구글 트렌드가 막힌 주의 경로 포함)
- 시험: 가상 표본 단위 시험 30건, 실자료 대조 `tests/reference_check.py` (첫 실물과 핵심 숫자 일치)
