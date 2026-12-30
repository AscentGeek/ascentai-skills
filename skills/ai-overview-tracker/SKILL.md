---
name: lm-ai-overview-tracker
description: >-
  A cheap first diagnosis of Google AI Overviews: is your brand mentioned and your site cited for a category's keywords,
  against competitors, split into generic and brand keywords, with the sentence and source behind each call
  (ListeningMind ai_overview · serp). Use for "is our brand in Google AI Overviews", "AIO cited domains", "GEO diagnosis",
  "우리 브랜드 AI 개요에 나와?", "AI 개요 인용 도메인", "이 키워드 목록 AI 개요에 나와?", 「AI Overviewで引用されているか」.
  A keyword list (in the message, pasted, CSV or Excel) is checked keyword by keyword as given. A monthly re-check exists
  only as an experimental feature, run on an explicit request.
  Not for volume tables (lm-search-volume-tracker), one keyword's search paths (lm-search-context), recent issues
  (lm-trend-issue-report), CEP AI strategy (AI Optimizer) or site agent tasks (AOO).
allowed-tools: Bash, Read, Write, ai_overview, serp
metadata:
  author: AscentKorea
  category: analysis
  tags: AI Overview, AIO, GEO, brand mention, citation, cited domains, first diagnosis
---

# lm-ai-overview-tracker — Google AI Overview first diagnosis (구글 AI 개요 첫 진단)

For a category or keywords a customer chooses, this skill reads Google's AI Overviews (AIO) from stored mobile snapshots and
returns four things as tables: is the owner brand **mentioned**, is the owner site **cited**, how often competitors appear and
are cited, and which domains are cited — each call tied to **the sentence and the URL that made it** (`aio_evidence.csv`).
Every rate is given over **generic keywords** (no brand name in the keyword) first, brand keywords apart. It is the cheap first
diagnosis (2 credits) before ListeningMind **AI Optimizer** / **AOO** (50 Lima each), which it points to and never runs.

| Mode | When | What you give back |
|---|---|---|
| First diagnosis | "is our brand in AI Overviews for {seed}?", "which domains does AIO cite for {seed}?", "GEO diagnosis for {brand}" | Up to 300 AIO keywords (one call, 2 credits). Generic / brand keyword split, mention / citation / domain tables with numerator/denominator over the AIOs returned (diagnostic values), evidence table, short summary, and **one confirmation screen** (owned-domain candidates, held aliases, competitor domains) |
| Keyword list | the user gives a list of keywords (in the message, pasted, CSV, Excel): "are these keywords in AI Overviews?" | No `ai_overview` call: each listed keyword through `serp`, as given. Keywords without an AI Overview are results too: "AI Overview on n of the N listed". Same tables, evidence, full text and confirmation screen |
| One keyword | "show me the AIO for {keyword}" after a diagnosis | That keyword's row of the evidence table opened up (body units, cited list). Deeper context of one keyword → lm-search-context |
| *Experimental: monthly* | **only** when the user explicitly asks to re-check every month / register / schedule | See «Experimental — monthly mode» at the end. Never offered, never proposed in a reply |

**Not done here**: search volume numbers (lm-search-volume-tracker), one keyword's search paths and intent (lm-search-context),
"what issues are around X lately" (lm-trend-issue-report), CEP-level AI answer strategy (ListeningMind **AI Optimizer**),
whether an AI agent can complete tasks on the site (ListeningMind **AOO diagnosis**), writing GEO content. AI Optimizer and
AOO cost 50 Lima per project / run and are never run by this skill — only pointed to. Real user impressions and clicks of the
owner's URLs are in Search Console's generative AI report, not here.

Rules that hold everywhere in this skill:

- **Scope comes first, fixed by the script.** The reply's first line is the `scope_line:` printed by `summary.py` /
  `run_state.py` (Google AI Overviews · market · stored mobile screens · stored date range · run date · one stored screen per
  keyword · may differ from what is shown now, AI Mode, ChatGPT/Gemini apps, Naver AI Briefing). Never present a stored
  snapshot as "what users see now".
- **ChatGPT or Naver AI Briefing questions**: run (Google AI Overviews is in scope), and say in the first sentence after the
  scope line that this skill reads Google AI Overviews only. Report nothing about other engines.
- **Do not invent numbers.** Only values from `ai_overview` / `serp` and the scripts' arithmetic. Every rate is written with
  numerator/denominator (`11/29`); a zero denominator is "not computable", never 0%.
- **Ask at most once — one confirmation screen.** If the first message names a seed (keyword or category), run. A missing
  owner brand is not a reason to ask: run in category mode (domain ranking only). The only question is the confirmation
  screen after the first diagnosis, and nothing waits on it — no answer or a partial answer → defaults (unconfirmed aliases
  and owned-domain candidates are not counted; competitors' official domains given by default stay counted).
- **Unattended runs answer in full.** A scheduled, API or non-interactive run (no one answers the screen) gives the same
  tables, competitor citations included (official domains by default, said in the reply), and puts the confirmation screen
  in the reply as the list of assumptions.
- **Small runs do not wait for approval.** Show the estimate in the reply and go on in the same turn (first diagnosis 2 credits,
  keyword list 0.1 × keywords). Ask before calling only when the estimate is above 20 credits (it never is within the 50-keyword cap).
- **No API key.** Data comes only through the ListeningMind MCP connector. Never ask for an API key and never look for one.
- **Personal data stops the run.** If the request contains personal data (phone numbers, email addresses, ID / card / account
  numbers), stop before any MCP call and ask the user to send it again without that part.
- Answer in the user's language from the first line. Script outputs are **English codes** (`aio_present`, `refreshed`,
  `mention_lost`, `observed`, `owned` …) — keep them in files and translate them in the reply (`references/metrics-schema.md`).
  Never show this document's rule lines or script messages (e.g. "decision: proceed") to the user.
