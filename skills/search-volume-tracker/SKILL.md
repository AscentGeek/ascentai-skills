---
name: lm-search-volume-tracker
description: >-
  Keyword list → deck-ready search volume table, and number check, from ListeningMind MCP keyword_info.
  Takes a keyword list (typed, pasted, CSV or Excel) and returns, in list order, what came back and a
  monthly table with ref month and source — 12-month sum, monthly average, change vs last year with its
  months named, peak month, Google/Naver split — as CSV and xlsx; checks the numbers in a deck against
  search data. Add-on: reruns a registered list and adds the change since last time. Use it for "search
  volume for these keywords", "year over year", "monthly table", "check the numbers in this deck",
  "update this list every month", or in Korean —
  "이 키워드들 검색량 뽑아줘", "전년 대비 얼마야", "월별로 표로 정리해줘", "매달 갱신해줘", "장표 수치 맞는지
  확인해줘", "검색 볼륨은?" — or in Japanese — 「検索ボリュームを表で」「前年比は」「毎月更新して」「資料の数値を確認して」.
  Not for search journeys, needs or CEP, ad copy, causes of a change or keyword expansion — use
  lm-pathfinder-report, lm-search-context, lm-search-ad or lm-queryfinder-report; for a season report use
  lm-season-trend-report.
allowed-tools: Bash, Read, Write, keyword_info
metadata:
  author: AscentKorea
  category: output
  tags: search volume, keyword table, monthly update, year over year, fact check, excel
---

# lm-search-volume-tracker — search volume table · number check

> Continues the in-house pilot `check-search-numbers` v0.2.0 (Korean). Same functions, calculations and checks; only the
> name, the document language and the SaaS call protocol changed. History: `CHANGELOG.md`.
>
> Tip for users: on another platform, if this skill is not picked and you get bare numbers (no source label, no Google/Naver
> columns), add "with the search volume tracker" (Korean: "검색량 표 스킬로") to the end of the request.

What it is for: a marketer writing a proposal or report gives a few to a few hundred keywords and gets **a table to paste into a
deck** (and the same table as xlsx·CSV), with the ref month, source and unreturned keywords marked — and checks existing decks
and numbers from others (another AI included) before handing them in. The numbers are the same ones `keyword_info` gives; what
this skill adds is the deck shape and the marks (ref month · query date · unreturned ≠ 0 · the months each change compares).

| Mode | When | What you give back |
|---|---|---|
| One-off (main) | A list of keywords and a question about the numbers | The deck table (input order · returned or not · source · ref month) + the full table + CSV·xlsx |
| Verify (main) | "are the numbers in this doc/deck right?" | Per claim: matches · differs · cannot verify, with the evidence number, period and source label |
| Regular (add-on) | "update my registered list", "update this every month" | If a new month came in: a table of changes since last time. If not: "no new data" first and stop. A schedule is optional |

**Not done here**: keyword expansion (adding words that are not in the list), writing a report, weekly or daily volume
(data is monthly), explaining causes ("because of the news", "because of a competitor"). If asked for a cause, show the
numbers and write "judging the cause is outside this skill".

Rules that hold everywhere in this skill:

- **Do not invent numbers.** Use only values returned by `keyword_info` and values computed from them by the scripts. Do not
  state a conclusion the data does not support — not "it will rise" but "it rose in October in each of the last 4 years".
- **If a required input is missing or the request is out of scope, do not guess — ask the user and stop until they answer.**
  Ask for all missing inputs at once, before any data call.
- **No API key.** Data comes only through the ListeningMind MCP connector. Never ask for an API key and never look for one.
- **Personal data stops the run.** If the request contains personal data (phone numbers, email addresses, ID / card /
  account numbers), stop before any MCP call and ask the user to send it again without that part.
- Answer in the user's language. Column names and some fixed values written by the scripts are Korean (e.g. `늘어남`,
  `미반환`, `[실제 데이터]`) — keep them as they are in files; translate them in your reply when the user writes in English or Japanese.

## Prerequisites

- **The ListeningMind MCP connector must be connected.** Data comes only from `keyword_info`. Never use another source
  and never invent numbers. Do not ask for an API key or look for one in environment variables or `.env`.
- python3 (standard library only). No pip install needed — `scripts/xlsx_lite.py` writes and reads xlsx without openpyxl.
- If a `keyword_info` call fails with "tool not found", the connector is not connected → ask the user to connect it and stop.
- If a required input is missing or the request is out of scope, do not guess — ask the user and stop until they answer.
- Regular mode with Drive storage also needs a Google Drive connector that can create files.

## Inputs (ask the user in chat at Step 0)

| Input | Required | Note |
|---|---|---|
| Keyword list | yes | Typed, pasted, CSV or xlsx. If there is none, ask. This skill never adds keywords. A word that looks like a typo (e.g. `참두립`) is queried as is and reported if not returned |
| Market `gl` | yes · default kr | One of kr · jp · us. If the request names no market and is in Korean, kr. If several markets are asked at once, run each market separately. If unclear (e.g. English request with no market), ask |
| Period | no | Default: 12-month monthly table, comparison = last 3 months vs last year (last month excluded). Follow the user's period as given ("Jan 2025–Sep 2026", "3 years", "48 months", "same period for 3 years"). A window such as "Jan–Aug vs last year", "Jul–Sep", "quarter" → `--from/--to` |
| Gender · age | no | Only when asked → `data_type: all`. Values come for Korea only; warn that the response is bigger |
| Estimate OK | yes | Show the STEP 1 estimate (calls · credits) and ask "Shall I go ahead?" A scheduled run (no person) uses the approval given at registration |
| Regular mode: name · storage · change thresholds · schedule or not (cadence only with a schedule) · long CSV or not | yes, when registering | See «Regular mode ① first registration». Default: no schedule, no long CSV |
| Verify mode: period · market · engine · unit of each claim | yes | Never fill a missing condition by guessing — ask |

Ask for all of them **at once**, before any data call. Never decide them yourself.

## Data contract

Follows `references/data-contract.md` (the keyword_info part of the shared ListeningMind data contract, v1.6). It may extend
the contract but never overturns it.

| Trap | Where | Status |
|---|---|---|
| T1 ref month · 3-part lag header | STEP 4 `check_refmonth.py` → table header | handled |
| T2 last month may be incomplete | STEP 4 `last_month_flag` · comparison excludes the last month by default | handled |
| T3 do not use volume_trend; compute same period last year | STEP 4 computed from `monthly_volume` | handled |
| T4 base-volume gate | STEP 4 prior-year 3-month sum < 3,000 → change left empty | handled |
| T5 spelling-variant canonical normalisation | STEP 3 matching · STEP 4 duplicates, lower/upper bound | handled |
| T6 missing months | STEP 4 months with `nv_code:1` are missing; inside a window → cannot compute | handled |

## Connector and credits

| Connector | Use | Credits |
|---|---|---|
| `keyword_info` (`ads_info`) | 48 months of monthly volume + ad metrics | MCP: 2 per call (below) |
| `keyword_info` (`all`) | above + gender · age shares. Only when asked · Korea only | MCP: 2 per call (below) |

