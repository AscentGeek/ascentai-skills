---
name: lm-search-cluster
description: >-
  Search Cluster analysis · Takes one keyword (the seed), collects the keywords searched alongside it with the
  ListeningMind MCP (cluster_finder · keyword_info · serp), splits them into clusters (groups searched together),
  and produces a short summary, marketing to-dos, and a cluster map page. On the map the user picks a cluster and
  analyses that cluster's search intent right inside the page, grounded in SERP evidence (AI overview + results 1-3).
  Use it for "search cluster analysis", "search cluster map", "co-search clusters", "what else do people search with
  this keyword", "search intent per cluster", and for the same requests in Korean (「서치 클러스터」「검색 클러스터 맵」
  「클러스터별 검색 목적」) or Japanese (「検索クラスタ分析」「検索クラスタマップ」「一緒に検索されるキーワード」).
  For a card-style cluster landscape report only (hub summary table · From→To flows), use lm-clusterfinder-report.
allowed-tools: Bash, Read, Write, cluster_finder, keyword_info, serp
metadata:
  author: AscentKorea
  category: output
  tags: report, search cluster, search intent, serp
---

# lm-search-cluster — Search Cluster analysis

The keywords searched alongside one keyword split into several groups with different purposes. This skill shows the
graph of keywords searched with the **seed** as clusters (groups the same people search together), and reads each
cluster's search intent together with SERP evidence. How the data is fetched follows lm-clusterfinder-report; how it
runs (short deliverable + map + in-page analysis · one HTML per running tool) follows lm-search-context.

## Prerequisites

- **The ListeningMind MCP connector must be connected** — the data comes only from `cluster_finder` · `keyword_info` ·
  `serp`. If a tool call fails with "tool not found", ask for the connector and stop.
- python3 (standard library) only. No pip install is needed.
- **Never ask for an API key.** Even if the user offers one, do not use it. **Never make up data.**
- If the request contains personal data (phone number · email · ID, card or account numbers), stop before calling MCP
  and ask for it again (see "user_query" below).

## Execution

When a request comes in, **Read `references/workflow.md` first** and run it from Step 0 in order.
`{SKILL_DIR}` is the absolute path of the folder holding this SKILL.md.

## What it produces

- Looks at **one point in time only**. It does not compare against the past.
- Keep the deliverable short: **a summary (2-3 sentences) + marketing to-dos (3-5) + the cluster map**. Cluster names
  can be changed in the page (the letters A·B… stay). Below it sits a **keyword detail table** (monthly average ·
  yearly · change rate · 12-month trend · CPC · ad competition · intent, for the keywords whose volume was fetched),
  and every section can be folded.
- `cluster_finder` is fetched **at its maximum in one call (limit 10,000)**. Raising the limit costs the same and does
  not create relations that are not in the graph.
