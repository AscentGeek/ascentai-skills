# lm-data-reading-rules 변경 이력

## 1.0.0 · 초안 (미배포)
- 리스닝마인드 MCP 검색 데이터를 읽는 규칙 8줄 · keyword_info 필드 뜻 · 기준 줄 (시험을 거친 문장 그대로)
- 상황별 참고 문서 5개: 키워드 작업 · 캠페인 전후 · 브랜드 비교 · 성별·연령 · 도구별 주의
- `scripts/compare.py` 기준 월 전후 계산 + 엑셀(요약표 · 월별 원자료 · 계산식 · 조회기록)
- `scripts/check_answer.py` 답의 숫자를 응답과 대조 (내부 검사용)
- `tests/` 실제 응답에서 추린 fixture 로 두 스크립트를 실행하는 unittest
