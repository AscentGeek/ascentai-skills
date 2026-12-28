# 후속 추적 예약 지시문 틀

후속 추적 «예약 등록»에서 쓴다: 예약 작업이 실행하는 지시문이다. `<!-- 틀 시작 -->` 과 `<!-- 틀 끝 -->` 사이를 복사해 `{{…}}` 자리를 모두 채운다.

왜 이렇게 긴가: ChatGPT 웹 예약은 클라우드에서 돌아 Mac에만 설치한 스킬을 쓰지 못한다(lm-search-volume-tracker 2026-12-24 시험에서
짧은 지시문 실패, 절차를 모두 담은 지시문은 12-27 재시험 통과). 그래서 **이 지시문만 따라 해도 스킬이 있을 때와 같은 결과가
나오게** 쓴다. Claude 예약에도 같은 지시문을 쓴다 — 어느 예약 환경도 스킬이 있다고 보장하지 않는다(`platform-schedules.md`).
어느 플랫폼이든 ListeningMind·드라이브 커넥터 승인은 «항상 허용».

채우는 법 (`follow_up.py init` 이 저장한 campaign.json 에서 읽는다)
- `{{캠페인 이름}}` campaign.json `name` · `{{시장}}` 한국/일본/미국 · `{{gl}}` kr/jp/us
- `{{폴더 URL}}` `{{폴더 ID}}` 저장 폴더(드라이브 `ListeningMind 캠페인추적/<이름>/`) — 등록 때 올린 파일의 `parentId` 에서 읽는다
- `{{기준월}}` `base_month` · `{{기준월 근거}}` 입력 · 브랜드+사건 키워드 첫 등장(추정) · 사용자 확인 중 하나
- `{{키워드}}` `keywords` 를 "키워드(역할)"로 쉼표로 잇는다(역할은 영문 코드 그대로: brand · combo · product · brand_category · category · competitor). 4개까지; 넘으면 앞 3개 + "외 n개" — 목록의 정본은 campaign 파일이고 실행은 그 파일을 읽는다. 채운 뒤 2,400자를 넘으면 이 목록과 캠페인 이름부터 줄인다
- `{{대표 키워드}}` `probe_keyword` · `{{이슈 시드}}` `issue_seed`
- `{{마지막 기준월}}` `last_ref_month` · `{{채운 개월}}` `post_months_filled` · `{{지난 결론}}` 대표 키워드의 lift·post_yoy (예: "lift +175.1%, 전년 대비 +180.7%")
- 로컬 폴더(B) 예약이면 «저장 위치» 줄을 그 폴더 경로로 바꾸고 create_file 괄호를 지운다. 파일 규칙은 그대로 둔다. 로컬 예약은 어느 플랫폼이든
  그 시간에 컴퓨터가 깨어 있고 앱이 켜져 있어야 돈다 — 등록할 때 알린다.

길이: 채운 뒤 **2,400자 이하**(공백 포함, 영문판 3,600자). 예약 지시문의 실제 길이 한도는 확인하지 못했다 `[가정]` — 등록에서 잘리거나 거절되면
«결과 요약» 줄부터 줄이고, 파일 규칙·기준월 확인·계산 규칙·종료 규칙은 줄이지 않는다. `tests/selftest_schedule.py` 가 자리·규칙·길이를 검사한다.

<!-- 틀 시작 -->
[{{캠페인 이름}}] ListeningMind 캠페인 후속 추적 — 이 지시문만으로 실행(스킬 없어도 됨).

목표: {{시장}}(gl={{gl}}, 바꾸지 않음) 캠페인 전후 검색량 표를 새 달마다 다시 계산하고 후 구간 3개월이 차면 끝낸다.
저장 위치(이곳 한 곳만): 드라이브 폴더 {{폴더 URL}} (ID {{폴더 ID}}).
캠페인: 기준월 B={{기준월}}({{기준월 근거}}). 키워드(역할): {{키워드}}. 대표 키워드 {{대표 키워드}}.
등록 때: 기준월 {{마지막 기준월}}, 후 구간 {{채운 개월}}/3, {{지난 결론}}.
승인 비용: 기준월 확인 1회 약 2크레딧, 새 달이면 전체 조회·이슈 1쪽 약 4크레딧 더. 넘기 전에는 멈추고 사람에게 묻는다.

