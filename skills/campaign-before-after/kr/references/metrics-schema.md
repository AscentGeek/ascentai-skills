# 출력 열과 코드값 — lm-campaign-before-after

스크립트가 쓰는 값은 모두 **영문 코드값**이다. 파일에는 코드 그대로 두고, 답에서는 사용자 언어의 읽기(아래 한국어·일본어)를 쓴다.
숫자마다의 계산식: `references/metrics.json`.

## before_after.csv (규격 `cba-table/v1`, 키워드당 한 행)

| 열 | 뜻 |
|---|---|
| `keyword` · `requested_as` | 응답 키워드 · 그에 대응하는 요청 |
| `role` | `brand` · `combo` (brand + event) · `product` (brand + product) · `brand_category` · `category` · `competitor` · `keyword` · `extra_return` |
| `match_status` | `returned` · `spelling_match`(띄어쓰기만 다른 같은 키워드) · `extra_return`(요청 안 함) · `unreturned` |
| `gl` · `ref_month` · `queried_at` | 시장 · 데이터 기준월(모든 행에 있는 마지막 달) · 조회일 |
| `base_month` · `base_basis` | 사건 시작월 B · `input`(입력) · `combo_entry`(조합어 첫 등장으로 추정) · `user_confirmed`(사용자 확인) · `spike` · `recent_rise`(급변 점검) |
| `pre_from`–`pre_to` · `post_from`–`post_to` | B-3…B-1 · B…B+2 (`ref_month` 를 넘지 않음) |
| `pre_sum` · `pre_months` · `pre_missing` · `pre_avg` | 전 구간 합, 값 있는 달 수, 결측 달 수, 평균 |
| `post_sum` · `post_months` · `post_missing` · `post_avg` | 후 구간의 같은 값 |
| `lift` · `lift_status` | 후 평균 ÷ 전 평균 − 1 · 상태 코드(아래) |
| `post_yoy` · `yoy_status` | 후 구간 합 ÷ 1년 전 같은 달 합 − 1 · 상태 코드(아래) |
| `excess_vs_category_pp` · `excess_yoy_vs_category_pp` | 키워드 − 카테고리, %p (lift · post_yoy) |
| `prev_year_lift` | 1년 전(B-12) 같은 lift — 키워드 자신의 계절성 |
| `seasonal_flag` | `category_peak_in_pre` · `category_shift` · `own_last_year_shift` (`;` 로 이음) · 빈칸 = 없음 |
| `judge_basis` | 앞에 둘 숫자: `lift` · `post_yoy`(계절 플래그 있음) · `absolute`(게이트 — 평균을 보임) |
| `post_status` | `complete` · `provisional_1of3` · `provisional_2of3` |
| `first_seen` · `entry_month` | 0·결측 뒤 처음 0보다 커진 달 · 처음 1,000 이상인 달(없으면 `first_seen`) |
| `lift_gg` · `lift_status_gg` · `post_yoy_gg` · `lift_nv` · `lift_status_nv` · `post_yoy_nv` | 구글 / 네이버 (한국만) |
| `dup_of` | 48개월 시계열이 같은 키워드 — 한 번만 센다 |
| `missing_reason` | `YYYY-MM:no_total`(`total` 없는 달) · `unreturned` |
| `label` · `table_schema` | `actual_data` · `data_gap` · `cba-table/v1` |

## 다른 파일

| 파일 | 열 |
|---|---|
| `monthly.csv` | keyword · role · month · total · gg · nv · missing_reason · `window` (`pre` · `post` · `pre_ly` · `post_ly`) · `campaign` (`in_campaign`) · base_month · ref_month · label |
| `spikes.csv` | keyword · role · ref_month · spike_month · value · median_prev12 · ratio · next_value · next_ratio · `pattern` (`one_month_spike` · `sustained`) · `recent_12m` (`yes` · `no`) · label |
| `month_check.csv` | keyword · role · ref_month · month · value · vs_prev3 · prev3_avg · vs_last_year · last_year_value · value/vs_prev3/vs_last_year for `_gg` · `_nv` · label |
| `candidates.csv` | keyword · role · candidate_month · `basis` (`combo_entry` · `spike`) · first_seen · value · strength |
| `matching.csv` | requested · role · response_keyword · match_status · dup_of |
| `issues.csv` | issue_keyword · recorded_at · issue_score · `relevance` · `matched_on` (`keyword` · `key_phrase` · `summary` · `substring`) · context_word · `timing` (`in_window` · `outside_window`) · base_month · category · summary · source_links · label (`estimate`) |
| `summary.json` | header · ref_month · queried_at · lag_months · base_month · base_basis · base_straddle · post_status · `decision` · match_counts · candidates · cost_detail |

