# keyword_info — how the data is made

One-line definition: a per-keyword record built from the monthly search volume the Google Ads Keyword Planner gives (in Korea, also the monthly search volume from the Naver search ads keyword tool), with Google ad metrics, intent estimated from search results, and gender · age ratios attached. It is not a count taken directly from search logs.

## Where it comes from

- Google values (`gg`, `gg_*`, and `total` in Japan · the US): monthly search volume from the Google Ads Keyword Planner. They are estimates for ad planning, so they come only as fixed bucket values.
- Naver values (`nv`, `nv_*`, Korea only): monthly search volume from the Naver search ads keyword tool. Stored as one number, PC plus mobile.
- Ad metrics (`competition`, `competition_index`, `cpc`, `low_bid_micros`, `high_bid_micros`): all Google Ads Keyword Planner values, Korea included. Naver ad metrics are not used.
- Intent (`intents`) and `features`: judged from that keyword's Google mobile search results page (the one most recently collected).
- Gender · age (`demography`, Korea only): ratios made from the per-gender · per-age search counts Naver search ads provides (see `gender-age.md`).

## How it is made

- Monthly values run 48 months back from last month. In Korea `total = gg + nv` as a plain sum (if one key is missing, that side is added as 0), and if that month's Naver value could not be collected (`nv_code: 1`) no `total` comes.
- `volume_avg`: monthly average of `total` over the last 3 months. Only months with a value are averaged, and decimals are truncated. Not a 12-month average.
- `volume_total`: sum of `total` over the last 12 months.
- `volume_trend`: the change **ratio** of the latest month against the month 3 months earlier. `(latest month − 3 months earlier) ÷ 3 months earlier`, truncated at the second decimal. 0.2 is +20%, 4.12 is +412%, −0.5 is −50%.
  - If the value 3 months earlier is 0, no ratio can be made, so the **latest month's search volume goes in as is**. 191.0 is not "+19,100%" but "191 in the latest month, 0 three months earlier".
  - `gg_volume_trend` and `nv_volume_trend` use the same formula. If that medium's value 3 months earlier is 0, that medium's latest-month value goes in as is. `nv_volume_trend` of −1 means Naver's latest month is 0.
- Google groups several spellings that differ only in spelling or spacing as the same query and gives them the same value. So grouped spellings have identical Google 48-month values, CPC and competition.
- The response can come under the representative spelling rather than the requested one (request "국민 은행" and the "국민은행" row comes). Values are not added; they are the representative row's values as is.

## When it changes

- Google's new month comes in around the middle of each month, on a date that differs month to month.
- Naver's new month comes in keyword by keyword over the course of the month. The smaller a keyword's search volume, the later it may come in, or it may not come in that month at all.
- So "last month's value is not there yet" can mean not yet reflected. Do not state a date when it will come in.
- Past months' values can change too. If Google gives the 48 months again or changes its spelling groups, a keyword's past values change all at once. Comparing past months between results fetched on different days may not match.

## Meaning of response fields

| Field | Meaning |
|---|---|
| `monthly_volume[].gg` / `nv` / `total` | that month's Google / Naver (Korea only) / total search volume. Japan · the US get only `total` |
| `nv_code: 1` | that month's Naver search volume could not be collected. That month has no `nv` and no `total` |
| `volume_avg` | monthly average of the last 3 months (in Korea Google + Naver) |
| `volume_total` | total of the last 12 months |
| `volume_trend` | change ratio against 3 months earlier. If 3 months earlier is 0, the latest month's search volume |
| `competition` / `competition_index` | Google search ad bidding competition (LOW · MEDIUM · HIGH / 0–100). Not competition for search result placement (SEO difficulty) |
| `cpc` | average cost per click of Google search ads |
| `low_bid_micros` / `high_bid_micros` | low · high Google top-of-page bids. Divide by 1,000,000 to read (337,329 → 0.34) |
| `intents.i/n/c/t` | intent estimated from the search results page (informational · navigational · commercial · transactional). At most 2; `c` and `t` never come together. If no other condition applies, `i` is set |
| `features` | which areas appeared on the most recently collected Google mobile search results |
| `candidate_keywords`, `rep_info` | representative-spelling group information. Comes only on some rows |

## Why values are missing or left out

- No row at all: ListeningMind does not have that keyword. It does not mean 0 searches. A spacing variant that is not in the representative group ("국 민은행") is also an empty result.
- No `gg` key: the Keyword Planner does not give search volume for this keyword. Then `total` is the Naver value. It does not mean 0 Google searches.
- `nv_code: 1`: that month's Naver value could not be collected. Do not count it as 0; leave that month out of calculations. Do not use that month's `gg` as a total.
- `nv` of 0: often the value was collected but Naver did not give a value for that month. Do not state "0 searches".
- No `cpc`, `competition` key: Google did not give ad metrics. Do not read it as 0 (`competition_index` 0 means the value is 0).
- Unrequested rows come mixed in: spelling variants Google grouped as the same query. Even a single requested keyword can bring several rows. Their Google values are the same, so do not add them.

## Reading it this way is wrong → say this instead

| Wrong reading | Say instead |
|---|---|
| `volume_trend` 4.12 → "up 4%" | "+412% against 3 months earlier" |
| `volume_trend` 0.78 → "fell to 0.78×" | "+78% against 3 months earlier" |
| `volume_trend` 191.0 → "+19,100% surge" | "from 0 three months earlier to 191 in the latest month" |
| `volume_avg` → "12-month monthly average" | "monthly average of the last 3 months" |
| "search counts counted from Google search logs" | "monthly search volume given by the Google Ads Keyword Planner (bucket values)" |
| a Google value moved one bucket → "up about 20%" | "a one-bucket difference, so not treated as a change" |
| adding up the search volume of spelling-variant rows | "rows grouped as the same query with the same value, so use one" |
| no `gg` · `nv` of 0 → "0 searches" | "Google did not give a value / there is no Naver value" |
| `competition` HIGH → "hard to rank at the top" | "Google search ad bidding competition is high" |
| `intents.i` 1 → "informational intent confirmed" | "estimated from the search results page layout, it is informational" |
| gender · age ratio → "60% of customers are women" | "women's share of this keyword's searches is 60% (sourced from Naver information)" |

## Not confirmed

If asked, answer "not confirmed".

- Whether Google values include searches from search partners (YouTube, etc.).
- How the boundaries of Google bucket values are set (only that neighbouring values are about 1.22× apart is confirmed).
- The rule that decides when spelling variants are merged into one row and when they spread into several rows.
- Whether, when the latest month's value is not in yet, the reference month of `volume_avg` etc. actually moves one month earlier (not confirmed from responses).
- The currency of `cpc` (public documentation says USD).
- On which day each month the new month has fully come in.
