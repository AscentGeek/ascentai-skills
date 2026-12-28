# 정기 실행 예약 지시문 틀

정기 모드 «예약 등록»에서 예약 작업의 지시문으로 넣는다. 아래 `<!-- 틀 시작 -->`~`<!-- 틀 끝 -->` 사이를 복사해 `{{…}}` 자리를 모두 채운다.
왜 이렇게 길게 쓰나: ChatGPT 웹 예약은 클라우드에서 돌아 Mac에만 설치한 스킬을 쓰지 못한다(12/24 시험). "검색량 표·정기 갱신 스킬 정기 모드, 등록 이름 X" 같은 짧은 지시문은 그 환경에서 실패했고,
절차가 다 들어 있던 지시문은 스킬 없이 성공했다(12/27 이 틀로 만든 지시문도 ChatGPT 재시험 통과). 그래서 **지시문은 스킬이 없어도 그대로 따라 하면 같은 결과가 나오게** 쓴다.
Claude 예약에도 같은 지시문을 쓴다 — 폴더를 지정하지 않은 Claude 데스크톱 예약은 클라우드에서 돌고 계정에 올린 스킬을 쓰지만, 예약 환경마다 스킬이 있다는 보장은 없다(스킬이 있으면 스킬 규칙과 같다).
플랫폼별로 어디서 도는지는 `platform-schedules.md`. 어느 플랫폼이든 ListeningMind·드라이브 커넥터 승인은 «항상 허용»으로 둔다.

채우는 법
- `{{등록 이름}}` 등록 이름 · `{{시장}}` 한국/일본/미국 · `{{gl}}` kr/jp/us · `{{엔진}}` kr이면 "구글·네이버", jp·us면 "구글(엔진 분리 없음)"
- `{{폴더 URL}}` `{{폴더 ID}}` 등록 폴더(드라이브 `ListeningMind 정기갱신/<등록 이름>/`)의 URL과 ID — 등록 때 올린 파일의 `parentId`로 확인한다
- `{{최초 키워드}}` 등록 키워드 앞 5개 + "외 n개"(전부 쓰지 않는다 — 목록 정본은 폴더의 watchlist) · `{{키워드 수}}` · `{{최초 기준월}}` 첫 스냅샷 기준월
- `{{전체 호출 수}}` = ⌈키워드 수 ÷ 1,000⌉ · `{{전체 크레딧}}` = 2 × 전체 호출 수 · `{{합계 크레딧}}` = 2 + 전체 크레딧(새 달 실행 1회)
- `{{실행 주기}}` 예 "주 1회(월 4회 확인)" · `{{월간 크레딧}}` = 2 × 한 달 실행 횟수 + 전체 크레딧(새 달은 한 달에 한 번) — `diff_previous.py register`가 찍는 «견적» 줄 그대로
- 시장(gl)·그룹 종류·임계값은 등록 때 만든 `settings_*.csv`에 있다. 지시문의 gl과 settings의 gl이 같아야 한다(일본 목록이 kr로 돌아가지 않게)
- 틀 판: **svt-table/v2 (스킬 1.0.0)**. snapshot 열은 `build_table.py`의 `CORE_COLS`(= `table.csv` 앞 20열)와 같다 — 수동 실행 표와 예약 실행 표가 같은 규격이라 서로 비교·검증에 다시 쓸 수 있다. `selftest_schedule.py`가 두 목록이 같은지 검사한다
- 로컬 폴더(B) 예약이면 «저장 위치» 줄을 그 폴더 경로로 바꾸고 create_file 괄호는 지운다. 파일 규칙은 그대로 둔다. 로컬 예약은 어느 플랫폼이든 그 시간에 컴퓨터가 깨어 있고 앱이 실행 중이어야 돈다 — 등록할 때 사용자에게 알린다.

글자 수: 채운 결과가 **2,000자 안팎**(공백 포함, 2,400자 이하)이 되게 한다. ChatGPT·Claude 예약 지시문의 실제 글자 수 한도는 확인하지 못했다 `[가정]` —
등록이 잘리거나 거부되면 «결과 요약»의 둘째 줄부터 줄이고, 파일 규칙·기준월 판단·계산 규칙은 줄이지 않는다.

<!-- 틀 시작 -->
[{{등록 이름}}] ListeningMind 검색량 정기 갱신 — 이 지시문만으로 실행한다(스킬 없이 됨).

목적: {{시장}}(gl={{gl}}, 바꾸지 않음) 등록 키워드의 {{엔진}} 월별 검색량을 ListeningMind keyword_info로 갱신하고 지난번과 비교한다.
저장 위치(이곳 한 곳만): Google Drive 폴더 {{폴더 URL}} (폴더 ID {{폴더 ID}}). 모든 파일을 여기서 읽고 쓴다.
최초 등록: {{최초 키워드}}({{키워드 수}}개), 최초 기준월 {{최초 기준월}}. 매 실행은 이 폴더의 최신 등록 목록을 쓴다.
승인 비용: 기준월 확인 1회 약 2크레딧. 새 기준월이면 전체 조회 {{전체 호출 수}}회(약 {{전체 크레딧}}크레딧) 추가, 합계 약 {{합계 크레딧}}크레딧. {{실행 주기}}면 월 약 {{월간 크레딧}}크레딧. 유료 재시도나 이 범위를 넘기 전에는 멈추고 사람에게 확인받는다.

