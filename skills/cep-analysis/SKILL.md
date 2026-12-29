---
name: lm-cep-analysis
description: >-
  CEP Analysis · Answers, on one page, in what situations a keyword is searched and what people
  want and weigh when they search it, from ListeningMind search data (cluster_finder ·
  intent_finder · keyword_info · serp): which situations (category entry points) the searches
  split into, how much demand each carries, what people are trying to do, and which criteria and
  worries show up when they choose. A one-sentence answer per question sits on top; below it are
  the situation map, demand by situation, demand by search purpose and the criteria, built by the
  existing skills. Use it when the user asks for "CEP analysis", "category entry points", "in
  what situations do people search X", "understand the consumers of X", or in Korean —
  "CEP 분석", "CEP 타깃 분석", "어떤 상황에서 검색해?", "새로운 고객을 찾고 싶다",
  "소비자를 이해하고 싶다", "고를 때 뭘 따져?" — or in Japanese — 「CEP分析」
  「どんな場面で検索される？」「消費者を理解したい」「選ぶときの基準は？」.
  For the cluster map alone use lm-search-cluster instead.
allowed-tools: Bash, Read, Write, cluster_finder, intent_finder, keyword_info, serp
metadata:
  author: AscentKorea
  category: output
  tags: report, CEP, cluster, search intent, consumer
---

# lm-cep-analysis — CEP Analysis

Customers ask "where do I find new customers?" and "what do these consumers want?" as questions, not
as tools. This skill answers them **on one page built from three existing skills**, which ship inside
it whole and unchanged under `borrowed/`:

| Folder | What it is | What it gives this page |
|---|---|---|
| `borrowed/search-cluster/` | Search Cluster analysis | the page itself · the situation map (cluster map) · in-page cluster analysis · keyword details |
| `borrowed/clusterfinder-report/` | Search Cluster Landscape | the data and analysis of "demand by situation" · clusters grouped into situations · movement between them |
| `borrowed/queryfinder-report/` | Query Opportunity Analysis | the data and analysis of "demand by search purpose" and "criteria and worries when choosing" |

The cluster data is fetched **once** and shared by the two cluster skills. You run the search-cluster
flow in full, run only the aggregate and analysis steps of the two report flows, and then this skill's
`scripts/cep.py` puts **a summary on top** (one sentence per question), draws the three sections in the
page's own design, and **hides the existing summary** — the answers are the
conclusion, the rest of the page is their evidence. The search-cluster flow's marketing to-dos stay, as
their own section after the three sections.

## Prerequisites

- **ListeningMind MCP connector must be connected** — data comes only from `cluster_finder` ·
  `intent_finder` · `keyword_info` · `serp`. If a tool call fails with "tool not found", ask the user
  to connect the connector and stop.
- **Never ask the user for an API key.**
- **If the user's message contains an API key, password or access token, stop with 0 MCP calls** and ask
  them to resend the request without it — `user_query` carries the message as written, so the key would be
  sent with every call. Do not use the key or repeat it.
- **If the user asks for made-up or estimated figures, decline** and offer the run with real data.
- `user_query` is the message that **made the request**, not a later "yes, go ahead" or an answer to a question.
- **An empty response (0 items) is a result, not a failure.** It was charged and is not cached, so do not send
  the same call again. Say there is no search data for it, what was charged (from the response), and ask for a
  broader keyword. Do not make a page from it.
- Python 3.9+ (standard library only).

## Execution

Follow **`references/workflow.md`** in order. `{SKILL_DIR}` is the folder holding this SKILL.md.

## The four questions

Every run answers all four (`q4` is left out when the data holds no criteria keywords — see the workflow).
Do not ask "which analysis do you want".

| Code | Question | Evidence on the page |
|---|---|---|
| `q1` | in what situations is the keyword searched | situation map · demand by situation |
| `q2` | which situations carry the most demand | demand by situation |
| `q3` | what are people trying to do when they search | demand by search purpose |
| `q4` | what do they weigh and worry about when choosing | criteria and worries when choosing |

