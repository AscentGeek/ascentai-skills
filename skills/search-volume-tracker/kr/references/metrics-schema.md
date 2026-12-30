# `metrics.json` 지표 정의서 스키마

리포트의 숫자마다 **API 응답 값을 그대로 옮겼는지, 어떻게 가공했는지**를 공개하는 한 장이다.
스킬 폴더 `references/metrics.json` 에 두고, 렌더러 `render_report.py` 가 리포트 부록에 «지표와 계산식»으로 보인다.
검사 · 문서용 표는 `scripts/metrics_check.py` 다.

```json
{
  "schema": "lm-metrics/v1",
  "skill": "스킬 이름",
  "metrics": [
    {"id": "vol_month", "name": "월 검색량", "kind": "원값",
     "source": "keyword_info/monthly_volume → monthly_volume[].volume",
     "formula": "응답 값 그대로 (한국은 구글 · 네이버 합)", "unit": "건", "facts": ["K#_VOL"]},
    {"id": "sum3", "name": "최근 석 달 합", "kind": "집계",
     "source": "keyword_info/monthly_volume → monthly_volume[].volume",
     "formula": "기준월로 끝나는 석 달의 월 검색량 합", "unit": "건", "facts": ["G#_NOW"]},
    {"id": "yoy3", "name": "석 달 합 전년 대비", "kind": "파생", "inputs": ["sum3"],
     "formula": "(올해 석 달 합 − 전년 같은 석 달 합) ÷ 전년 같은 석 달 합 × 100", "unit": "%", "facts": ["G#_YOY"]},
    {"id": "rise", "name": "오름 판정", "kind": "판정", "inputs": ["yoy3", "th_fast"],
     "formula": "세 달 모두 전년 초과이고 석 달 합 전년 대비 ≥ 빠른 증가 기준", "unit": "개", "facts": ["N_UP"]},
    {"id": "th_fast", "name": "빠른 증가 기준", "kind": "기준값",
     "formula": "스킬이 정한 고정 값", "unit": "%", "threshold": 30, "facts": ["TH_FAST"]}
  ]
}
```

## 칸

| 칸 | 필수 | 뜻 |
|---|---|---|
| `id` | ✓ | 지표 이름표 · 영문 소문자와 밑줄 · 정의서 안에서 하나 |
| `name` | ✓ | 리포트 · 문서에 보이는 지표 이름(업무 말) |
| `kind` | ✓ | 아래 다섯 구분 중 하나 |
| `source` | 원값 · 집계 | 커넥터와 응답 필드 — `커넥터 → 필드` |
| `inputs` | 파생 · 판정 | 이 지표를 계산하는 데 쓰는 지표 `id` 목록 |
| `formula` | ✓ | 산술식 — 입력을 이름으로 쓴다(`A ÷ B × 100`). 원값은 «응답 값 그대로»와 단서 |
| `unit` | ✓ | 건 · % · %p · 개 · 배 · 개월 · 크레딧 등 |
| `threshold` | 선택 | 판정 · 기준값의 기준 숫자나 조건 |
| `note` | 선택 | 한계 · 단서 한 줄 |
| `facts` | ✓ | 이 지표인 리포트 사실 ID 의 모양 — `#` 는 숫자 하나 이상, `*` 는 아무 글자. 다른 지표의 입력으로만 쓰이고 리포트에 직접 나오지 않는 지표는 빈 목록 |

## 구분

| 구분 | 뜻 | 예 |
|---|---|---|
| 원값 | API 응답 값을 그대로 옮긴다 | 월 검색량 · 연관 검색어의 검색량 |
| 집계 | 원값을 더하거나 센다 | 석 달 합 · 묶음 합 · 경로 수 · 호출 크레딧 합 |
| 파생 | 집계 값으로 비율 · 증감 · 비중 · 예측을 계산한다 | 전년 대비 · 검색 비중 · 비중 차이(%p) · 예측 범위 |
| 판정 | 기준값과 견줘 갈래를 정한다(그 갈래에 든 개수 · 순위 포함) | 오름 · 내림 · 새로 생긴 말 · 이탈 경로 |
| 기준값 | 판정에 쓰는 고정 값 · 설정 값 | 빠른 증가 기준 · 기저 미달 기준 |

