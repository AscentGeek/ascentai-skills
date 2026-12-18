---
name: lm-product-positioning
description: >-
  Finds the positioning for a given product — to whom, with which worry, and on what point to sell it —
  from search data (ListeningMind MCP · intent_finder · keyword_info · path_finder · ai_overview). It groups
  the category's worry, anxiety and situation queries, picks the group the product's features can answer
  that is large and growing faster than the category, checks the search paths before and after it, tests
  the message against Google AI Overviews, and writes a 16:9 slide-style HTML report (conclusion → evidence
  → message check → other positioning candidates). Use it for "product positioning", "positioning from
  search data", "find positioning for {product}", "{product} USP", "what should we lead with", or in Korean
  — "신제품 포지셔닝", "검색 데이터로 포지셔닝", "{제품} 포지셔닝 찾아줘", "{제품} USP 제안",
  "{제품} 차별점 찾아줘", "무엇을 내세워 팔지" — or in Japanese — 「製品ポジショニング」
  「検索データでポジショニング」「{商品}の訴求ポイント」. If the user has no product yet and wants new
  concepts for a category, use lm-product-concept instead.
allowed-tools: Bash, Read, Write, intent_finder, keyword_info, path_finder, ai_overview
metadata:
  author: AscentKorea
  category: output
  tags: report, positioning, message
---

# lm-product-positioning — Positioning from search data

Finds, from ListeningMind search data, **to whom (with which worry) and on what point** a given product
should be sold. The evidence is the size and growth of that worry, and what people search before and
after it. Not a feature boast — find the place in search demand that this product can answer.

## Prerequisites

- **The ListeningMind MCP connector must be connected.** Data comes only from
  `intent_finder` · `keyword_info` · `path_finder` · `ai_overview`. Never use another source and never
  invent numbers. Do not ask for an API key or look for one in environment variables or `.env`.
- python3 (standard library only). No pip install needed.
- Access to `fonts.googleapis.com` (fonts · falls back to system fonts if blocked).
- If an MCP tool call fails with "tool not found", the connector is not connected →
  ask the user to connect it and stop.
- If a required input is missing or the request is out of scope, do not guess —
  ask the user and stop until they answer.

## Inputs (ask the user in chat at Step 0)

| Input | Required | Note |
| --- | --- | --- |
| Category to position in | yes | e.g. xylitol candy, robot vacuum · the seed keywords come from it |
| Product features | yes | Features or specs to lead with · any form (description, product page, plan, ingredient list, URL) |
| Market `gl` | no | `kr` · `jp` · `us` · default `kr`. Change only when the user names another market |
| Report language `lang` | yes | `kr` (Korean) · `jp` (Japanese) · `us` (English) · if not stated, infer from the message language and confirm it at Step 0 |