파일 규칙
- 새 파일만 쓴다(create_file, parentId={{폴더 ID}}, disableConversionToGoogleType true). 기존 파일 수정·삭제·이름변경 금지.
- 상태: campaign.json(처음), campaign_YYYY-MM.json(이후). 기준월이 가장 늦은 것이 현재 상태. 같은 이름이 있으면 _r2.
- before_after·changes·issues_YYYY-MM.csv. 실행마다 run_log_YYYYMMDD-HHMM.csv 새 파일(같은 분이면 _2), 열 run_at,name,step,result,prev_ref_month,ref_month,post_months,calls,credits,note

순서
1. 최신 campaign 파일과 run_log를 읽는다. status가 complete면 조회 없이 run_log에 already_complete만 쓰고 예약을 끄라고 알린다.
2. 기준월 확인: keyword_info(gl={{gl}}, data_type=ads_info)를 대표 키워드 1개로. total이 있는 마지막 달이 R.
3. R이 last_ref_month와 같으면 run_log에 no_new_month 한 줄만 쓰고 끝(전체 조회·알림 없음).
4. 새 달이면 campaign 파일의 키워드 전부를 한 번에 조회. 띄어쓰기를 빼고 맞춘다. 안 온 키워드는 0이 아니라 미반환. 모든 행이 가진 마지막 달이 last_ref_month와 같으면 run_log에 not_new_month만.
5. 계산: 전 구간 B-3~B-1, 후 구간 B~min(B+2,R). lift=후 평균÷전 평균−1. 전 3개월 합이 3,000 미만이면 lift를 비우고 low_base, 전 합 0이고 후가 있으면 new_entry. post_yoy=후 합÷1년 전 같은 달 합−1(같은 게이트). total 없는 달(nv_code=1)은 결측 — 0으로 더하지 않고 그 지표를 비운다. 계산 못 한 status는 na(미반환 포함). 카테고리가 있으면 excess=lift−카테고리 lift(%p).
6. 결론 변화: 키워드마다 이전→이번 lift(예: +175.1% → +124.7%). 20%p 이상 바뀌거나 부호가 바뀌면 "결론 변화"로 알린다.
7. 이슈(새 달만): trend_finder(keyword={{이슈 시드}}, gl={{gl}}, sort=date, order=asc, limit=100, period_days=오늘−(last_ref_month 다음 달 1일)+1) 1쪽. 브랜드(온전한 단어)와 광고·모델·출시 등 맥락어가 함께 있는 이슈만 "같은 시기 기록"으로 적는다. 원인이라 쓰지 않는다.
8. 새 파일: before_after_R.csv(열 keyword,role,base_month,ref_month,post_months,pre_avg,post_avg,lift,lift_status,post_yoy,yoy_status,excess_vs_category_pp,label), changes_R.csv, issues_R.csv, campaign_R.json(이전과 같은 키, 값만 갱신), run_log.
9. 3/3이면 status=complete, 최종 보고 후 "이 예약 작업을 꺼 주세요"라고 안내. 3/3 전에는 답의 표 머리에 "잠정 (n/3개월)"(CSV엔 안 씀).
10. 실패하면 campaign 파일을 만들지 않고 run_log에 실패 단계와 도구의 이유를 남긴다. 다음 실행은 기준월 확인부터 다시 한다.

라벨: 응답 값·계산값 [실제 데이터] / 미반환·결측·low_base [데이터 공백] / 이슈 [추정].
결과 요약(3~5줄): 기준월·n/3 · 대표 키워드 lift·post_yoy와 변화 · 이슈 수 · 크레딧·올린 파일.
<!-- 틀 끝 -->

## 채운 예시 — 별빛라면 (가상 캠페인, 폴더 ID는 예시)

이름 "별빛라면 9월 광고" · 한국(kr) · 기준월 2026-09(입력) · 첫 답 기준월 2026-09, 후 구간 1/3, lift +200.6% →
`{{키워드}}` = "별빛라면(brand), 별빛라면 광고(combo), 별빛라면 라면(brand_category), 라면(category)".
`tests/selftest_schedule.py` 가 이 값으로 틀을 채워 남은 자리·필수 규칙·길이를 검사한다.