## 규칙

- 리포트의 사실 하나는 지표 하나에만 맞아야 한다. 맞는 지표가 없거나 둘 이상이면 렌더러가 멈춘다.
- 4-Label(`[실제 데이터]` · `[추정]` …)은 근거의 확실성이고, 구분은 가공 단계다. 둘을 같이 보인다.
- 산술식은 스킬 스크립트의 실제 계산과 같아야 한다. 스크립트를 고치면 정의서를 같이 고친다.
- 구분과 산술식은 스킬이 정한다. 회사 설정(맥락 파일 · 분류 사전 · 양식)으로 바꾸지 않는다.

---

## 이 스킬의 출력 열 (lm-search-volume-tracker 1.0.0 · 표 규격 `svt-table/v2`)

위는 정의서 형식이다. 아래는 이 스킬이 내는 파일의 열 설명이다. 산술식의 정본은 `metrics.json`, 계산은 `scripts/build_table.py`.
공통 규칙: 기준월(`ref_month`)은 모든 행이 가진 마지막 달이다. **창에 결측 달(nv_code:1 등)이 하나라도 있으면 그 창의 합·평균·전년 대비는 빈칸**이고(부분합 금지) `missing_reason`에 달과 사유가 있다. 미반환은 0이 아니다.

### `monthly.csv` · xlsx «월별_엔진» — 세로형 상세 (앞 여섯 열 = 공통 열)

| 순서 | 열 | 공통 열 이름 | 뜻 |
|---|---|---|---|
| 1 | `keyword` | 키워드 | 응답 키워드(미반환이면 요청어) |
| 2 | `engine` | 엔진 | `total`(합계) · `gg`(구글) · `nv`(네이버, 한국만) |
| 3 | `ref_month` | 기준월 | 표 전체의 기준월 |
| 4 | `queried_at` | 조회일 | 조회한 날 |
| 5 | `value` | 값 | 그 달·그 엔진의 검색량. 결측·미반영·미반환이면 빈칸 |
| 6 | `missing_reason` | 결측 사유 | «네이버 미제공(nv_code:1)» · «값 없음» · «미반영 — 기준월 이후» · «미반환» |
| 7~10 | `month` · `gl` · `group` · `label` | — | 관측 달 · 시장 · 그룹 · 출처 라벨 |

### `table.xlsx` 시트 (1.1.1)

엑셀은 사람이 읽는 판이다 — 시트 이름·열 이름·상태/엔진 값이 한국어다. CSV는 기계용 영문 열 코드 그대로이고, «열 설명» 시트가
한국어 열 이름 ↔ CSV 코드 ↔ 뜻을 잇는다.

| 시트 | 내용 |
|---|---|
| 요약 | 첫 시트(1.1.2). 제목·기준월 줄 · 1. 질문에 대한 답(`--notes` 또는 자동 문장) · 2. 해석 3~5줄 — 4년 추이·피크/계절 반복·구글 대 네이버 비중과 증감(숫자는 스크립트 계산, 원인 없음) · 3. 핵심 숫자(순위·12개월 합·월평균·구글·네이버·네이버 비중·정점 월·계절 반복) · 4. 기간별 비교(12개월 vs 그 전 12개월 · 마지막 달 뺀 3개월 vs 전년 · 지정 기간) · 5. 연도별 12개월 합 4개년과 해마다 증감 · 6. 시사점 · 7. 데이터 기준 · 8. 결측 안내 · 9. 48개월 추이(상위 5개) + 꺾은선 차트, 빈 달은 끊긴 점 |
| 장표용 | = `deck.csv` + 출처 각주 |
| 월별 | 키워드 × 달 합계(미반영 달은 «미반영») |
| 연도별 | 기준월로 끝나는 12개월 창 4개 합 · 해마다 증감 · 4년 흐름(3년 연속 증가·3년 연속 감소·등락). 결측 달이 든 창은 빈칸 |
| 월별_48개월 | 키워드 × 48개월 합계. 결측 달 빈칸 |
| 광고 지표 | `--ads`일 때만. `ads_metrics`의 구글 광고 경쟁도·지수·CPC·상단 입찰가 범위. 없는 값은 빈칸 |
| 전체 지표 | = `table.csv`, 한국어 열 이름 · `status` 값은 정상·기저 부족·계산 불가 |
| 월별_엔진 | = `monthly.csv`, 한국어 열 이름 · 엔진은 합계·구글·네이버 |
| 매칭 · 그룹 · 동기간 | = `matching.csv` · `groups.csv` · `same_period.csv`, 한국어 열 이름 |
| 정보 | 기준월·건수·창·게이트·마지막 달을 뺀 이유·빈칸의 뜻 |
| 열 설명 | 시트 · 한국어 열 이름 · CSV 코드 · 뜻 |

