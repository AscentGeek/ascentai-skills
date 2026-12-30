# `metrics.json` definition schema · this skill's output columns

`references/metrics.json` states, for every number, **whether it is a tool value copied as is or how it was processed**.
`scripts/metrics_check.py check references/metrics.json` validates it; `metrics_check.py table` prints it as a table.
The names and formulas inside `metrics.json` are written in Korean (the language of the pilot); the meaning of each column is
given in English below.

```json
{
  "schema": "lm-metrics/v1",
  "skill": "skill name",
  "metrics": [
    {"id": "vol_month", "name": "monthly volume", "kind": "원값",
     "source": "keyword_info → monthly_volume[].total",
     "formula": "as returned (Korea = Google + Naver)", "unit": "건", "facts": []},
    {"id": "yoy3", "name": "3-month change vs last year", "kind": "파생", "inputs": ["sum3"],
     "formula": "(this year's 3-month sum − same 3 months last year) ÷ same 3 months last year", "unit": "%", "facts": []}
  ]
}
```

## Fields

| Field | Required | Meaning |
|---|---|---|
| `id` | ✓ | metric id · lower-case letters and underscores · unique in the file |
| `name` | ✓ | name shown to people (business words) |
| `kind` | ✓ | one of the five kinds below |
| `source` | raw · aggregate | connector and response field — `connector → field` |
| `inputs` | derived · judgement | ids of the metrics this one is computed from |
| `formula` | ✓ | arithmetic using input names (`A ÷ B × 100`); raw values: "as returned" plus caveats |
| `unit` | ✓ | 건 (searches) · % · %p · 개 (count) · 배 (times) · 개월 (months) · credits |
| `threshold` | optional | the number or condition of a judgement or threshold |
| `note` | optional | one line of limits or caveats |
| `facts` | ✓ | patterns of report fact ids for this metric — empty when the metric is only an input |

## Kinds

| Kind (`kind`) | Meaning | Examples |
|---|---|---|
| 원값 raw | copied from the tool response | monthly volume |
| 집계 aggregate | sums or counts of raw values | 3-month sum · group sum · credit sum |
| 파생 derived | ratios · changes · shares computed from aggregates | change vs last year · share · %p difference |
| 판정 judgement | a category decided against a threshold (incl. counts and ranks) | up · down · new · unreturned streak |
| 기준값 threshold | a fixed or configured value used by a judgement | change thresholds · base gate |

## Rules

- 4-Label (`[실제 데이터]` · `[추정]` …) is the certainty of the evidence; kind is the processing step. Show both.
- Formulas must equal the scripts' real calculation. Change the scripts → change the definitions together.
- Kinds and formulas are set by the skill, not by user settings.

---

## This skill's output columns (lm-search-volume-tracker 1.0.0 · table layout `svt-table/v2`)

The source of truth for arithmetic is `metrics.json`; the calculation is in `scripts/build_table.py`.
Common rules: the ref month (`ref_month`) is the last month every row has. **If a window has even one missing month (nv_code:1
etc.), that window's sum, average and change are empty** (no partial sums) and `missing_reason` gives the month and cause.
Unreturned is not 0.

### `monthly.csv` · xlsx «월별_엔진» — long format (first six columns = common columns)

| Order | Column | Meaning |
|---|---|---|
| 1 | `keyword` | response keyword (the request when unreturned) |
| 2 | `engine` | `total` (sum) · `gg` (Google) · `nv` (Naver, Korea only) |
| 3 | `ref_month` | ref month of the whole table |
| 4 | `queried_at` | query date |
| 5 | `value` | volume of that month and engine. Empty when missing · unreflected · unreturned |
| 6 | `missing_reason` | «네이버 미제공(nv_code:1)» (Naver not provided) · «값 없음» (no value) · «미반영 — 기준월 이후» (after the ref month) · «미반환» (unreturned) |
| 7–10 | `month` · `gl` · `group` · `label` | observed month · market · group · source label |

### `table.xlsx` sheets (1.1.1)

The xlsx is the human edition: Korean sheet names, Korean column headers and Korean status/engine values. The CSVs keep the
English column codes for machines; the «열 설명» sheet maps every Korean header back to its CSV code and meaning.