- Ask for the category and features naturally, with one line on why
  (e.g. "Positioning is chosen among the search demand your product's features can answer. Tell me the category
  and the features or specs you want to lead with.").
- If no features are given, ask once more. Only if there are still none, assume the category's common
  features and mark them **"assumed"**. Do not offer assumptions first — only when the user asks to proceed without features.
- When features are assumed, add this to the confirmation, in the REPORT LANGUAGE, before asking to proceed:
  > Without your product's features, I will assume the category's common features. The result may then be a
  > general proposal. Would you tell me the real features, or shall I proceed as is?
- Never invent features that are not in the description.
- **Confirm before Step 1.** Show the **seed keywords** (category name and synonyms · parent category) and
  the **product features** (assumed ones marked) and ask "Shall I proceed with this?". Do not put brand names
  in the seeds (brands are judged later on the same basis as other brands). Add one line to each:
  - Seed keywords — the queries that set the scope of the analysis
  - Product features — positioning is chosen among the search demand these features can answer
- Market and report language are independent (`gl us` with `lang kr` is valid). The report UI comes from
  `labels/positioning.<lang>.json`; the report text the LLM writes is in the REPORT LANGUAGE. Queries stay as searched.
- Do not call any MCP tool before the seeds, features, market and report language are confirmed.

## Execution

When asked for positioning, **Read `references/positioning.md` first** and follow it from Step 0 in order.
Do not skip steps.

`{SKILL_DIR}` is the absolute path of the directory holding this SKILL.md (`references/` · `scripts/` · `labels/` sit next to it).

| Step | Who | What |
| --- | --- | --- |
| 0 | LLM · user | Category · features · seeds · market · report language → confirm → working folder |
| 1 | MCP | `intent_finder` once per seed → related queries |
| 2 | LLM → MCP | Pick queries by theme → `keyword_info` once |
| 3 | LLM → code | Group same-meaning queries · product fit → `aggregate.py` sums, growth, vs category |
| 4 | LLM → MCP | Choose 3 core candidates and the sub message from the table → `ai_overview` once per candidate → fix the core |
| 5 | MCP → code · LLM | `path_finder` (paths before/after) · `intent_finder` · `keyword_info` · message check from the Step 4 AI Overview |
| 6 | LLM | Positioning statement and message drafts |
| 7 | LLM → code | Report text JSON → `render_report.py` checks and renders |
| 8 | LLM | Publish or send · short summary and things to check |

**Numbers come from scripts, judgment and writing from the LLM.** Volume sums, one-year change, vs-category
and spike flags are computed by `scripts/aggregate.py`; path counts by `scripts/path_summary.py`.

## Output

`{WORKDIR}/positioning-report.html` — one 16:9 slide-style HTML file (scales to the screen · one page per slide when printed).
`{WORKDIR}` is `tmp/reports/listeningmind-positioning-{category}-{timestamp}/` inside the current project.
If an artifact tool is available, publish this file as an artifact; otherwise send the file.
Produce the artifact itself. Do not stop at a plan.

Slides: cover → positioning proposal → evidence 1, 2, 3… → message check → other positioning candidates.
In the message check each criterion shows how many AI Overviews name it; the passages of the first one are open from the start, and selecting another switches them; a passage opens the full text and cited sources.

## Analysis rules

- Use **Google volume (`gg`) only.** Naver volume exists only in Korea, so mixing it would change the basis by market.
- Use only values that were looked up. Never fill numbers from memory or estimation.
- Monthly average is the last 12 months; one-year change compares it with the 12 months before.
- Search path numbers are counts of representative paths from `path_finder`, not people. Never write "N% of people".
- Queries that spiked in only a month or two (flagged by `aggregate.py`) are not used for judgment, or are labeled when used.
- Say only what the data shows. For what you did not confirm, write "not seen in …".
- Do not use demographics (gender, age).

## MCP call protocol

### Locate SKILL_DIR (at the start of every Bash command)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name lm-product-positioning 2>/dev/null \
    | grep -v '\.trash' | head -1)
[ -z "$SKILL_DIR" ] && echo "SKILL_DIR not found" >&2
echo "SKILL_DIR=$SKILL_DIR"
```

If it is empty, find the real directory of this SKILL.md and use it. Do not hard-code `cd`.

### Two steps for every call

```bash
# ① before the call · check the cache
python3 "$SKILL_DIR/scripts/mcp_cache.py" lookup <tool> \
  --params '<MCP parameter JSON>' --out "{WORKDIR}/<file>.json"
# exit 0 = hit (the file is filled · do not call the tool) · exit 2 = miss (go to ②)

# ② call the MCP tool → write the raw response to the file → store it in the cache
python3 "$SKILL_DIR/scripts/mcp_cache.py" store <tool> \
  --params '<the same JSON as ①>' --file "{WORKDIR}/<file>.json" --expect <record count of the response>
```

`--params` must be identical in ① and ②, or the next run will not hit the cache.

### Response files

The scripts (`scripts/aggregate.py` · `path_summary.py`) read MCP responses as they are, so each response
must be in its file **raw and unprocessed**.

- **No summarizing, excerpting or restructuring.** Do not drop a single record.
- **Take large responses with `"response_format": "download_url"`.** Download the response's
  `download.browser_download_url` with `curl -sL` into a new empty folder (`{WORKDIR}/raw/`) and compare its
  `sha256` with the response's value.
- If the host saved the result to a file (`Tool result too large … stored at …`), that is not a failure —
  `cp` that path. **Do not call the same tool again** (it would be billed twice).
- Only when a small response arrives in the body, write the raw JSON with a heredoc.
- **Call tools one at a time, in sequence.** Parallel calls fail with "Too Many Requests"; if that happens,
  retry the same call once a moment later.

**Absolutely forbidden** · because a response is large: ① reducing the number of queries, ② lowering
`data_type`, ③ summarizing or excerpting records. If reducing seems necessary, **do not proceed — tell the user.**

### Session cache

`~/.lima-agents/mcp-cache/<session>/` · within the same conversation, the same `(tool + parameters)` is not
called again, including data other report skills fetched with the same parameters.
To bypass the cache, set `LIMA_MCP_REFRESH=1`.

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

## Don'ts

- Do not invent numbers. Use only values returned by the data tools.
- Do not state a conclusion the data does not support.
- Do not proceed with truncated data — if a response is short, redo the call.
- Do not invent product features. Mark assumed features as assumed.
- Do not write copy beyond efficacy or safety rules without evidence (e.g. "0% lead", "non-toxic", "100% avoidance").
