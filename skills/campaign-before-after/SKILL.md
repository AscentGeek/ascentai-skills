---
name: lm-campaign-before-after
description: >-
  Compares search volume before and after a campaign, model, collab, ad or launch (ListeningMind keyword_info) and lists
  issues recorded in the same weeks (trend_finder), never as causes. With no date it looks the date up on the web, else
  asks once; the event month is kept out of the post window and seasonal windows are judged against the same months of past
  years. Use for "campaign before and after", "why did it jump in August", "캠페인 전후 비교", "모델 기용 전후 검색량",
  "출시 전후 검색 반응", 「キャンペーン前後比較」. Not for why search fell (lm-search-demand-report), issues with no event
  (lm-trend-issue-report), volume tables or regular list updates (lm-search-volume-tracker), daily or weekly effects.
allowed-tools: Bash, Read, Write, WebSearch, WebFetch, keyword_info, trend_finder
metadata:
  author: AscentKorea
  category: analysis
  tags: campaign, before and after, search response, search volume, spike, issue timing, seasonality
---

# lm-campaign-before-after — campaign before/after search response

A customer names an event — a model or ambassador, a collaboration, an ad, a new product, a relaunch — and maybe its date.
This skill returns one table of the **search response before and after** it for the brand, the brand+event keyword, the
product, competitors and the category, a monthly table with the windows marked, and the issues recorded in the same weeks as
**timing-matched candidates, never causes**.

| Mode | When | What you give back |
|---|---|---|
| Date given | "the ad ran from Jul 24", "model hired in May" | Before/after table: 3 months before vs 3 months after (the event month on its own unless it started on the 1st), same months last year, the same windows in past years, excess vs category + issues around the month |
| No date | "before and after hiring the model" | The date **looked up on the web** (news, official page) when the host can search; else **ask once** before any call. Only when nobody can answer (a scheduled or batch run) is the month estimated from the data — and marked «estimated month» |
| Spike check | "why did it jump in August?", "it surged recently" | Spike months (value ÷ median of the previous 12 months) + a one-month check table + issues around the spike month |
| Too early | the first month after the event is not in the data yet ("the banner started 2 weeks ago") | One answer at once: this data cannot judge it yet (monthly, about one month behind) and from when it can. No call |

**Not done here**: why search *fell* (use lm-search-demand-report), "what issues are around X lately" with no event (use
lm-trend-issue-report), plain volume tables or regular updates of a keyword list (use lm-search-volume-tracker), keyword
expansion, sales or ad-spend effect, **daily or weekly effects and social mentions** (this data is monthly search volume),
scheduled follow-up runs. A one-month check of a drop is given as a table only — no cause sentence.

Rules that hold everywhere in this skill:

- **Never state a cause.** Issues are "recorded in the same weeks" `[estimate]`. A model, ad or broadcast the user mentions is
  "user-provided information", not confirmed by data. The table is the **search response** before and after — never call it
  the campaign's "effect".