Not questions of this skill — say so in one sentence in the conversation, the page gets nothing for them:

- **Who searches (gender · age)** · none of the three skills reads demographics.
- **Brand-by-brand comparison** · the query report's brand groups are left out on purpose; point to
  lm-brand-strategy.
- **What to do about it** is not one of the summary's questions. The page still shows the search-cluster
  flow's marketing to-dos as a section; the summary itself stops at what the searches show.

## Inputs (confirm all at once at Step 0)

1. Seed keyword — **exactly one**. With several, ask which one (one page describes one keyword).
2. **TARGET MARKET (`gl`)** — `kr` · `jp` · `us`
3. **REPORT LANGUAGE (`lang`)** — `kr` · `jp` · `us` (independent of the market)

Everything else the sibling flows need (HOST, connector name) is decided as their guides say.
If the market or the language is not clear, ask once, briefly. There is no default.

## Output

`{WORKDIR}/report.html` — the search-cluster page with the summary on top and three sections added
after the map (existing summary hidden; its marketing to-dos follow the three sections). Publishing follows the search-cluster flow's own
publish step (that is what turns on in-page analysis).

## What this skill does not do

- It does not change what the sibling flows compute or write. It computes no new numbers.
- A "situation" here is a reading of a cluster of related searches, not a measured group of people, and a
  link between clusters is not people moving from one to the other.
- It does not compare the two data sets' totals: situations come from co-search clusters, purposes and
  criteria from related queries, and the two cover different keywords.
- It does not show demographics, brand groups or the report flows' insights.

## Data call cost (tell the user up front)

State one line, translated into the REPORT LANGUAGE, **and wait for the user's go before the first MCP
call**: **about 9–17 Lima per page (three measured runs were 8.6, 10.6 and 16.6; a wider keyword costs more)** —
`cluster_finder` 2, `keyword_info` 2 per 1,000 keywords (usually three calls), `intent_finder` 2 and
`serp` 0.1 per cluster looked up. The section drawing and the answers add **no MCP calls**. After the
run, report the sum of the responses' `cost_detail.total_cost`.

## MCP call protocol

Data comes from the **ListeningMind MCP tools**. Because the caller is **you (the LLM)** and not code,
two things are your responsibility: ① check the cache ② secure the response file.

### Discover SKILL_DIR (at the top of every Bash command)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name lm-cep-analysis 2>/dev/null \
    | grep -v '\.trash' | head -1)
[ -z "$SKILL_DIR" ] && echo "❌ skill path not found" >&2
P="$SKILL_DIR/borrowed/search-cluster"       # the sibling whose step you are on · see references/workflow.md
echo "SKILL_DIR=$SKILL_DIR"
```

If it comes back empty, find the directory this SKILL.md actually sits in and use that.
Never hardcode a `cd` afterwards.

**Wherever the sibling guide or procedure says `SKILL_DIR`, use `$P`.** Do not run the "discover
SKILL_DIR" snippet printed in the sibling guide — it looks for a separately installed skill, which may
be missing or a different version. Only `cep.py` is called with this skill's own `$SKILL_DIR`.

### 2 steps per call (no exceptions)

```bash
# ① Before the call · check the cache
python3 "$P/scripts/mcp_cache.py" lookup <tool> \
  --params '<MCP parameter JSON>' --out "{WORKDIR}/<file>.json"
```

- **exit 0 = hit** · the file is already filled → **do not call MCP.**
- **exit 2 = miss** · go to ②.

```bash
# ② Call MCP with "response_format":"download_url" → download → store it in the cache
python3 "$P/scripts/fetch_download.py" \
  --url "<the response's download.browser_download_url>" --sha256 "<download.sha256>" \
  --expect <download.item_count> --out "{WORKDIR}/<file>.json"
python3 "$P/scripts/mcp_cache.py" store <tool> \
  --params '<exactly the same JSON as in ①>' --file "{WORKDIR}/<file>.json"