- Volume is fetched with `keyword_info` for **every keyword** in the graph. At most 1,000 per call, so call it
  **once per 1,000, one at a time, in order** (`scl.py enrich-plan` builds the batches · the seed, the hubs and each
  cluster's top keywords go into the first batch). Paste the keyword array straight from the file, and after each
  batch run `scl.py check-sent` to confirm no keyword is missing from the response, then re-fetch only the missing ones.
- **Draw the cluster map as a mass map** (the shape of the "Cluster Finder Test 1123" lab screen): one cluster = one
  coloured mass.
  ① Lay out the inside of each cluster with ForceAtlas2 (gravity 0.65 · strongGravity · scalingRatio 10), then spread
  the points evenly inside a circle by their rank from the centre (keeping the angle), so you get a filled mass rather
  than a ring around the hub.
  ② Treat each mass as a circle, pull them together by the number of connections, and place them almost touching (the
  seed's cluster in the middle). Edges inside a cluster are drawn dark on top of the points so the hub's star shape is
  visible, and the cluster name is written at the centre of the mass in the cluster's colour. The seed gets no extra
  outline.
  The map header's "cluster size" switches the mass size and the list order between **keyword count** (default) and
  **search volume** (the sum over the keywords that were fetched, area ∝ √volume).
  Turning on "enlarge the selected cluster only" and picking a cluster zooms that cluster to fit, and edges to other
  clusters or out of the cluster are not drawn.
- **The main feature is picking a cluster on the map and analysing it.** Clicking a keyword or a cluster (right-hand
  list) selects that cluster, and pressing "analyse cluster" makes the page fetch the SERPs of the hub and the top
  keywords by volume (up to 5) and **analyse them directly with the user's Claude**.
  The "questions · cluster analysis" chat below the map also answers questions about the cluster data right away.
  Analyses are kept under "saved analyses" so they can be read again; the chat shows only the current conversation.
  There are two kinds of answer: a **quick answer** (the in-page Claude fetches `serp` itself when it needs to · at
  most 3 new keywords per question · 0.1 Lima each) and a **deep answer** ("ask in the chat window with web search"
  copies a request → the Claude in the side chat answers with web search and db_writes the same answer into this
  artifact's store at `deepAsk/<request ID>` → the page picks it up and shows it).
- **Build the HTML for the running tool** (`render --host`, workflow.md Steps 0·6·7):
  - `claude` · published to Claude.ai, the page answers cluster analyses and questions directly through the user's
    Claude and the ListeningMind connector, and saves them.
  - `chatgpt` · the page cannot call an LLM itself, so "copy cluster analysis request" and the question box
    **copy a request** carrying the cluster data and the user pastes it into the ChatGPT chat window (the SERP is
    fetched by the ListeningMind connector attached to ChatGPT). The Claude connection notice and the saving feature
    are not shown.
- The required feature list is in `references/report-features.md`; check with `scripts/check_report.py`.

## Running tool (HOST) · decide it yourself, do not ask

HOST is whichever LLM tool is running this skill. For Claude (claude.ai · Claude Code etc.) it is `claude`, for
ChatGPT it is `chatgpt`. Do not ask the user. Always pass it to Step 6 `render` as `--host`.

## Inputs (confirm all at once at Step 0)

1. **Seed keyword** (e.g. Nike running shoes) · one keyword only
2. **TARGET MARKET (`gl`)** — `kr` · `jp` · `us`
3. **REPORT LANGUAGE (`lang`)** — `kr` · `jp` · `us` (independent of the market. Do not infer one from the other)

If the market or the report language is not clear from the request, **ask once, briefly** and do not guess.
There is no default.

## Output

`{WORKDIR}/report.html` (a single HTML · light/dark). On Claude.ai declare the capabilities and publish it as an
artifact; on ChatGPT hand it over as an HTML file.

## Data call cost (tell the user up front)

Tell the user these two lines (translated into the REPORT LANGUAGE).

- **One report: about 5 Lima** (if there are more than 1,000 keywords, about 2 Lima more per 1,000)
- **Cluster analysis: 0.1 Lima per SERP**

Do not list the call breakdown or the per-tool unit prices to the user.
(For reference · a report is 1 `cluster_finder` call + 1 `keyword_info` call per 1,000 keywords + up to 6 SERPs at the
start. A cluster analysis uses the SERPs of the hub and up to 5 top keywords by volume, and SERPs already fetched —
including the initial ones — are not fetched again. The amounts are based on the actual charges on 2026-11-24
(cluster_finder 2 · keyword_info 2 · serp 0.1). When reporting the cost after a run, use the sum of
`cost_detail.total_cost` from the responses. **Check the total looks like a cost** — a report is normally
5-15 Lima. If the figure is far larger you have summed a volume field, not a cost. With no `cost_detail`,
count the calls instead and say "about N Lima"; never print a bare unit-less number.)

---

## MCP call protocol (same as lm-clusterfinder-report)

Data comes from the **ListeningMind MCP tools**. Because the caller is **you (the LLM)** and not code,
two things are your responsibility: ① check the cache ② secure the response file.

### Discover SKILL_DIR (at the top of every Bash command)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name lm-search-context 2>/dev/null \
    | grep -v '\.trash' | head -1)
[ -z "$SKILL_DIR" ] && echo "❌ skill path not found" >&2
echo "SKILL_DIR=$SKILL_DIR"
```

If it comes back empty, find the directory this SKILL.md actually sits in and use that.
Never hardcode a `cd` afterwards.

### 2 steps per call (no exceptions)

```bash
# ① Before the call · check the cache
python3 "$SKILL_DIR/scripts/mcp_cache.py" lookup <tool> \
  --params '<MCP parameter JSON>' --out "{WORKDIR}/<file>.json"
```

- **exit 0 = hit** · the file is already filled → **do not call MCP.**
- **exit 2 = miss** · go to ②.

```bash
# ② Call MCP → dump the raw response verbatim to a file → store it in the cache
python3 "$SKILL_DIR/scripts/mcp_cache.py" store <tool> \
  --params '<exactly the same JSON as in ①>' --file "{WORKDIR}/<file>.json" \
  --expect <length of the envelope's data array>
```

`--params` must be **identical character for character** in ① and ② for the cache to hit on the next run.

### Response file rules (the most important part)

The aggregator script reads the MCP response **unprocessed**.

- **Pass files around by path only.** Do not pull the contents into your context and rewrite them
  (records drop out of large responses).
- **No summarizing · excerpting · restructuring.** **Do not drop a single record.**
- **The host saving the result to a file is the default case.** Instead of a body you get
  `Tool result too large for context, stored at /mnt/user-data/tool_results/....json` (Claude.ai) or
  `Error: result (N characters) exceeds maximum allowed tokens. Output has been saved to …/tool-results/….txt` (Claude Code).
  Do not be fooled by the leading `Error:` or the `.txt` extension — the content is the raw JSON.
  **Do not call the tool again**; just `cp "<saved path>" "{WORKDIR}/<file>.json"`.
- **Only when the response arrived in the body**, write the entire raw text with a heredoc:
  ```bash
  cat > "{WORKDIR}/<file>.json" <<'DUMP_EOF'
  <the entire raw MCP response JSON>
  DUMP_EOF
  ```
- **Absolutely forbidden** · because the response is large, ① reducing the number of keywords queried,
  ② lowering the path `limit`, or ③ summarizing/excerpting records. If reducing scope seems unavoidable,
  do not proceed — tell the user.
### Fetch large responses with `download_url` (the default for keyword_info · serp)

`keyword_info` (hundreds of keywords) and `serp` (about 20~30KB per call × max 8 calls) have large
responses: taking them in the body eats a lot of context, and copying them through a heredoc risks
dropping records. Call these two tools **with `"response_format": "download_url"` and fetch them with
`scripts/fetch_download.py`** (`cluster_finder` uses the same approach).

```bash
python3 "$SKILL_DIR/scripts/fetch_download.py" \
  --url "<the response's download.browser_download_url>" --sha256 "<download.sha256>" \
  --expect <download.item_count> --out "{WORKDIR}/<file>.json"
# for serp the collection time is not in the file, only in the response meta, so always add --collected-at "<the response's collected_at>"
```

- The script verifies sha256. On failure, **do not call the tool again** — only redo the download.
- The downloaded file contains just the `data` array (no envelope). `scl.py` · `mcp_cache.py` read both shapes.
- If the download is blocked by network policy (github.com blocked), do not simply drop `response_format`
  and call again — tell the user the situation and ask how to proceed (it would buy the same data twice).
- `response_format` · `user_query` · `is_skills` · `skill_desc` are excluded from the cache key.
  A different delivery method still counts as the same data.

### Session cache

`~/.lima-agents/mcp-cache/<session>/` · within the same conversation, the same `(tool + parameters)`
is not called again. `cluster_finder` hits directly when the parameters match a sibling skill such as
lm-clusterfinder-report.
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

**Never call two MCP tools at the same time (in parallel).** Even when calling `serp` for several
keywords, call them one after another. Concurrent calls hit the rate limit (`Too Many Requests`).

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
- If one `serp` fails, you can proceed without just that evidence (`serp-trim` marks it as
  "No SERP"). If `cluster_finder` · `keyword_info` fail, the report cannot be built, so stop.
- State only costs confirmed from the response's `cost_detail.total_cost`, and never state the remaining balance.
