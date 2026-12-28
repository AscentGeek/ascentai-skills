---
contract: lm-data-contract
version: 1.6 (keyword_info part, MCP edition)
updated: 2026-12-28
scope: lm-search-volume-tracker
---

# ListeningMind data contract — keyword_info part

This is the part of the shared ListeningMind data contract (v1.6) that this skill depends on, rewritten for the MCP connector.
The skill may extend it but never overturns it. Sections about other tools and the data-API price list are left out — this skill
calls only `keyword_info` through MCP. The Korean edition keeps the full contract text.

It covers **connector behaviour and data traps** only. Question framing and output format belong to the skill.

---

## 1. Connector and credits

- MCP credits are **per call** (measured 2026-12-23): 3, 14 and 1,000 keywords per call all cost `cost_detail.total_cost` 2, for
  `ads_info` and `all` alike. Estimate = 2 × ⌈keywords ÷ 1,000⌉. Record the first response's `cost_detail` and recheck if it differs.
- `data_type`:

| data_type | Returns | Use |
|---|---|---|
| `ads_info` | ad metrics + `monthly_volume` (up to 48 months) | default — every table in this skill |
| `all` | `ads_info` + `features` + `intents` + `demography` | only when gender · age is asked (values for Korea only) |

### `keyword_info` response vs charge (measured 2026-09-28)

- The charge is by **request**, not by rows returned. Unrequested variant rows that come back are not charged; requested keywords
  missing from the response are still charged.
- A response keyword may differ from the request string (`딸기잼` → `딸기 잼`). Match request ↔ response **on the canonical
  form**. Matching raw strings declares a live keyword dead.
- A requested keyword missing from the response is not «missing 0» but goes to the **unreturned list** `[데이터 공백]`.
- `monthly_volume` was observed **oldest → newest**. Scripts still do not assume order: each row's last month is the maximum `month`.
- **Rows may end in different months** (v1.6 — measured 2026-12-09). Korean volume is Google + Naver, and rows with Naver only can
  run one month later than the rest. The ref month is **the month every row has (the earliest last month)**; later months are not
  used in comparison windows. Taking the latest month as the ref month puts a month most rows lack at the end of the window, empties
  the year-on-year comparison and reads the last month as 0.
- `intents` are 0/1 flags (not fractions). Two flags can both be 1.

### One call limit and merging responses (2026-09-30)

- `keywords` takes **1–1,000** per call. More → split into calls.
- Scripts read one merged file. Merge split responses into **one file**:

| Field | How |
|---|---|
| `data` | Join in response order. If one keyword's row repeats, scripts merge only **exactly identical rows** and print how many — never delete by hand |
| `request_detail.keywords` | Join in request order. `gl` and `data_type` must be the same in every part — if not, do not merge |
| `cost_detail` | Keep each part's `cost_detail` in a `parts` array; `total_cost` = sum of the parts' `total_cost` |
| `used_credits` | Do not merge — it is a monthly running total; only the last response's value means anything |

- Responses have had more rows than requested — the extra rows were exact duplicates (same keyword, same metrics). Never assume
  rows returned = keywords requested.

### Credit words

- The cost of one call = the response's `cost_detail.total_cost`.
- `used_credits` is the **monthly running total used**, not a balance. Never present it as what is left.

---

## 2. Field windows (verified)

Checked by back-calculating from 48 months of `monthly_volume`.

| Field | Real meaning | Verdict |
|---|---|---|
| `volume_avg` | **average of the latest 3 months** | ✅ verified |
| `volume_total` | **sum of the latest 12 months** — ending at the data's ref month, not the query date | ✅ verified |
| `monthly_volume` | up to 48 months. The latest month is **earlier** than the query date — one month on 2026-09-28 (ref month 2026-08). Never hard-code it; **read it from the response** | ⚠️ check each time |
| `volume_trend` | **no formula matched** across 30 aggregation windows | ❌ **never a basis for judgement** |
| `cpc` · `competition` | ad metrics | ✅ |
| `gg_*` · `nv_*` | Google / Naver split | ✅ |
| `demography` | returned for some countries only — not a gap but **by design** | ⚠️ |