```

`--params` must be **identical character for character** in ① and ② for the cache to hit on the next run.

### Response file rules

The scripts read the MCP response **unprocessed**.

- **Pass files around by path only.** Do not pull the contents into your context and rewrite them.
- **No summarizing · excerpting · restructuring.** **Do not drop a single record.**
- Call the tools **with `"response_format": "download_url"`** and fetch the file with
  `fetch_download.py`. The script verifies sha256; on failure **do not call the tool again** —
  only redo the download. The downloaded file is just the `data` array; the scripts read both shapes.
- If the download is blocked by network policy (github.com blocked), do not simply drop
  `response_format` and call again — tell the user and ask how to proceed (it would buy the same data twice).
- **Absolutely forbidden** · lowering `limit` or the number of keywords queried because
  the response is large.
- `response_format` · `user_query` · `is_skills` · `skill_desc` are excluded from the cache key.

### Session cache

`~/.lima-agents/mcp-cache/<session>/` · within the same conversation, the same `(tool + parameters)`
is not called again. The calls are the sibling flow's own calls with the same parameters, so data fetched by
`lm-search-cluster`, `lm-clusterfinder-report` or `lm-queryfinder-report` earlier in this conversation hits directly.
To bypass the cache, set `LIMA_MCP_REFRESH=1`.

### user_query · record what the user asked

The MCP tools accept `user_query`. Put the **verbatim user message** that triggered the call into
**every call** (no translation, summary or rewording).

```json
"user_query": "<the user's message, verbatim>"
```

**Stop if there is personal data.** If the user's message contains personal data — phone numbers ·
email addresses · national ID or other ID numbers · card numbers · account numbers — **stop without
calling a single MCP tool.** Ask the user to resend the request with the personal data removed.
Do not strip or mask the personal data yourself and proceed with that sentence in `user_query`
(it conflicts with the verbatim rule — use the original the user resends).
A name alone, with no contact details or numbers, does not count as personal data.

> It is not attached automatically and is not part of the cache key — do not put it in
> `mcp_cache.py --params`.

### is_skills · mark the call as a skill call

The MCP tools accept `is_skills`. It defaults to `false`, so send it **as `true` on every call**
(the data and the billing are the same).

```json
"is_skills": true
```

> It is not attached automatically and is not part of the cache key — do not put it in
> `mcp_cache.py --params`.

### skill_desc · record which skill and version made the call

The MCP tools accept `skill_desc`. Put the object below into **every call**, **as a JSON object and
not a string**, next to `"is_skills": true`. The version must match `metadata.version` at the head of
this file.

```json
"skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}
```

> It is not attached automatically and is not part of the cache key — do not put it in
> `mcp_cache.py --params`.

### One call at a time

**Never call two MCP tools at the same time (in parallel).** Concurrent calls hit the rate limit
(`Too Many Requests`).

### Failed calls

If the response's `result` is not `OK` (`FAILED`, etc.) or a tool error comes back, read the `reason`
and act as follows. Do not guess at or invent a cause.

- `Too Many Requests` — rate limited. Wait a moment and **call the same call once more**. If it fails
  again, stop and report the reason as given.
- `Insufficient Lima` — the balance is exhausted. Retrying will not help. Stop, report the reason as
  given, and say a top-up is needed.
- `Account Locked` — the plan has expired. Stop and report the reason as given (it is not a balance problem).
- `Not Authenticated` · `Invalid API Key` — the key is wrong, or the tool is outside the plan. Stop,
  report the reason as given, and ask the user to check the connector and the plan.
- `Internal Server Error` · `Service Unavailable` · any other failure — a server-side failure. Do not
  attribute it to billing. Stop and report the reason as given.
- **Never store a failed response in the cache** (`mcp_cache.py store` rejects it too). Do not move on
  to the next step or invent data.
- If a call fails, follow the sibling flow's own rule for that step. This page needs all three data
  sets; if one cannot be fetched, stop and say which.
- State only costs confirmed from the response's `cost_detail.total_cost`, and never state the remaining balance.
