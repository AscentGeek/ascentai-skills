# CHANGELOG · lm-trend-issue-weekly

## 0.2.0 (기획 중 · 배포 전)

고객 사례 6곳을 같은 틀의 온전한 주간 페이지로 만들며 고친 것.

- 페이지에 "키워드 풀" 칸(접고 펴기): 묶음별 키워드, 이번 주 걸린 키워드 표시, 만든 방법(연관 검색어에서 / 직접 넣음 / 이슈에서 추가됨), 빼는 말, 고객 분야
- 이슈를 두 층으로: 우리 이슈 / 함께 볼 만한 이슈. 조용한 주·우리 이슈 없는 주도 칸이 비지 않게
- select: 구글 분류가 고객 분야와 같으면 "같은 분야" 약한 후보 · 빼는 말 · `drop_pending` · 품음은 낱말 경계를 지킴(트리⊂셀트리온, irp⊂airport 같은 오탐 제거)
- state: `pool[].origin`·`added`, `exclude`, `field`. notes 의 `pool_add` 로 판정한 이름을 풀에 더함
- 새로 받지 않은 칸(시간별 관심도 · 월 검색량 · 앞뒤 검색 · 다른 나라)은 `build --carry-from` 으로 받은 날 그대로 옮기고 "새로 받지 않은 자료"로 표시
- 이슈 기록 `tf` 를 여러 파일 목록 / null 로 받음. 기록이 몇 건 안 되면 "사람들이 친 말"을 그리지 않고 이유를 적음
- `fetch-download`: download_url 응답을 내려받아 sha256 확인. plan 의 호출이 download_url 로 받음
- 고침: 출처 이름 'instagram.com' 이 'instagracom' 으로 깨지던 것 · 같은 이슈 기록 수가 두 뜻(이슈로 센 것 / 씨앗 전체)으로 섞여 보이던 것을 화면에서 구분 · 출처 칸 도움 함수가 정의 전에 쓰여 페이지가 그려지지 않던 것
- RUNBOOK: 게시 전 올라간 판 전체 읽기, 작업 폴더는 저장소 밖, download_url 로 받기, 묵은 칸 처리

## 0.1.0 (기획 중 · 배포 전)

손으로 만든 첫 주간 이슈 페이지(2026-12-16)를 사람 없이 매주 도는 코드로 묶은 1차.

- `scripts/weekly.py` 한 진입점: `state-extract` · `fetch` · `select` · `plan` · `diff` · `build` · `pool-import`
- 기록(state) v2: 페이지 안 `<pre id="state">`. 풀 · 별칭 · 주별 이슈 · 마지막 검색량 달. 최근 26주까지
- select 규칙을 `config/select_rules.json` 으로 분리 (글자 겹침 단계, 합치기, 잡음, 판정 대기)
- 페이지 템플릿 일반화: 브랜드 하드코딩 제거, 사람이 쓰던 글은 `notes.json`(자리표시)로, "지난주 대비" 칸 추가
- `RUNBOOK.md`: 예약 실행 프롬프트로 그대로 쓰는 절차 (구글 트렌드가 막힌 주의 경로 포함)
- 시험: 가상 표본 단위 시험 30건, 실자료 대조 `tests/reference_check.py` (첫 실물과 핵심 숫자 일치)
