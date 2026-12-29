# CHANGELOG · lm-ai-overview-tracker (구글 AI 개요 월간 점검)

## 1.0.0 · 2026-12-29 · AR-60

첫 공개판. 계획서 `AI노출월간점검_개발계획_v2.md`(리뷰 2건 반영) 그대로 개발했다. 아래는 배포 전 사내 개발 이력이다.

- 모드 4개: 첫 진단(`ai_overview` 1회) · 월간 등록(감시 목록 확정 + `serp` 기준선) · 월간 점검(키워드별 직전 유효 관측과 비교) · 한 키워드 보기.
- 개발 전 확인(2026-12-28 실제 호출): serp 빈 응답의 두 뜻 — `collected_at` 키가 없으면 저장 화면 없음(`no_snapshot`), 날짜가 있고 data가
  비면 AI 개요 없음(`snapshot_no_aio`). `ai_overview` 의 `aio_count` 는 AIO 있는 키워드만으로 limit 까지 채운 수(AIO 없는 시드는 결과에서 빠짐).
- 근거 표 `aio_evidence.csv`(맞은 별칭 · 앞뒤 80자 · reference/snippet_link/same_screen · 출처 제목·URL)와 근거 ID를 붙인 '고칠 순서'.
- 분자/분모 표기, 분모 0 = 산출 불가, 범위 첫 줄과 다음 단계 끝 줄은 `summary.py` 가 고정(ko · en · ja).
- 월간: 신선도(refreshed · same · regressed), 유효 쌍만 비교(D15), 관측/확정 변화(D14), 최소 표본 10쌍·50%, 갱신 0이면 3줄 결과와
  run_log(`no_new_snapshot`), 키워드마다 partial 저장·같은 실행 ID 재개(10건마다 체크포인트), 부분 결과로 기준선을 바꾸지 않음.
- 사전 버전(`aio_dict_vN.json` · `dict_history_vN.csv`): 짧은·중복·일반어 별칭은 확인 전까지 보류, 승인 도메인은 정확한 호스트·점 구분 하위 도메인만,
  사전이 바뀌면 저장한 원문으로 양쪽 재계산(경보 제외).
- 경보 3단계(review · act · collection_check), `aio_trend_<run>.csv`, xlsx 첫 시트 한 장 요약.
- 예약 지시문 틀(kr 2,400자 · en 3,600자 상한, `tests/selftest_schedule.py`) — 스킬 없이 혼자 돈다.
- T7(로컬 Claude Code · 실제 MCP): serp 30건 순차, 12건에서 끊고 재개 — 5분 23초 · 3.0 크레딧 통과. 시험 중 고친 것: 중단 결과의 끝 줄,
  중단 때 체크포인트, 중단 범위 줄의 저장일, 호출마다 다른 내려받기 파일 이름.
- oracle(skills-work 사본)을 v2 규칙으로 고치고 바뀐 기댓값을 `expected/CHANGES.md` 에 적었다(references 키 없는 AIO 는 인용 분모에서 제외 등).
- 자가진단(키트 lm-skill-selfcheck 2.0.0 · 케이스 8개 · 새 대화 · 실제 MCP): 1회차 9/10 → 2회차 8/10 → 3회차 10/10 → 4회차 10/10. 고친 것: 새 화면 없는 달에도
  키워드별 상태·신선도·저장일 표와 근거 행을 남김(실행 증빙 · 스냅숏은 만들지 않음) · 월간 요약 줄에 등록 브랜드 언급 구성비(%) · 경쟁사 도메인 미승인일 때
  인용 1위 호스트를 '제3자'로 쓰지 않음(미분류).
- T9(스킬 없이 예약 지시문만): 변화 판정이 스킬 결과와 행 단위로 같음. 지시문에 '범위 문장 앞에 다른 문장 없이'와 다음 단계 고르는 규칙을 넣음(kr 2,394/2,400).

- owner 피드백(결과 확인 뒤): **AI 개요 전문**을 결과에 넣는다 — 키워드별 본문 전체(자르지 않음, 목록·머리·참조 번호 [n] 유지)와 참조 목록을
  `aio_fulltext.csv` · `aio_references.csv` · `aio_fulltext.html`(키워드를 고르면 전문·참조) · xlsx 시트 «AIO full text» · «AIO references» 로.
  첫 진단 · 월간(`_<run>`) · 새 화면 없는 달 모두. serp 관측에 원문 블록(`blocks`)을 그대로 보관해 스냅숏에도 그 달 본문이 남는다.
  예약 지시문에 "스냅숏은 본문·참조 원문 그대로"(T9 에서 지시문만 쓴 실행이 원문을 줄였음). 3개국 예시를 실제 브랜드(LG전자 · パナソニック · Nike)로 다시 만듦.
- 열 설명: `scripts/columns.json` 한 곳에서 xlsx 머리글(사용자 언어) · 마지막 «열 설명» 시트(열 이름·뜻·값 예시·세는 방법 · 코드값 뜻 · 브랜드 열 읽는 법) ·
  `references/metrics-schema.md` 열 절(en · ko 생성)이 나온다. selftest 가 '출력 열·코드값이 모두 설명에 있다'와 '문서가 생성 결과와 같다'를 검사(141/141).

