---
name: lm-regular-check
description: >-
  Search Demand Check · A monthly check of the customer's own keyword list (product line ·
  group ours/competitor/category/watching · keyword) with ListeningMind MCP (keyword_info,
  plus intent_finder · trend_finder · serp for causes). Code builds a snapshot CSV with the same
  columns every month, a one-screen summary (what changed, max 5 lines, with our and competitor
  values · us vs competitors table), cause notes for the top 3 changes with evidence strength,
  follow-up of last month's watch list and action log, and a state file the next run picks up.
  Every number is re-checked against the raw data. Several brands or advertisers can run from
  one file. Optional weekly issues (off by default) read Google Trends in a browser. Use it for
  "monthly search check", "monthly keyword report", "update our keyword list", or Korean —
  "검색 수요 정기 점검", "월간 검색량 점검", "키워드 목록 월간 갱신", "정기 점검" — or Japanese —
  「検索需要の定期点検」「月次キーワード点検」. For a one-off why-did-it-change diagnosis of
  one keyword, use lm-search-demand-report instead.
allowed-tools: Bash, Read, Write, keyword_info, intent_finder, trend_finder, serp, path_finder, cluster_finder
metadata:
  author: AscentKorea
  category: output
  tags: monitoring, monthly, keyword list, snapshot, competitor, search volume
---

# Search Demand Check (monthly · optional weekly issues)

The customer brings **their own keyword list** and gets the same table every month, a short
"what changed" summary, cautious notes on why, and a file the next month continues from.

**When it can run.** A month's search volume arrives early the next month, so the monthly report
for November is made in early December — never in November's last week (the build refuses it).
In a month's last week only the weekly issue digest is possible. Say this when the user asks for
a schedule.

