---
name: lm-context-comparison
description: >-
  Context Comparison · Compares two ListeningMind search-path maps side by side (path_finder ·
  keyword_info · serp). The user picks one of two comparisons for a seed keyword — against
  another keyword, or against the same keyword 3 · 6 · 9 · 12 months ago — and the skill
  shows the two path views, explains 3 similarities and 3 differences between them, proposes marketing actions
  grounded in those differences, and lets the user ask about the paths and marketing inside
  the page. Use it when the user asks for "context comparison", "compare search paths",
  "path map comparison", "how did the search path change", "keyword A vs B search context",
  or in Korean — "컨텍스트 비교", "Context Comparison", "검색 맥락 비교", "검색 경로 비교",
  "경로 맵 비교", "과거 대비 검색 경로 변화", "6개월 전과 비교", "두 키워드 검색 경로 비교",
  "A랑 B 검색 맥락 차이" — or in Japanese — 「検索コンテキスト比較」「検索経路の比較」
  「過去と比べた検索経路の変化」「2つのキーワードの検索経路比較」.
  For a single keyword with no comparison, use lm-search-context instead.
allowed-tools: Bash, Read, Write, path_finder, keyword_info, serp
metadata:
  author: AscentKorea
  category: output
  tags: report, search context, comparison, path finder, serp
---

# lm-context-comparison — Context Comparison

> Version is in `skill.yaml` · history in `CHANGELOG.md`. The build injects it into this
> frontmatter, the `skill_desc` examples, and the report footer — do not write it here.

Reading one path graph is already hard; finding meaning in two graphs and comparing them is
harder, and a raw keyword-to-keyword diff rarely turns into a marketing action. This skill does
the comparison for the user: it puts two path maps side by side, has code compute every number
(each branch keyword's monthly search volume, new / gone keywords, overlap), lets you (the LLM) turn the biggest differences
into **3 similarities and 3 differences** and **marketing actions**, and leaves a chat in the page
for follow-up questions about the paths and marketing.

## Prerequisites

- **The ListeningMind MCP connector must be connected.** Data comes only from
  `path_finder` · `keyword_info` · `serp`. Never use another source and never invent numbers.
  Do not ask for an API key or look for one in environment variables or `.env`.
- python3 (standard library only). No pip install needed.
- If an MCP tool call fails with "tool not found", the connector is not connected →
  ask the user to connect it and stop.
- If a required input is missing or the request is out of scope, do not guess —
  ask the user and stop until they answer.
- If the request contains personal data (phone · email · ID / card / account numbers), stop before
  calling MCP and ask for the request again without it (see "user_query").

## Execution

When a request comes in, **Read `references/workflow.md` first**, then execute from Step 0 in order.
`{SKILL_DIR}` is the absolute path of the directory this SKILL.md sits in.

## The comparison choice (the user decides · never guess)

After the seed keyword, the user must choose **one** of two comparisons:

| Mode | What is compared | A (left / top) | B (right / bottom) |
|---|---|---|---|
| `keyword` · 키워드 비교 | the base keyword's paths vs another keyword's paths (both current) | **base keyword (기준)** | compared keyword (비교 대상) |
| `time` · 시점 비교 | the seed's paths now vs the same seed N months ago | 3 · 6 · 9 · 12 months ago | now |

Differences are always **B − A** (in `time` mode: change from past to now).

**Keyword mode needs a base (기준점).** One of the two keywords is the base — usually the user's own brand or
product — and goes on side A. Differences are read from the base's side (paths only the base has = what it owns,
paths only the compared keyword has = where people go instead), and every marketing to-do is written as what the
base's marketer should do. If the request does not say which keyword is the base, ask in the same Step 0 question
(default: the first keyword the user named).
If the request does not state the mode **and** its second input (the other keyword, or the period),
**ask** — this choice is the point of the skill, so do not pick one yourself. Ask in a single
question together with any other missing input (see workflow Step 0).

## What it produces

- Header (mode, A → B) · **summary (2-3 sentences)** · **similarities S1–S3** (shared big flows) · **differences D1–D3**, each one a **path change**:
  code finds where the same path splits between the two sides; the difference shows the old and the new path
  side by side and explains how the continuous path changed once a keyword entered or left it ·
  **marketing to-dos M1… (3-5)** judged from the differences **and the SERP (AI overview + organic results 1-3) of
  the keywords on the changed paths** (not the seed), with that SERP shown under each to-do as its evidence.