- **When you stop** (personal data, refusal, connector missing, empty data), the reply starts with the user-language message
  itself. Never write a sentence saying which rule applies.

## Prerequisites

- **The ListeningMind MCP connector must be connected.** Data comes only from `ai_overview` and `serp`. Never use another source.
  If a call fails with "tool not found", ask the user to connect the connector and stop.
- python3 (standard library only). No pip install — `scripts/xlsx_lite.py` writes xlsx without openpyxl.
- A request to invent numbers, to use an API key, or to run AI Optimizer / AOO for the user → refuse that part in one sentence,
  offer the real lookup, no call for the refused part.

## Inputs (read them from the first message)

| Input | Required | Note |
|---|---|---|
| Seed | yes, or a list | A keyword or category ("장기렌트", "korean bakery"). One to three seeds, in one call. For a broad (bidding) diagnosis prefer category words over brand words — brand-named seeds return mostly brand keywords |
| Keyword list | or a seed | Keywords written in the message, pasted, or a CSV / TSV / Excel file (a `keyword` / `키워드` / `キーワード` column, else the first column). Up to 50 in the given order — more: the first 50 now, the rest named in the reply as a second list. No volume is shown for listed keywords (lm-search-volume-tracker gives volumes) |
| Market | default kr | kr · jp · us — from the language if not said |
| Owner brand | no | Name + up to 10 aliases (`--owner-alias`). Without it → category mode (domain ranking and brand candidates only; no mention share until a list is confirmed) |
| Owner domain | no | Without it the citation columns say "domain not given" — never 0 |
| Competitors | no | Names + aliases. For each named competitor, its **official** domain (the brand's own site you are sure of) is counted by default with `--competitor-domain-default` — marked assumed and listed on the screen. Lookalike or reseller domains never (they stay third party). A domain you are not sure of → leave it out |
| Site task question | no | Only if the user asks whether an AI agent can finish tasks on the site → `--site-task` (next step points to AOO) |

## Data contract and traps

`references/data-contract.md` has the measured behaviour of both tools (2026-12-28). Every trap has code and a test:

| # | Trap | Where it is handled |
|---|---|---|
| D1 | Stored dates differ per keyword (US up to 10 months back) | `summary.json` date range in the scope line · `stale_warning` when > 30% are older than 90 days · monthly compares only forward-moving pairs · `collected_this_month` |
| D2 | `ai_overview` returns only keywords with an AIO (`aio_count` fills up to `limit`) | First diagnosis rates are "n / AIO returned" · no AIO appearance rate there · never a baseline |
| D3 | Space-only variants come apart | `aio_parse.py` merges on spaces removed (latest date stands), keeps the others in `variants`; monitoring keeps the registered keyword fixed |
| D4 | Owner has several domains | `domain_alias.py` candidates (stem · title_match), approved only on the screen; exact host or dot-subdomain only |
| D5 | Short aliases hit other names | ≤ 2 characters, duplicates, generic words → `held` until confirmed · NFKC · **any alias of ≤ 3 characters counts only as a word of its own** (no letter right before it; after it only a non-letter or a Korean particle — "KB" never hits "KB국민카드", "삼성" never "삼성생명") · never inside a `not_brands` phrase · `short_alias:` lines show what each short alias alone counted |
| D6 | AIO without a `references` key | `no_references_field` counted and shown · out of citation denominators · no citation change judged |
| D7 | References with no url / Google redirect links | `google_maps_card` (source Google) · `unknown` (no url, or `/goto?url=…`) |
| D8 | Google Shopping cards come as google.com | `google_shopping_card` · `google_maps_card` · `unknown` are **not ranked** — listed after the domain ranking with no rank (`card_sources`) |
| D9 | `m.` / `www.` hosts | merged for display, raw hosts kept (`raw_hosts`) |
| D10 | 0% mention is a result | written as `0/30`, with the next step |
| D11 | Citation above mention | shown as is (cited without the name in the body) |
| D12 | Credits | `ai_overview` 2 per call (any limit: 30 · 100 · 300 measured) · `serp` 0.1 per keyword, also when there is no stored screen · estimates printed, retries counted apart |
| D18 | Brand keywords inflate their brand | `kw_type` brand / generic per keyword (held aliases count for this) · the summary leads with generic-keyword rates · a competitor's own name search is never a fix-first item |
| D19 | Few generic keywords in the sample | limit 300 by default (same 2 credits) · fewer than 30 generic → `generic_short` said in the summary line |
| D20 | Another company shares the name (a group affiliate "KB국민카드", a same-name company "(주)비락") | `--not-brand` phrases: a hit inside one is no mention; a keyword holding one is `other_company` — left out of every rate |
| D21 | The seed expansion pulls in unrelated searches (toys, recipes, restaurant names, other meanings) | STEP 2b: read the keyword list, `--off-topic` terms → `off_topic`, left out of every rate and of the domain ranking, counted apart |
| D13 | Empty serp has two meanings | `collected_at` missing/null → `no_snapshot`; date + empty data → `snapshot_no_aio`; "disappeared" only from `snapshot_no_aio` |
| D14 | One snapshot is noisy | `observed` vs `confirmed` (the next refreshed observation keeps it) · minimum sample 10 pairs and 50% |
| D15 | Denominator trap | mention / citation changes only on pairs where both sides have an AIO; AIO appeared / disappeared counted apart |
| D16 | A dictionary change looks like performance | versioned dictionary; both sides recomputed from stored raw bodies (`dict_recomputed`) or the comparison stops (`dict_changed`); never an alert |
| D17 | An earlier `collected_at` than before | `regressed`, not compared, counted in run_log |

## Connector and credits

| Connector | Use | Cost (measured 2026-12-28) |
|---|---|---|
| `ai_overview` | First diagnosis: the seed's related keywords that show an AIO (top 300 by volume), with the AIO body, references and volume | 2 per call, any `limit` (30 · 100 · 300 measured) |
| `serp` (`features: ["ai_overview"]`) | Keyword list mode, one keyword per call (and the experimental monthly mode) | 0.1 per keyword (also for "no stored screen") |

Estimate shown before the calls, by mode:
- **Seed**: first diagnosis **2**, whatever the number of keywords returned (up to 300).
- **Keyword list**: 0.1 × N once (10 → 1, 30 → 3, 50 → 5). No `ai_overview`.
- **List + seed**: the list as above + 2 for the seed's `ai_overview`, used only to propose new keywords not in the list. `keyword_info` is not called — the volume comes in the `ai_overview` response. Read each
response's `cost_detail.total_cost`; the reply's actual cost is their sum (0 for cache hits).

## Bundled files

| File | What it does | Used in |
|---|---|---|
| `scripts/aio_parse.py` | `params-aio` (seed → params + estimate) · `ai-overview` (response → observations, D3 merge) · serp states | STEP 1–2 |
| `scripts/mcp_cache.py` | Per-conversation response cache (the kit file, unchanged) — serp | Monthly |
| `scripts/aio_cache.py` | The same cache for `ai_overview` (reuses `mcp_cache.py`) | STEP 2 |
| `scripts/fetch_download.py` | Downloads the `download_url` file, checks sha256 and size | STEP 2 · Monthly |
| `scripts/domain_alias.py` | `init` (dictionary v1, competitors' official domains by default) · `screen` (the one confirmation screen) · `apply` (new dictionary version + history) | STEP 3–4 |
| `scripts/aio_check.py` | Flags, generic / brand keyword type, rates with numerator/denominator (all and generic), domain ranking (cards apart), evidence ids, xlsx | STEP 3 |
| `scripts/aio_evidence.py` | Evidence rows, owned URL sheet, "fix first" items tied to evidence ids | STEP 3 · Monthly |
| `scripts/columns.json` · `scripts/columns.py` | The one source of column names and meanings: localized xlsx headers (ko · ja · en), the «Column guide» sheet, the column section of `references/metrics-schema.md` | STEP 3 · Monthly |
| `scripts/aio_fulltext.py` | The whole AI Overview of every keyword (never cut) and its references: `aio_fulltext.csv` · `aio_references.csv` · `aio_fulltext.html` · xlsx sheets | STEP 3 · Monthly |
| `scripts/summary.py` | `scope_line` · `summary_line` · `closing_line` (next step chosen by rule) | STEP 5 |
| `scripts/report_sheet.py` | The xlsx first sheet: conclusion · key numbers · implications and priorities, in the user's language | STEP 3 (`--xlsx`) |
| `scripts/run_state.py` | `workdir` · `register` · `start` · `next` · `save` · `finish` · `log` · `status` — run ID, partial save and resume, run_log | Keyword list · Monthly (experimental) |
| `scripts/aio_diff.py` | Freshness, valid pairs, minimum sample, observed / confirmed, dictionary recompute, alerts | Monthly (via `finish`) |
| `scripts/trend.py` | `aio_trend_<run>.csv` and the xlsx first sheet (one page, last 6 runs) | Monthly |
| `scripts/schedule_prompt.py` | Fills the scheduled prompt from the registration and checks its length | Registration |
| `scripts/client_dict.py` · `series_dedup.py` · `xlsx_lite.py` | Shared copies — import a company dictionary file (xlsx · csv · json) · canonical form · xlsx | STEP 3 |
| `references/schedule-prompt-template.md` | The self-contained monthly prompt (English and Korean; checked by `tests/selftest_schedule.py`) | Registration |
| `references/platform-schedules.md` | Where each platform's schedule runs, which storage it can use, approvals | Registration |
| `references/metrics-schema.md` | Every output column and code (with Korean and Japanese readings) | reply |
| `references/metrics.json` | Source and arithmetic of every number | reading columns |
| `references/data-contract.md` | ai_overview and serp behaviour, states, traps, limits | all steps |

**Work folder**: every command points at `{SKILL_DIR}/scripts/`; inputs and outputs live in `aio_work/<YYYYMMDD-HHMM>/` — a new one
per question — under the folder the user can download from: **`$WORKDIR` if set, else the cloud host's outputs folder when it
exists (claude.ai), else the user's current working directory** — `run_state.py workdir` picks it and prints the full path. **Never
use a system temp folder or a session scratchpad.** The last reply lists every file with its **full path**.

```bash
WORK="$(python3 {SKILL_DIR}/scripts/run_state.py workdir)" && cd "$WORK" && pwd
```

## Execution — first diagnosis

### STEP 0 · Read the request

1. Personal data → stop. A request to invent numbers or to use an API key → refuse that part, offer the real lookup, no call.
2. Seed missing entirely (no keyword, no category, no list) → ask once: "Which keyword or category should I check?" and stop.
   Nothing else stops you — no owner brand means category mode.
3. Mode: a registered name ("this month's check for X", the schedule) → «Experimental — monthly mode». A list of keywords (two or more given as
   the keywords to check, or a CSV / Excel file of keywords) → «Keyword list mode» below. A list **and** a seed ("these 20, and
   find others around 로봇청소기") → keyword list mode for the list, then the seed's `ai_overview` (+2, said in the estimate) only to
   propose keywords that are not in the list. Otherwise (a seed alone) the first diagnosis below — unchanged.

### STEP 1 · Parameters and estimate

```bash
python3 {SKILL_DIR}/scripts/aio_parse.py params-aio --seed "<seed>" --gl <kr|jp|us> -o params_aio.json     # limit 300
```

Show the printed `estimate:` line in one sentence and **go on in the same turn**. The limit is 300 by default — the cost is the
same 2 credits at any limit, and a narrow sample is mostly brand keywords (limit 30 left 9 generic keywords of 30 in a bidding
diagnosis). Use a smaller `--limit` only when the user asks for fewer keywords.

### STEP 2 · Fetch (MCP `ai_overview`) — one call

```bash
python3 {SKILL_DIR}/scripts/aio_cache.py lookup --params-file params_aio.json --out part_aio.json   # exit 0 hit · 2 miss
```

On a miss, call the tool with exactly the values in `params_aio.json` plus the protocol fields:

```json
{"keywords": ["<as in params_aio.json>"], "gl": "<gl>", "limit": 300, "volume_threshold": 10,
 "response_format": "download_url",
 "user_query": "<the user's message, verbatim>", "is_skills": true,
 "skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}}
```

- Download: `python3 {SKILL_DIR}/scripts/fetch_download.py "<browser_download_url>" --sha256 <sha256> --size <size_bytes> -o part_aio.json`
  (if it fails or expired, the same with `download_url`).
- Write `meta_aio.json` = `{"cost_detail": {...}, "summary": {...}, "request_detail": {"gl": "<gl>"}}` from the response body
  (cache hit: `{"cost_detail": {"total_cost": 0, "note": "cache hit"}}`).
- `python3 {SKILL_DIR}/scripts/aio_cache.py store --params-file params_aio.json --file part_aio.json --expect <item_count>`
- If downloads are blocked, call again with `"response_format": "json"` and save the response body as is to `part_aio.json`.

```bash
python3 {SKILL_DIR}/scripts/aio_parse.py ai-overview part_aio.json --meta meta_aio.json -o obs.json
```

Exit 4 / `empty_data` (no AIO came back): say so in one line and stop — no table, no estimate of numbers.

### STEP 2b · Keep the question's keywords (read once, no call)

```bash
python3 {SKILL_DIR}/scripts/aio_parse.py keywords obs.json      # volume · keyword, one per line
```

Read the list once against the question. A seed expansion brings searches that only share a word: toys ("dumpling squishy"),
other dishes ("chicken and dumplings"), restaurants and shops ("nan xiang soup dumplings", "five below"), another meaning of
the word. Put a term for each such group in `--off-topic` (a word or phrase inside the keyword, or `re:<regex>`) — they stay in
the keyword table as `off_topic` and leave every rate and the domain ranking. Searches about **another company with the same
name** (a group affiliate, a same-name maker — "(주)비락" dairy vs 비락식혜) go to `--not-brand` instead. When unsure, keep the
keyword (do not exclude to make numbers look better). Say the number excluded and two or three examples in the reply.

### STEP 3 · Dictionary and computation

```bash
python3 {SKILL_DIR}/scripts/domain_alias.py init --owner "<owner>" --owner-alias "<alias>" … --domain <owner domain> \
    --competitor "<name>=<alias1>,<alias2>" … [--competitor-domain "<name>=<domain the user gave>"] \
    [--competitor-domain-default "<name>=<its official domain>"] … --generic "<seed>" \
    [--not-brand "<another company sharing a name>"] … [--off-topic "<term>"] … -o aio_dict.json
#   no owner brand → --no-owner (category mode) · a company dictionary file → client_dict.py import <file> -o client_dict.json, then pass its names
python3 {SKILL_DIR}/scripts/aio_check.py diagnose obs.json --dict aio_dict.json --outdir out --run-date <today> --xlsx --lang <ko|en|ja>
python3 {SKILL_DIR}/scripts/domain_alias.py screen --dict aio_dict.json --obs obs.json --keywords out/aio_keywords.csv -o out/confirm_screen.json
python3 {SKILL_DIR}/scripts/summary.py first --summary out/summary.json --lang <ko|en|ja> [--site-task]
```

Use only aliases the user gave (and, for competitors, obvious official spellings of the names the user gave). Do not add
brands the user did not name, except in category mode where `out/aio_domains.csv` and the bold phrases are shown as candidates.
When the request asks about competitors without naming them ("우리 브랜드와 경쟁사"), name the obvious direct competitors in
the market and say so in the reply.

**Short aliases** (3 characters or fewer: "KB", "DB", "삼성", "한화", "비락") count only as a word of their own, never inside a
`--not-brand` phrase. A short alias that is also a **group name** hits sister companies ("KB" → KB국민카드 · KB국민은행 · KB금융 ·
KB차차차 · KB증권 · KB 법인카드): when you count one (`--confirm`), also pass `--not-brand` for the group's other companies you
know. After `diagnose`, read the printed `short_alias:` lines (what each short alias alone counted, with the words around it);
if another company is among them, `domain_alias.py apply --add-not-brand "<phrase>"` and rerun STEP 3 — no new call. In an
unattended run, confirm a short alias only with those not-brands, and say so.

**Competitor domains by default** — in every run, interactive or not: for each named competitor pass its official domain with
`--competitor-domain-default` (the registrable domain of the brand's own site, e.g. `example-moon.com`; it also counts
`direct.example-moon.com`). Only a domain you are sure of; never a lookalike (`moon-direct.kr`, `example-moon-oneday.kr`) — those
stay third party and are shown as candidates. A competitor with a separate direct-sales site has two official domains (pass
both when you are sure). The reply says competitor citations used these assumed domains. Without any
competitor domain the competitor citation ranking is withheld and hosts are `unclassified`.

### STEP 4 · The one confirmation screen (first diagnosis only)

From `out/confirm_screen.json`, one message section with four parts — never separate questions:

1. Owned-domain candidates (`owned_domain_candidates`, with `reason` stem / title_match and the keywords) — "count these as yours?"
2. Held aliases (`held_aliases`, reason short / duplicate / generic) — "count these?"
3. Competitor domains: the ones counted by default (`competitor_domains_assumed`) — "keep or drop?" — and other candidates
   (`competitor_domain_candidates`, lookalikes included) — "count any of these as a competitor's?"
4. Left out: `excluded_keywords` (off_topic · other_company) and `not_brands` — "anything here that belongs to the question?"

The file also has `watch_candidates`; do not show them (the monthly mode is experimental). End the section with the default:
"If you don't answer, unconfirmed aliases and owned-domain candidates stay out and the competitors' official domains stay in."
When the user answers, apply it with `domain_alias.py apply …` (`--approve-domain`, `--confirm-alias`,
`--approve-competitor-domain`, `--drop-competitor-domain`, `--add-not-brand`, `--add-off-topic` · a new dictionary version) and
rerun STEP 3 on the same `obs.json` — no new call. In an unattended run, write the same four parts as "assumptions used" instead of questions.

### STEP 5 · Reply

1. First line: `scope_line` verbatim (translate nothing in it — it is already in the user's language).
2. The estimate and the actual cost (sum of `cost_detail.total_cost`).
3. `summary_line`s as printed — the first is the **generic-keyword line** (every brand's mention and citation over generic
   keywords; brand keywords apart; `generic_short` when under 30), then owner mention n/d and citation n/d over every AIO
   returned (the volume-weighted value is marked "not the real exposure rate"), registered-brand mention share, the assumed
   competitor domains, up to two "fix first" lines with evidence ids (generic keywords only), stale warning if any.
4. Tables — **each table's caption line carries the stored date range** ("stored 2026-11-29~2026-12-29 · run 2026-12-30"):
   brands over **generic keywords** (mention n/d · citation n/d) next to the same over **brand keywords** and over all; top 10
   domains by rank with party and generic count (`n_keywords_generic`) — Google Shopping card · Google Maps place card · unknown
   are not ranked: one line under the table ("not a domain: Google Shopping card n · …"); two or three evidence rows behind the
   fix-first lines (keyword · brand · matched alias · context · link type · source title · URL). A volume-weighted rate is never
   shown without "(search-demand reference, not the real exposure rate)".
5. Notes when present: `merged_space_variants` (D3), `no_references_field` count (D6), `held_aliases` (D5), "citation above mention"
   (D11), "competitor citation withheld" when no competitor domain is given or assumed, keywords left out (`excluded`: off-topic ·
   other company, with examples) and the not-brand phrases used.
6. The confirmation screen (STEP 4).
7. Files with **full paths**: `out/aio_keywords.csv`, `out/aio_evidence.csv`, `out/aio_owned_urls.csv`, `out/aio_domains.csv`,
   `out/aio_fulltext.csv`, `out/aio_references.csv`, `out/aio_fulltext.html` (the whole AI Overview of every keyword and its references —
   say in one line that the full text is there; do not paste it into the reply), `out/summary.json`, `out/table.xlsx` (headers in the user's
   language; the last sheet «Column guide» explains every column and code — point to it in one line), `out/confirm_screen.json`, `aio_dict.json`.
8. **Last line: `closing_line` verbatim** (the next step chosen by `summary.py`). Do not reword it.

**Before sending, check** (all six): ① first line = `scope_line` ② every rate has n/d ③ no "now / currently shown" wording
④ the confirmation screen is one block with defaults (no watch list) ⑤ full paths ⑥ last line = `closing_line`
⑦ generic and brand keywords are not mixed in one rate without saying so.

Follow-up questions in the same conversation (another owner alias, a domain, "only these 10 keywords") **do not fetch again** — rerun
STEP 3 on the same `obs.json` (with `--watch watch.csv` on `aio_parse.py ai-overview` for a subset: keywords not returned are
`not_returned`). Fetch again only for another seed or market.

## Execution — keyword list mode

The user already manages a keyword list and wants it checked as is. There is no `ai_overview` call (it would re-pick keywords by
volume and drop the ones without an AI Overview): every listed keyword goes through `serp`. The run is stored like a baseline so
that the experimental monthly mode can use it later, but the reply is a diagnosis only.

```bash
python3 {SKILL_DIR}/scripts/aio_parse.py list-input --text "<the keywords as the user wrote them>" [--file <list.csv|.xlsx>] -o list.csv
#   prints the estimate (serp N × 0.1) · over_cap: when more than 50 (first 50 kept, the rest in list_over_cap.csv) · exit 1 = no keyword → ask once
python3 {SKILL_DIR}/scripts/domain_alias.py init …                       # the dictionary, as in STEP 3
python3 {SKILL_DIR}/scripts/run_state.py register --store "$WORK/store" --name "<name>" --gl <gl> --dict aio_dict.json --list list.csv --storage C
```

Then the serp loop of «Experimental — monthly mode · Monthly check» with run ID `baseline` (one keyword at a time, `next` → call → `save`), and
`run_state.py finish --store "$WORK/store" --run baseline --lang <ko|en|ja> --xlsx`. Its lines are the diagnosis:
"AI Overview on n of the N listed (n/N) · n of v with a stored screen (n/valid) · no stored screen · error", the owner's mention
over the AI Overviews and over the list, citation, mention share, fix-first lines. The confirmation screen:
`domain_alias.py screen --dict "$WORK/store/aio_dict.json" --obs "$WORK/store/aio_snapshot_baseline.json" --keywords "$WORK/store/aio_keywords_baseline.csv" --list-mode -o out/confirm_screen.json`
(its watch section is the list itself — not shown). Reply as in STEP 5, files from `upload:`. Say in one line that this skill gives no search
volume (the `volume` column stays empty) and that lm-search-volume-tracker gives it.

- **List + seed**: after the list, run STEP 1–3 for the seed, then `domain_alias.py screen … --exclude list.csv` — its watch section
  holds only keywords the list does not have ("add these?"). The list stays the watch list; nothing is added unless the user says so.
- (Experimental) **Registration** from list mode does **not** run a baseline again — the diagnosis run is the baseline. Only the storage step and
  the scheduled prompt remain (copy or upload the `$WORK/store` files). In list mode, the month of the diagnosis counts as checked:
  a monthly check in that same month makes no call (`start` exit 12) unless the user asks (`--rerun`).
- (Experimental) Core keywords for the `review` alert are the first 20% of the list (no volume to rank by).

## Experimental — monthly mode

**Not offered.** The monthly re-check is kept as an experimental feature: its demand is not shown yet (customers who re-measure
a list monthly are few and use their own tools) and how often the stored screens refresh is not confirmed by the data team.
Never propose it, never put a watch list or a schedule in a first-diagnosis reply, and do not mention it in the closing line.
Run it only when the user explicitly asks to register keywords, re-check them every month, or run "this month's check for
{name}" — then say in one line that it is an experimental feature and that a month with no refreshed screen still costs
0.1 × N. Costs: baseline 0.1 × N (a list-mode diagnosis is already the baseline) · each month 0.1 × N (30 → 3).

### Monthly registration

1. **Storage**, in one message: Drive folder `ListeningMind AI개요점검/<name>/` (D, default — the only choice that runs with the
   computer off, with a cloud schedule) · a local folder of that name (B — the computer and the app must be on) · this conversation
   only (C — no schedule; manual monthly run).
2. Register (watch list: show `watch_candidates` from `out/confirm_screen.json` now and take the answer, default top 30 · cap 50):

```bash
python3 {SKILL_DIR}/scripts/run_state.py register --store "$WORK/store" --name "<name>" --gl <gl> --dict aio_dict.json \
    --keywords out/aio_keywords.csv --top 30 [--pick "<kw>" …] [--add "<kw not in the diagnosis>" …] --storage <D|B|C>
```

3. **Baseline** — every registered keyword through serp, one at a time (the «Monthly check» loop with run ID `baseline`). The first
   monthly comparison is against this baseline, never against first-diagnosis values.
4. Put the files from every `upload:` line in storage (D: Drive `create_file`, `contentMimeType` `application/json` / `text/csv`,
   `disableConversionToGoogleType: true`, `parentId` = the folder · B: they are already in the folder).
5. Scheduled prompt:

```bash
python3 {SKILL_DIR}/scripts/schedule_prompt.py --store "$WORK/store" --lang <ko|en> --folder-url "<folder URL>" --folder-id <ID>
#   local folder (B): --local-path "<folder path>"
```

   Show the printed prompt and its `length:`; give the registration steps for the user's platform (table below). This skill does not
   register the schedule by itself unless the user asks and the host can create one. Monthly, first week. Say in one line each: keep
   the ListeningMind and Drive connector approvals on «Always allow»; for B "the computer and the app must be on then"; a month with
   no new stored screen still gives a 3-line result and costs 0.1 × N.
6. Platforms where an unattended run has not been tested to completion (T7) get the manual line instead of a schedule: "In the first
   week of each month, run 'monthly check <name>'" (`references/platform-schedules.md`).

| Platform | How to register | Runs on · storage |
|---|---|---|
| Claude desktop · Cowork | Scheduled tasks → new task → paste the prompt → monthly. No folder = cloud (Drive D). Choosing a folder turns on «Require this computer» (local B) | cloud / this computer |
| Claude Code desktop tab | Schedule → local task with the folder (B) · catches up one missed run in 7 days | this computer |
| ChatGPT web | Scheduled tasks (Tasks) → paste the prompt → monthly · Drive connector (D) | cloud |
| ChatGPT desktop (local project) | Scheduled tasks on the local project folder (B) · approval policy never → allow the connectors first | this computer |
| Antigravity app | `/automation` in the work folder → paste the prompt → monthly · local folder (B) | this computer |

**The prompt must stand on its own** — a ChatGPT web schedule cannot use a skill installed on a Mac. Always register the full prompt
from the template, never a short "AI Overview check for X".

### Monthly check (with the skill · a person or the schedule)

Fetch the folder's `aio_watch.json`, `watchlist.csv`, every `aio_dict*.json`, `aio_snapshot_*.json`, `run_log_*.csv`,
`aio_trend_*.csv` and `partial_*` into a new work folder `store/` (D), or use the local folder as `--store` (B).

```bash
python3 {SKILL_DIR}/scripts/run_state.py start --store store          # run_id · done · left · estimate · exit 12 = this month already done
```

Exit 12 → no call; say this month is already done (a re-run only when the user asks: `--rerun`). Otherwise, **one keyword at a time**:

```bash
python3 {SKILL_DIR}/scripts/run_state.py next --store store --run <run_id> -o params_serp.json   # exit 10 = nothing left → finish
python3 {SKILL_DIR}/scripts/mcp_cache.py lookup serp --params-file params_serp.json --out serp_rec.json   # hit → save --record serp_rec.json
```

On a miss, call serp with the values in `params_serp.json` plus the protocol fields:

```json
{"keyword": "<as in params_serp.json>", "gl": "<gl>", "features": ["ai_overview"], "response_format": "download_url",
 "user_query": "<the user's message, verbatim — or the scheduled prompt's first line>", "is_skills": true,
 "skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}}
```

**Read the response first**, then (never in the same step as the call):

```bash
python3 {SKILL_DIR}/scripts/fetch_download.py "<download url>" --sha256 <sha256> --size <size_bytes> -o <download_to from next>
python3 {SKILL_DIR}/scripts/run_state.py save --store store --run <run_id> --keyword "<keyword>" \
    --envelope '{"result":"OK","reason":"SUCCESS","collected_at":"<collected_at, or leave the key out when the response has none>","cost_detail":{"total_cost":<cost>}}' \
    --file <download_to> --record-out serp_rec.json
python3 {SKILL_DIR}/scripts/mcp_cache.py store serp --params-file params_serp.json --file serp_rec.json   # skipped for empty data
```

- No `download` in the response (empty data): `save … --envelope '<the same fields>'` without `--file`.
- A failed call: `save … --failed "<the tool's own reason>"` — it is retried once in the same run; `Too Many Requests` → wait a little first.
- Each `save` appends one line to `partial_<run_id>.jsonl` and every 10 calls prints `upload: partial_<run_id>_c010.jsonl` — upload
  it at once (D). If the run is cut off, the next run with the same run ID calls only what is left.

When `next` says nothing is left (or you must stop early):

```bash
python3 {SKILL_DIR}/scripts/run_state.py finish --store store --run <run_id> --lang <ko|en|ja> --xlsx
#   exit 0 ok / no_new_snapshot · exit 3 partial (keywords left) · exit 5 failed (every call failed)
```

`finish` decides everything and prints `scope_line` · `summary_line` · `closing_line` and `upload:`:

- `ok` — `aio_snapshot_<run>.json` (raw bodies kept), `aio_changes_<run>.csv`, `aio_keywords_<run>.csv`, `aio_evidence_<run>.csv`,
  `aio_owned_urls_<run>.csv`, `aio_domains_<run>.csv`, `aio_fulltext_<run>.csv` · `aio_references_<run>.csv` · `aio_fulltext_<run>.html` (this
  month's whole AI Overview per keyword), `aio_summary_<run>.json`, `aio_trend_<run>.csv`, `table_<run>.xlsx`, run_log.
- `no_new_snapshot` — nothing refreshed: no snapshot, baseline and latest snapshot unchanged, run_log + trend row + `aio_keywords_<run>.csv`, `aio_evidence_<run>.csv` and `aio_fulltext_<run>.*` (each keyword's state, freshness, stored date and the evidence behind its flags — the proof of the run), **3 lines**
  ("run complete · refreshed 0/30 · change cannot be judged" · last stored range · next check).
- `partial` — keywords left: run_log `status=partial` with the number left; nothing else changes.
- `failed` — every call failed: tell the user now, with the tool's reason.

Upload every `upload:` file as a new file. Reply (or the schedule's result): the printed lines in order — **first line `scope_line`,
last line `closing_line`** — then, when present, the change list (keyword · change · confidence · previous → this stored date),
alerts in words (`review` · `act` · `collection_check`), not-refreshed keywords, credits, files. A change seen once is "observed";
say "confirmed" only for `confidence = confirmed`. With `insufficient_sample`, give per-keyword changes only, no rate comparison.
Rates of runs with different compared sets are never chained or added up.

**Dictionary changes between runs** (a new alias, an approved domain): `domain_alias.py apply … --store store` writes
`aio_dict_v<n>.json` and `dict_history_v<n>.csv`; the next `finish` recomputes the previous side from its stored raw body and marks
`dict_recomputed`. Differences from a dictionary change are never alerts.

**File rules (D and B)**: never edit, rename or delete a file once written — a Drive connector can only add files. Same name →
`_r2`; one `run_log_<YYYYMMDD-HHMM>.csv` per finish/log (same minute `_2`).

## One keyword

After a diagnosis or a monthly run, "show me {keyword}" → read that keyword's rows in `aio_keywords*.csv` and `aio_evidence*.csv`
and the observation in `obs.json` / the snapshot: the body units (in order, with emphasis marked), the cited references (title ·
host · party), and its evidence ids. No new call. For the keyword's search context, point to lm-search-context.

## Output

`aio_keywords.csv` — one row per keyword (schema `aio-keywords/v1`): keyword · variants · query · volume · collected_at · state ·
freshness · kw_type (generic · brand · off_topic · other_company) · `mention:<brand>` · `emph:<brand>` · `title:<brand>` · `cite:<brand>` · `body_link:<brand>` · `cite_any:<brand>` ·
top_domains · evidence_ids · note · dict_version. `aio_evidence.csv` · `aio_owned_urls.csv` · `aio_domains.csv` (rank · domain ·
raw_hosts · n_keywords · n_keywords_generic · party — ranked domains first, card sources after them with no rank) · `summary.json`
(`kw_types`, `*_generic` rates, `card_sources`, `competitor_domains_assumed`, `excluded`, `short_alias_hits`) ·
`aio_fulltext.csv` (keyword · query · collected_at · state · **body = the whole AI Overview, never cut** · n_references · references) ·
`aio_references.csv` (one row per reference: title · source · url · host · party · snippet) · `aio_fulltext.html` (pick a keyword → its full
text and references) · `table.xlsx` — **first sheet «요약» / «要約» / «Summary» in the user's language**: scope with the stored date
range, 1. conclusion (three sentences: the owner on generic keywords and its rank among registered brands, the generic keywords
that mention only competitors, the most-cited sources and the owner domain's rank), 2. key numbers (every brand: generic mention
and citation n/d and rate, brand-keyword and all mention), 3. implications and priorities P1… (rule-picked, marked [estimate]:
competitor-only keywords, third-party sources to reach, mentioned-but-not-cited keywords, the most-cited owned page, next step),
how to read, summary lines, evidence examples; every other sheet has headers **and code values** in the user's language (CSV
files keep the codes); sheets «AIO full text» · «AIO references»; last sheet
«Column guide» = every column's name · meaning · example · how it is counted, and every code value — the same text as `references/metrics-schema.md`) · monthly `aio_changes_<run>.csv` · `aio_trend_<run>.csv` · `run_log_*.csv`. Every column and
code: `references/metrics-schema.md`. Produce the files themselves; do not stop at a plan.

## 4-Label

| Label (code) | In this skill |
|---|---|
| `[actual data]` (`actual_data`) | AIO bodies, references and stored dates returned by the tools, and the fixed arithmetic on them |
| `[estimate]` (`estimate`) | Owned-domain candidates, held aliases, competitors' official domains counted by default, the "fix first" pick, the stale warning |
| `[assumption]` | 90 days, unit costs, the 50-keyword cap, limit 300, fewer than 30 generic keywords as "short". (Minimum sample 10 pairs / 50%, core keywords top 20%, −10%p and 2 runs in a row are confirmed — owner approval 2026-12-29) |
| `[data gap]` (`data_gap`) | `no_snapshot`, `error`, `not_returned`, `no_references_field`, `unknown` hosts |

Interpretation sentences carry `[해석]` / `[interpretation]`.

## Limits

- One stored mobile screen per keyword per date. AI Overviews change every few days; a single change is only "observed".
- Not measured: real impressions, clicks, AI Mode, ChatGPT, Gemini app, Naver AI Briefing. Volume-weighted rates are a search-demand
  reference, not reach.
- When the response does not tie a sentence to a source, the evidence row says `same_screen`.
- A Google redirect link (`/goto?url=…`) has no host; its citation cannot be judged (`unknown`).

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
#    ai_overview: aio_cache.py lookup …   ·   serp: mcp_cache.py lookup serp …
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
differs). `browser_download_url` expires in minutes; `download_url` lasts 2–3 days. The downloaded file holds only the `data`
array — `collected_at`, `cost_detail` and `summary` are in the response body, so copy them into the meta / envelope as shown.

### Same call twice is not allowed

Check the cache before every call and store the response after it. Never summarize or trim a response before storing it.

### One call at a time

Make calls one after another, never in parallel (the account allows one call at a time). **Read each response before running the
save command for it** — never send the save in the same step as the call (the values come from the response). On
`Too Many Requests`, wait a little and retry the same call once; report any other failure reason as the tool gave it
(`Insufficient Lima`, `Account Locked` …).

## Don'ts

- Do not present a stored screen as what users see now; do not drop or reword the `scope_line`.
- Do not give a rate without its denominator, and do not write 0% for a zero denominator or a missing domain.
- Do not count "AIO disappeared" from `no_snapshot` or `error`; do not count a not-refreshed month as absence.
- Do not compare a month with the first diagnosis — compare with the serp baseline and the previous valid observation.
- Do not call a single change confirmed; do not compare rates on an insufficient sample; do not chain rates of different sets.
- Do not count a reference title as a citation, or a held alias as a mention, before the user confirms it.
- Do not ask more than the one confirmation screen; do not wait for approval of a small run.
- Do not offer the monthly mode or a watch list; do not rank Google Shopping / Maps cards or unknown hosts as domains.
- Do not show a volume-weighted rate as exposure; do not lead with a rate that mixes brand keywords into generic ones.
- Do not count a short alias inside another company's name; do not keep searches unrelated to the question in the rates.
- Do not withhold competitor citations only because no one answered — count the official domains by default and say so.
- Do not run AI Optimizer or AOO, and do not name an engine they are not confirmed to support.
- Do not ask for an API key; do not write outputs to a temp folder; do not edit or delete a file in the storage folder.
- Do not register a short schedule prompt; do not change the baseline from a partial run.