| Sheet | Content |
|---|---|
| 요약 | First sheet (1.1.2). Title and ref-month line · 1. answer to the question (`--notes` or automatic) · 2. interpretation 3–5 lines — 4-year trend, peak / season repeat, Google vs Naver share and change (numbers computed by the script, no causes) · 3. key numbers (rank · 12-month sum · average · Google · Naver · Naver share · peak month · season repeat) · 4. period comparison (12 months vs the 12 before · 3 months excl. last month vs a year earlier · custom period) · 5. yearly 12-month totals for 4 years with each year's change · 6. implications · 7. data basis · 8. missing-data notes · 9. 48-month trend (top 5) with a line chart; blank months are gaps |
| 장표용 | = `deck.csv` + source footnote |
| 월별 | keyword × month, totals (unreflected months «미반영») |
| 연도별 | four 12-month windows ending at the ref month, change each year, 4-year direction (3년 연속 증가 · 3년 연속 감소 · 등락); a window with a missing month is blank |
| 월별_48개월 | keyword × 48 months, totals; missing months blank |
| 광고 지표 | only with `--ads`: Google Ads competition, index, CPC, top-of-page bid range from `ads_metrics`; absent values blank |
| 전체 지표 | = `table.csv` with Korean headers; `status` values 정상 · 기저 부족 · 계산 불가 |
| 월별_엔진 | = `monthly.csv` with Korean headers; engine 합계 · 구글 · 네이버 |
| 매칭 · 그룹 · 동기간 | = `matching.csv` · `groups.csv` · `same_period.csv` with Korean headers |
| 정보 | ref month, counts, windows, gate, why the last month is left out, what blank means |
| 열 설명 | sheet · Korean header · CSV code · meaning |

### `table.csv` · xlsx «전체 지표» — one row per keyword

First 20 columns (layout): `keyword, group, requested_as, match_status, canonical, gl, ref_month, queried_at, vol_12m, vol_12m_gg,
vol_12m_nv, avg_12m, sum_3m, avg_3m, yoy_3m, status, peak_month_12m, missing_reason, label, table_schema`.
The regular-mode snapshot and the scheduled-run template (`schedule-prompt-template.md`) use the same columns and order.

| Column | Window (ref month R) | Meaning |
|---|---|---|
| `vol_12m` · `vol_12m_gg` · `vol_12m_nv` | R−11 ~ R | 12-month sum (total · Google · Naver) |
| `avg_12m` · `avg_12m_gg` · `avg_12m_nv` | R−11 ~ R | 12-month monthly average = sum ÷ 12 (one decimal) |
| `valid_months_12m` · `vol_12m_missing_months` | R−11 ~ R | months with a value · missing months |
| `sum_6m` · `sum_6m_gg` · `sum_6m_nv` · `avg_6m` | R−5 ~ R | 6-month sum · per engine · monthly average |
| `sum_3m` · `avg_3m` · `sum_3m_gg` · `sum_3m_nv` | R−2 ~ R | 3-month sum · monthly average · per engine |
| `sum_3m_prev_year` · `yoy_3m_incl_last` · `status_incl_last` | vs R−14 ~ R−12 | change vs last year including the last month (reference) |
| `sum_3m_ex_last` · `avg_3m_ex_last` · `sum_3m_ex_last_prev_year` | R−3 ~ R−1 | 3 months without the last month · average · same window last year |
| `yoy_3m` · `status` | R−3 ~ R−1 vs R−15 ~ R−13 | **default change vs last year** (prior-year sum < 3,000 → gate, missing → na) |
| `yoy_3m_gg` · `status_gg` · `yoy_3m_nv` · `status_nv` | same | change per engine, same gate |
| `yoy_6m` · `yoy_12m` | R−5 · R−11 ~ R vs a year earlier | 6 · 12-month change over **the same window as `sum_6m` · `vol_12m`** (proportional gate). Up to 1.0.0 it was R−6 · R−12 ~ R−1 (AR-62) |
| `peak_month_12m` | R−11 ~ R | 12-month peak month |
| `peak_month_48m` · `valid_months_48m` | R−47 ~ R | 48-month peak month (all ties) · months with a value |
| `season_peak_by_year` · `season_peak_month` · `season_repeat` · `season_pattern` | four 12-month windows | peak month per year · most frequent peak month (MM) · repeats / valid windows · 매년 반복 · 대체로 반복 · 반복 없음 · 판단 불가 `[가정]` |
| `custom_from` · `custom_to` · `custom_months` · `custom_sum` · `custom_avg` · `custom_sum_gg` · `custom_sum_nv` · `custom_sum_prev_year` · `custom_yoy` · `custom_status` | `--from` ~ `--to` | custom-period sum · average · per engine · same window last year · change. A month after the ref month empties the sum and sets `custom_status=미반영(…)` (columns appear only when a period is given) |
| `gl` · `table_schema` · `period_note` | — | market · table layout edition (`svt-table/v2`) · observation period sentence per metric |
| `match_status` · `requested_as` · `canonical` · `rep_keyword` · `dup_of` · `possible_match` · `similar_to` · `retry_query` | — | request match · spelling match · retry match (재조회 매칭 · 재조회 매칭(다른 표기)) · extra return · unreturned · requests mapped to the row · space-free key · same-series representative · candidates · spelling that found the row in the STEP 3.5 retry (unreturned rows: spellings tried) |
| `input_row` | — | line of the request list (1 = first) · empty for extra returns · the table is in this order (1.1.0) |
| `last_month_flag` · `missing_months_total` · `missing_reason` · `api_volume_total` · `group_low` · `group_high` · `label` | — | suspect last month · missing months in 48 · missing/unreturned cause · response 12-month total · group lower/upper bound · source label |
| `demo_*_pct` | at query time | gender · age shares (`all` · Korea only) |