- **Two path maps, always left (A) and right (B)** (in each: seed in the middle, before on the left, after on the
  right, 3 levels, top 3 per level, "+N more"). Paths are coloured by where they exist:
  **black = on both sides**; time mode **green = only past, red = only now**; keyword mode
  **blue = only the base keyword, orange = only the compared keyword**.
  Hovering or clicking a keyword highlights its paths **in both maps at once** and shows its monthly search volume
  and whether it is on each side; a side that does not contain it says so.
- **"How big each difference is" section** (search volume): the seed's monthly volume on each side (time mode: the past
  side is the 3-month average at that time, with a 13-month trend line marking it), and a table of path changes with
  side-by-side tables — branches both keywords take (similarities) and branches only one side takes (differences) — with
  the branch keywords' monthly search volume only (no estimates, no bars). Each path row shows the keyword's monthly volume.
- **Searches right before / after table** with each side's monthly search volume (no bars, no path share).
- **Path analysis (the core in-page action, as in lm-search-context)**: pick a keyword and each side shows the
  path from its seed to that keyword with "Analyze the {side} path". The page fetches a SERP for every keyword on
  the path (embedded → page store → ListeningMind `serp`) and Claude returns the final search purpose, a step-by-step
  reading with SERP evidence, a verdict, insights and to-dos; results are saved as cards. Path-vs-path comparison is
  not offered.
- **Question chat** about the paths and marketing, answered only from both path sets, the computed
  differences and the SERP evidence embedded in the page.
- Build the HTML for the running tool (`render --host`):
  - `claude` · published on Claude.ai, path analysis and the chat run through the user's Claude (`sample`) and the
    ListeningMind connector (`mcp`, `serp`), and results/conversation are saved per viewer (`db`). The first analysis
    asks the viewer to allow Claude and ListeningMind. Opened as a file preview, the page copies the same request
    for the Claude chat instead.
  - `chatgpt` · the page cannot call an LLM, so a question **copies a request text** with the data,
    to be pasted into the ChatGPT conversation. No Claude guidance, no saved chat.
- Required features: `references/report-features.md`; verify with `scripts/check_report.py`.

## Running tool (HOST) · decide it yourself, do not ask

Claude (claude.ai · Claude Code, etc.) is `claude`, ChatGPT is `chatgpt`. Pass it to `render --host`.

## Inputs (ask the user in chat at Step 0)

| Input | Required | Note |
| --- | --- | --- |
| Seed keyword | yes | in the target market's language · in `keyword` mode, the base keyword |
| Comparison mode | yes | `keyword` (+ **comparison keyword** + **which of the two is the base**) or `time` (+ **period** `3m` · `6m` · `9m` · `12m`) · never infer it, ask |
| TARGET MARKET (`gl`) | yes | `kr` · `jp` · `us` (both sides use the same market) |
| REPORT LANGUAGE (`lang`) | yes | `kr` · `jp` · `us` (independent of the market; never infer one from the other) |
| PATHS | no | `100` · `200` · `300` per side, **default 300** |

Ask for all of them **at once**, before any data call. Never decide them yourself.

## Output

`{WORKDIR}/report.html` (single HTML · light/dark). On Claude.ai **publish it as an artifact first and give the link** (no download first; send the file only if asked or if publishing fails); on
ChatGPT hand it over as an HTML file.
Produce the artifact itself. Do not stop at a plan.

## Data call cost (tell the user up front)

Tell the user with one line (translated into REPORT LANGUAGE):

- **One comparison report: about 7 Lima** — path_finder ×2, keyword_info ×1 (ads_info), serp ≤10 (measured 2026-12-01)

Do not list per-tool unit prices. After the run, report the real cost as the sum of
`cost_detail.total_cost` from the responses. (Maintainers: replace the estimate with the measured
figure once confirmed.)

---

## MCP call protocol

Data comes from the **ListeningMind MCP tools**. Because the caller is **you (the LLM)**, two things
are your responsibility: ① check the cache ② secure the response file.

### Discover SKILL_DIR (at the top of every Bash command)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name lm-context-comparison 2>/dev/null \
    | grep -v '\.trash' | head -1)
[ -z "$SKILL_DIR" ] && echo "❌ skill path not found" >&2
echo "SKILL_DIR=$SKILL_DIR"
```

If it comes back empty, find the directory this SKILL.md actually sits in and use that.

### Same call twice is not allowed

Check the cache before every call and store the response after it — 2 steps per call, no exceptions.

```bash
# ① Before the call · check the cache
python3 "$SKILL_DIR/scripts/mcp_cache.py" lookup <tool> \
  --params '<MCP parameter JSON>' --out "{WORKDIR}/<file>.json"
