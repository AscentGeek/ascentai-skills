# Output columns and codes — lm-campaign-before-after

Every value the scripts write is an **English code**. Keep the codes in files; in the reply, use the reading in the user's
language (Korean and Japanese readings below). Arithmetic of each number: `references/metrics.json`.

## before_after.csv (schema `cba-table/v1`, one row per keyword)

| Column | Meaning |
|---|---|
| `keyword` · `requested_as` | response keyword · the request(s) it answers |
| `role` | `brand` · `combo` (brand + event) · `product` (brand + product) · `brand_category` · `category` · `competitor` · `keyword` · `extra_return` |
| `match_status` | `returned` · `spelling_match` (same keyword with other spacing) · `retry_match` (found by the retry under another spelling) · `extra_return` (not requested) · `unreturned` |
| `retry_query` | the spelling that found it (`retry_match`) · the spellings tried (`unreturned` after the retry) |
| `gl` · `ref_month` · `queried_at` | market · last month every row has · query date |
| `base_month` · `base_basis` | B (the event month) · `input` (given) · `web_found` (found on a web page) · `user_confirmed` · `combo_entry` · `spike` (estimated from the data — only when nobody can answer; spike check: the spike month) · `recent_rise` (spike check) |
| `base_estimated` | `yes` = B was estimated from the data (title «estimated month») |
| `event_month_value` · `event_in_post` | B's own value when it is reported on its own · `yes` when the event started on the 1st (B is in post) else `no` |
| `pre_from`–`pre_to` · `post_from`–`post_to` | B-3…B-1 · P…P+2 with P = B (started on the 1st, or a spike check) else B+1 (never past `ref_month`) |
| `pre_sum` · `pre_months` · `pre_missing` · `pre_avg` | pre window sum, months with a value, missing months, average |
| `post_sum` · `post_months` · `post_missing` · `post_avg` | same for the post window |
| `lift` · `lift_status` | post avg ÷ pre avg − 1 · status code below |
| `post_yoy` · `yoy_status` | post sum ÷ same months a year earlier − 1 · status code below |
| `excess_vs_category_pp` · `excess_yoy_vs_category_pp` | keyword − category, in percentage points (lift · post_yoy) |
| `prev_year_lift` · `prev2_year_lift` | the same windows 12 and 24 months earlier — the keyword's own season. The past post window has as many months as this year's (provisional 1/3 → one month) |
| `past_windows` | the past windows compared, `pre>post;…` (e.g. `2025-07~2025-09>2025-11~2025-11`) — also named in the report header |
| `lift_vs_past_pp` | (lift − mean of the past lifts that are ok) × 100 — the change beyond the usual season, in percentage points |
| `seasonal_flag` | `category_peak_in_pre` · `category_shift` · `own_last_year_shift` · `own_two_years_shift` · `own_past_years_shift` (`;`-joined) · empty = none |
| `judge_basis` | which number to lead with: `lift` · `lift_vs_past_years` (a seasonal flag is set) · `post_yoy` (a flag, no past-years value) · `absolute` (gated — show averages) |
| `post_status` | `complete` · `provisional_1of3` · `provisional_2of3` · `not_started` |
| `first_seen` · `entry_month` | first non-zero month after zeros or gaps · first month ≥ 1,000 (else `first_seen`) |
| `lift_gg` · `lift_status_gg` · `post_yoy_gg` · `lift_nv` · `lift_status_nv` · `post_yoy_nv` | Google / Naver (Korea only) |
| `engine_note` | `lift_gg_swing` · `post_yoy_gg_swing` · `lift_nv_swing` · `post_yoy_nv_swing` (`;`-joined): one engine's swing pulled the total — Google and Naver differ by ≥ 30%p and the total sits ≥ 15%p off the steadier engine (Korea). Say it next to the number |
| `dup_of` | same 48-month series as this keyword — counted once |
| `missing_reason` | `YYYY-MM:no_total` (a month without `total`) · `unreturned` |
| `label` · `table_schema` | `actual_data` · `data_gap` · `cba-table/v1` |

## Other files

| File | Columns |
|---|---|
| `table.xlsx` | 1 Summary (요약) · 2 Before/after (= report.csv) · 3 Monthly trend + line chart · 4 Monthly data · Spike months · One-month check · Candidate months · Keyword matching · Info — sheet names and headers in `--lang`, values in words, no internal codes |
| `report.csv` | the customer table in the user's language (`--lang`): keyword · role · pre avg · event month · post avg · change · vs same months last year · vs same windows in past years · vs category · note — whole numbers, `+12.3%`, `+4.0%p`, no codes |
| `monthly.csv` | keyword · role · month · total · gg · nv · missing_reason · `window` (`pre` · `event` · `post` · `pre_ly` · `post_ly`) · `campaign` (`in_campaign`) · `event_mark` (`event_start_DD` · the labels of `--extra-event`) · base_month · ref_month · label |
| `spikes.csv` | keyword · role · ref_month · spike_month · value · median_prev12 · ratio · next_value · next_ratio · `pattern` (`one_month_spike` · `sustained`) · `recent_12m` (`yes` · `no`) · label |
| `month_check.csv` | keyword · role · ref_month · month · value · vs_prev3 · prev3_avg · vs_last_year · last_year_value · value/vs_prev3/vs_last_year for `_gg` · `_nv` · label |
| `candidates.csv` | keyword · role · candidate_month · `basis` (`combo_entry` · `spike`) · first_seen · value · strength |
| `matching.csv` | requested · role · response_keyword · match_status · retry_query · dup_of |
| `issues.csv` | issue_keyword · recorded_at · issue_score · `relevance` · `matched_on` (`keyword` · `key_phrase` · `summary` · `substring`) · context_word · `timing` (`in_window` · `outside_window`) · base_month · category · summary · source_links · label (`estimate`) |
| `summary.json` | header · ref_month · queried_at · lag_months · base_month · base_day · base_basis · base_estimated · base_source · event_in_post · post_from · post_to · post_status · `decision` · event_marks · marks_in_post · match_counts · retry · candidates · cost_detail · `reply` (first_line · table_title · table_header_mark · event_line · estimated_line · multi_event_line · not_judgeable_line · confirm_line, in the user's language) |

## Code readings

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