**First run** gives a baseline (last month's values) and "what comes this month and next"
(last year's month-to-month ratios around the same months). Later runs add the follow-ups.

**Code builds every number, table and page.** `scripts/rc.py` reads the raw MCP files and renders;
you (the LLM) only fetch data, explain the plan and cost, and write `notes.json` (headlines,
cause notes, watch list). `scripts/verify.py` re-checks every number and link separately.
Never hand-write the HTML or type a number into the page.

## Prerequisites

- ListeningMind MCP connected. Do not ask for an API key or look for one.
- Python 3 standard library only.
- Weekly issues only: a browser tool (Claude in Chrome or similar). Without one, skip the weekly
  part and say so in one line. The weekly step **downloads a CSV file** from Google Trends —
  tell the user before running it, since the download needs their confirmation.

## Inputs

Ask for everything missing **in one message**, then stop until the user answers.

| Input | When | Required | Default |
|---|---|---|---|
| Keyword list · product line, group, keyword (optional brand / item columns) | first run | **yes** | — |
| Market | first run | no | `kr` · others only when the user turns them on |
| Report language | first run | no | language of the request |
| Output columns (their own monthly report form) | first run | no | `scripts/config.json` default |
| Weekly issues on/off and interest category | first run | no | **off** |
| Questions to answer every month (concerns) | first run | no | — |
| Action log · date, what, related keywords | every month | no | — |
| Last state file `state.json` | every month after the first | yes if it exists | read from the work folder |

- The list can be pasted (tab or comma separated) or uploaded as CSV · TSV · xlsx. Header names
  in Korean, English or Japanese are accepted (see `headers` in `scripts/config.json`).
- **Group** must be one of 우리 · 경쟁사 · 카테고리 · 지켜보는 것 (ours · competitor · category · watching),
  **or a concern**: a value starting with 고민 · 질문 · concern · question · 悩み (e.g. `고민 1 소량 김치`).
  A concern groups the keywords that answer one of the user's questions; the monthly page
  answers each concern with its keywords, their total and an evidence strength. Suggest concerns
  when the user describes questions they want answered every month.
- **Several brands / advertisers in one file**: add a brand column. Each brand gets its own CSV
  and page; one `keyword_info` call covers all of them.
- **No list yet**: ask for the brand name and product names, draft a list in the three-column
  form (you may use one `intent_finder` call after showing its cost), show it, and **wait for
  the user to confirm or edit it**. Never run the check on a list the user has not confirmed.
- **State file**: if `{WORKDIR}/state.json` exists, read it automatically. If this is not the first
  month and it is missing (web chat loses files between conversations), ask the user to upload
  it. If they have none, run as a first check and say the follow-up section will be empty.

## Execution

Read `references/monthly.md` before the first step. Read `references/weekly.md` only when the
user turned weekly issues on.

| Step | What | Who |
|---|---|---|
| 0 | Collect inputs · set up `{WORKDIR}` | ask once |
| 1 | `rc.py ingest` → `keywords.json` · show counts per brand / product line / group | code |
| 2 | `rc.py plan` → **show keyword count and expected Lima, get a yes** | code + ask |
| 3 | `rc.py request` → `keyword_info` per batch file (1,000 keywords each) | MCP · one call at a time |
| 4 | `rc.py changes` → what changed + the top 3 cause targets | code |
| 5 | **Ask separately** whether to look for causes (cost per item) · if yes, collect | ask + MCP |
| 6 | Write `notes.json` (headlines · causes · watch list · follow-up notes) | **LLM** |
| 7 | `rc.py build` → CSV · page · `state.json` | code |
| 8 | `verify.py --stamp` on every page · fix and rebuild until it passes | code |
| 9 | Hand over: page(s), CSV(s), `state.json` · remind them to keep `state.json` | LLM |
| W | (weekly on, once a week) `references/weekly.md` · each run is saved into `state.json` | browser + MCP + code |

Weekly findings flow into the next monthly report: "follow-up of weekly findings" checks each
one against monthly volume (confirmed · did not grow · not on the list), and new terms seen in a
week become "suggested additions for next month". The user decides whether to add them.

### Settings live in `scripts/config.json`

Thresholds (1,000 · ±30% · 300 · top 3 · max 5 lines), ranking weights per group, snapshot
columns, accepted header and group names, range-market steps and the causal words that are
blocked are all in that file. Change values there, not in the scripts — `verify.py` reads the
same file, so a changed rule is also enforced by the check.

## MCP call protocol

### Discover SKILL_DIR (at the top of every Bash command)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name lm-regular-check 2>/dev/null \
    | grep -v '\.trash' | head -1)
[ -z "$SKILL_DIR" ] && echo "❌ skill path not found" >&2
echo "SKILL_DIR=$SKILL_DIR"
```

If it comes back empty, find the directory this SKILL.md actually sits in and use that.

### Rules

- **One call at a time, per account.** ListeningMind MCP accepts one call at a time. Never put two
  ListeningMind tool calls in one response; wait for the previous response first. Leave 1 s or
  more between calls (`sleep 1`).
- **Two steps per call** · ① `mcp_cache.py lookup` (exit 0 = hit, do not call · exit 2 = miss),
  ② call MCP, save the raw response to `{WORKDIR}/raw/<file>.json`, then `mcp_cache.py store` with the
  identical `--params` / `--params-file`.
- **`keyword_info` and `serp` use `"response_format": "download_url"`.** Fetch with
  `scripts/fetch_download.py --url <browser_download_url> --sha256 <sha256> --expect <item_count> --out <file>`.
  Do not call the tool again when a download fails; retry the download.
- **Save raw responses unchanged.** No summarizing, excerpting or dropping records — the build
  and the check read them as they are.
- **Retry transient failures** (`Too Many Requests` · `Internal Server Error` · `Service Unavailable`):
  wait 5 s and repeat, then 15 s once more. If it still fails, go on without that item and say so.
- **Stop on failures retrying cannot fix** (`Insufficient Lima` · `Account Locked` ·
  `Credit Limit Exceeded` · `Invalid API Key` · `Not Authenticated`): pass the reason on exactly as
  given and stop. Never guess at a cause the response does not state.

### user_query · record what the user asked

The MCP tools accept `user_query`. Send the user's message **verbatim** — no translation,
summary or rewording. If the message contains personal data (phone numbers, email addresses,
ID / card / account numbers), **stop before any MCP call** and ask them to resend it without
that part.

```json
"user_query": "<the user's message, verbatim>"
```

### is_skills · mark the call as a skill call

It defaults to `false`, so send it **as `true`** on every call:

```json
"is_skills": true
```

### skill_desc · record which skill and version made the call

Send this **as a JSON object** (not a string), next to `"is_skills": true`, on every call:

```json
"skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}
```

> None of the three is attached automatically, and none is part of the cache key — do not put
> them in `mcp_cache.py --params`.

### Credits

Show the estimate from `rc.py plan` **before** calling anything and wait for a yes. After the run,
state only what the envelopes' `cost_detail.total_cost` confirm. Never state a remaining balance.
Do not put costs or tool names in the report page.

## Output

Per brand in `{WORKDIR}/out/<brand>/`:

- `snapshot_<YYYY-MM>.csv` — same columns every month (default: product line, group, keyword,
  this month, last month, same month last year, vs last year, vs last month, retrieved, source)
- `check_<YYYY-MM>.html` — one page: what changed · answers to concerns (with "who searches"
  in Korea) · what comes this month and next · us vs competitors · causes · follow-up (watch list,
  weekly findings, action log) · next watch list and suggested additions · full table · settings and files
- `check_<YYYY-MM>.verify.json` — the check result

And `{WORKDIR}/state.json` — this month's values, watch list and action log for the next run
(the previous one is kept as `state_<previous month>.json`).

## Number rules (enforced by code and by the check)

- Default comparison is **the same month last year** (seasonal searches make last month misleading).
- When the comparison month is below `small_base` (300), **no %** — the two values side by side.
- In range markets (jp · us) a difference of one step or less is shown as **within the no-change range**.
- Typo variants that return identical 48-month values are **not added twice** to any total.
- An action's before/after is never read against last month alone: the page puts this year's
  ratio next to the same period last year and the category's ratio.
- Every number on the page carries `data-src`; numbers without it, or links not found in the raw
  files, fail the check.

## Don'ts

- **Never invent numbers, causes or links.** Numbers go into `notes.json` only as tokens; links
  only if they appear in a saved raw file.
- **Never state a cause as fact.** Write the evidence, its strength (strong / medium / weak) and
  mark "cause not confirmed" when it is. Causal wording is blocked by the build.
- Do not run cause searches, extra markets or weekly issues without asking — each costs Lima.
- Do not repeat monthly tables in the weekly page. Other countries are reference only; to-dos are
  written for the customer's own market.
- Do not call search results "current" — give the collection date.
- Do not hand-write HTML or edit the generated page; change `notes.json` or `config.json` and rebuild.
