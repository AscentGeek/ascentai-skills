---
name: lm-campaign-before-after
description: >-
  Compares search volume before and after a campaign, model, collab, ad or launch (ListeningMind keyword_info) and lists
  issues recorded in the same weeks (trend_finder), never as causes. With no date it dates the event from a brand+event
  keyword, or asks once. While post months are missing it offers follow-up tracking — a monthly schedule that stops at
  3/3. Use for "campaign before and after", "why did it jump in August", "캠페인 전후 비교", "모델 기용 전후 검색량",
  "캠페인 후속 추적·예약", 「キャンペーン前後比較」. Not for why search fell (lm-search-demand-report), issues with no event
  (lm-trend-issue-report), volume tables or open-ended list updates (lm-search-volume-tracker).
allowed-tools: Bash, Read, Write, keyword_info, trend_finder
metadata:
  author: AscentKorea
  category: analysis
  tags: campaign, before and after, lift, search volume, spike, issue timing, follow-up, schedule
---

# lm-campaign-before-after — campaign before/after comparison

A customer names an event — a model or ambassador, a collaboration, an ad, a new product, a relaunch — and maybe its date.
This skill returns one before/after table for the brand, the brand+event keyword, competitors and the category, a monthly
table with the windows marked, and the issues recorded in the same weeks as **timing-matched candidates, never causes**.

| Mode | When | What you give back |
|---|---|---|
| Date given | "the ad ran Jul–Aug", "model hired in May" | Before/after table (pre 3 months vs post 3 months, same months last year, excess vs category) + issues around the month |
| No date | "before and after hiring the model" | The base month dated from when the brand+event keyword first appears, then the same table. If nothing dates it, **ask once** for the start month (the data is kept; no new call) |
| Spike check | "why did it jump in August?", "it surged recently" | Spike months (value ÷ median of the previous 12 months) + a one-month check table + issues around the spike month |
| Follow-up tracking | the post window is not full yet (`provisional (n/3 months)`) and the user accepts the offer, or "follow this campaign up every month" | A self-contained monthly scheduled prompt and how to register it per platform. Each run: no new month → stop with no query; new month → same keywords, table recomputed, the change of conclusion (e.g. +175% → +125%), issues of the new months only; at 3/3 → final report and "turn the schedule off" |