### `monthly_volume` rows are not uniform

```json
{"month": "2026-07", "gg": 8100, "nv": 14710, "total": 22810}   // normal
{"month": "2023-04", "gg": 40, "nv_code": 1}                     // no nv, no total
{"month": "2023-05", "nv_code": 1}                               // not even gg
```

`nv_code: 1` = Naver volume not provided for that month. **The `total` key itself is absent.** Summing with `row.get("total", 0)`
silently undercounts — count it as missing, and if a comparison window has a missing month, leave that keyword «cannot compute».

---

## 3. Data traps (must be handled)

These are the kind where the output looks complete and **only the conclusion is wrong**. Traps 7 and 8 (truncation in expansion
rounds, brand inflation of share metrics) belong to collection and share analyses, which this skill does not do.

| # | Trap | Handling |
|---|---|---|
| 1 | **Query date ≠ data month** (read the lag from the response — observed 1 month) | Read the latest month of `monthly_volume` (the month every row has, if rows differ) and show `ref month / query date / lag` in the output header |
| 2 | **Last month incomplete** — still being filled | Compare the latest month-on-month change with the same stretch last year. If this month really dropped and the drop is worse by 30%p or more, suspect it → exclude it or confirm by re-query |
| 3 | **`volume_trend` is unreliable** | Replace with a same-period-last-year comparison on `monthly_volume`. Keep the field only as a reference column |
| 4 | **Growth rates explode on a zero base** | Rank only what passes a minimum volume gate (on the same period last year). **Group rankings too** — a group whose base is under the gate is never the subject of "largest" or "lowest" sentences; keep it in the table only and say it was left out |
| 5 | **Double counting of spelling variants** — unrequested variants come back too | Group by a `canonical` key and aggregate per group; keep the rows. ⓪ **exactly identical rows of one keyword** inside a response are merged first (`series_dedup.collapse_identical`, prints the count). ① **rows with identical series are the same search** and counted once — even with different canonical forms (word order · plural · synonym). ② other variant groups get a **lower bound (group max) and an upper bound (group sum)** side by side. Rank and judge on the lower bound, and say so when the upper bound would flip it. Both `[추정]`. Spacing duplicates had the same values; word-order variants were mostly different searches. Recheck per category and market |
| 6 | **Adding missing months as 0** | Treat as missing per §2. **When several windows (years · periods) are compared side by side, fix the population to keywords with values in every window** — a keyword that appeared later empties the old windows or changes the population per window, and the year-to-year comparison goes wrong. Record how many were left out |

**Why**: each trap reversed a conclusion in a real audit — sign mismatch between `volume_trend` and the real year-on-year change (T3),
later correction of last-month values (T2), late-appearing keywords breaking yearly sums (T6), a group of a few keywords becoming a
headline subject (T4).

---

## 4. 4-Label discipline

| Label | Definition |
|---|---|
| `[실제 데이터]` actual data | values returned by the tool |
| `[추정]` estimate | rules · interpretation, combining several responses |
| `[가정]` assumption | a judgement that needs a premise (thresholds · normalisation rules · gates) |
| `[데이터 공백]` data gap | unreturned · below threshold · missing |

A missing label is a reason to reject. Every sentence that quotes a number belongs to one of the four.

---

## 5. Limits of interpretation (every output)

- **Monthly grain · at least one month behind** (read from the response) — not usable as a weekly early warning.
- Search is a **signal of interest**, not purchase or use. Shares are "approximations by search volume".
- The unit of search volume is **searches**, not people (one person searches many times).
- Policy and season effects are described as correlation and movement, **never as cause**.

---

## 6. Access

- Data comes only through the ListeningMind MCP connector. **Never ask the user for an API key** and never look for one in files or
  environment variables.
- Never put connector tokens or account details into outputs, logs or files.
