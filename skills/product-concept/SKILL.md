---
name: lm-product-concept
description: >-
  Finds product concept candidates for a category from search data (ListeningMind MCP · cluster_finder ·
  intent_finder · keyword_info · ai_overview): groups the queries around 3–4 seeds into consumer situations, ranks
  them by Google search demand, lets the user pick 1–3, and proposes a concept for each with the consumer need, proposals
  grounded in rising queries and the features AI Overviews repeatedly mention. Output is a 16:9 slide-style
  "Product Concept Discovery" board (HTML). Use it for "product concept discovery", "new product concept
  from search data", "{category} new product concept", "what should we make and for whom", or in Korean —
  "제품 컨셉 발굴", "상품 기획 아이디어", "{카테고리} 신제품 컨셉", "무엇을 누구에게 만들까" — or in
  Japanese — 「製品コンセプト発掘」「検索データから商品企画」「{カテゴリ}の新商品コンセプト」.
  For positioning an existing product, use lm-product-positioning; for why demand changed,
  search-demand-report; for seasonal patterns, lm-season-trend-report.
allowed-tools: Bash, Read, Write, cluster_finder, intent_finder, keyword_info, ai_overview
metadata:
  author: AscentKorea
  category: output
  tags: report, product concept, consumer situation, ai overview
---

# lm-product-concept — Product Concept Discovery

Finds clues for product concepts in search data. The report answers three questions.

1. Situations · in which situations are consumers searching, and for what?
2. Priority · which of those situations have the largest search demand?
3. Concepts · for each situation the user picks, what could be made — and what do the evidence queries and AI Overviews say?

The result is evidence for a planning decision. Concepts are **proposals**, not conclusions.
Never assert "this will sell" or "there is a market"; write only as far as the search numbers show.

## Prerequisites

- **The ListeningMind MCP connector must be connected.** Data comes only from
  `cluster_finder` · `intent_finder` · `keyword_info` · `ai_overview`. Never use another source and never invent numbers.
  Do not ask for an API key or look for one in environment variables or `.env`.
- python3 (standard library only). No pip install needed. The screen check (`scripts/check_fit.py`)
  runs only if Playwright is installed and is skipped otherwise.
- Access to `fonts.googleapis.com` (fonts · falls back to system fonts if blocked).
- If an MCP tool call fails with "tool not found", the connector is not connected →
  ask the user to connect it and stop.
- If a required input is missing or the request is out of scope, do not guess —
  ask the user and stop until they answer.

## Inputs (ask the user in chat at Step 0)

| Input | Required | Note |
| --- | --- | --- |
| Category | yes | The product category the user named. If it cannot be read from the message, ask once |
| Seed keywords (3–4) | yes | Broad names for the category, chosen by Claude and **confirmed by the user** |
| Target market `gl` | yes | `kr` · `jp` · `us` · the search market to analyze |
| Report language `lang` | yes | `kr` (Korean) · `jp` (Japanese) · `us` (English) · also the chat language from then on |

Market and report language are independent (`--gl us --lang kr` is valid).
If the user did not state them, infer them from the message language and confirm them
**together with the seeds, in one message**. Do not call any MCP tool before all four are confirmed.

## Execution

When asked for product concept discovery, **Read `references/product-concept.md` first** and follow it
from Step 0 in order. Do not skip steps.

`{SKILL_DIR}` is the absolute path of the directory holding this SKILL.md (`references/` · `scripts/` · `labels/` sit next to it).

| Step | Who | What |
| --- | --- | --- |
| 0 | LLM · user | Confirm category · seeds · market · language → working folder |
| 1 | MCP | `cluster_finder` once per seed → merge |
| 2 | LLM → code | Exclusion rules for unrelated queries → filter |
| 3 | MCP → code | `keyword_info` per 1,000 queries → 48-month Google volume |
| 4a | LLM → code | First situation groups |
| 4b | LLM → MCP → code | Representative queries of **every** group → `intent_finder` once → `keyword_info` once → missed queries added |
| 4c | LLM → code | Regroup (4–20) → code ranks by monthly average volume and recommends 3 |
| 4d | code → user | Situation list page (`product-concept-pick.html` · an artifact when possible) → the user **picks 1–3 situations** by number in the chat (or "as recommended") |
| 5 | LLM → code | One concept per picked group + evidence queries |
| 6 | MCP · LLM → code | `ai_overview` per concept → features · scenes · code counts overviews |
| 7 | LLM → code | Detailed needs · products in overviews → code adds rising queries · seasonality · ad competition |
| 8 | LLM | Concept proposals (2–3 per concept) with data placeholders |
| 9 | code | Render the report · screen check |
| 10 | LLM | Publish or send the file · one-line reply |