**Estimate (MCP, measured 2026-12-23)** — calls = ⌈keywords ÷ 1,000⌉, credits ≈ 2 × calls, **plus at most one retry call
(+2) when some keywords come back unreturned** (STEP 3.5 — one-off and verify modes only). Show both numbers in the estimate:
e.g. "2 credits (4 if some keywords need the retry)".
Requests of 3, 14 and 1,000 keywords all had `cost_detail.total_cost` 2 (`ads_info` and `all` alike), so estimate by calls,
not by keywords. The per-keyword price in the data contract §1 is the data-API price and does not apply to MCP.
Environments may differ, so **record the first response's `cost_detail`** and, if it differs from the estimate, tell the user
before the next call. For regular mode give **per run and per month** (`diff_previous.py register`·`status`·`request` print
them on «견적» lines):
- per run: no new month 2 (ref-month check only) · new month 2 + 2 × ⌈list ÷ 1,000⌉
- per month with a weekly schedule (4 checks, one of them a new month): 2 × 4 + 2 × ⌈list ÷ 1,000⌉ — 465 keywords: 2 or 4 per run, about 10 a month
- with no schedule (registered with `--no-schedule`, run when the user asks): one run a month, 2 + 2 × ⌈list ÷ 1,000⌉ — 465 keywords: about 4
- a one-off rerun of a list already queried costs the same as the first run (2 per 1,000) even when the ref month has not moved —
  that is why STEP 6 says "no new data" first

## Bundled files