```

- **exit 0 = hit** · the file is filled → **do not call MCP.**
- **exit 2 = miss** · go to ②.

```bash
# ② Call MCP → save the raw response verbatim to a file → store it in the cache
python3 "$SKILL_DIR/scripts/mcp_cache.py" store <tool> \
  --params '<exactly the same JSON as in ①>' --file "{WORKDIR}/<file>.json" \
  --expect <length of the envelope's data array>
```

`--params` must be **identical character for character** in ① and ②.

### Response file rules

- **Pass files around by path only.** Never pull the contents into your context and rewrite them.
- **No summarizing · excerpting · restructuring. Do not drop a single record.**
- If the host saved the result to a file (`Tool result too large…stored at …` / `Output has been saved to …`),
  **do not call again** — `cp "<saved path>" "{WORKDIR}/<file>.json"`. The content is raw JSON even if
  the message starts with `Error:` or the file ends in `.txt`.
- Only when the response arrived in the body, write it whole with a heredoc (`cat > file <<'DUMP_EOF'`).
- **Forbidden** · reducing keywords queried, lowering `limit`, or excerpting records because the response
  is large. If reducing scope seems unavoidable, stop and tell the user.

### Fetch large responses with `download_url` (default for all three tools)

Call `path_finder`, `keyword_info` and `serp` with `"response_format": "download_url"` and fetch with:

```bash
python3 "$SKILL_DIR/scripts/fetch_download.py" \
  --url "<download.browser_download_url>" --sha256 "<download.sha256>" \
  --expect <download.item_count> --out "{WORKDIR}/<file>.json"
# serp: always add --collected-at "<the response's collected_at>"
```

- On failure, **do not call the tool again** — only redo the download.
- If the download is blocked by network policy, do not drop `response_format` and call again — tell the
  user and ask how to proceed (it would buy the same data twice).
- `response_format` · `user_query` · `is_skills` · `skill_desc` are excluded from the cache key.

### Session cache

`~/.lima-agents/mcp-cache/<session>/` · the same `(tool + parameters)` is not bought twice in one
conversation, including calls made by sibling skills (lm-search-context's current `path_finder` hits here).
`LIMA_MCP_REFRESH=1` bypasses the cache.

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

Do not mask personal data yourself — stop without any MCP call. A name alone is not personal data.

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

### One call at a time

**Never call MCP tools in parallel.** Both `path_finder` calls and every `serp` go one after another.

### Call log

After **every** MCP call (and every cache hit) append one line to `{WORKDIR}/log.jsonl` with
`scripts/call_log.py` (tool · args **plus `--user-query "<the user message, verbatim>"`** — the script adds `is_skills` and `skill_desc` itself · result · `cost_detail.total_cost` · download sha256 ·
serp `collected_at` · E code; cache hits with `--cache-hit --cost 0`, failed calls with `--result FAILED --reason`).
Report the cost from `call_log.py --sum`. The log is what evaluations and cost reports read.

### Failed calls

If `result` is not `OK` or a tool error comes back, read `reason`; never guess a cause.

- `Too Many Requests` — wait a moment, retry the same call **once**; if it fails again, stop and report.
- `Insufficient Lima` — balance exhausted; stop, report as given, say a top-up is needed.
- `Account Locked` — plan expired; stop and report (not a balance problem).
- `Not Authenticated` · `Invalid API Key` — stop, report, ask to check the connector and plan.
- `Internal Server Error` · `Service Unavailable` · other — server-side; stop and report as given.
- **Never store a failed response in the cache.** Do not invent data.
- One `serp` failing is fine (`serp-trim` marks it "SERP 없음"). If either `path_finder` or `keyword_info`
  fails, the comparison cannot be built — stop.
- If one side's `path_finder` returns **no path through its seed** (`plan` exits with "경로가 없습니다"),
  tell the user which side is empty (e.g. not enough data 12 months ago) and offer another period or keyword.
- State only costs confirmed from `cost_detail.total_cost`; never state the remaining balance.

## Don'ts

- Do not invent numbers. Use only values returned by the data tools.
- Do not state a conclusion the data does not support.
- Do not proceed with truncated data — if a response is short, redo the call.
