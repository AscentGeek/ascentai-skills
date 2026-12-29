---
name: lm-product-opportunity
description: >-
  Product Opportunity · One entry point for planning a new product from ListeningMind search data
  (cluster_finder · intent_finder · keyword_info · path_finder · ai_overview). It picks one of two
  flows from the request. With no product yet, it finds product concepts for a category: the
  situations consumers search in, ranked by search demand, the user picks 1–3, and a concept is
  proposed for each with its evidence queries and what AI Overviews repeat. With a product in
  hand, it finds the positioning: to whom, with which worry and on what point to sell it, with
  the size and growth of that worry and a message check against AI Overviews. Use it when the
  user asks to "plan a new product", "what product should we make", "find product opportunities",
  "what should we lead with for this product", or in Korean — "신제품을 기획하고 싶다",
  "제품 기회 발굴", "신제품 뭘 만들까", "신제품 아이디어", "이 제품 뭘 내세워 팔까" — or in
  Japanese — 「新商品を企画したい」「商品機会を探したい」「どんな商品を作るべきか」
  「この商品は何を打ち出すべきか」. For brand strategy, use lm-brand-growth instead.
allowed-tools: Bash, Read, Write, cluster_finder, intent_finder, keyword_info, path_finder, ai_overview
metadata:
  author: AscentKorea
  category: output
  tags: report, product, concept, positioning, planning
---

# lm-product-opportunity — Product Opportunity

Customers ask "what should we make?" and "what should we lead with?" as questions, not as tools. This
skill is **one entry point for both**. It ships two existing skills whole and unchanged under
`borrowed/`, picks the one the request needs, and runs it as its own guide says.

| Flow | When | Folder | Input | Result |
|---|---|---|---|---|
| **Concept** | there is no product yet — "what should we make" | `borrowed/product-concept/` | a category | product concept board (16:9 slide-style HTML) |
| **Positioning** | there is a product — "what should we lead with" | `borrowed/product-positioning/` | a category and the product's features | positioning report (16:9 slide-style HTML) |

One run is **one flow**. The two are not chained: a concept is a proposal, and positioning needs the
real features of a product the user has decided on.

## Prerequisites

- **ListeningMind MCP connector must be connected** — data comes only from `cluster_finder` ·
  `intent_finder` · `keyword_info` · `path_finder` · `ai_overview`. If a tool call fails with "tool not
  found", ask the user to connect the connector and stop.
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
- If a required input is missing or the request is out of scope, do not guess — ask the user and stop
  until they answer. Do not invent numbers; use only values returned by the data tools.

## Inputs

| Input | Required | Note |
|---|---|---|
| Which flow | yes | read from the message ("Choosing the flow"); ask once only when it cannot be told |
| The chosen flow's own inputs | yes | category and seeds (Concept) or product and features (Positioning), market, report language — asked by that flow at its Step 0, all at once |

Never decide an input yourself. What the user already said in this conversation is not asked again.

## Execution

Follow **`references/workflow.md`** in order. `{SKILL_DIR}` is the folder holding this SKILL.md.

## Output

The chosen flow's own result, unchanged: the concept report (Concept) or the positioning report
(Positioning), saved and shown as that flow's guide says. Produce the report itself; do not stop at a plan.

## Choosing the flow

Decide from the user's message. Ask only when it cannot be told.

| The message | Flow |
|---|---|
| names a category and asks what to make, for ideas, concepts or opportunities ("what tumbler should we make") | Concept |
| describes a product or gives its features and asks how to sell, position or message it ("what should our cordless vacuum lead with") | Positioning |
| says only "plan a new product" for a category, with nothing about an existing product | ask once |

The one question, in the user's language: **"Do you already have a product (its features or specs)?
If yes I will look for what to lead with; if not I will look for what to make."** Do not ask anything
else here — each flow asks for its own inputs at its Step 0.

Do not offer a menu of analyses, and do not run both flows.

## What this skill does not do

- It does not change what the two flows compute, ask or write. It computes nothing itself.
- It does not turn a concept into product features and continue to positioning.
- It does not merge the two results into one page.

## Data call cost

The cost is the chosen flow's cost. Before the first MCP call, state one line in the user's language and
**wait for the user's go**: **about 18–22 Lima per run (measured on one run of each flow; a wider category
can cost more)**. No go → stop with 0 MCP calls. If a later step would cost more than that, say so and ask
again. After each MCP call that was not a cache hit, record it with
`python3 "$SKILL_DIR/scripts/pagekit.py" cost --dir "{WORKDIR}" --tool <tool> --cost <cost_detail.total_cost>`.
After the run, run `python3 "$SKILL_DIR/scripts/pagekit.py" cost --dir "{WORKDIR}"` and report its line as printed — **do not add the costs up yourself.**

## MCP call protocol

Data comes from the **ListeningMind MCP tools**. Because the caller is **you (the LLM)** and not code,
two things are your responsibility: ① check the cache ② secure the response file. **How** — the cache
commands, the download commands and the number of steps per call — is written in the chosen flow's
guide (`$P/GUIDE.md`); follow it as written. The rules below hold for every call in either flow.

### Discover SKILL_DIR (at the top of every Bash command)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name lm-product-opportunity 2>/dev/null \
    | grep -v '\.trash' | head -1)
[ -z "$SKILL_DIR" ] && echo "❌ skill path not found" >&2
P="$SKILL_DIR/borrowed/product-concept"      # or borrowed/product-positioning · the flow chosen in Step 0
echo "SKILL_DIR=$SKILL_DIR"
```

If it comes back empty, find the directory this SKILL.md actually sits in and use that.
Never hardcode a `cd` afterwards.

**Wherever the chosen flow's guide or procedure says `SKILL_DIR`, use `$P`.** Do not run the "locate
SKILL_DIR" snippet printed in that guide — it looks for a separately installed skill, which may be
missing or a different version.

### Response file rules

The scripts read the MCP response **unprocessed**.

- **Pass files around by path only.** Do not pull the contents into your context and rewrite them.
- **No summarizing · excerpting · restructuring.** **Do not drop a single record.**
- **Absolutely forbidden** · lowering `limit` or the number of keywords queried because
  the response is large.
- `response_format` · `user_query` · `is_skills` · `skill_desc` are excluded from the cache key.

### Session cache

`~/.lima-agents/mcp-cache/<session>/` · within the same conversation, the same `(tool + parameters)`
is not called again. **Every call is two steps: check the cache first, then call and store** —

```bash
python3 "$P/scripts/mcp_cache.py" lookup <tool> --params '<JSON>' --out "<file>.json"   # exit 0 = hit, skip the call
python3 "$P/scripts/mcp_cache.py" store  <tool> --params '<same JSON>' --file "<file>.json"
```

`--params` must be identical in both; the exact parameters per call are in the chosen flow's guide.
The calls are the sibling flow's own calls with the same parameters, so data fetched by
`lm-product-concept` or `lm-product-positioning` earlier in this conversation hits directly.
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
- If a call fails, follow the chosen flow's own rule for that step.
- State only costs confirmed from the response's `cost_detail.total_cost`, and never state the remaining balance.
