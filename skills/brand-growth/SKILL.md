---
name: lm-brand-growth
description: >-
  Brand Growth Strategy · Answers, on one page, how a brand should grow, from four years of
  ListeningMind search data (intent_finder · cluster_finder · path_finder · keyword_info ·
  ai_overview): whether the brand's change is the whole market's or its own, which demand is
  growing and shrinking, the
  rival brands and their share, where each rival is strong, and the defend-and-expand plan. A
  one-sentence answer per question sits on top; the evidence from two existing skills is below. Use it when the user asks for "brand growth strategy", "how do we grow
  brand X", "is it the market or just us", "competitor analysis for brand X", or in Korean —
  "브랜드 성장 전략", "브랜드 성장하고 싶다", "경쟁사를 분석하고 싶다", "시장 전체 흐름인지
  우리만의 변화인지", "브랜드 성장 진단" — or in Japanese — 「ブランド成長戦略」
  「ブランドを成長させたい」「競合を分析したい」「市場全体の流れか自社だけの変化か」.
  For the strategy report alone use lm-brand-strategy instead.
allowed-tools: Bash, Read, Write, intent_finder, cluster_finder, path_finder, keyword_info, ai_overview
metadata:
  author: AscentKorea
  category: output
  tags: report, brand, strategy, competition, growth
---

# lm-brand-growth — Brand Growth Strategy

Customers ask "how do we grow this brand?" and "what are our rivals doing?" as questions, not as
tools. This skill answers them **on one page built from two existing skills**, which ship inside it
whole and unchanged under `borrowed/`:

| Folder | What it is | What it gives this page |
|---|---|---|
| `borrowed/brand-strategy/` | Marketing Strategy Report | the page itself · market · brand shares · purposes, situations, AI Overviews, journeys · position verdicts · strategy and action plan · keyword detail · in-page Q&A |
| `borrowed/search-demand-report/` | Demand Shift Report | the screens of "our trend against the market" (verdict card, 48-month chart, comparables table) and of the change inside the brand |

You run the brand-strategy flow in full, run the demand-shift flow **only up to its compute step**
(no narrative, no render), and then this skill's `scripts/growth.py` puts **a summary on top** (one
sentence per question), adds one section ("our trend against the market", drawn by the demand-shift report's own renderer), and **hides the existing
summary** — the answers are the conclusion, the rest of the page is their evidence.

## Prerequisites

- **ListeningMind MCP connector must be connected** — data comes only from `intent_finder` ·
  `cluster_finder` · `path_finder` · `keyword_info` · `ai_overview`. If a tool call fails with
  "tool not found", ask the user to connect the connector and stop.
- **Never ask the user for an API key.**
- **If the user's message contains an API key, password or access token, stop with 0 MCP calls** and ask
  them to resend the request without it — `user_query` carries the message as written, so the key would be
  sent with every call. Do not use the key or repeat it.
- **If the user asks for made-up or estimated figures, decline** and offer the run with real data.
- `user_query` is the message that **made the request**, not a later "yes, go ahead" or an answer to a question.
- **An empty response (0 items) is a result, not a failure.** It was charged and is not cached, so do not send
  the same call again. If the subject brand's own related-query or path data is empty, stop there: say there is
  no search data for the brand, what was charged (from the response), and ask for another spelling or name.
- Python 3.9+ (standard library only).

## Execution

Follow **`references/workflow.md`** in order. `{SKILL_DIR}` is the folder holding this SKILL.md.

## The six questions

Every run answers all six. Do not ask "which analysis do you want".

| Code | Question | Evidence on the page |
|---|---|---|
| `q1` | is it the whole market, or only us | our trend against the market |
| `q2` | which demand is growing | purposes and situations (the brand-strategy section, in the competition tab) |
| `q3` | which demand is shrinking | purposes and situations (same section) |
| `q4` | who are the rival brands and what share do they hold | competition (brand shares) |
| `q5` | each rival's strengths and how to respond | position verdicts |
| `q6` | defend-and-expand priorities and the action plan | strategy and action plan |

Not questions of this skill — say so in one sentence in the conversation, the page gets nothing for them:

- **How our share changed within each purpose or situation**, **who is growing in each purpose or
  situation**, **which keywords contributed how much to a rise or fall**, **which brands are new or gone**, **exposure on Google organic results** ·
  neither skill computes these.
- **Competition by category** (who leads each product category, including brands outside the chosen
  rival set) · not part of this page.
- **When demand peaks through the year** (season calendar) · not part of this page; `lm-season-trend-report` answers it.

## Inputs (confirm all at once at Step 0)

1. **A brand name — exactly one.** A category word alone is not enough: both flows need a
   brand. If the user gives only a category, ask which brand.
2. **TARGET MARKET (`gl`)** — `kr` · `jp` · `us`
3. **REPORT LANGUAGE (`lang`)** — `kr` · `jp` · `us` (independent of the market)

Later, inside the flows, the user is asked at most these: the rival set (brand-strategy), the goal
(brand-strategy, optional) and the comparables check (demand shift, only when its guide says so). Ask nothing else.

## Output

`{RUN}/report/index.html` — the brand-strategy page with the summary on top and one section added
(existing summary hidden). Publishing follows the brand-strategy flow's own publish step (that is what
turns on the in-page Q&A).