**Numbers come from code, interpretation from the LLM.** Volumes, growth rates, ranks and overview
counts are computed by `scripts/concept_aggregate.py` from the raw responses. Sentences the LLM writes
contain no numbers — they use placeholders (`{{kw:query}}` etc.) that the renderer fills from data.

## Output

`{WORKDIR}/product-concept-report.html` — one self-contained 16:9 slide-style HTML file
(slides scale to the screen width · vertical scroll · print/PDF one slide per page).
`{WORKDIR}` is `tmp/reports/product-concept-{first seed}-{timestamp}/` inside the current project.
If an artifact tool is available, publish this file as an artifact; otherwise send the file to the user.
Produce the artifact itself. Do not stop at a plan.

Slides (2 + 3 per concept · 11 with 3 concepts): cover (purpose + concepts) → situation ranking by search demand (click a row for all its queries) → for each concept a
**board** (consumer need · concept proposals), **search data** (search characteristics · group queries · search season) and
**AI Overviews** (common features · usage scenes · brands, each opening the overview passages, full text and sources behind it).

## Analysis rules

- Use **Google volume (`gg`) only.** Naver volume exists only in Korea, so mixing it would change the basis by country.
- Monthly volume is counted **up to last month**. The aggregator drops months not yet collected.
- Use only queries the tools returned. Never add queries that were not collected — the aggregator filters them out.
- Separate facts (search numbers) from interpretation and proposals. Say "not confirmed" for what you could not confirm.
- Titles state observations, not verdicts.

## MCP call protocol

### Locate SKILL_DIR (at the start of every Bash command)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name lm-product-concept 2>/dev/null \
    | grep -v '\.trash' | head -1)
[ -z "$SKILL_DIR" ] && echo "SKILL_DIR not found" >&2
echo "SKILL_DIR=$SKILL_DIR"
```

If it is empty, find the real directory of this SKILL.md and use it. Do not hard-code `cd`.

### One call at a time

Call ListeningMind tools **one at a time, in sequence**. Parallel calls fail with "Too Many Requests".

### Every call in three steps

Call every tool with `"response_format": "download_url"`. The response then carries only download
metadata (`download.browser_download_url` · `sha256` · `item_count`), not the data.

```bash
# ① before the call · check the cache
python3 "$SKILL_DIR/scripts/mcp_cache.py" lookup <tool> \
  --params '<MCP parameter JSON>' --out "{WORKDIR}/<file>.json"
# exit 0 = hit (the file is filled · do not call the tool) · exit 2 = miss (call it)

# ② call the MCP tool → save the response as is → download the file and verify sha256
cat > "{WORKDIR}/meta_<file>.json" <<'DUMP_EOF'
<the full MCP response JSON, verbatim>
DUMP_EOF
python3 "$SKILL_DIR/scripts/fetch_download.py" --meta "{WORKDIR}/meta_<file>.json" --out "{WORKDIR}/<file>.json"

# ③ store in the cache · --expect is the response's download.item_count
python3 "$SKILL_DIR/scripts/mcp_cache.py" store <tool> \
  --params '<the same JSON as ①>' --file "{WORKDIR}/<file>.json" --expect <item_count>
```

- `--params` must be identical in ① and ③, or the next run will not hit the cache.
- Store `cluster_finder` without `--expect` (its `item_count` is counted differently from the file; sha256 already verified the file).
- If sha256 does not match, `fetch_download.py` fails → download once more. **Never proceed with a truncated file.**
- Do not read the file into context and copy it. **Pass files by path only** — the aggregator reads them.
- If a response is `result: FAILED`, tell the user the reason as given and stop (Lima balance, plan expiry, etc.).
- Never shrink the query scope (number of queries, data types) on your own. If it seems necessary,
  **do not proceed — tell the user.**

### Session cache

`~/.lima-agents/mcp-cache/<session>/` · within the same conversation, the same (tool + parameters) is
not called again, including data another ListeningMind skill fetched with the same parameters.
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
"skill_desc": {"name": "lm-product-concept", "version": "__SKILL_VERSION__"}
```

> It is not attached automatically and is not part of the cache key — do not put it in
> `mcp_cache.py --params`.

## Don'ts

- Do not invent numbers. Use only values returned by the data tools.
- Do not state a conclusion the data does not support.
- Do not proceed with truncated data — if a response is short, redo the call.
- Do not present a concept as a decision ("make this", "this will sell"). It is a proposal.
- Do not add queries that the tools did not return.