**Not done here**: why search *fell* (use lm-search-demand-report), "what issues are around X lately" with no event (use
lm-trend-issue-report), plain volume tables or open-ended regular updates of a keyword list (use lm-search-volume-tracker —
follow-up tracking here is one campaign's table and ends by itself at 3/3), keyword expansion, sales or ad-spend effect,
weekly or daily effects (data is monthly), weekly issue monitoring. A one-month check of a drop is given as a table only — no
cause sentence.

Rules that hold everywhere in this skill:

- **Never state a cause.** Issues are "recorded in the same weeks" `[estimate]`. A model, ad or broadcast the user mentions is
  "user-provided information", not confirmed by data.
- **Do not invent numbers.** Use only values returned by `keyword_info` and values computed from them by the scripts.
- **Ask at most once, and only when you cannot go on.** If the first message names a brand (or product) and a date, do not
  ask anything. Ask only when a before/after question names no brand or product — no words at all, or only category words
  such as "highball", "matcha latte", "online shopping" (ask and stop before any call) — or when a no-date question has
  nothing that dates the event (ask after the table is built, with the candidate months).
  The follow-up offer is not one of these: it comes as the last line of a finished answer and nothing waits on it.
- **Small runs do not wait for approval.** Show the estimate in the reply and go on in the same turn. Ask before calling only
  when the estimate is above 20 Lima (it never is with the default plan).
- **No API key.** Data comes only through the ListeningMind MCP connector. Never ask for an API key and never look for one.
- **Personal data stops the run.** If the request contains personal data (phone numbers, email addresses, ID / card / account
  numbers), stop before any MCP call and ask the user to send it again without that part.
- Answer in the user's language, from the first line — never show this document's rule lines, step names or script
  messages (e.g. "decision: ask_user") to the user. Script outputs are **English codes** (`low_base`, `new_entry`, `seasonal`, `brand_related` …) —
  keep them in files and translate them in the reply (code list: `references/metrics-schema.md`).
- **When you stop** (personal data, no brand, refusal, connector missing), the reply starts with the user-language message itself.
  Never write a sentence — in English or any language — saying which rule applies or that you are stopping "per the rule".

## Prerequisites

- **The ListeningMind MCP connector must be connected.** Data comes only from `keyword_info` · `trend_finder`. Never use another
  source and never invent numbers. Do not ask for an API key or look for one in environment variables or `.env`.
- python3 (standard library only). No pip install needed — `scripts/xlsx_lite.py` writes xlsx without openpyxl.
- If an MCP tool call fails with "tool not found", the connector is not connected → ask the user to connect it and stop.
- If a required input is missing or the request is out of scope, do not guess — ask the user and stop until they answer.

## Inputs (read them from the first message)

| Input | Required | Note |
|---|---|---|
| Brand or product | yes | A campaign belongs to a brand. Category words alone are not a brand: before/after with only category words → ask once and stop, before any call. A spike check may run on keywords alone. Brand aliases (another spelling) go to `--alias` |
| Event | no | Model · ambassador · collaboration partner · ad · campaign word → `--event` (queried as "brand event"). A product → `--product`; add `--launch` when the event *is* that product's launch or relaunch |
| Date | no | Month or day. A day after the 1st marks the month as straddled (it still counts as post). With no date → no-date mode |
| Campaign end | no | Marks the campaign months in the monthly table |
| Competitors | no | Same table |
| Category word | recommended | The baseline for excess change and the seasonal check. If none is given, add **one** obvious category word yourself with `--category-suggested` and say so in the reply — do not ask |
| Market · engine | default kr · total | kr · jp · us. "on Naver" → read the `_nv` columns (Korea only) |

## Data contract

Follows `references/data-contract.md` (keyword_info and trend_finder parts of the shared ListeningMind data contract, v1.6).

| Trap | Where | Status |
|---|---|---|
| T1 ref month · lag header | STEP 3 `summary.json` header | handled |
| T3 do not use volume_trend; compute windows from monthly_volume | STEP 3 | handled |
| T4 base gate (3-month sum < 3,000) | STEP 3 `low_base` | handled |
| T5 spelling variants · same-series duplicates | STEP 3 `spelling_match` · `dup_of` | handled |
| T6 missing months (`nv_code:1`, no `total`) are not 0 | STEP 3 `na` · `missing_reason` | handled |
| Issue index: last 365 days only, from 2025-05-26 | STEP 4 `out_of_range` → no call | handled |

## Connector and credits

| Connector | Use | Calls per question |
|---|---|---|
| `keyword_info` (`ads_info`) | 48 months of monthly volume for every keyword in the plan | 1 (up to 1,000 keywords) |
| `trend_finder` | issues recorded around the base month, sorted by date | 0 (month older than the index) · 1–3 pages |

**Estimate (measured 2026-12-28)**: every call returned `cost_detail.total_cost` 2 — `keyword_info` with 5 keywords (with and
without `is_skills`), `trend_finder` with limit 30 and limit 100. So **Lima ≈ 2 × (1 + trend_finder pages)** = 2 (old month) to
8. Some accounts have billed `keyword_info` per keyword (5 keywords → 5); `plan_queries.py` prints that upper bound too.
Read the first response's `cost_detail.total_cost`; if it differs from the estimate, say so in the reply.

**Follow-up tracking**: each scheduled run ≈ 2 Lima (ref-month check, one keyword); a run with a new month adds keyword_info 1 call +
trend_finder 1 page ≈ 4 more. From 1/3 to 3/3 that is two new-month runs (≈ 12) plus any runs that find no new month (2 each) —
about 12–16 Lima in total for a monthly schedule.

## Bundled files

| File | What it does | Used in |
|---|---|---|
| `scripts/plan_queries.py` | Query list with roles, the keyword_info cache key `params_kw.json`, issue window, estimate | STEP 1 |
| `scripts/mcp_cache.py` | Per-conversation response cache (lookup before a call, store after) — the kit file, unchanged | STEP 2 |
| `scripts/tf_cache.py` | The same cache for trend_finder pages (reuses `mcp_cache.py`; the kit file lists only five tools) | STEP 4 |
| `scripts/fetch_download.py` | Downloads the `download_url` file and checks sha256 and size | STEP 2 · 4 |
| `scripts/merge_responses.py` | Puts the download (bare array) and its meta (cost) into one `merged.json` | STEP 2 |
| `scripts/before_after.py` | Matching · before/after · seasonal flags · base candidates · spikes · one-month check · xlsx | STEP 3 |
| `scripts/issue_filter.py` | trend_finder page parameters (date order, from base-1) and the relevance filter | STEP 4 |
| `scripts/series_dedup.py` · `xlsx_lite.py` | Shared copies — canonical form, same-series duplicates, xlsx | STEP 3 |
| `scripts/follow_up.py` | Follow-up tracking: `campaign.json` (init) · status · ref-month probe · plan · update (new state, change of conclusion, stop at 3/3) · failure log | STEP 3 · Follow-up |
| `references/schedule-prompt-template.md` | The self-contained monthly scheduled prompt (fill every slot; checked by `tests/selftest_schedule.py`) | Follow-up |
| `references/platform-schedules.md` | Where each platform's schedule runs, which skill and storage it can use, approvals (copy from lm-search-volume-tracker) | Follow-up |
| `references/metrics-schema.md` | Every output column and every code value (with its Korean and Japanese reading) | reply |
| `references/metrics.json` | Source and arithmetic of every number | reading columns |
| `references/data-contract.md` | keyword_info and trend_finder behaviour, traps, labels, limits | all steps |

**Work folder**: every command points at `{SKILL_DIR}/scripts/`; inputs and outputs live in `cba_work/<YYYYMMDD-HHMM>/` — a new one
per question — under the folder the user can download from: **`$WORKDIR` if set, else the cloud host's outputs folder when it
exists (claude.ai), else the user's current working directory** — `follow_up.py workdir` picks it and prints the full path. **Never use a system temp folder or a session scratchpad**: the user keeps
`table.xlsx` and the CSVs, and those folders are cleared. The last reply lists every file with its **full path** (`init` prints them).

```bash
WORK="$(python3 {SKILL_DIR}/scripts/follow_up.py workdir)" && cd "$WORK" && pwd
```

## Execution

### STEP 0 · Read the request

1. Personal data → stop (see rules). A request to invent numbers or to use an API key → refuse, offer the real lookup, no call.
2. Pick the mode: a date or month for the event → date given; an event but no date → no date; "why did it jump", "surged
   recently" → spike check (with `--month` if a month is named).
3. Before/after (date given or no date) with no brand or product → ask once and stop, before any call — also when the only
   words are category words ("highball", "matcha latte", "online shopping"): "Which brand's (or product's) campaign is it?"
   (add "and when did it start?" if no date). Do not run the category alone as if it were the brand, and do not pick a brand
   yourself. A spike check ("why did matcha jump?") may run on the keyword alone. Nothing else stops you.
   The reply is that question alone, in the user's language from its first word — no sentence about this rule, the mode or
   what you are about to do, and no other language. Do not write your reasoning as a first line.
   Wrong: `Before/after with only a category word ("하이볼") → ask once and stop.` + the question.
   Right (Korean user): `어느 브랜드(또는 제품)의 하이볼 캠페인인가요?` — and nothing else.

### STEP 1 · Plan and estimate

```bash
python3 {SKILL_DIR}/scripts/plan_queries.py --brand 하늘사이다 --event 모델 --category 사이다 --competitor 바다사이다 \
    --base 2026-08 --campaign-end 2026-09 --gl kr -o plan.json
python3 {SKILL_DIR}/scripts/plan_queries.py --brand 하늘사이다 --event 모델 --category 사이다 -o plan.json          # no date
python3 {SKILL_DIR}/scripts/plan_queries.py --brand 달빛크림 --mode spike --month 2026-08 --category 수분크림 -o plan.json
```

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
python3 {SKILL_DIR}/scripts/before_after.py merged.json --plan plan.json --queried-at <today YYYY-MM-DD> --outdir out --xlsx
```

Read the `decision:` line:

- `proceed` — base month known (`input`) or dated by a combo keyword's first appearance (`combo_entry`: the first month ≥ 1,000,
  else its first non-zero month). Go on.
- `ask_user` — no date and nothing dates the event. Skip STEP 4, reply with what you have (the header, the spike months in
  `candidates.csv` as hints) and ask once for the start month. When the user answers, rerun only this command with
  `--base <month> --base-basis user_confirmed` on the same `merged.json` (no new call).
- `spike_check` — the before/after table is centred on the month asked about, else the strongest spike of the last 12 months
  (`spike`), else the recent month that rose most against its previous 3 months (`recent_rise`). Use it with `spikes.csv`
  (top 5 per keyword, `recent_12m`, `pattern` one_month_spike · sustained) and `month_check.csv`. Pass that month to STEP 4
  with `--month`.
- `empty_data` — nothing came back with monthly values: say so and stop. Make no table and no estimate of the numbers.

### STEP 4 · Issues around the month (MCP `trend_finder`) — date order, up to 3 pages

```bash
python3 {SKILL_DIR}/scripts/issue_filter.py page --plan plan.json -o params_tf_1.json   # exit 3 = out of range → no call
```

`--month <YYYY-MM>` overrides the month (a combo-dated base or a spike month). For each page, the same three steps:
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
Why date order: by score, the top issues spread over the year (measured: 1 of 30 in the target month); in date order from base-1
the window comes in time order and the next page continues from the last recorded day. A busy seed can fill a page with
a single day (measured: 100 issues on one day); then the script moves on to the next day, or to the first day of the base
month (then base+1) if the pages have not reached it — so each month of the window gets a page (`dense_day` · `jump_to`).
If a page covers only one or two days and there is no later window month to jump to, it stops rather than buy a day per call.

```bash
python3 {SKILL_DIR}/scripts/issue_filter.py filter tf_1.json [tf_2.json tf_3.json] --plan plan.json -o out/issues.csv
```

Out of range (older than 365 days or before 2025-05-26): do not call; write "issues cannot be looked up for that month"
(`issues_not_available`). `partial_window` → say the first weeks are missing.

### STEP 4.5 · Save the campaign — required, never skipped

On every `proceed` (also after a `user_confirmed` rerun) run this **before writing the reply** — the reply depends on what it prints:

```bash
python3 {SKILL_DIR}/scripts/follow_up.py init --store "$WORK" --plan plan.json --outdir out --name "<brand> <event> <base month>" \
    --lang <ko|en|ja — the user's language> --calls <calls made for this answer> --credits <sum of cost_detail>
```

It writes `campaign.json` (name · base month and basis · keywords and roles · categories · post window 3 · last ref month · post months
filled · status `tracking` / `complete` · conclusion per keyword), `before_after_<ref month>.csv` and a `run_log_<time>.csv`, and prints:

- `reply_files:` — the full paths to list in the reply (item 7).
- `table_header_mark:` — e.g. `provisional (1/3 months)` · only while the post window is not full.
- `closing_line:` — the follow-up offer, in the user's language · only while the post window is not full (`(none …)` at 3/3).

### STEP 5 · Reply

1. Header: `Ref month 2026-11 / queried 2026-12-28 / lag 1 month · source ListeningMind keyword_info [actual data]`
   (Korean: `데이터 기준월 2026-11 / 조회일 2026-12-28 / 지연 1개월 · 출처 ListeningMind keyword_info [실제 데이터]`). The ref month
   is the data's last month (`ref_month`), never the event month. Then the estimate and the actual cost = **the sum of
   `cost_detail.total_cost` over every call made for this answer** (keyword_info + each trend_finder page; 0 for cache hits),
   then the event month (`base_month`, Korean «사건 시작월») with its basis (given · dated by «brand+event» first appearing · user confirmed), and
   `provisional (n/3 months)` if the post window is not full.
2. Three-line conclusion with numbers only: lift and post_yoy of the brand; if `seasonal_flag` is set, **lead with post_yoy** and
   say why (category peak in the pre window · category shift · the brand moved the same way last year); excess vs category in %p.
   When lift and post_yoy disagree, show both and the reason.
3. Core table (brand · combo · competitors · category): pre avg · post avg · lift · post_yoy · excess · status in words.
   `low_base` → show the monthly averages, not a ratio. `new_entry` → "new keyword, post 3-month average N".
4. Spike check: spike months with ratio and whether it went back the next month; the one-month table (`vs_prev3`, `vs_last_year`,
   Naver columns when asked). No cause sentence.
5. Issues: only `brand_related` + `in_window`, with date, issue keyword and one link, each marked `[estimate]` — "recorded in the
   same weeks". Then one line with the counts left out (`mention_only` · `partial_match` · `unrelated`). If the brand name is
   also a person or another thing (many `mention_only` in the same month), say the brand alone may mix other searches and point
   to the brand+category row.
6. Limits in one or two lines (monthly data; Google-based issue index may miss Naver-only events; US/JP are rounded steps).
7. Files: every path on the `reply_files:` line, **as full paths** (not bare names like `table.xlsx`), `campaign.json` included.
8. **When `init` printed a `closing_line:`** (post window not full): the core table's own heading carries `table_header_mark`
   (e.g. `## Core table · provisional (1/3 months)` — not only a sentence in the text), and the **last line of the reply is the
   `closing_line` text, copied verbatim**. Do not reword it, do not replace it with "check again when next month's data is out" or
   "compare again in January" — that tells the user to redo it by hand, which is exactly what follow-up tracking does for them.
   It is an offer at the end of a complete answer, not a question the answer waits on. `closing_line: (none …)` → no offer.

**Before sending, check** (all five, every `proceed` reply): ① the header line (ref month · queried · lag · source) ② the
`table_header_mark` in the core-table heading when provisional ③ full paths from `reply_files` ④ `campaign.json` among them
⑤ the last line = `closing_line` verbatim when provisional. Never end a provisional answer with a "look again later" sentence.

Follow-up questions in the same conversation (another base month, Naver only, add a column) **do not fetch again** — rerun
STEP 3 on the `merged.json` you already have. Fetch again only for new keywords or another market.

## Follow-up tracking (a scheduled run that ends by itself)

A campaign asked about right after it began has 1–2 post months, so the conclusion is provisional and moves (measured on a real
campaign: lift +175.1% at 1/3 → +124.7% at 2/3 → +97.6% at 3/3). Follow-up tracking redoes the same table as each month arrives and
**stops at 3/3** — unlike lm-search-volume-tracker, which keeps a keyword list up to date with no end.

### ① The user accepts (a person, in chat)

1. Confirm **storage** in one message: Drive folder `ListeningMind 캠페인추적/<name>/` (D, default — the only choice that runs with
   the computer off, with a cloud schedule) or a local folder of that name (B — the computer and the app must be on at run time).
2. Put the state there: upload (D: Drive `create_file`, `contentMimeType` `application/json` or `text/csv`,
   `disableConversionToGoogleType: true`, `parentId` = the folder) or copy (B) the files `init` listed on its `upload:` line —
   `campaign.json`, `before_after_<ref>.csv`, `run_log_<time>.csv`.
3. Fill `references/schedule-prompt-template.md` from `campaign.json` and the folder (URL and ID from the uploaded file's `parentId`).
   Write it in the user's language (the template is English; the Korean one is in the Korean edition). Show it, say its length, and
   give the registration steps for the user's platform (below). This skill does not register the schedule by itself unless the user
   asks and the host can create one.
4. Say in one line each: "keep the ListeningMind and Drive connector approvals on «Always allow»" (with «Always ask» an unattended run
   waits, pauses or fails); for local storage or a local run, "the computer and the app must be on at that time"; "monthly is enough —
   data is monthly; a run that finds no new month costs one check".

### Register the schedule — the prompt must stand on its own

There is no guarantee this skill exists where the schedule runs (a ChatGPT web schedule runs in the cloud and cannot use a skill
installed only on a Mac). So **always register the complete prompt from the template**, never a short "campaign follow-up for X".

| Platform | How to register | Runs on · storage |
|---|---|---|
| Claude desktop · Cowork | Scheduled tasks → new task → paste the prompt → monthly. No folder = cloud (Drive D). Choosing a folder turns on «Require this computer» (local B) | cloud / this computer |
| Claude Code desktop tab | Schedule → local task with the folder (B) · catches up one missed run in 7 days | this computer |
| ChatGPT web | Scheduled tasks (Tasks) → paste the prompt → monthly · Drive connector (D) | cloud |
| ChatGPT desktop (local project) | Scheduled tasks on the local project folder (B) · approval policy never → allow the connectors first | this computer |
| Antigravity app | `/automation` in the work folder → paste the prompt → monthly · local folder (B) or Drive plugin (still this computer) | this computer |
| Antigravity web (Remote Agents) | cloud automation · Drive `[확인 안 됨]` | cloud |

Evidence, dates and the «not confirmed» items: `references/platform-schedules.md`.

### ② Regular run (no person) — with the skill

Fetch the folder's `campaign*.json` and every `run_log*` into a new work folder (D), or use the local folder as `--store` (B).

1. `python3 {SKILL_DIR}/scripts/follow_up.py status --store <folder> --log` — exit 12 = already complete: **no call**; upload the
   run_log it lists and say the schedule can be turned off. A failed last run is simply redone from step 2 (nothing was changed).
2. Ref-month check, one keyword: `follow_up.py probe-params --store <folder> -o params_probe.json` → `keyword_info` with those values
   (MCP call protocol: cache · `download_url` · `user_query` · `is_skills` · `skill_desc`) → `probe.json` →
   `follow_up.py probe --store <folder> --probe probe.json --credits <cost>` — exit 10 = **no new month: stop here**, upload the one
   run_log, no notice.
3. New month: `follow_up.py plan --store <folder> --today <YYYY-MM-DD> -o plan.json` (same keywords and base month; issue window =
   the months after the last ref month, 1 page) → STEP 2 → STEP 3 (`before_after.py merged.json --plan plan.json …`) → STEP 4 with
   that plan (one page; `issue_filter.py filter` marks `in_window` = the new months).
4. `follow_up.py update --store <folder> --outdir out --issues out/issues.csv --calls <n> --credits <sum>` → `campaign_<ref>.json`
   (new state) · `before_after_<ref>.csv` · `changes_<ref>.csv` (`change`: big_change · sign_flip · small_change · now_computable ·
   no_longer_computable · not_computable · new_row) · `issues_<ref>.csv` · run_log. Exit 11 = only the probe keyword had the new
   month — no new state; check again next run.
5. Upload the `upload:` files as new files. Summary in 3–5 lines: ref month and post n/3, the brand's lift and post_yoy **with the
   change from last time** ("+175.1% → +124.7%", flagged as a changed conclusion at 20%p or more or a sign flip), brand-related issues
   of the new months `[estimate]`, credits used and files uploaded.

### ③ End

At 3/3 `update` sets `complete`: give the final report (the table without "provisional", the path of lift from 1/3 to 3/3) and tell
the user to turn the scheduled task off. Do not keep tracking months 4–6; one line may say "to see whether it held in months 4–6,
ask again later with the same base month".

### ④ Failure

Any failed step (a tool error, a download that fails its sha256, an empty response): make no state or table file, run
`follow_up.py log --store <folder> --step <step> --note "<the tool's own reason>"`, upload that run_log. `campaign*.json` stays as
it was; the next run starts again from the ref-month check.

**File rules (D and B)**: never edit, rename or delete a file once written — a Drive connector can only add files. The state is
`campaign.json` then `campaign_<ref month>.json` (the latest ref month is current; reruns `_r2` …); one `run_log_<YYYYMMDD-HHMM>.csv`
per command (same minute `_2`). Old files are never re-uploaded.

**Testing without a schedule**: copy the first answer's `campaign.json` · `before_after_*.csv` · `run_log_*` into a folder and run ②
once with it as `--store`, or paste the filled prompt into a new conversation with no skill.

## Output

`out/before_after.csv` — one row per keyword, schema `cba-table/v1`: keyword · role · match_status · base_month · base_basis ·
pre/post windows · pre_sum · post_sum · pre_avg · post_avg · lift · lift_status · post_yoy · yoy_status · excess_vs_category_pp ·
excess_yoy_vs_category_pp · prev_year_lift · seasonal_flag · judge_basis · post_status · first_seen · entry_month · Google/Naver
lift and post_yoy (Korea) · dup_of · missing_reason · label. `out/monthly.csv` (window and campaign marks) · `out/spikes.csv` ·
`out/month_check.csv` · `out/candidates.csv` · `out/matching.csv` · `out/issues.csv` · `out/summary.json` · `out/table.xlsx`.
Every column and code: `references/metrics-schema.md`. Produce the files themselves; do not stop at a plan.

## 4-Label

| Label (code) | In this skill |
|---|---|
| `[actual data]` (`actual_data`) | Monthly values from keyword_info and the fixed arithmetic on them |
| `[estimate]` (`estimate`) | Base month dated by a combo keyword, same-series duplicates, every issue (timing-matched, not a cause) |
| `[assumption]` | Gate 3,000, spike rule 1.8× and 3,000, entry level 1,000, seasonal shift 30%, unit cost 2 Lima |
| `[data gap]` (`data_gap`) | Unreturned keywords, missing months, issues for months outside the index |

## Limits

- Search volume is monthly and about one month behind; effects inside a month cannot be separated.
- Search is interest, not purchase. A lift is not a sales effect.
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
- Do not proceed with truncated data — if a response is short, redo the call.
- Do not ask for an API key, and do not look for one.
- Do not add a missing month as 0; do not use `volume_trend`.
- Do not call trend_finder for a month the index cannot see.
- Do not write outputs to a temp folder or a scratchpad.
- Do not end a provisional answer with "compare again when next month's data is out" — its last line is `closing_line`.
- Do not register a short schedule prompt; do not keep a follow-up running past 3/3; do not edit or delete a file in the
  follow-up folder.