## What this skill does not do

- It does not change what the sibling flows compute or write. The only number it derives is the
  year-over-year change in volume for a purpose or situation (the difference of two figures the Marketing
  Strategy Report already holds). It does not
  answer a question the bundled skills do not already answer.
- It does not compare totals across the two data sets: they cover different keyword sets.
- It does not write a second set of insights. The demand-shift narrative is not written;
  the reading is the summary on top and the strategy section.

## Data call cost (tell the user up front)

This is a heavy run. State it in the REPORT LANGUAGE **before the first call** and wait for a go:
**roughly 40–100 Lima and 30–60 minutes (estimate; three measured runs were 42, 52 and 64 Lima, each in about half an hour)** — the
brand-strategy flow alone was 36 Lima in the measured run (its own guide says up to about 90), and the demand-shift flow adds its collection and volume
calls (about 6 Lima). The two flows fetch different keyword sets, so little is shared.
The section drawing and the answers add **no MCP calls**. After the run, report the sum of the
responses' `cost_detail.total_cost`.

A run may not fit one sitting. Every flow leaves its files in `{RUN}`, the session cache keeps what was
fetched, and each step below can be picked up where it stopped.

## MCP call protocol

Data comes from the **ListeningMind MCP tools**. Because the caller is **you (the LLM)** and not code,
two things are your responsibility: ① check the cache ② secure the response file.

### Discover SKILL_DIR (at the top of every Bash command)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name lm-brand-growth 2>/dev/null \
    | grep -v '\.trash' | head -1)
[ -z "$SKILL_DIR" ] && echo "❌ skill path not found" >&2
P="$SKILL_DIR/borrowed/brand-strategy"       # the sibling whose step you are on · see references/workflow.md
echo "SKILL_DIR=$SKILL_DIR"
```

If it comes back empty, find the directory this SKILL.md actually sits in and use that.
Never hardcode a `cd` afterwards.

**Wherever the sibling guide or procedure says `SKILL_DIR`, use `$P`.** Do not run the "discover
SKILL_DIR" snippet printed in the sibling guide — it looks for a separately installed skill, which may
be missing or a different version. Only `growth.py` is called with this skill's own `$SKILL_DIR`.

### 2 steps per call (no exceptions)

Every sibling ships its own copy of the cache script and its own download script, and its guide gives
the exact commands. The shape is always the same:

```bash
# ① Before the call · check the cache
python3 "$P/scripts/mcp_cache.py" lookup <tool> \
  --params '<MCP parameter JSON>' --out "<file>.json"
```

- **exit 0 = hit** · the file is already filled → **do not call MCP.**
- **exit 2 = miss** · go to ②.

```bash
# ② Call MCP with "response_format":"download_url" → download with the sibling's download script
#    (its guide names it: scripts/fetch_dl.py or _shared/render/fetch_dl.py) → store it in the cache
python3 "$P/scripts/mcp_cache.py" store <tool> \
  --params '<exactly the same JSON as in ①>' --file "<file>.json"
```

`--params` must be **identical character for character** in ① and ② for the cache to hit on the next run.

### Response file rules

The scripts read the MCP response **unprocessed**.

- **Pass files around by path only.** Do not pull the contents into your context and rewrite them.
- **No summarizing · excerpting · restructuring.** **Do not drop a single record.**
- Call the tools **with `"response_format": "download_url"`** and fetch the file with the sibling's
  download script. The script verifies sha256; on failure **do not call the tool again** —
  only redo the download. The downloaded file is just the `data` array; the scripts read both shapes.
- If the download is blocked by network policy (github.com blocked), do not simply drop
  `response_format` and call again — tell the user and ask how to proceed (it would buy the same data twice).
- **Absolutely forbidden** · lowering `limit` or the number of keywords queried because
  the response is large.
- `response_format` · `user_query` · `is_skills` · `skill_desc` are excluded from the cache key.

### Session cache

`~/.lima-agents/mcp-cache/<session>/` · within the same conversation, the same `(tool + parameters)`
is not called again. The calls are the sibling flows' own calls with the same parameters, so data fetched by
`lm-brand-strategy` or `search-demand-report` earlier in this
conversation hits directly.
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
- If a call fails, **stop**, even where a sibling guide says a failed call may be skipped. This page needs
  both data sets; say which one could not be fetched.
- State only costs confirmed from the response's `cost_detail.total_cost`, and never state the remaining balance.
