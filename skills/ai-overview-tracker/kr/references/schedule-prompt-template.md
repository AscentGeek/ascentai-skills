# 월간 점검 — 예약 실행 지시문 틀

「월간 등록」에서 쓴다. 예약 작업이 실행하는 지시문이다. `<!-- 틀 시작 -->` 과 `<!-- 틀 끝 -->` 사이를 복사해 `{{…}}` 칸을 모두 채운다.
`scripts/schedule_prompt.py` 가 `aio_watch.json` 과 저장 위치로 칸을 채워 준다(직접 채우지 않는다).

왜 이렇게 긴가: ChatGPT 웹 예약은 클라우드에서 돌아 Mac 에만 설치한 스킬을 쓸 수 없다(lm-search-volume-tracker 시험 2026-12-24:
짧은 지시문 실패, 절차 전체를 담은 지시문 2026-12-27 재시험 통과). 그래서 **이 지시문만 따라도 스킬이 있을 때와 같은 결과가 나오게** 쓴다.
Claude 예약에도 같은 지시문을 쓴다 — 어느 예약 환경에도 스킬이 있다는 보장이 없다(`platform-schedules.md`). 모든 플랫폼에서
ListeningMind·Drive 커넥터 승인을 «항상 허용»으로 둔다.

칸 채우기 (`aio_watch.json` · 저장 위치에서 읽는다)
- `{{이름}}` 등록 이름 · `{{시장}}` 한국/일본/미국 · `{{gl}}` kr/jp/us · `{{키워드 수}}` watchlist 행 수 · `{{예상 비용}}` 키워드 수 × 0.1
- `{{저장 위치}}` `{{폴더 ID}}` Drive 폴더 `ListeningMind AI개요점검/<이름>/` 의 URL 과 ID(등록 때 올린 파일의 `parentId`)
- `{{자사}}` 자사 브랜드 이름 · `{{자사 도메인}}` 승인한 자사 도메인(쉼표로). 별칭·경쟁사·사전 버전은 저장 위치의 aio_dict 파일이 기준이다
- 로컬 폴더(B) 예약이면 «저장 위치» 줄을 그 폴더 경로로 바꾸고 create_file 괄호를 뺀다. 파일 규칙은 그대로 둔다.

길이: 채운 뒤 **2,400자 이하**(공백 포함 · 영문판 상한 3,600). 실제 예약 지시문 길이 제한은 확인하지 못했다 `[가정]` — 등록이
잘리거나 거부되면 «결과 요약»부터 줄인다. 파일 규칙·상태 판정·비교 규칙·멈춤 규칙은 줄이지 않는다. `tests/selftest_schedule.py` 가
칸·규칙·길이를 검사한다.

<!-- 틀 시작 -->
[구글 AI 개요 월간 점검 · {{이름}}] 이 지시문만으로 실행(스킬 불필요).
범위: 구글 AI 개요 · {{시장}}(gl={{gl}}, 바꾸지 않음) · 모바일 저장 화면. 저장 위치(이곳 한 곳만): {{저장 위치}} (ID {{폴더 ID}}).
승인 비용: 키워드 {{키워드 수}}개 × 0.1 = 약 {{예상 비용}}크레딧(재시도 별도). 넘기 전에는 멈추고 사람에게 묻는다.
파일 규칙: 새 파일만 쓴다(create_file, parentId={{폴더 ID}}, disableConversionToGoogleType true). 수정·삭제·이름변경 금지. 같은 이름이 있으면 _r2.
1. 읽기: aio_watch.json, watchlist.csv, aio_dict(_vN이 가장 큰 것), aio_snapshot_*.json·run_log_*.csv 전부, partial_{실행 ID}*.jsonl. 실행 ID는 이번 달 YYYY-MM. run_log에 이 ID가 ok·no_new_snapshot이면 조회 없이 끝낸다.
2. partial에 결과가 있는 키워드는 건너뛴다. 나머지 keyword마다 ListeningMind serp(keyword, gl={{gl}}, features=["ai_overview"])를 한 번에 하나씩 순서대로 부른다. 한 건마다 결과 한 줄(keyword, collected_at, state, data)을 partial에 붙이고 10건마다 partial_{실행 ID}_cNNN.jsonl 새 파일로 올린다. Too Many Requests면 잠시 뒤 1회 다시 한다.
3. 상태: 호출 실패면 error, collected_at이 없거나 null이면 no_snapshot, data에 ai_overview 블록이면 aio_present, data가 비면 snapshot_no_aio.
4. 신선도: 키워드마다 직전 유효 관측(aio_present·snapshot_no_aio)과 collected_at을 비교해 나중이면 refreshed, 같으면 same, 이르면 regressed. refreshed만 비교한다. no_snapshot·error는 사라짐이 아니다.
5. 판정: 언급 = aio_dict의 이름과 active 별칭(held 제외)이 AI 개요 본문(snippet·list·bold·emphasis)에 있음(NFKC, 공백·대소문자 무시). 인용 = references url 호스트가 {{자사 도메인}} 또는 점으로 구분된 하위 도메인(제목 일치는 인용 아님). references 키가 없으면 인용은 모름.
6. 변화: aio_appeared·aio_disappeared는 양쪽 유효 화면, mention·citation gained/lost는 양쪽 aio_present일 때만 센다. 처음 바뀌면 observed, 다음 갱신에도 유지되면 confirmed. 비교 쌍이 10개 미만이거나 등록 수의 50% 미만이면 비율 비교 없이 표본 부족.
7. 저장: aio_snapshot_{실행 ID}.json(관측 전부), aio_changes_{실행 ID}.csv(keyword,change,brand,confidence,prev_collected_at,cur_collected_at), aio_trend_{실행 ID}.csv(이전 행+1행), run_log_YYYYMMDD-HHMM.csv(run_id,run_at,status,registered,new_baseline,refreshed,same,regressed,no_snapshot,error,comparable,credits,dict_version).
8. refreshed가 0이면 스냅숏을 만들지 않고 status=no_new_snapshot run_log만 쓴다. 모두 error면 status=failed로 바로 알린다. 중간에 멈추면 status=partial과 남은 수를 적는다. 부분 결과로 기준선·스냅숏을 바꾸지 않는다.
결과 요약(3~5줄, 앞에 다른 문장 없이): 첫 줄 "구글 AI 개요 · {{시장}} · 모바일 저장 화면 · 저장일 {범위} · 실행일 {오늘} · 키워드당 저장 화면 1장 기준. 지금 보이는 화면, AI 모드, ChatGPT·Gemini 앱, 네이버 AI 브리핑과 다를 수 있음." 다음 {{자사}} 언급 n/AI 개요 수·인용 n/d, 비교 n개·변경 n개(갱신 0이면 "실행 완료 · 갱신 0/N · 변화 판단 불가"), 크레딧. 마지막 줄은 다음 단계 한 줄: 자사 언급이 0이거나 경쟁사보다 적으면 AI 옵티마이저 안내(50리마, 실행 안 함), 갱신 0이면 다음 달 재실행, 그 밖엔 Search Console 생성형 AI 보고서.
<!-- 틀 끝 -->

## 채운 예 — 별빛렌터카 (가상 등록 · 폴더 ID는 예시)

이름 "별빛렌터카 장기렌트" · 한국(kr) · 키워드 30개 · 자사 도메인 example-starlight.com. `tests/selftest_schedule.py` 가 이 값으로 틀을 채워
빠진 칸·필수 규칙·길이를 검사한다.