파일 규칙
- 새 파일만 쓴다(create_file, parentId={{폴더 ID}}, contentMimeType text/csv, disableConversionToGoogleType true). 기존 파일 수정·삭제·이름변경·휴지통 이동 금지.
- 목록 watchlist_YYYYMMDD-HHMM.csv(keyword,group)·설정 settings_YYYYMMDD-HHMM.csv(key,value)는 이름이 가장 늦은 것.
- snapshot_YYYY-MM.csv·changes_YYYY-MM.csv. 같은 달 재실행은 _r2, _r3…(숫자로 비교해 가장 늦은 것).
- 실행 기록: 실행마다 run_log_YYYYMMDD-HHMM.csv 새 파일(같은 분이면 _2). 열 run_at,name,step,result,prev_ref_month,ref_month,calls,credits,note
- 같은 이름이 여러 개면 modifiedTime이 가장 늦은 것.

절차
1. 최신 watchlist·settings, 최신 snapshot, run_log 전부를 읽는다.
2. 기준월 확인: watchlist 첫 키워드 1개로 keyword_info(gl={{gl}}, data_type=ads_info). 응답 마지막 달이 기준월.
3. 그 달이 최신 snapshot 기준월과 같으면 run_log에 "새 달 없음" 한 줄만 새 파일로 쓰고 끝낸다.
4. 새 달이면 watchlist 전부를 keyword_info(1회 최대 1,000개)로 조회한다. 공백을 지워 요청어와 맞춘다. 오지 않은 키워드는 0이 아니라 미반환. 모든 행이 가진 마지막 달이 최신 snapshot과 같으면 snapshot·changes 없이 run_log "새 달 아님"만.
5. 계산: vol_12m=기준월 끝 12개월 합(gg·nv 따로도), avg_12m=÷12, sum_3m·avg_3m=기준월 끝 3개월. yoy_3m=마지막 달(기준월)을 뺀 최근 3개월 합 ÷ 전년 같은 3개월 합 − 1. 전년 3개월 합 3,000 미만이면 변화값을 비우고 기저 부족. nv_code=1인 달은 결측 — 0으로 더하지 않고, 창에 걸리면 그 합·평균·비율 모두 빈칸(부분합 금지).
6. snapshot 열(이 순서): keyword,group,requested_as,match_status,canonical,gl,ref_month,queried_at,vol_12m,vol_12m_gg,vol_12m_nv,avg_12m,sum_3m,avg_3m,yoy_3m,status,peak_month_12m,missing_reason,label,table_schema(=svt-table/v2).
changes 열: keyword,group,prev_vol_12m,vol_12m,delta_pct_vol_12m,direction,prev_yoy_3m,yoy_3m,delta_yoy_3m,surge,unreturned_streak,label. direction: 12개월 합 변화율이 settings th_vol_12m(기본 ±10%) 이상이거나 yoy_3m 변화가 th_yoy_3m(기본 ±20%p) 이상이면 늘어남·줄어듦, 아니면 변화 작음. 그 밖에 새로 등록·새로 생김·사라짐·미반환 지속(연속 2회 이상)·비교 불가. surge: yoy_3m이 +50% 이상을 새로 넘으면 새 급등. 그다음 run_log 한 줄.
7. 실패면 snapshot을 만들지 않고 run_log에 실패 단계와 도구가 준 사유를 쓴다.

라벨: 응답 값·합·비율 [실제 데이터] / 미반환·결측·기저 부족 [데이터 공백].
결과 요약(3~5줄): 기준월 · 늘어남/줄어듦 수 · 변화 큰 키워드 3개 · 미반환 지속 · 쓴 크레딧·올린 파일.
<!-- 틀 끝 -->

## 채운 예 — 봄나물 검색량 (폴더 ID는 예시)

등록 이름 봄나물 검색량 · 한국(kr) · 키워드 9개 · 최초 기준월 2026-11 · 폴더 `https://drive.google.com/drive/folders/1AbCdEfGhIjKlMnOpQrStUvWxYz012345` →
`{{최초 키워드}}` = "냉이, 달래, 봄동, 참두릅, 취나물 외 4개", 전체 호출 1회·2크레딧, 합계 약 4크레딧, 주 1회(월 4회 확인)면 월 약 10크레딧.
`tests/selftest_schedule.py`가 이 값으로 틀을 채워 자리 누락·필수 규칙·글자 수를 검사한다.