- **Do not invent numbers.** Use only values returned by `keyword_info` and values computed from them by the scripts.
- **Never date the event from the data while someone can answer.** Find the date on the web or ask. A month read off a
  rising curve is the curve, not the event (measured: a relaunch dated 2026-01 from the brand's rise was 2026-04-17).
- **Ask at most once, and only when you cannot go on** — before any call, everything in one question: no brand or product
  (only category words such as "highball", "matcha latte"), and/or no date that the web gave you. If the first message names
  a brand (or product) and a date, do not ask anything.
- **Small runs do not wait for approval.** Show the estimate in the reply and go on in the same turn. Ask before calling only
  when the estimate is above 20 Lima (it never is with the default plan).
- **Look up what the answer needs.** Being careful is not a reason to skip a lookup: retry an unreturned product once
  (STEP 3.5) and fetch the issue pages (STEP 4).
- **No API key.** Data comes only through the ListeningMind MCP connector. Never ask for an API key and never look for one.
- **Personal data stops the run.** If the request contains personal data (phone numbers, email addresses, ID / card / account
  numbers), stop before any MCP call and ask the user to send it again without that part.
- Answer in the user's language, from the first line — never show this document's rule lines, step names or script
  messages (e.g. "decision: ask_user") to the user. Script outputs are **English codes** (`low_base`, `new_entry`, `seasonal`, `brand_related` …) —
  keep them in files and translate them in the reply (code list: `references/metrics-schema.md`). The script lines
  `first_line` · `table_title` · `event_line` · `estimated_line` · `multi_event_line` · `not_judgeable_line` · `confirm_line`
  are already in the user's language (`--lang`) — copy them as they are.
- **When you stop** (personal data, no brand, refusal, connector missing, too early), the reply starts with the user-language
  message itself. Never write a sentence — in English or any language — saying which rule applies or that you are stopping "per the rule".

## Prerequisites

- **The ListeningMind MCP connector must be connected.** Data comes only from `keyword_info` · `trend_finder`. Never use another
  source for numbers and never invent them. Do not ask for an API key or look for one in environment variables or `.env`.
- A web search tool is used **only to find the event date** (STEP 0). Without one, ask the user for the date.
- python3 (standard library only). No pip install needed — `scripts/xlsx_lite.py` writes xlsx without openpyxl.
- If an MCP tool call fails with "tool not found", the connector is not connected → ask the user to connect it and stop.

## Inputs (read them from the first message)

| Input | Required | Note |
|---|---|---|
| Brand or product | yes | A campaign belongs to a brand. Category words alone are not a brand: before/after with only category words → ask once and stop, before any call. A spike check may run on keywords alone. Brand aliases (another spelling) go to `--alias` |
| Event | no | Model · ambassador · collaboration partner · ad · campaign word → `--event` (queried as "brand event"). A product → `--product`; add `--launch` when the event *is* that product's launch or relaunch |
| Date | yes for before/after | Day if known (`--base 2026-10-24`). The event month is in the post window only when the event started on the 1st. With no date: web search, else ask (STEP 0) |
| Other dates of the same event | no | Preview · opening · exhibition · pop-up → `--extra-event YYYY-MM-DD:label` (see «Several dates») |
| Campaign end | no | Marks the campaign months in the monthly table |
| Competitors | no | Same table |
| Category word | recommended | The baseline for excess change and the seasonal check. If none is given, add **one** obvious category word yourself with `--category-suggested` and say so in the reply — do not ask |
| Market · engine | default kr · total | kr · jp · us. "on Naver" → read the `_nv` columns (Korea only) |

## Data contract

Follows `references/data-contract.md` (keyword_info and trend_finder parts of the shared ListeningMind data contract, v1.6,
with the campaign reading rules of the data-reading guide in §8).

| Trap | Where | Status |
|---|---|---|
| T1 ref month · lag header | STEP 3 `summary.json` header · `first_line` | handled |
| T3 do not use volume_trend; compute windows from monthly_volume | STEP 3 | handled |
| T4 base gate (3-month sum < 3,000) | STEP 3 `low_base` | handled |
| T5 spelling variants · same-series duplicates · unreturned spellings | STEP 3 `spelling_match` · `dup_of` · STEP 3.5 `retry_match` | handled |
| T6 missing months (`nv_code:1`, no `total`) are not 0 | STEP 3 `na` · `missing_reason` | handled |
| Event month half before, half after | STEP 1 · 3 `event_in_post` · `event_line` | handled |
| Pre window in a peak or off season | STEP 3 `lift_vs_past_pp` · `own_past_years_shift` | handled |
| Issue index: last 365 days only, from 2025-05-26 | STEP 4 `out_of_range` → no call | handled |

## Connector and credits

| Connector | Use | Calls per question |
|---|---|---|
| `keyword_info` (`ads_info`) | 48 months of monthly volume for every keyword in the plan | 1 (up to 1,000 keywords) + at most 1 retry for unreturned keywords |
| `trend_finder` | issues recorded around the event month, sorted by date | 0 (month older than the index) · 1–3 pages |

**Estimate (measured 2026-12-28)**: every call returned `cost_detail.total_cost` 2 — `keyword_info` with 5 keywords (with and
without `is_skills`), `trend_finder` with limit 30 and limit 100. So **Lima ≈ 2 × (1 + retry 0–1 + trend_finder pages)** = 2
(old month, nothing unreturned) to 10. Some accounts have billed `keyword_info` per keyword (5 keywords → 5); `plan_queries.py`
prints that upper bound too. Read each response's `cost_detail.total_cost`; if it differs from the estimate, say so in the reply.
A web search for the date costs no Lima.

## Bundled files

| File | What it does | Used in |
|---|---|---|
| `scripts/workdir.py` | Prints a new work folder the user can download from | start |
| `scripts/plan_queries.py` | Query list with roles, event month and post start, `not_judgeable` stop, the keyword_info cache key `params_kw.json`, issue window, estimate | STEP 1 |
| `scripts/mcp_cache.py` | Per-conversation response cache (lookup before a call, store after) — the kit file, unchanged | STEP 2 |
| `scripts/tf_cache.py` | The same cache for trend_finder pages (reuses `mcp_cache.py`; the kit file lists only five tools) | STEP 4 |
| `scripts/fetch_download.py` | Downloads the `download_url` file and checks sha256 and size | STEP 2 · 3.5 · 4 |
| `scripts/merge_responses.py` | Puts the download(s) (bare arrays) and their meta (cost) into one `merged.json` — the retry part last | STEP 2 · 3.5 |
| `scripts/before_after.py` | Matching · before/after · past-years windows · seasonal flags · candidates · spikes · one-month check · customer table · reply lines · xlsx | STEP 3 |
| `scripts/retry_variants.py` | Unreturned keywords only: other spellings of the same thing → one retry batch `params_r1.json` | STEP 3.5 |
| `scripts/issue_filter.py` | trend_finder page parameters (date order, from the event month − 1) and the relevance filter | STEP 4 |
| `scripts/xlsx_report.py` | The customer workbook `table.xlsx` in the user's language: Summary first, readable sheets, trend chart · engine-swing check | STEP 3 · 5 |
| `scripts/series_dedup.py` · `xlsx_lite.py` | Shared copies — canonical form, same-series duplicates, xlsx (this skill's copy adds column widths and a line chart) | STEP 3 |
| `references/metrics-schema.md` | Every output column and every code value (with its Korean and Japanese reading) | reply |
| `references/metrics.json` | Source and arithmetic of every number | reading columns |
| `references/data-contract.md` | keyword_info and trend_finder behaviour, traps, labels, limits, campaign reading rules | all steps |

**Work folder**: every command points at `{SKILL_DIR}/scripts/`; inputs and outputs live in `cba_work/<YYYYMMDD-HHMM>/` — a new one
per question — under the folder the user can download from: **`$WORKDIR` if set, else the cloud host's outputs folder when it
exists (claude.ai), else the user's current working directory**. **Never use a system temp folder or a session scratchpad**:
the user keeps `table.xlsx` and the CSVs, and those folders are cleared. The last reply lists every file with its **full path**.

```bash
WORK="$(python3 {SKILL_DIR}/scripts/workdir.py)" && cd "$WORK" && pwd
```

## Execution

### STEP 0 · Read the request

1. Personal data → stop (see rules). A request to invent numbers or to use an API key → refuse, offer the real lookup, no call.
2. Daily, weekly or social-mention requests ("일자별·주차별", "언급량", "the first two weeks"): the **first sentence** says this
   data is monthly search volume, about one month behind, with no daily or weekly values and no social mentions. Then give what
   the monthly data can (the month before vs after, same month last year) — or, if even that is too early, stop (item 5).
3. Pick the mode: a date or month for the event → date given; an event but no date → no date; "why did it jump", "surged
   recently" → spike check (with `--month` if a month is named).
4. **No date (before/after)** — in this order, and never from the data while someone can answer:
   1. If the host has a web search tool, search for the event's date (e.g. `<brand> <model> 광고 공개`, `<brand> <product> 출시일`,
      `<brand> <product> 発売日`). Use a day stated on a dated page (a news article, the brand's own page or press release).
      Run with `--base YYYY-MM-DD --base-basis web_found --base-source <url>` and say in the reply where the date came from.
      Several pages with different dates → take the earliest public one (see «Several dates»).
   2. Nothing found, or no web search: **ask once, before any call** — "When did the campaign start (a day if you know it)?"
      — together with the brand question if that is missing too. Stop and wait.
   3. Only when nobody can answer — the request says not to ask, or it is a scheduled or batch run — run without `--base` and
      with `--non-interactive`: `before_after.py` estimates the month from the data (a combo keyword's first appearance, else
      the strongest spike) and the table title carries «estimated month» (`table_title`). Say it is an estimate, give
      `estimated_line`, and never write it as the real date.
5. **Too early**: the event started in a month whose next month is not in the data yet (today's month − 1 is the last month;
   "2 weeks ago" → today − 14 days). `plan_queries.py` prints `decision: not_judgeable` and exits 5 — reply at once, in the
   user's language, that this data cannot judge it yet (monthly, about one month behind; the data reaches month X; the first
   post month Y can be seen after month Z) and make no call.
6. Before/after with no brand or product → ask once and stop, before any call — also when the only words are category words
   ("highball", "matcha latte", "online shopping"): "Which brand's (or product's) campaign is it?" (add "and when did it start?"
   if no date was found). Do not run the category alone as if it were the brand, and do not pick a brand yourself. A spike check
   ("why did matcha jump?") may run on the keyword alone.
   The reply is that question alone, in the user's language from its first word — no sentence about this rule, the mode or
   what you are about to do, and no other language. Do not write your reasoning as a first line.
   Wrong: `Before/after with only a category word ("하이볼") → ask once and stop.` + the question.
   Right (Korean user): `어느 브랜드(또는 제품)의 하이볼 캠페인인가요?` — and nothing else.

### Several dates for one event

Openings, previews, exhibitions and pop-ups of one campaign (e.g. a brand store's preview, opening and exhibition weeks apart):

- `--base` is the **earliest public date** (announcement, preview, opening — whichever the public could first notice). The
  others go to `--extra-event YYYY-MM-DD:label`; the script refuses a `--base` later than one of them.
- The others are marked in `monthly.csv` (`event_mark`). If one falls in the post window, print `multi_event_line`: the
  months after mix those dates, and **one date's share cannot be split out**.
- Do not make one table per date unless the user asks. If asked, rerun STEP 3 with `--base <that date>` on the same
  `merged.json` (no new call) and say the windows overlap.

### STEP 1 · Plan and estimate

```bash
python3 {SKILL_DIR}/scripts/plan_queries.py --brand 하늘사이다 --event 모델 --category 사이다 --competitor 바다사이다 \
    --base 2026-08-17 --campaign-end 2026-09 --gl kr -o plan.json
python3 {SKILL_DIR}/scripts/plan_queries.py --brand 하늘사이다 --product 제로 --launch --category 사이다 \
    --base 2026-06-03 --base-basis web_found --base-source https://example.com/news -o plan.json      # date found on the web
python3 {SKILL_DIR}/scripts/plan_queries.py --brand 하늘사이다 --event 모델 --category 사이다 --non-interactive -o plan.json  # nobody to ask
python3 {SKILL_DIR}/scripts/plan_queries.py --brand 달빛크림 --mode spike --month 2026-08 --category 수분크림 -o plan.json
```

It prints the windows (`pre … · event month … (reported on its own) · post from …`). Exit 5 = `not_judgeable` (STEP 0 item 5).
Show the printed `estimate:` line (calls · Lima) in one sentence and **go on in the same turn**.

### STEP 2 · Fetch volumes (MCP `keyword_info`) — one call

```bash
# ① cache first · exit 0 = hit (part_kw.json written, skip the call) · exit 2 = miss
python3 {SKILL_DIR}/scripts/mcp_cache.py lookup keyword_info --params-file params_kw.json --out part_kw.json
```

② On a miss, call the tool with exactly the values in `params_kw.json` plus the protocol fields:

```json
{"keywords": ["<exactly as in params_kw.json>"], "gl": "<gl>", "data_type": "ads_info",
 "response_format": "download_url",
 "user_query": "<the user's message, verbatim>", "is_skills": true,
 "skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}}
```

- Download: `python3 {SKILL_DIR}/scripts/fetch_download.py "<browser_download_url>" --sha256 <sha256> --size <size_bytes> -o part_kw.json`
  (if `browser_download_url` fails or expired, use `download_url`).
- Write `meta_kw.json` = `{"cost_detail": {...}, "download": {"sha256", "size_bytes", "item_count"}, "request_at": "..."}` from the
  response body (on a cache hit: `{"cost_detail": {"total_cost": 0, "note": "cache hit"}}`).
- ③ `python3 {SKILL_DIR}/scripts/mcp_cache.py store keyword_info --params-file params_kw.json --file part_kw.json --expect <item_count>`
- `python3 {SKILL_DIR}/scripts/merge_responses.py part_kw.json --request plan.json --meta meta_kw.json -o merged.json`
- If downloads are blocked, call again with `"response_format": "json"` and save the response body as is to `part_kw.json`.

### STEP 3 · Compute

```bash
python3 {SKILL_DIR}/scripts/before_after.py merged.json --plan plan.json --queried-at <today YYYY-MM-DD> --outdir out --xlsx \
    --lang <ko|en|ja — the user's language>
```

Read the `decision:` line:

- `proceed` — the event month is known (`input` · `web_found` · `user_confirmed`, or estimated when nobody can answer). Go on.
  If it printed `retry_needed`, do STEP 3.5 first.
- `ask_user` — no date reached the script while someone can answer (STEP 0 item 4 was skipped): do not read a month off the
  data. Ask once for the start date (the months in `candidates.csv` may be shown as hints), then rerun only this command with
  `--base <date> --base-basis user_confirmed` on the same `merged.json` (no new call).
- `need_date` — nobody can answer and nothing in the data dates the event: give the monthly table and say the start date is needed.
- `not_judgeable` — the post window has no month in the data yet: reply with `first_line` and `not_judgeable_line`; no table.
- `spike_check` — the before/after table is centred on the month asked about, else the strongest spike of the last 12 months
  (`spike`), else the recent month that rose most against its previous 3 months (`recent_rise`). The month asked about is the
  subject itself, so it stays in the post window. Use it with `spikes.csv` (top 5 per keyword, `recent_12m`, `pattern`
  one_month_spike · sustained) and `month_check.csv`. Pass that month to STEP 4 with `--month`.
- `empty_data` — nothing came back with monthly values: say so and stop. Make no table and no estimate of the numbers.

The script also prints the reply lines (in `--lang`), `xlsx_sheets:` and `reply_files:` — keep them for STEP 5.

`table.xlsx` is the customer's file, in `--lang` (Korean sheet names for `ko`): **요약** (title · data line · event date and basis ·
the months compared · provisional / estimated marks · 3–5 conclusion lines — before/after, then after season and category, with a
one-line reading · engine note · implications · what this data cannot tell · when it is final) · **전후 표** (= `report.csv`) ·
**월별 추이** (month × keyword with the window, and a line chart) · **월별 원자료** (Google / Naver, missing reason, window, event mark
in words) · 급변 달 · 한 달 점검 · 후보 달 · 키워드 매칭 · 정보. No internal values (gate, status codes, decimal ratios) are in it — the
full table stays in `before_after.csv`. After writing the reply (STEP 5), put its «sentences usable in a report» and any implication
you wrote into a text file, one per line, and rerun this command with `--notes notes.txt` (no new call) so the Summary sheet carries them.

### STEP 3.5 · Retry unreturned keywords with other spellings (once)

`keyword_info` often returns nothing for one spelling of a product and returns another (measured: «메치니코프 오곡 씨리얼»
unreturned, «메치니코프 오곡» returned with up to 910 a month). So an unreturned brand, product or combo keyword is **not** left as
«no data» after the first call:

```bash
python3 {SKILL_DIR}/scripts/retry_variants.py plan --plan plan.json --matching out/matching.csv \
    --add '{"메치니코프 오곡 씨리얼": ["메치니코프 오곡", "메치니코프 오곡 시리얼"]}'
```

- In `--add` give, **for unreturned keywords only**, other names of **the same thing**: spacing at word boundaries, the same
  word's common spelling (씨리얼/시리얼, loanwords, letter case), the product's shorter name with the brand. **Never another
  product, a broader or narrower word, or a synonym** — that is keyword expansion. The script adds spacing and joined forms.
- Limits (fixed): **one retry call per question**, at most 3 candidates per keyword; a category word or a competitor is not retried.
  `retry: none` → go on to STEP 4.
- Otherwise call `keyword_info` with `params_r1.json` using the same 3-step protocol as STEP 2 (`part_r1.json` · `meta_r1.json`),
  then merge with the retry part **last** and rerun STEP 3:

```bash
python3 {SKILL_DIR}/scripts/merge_responses.py part_kw.json part_r1.json --request plan.json --meta meta_kw.json meta_r1.json -o merged.json
python3 {SKILL_DIR}/scripts/before_after.py merged.json --plan plan.json --queried-at <today> --outdir out --xlsx --lang <lang>
```

- A row found by the retry has `match_status` `retry_match` and `retry_query` = the spelling that found it; the table and the
  reply show it ("found as «메치니코프 오곡»"). Still not found → `unreturned` `[data gap]`, with the spellings tried.

### STEP 4 · Issues around the month (MCP `trend_finder`) — date order, up to 3 pages

```bash
python3 {SKILL_DIR}/scripts/issue_filter.py page --plan plan.json -o params_tf_1.json   # exit 3 = out of range → no call
```

`--month <YYYY-MM>` overrides the month (a confirmed or estimated month, or a spike month). For each page, the same three steps:
`python3 {SKILL_DIR}/scripts/tf_cache.py lookup --params-file params_tf_N.json --out tf_N.json` → on a miss call the tool →
save → `python3 {SKILL_DIR}/scripts/tf_cache.py store --params-file params_tf_N.json --file tf_N.json --expect <item_count>`
(`tf_cache.py` is `mcp_cache.py` for trend_finder — the kit file accepts only its five tool names and is kept unchanged).

```json
{"keyword": "<seed from params_tf_N.json>", "gl": "<gl>", "period_days": <from params_tf_N.json>, "limit": 100,
 "sort": "date", "order": "asc", "response_format": "download_url",
 "user_query": "<the user's message, verbatim>", "is_skills": true,
 "skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}}
```

Download with `fetch_download.py` as in STEP 2. Then ask for the next page:
`python3 {SKILL_DIR}/scripts/issue_filter.py page --plan plan.json --after tf_1.json -o params_tf_2.json` (exit 10 = done).
Why date order: by score, the top issues spread over the year (measured: 1 of 30 in the target month); in date order from the
event month − 1 the window comes in time order and the next page continues from the last recorded day. A busy seed can fill a
page with a single day (measured: 100 issues on one day); then the script moves on to the next day, or to the first day of the
event month (then +1) if the pages have not reached it — so each month of the window gets a page (`dense_day` · `jump_to`).
If a page covers only one or two days and there is no later window month to jump to, it stops rather than buy a day per call.

```bash
python3 {SKILL_DIR}/scripts/issue_filter.py filter tf_1.json [tf_2.json tf_3.json] --plan plan.json -o out/issues.csv
```

Out of range (older than 365 days or before 2025-05-26): do not call; write "issues cannot be looked up for that month"
(`issues_not_available`). `partial_window` → say the first weeks are missing.

### STEP 5 · Reply

Split what the data shows from what it does not. In this order:

1. **`first_line`**, copied as printed (monthly data, about one month behind, no daily/weekly values or social mentions).
2. Header: `Ref month 2026-11 / queried 2026-12-28 / lag 1 month · source ListeningMind keyword_info [actual data]`
   (Korean: `데이터 기준월 2026-11 / 조회일 2026-12-28 / 지연 1개월 · 출처 ListeningMind keyword_info [실제 데이터]`). The ref month
   is the data's last month (`ref_month`), never the event month. Then the estimate and the actual cost = **the sum of
   `cost_detail.total_cost` over every call made for this answer** (keyword_info + retry + each trend_finder page; 0 for cache
   hits). Then the event date with its basis (given · found on the web, with the page · user confirmed · estimated), the
   `event_line` when the event month is on its own, and `estimated_line` when estimated.
3. **Three parts, numbers only**:
   - **Confirmed changes** — the brand's number to lead with (`judge_basis`): with a seasonal flag, **lead with the comparison
     to the same windows in past years** (`lift_vs_past_pp`: "from Jul–Sep to Nov the same months moved −7.2% and −20.7% in the past
     two years, so the −24.9% is −10.9%p beyond the usual season" — the past windows always have the same months as this year's
     post window, named in the column header: 1 post month this year → 1 month in past years too), else the before/after change; the same months last year; excess vs category in %p.
     When they disagree, show both and the reason.
   - **Not yet judgeable** — provisional months, `low_base` rows, unreturned rows, an estimated month.
   - **Sentences usable in a report** — one or two sentences a marketer can paste, with the numbers and their basis, no cause.
4. **Core table** — the heading is **`table_title` exactly** (e.g. `## 캠페인 전후 검색 반응 · 잠정 (1/3개월)`; never "campaign
   effect"). The columns are those of `report.csv` (pre avg · event month · post avg · change · same months last year · same
   windows in past years · vs category · note) — **no internal values**: no `gate`, no `judge_basis`, no 4-decimal ratios, no
   English codes. `low_base` → the monthly averages only. `new_entry` → "new keyword, post 3-month average N".
5. Monthly view: write months, not days — "launch month (April)" rather than "the effect after April 9". Mark the event month.
6. Spike check: spike months with ratio and whether it went back the next month; the one-month table (`vs_prev3`, `vs_last_year`,
   Naver columns when asked). No cause sentence.
7. Issues: only `brand_related` + `in_window`, with date, issue keyword and one link, each marked `[estimate]` — "recorded in the
   same weeks", "first caught as a rising query that day" (not the day the event happened). Then one line with the counts left
   out (`mention_only` · `partial_match` · `unrelated`). If the brand name is also a person or another thing (many `mention_only`
   in the same month), say the brand alone may mix other searches and point to the brand+category row.
8. **What this data cannot tell**, in one to three lines: monthly data (effects inside a month cannot be separated); search is
   interest, not sales; `multi_event_line` when other dates of the event fall in the post window (one date's share cannot be
   split); the Google-based issue index may miss Naver-only events; US/JP are rounded steps.
   **One engine pulling the total** (Korea, `engine_note` in `before_after.csv`, e.g. `post_yoy_gg_swing`): say it next to that
   number — "the −48.3% against last November is mostly a Google swing (Google −86.6%); Naver alone −4.4%". Never give the total's
   change alone when this is set.
9. Files: every path on the `reply_files:` line, **as full paths** (not bare names like `table.xlsx`).
10. **When provisional** (`confirm_line` printed): the **last line of the reply is `confirm_line`**, copied as printed — when the
    full post window will be in and the same question gives the final numbers. Nothing else is offered.

**Before sending, check**: ① `first_line` first ② the header line ③ the core-table heading = `table_title` (with
«provisional»/«estimated month» when printed) and no internal values in the table ④ full paths from `reply_files` ⑤ the last line
= `confirm_line` when provisional.

Follow-up questions in the same conversation (another date, Naver only, add a column) **do not fetch again** — rerun
STEP 3 on the `merged.json` you already have. Fetch again only for new keywords or another market.

## Output

`out/table.xlsx` — the customer workbook (Summary first; see STEP 3). `out/report.csv` — the customer table in the user's language (sheet «전후 표»). `out/before_after.csv` —
one row per keyword, schema `cba-table/v1`: keyword · role · match_status · retry_query · base_month · base_basis ·
base_estimated · event_month_value · event_in_post · pre/post windows · pre_sum · post_sum · pre_avg · post_avg · lift ·
lift_status · post_yoy · yoy_status · excess_vs_category_pp · excess_yoy_vs_category_pp · prev_year_lift · prev2_year_lift ·
lift_vs_past_pp · seasonal_flag · judge_basis · post_status · first_seen · entry_month · Google/Naver lift and post_yoy (Korea) ·
engine_note · dup_of · missing_reason · label. `out/monthly.csv` (window, campaign and event marks) · `out/spikes.csv` · `out/month_check.csv` ·
`out/candidates.csv` · `out/matching.csv` · `out/issues.csv` · `out/summary.json` · `out/table.xlsx`.
Every column and code: `references/metrics-schema.md`. Produce the files themselves; do not stop at a plan.

## 4-Label

| Label (code) | In this skill |
|---|---|
| `[actual data]` (`actual_data`) | Monthly values from keyword_info and the fixed arithmetic on them |
| `[estimate]` (`estimate`) | A month estimated from the data (only when nobody can answer), same-series duplicates, every issue (timing-matched, not a cause) |
| `[assumption]` | Gate 3,000, spike rule 1.8× and 3,000, entry level 1,000, seasonal shift 30%, past-years shift 10%, data lag 1 month, unit cost 2 Lima |
| `[data gap]` (`data_gap`) | Unreturned keywords (after the retry), missing months, issues for months outside the index |

## Limits

- Search volume is monthly and about one month behind; effects inside a month cannot be separated, and an event less than a
  month old cannot be judged. No daily or weekly values, no social mentions.
- Search is interest, not purchase. A lift is not a sales effect.
- The event month is reported on its own unless the event started on the 1st, so the final numbers come about four months
  after the event month (three post months + one month lag).
- The issue index is built from Google results and covers the last 365 days (from 2025-05-26) — Naver-only events can be missed.
- US and Japan values are Google steps (e.g. 110,000 → 135,000): one or two steps are not read as an effect.
- A brand name that is also a person or a common word mixes other searches; the brand+category row is the safer reading.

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

If it comes back empty, use the directory this SKILL.md sits in. Never hardcode a `cd`.

### 3 steps per call (no exceptions)

```bash
# ① before the call · hit = exit 0 (the file is already there, skip the call) · miss = exit 2
#    keyword_info: mcp_cache.py lookup keyword_info …   ·   trend_finder: tf_cache.py lookup …
python3 {SKILL_DIR}/scripts/mcp_cache.py lookup <tool> --params-file <params>.json --out <file>.json
# ② on a miss · call the tool (download_url), save the file with fetch_download.py (sha256 checked)
# ③ after saving · put it in the cache so the next lookup finds it
python3 {SKILL_DIR}/scripts/mcp_cache.py store <tool> --params-file <params>.json --file <file>.json --expect <item_count>
```

The parameters must be identical in ① and ③ — that is why they live in files written by the scripts. Leave `user_query`,
`is_skills`, `skill_desc` and `response_format` out of the params file. The cache is per conversation (the host's session id).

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

Always ask for `download_url` and save the file at once with `fetch_download.py` (it refuses a file whose sha256 or size
differs). `browser_download_url` expires in minutes; `download_url` lasts 2–3 days.

### Same call twice is not allowed

Check the cache before every call and store the response after it. Never summarize or trim a response before storing it.

### One call at a time

Make calls one after another, never in parallel (the account allows one call at a time). On `Too Many Requests`, wait a little
and retry the same call once; report any other failure reason as the tool gave it (`Insufficient Lima`, `Account Locked` …).

## Don'ts

- Do not state a cause, and do not call an issue "the reason".
- Do not invent numbers. Use only values returned by the data tools.
- Do not ask twice, and do not wait for approval of a small run.
- Do not offer or set up a scheduled follow-up (removed in 1.1.0) — give the `confirm_line` instead.
- Do not proceed with truncated data — if a response is short, redo the call.
- Do not ask for an API key, and do not look for one.
- Do not add a missing month as 0; do not use `volume_trend`.
- Do not call trend_finder for a month the index cannot see.
- Do not write outputs to a temp folder or a scratchpad.
- Do not date the event from the data while someone can answer, and never present an estimated month as the real date.
- Do not count the event month as "post" unless the event started on the 1st.
- Do not lead with the plain lift when a seasonal flag is set — lead with the comparison to the same windows in past years.
- Do not title the table as an "effect"; it is the search response before and after.
- Do not skip a lookup the answer needs (the retry of an unreturned product, the issue pages) to keep the answer short.