### `deck.csv` · xlsx «장표용» (deck table, 1.1.0)

`행, 키워드, 반환 여부, 조회 표기, [그룹], 12개월 합 (R−11~R), 월평균 (12개월), [구글 12개월 · 네이버 12개월], 3개월 합 (R−3~R−1),
전년 같은 3개월, 전년 대비 3개월 (… · 마지막 달 R 제외), 전년 대비 12개월 (… vs …), 정점 월 (12개월), [지정 기간 3열], 비고`
— the same numbers as `table.csv` (`vol_12m` · `avg_12m` · `vol_12m_gg/nv` · `sum_3m_ex_last` · `sum_3m_ex_last_prev_year` · `yoy_3m` ·
`yoy_12m` · `peak_month_12m` · `custom_*`), in the user's list order, with **the actual months in each header**. Changes are text
(`+29.9%`, or 기저 부족 · 계산 불가 when empty). The xlsx sheet ends with a source line; `summary.json` `deck_columns` · `deck_note`.

### `long_YYYY-MM.csv` (regular mode, optional `--long-csv`)

`name, gl, ref_month, queried_at, keyword, group, engine, month, value, missing_reason, label` — `monthly.csv` rows with the
registration name, one line per keyword × engine × month, for loading into a data warehouse as is. Missing months stay empty.

### `changes_YYYY-MM.csv` (regular mode)

`keyword, requested, group, gl, prev_ref_month, ref_month, prev_vol_12m, vol_12m, delta_vol_12m, delta_pct_vol_12m, direction,
change_basis, prev_yoy_3m, yoy_3m, delta_yoy_3m, surge, unreturned_streak, thresholds, label`
— `direction` is «늘어남·줄어듦» (up · down) only at or above the thresholds (default 12-month sum ±10% · 3-month change ±20%p),
otherwise «변화 작음» (small change). `change_basis` names the rule that fired; `surge` is «새 급등» (new surge) or «급등 지속»
(surge continues); `unreturned_streak` counts consecutive unreturned runs (2+ = «미반환 지속»).

### `verdicts.csv` (verify mode)

`id, text, keyword, matched_keyword, metric, metric_name, gl, engine, unit, claim_period, period, claimed, observed, diff, verdict,
reason, latest_value, ref_month, queried_at, label`
— `claim_period` is the claim's period, `period` the table metric's window. If they differ the verdict is «확인 불가» (cannot
verify) and `latest_value` holds the current value. For a claim of 0 searches, `diff` is the absolute difference (searches).
