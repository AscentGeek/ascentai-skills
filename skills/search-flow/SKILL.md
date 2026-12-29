---
name: lm-search-flow
description: >-
  Search Flow Check · Answers three questions about how searches connect, from ListeningMind
  search-path data (path_finder · keyword_info · serp), on one page: what people search before
  and after a keyword, how the paths changed against 3 · 6 · 9 · 12 months ago, and which brands
  a non-brand search leads to. A one-sentence answer per question sits on top; below it are the
  main routes and branch points and the past-vs-now path maps, built by the existing skills.
  Use it when the user asks "what do people search before and after X", "which brand does
  this search lead to", "did the search path change", or in Korean — "검색 흐름 확인",
  "검색 경로를 알고 싶다", "이 검색 앞뒤로 뭐가 이어져?", "논브랜드 검색에서 어느 브랜드로
  이어져?", "과거와 지금 검색 경로가 달라졌어?" — or in Japanese — 「検索フロー確認」
  「この検索の前後に何が続く？」「どのブランドに流れる？」「検索経路は変わった？」.
  To compare two different keywords use lm-context-comparison instead.
allowed-tools: Bash, Read, Write, path_finder, keyword_info, serp
metadata:
  author: AscentKorea
  category: output
  tags: report, search path, search flow, brand
---

# lm-search-flow — Search Flow Check

Customers ask about search paths as questions, not as tools: "what comes before and after this
search?", "which brand does it lead to?", "did it change?", "do people really go from A to B?".

This skill answers them **on one page built from three existing skills**, which ship inside it whole
and unchanged under `borrowed/`:

| Folder | What it is | What it gives this page |
|---|---|---|
| `borrowed/context-comparison/` | Context Comparison | the page itself · two path maps side by side · similarities · differences · in-page questions |
| `borrowed/pathfinder-report/` | Search Journey Analysis | the data and analysis of the journey section · flow diagram · top 5 main routes · key branch points |
| `borrowed/search-context/` | Search Context analysis | its map is the comparison page's "now" map; its script supplies the before/after counts |

The data is fetched **once** and shared. You run the comparison flow in full, run the journey steps
of the pathfinder flow on the same path file, and then this skill's `scripts/flow.py` puts **an answer
box on top** (one sentence per question), draws the **journey section** before the maps in the page's own design, and **hides the
summary** — the answers are the conclusion, the rest of the page is their evidence. The comparison
flow's marketing to-dos stay on the page as that flow wrote them.

## Prerequisites

- **ListeningMind MCP connector must be connected** — data comes only from `path_finder` ·
  `keyword_info` · `serp`. If a tool call fails with "tool not found", ask the user to connect the
  connector and stop.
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

## The three questions

Every run answers all of them that apply. Do not ask "which analysis do you want".

| Code | Question | Answered |
|---|---|---|
| `q1` | what is searched before and after the keyword | always |
| `q3` | what changed against the past | always · PERIOD from the request, **`6m` when none is given** |
| `q2` | which brands a non-brand search leads to | when the seed has no brand name in it |

Not questions of this skill — say so in one sentence in the conversation, the page gets nothing for them:

- **Drop-off, conversion, purchase rates** · search paths show only the order of searches. If that is
  the only thing asked, make 0 MCP calls and stop.
- **"Do people move from A to B?"** · not answered by any skill: the paths are links between related searches
  and carry no count of people or sessions, so a move from A to B cannot be measured. Say so.
- Comparing the path maps of two different keywords · point to lm-context-comparison.

## Inputs (confirm all at once at Step 0)

1. Seed keyword (one)
2. **TARGET MARKET (`gl`)** — `kr` · `jp` · `us`
3. **REPORT LANGUAGE (`lang`)** — `kr` · `jp` · `us` (independent of the market)
4. PERIOD `3m` · `6m` · `9m` · `12m` — use `6m` when the user gives none (do not ask)
5. `q2` → the user's own brand, if they named one (optional). The brand list itself is built from the
   path data in Step 4 — do not ask the user for it.

Everything else the sibling flow needs (path count, HOST, connector name) is decided as its guide says.
If the market or the language is not clear, ask once, briefly. There is no default.

## Output

`{WORKDIR}/report.html` — the comparison page with the answer box on top and the journey section before the maps (summary hidden; the marketing to-dos stay). Publishing follows the sibling flow's own publish step (that is what turns on in-page analysis).

## What this skill does not do

- It does not change what the sibling flow computes or writes. Only the summary section is hidden on the page.
- It does not answer drop-off or conversion (not in the data).
- It does not turn path counts into people, sessions or shares of all searches.

## Data call cost (tell the user up front)

State one line, translated into the REPORT LANGUAGE, **and wait for the user's go before the first MCP
call**: **about 7 Lima per page (estimate)** — the comparison flow's own cost. The journey section and the answers add **no MCP calls**; they use the path
and keyword files the comparison flow already fetched. After the run, report the sum of the responses'
`cost_detail.total_cost`.

## MCP call protocol

Data comes from the **ListeningMind MCP tools**. Because the caller is **you (the LLM)** and not code,
two things are your responsibility: ① check the cache ② secure the response file.

### Discover SKILL_DIR (at the top of every Bash command)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name lm-search-flow 2>/dev/null \
    | grep -v '\.trash' | head -1)
[ -z "$SKILL_DIR" ] && echo "❌ skill path not found" >&2
FLOW=context-comparison              # the sibling flow whose guide you are following · or search-context
P="$SKILL_DIR/borrowed/$FLOW"
echo "SKILL_DIR=$SKILL_DIR"
```

If it comes back empty, find the directory this SKILL.md actually sits in and use that.
Never hardcode a `cd` afterwards.

**Wherever the sibling guide or procedure says `SKILL_DIR`, use `$P`.** Do not run the "discover
SKILL_DIR" snippet printed in the sibling guide — it looks for a separately installed skill, which may
be missing or a different version. Only `flow.py` is called with this skill's own `$SKILL_DIR`.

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
- **Absolutely forbidden** · lowering the path `limit` or the number of keywords queried because
  the response is large.
- `response_format` · `user_query` · `is_skills` · `skill_desc` are excluded from the cache key.

### Session cache

`~/.lima-agents/mcp-cache/<session>/` · within the same conversation, the same `(tool + parameters)`
is not called again. The calls are the sibling flow's own calls with the same parameters, so data fetched by
`lm-search-context` or `lm-context-comparison` earlier in this conversation hits directly.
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

**Never call two MCP tools at the same time (in parallel).** `path_finder` in particular allows one
request at a time. Concurrent calls hit the rate limit (`Too Many Requests`).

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
- If a call fails, follow the sibling flow's own rule for that step. A question whose data is missing
  is dropped from the answer box; say which one is missing.
- State only costs confirmed from the response's `cost_detail.total_cost`, and never state the remaining balance.
