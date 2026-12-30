# 출력 열과 코드값 — lm-campaign-before-after

스크립트가 쓰는 값은 모두 **영문 코드값**이다. 파일에는 코드 그대로 두고, 답에서는 사용자 언어의 읽기(아래 한국어·일본어)를 쓴다.
숫자마다의 계산식: `references/metrics.json`.

## before_after.csv (규격 `cba-table/v1`, 키워드당 한 행)

| 열 | 뜻 |
|---|---|
| `keyword` · `requested_as` | 응답 키워드 · 그에 대응하는 요청 |
| `role` | `brand` · `combo` (brand + event) · `product` (brand + product) · `brand_category` · `category` · `competitor` · `keyword` · `extra_return` |
| `match_status` | `returned` · `spelling_match`(띄어쓰기만 다른 같은 키워드) · `retry_match`(재조회에서 다른 표기로 찾음) · `extra_return`(요청 안 함) · `unreturned` |
| `retry_query` | 찾은 표기(`retry_match`) · 시도한 표기(재조회 뒤에도 `unreturned`) |
| `gl` · `ref_month` · `queried_at` | 시장 · 데이터 기준월(모든 행에 있는 마지막 달) · 조회일 |
| `base_month` · `base_basis` | 사건 시작월 B · `input`(입력) · `web_found`(웹 페이지에서 찾음) · `user_confirmed`(사용자 확인) · `combo_entry` · `spike`(데이터로 추정 — 답할 사람이 없을 때만 · 급변 점검에선 급변 달) · `recent_rise`(급변 점검) |
| `base_estimated` | `yes` = 데이터로 추정한 달(표 제목에 «추정 월») |
| `event_month_value` · `event_in_post` | 사건 시작월을 따로 둘 때 그 달 값 · 1일 시작이면 `yes`(B가 후 구간) 아니면 `no` |
| `pre_from`–`pre_to` · `post_from`–`post_to` | B-3…B-1 · P…P+2, P = B(1일 시작 또는 급변 점검) 아니면 B+1 (`ref_month` 를 넘지 않음) |
| `pre_sum` · `pre_months` · `pre_missing` · `pre_avg` | 전 구간 합, 값 있는 달 수, 결측 달 수, 평균 |
| `post_sum` · `post_months` · `post_missing` · `post_avg` | 후 구간의 같은 값 |
| `lift` · `lift_status` | 후 평균 ÷ 전 평균 − 1 · 상태 코드(아래) |
| `post_yoy` · `yoy_status` | 후 구간 합 ÷ 1년 전 같은 달 합 − 1 · 상태 코드(아래) |
| `excess_vs_category_pp` · `excess_yoy_vs_category_pp` | 키워드 − 카테고리, %p (lift · post_yoy) |
| `prev_year_lift` · `prev2_year_lift` | 같은 구간을 12·24개월 앞으로 옮긴 lift — 키워드 자신의 계절성. 예년 후 구간은 올해 후 구간과 같은 개월 수(잠정 1/3이면 1개월) |
| `past_windows` | 비교한 예년 구간 `전>후;…` (예: `2025-07~2025-09>2025-11~2025-11`) — 고객 표 열 머리에도 적는다 |
| `lift_vs_past_pp` | (lift − 계산된 예년 lift 평균) × 100 — 평소 계절을 넘은 변화, %p |
| `seasonal_flag` | `category_peak_in_pre` · `category_shift` · `own_last_year_shift` · `own_two_years_shift` · `own_past_years_shift` (`;` 로 이음) · 빈칸 = 없음 |
| `judge_basis` | 앞에 둘 숫자: `lift` · `lift_vs_past_years`(계절 플래그 있음) · `post_yoy`(플래그는 있는데 예년 값 없음) · `absolute`(게이트 — 평균을 보임) |
| `post_status` | `complete` · `provisional_1of3` · `provisional_2of3` · `not_started` |
| `first_seen` · `entry_month` | 0·결측 뒤 처음 0보다 커진 달 · 처음 1,000 이상인 달(없으면 `first_seen`) |
| `lift_gg` · `lift_status_gg` · `post_yoy_gg` · `lift_nv` · `lift_status_nv` · `post_yoy_nv` | 구글 / 네이버 (한국만) |
| `engine_note` | `lift_gg_swing` · `post_yoy_gg_swing` · `lift_nv_swing` · `post_yoy_nv_swing` (`;` 로 이음): 한 엔진의 급변이 합계를 끌었다 — 구글과 네이버가 30%p 이상 다르고 합계가 덜 움직인 엔진에서 15%p 이상 떨어져 있음(한국). 그 숫자 옆에 밝힌다 |
| `dup_of` | 48개월 시계열이 같은 키워드 — 한 번만 센다 |
| `missing_reason` | `YYYY-MM:no_total`(`total` 없는 달) · `unreturned` |
| `label` · `table_schema` | `actual_data` · `data_gap` · `cba-table/v1` |

## 다른 파일