## 후속 추적 파일

`campaign.json` → `campaign_YYYY-MM.json`(규격 `cba-campaign/v1`: name · gl · base_month · base_basis · keywords · categories · probe_keyword · issue_seed · post_window 3 · last_ref_month · post_months_filled · status · issues_through · conclusion{키워드: role · lift · lift_status · post_yoy · yoy_status · pre_avg · post_avg · post_months · excess_vs_category_pp · seasonal_flag · judge_basis}) · `changes_YYYY-MM.csv`(keyword · role · prev_ref_month · ref_month · prev_post_months · post_months · prev_lift · lift · delta_lift_pp · prev_post_yoy · post_yoy · delta_post_yoy_pp · change · label) · `run_log_YYYYMMDD-HHMM.csv`(run_at · name · step · result · prev_ref_month · ref_month · post_months · calls · credits · note).

## 코드 읽기

| Code | 한국어 | 日本語 |
|---|---|---|
| `ok` | 계산됨 | 算出 |
| `low_base` | 기저 부족 (전 3개월 합 3,000 미만 — 비율 대신 월평균) | 基数不足（比率ではなく月平均） |
| `new_entry` | 새로 등장 (전 구간 0) | 新規出現 |
| `na` | 계산 불가 (결측 달·미반환) | 算出不可 |
| `category_peak_in_pre` | 전 구간에 카테고리 정점 | 前期間にカテゴリのピーク |
| `category_shift` | 카테고리 자체가 ±30% 넘게 움직임 | カテゴリ自体が±30%超変動 |
| `own_last_year_shift` | 작년 같은 시기에도 ±30% 넘게 움직임 (계절) | 前年同時期も±30%超変動（季節） |
| `complete` · `provisional_2of3` | 후 구간 완성 · 잠정 (2/3개월) | 確定 · 暫定（2/3か月） |
| `input` · `combo_entry` · `user_confirmed` · `spike` · `recent_rise` | 입력한 날짜 · 조합어 첫 등장으로 추정 · 사용자 확인 · 최근 급변 달 · 최근 가장 많이 오른 달 | 入力 · 組合せ語の初出から推定 · ユーザー確認 · 直近の急変月 · 直近で最も伸びた月 |
| `returned` · `spelling_match` · `extra_return` · `unreturned` | 반환 · 표기 일치 · 추가 반환 · 미반환 | 返却 · 表記一致 · 追加返却 · 未返却 |
| `one_month_spike` · `sustained` | 한 달 급등 후 복귀 · 이어짐 | 単月の急増 · 継続 |
| `brand_related` | 브랜드 관련 (같은 시기 이슈, 원인 아님) | ブランド関連（同時期の話題、原因ではない） |
| `mention_only` | 이름만 나옴 (동명이인·스치는 언급) | 名前のみ（同名・言及のみ） |
| `partial_match` | 다른 단어의 일부로만 걸림 | 別の語の一部として一致 |
| `unrelated` | 무관 | 無関係 |
| `in_window` · `outside_window` | 사건 시작월 ±1개월 안 · 밖 | 基準月±1か月内 · 外 |
| `proceed` · `ask_user` · `spike_check` · `empty_data` | 진행 · 한 번 묻기 · 급변 점검 · 빈 결과(멈춤) | 続行 · 一度だけ確認 · 急変チェック · 結果なし（停止） |
| `actual_data` · `estimate` · `data_gap` | [실제 데이터] · [추정] · [데이터 공백] | [実データ] · [推定] · [データ欠落] |
| `tracking` · `complete` (campaign.json `status`) | 추적 중 · 완료(후 구간 3/3, 예약을 끌 때) | 追跡中 · 完了（3/3、予約を停止） |
| `big_change` · `sign_flip` · `small_change` | 결론 변화(20%p 이상) · 방향이 바뀜 · 작은 변화 | 結論の変化（20pt以上）· 向きが反転 · 小さな変化 |
| `now_computable` · `no_longer_computable` · `not_computable` · `new_row` | 이번에 계산 가능해짐 · 이번엔 계산 불가 · 둘 다 계산 불가 · 새 행 | 今回算出可能に · 今回算出不可 · 両方算出不可 · 新しい行 |
| `no_new_month` · `not_new_month` · `already_complete` · `failed` (run_log `result`; 그 밖에는 새 `status`) | 새 달 없음(조회 없이 끝) · 대표 키워드만 새 달 · 이미 완료 · 실패(상태 그대로) | 新しい月なし · 代表語のみ新月 · 完了済み · 失敗（状態はそのまま） |