### `table.csv` · xlsx «전체 지표» — 키워드당 한 행

앞 20열(규격): `keyword, group, requested_as, match_status, canonical, gl, ref_month, queried_at, vol_12m, vol_12m_gg, vol_12m_nv, avg_12m, sum_3m, avg_3m, yoy_3m, status, peak_month_12m, missing_reason, label, table_schema`.
정기 모드 snapshot과 예약 지시문 틀(`schedule-prompt-template.md`)이 같은 열·순서를 쓴다.

| 열 | 창(기준월 R) | 뜻 |
|---|---|---|
| `vol_12m` · `vol_12m_gg` · `vol_12m_nv` | R−11 ~ R | 12개월 합(합계·구글·네이버) |
| `avg_12m` · `avg_12m_gg` · `avg_12m_nv` | R−11 ~ R | 12개월 월 평균 = 합 ÷ 12 (소수 첫째 자리) **v0.2.0** |
| `valid_months_12m` · `vol_12m_missing_months` | R−11 ~ R | 값이 있는 달 수 · 결측 달 수 **v0.2.0** |
| `sum_6m` · `sum_6m_gg` · `sum_6m_nv` · `avg_6m` | R−5 ~ R | 6개월 합·엔진별 합·월 평균 **v0.2.0** |
| `sum_3m` · `avg_3m` · `sum_3m_gg` · `sum_3m_nv` | R−2 ~ R | 3개월 합·월 평균·엔진별 합 (`avg_3m`·엔진별 **v0.2.0**) |
| `sum_3m_prev_year` · `yoy_3m_incl_last` · `status_incl_last` | R−14 ~ R−12 대비 | 마지막 달 포함 전년 대비(참고) |
| `sum_3m_ex_last` · `avg_3m_ex_last` · `sum_3m_ex_last_prev_year` | R−3 ~ R−1 | 마지막 달 제외 3개월 합·평균·전년 같은 창 |
| `yoy_3m` · `status` | R−3 ~ R−1 대비 R−15 ~ R−13 | **전년 대비 기본 지표**(전년 합 < 3,000 → gate, 결측 → na) |
| `yoy_3m_gg` · `status_gg` · `yoy_3m_nv` · `status_nv` | 위와 같음 | 엔진별 전년 대비, 같은 게이트 **v0.2.0** |
| `yoy_6m` · `yoy_12m` | R−5·R−11 ~ R 대 전년 같은 달 | **`sum_6m`·`vol_12m`과 같은 창**의 6·12개월 전년 대비(게이트 비례). 1.0.0까지는 R−6·R−12 ~ R−1(AR-62) |
| `peak_month_12m` | R−11 ~ R | 12개월 정점 달 |
| `peak_month_48m` · `valid_months_48m` | R−47 ~ R | 48개월 정점 달(동률 모두) · 값이 있는 달 수 **v0.2.0** |
| `season_peak_by_year` · `season_peak_month` · `season_repeat` · `season_pattern` | 12개월 창 4개 | 해마다 정점 달 · 가장 자주 정점인 달(MM) · 반복 수/유효 창 · 매년 반복·대체로 반복·반복 없음·판단 불가 **v0.2.0** `[가정]` |
| `custom_from` · `custom_to` · `custom_months` · `custom_sum` · `custom_avg` · `custom_sum_gg` · `custom_sum_nv` · `custom_sum_prev_year` · `custom_yoy` · `custom_status` | `--from` ~ `--to` | 지정 기간 합·평균·엔진별 합·전년 같은 창·전년 대비. 기준월 이후 달이 끼면 합은 빈칸, `custom_status=미반영(…)` **v0.2.0** (지정할 때만 열이 생김) |
| `gl` · `table_schema` · `period_note` | — | 시장 · 표 규격 판(`svt-table/v2`) · 지표별 관측 기간 문장 **v0.2.0** |
| `match_status` · `requested_as` · `canonical` · `rep_keyword` · `dup_of` · `possible_match` · `similar_to` · `retry_query` | — | 요청 일치·표기 매칭·재조회 매칭·재조회 매칭(다른 표기)·추가 반환·미반환 · 붙은 요청어 · 공백 제거 키 · 같은 시계열 대표 · 후보 · STEP 3.5 재조회에서 찾은 표기(미반환 행은 시도한 표기) |
| `input_row` | — | 요청 목록의 몇 번째 줄(1부터) · 추가 반환은 빈칸 · 표가 이 순서로 놓인다 **1.1.0** |
| `last_month_flag` · `missing_months_total` · `missing_reason` · `api_volume_total` · `group_low` · `group_high` · `label` | — | 마지막 달 의심 · 48개월 중 결측 달 수 · 결측·미반환 사유 · 응답 12개월 합 · 그룹 하한·상한 · 출처 라벨 |
| `demo_*_pct` | 조회 시점 | 성·연령 비중(`all`·한국만) |