| 파일 | 열 |
|---|---|
| `table.xlsx` | 1 요약 · 2 전후 표(= report.csv) · 3 월별 추이 + 꺾은선 차트 · 4 월별 원자료 · 급변 달 · 한 달 점검 · 후보 달 · 키워드 매칭 · 정보 — 시트 이름·머리글은 `--lang`, 값은 말로, 내부 코드 없음 |
| `report.csv` | 사용자 언어(`--lang`)의 고객용 표: 키워드 · 역할 · 전 평균 · 사건 시작월 · 후 평균 · 전후 변화 · 작년 같은 달 대비 · 예년 같은 구간 대비 · 카테고리 대비 · 비고 — 정수, `+12.3%`, `+4.0%p`, 코드 없음 |
| `monthly.csv` | keyword · role · month · total · gg · nv · missing_reason · `window` (`pre` · `event` · `post` · `pre_ly` · `post_ly`) · `campaign` (`in_campaign`) · `event_mark` (`event_start_DD` · `--extra-event` 라벨) · base_month · ref_month · label |
| `spikes.csv` | keyword · role · ref_month · spike_month · value · median_prev12 · ratio · next_value · next_ratio · `pattern` (`one_month_spike` · `sustained`) · `recent_12m` (`yes` · `no`) · label |
| `month_check.csv` | keyword · role · ref_month · month · value · vs_prev3 · prev3_avg · vs_last_year · last_year_value · value/vs_prev3/vs_last_year for `_gg` · `_nv` · label |
| `candidates.csv` | keyword · role · candidate_month · `basis` (`combo_entry` · `spike`) · first_seen · value · strength |
| `matching.csv` | requested · role · response_keyword · match_status · retry_query · dup_of |
| `issues.csv` | issue_keyword · recorded_at · issue_score · `relevance` · `matched_on` (`keyword` · `key_phrase` · `summary` · `substring`) · context_word · `timing` (`in_window` · `outside_window`) · base_month · category · summary · source_links · label (`estimate`) |
| `summary.json` | header · ref_month · queried_at · lag_months · base_month · base_day · base_basis · base_estimated · base_source · event_in_post · post_from · post_to · post_status · `decision` · event_marks · marks_in_post · match_counts · retry · candidates · cost_detail · `reply`(first_line · table_title · table_header_mark · event_line · estimated_line · multi_event_line · not_judgeable_line · confirm_line — 사용자 언어) |

## 코드 읽기

| Code | 한국어 | 日本語 |
|---|---|---|
| `ok` | 계산됨 | 算出 |
| `low_base` | 기저 부족 (전 3개월 합 3,000 미만 — 비율 대신 월평균) | 基数不足（比率ではなく月平均） |
| `new_entry` | 새로 등장 (전 구간 0) | 新規出現 |
| `na` | 계산 불가 (결측 달·미반환) | 算出不可 |
| `category_peak_in_pre` | 전 구간에 카테고리 정점 | 前期間にカテゴリのピーク |
| `category_shift` | 카테고리 자체가 ±30% 넘게 움직임 | カテゴリ自体が±30%超変動 |
| `own_last_year_shift` · `own_two_years_shift` | 1년·2년 전 같은 구간에도 ±30% 넘게 움직임 (계절) | 1年・2年前の同じ区間も±30%超変動（季節） |
| `own_past_years_shift` | 예년 같은 구간이 평균 ±10% 이상 움직임 — 예년 같은 구간 대비로 판단 | 例年の同じ区間が平均±10%以上変動 — 例年との差で判断 |
| `lift_vs_past_years` | 예년 같은 구간 대비를 앞세움 | 例年の同じ区間との差を先に示す |
| `complete` · `provisional_2of3` · `not_started` | 후 구간 완성 · 잠정 (2/3개월) · 아직 후 달 없음 | 確定 · 暫定（2/3か月）· 後の月なし |
| `input` · `web_found` · `user_confirmed` · `combo_entry` · `spike` · `recent_rise` | 입력한 날짜 · 웹에서 찾은 날짜 · 사용자 확인 · 조합어 첫 등장으로 추정 · 급변 달(추정) · 최근 가장 많이 오른 달 | 入力 · Webで確認した日付 · ユーザー確認 · 組合せ語の初出から推定 · 急変月（推定）· 直近で最も伸びた月 |
| `returned` · `spelling_match` · `retry_match` · `extra_return` · `unreturned` | 반환 · 표기 일치 · 다른 표기로 찾음 · 추가 반환 · 미반환 | 返却 · 表記一致 · 別表記で取得 · 追加返却 · 未返却 |
| `one_month_spike` · `sustained` | 한 달 급등 후 복귀 · 이어짐 | 単月の急増 · 継続 |
| `brand_related` | 브랜드 관련 (같은 시기 이슈, 원인 아님) | ブランド関連（同時期の話題、原因ではない） |
| `mention_only` | 이름만 나옴 (동명이인·스치는 언급) | 名前のみ（同名・言及のみ） |
| `partial_match` | 다른 단어의 일부로만 걸림 | 別の語の一部として一致 |
| `unrelated` | 무관 | 無関係 |
| `in_window` · `outside_window` | 사건 시작월 ±1개월 안 · 밖 | 基準月±1か月内 · 外 |
| `pre` · `event` · `post` (monthly `window`) | 전 구간 · 사건 시작월(따로) · 후 구간 | 前の区間 · 開始月（別扱い）· 後の区間 |
| `proceed` · `ask_user` · `need_date` · `not_judgeable` · `spike_check` · `empty_data` | 진행 · 한 번 묻기 · 날짜 필요 · 아직 판단 불가 · 급변 점검 · 빈 결과(멈춤) | 続行 · 一度だけ確認 · 日付が必要 · まだ判断不可 · 急変チェック · 結果なし（停止） |
| `actual_data` · `estimate` · `data_gap` | [실제 데이터] · [추정] · [데이터 공백] | [実データ] · [推定] · [データ欠落] |
| `post_yoy_gg_swing` · `lift_gg_swing` (`nv` 도 같음) | 구글(네이버) 급변이 합계를 끌었다 — 다른 엔진 숫자를 함께 적음 | Google（Naver）の急変が合計を引っぱった — もう一方のエンジンの数字も併記 |