| File | What it does | Used in |
|---|---|---|
| `scripts/parse_input.py` | Cleans the list (lower case · spaces · duplicates), finds the keyword and group columns, splits into 1,000-keyword batches, estimate | STEP 1 |
| `scripts/cache_params.py` | Writes `params_N.json` (keywords · gl · data_type) per batch, the cache key for `mcp_cache.py` | STEP 2 · regular ② |
| `scripts/mcp_cache.py` | Per-conversation response cache (lookup before a call, store after) | STEP 2 · regular ② |
| `scripts/fetch_download.py` | Downloads the `download_url` file and checks sha256 and size | STEP 2 |
| `scripts/retry_variants.py` | Unreturned keywords only: spelling candidates (spacing at word or script boundaries, the same word's common spelling) → one retry batch `params_r1.json` (once per run · ≤ 3 per keyword) | STEP 3.5 |
| `scripts/merge_responses.py` | Merges responses (envelope JSON or bare arrays), records sha256 and cost parts | STEP 3 |
| `scripts/build_table.py` | Matching · calculation · table assembly → `deck.csv` (deck table) · `table.csv`·`monthly.csv`·`matching.csv`·`groups.csv`·`same_period.csv`·`table.xlsx` · with `--previous`, "no new data" when the ref month has not moved | STEP 4–5 |
| `scripts/diff_previous.py` | Regular mode: register (save settings · `--no-schedule` · `--long-csv`) · rebuild request · ref-month check · change since last time (thresholds · surge · unreturned streak) · long CSV for a data warehouse (optional) · list changes · run log (always new files) | Regular mode |
| `scripts/verify_claims.py` | Claim check (period · market · engine · unit fixed; ratios: same direction + 5%p) | Verify mode |
| `scripts/xlsx_lite.py` | Standard-library xlsx write and read (same input → same file) · column widths, bold header rows, thousands separators, line charts (blank cells stay gaps, never 0) | STEP 5 · STEP 1 |
| `scripts/check_refmonth.py` · `trend_yoy.py` · `series_dedup.py` · `metrics_check.py` | Shared copies — ref month · window sums · missing months · duplicates | STEP 4 |
| `references/metrics.json` | Source and arithmetic of every number in the table | reading columns |
| `references/metrics-schema.md` | Definition format + **this skill's output columns** (table · monthly · changes · verdicts) | reading columns |
| `references/schedule-prompt-template.md` | Scheduled-run prompt template (a complete prompt that runs even without the skill) | regular mode, registering a schedule |
| `references/platform-schedules.md` | Where each platform's scheduled task runs and what must stay on | regular mode |
| `references/data-contract.md` | Data contract: keyword_info behaviour, field windows, traps T1–T6, labels, limits | all modes |

Every command points at `{SKILL_DIR}/scripts/` (see «MCP call protocol» for finding `SKILL_DIR`); input and output files
live in a **work folder made in the user's current working directory** — `./svt_work/<YYYYMMDD-HHMM>/`, a new one per
conversation. **Never put it in a system temp folder or a session scratchpad**: the user must keep the downloaded parts,
`table.csv`·`table.xlsx`, `changes_*.csv` and `verdicts.csv`, and those folders are cleared. In regular mode with local storage (B)
the work folder is still separate from the store — only the «올릴 파일» go into the store.

## Execution — one-off mode

### STEP 1 · Read the input

```bash
python3 {SKILL_DIR}/scripts/parse_input.py --text "귤, 감귤" --gl kr -o request.json
python3 {SKILL_DIR}/scripts/parse_input.py --file list.xlsx --gl kr --months 36 -o request.json
python3 {SKILL_DIR}/scripts/parse_input.py --file sheet.csv --col 검색어 --group-col 분류 -o request.json   # name the columns
```

- **File columns**: a header such as `키워드`·`검색어`·`keyword`·`query` marks the keyword column. A group is read only when
  the header is `그룹`·`분류`·`카테고리`·`group` etc. With no header, the second column is a group **only if it is not numeric
  and its values repeat**. Search volume or notes columns in a `키워드,검색량,비고` sheet are not groups.
  If unsure, go on without groups and pass the script's «안내:» line to the user (rerun with `--group-col` if it is a group).
- Several names of one thing (e.g. 붕어빵·잉어빵·슈크림붕어빵) to be read as one: `--groups '{"붕어빵류": {"kind": "same",
  "members": [...]}}'` — the group total is given as a lower and upper bound. Different searches in one bundle (e.g. spring
  greens in March): `"kind": "distinct"` — one sum.
- Period: `--from 2025-01 --to 2026-09` · `--months 48` · `--same-period-years 3` · stress engine split `--engine-split`.
  "Jan–Aug this year vs last year" = `--from 2026-01 --to 2026-08` (→ `custom_sum`·`custom_sum_prev_year`·`custom_yoy`).
  The same month range over several years: STEP 4 with `--same-period-years 3 --same-months 01-08`.
- Show the output's `estimate.formula` to the user as is, and get the go-ahead.
- **A rerun of a list queried before** ("pull these again", "update the numbers", a table the user made with this skill): find
  the earlier result — `./svt_work/*/out/table.csv` or `summary.json` for the same list and market, or the table the user
  attaches — and pass it to STEP 4 as `--previous`. If the ref month has not moved, the reply says so first (STEP 6).

### STEP 2 · Fetch (MCP `keyword_info`) — one batch at a time

Write the cache keys once: `python3 {SKILL_DIR}/scripts/cache_params.py request.json` → `params_1.json`, `params_2.json` …
Then for each batch in `request.json` `batches`, in order, **one call at a time** (never in parallel — the account allows one
call at a time):

```bash
# ① cache first · exit 0 = hit (part_N.json is written, skip the call) · exit 2 = miss
python3 {SKILL_DIR}/scripts/mcp_cache.py lookup keyword_info --params-file params_N.json --out part_N.json
```

② On a miss, call the tool with the batch's exact values plus the protocol fields (see «MCP call protocol»):

```json
{"keywords": ["<batch N, exactly as in params_N.json>"], "gl": "<gl>", "data_type": "<ads_info|all>",
 "response_format": "download_url",
 "user_query": "<the user's message, verbatim>", "is_skills": true,
 "skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}}
```

- Download with the response's `download.browser_download_url`·`sha256`·`size_bytes`:
  `python3 {SKILL_DIR}/scripts/fetch_download.py "<url>" --sha256 <sha256> --size <size_bytes> -o part_N.json`
- **The downloaded file holds only the `data` array.** `cost_detail`·`request_detail`·`version` exist only in the tool
  response body, so for each batch write `meta_N.json` = `{"request_detail": {"gl", "data_type"}, "cost_detail": {...},
  "download": {"sha256", "size_bytes", "item_count"}, "request_at"}`. Do not copy `request_detail.keywords` into meta — the
  list is already in `request.json`. On a cache hit write `{"cost_detail": {"total_cost": 0, "note": "cache hit"}}`.
- ③ Store it: `python3 {SKILL_DIR}/scripts/mcp_cache.py store keyword_info --params-file params_N.json --file part_N.json --expect <item_count>`
- **The link expires after 8 hours.** If the download is cut before you have it, call the same batch again (it costs again —
  tell the user).
- **Response body warning**: even with `download_url`, the response's `request_detail.keywords` echoes the whole request list
  (up to 1,000, reordered) into the conversation. So ① never summarise or list the response body ② call each large batch only
  once and handle the result as files ③ the conversation shows only the top 10 rows of STEP 6.
- **If downloads are blocked** (a platform with network limits): with 30 keywords or fewer, ask for `response_format: "json"`
  and save the response body JSON as is to `part_1.json`, then go on. With more, ask the user whether to split into batches of
  30 or to run where downloads work (Claude Desktop · Code etc.).
- Failures (`Insufficient Lima` · `Account Locked` · `Too Many Requests` etc.): pass on the tool's own sentence. Do not guess a
  cause. `Too Many Requests` may succeed a little later — wait and retry the same batch once; do not run calls in parallel.

### STEP 3 · Merge and match

```bash
python3 {SKILL_DIR}/scripts/merge_responses.py part_1.json [part_2.json …] --request request.json --meta meta_1.json [meta_2.json …] -o merged.json
```

- Joins `data` per the contract «response merge» and keeps costs in `cost_detail.parts`. Without meta, cost stays «미기록»
  (unrecorded) — never invented.
- Request ↔ response matching is done by `build_table.py` on the canonical form (spaces removed · lower case · NFKC,
  `series_dedup.canon`):
  - **spelling match** — responses often add spaces (`털장갑` → `털 장갑`). Same when joined → same keyword.
  - **unreturned (미반환)** — requested but not in the response. Not 0 `[데이터 공백]`. It is still charged. Retry it once in
    other spellings (STEP 3.5) before reporting it.
  - **extra return (추가 반환)** — rows not requested (usually typos or variants: `딸기쨈`, `장갑 추천`). Keep them; never drop them.
    If close to an unreturned keyword → `possible_match`; if close to a returned request → `similar_to` — **candidates only. Never
    merge automatically** — a person checks.
  - Two requests (`호떡믹스`·`호떡 믹스`) that land on one response row are counted once (`requested_as` lists both).

### STEP 3.5 · Retry unreturned keywords with other spellings (once)

`keyword_info` often returns nothing for a joined spelling (`거울셀피`) but returns the spaced one (`거울 셀피`). So an unreturned
keyword is **not** left as «no data» after the first call. Run STEP 4 once, then:

```bash
python3 {SKILL_DIR}/scripts/retry_variants.py plan --request request.json --matching out/matching.csv \
    --add '{"거울셀피": ["거울 셀피"], "반려동물증명사진": ["반려동물 증명사진"]}'
```

- The script adds spacing at script boundaries by itself (`아이돌ai프롬프트` → `아이돌 ai 프롬프트`) and the joined form of a
  spaced request. In `--add` give, **for unreturned keywords only**, what code cannot: spacing at word boundaries
  (`플레이리스트커버` → `플레이리스트 커버`) and the same word's common spelling (loanword spelling, `쨈`/`잼`, letter case).
  **Never a synonym, a broader or narrower word, or another thing** (`거울사진` for `거울셀피`, `강아지 증명사진` for
  `반려동물증명사진` ✗) — that is keyword expansion.
- Limits (fixed): **one retry call per run**, at most 3 candidates per keyword, at most 1,000 candidates. If it prints
  «재조회 없음» (no unreturned keyword, or no candidate) skip to STEP 4 output as it is.
- Otherwise it writes `request.json` `retry` and `params_r1.json`. Make the call with the same 3-step protocol as STEP 2 using
  `params_r1.json` (`part_r1.json` · `meta_r1.json`), then merge again with the retry part **last** and rebuild:

```bash
python3 {SKILL_DIR}/scripts/merge_responses.py part_1.json [part_2.json …] part_r1.json --request request.json \
    --meta meta_1.json [meta_2.json …] meta_r1.json -o merged.json
python3 {SKILL_DIR}/scripts/build_table.py merged.json --request request.json --queried-at <today> --outdir out --xlsx
```

- A row found by the retry gets `match_status` «재조회 매칭» and `retry_query` = **the spelling that found it**; the table and the
  reply must show it (e.g. `거울셀피 (조회 표기: 거울 셀피)`). A different-canonical spelling is «재조회 매칭(다른 표기)» and its
  label says to check it is the same thing — say so in the reply. A keyword still not found stays «미반환» `[데이터 공백]`, and
  `retry_query` lists the spellings tried. Never fill it from elsewhere.
- Regular mode does not retry (a scheduled run keeps the registered spelling). If a registered keyword is unreturned, suggest
  re-registering it with the spelling a one-off run found.

### STEP 4 · Check and compute (includes the STEP 4.5 ref-month check)

```bash
python3 {SKILL_DIR}/scripts/build_table.py merged.json --request request.json --queried-at <today YYYY-MM-DD> --outdir out --xlsx \
    [--previous <earlier table.csv · summary.json · snapshot_*.csv>] [--notes notes.json] [--ads]
```

- **`--ads`**: when the user asks about CPC, ad competition, bids or ad cost, add `--ads` — the xlsx gets an «광고 지표» sheet
  (Google Ads competition · index · CPC · top-of-page bid range from `ads_metrics`; values the response lacks stay blank). No extra call.

- **The «요약» sheet (first sheet of table.xlsx)**: after the first run, write `notes.json` —
  `{"answer": [3–5 lines that answer the user's actual question], "implications": [2–4 lines]}` — using only numbers from
  `table.csv`·`summary.json` (name the months; no causes, no numbers that are not in the files), then rerun the same command with
  `--notes notes.json` (no new fetch). Without `--notes` the sheet carries plain automatic lines built from the table. The sheet is
  Korean (the customers' working language); write the notes in the user's language.

- **Order**: the table keeps the order of the user's list (`input_row`, 1 = first line); extra returns come last.
- **Ref month (T1)**: the shared `check_refmonth.py` reads the ref month from `monthly_volume`. The ref month is the earliest of
  the rows' last months (the month every row has, contract v1.6). It is not the query date. The table header must show
  `기준월 / 조회일 / 지연` (ref month / query date / lag), e.g. `기준월 2026-11 / 조회일 2026-12-23 / 지연 1개월`.
- **Last month (T2)**: the monthly table shows every month up to the ref month. The default comparison `yoy_3m` uses the 3
  months **excluding** the last month (ending the month before the ref month); `yoy_3m_incl_last` includes it (reference).
  A suspect last month goes to `last_month_flag` — the shared rule (month-on-month drop worse than last year by 30%p or more)
  plus a ratio rule for keywords with a spike in the same month last year (last month's ratio to the same month last year is
  under 70% of the previous month's) `[가정]`.
- **Same period last year (T3)**: the response's `volume_trend` is not used. 3-, 6- and 12-month sums against last year are
  computed from `monthly_volume` (window functions of `trend_yoy.py`).
- **Change windows**: `yoy_12m` and `yoy_6m` use **the same window as the shown 12- and 6-month sums** (`vol_12m` · `sum_6m`,
  ending at the ref month) against the same months a year earlier. Only `yoy_3m` differs from its sum (`sum_3m`), because it
  leaves out the possibly incomplete last month (T2). Each change's actual window is in `summary.json` `yoy_windows`.
- **Base gate (T4)**: prior-year 3-month sum < 3,000 → change left empty, `status=gate` «기저 부족». 6 and 12 months use
  3,000 × window length ÷ 3 `[가정]`.
- **Missing months (T6)**: a month with `nv_code:1` has no `total` = missing. Never add it as 0. If a comparison window or the
  12-month window has a missing month, that value «cannot be computed» (`status=na`, `vol_12m` empty) and `missing_reason`
  gives the month and cause. A missing month outside the window has no effect.
- **Spelling variants (T5)**: exact duplicate rows inside a response become one row, and the count is reported
  (`collapse_identical`). Rows whose 48-month series are identical are taken as duplicates of one search; `dup_of` names the
  representative (requested keyword first) and the sum counts it once `[추정]`. Variants with one canonical form but different
  series, and `kind: same` groups, get a lower bound (max) and an upper bound (sum) `[추정]`.
- **Engines**: for Korea, 12-, 6- and 3-month sums and averages and the 3-month change vs last year are also given for Google
  (`_gg`) and Naver (`_nv`). Markets without engine columns (US, Japan) leave them empty, not 0 («제공 안 됨», not provided).
- **Averages and window sums**: `avg_12m`·`avg_6m`·`avg_3m` = window sum ÷ months (ref month included). `avg_3m_ex_last` uses
  the window without the last month. **If a window has even one missing month, its sum, average and change are all empty** —
  no partial sums. `valid_months_12m` = months with a value; `missing_reason` = month and cause.
- **Season (48 months)**: `peak_month_48m` (the month of the 48-month maximum; all ties) · `season_peak_by_year` (the peak month
  of each of the four 12-month windows ending at the ref month) · `season_peak_month` (the most frequent peak month MM) ·
  `season_repeat` (n / valid years) · `season_pattern` (매년 반복 · 대체로 반복 · 반복 없음 · 판단 불가) `[가정]`.
- **Custom period**: with `--from/--to`, the sum, average, sums per engine, the same window last year and the change for
  `custom_from~custom_to`. If the window includes months after the ref month, `custom_status=미반영(…)` and the sum is empty.

### STEP 5 · Assemble the table

Done by the STEP 4 command. Outputs: see «Output». The same input gives files with the same sha256 (no timestamps inside).

### STEP 6 · Reply in chat

The first screen is about **what came back and on what basis** — input row, returned or not, source, ref month — before any
analysis. The numbers themselves are the same as a direct `keyword_info` call; the marks are what the user pays for.

0. **Only with `--previous`**: if `summary.json` `new_data` is `false`, the very first line is "No new data — the ref month is
   still {ref}, the same as last time ({previous_ref_month}); the numbers below cover the same months." (Korean: «새 데이터 없음 —
   기준월이 지난번과 같은 {ref}»). Then go on as below. If `true`, say "New month: {ref} (last time {previous})".
1. Header line: `기준월 2026-11 / 조회일 2026-12-23 / 지연 1개월 · 출처 ListeningMind keyword_info [실제 데이터]`
   (in English: `Ref month 2026-11 / queried 2026-12-23 / lag 1 month · source ListeningMind keyword_info [actual data]`).
2. Requested N → returned · unreturned · extra returned, one line. Name every unreturned keyword (more than 10: 10 + "see the file").
   If STEP 3.5 ran, add one line: how many were found by the retry and with which spelling (`summary.json` `retry.found_as`),
   and which stayed unreturned after it. In the table, write the spelling next to the keyword (`거울셀피 (조회 표기: 거울 셀피)`).
   If the requested period has months after the ref month (`summary.json` `unreflected_months`), add one line: "December is not
   reflected yet (ref month November)".
3. The first 10 rows **in the user's list order** (`input_row`), unreturned ones included. The table always starts with
   `row · keyword · returned (spelling queried)`; then pick the value columns that fit the question:

| Question | Columns |
|---|---|
| Size ("market size", "search volume", "monthly average") | keyword · 12-month sum · monthly average (`avg_12m`) · Google/Naver · label |
| Recent average ("monthly average of the last 3 months") | keyword · `avg_3m` (engine named: `sum_3m_gg/nv ÷ 3`) · `sum_3m` · label |
| Trend ("vs last year", "trend") | keyword · last 3-month sum · same 3 months last year · change (last month excluded) · 12-month change (`yoy_12m`) · label. **Each change column header names its window** from `summary.json` `yoy_windows` (e.g. `전년 대비 3개월 (2026-08~10, 마지막 달 제외)` · `전년 대비 12개월 (2025-12~2026-11)`) |
| Engine named ("on Naver", "Google only") | that engine's columns only: `vol_12m_nv`·`avg_12m_nv`·`sum_3m_nv`·`yoy_3m_nv` etc. · label |
| Custom period ("Jan–Aug vs last year") | keyword · `custom_sum` · `custom_sum_prev_year` · `custom_yoy` · `custom_status` · label |
| Season ("when does it rise") | 12-month table (or the requested period) · peak month · 48-month season (`season_peak_month`·`season_repeat`·`season_pattern`) · label |
| Hypothesis ("is it falling?") | monthly table per group · change vs last year · group sum · label. Say yes or no with numbers only; never give a cause |
| Gender · age | keyword · female/male % · age band % · label |
| Spacing or spelling | request → response matching table, unreturned list |

   Then **one line on what to paste**: "For a deck, use the «장표용» sheet of table.xlsx (= `deck.csv`): input order, returned or
   not, and every column header names its months. «요약» is a one-page Korean summary with a monthly trend chart; «전체 지표» has all
   ~60 calculated columns for checking." If the user asked about
   one thing (e.g. the 12-month total), name those columns: "paste `12개월 합 (2025-12~2026-11)` and `비고`".
4. Give everything else as files: `out/table.xlsx` (sheets 요약 · 장표용 · 월별 · 전체 지표 · 월별_엔진 · 매칭 · 그룹 · 동기간 · 정보 ·
   열 설명 — «그룹» only with group input or automatic variant groups, «동기간» only when a same-period comparison was asked) and the CSVs. If the user
   asks to fill their own Excel, copy `table.csv` values into the right column of their file and say how many cells were filled
   and which keywords could not be filled (unreturned).
5. Last line: "Search volume is monthly; the ref month is {ref}." + the comparison window actually shown ("comparison uses the 3
   months excluding the last month — {ref} may not be fully counted yet" · "Jan–Aug vs Jan–Aug last year" etc.). The observation period of each value is in `period_note`.
   **Never write a change for a window other than the one in `yoy_windows`** — a 12-month change in prose is `yoy_12m`, which
   covers exactly the 12 months in the table.
6. **Follow-ups in the same conversation** ("monthly average too", "make it Jul–Sep", "Naver only", "change the columns") with the
   same list and market **do not fetch again** — rerun `build_table.py` on the `merged.json` you already have (no buying the same
   month twice). Fetch again only when the list, market or data type (`all`) changes; the cache (`mcp_cache.py lookup`) also
   catches an identical batch.

Requests that overlap a report skill (season analysis, hypothesis check) are still answered with these tables, not a report.
If a deeper analysis is needed, name the report skill in one closing line.

## Execution — regular mode

### Storage (nothing is stored on a server)

The scripts do not know where files are stored — `diff_previous.py --store <work folder>` reads and writes only that folder.
Fetching and uploading are done by you, in this order.

| Rank | Location | How | Platforms |
|---|---|---|---|
| 1 (D) | User's Drive `ListeningMind 정기갱신/<name>/` | Download the folder's files into the work folder with the Drive connector («files to fetch» below); at the end upload only the new files the command lists on its «올릴 파일:» line | Claude (chat · desktop schedule without a folder · cloud schedule), ChatGPT (if Drive write works), Antigravity (if a Drive MCP is present). Only this + a cloud schedule runs while the computer is off |
| 2 (B) | Local folder `ListeningMind 정기갱신/<name>/` | Use that folder as `--store` | Claude desktop (choosing a folder turns on «Require this computer» and runs here), ChatGPT desktop (local project schedule), Antigravity (app automation). **In every case the computer must be awake and the app running at the scheduled time** |
| 3 (C) | In the conversation | A ChatGPT in-conversation scheduled task reads the previous result from context. Leave the last `table.csv` in the chat and rebuild it as a file next run | ChatGPT — only when Drive write does not work. Not for lists over 100 [가정] |

Platform defaults (draft before the 2026-12-24 platform tests): Claude → D, ChatGPT → D (else C), Antigravity → B. Update this
table when test results come in. Rule: a local folder (B) needs the computer and app on at that time on every platform. To run with
the computer off, use Drive (D) + a cloud schedule. Platform evidence: `references/platform-schedules.md`.

### File rules — never overwrite (D and B)

The Drive connector's `update_file` changes metadata only (title · description · folder · lock), **not content.** Content can only
be written by creating a new file with `create_file`. Uploading the same name again piles up same-name files (the 12/24 test left two
`run_log.csv`). So **a file once written is never edited; only new files with names that do not collide are made.** The local
folder (B) uses the same rule (the scripts know one rule only).

| File | Name | When reading |
|---|---|---|
| Registered list | `watchlist_YYYYMMDD-HHMM.csv` (keyword,group) — a new file on every change | The latest name is the current list |
| Snapshot | `snapshot_YYYY-MM.csv` — a rerun in the same month: `snapshot_YYYY-MM_r2.csv`, `_r3` … | The latest of that month (compare numbers: `_r10` > `_r2`) |
| Changes | `changes_YYYY-MM.csv` (same suffix rule) | The latest of that month |
| Run log | `run_log_YYYYMMDD-HHMM.csv` — one new file per command with only that line; same minute: `_2`, `_3` … | Join every `run_log_*` in the folder by name. Resuming also reads the last line of the joined log |
| Settings | `settings_YYYYMMDD-HHMM.csv` (key,value) — market `gl` · data type · group kinds (`group_kind:<name>`) · thresholds · cadence. A new file on every change | The latest name |

- Old names (`watchlist.csv`·`run_log.csv`) in the folder are read as the earliest and joined. They are never written again.
- Every command ends with `올릴 파일: …` (files to upload). **Upload only those, as new files.** Never re-upload downloaded files.
- **Uploading CSV to Drive**: `create_file` must have `disableConversionToGoogleType: true` and `contentMimeType: "text/csv"`.
  Without them the file turns into a Google Sheet and the next run cannot read it as CSV. Set the folder with `parentId`.
- **No clean-up**: a regular run never trashes (`trash_file`) or renames (`update_file`). An unattended run can stall on an approval,
  and connectors can usually change only files they made. If the user wants to tidy up, do it only in a chat with a person present.

**Files to fetch (D)**: from the registration folder, the latest of `watchlist_*`·`watchlist.csv`, the latest `settings_*`, the
latest month's `snapshot_*` (the latest `_rN` of that month) and the month before (for unreturned streaks), and every `run_log*`.
- Save each file in the work folder under its Drive name.
- If Drive has several files with one name (two `run_log.csv` left by an old version, a `watchlist_….csv` the user re-uploaded):
  - `run_log` — download all. From the second on add `_dup2`, `_dup3` … before `.csv` (e.g. `run_log_dup2.csv`). The script joins
    them right after the original.
  - other files — download only the one with the latest `modifiedTime` and say in the summary "used the latest-modified of n
    same-name files (YYYY-MM-DD HH:MM)".

### ① First registration (a person, in chat)

1. Produce the table in one-off mode.
2. On "update this every month" / "keep this list", confirm **name · market · storage (D·B·C) · change thresholds (default below) ·
   schedule or not (default: no schedule) · long CSV or not (default: no)** — all at once. A schedule is an option, not the
   default: most users rerun a list when they need it, and the two customers who rerun on a cycle load the numbers into their own
   systems. With no schedule the user just says "update my registered list" and ② runs with a person present.
3. Register: `python3 {SKILL_DIR}/scripts/diff_previous.py register --store <work folder> --name <name> --table out/table.csv --request request.json --calls <calls> --credits <sum of cost_detail> [--no-schedule] [--long-csv] [--th-12m 0.10 --th-yoy 0.20 --surge 0.50]`
   → `watchlist_<time>.csv`·`settings_<time>.csv` (market · data type · group kinds · thresholds · schedule · long_csv)·`snapshot_<ref month>.csv`·`run_log_<time>.csv`.
   - `--no-schedule`: no scheduled task; the estimate is per run (one run a month).
   - `--long-csv`: each new month also writes `long_<ref month>.csv` — one line per keyword × engine × month (`name, gl, ref_month,
     queried_at, keyword, group, engine, month, value, missing_reason, label`), the shape a data warehouse (BigQuery etc.) loads as
     is. Offer it when the user says they load the numbers into their own system. Change later with `settings --long-csv 1|0`.
   Upload the «올릴 파일» to storage. Show the printed «견적» (per run · per month) to the user as is.
   **Change thresholds (defaults and why)** `[가정]`: 12-month sum change ±10% or more, or a change of ±20%p or more in the 3-month
   change vs last year (both past the base gate) → «늘어남·줄어듦» (up · down); below that → «변화 작음» (small change).
   On a measured 1,000 keywords (ref month 2026-11), the month-to-month |Δ| of the 12-month sum had 80th percentile 8.9% and 90th
   19.6%; the change of the 3-month change had 80th 15.8%p and 90th 27.7%p — these values flag about the top 20% (v0.1.x without
   thresholds flagged 95%). «새 급등» (new surge) = the 3-month change vs last year crosses +50% for the first time. To change:
   `diff_previous.py settings --store <folder> --th-12m 0.15` (a new settings file).
4. **Only if the user wants a schedule**: create the scheduled task — «Register the schedule» below. The scheduled prompt runs
   without the skill and does not write the long CSV; if both are wanted, say that the long CSV comes only from runs with the skill.
5. If there is a schedule, tell the user to set the ListeningMind and Drive connector approvals to «Always allow». With «Always ask» an unattended run does
   not finish properly (Claude: waits or ends without that tool · ChatGPT web: pauses · local runs: auto-denied, fails). Data is
   monthly, so even a weekly run changes numbers once a month.

### Register the schedule — the prompt must stand on its own

There is no guarantee this skill exists where the scheduled task runs.

| Schedule type | Runs on | Computer or app off | Skill | Storage |
|---|---|---|---|---|
| Claude desktop schedule — no folder | cloud | still runs | skills uploaded to the claude.ai account (passed 12/24) | D (connectors · account files) |
| Claude desktop schedule — with a folder («Require this computer» turns on) · Code tab local schedule | this computer | does not run (app open · awake). The Code tab catches up one missed run within the last 7 days | account skills / Code tab `~/.claude/skills/` | B |
| Claude cloud schedule (web) | cloud | still runs | skills committed to the repository. Account skills `[확인 안 됨]` (not confirmed) | D. No local folder |
| ChatGPT web schedule | cloud | still runs | a skill installed only on the Mac cannot be used (12/24 — short prompt failed). Workspace and plugin skills are possible per the docs `[예약 실행에서 확인 안 됨]` | D (else C) |
| ChatGPT desktop schedule (local project, formerly Codex automations) | this computer | does not run (app running · computer on) | local skills | B. Actions that need approval fail |
| Antigravity app `/automation` | this computer | does not run (app · computer on) | local skills | B. Actions that need approval are auto-denied |
| Antigravity web cloud automation (Remote Agents, AI Pro · Ultra etc.) | cloud | still runs | uploaded personal skills · repository skills | D. No local folder |

Evidence URLs, dates and why some items are «not confirmed»: `references/platform-schedules.md`.

So **always build the scheduled prompt from `references/schedule-prompt-template.md`.** Following that prompt alone gives the same
result without the skill (storage URL · ID, first keywords · ref month, approved cost range, file rules, ref-month check, calculation
rules, source labels and summary format are all in it). Use the same prompt for Claude schedules. Write it in the user's language —
the template is English; the Korean version is in the Korean edition of this skill.
- Show the filled prompt to the user and register it only after they confirm. Keep the length the template asks for.
- When registering, say in one line each: if local storage (B) or a local run (folder chosen · desktop local project · Antigravity app)
  was chosen, "the computer and the app must be on at that time"; on every platform, "keep ListeningMind and Drive connector
  approvals on «Always allow»".
- **If asked to schedule with a short prompt** ("search volume tracker regular mode, schedule registration X") do not paste that
  sentence. Find the Drive folder `ListeningMind 정기갱신/X/`, fill the template from its latest watchlist and snapshot, and register
  the complete prompt. If the folder or snapshot is missing, **do not create the schedule**; say "register the list first (①)" and
  mention similarly named folders if any.
- If an existing schedule uses a short prompt, recommend replacing it with the complete prompt.

### ② Regular run (a scheduled run, or the user asks "update my registered list")

1. Fetch «files to fetch» into the work folder. `python3 {SKILL_DIR}/scripts/diff_previous.py status --store <folder>` shows the
   current list (`watchlist`), the latest snapshot and the last run. If `resume_from` is not «가져오기» (fetch), the last run failed —
   start from that step.
2. Ref-month check: call `keyword_info` (`ads_info`, 2 credits) with the current watchlist's first keyword only, following the
   «MCP call protocol» (cache key: `python3 {SKILL_DIR}/scripts/cache_params.py --probe <keyword> --gl <settings gl> -o params_probe.json`),
   and save the response as `probe.json`.
   `python3 {SKILL_DIR}/scripts/diff_previous.py probe --store <folder> --name <name> --probe probe.json --credits <cost_detail>`
   - exit 10 = no new month → **stop here.** No full fetch, no snapshot. Upload only the «올릴 파일» (one `run_log_<time>.csv`).
     When a person asked for the update, the reply's **first line** is "No new data — the ref month is still {ref} (latest
     snapshot {prev})" (Korean: «새 데이터 없음»), then the 2 credits spent. A scheduled run sends no notice.
3. If new: `python3 {SKILL_DIR}/scripts/diff_previous.py request --store <folder> -o request.json` builds the request from the current
   watchlist and **the market, data type and group kinds in the registered settings** (do not rerun `parse_input.py` without `--gl` —
   it falls back to kr). Then STEP 2–4.
4. `python3 {SKILL_DIR}/scripts/diff_previous.py diff --store <folder> --name <name> --table out/table.csv --monthly out/monthly.csv --calls <n> --credits <sum>`
   → (with long CSV on: `long_<ref month>.csv`) · `changes_<ref month>.csv` (`direction`: 늘어남 · 줄어듦 · 변화 작음 · 변화 없음 · 엇갈림 · 새로 생김 · 사라짐 · 새로 등록 · 미반환 지속 · 비교 불가
   · `change_basis` · `surge` · `unreturned_streak`) · `snapshot_<ref month>.csv` · `run_log_<time>.csv`.
   - exit 11 = the whole table's common ref month equals the latest snapshot (only the probe keyword was a month ahead). No snapshot
     or changes; run_log gets «새 달 아님» — check again next week.
   - **미반환 지속** (unreturned streak) = unreturned last time and this time (`unreturned_streak` 2+). Unreturned for the first time
     = «사라짐» (1). After two in a row, suggest checking the spelling (spacing or typo candidates in `matching.csv` `possible_match`).
5. Upload the «올릴 파일» as new files and leave a 3–5 line summary: ref month, number up/down (with the thresholds), the 3 keywords
   with the biggest change (12-month sum change), new surges, unreturned streaks.

**Testing regular mode without a schedule**: put the previous run's files (watchlist · settings · snapshot · run_log) into a local
folder and run ② once with that folder as `--store` (storage B). This is how a regular run is checked before any schedule exists.

### ③ Changing the list

- Add or remove in chat: `python3 {SKILL_DIR}/scripts/diff_previous.py watchlist --store <folder> --add 쑥,두릅 [--group 4월] --remove 참두립`
  (replace the whole list with `--file new_list.csv`) → a new `watchlist_<time>.csv` built from the current list. Older list files
  stay. Upload the «올릴 파일».
- If the user edits it: "save the edited list under a **new name** (`watchlist_YYYYMMDD-HHMM.csv`, the current time) in the same
  folder". The latest name becomes the current list. If they re-uploaded under the same name, use the latest `modifiedTime` per
  «files to fetch» and say so.
- New keywords show as «새로 등록» (newly registered) in the next comparison and are compared from then on.

### ④ Failure

If a run stops (login expired · waiting for approval · not enough Lima etc.), make no snapshot.
Record it with `python3 {SKILL_DIR}/scripts/diff_previous.py fail --store <folder> --name <name> --step "전체 조회" --note "<the tool's reason>"`
and upload the «올릴 파일» (`run_log_<time>.csv`). The next run starts from `status`'s `resume_from` — `status` reads the last line
of all `run_log_*` joined by name. If the Drive upload itself failed, that run's new files are only in the work folder; the next run
rebuilds from the same step (if a same-month snapshot was already uploaded, an `_r2` is added and the latest is used).

## Execution — verify mode

1. Extract the numeric claims from the document or deck text into `claims.json`: `{"id", "text", "keyword", "metric", "value",
   "period": {"from", "to"}, "gl", "engine", "unit"}`.
   **Fix the period, market, engine and unit of every claim** — if the document does not say, ask the user; never fill them by
   guessing (an empty one makes the script return «확인 불가», cannot verify).
   `metric`: `vol_12m` (annual · last year) · `avg_12m`·`avg_6m`·`avg_3m` (monthly average) · `sum_6m`·`sum_3m` · `yoy_3m`
   (default change vs last year) · `yoy_3m_incl_last` · `yoy_6m` · `yoy_12m` · `peak_month_12m` · for a custom period
   `custom_sum`·`custom_avg`·`custom_yoy` (STEP 1 with `--from/--to`).
   `engine`: `total`·`gg`·`nv` (Korea only). `unit`: volume `건` · ratio `%` · peak `월`. "doubled" = `yoy_3m` 1.0,
   "up 20%" = 0.2, "flat" = 0.
   Claims that are not about search volume (sales · revenue · rank · share) go into the list too (→ judged «cannot verify»).
2. **Show the extracted list to the user and get confirmation.** Ask when the keyword or period could be read two ways.
3. Run one-off STEP 1–4 on the claims' keywords.
4. `python3 {SKILL_DIR}/scripts/verify_claims.py claims.json --table out/table.csv -o verdicts.csv`
5. One line per claim: verdict · evidence number · period · market · engine · query date · source label. Tolerances `[가정]`:
   - volume: within ±10% of the claim. **0 vs 0 matches; a claim of 0 vs a positive value differs, with the absolute difference**
     (no ratio, no infinity).
   - change vs last year: **same direction and within 5%p** (a fixed 5%p — never mixed with a relative tolerance). A "flat" claim
     matches when the actual value is within ±5%p.
   - **Cannot verify**: a missing month in the window (never judged on a partial sum) · base too small · unreturned · two or more
     candidate rows · the claim's period differs from the table metric's period · market, engine or unit mismatch or missing.
     If it cannot be verified because the period differs, show `latest_value` (the value at the current ref month) and suggest
     "update the deck with this value, or query the claim's period again (`--from/--to`)".
   Sales are never judged from search data.

## Output

`out/table.csv` — one row per keyword (wide). **The first 20 columns are the table layout `svt-table/v2`** (`build_table.py`
`CORE_COLS`) — the same columns and order as the regular-mode snapshot and the scheduled-run template.
Meaning and calculation of every column: `references/metrics-schema.md` «this skill's output columns»; arithmetic:
`references/metrics.json`.

| Group | Columns |
|---|---|
| Layout (first 20) | `keyword` · `group` · `requested_as` · `match_status` · `canonical` · `gl` · `ref_month` · `queried_at` · `vol_12m` · `vol_12m_gg` · `vol_12m_nv` · `avg_12m` · `sum_3m` · `avg_3m` · `yoy_3m` · `status` · `peak_month_12m` · `missing_reason` · `label` · `table_schema` |
| Matching · duplicates | `lag_months` · `rep_keyword` · `dup_of` · `possible_match` · `similar_to` · `retry_query` (spelling that found it in the STEP 3.5 retry · for unreturned rows, the spellings tried) · `input_row` (line in the user's list, 1 = first · empty for extra returns; the table is in this order) |
| 12 · 6 months | `vol_12m_missing_months` · `valid_months_12m` · `avg_12m_gg` · `avg_12m_nv` · `sum_6m` · `sum_6m_gg` · `sum_6m_nv` · `avg_6m` |
| 3 months | `sum_3m_gg` · `sum_3m_nv` · `sum_3m_prev_year` · `yoy_3m_incl_last` · `status_incl_last` · `sum_3m_ex_last` · `avg_3m_ex_last` · `sum_3m_ex_last_prev_year` · `yoy_3m_gg` · `status_gg` · `yoy_3m_nv` · `status_nv` |
| Long windows · season | `yoy_6m` · `yoy_12m` · `peak_month_48m` · `season_peak_month` · `season_peak_by_year` · `season_repeat` · `season_pattern` · `valid_months_48m` |
| Checks · groups | `last_month_flag` · `missing_months_total` · `api_volume_total` · `group_low` · `group_high` · `period_note` (observation period sentence) |
| Custom period (only with `--from/--to`) | `custom_from` · `custom_to` · `custom_months` · `custom_sum` · `custom_avg` · `custom_sum_gg` · `custom_sum_nv` · `custom_sum_prev_year` · `custom_yoy` · `custom_status` |
| Gender · age (only with `all`) | `demo_female_pct` · `demo_male_pct` · `demo_age0_12_pct` … `demo_age50plus_pct` |

`out/monthly.csv` (same as the xlsx «월별_엔진» sheet) — long format. **The first six columns are the common columns `keyword, engine,
ref_month, queried_at, value, missing_reason`**, then `month, gl, group, label`. `engine` is `total` (sum) · `gg` (Google) · `nv`
(Naver, Korea only). Requested months after the ref month have an empty `value` and `missing_reason` «미반영»; an unreturned keyword
has one line («미반환»). The xlsx «월별» sheet is wide (keyword × month; unreflected months show «미반영»).

`out/deck.csv` (= the xlsx «장표용» sheet, the second sheet · the first is the Korean «요약») — the deck table: `행` (input row) · `키워드` (as requested) · `반환 여부`
(반환 · 반환(띄어쓰기 다름) · 재조회로 찾음 · 미반환(0건이 아님) · 추가 반환) · `조회 표기` (the spelling the data came under, or the
spellings tried) · `그룹` (with groups) · `12개월 합 (YYYY-MM~MM)` · `순위 (12개월 합)` · `월평균 (12개월)` · Google/Naver 12 months and `네이버 비중` (Korea) · `전년 12개월 합` · `3개월 합` ·
`전년 같은 3개월` · `전년 대비 3개월 (… · 마지막 달 YYYY-MM 제외)` · `전년 대비 12개월 (… vs …)` · `정점 월 (12개월)` · `계절 반복 (4년 정점 월)` · custom-period
columns (with `--from/--to`) · `비고` (label and missing months). **Every header carries its months**; changes are written as
`+29.9%` or the reason they are empty (기저 부족 · 계산 불가). The xlsx sheet ends with a source line (ref month · query date ·
source · why the last month is left out of the 3-month change); `summary.json` `deck_columns`·`deck_note` hold the same.

`out/table.xlsx` — the human edition, all in Korean: «요약» (answer · interpretation — trend, peak, Google/Naver, computed by the
script · key numbers with rank, Naver share and season repeat · period comparison · 4-year yearly totals · implications · data basis ·
missing-data notes · 48-month trend chart) · «장표용» · «월별» · «연도별» (four 12-month windows, change each year, 4-year direction) ·
«월별_48개월» · «전체 지표» (= `table.csv`) · «월별_엔진» · «매칭» · [«그룹»] · [«동기간»] ·
[«광고 지표» with `--ads`] · «정보» · «열 설명» (Korean header ↔ CSV code ↔ meaning). English column codes appear only in the CSVs and «열 설명». Blank cells are
never filled with 0 — in the chart too (gaps). Details: `references/metrics-schema.md` «table.xlsx sheets».

Other files: `matching.csv` (requested, response_keyword, match_status, retry_query, possible_match, similar_to) · `groups.csv` (group,
group_type, members, n_rows, vol_12m_low, vol_12m_high, basis, excluded_missing, unreturned, label) · `same_period.csv` (per-year
sums of the same month range `sum_YYYY`·`status_YYYY`·`yoy_last_year`) · `summary.json` (header · match counts ·
`unreflected_months` · `period_note` · `yoy_windows` · `retry` · `previous_ref_month` · `new_data` · `deck_columns` · `deck_note` · `cost_detail`) · `table.xlsx`.
Regular mode (names per «file rules»): `changes_YYYY-MM[_rN].csv` (keyword, requested, group, gl, prev_ref_month, ref_month,
prev_vol_12m, vol_12m, delta_vol_12m, delta_pct_vol_12m, direction, change_basis, prev_yoy_3m, yoy_3m, delta_yoy_3m, surge,
unreturned_streak, thresholds, label) · `snapshot_YYYY-MM[_rN].csv` · (optional) `long_YYYY-MM[_rN].csv` · `watchlist_YYYYMMDD-HHMM.csv` · `settings_YYYYMMDD-HHMM.csv`
· `run_log_YYYYMMDD-HHMM[_N].csv` (run_at, name, step, result, prev_ref_month, ref_month, calls, credits, note).
Verify mode: `verdicts.csv` (id, text, keyword, matched_keyword, metric, metric_name, gl, engine, unit, claim_period, period, claimed,
observed, diff, verdict, reason, latest_value, ref_month, queried_at, label).

Produce the files themselves and give the user their **full paths** in the last reply (`table.xlsx`·`deck.csv`·`table.csv`; regular mode `changes_*.csv`; verify mode `verdicts.csv`). Do not stop at a plan.

## 4-Label

| Label | In this skill |
|---|---|
| `[실제 데이터]` (actual data) | Monthly values from keyword_info and their sums and changes (fixed arithmetic). Gender and age shares as returned |
| `[추정]` (estimate) | Same-series duplicates (`dup_of`), lower/upper bounds of spelling variants and same-thing groups, `possible_match` candidates for extra returns |
| `[가정]` (assumption) | Proportional gates for 6 · 12 months and custom periods, the 70% last-month ratio rule, verify tolerances ±10% · fixed 5%p, similarity 0.8, MCP price (2 per call), regular thresholds 10% · 20%p · surge 50%, season repeat rule (same peak month among four 12-month windows) |
| `[데이터 공백]` (data gap) | Unreturned keywords, values that cannot be computed because of missing months, Google/Naver cells in markets without engine columns, changes left empty for a small base, unrecorded cost |

## Limits

- Search volume is **monthly** and about one month behind. There is no weekly or daily volume. Even a weekly regular run changes
  numbers once a month.
- Search ≠ purchase. Sales, revenue and rank claims are not judged.
- US and Japan values are Google volumes rounded by Google to steps (e.g. 135,000), so small changes do not show. There are no
  engine columns (Google · Naver) there.
- Responses differ from requests (spacing variants · unreturned · extra returns · exact duplicate rows). On a measured 1,000
  keywords, 8.6% were unreturned and 41 rows were extra returns.
- `possible_match` is only a string-similarity candidate. Merging needs a person.
- Causes (news · competitors · campaigns) are not stated.
- Gender and age are one snapshot at query time — no trend or change vs last year by age.
- There is no mobile/PC split in the response.
- Season judgement covers only 4 years (48 months), so «매년 반복» (repeats every year) is 4 observations. A peak that drifts a
  month each year can look like «대체로 반복» or «반복 없음».

## Report

This skill makes no report — it gives tables (CSV · xlsx) and a chat summary only. Reports belong to other skills.

## MCP call protocol

### Discover SKILL_DIR (at the top of every Bash command)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.agents/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name __SKILL_NAME__ 2>/dev/null \
    | grep -v '\.trash' | head -1)
[ -z "$SKILL_DIR" ] && echo "❌ skill path not found" >&2
echo "SKILL_DIR=$SKILL_DIR"
```

Install paths differ per host. If it comes back empty, use the directory this SKILL.md sits in (where `references/` and `scripts/`
are). Never hardcode a `cd`. `{SKILL_DIR}` in this document means that path.

### 3 steps per call (no exceptions)

Every `keyword_info` call — batches in STEP 2 and the regular-mode probe alike — follows three steps. The cache is not automatic:
the LLM makes MCP calls, not code. **Never skip ① or ③** — a repeated call is a repeated charge.

```bash
# ① before the call · hit = exit 0 (the file is already there, skip the call) · miss = exit 2
python3 {SKILL_DIR}/scripts/mcp_cache.py lookup keyword_info --params-file params_N.json --out part_N.json
# ② on a miss · call the tool (download_url), save the file with fetch_download.py (sha256 checked)
# ③ after saving · put it in the cache so the next lookup finds it
python3 {SKILL_DIR}/scripts/mcp_cache.py store keyword_info --params-file params_N.json --file part_N.json --expect <item_count>
```

The parameters must be **identical** in ① and ③ — that is why they live in a file made by `cache_params.py`. Leave `user_query`,
`is_skills`, `skill_desc` and `response_format` out of the params file — they are not part of the cache key. The cache is per
conversation (the host's session id); with no session env it is skipped and every call goes out.

### user_query · record what the user asked

The MCP tools accept `user_query` — it records **what the user asked** alongside the call.
Send the user's message **verbatim** (no translation, summary or rewording), on every call.
If the message contains personal data — phone numbers, email addresses,
ID / card / account numbers, etc. — stop, and ask the user to send the request again without it.

```json
"user_query": "<the user's message, verbatim>"
```

> It is not attached automatically and is not part of the cache key — do not put it in
> `mcp_cache.py --params`.

### is_skills · mark the call as a skill call

The MCP tools accept `is_skills` — it tells the platform the call **comes from a skill**, not a plain prompt.
It defaults to `false`, so send it **as `true`**, on every call:

```json
"is_skills": true
```

> It is not attached automatically and is not part of the cache key — do not put it in
> `mcp_cache.py --params`.

### skill_desc · record which skill and version made the call

The MCP tools accept `skill_desc` — it tells the platform **which skill and version** made the call.
Send this object **as is** (a JSON object, not a string), next to `"is_skills": true`, on every call:

```json
"skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}
```

> It is not attached automatically and is not part of the cache key — do not put it in
> `mcp_cache.py --params`.

### Saving responses — `response_format: "download_url"` and sha256

Always ask for `download_url` and save the file at once with `fetch_download.py` (it refuses a file whose sha256 or size differs).
Putting a 1,000-row response into the conversation uses up the context. Downloading the same URL again costs nothing.

### Same call twice is not allowed

Check the cache before every call and store the response after it. `--params` (here `--params-file`) must be identical in both.
Never summarize or trim a response before storing it. Within one conversation, follow-up questions reuse `merged.json` (STEP 6.6).

### One call at a time

Make calls one after another, never in parallel. On `Too Many Requests`, wait a little and retry the same call once; report any
other failure reason as the tool gave it.

## Don'ts

- Do not invent numbers. Use only values returned by the data tools.
- Do not state a conclusion the data does not support. Never give a cause for a change.
- Do not proceed with truncated data — if a response is short, redo the call.
- Do not ask for an API key, and do not look for one.
- Do not add keywords the user did not give (no keyword expansion) and do not "fix" typos before querying. The STEP 3.5 retry
  is not expansion: it asks once more for an **unreturned** keyword in other spellings of the same word, and the table keeps the
  requested keyword with the spelling that found it.
- Do not add a missing month as 0 and do not give partial sums.
- Do not use the response's `volume_trend`.
- Do not overwrite, rename or trash files in the regular-mode storage.
- Do not paste a short sentence as a scheduled prompt — always the complete template.