### `deck.csv` · xlsx «장표용» (장표용 표, 1.1.0)

`행, 키워드, 반환 여부, 조회 표기, [그룹], 12개월 합 (R−11~R), 월평균 (12개월), [구글 12개월 · 네이버 12개월], 3개월 합 (R−3~R−1),
전년 같은 3개월, 전년 대비 3개월 (… · 마지막 달 R 제외), 전년 대비 12개월 (… vs …), 정점 월 (12개월), [지정 기간 3열], 비고`
— 숫자는 `table.csv`와 같다(`vol_12m` · `avg_12m` · `vol_12m_gg/nv` · `sum_3m_ex_last` · `sum_3m_ex_last_prev_year` · `yoy_3m` · `yoy_12m` ·
`peak_month_12m` · `custom_*`). 사용자 목록 순서이고 **열 이름에 실제 달이 적혀 있다.** 증감은 글자(`+29.9%`, 비면 기저 부족·계산 불가).
xlsx 시트 맨 아래에 출처 줄 · `summary.json`의 `deck_columns`·`deck_note`.

### `long_YYYY-MM.csv` (정기 모드, 선택 `--long-csv`)

`name, gl, ref_month, queried_at, keyword, group, engine, month, value, missing_reason, label` — `monthly.csv` 행에 등록 이름을 붙인 것.
키워드 × 엔진 × 달 한 줄이라 데이터 창고에 그대로 적재한다. 결측 달은 빈칸 그대로다.

### `changes_YYYY-MM.csv` (정기 모드)

`keyword, requested, group, gl, prev_ref_month, ref_month, prev_vol_12m, vol_12m, delta_vol_12m, delta_pct_vol_12m, direction, change_basis, prev_yoy_3m, yoy_3m, delta_yoy_3m, surge, unreturned_streak, thresholds, label`
— `direction`은 임계값(기본 12개월 합 ±10% · 3개월 전년 대비 ±20%p) 이상만 늘어남·줄어듦, 아래는 «변화 작음». `change_basis`는 걸린 기준, `surge`는 «새 급등»·«급등 지속», `unreturned_streak`는 연속 미반환 횟수(2 이상 = «미반환 지속»). **v0.2.0**

### `verdicts.csv` (검증 모드)

`id, text, keyword, matched_keyword, metric, metric_name, gl, engine, unit, claim_period, period, claimed, observed, diff, verdict, reason, latest_value, ref_month, queried_at, label`
— `claim_period`는 주장 기간, `period`는 표 지표 창. 둘이 다르면 «확인 불가»이고 `latest_value`에 지금 값. 검색량 0 주장의 `diff`는 절대 차이(건). **v0.2.0**
