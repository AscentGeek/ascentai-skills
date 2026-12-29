---
name: lm-global-market-report
description: >-
  Compares how a brand or a category is searched on Google across South Korea, Japan and
  the United States with ListeningMind MCP (intent_finder · keyword_info) and generates a
  one-page "Search Comparison by Country" HTML report: search size and growth per country, search topics with each country's main keywords, themes compared across countries,
  each country's distinctive terms and words. It confirms the spellings and the scope with the user
  before analyzing. Needs two or three of kr · jp · us. Use it when the user asks for
  "search comparison by country", "cross-country search comparison", "compare search
  volume in Korea, Japan and the US", "overseas search demand comparison", "global brand
  awareness by country", or in Korean — "국가별 검색 비교", "국가별 검색량 비교",
  "한국 일본 미국 검색량 비교", "해외 검색량 비교", "글로벌 인지도 비교", "해외 시장 검색
  비교" — or in Japanese — 「国別検索比較」「国別の検索量比較」「日米韓の検索比較」
  「海外の検索需要比較」「グローバル認知度の比較」.
  If the user wants one country only, use lm-queryfinder-report instead.
allowed-tools: Bash, Read, Write, intent_finder, keyword_info
metadata:
  author: AscentKorea
  category: output
  tags: report, cross-country comparison
---

# lm-global-market-report — Search Comparison by Country

## Prerequisites

- **The ListeningMind MCP connector must be connected.** Data comes only from
  `intent_finder` · `keyword_info`. Never use another source and never invent numbers.
  Do not ask for an API key or look for one in environment variables or `.env`.
- python3 (standard library only). No pip install needed.
- Allow outbound network access to `fonts.googleapis.com` (fonts · falls back to system fonts if blocked).
- If an MCP tool call fails with "tool not found", the connector is not connected →
  ask the user to connect it and stop.
- If a required input is missing or the request is out of scope, do not guess —
  ask the user and stop until they answer.

## Execution

When the user asks for a search comparison across countries, **you must Read
`references/global-market.md` first**, then execute from Step 0 in order.
Do not skip steps on your own — in particular the **two confirmations with the user**
(Step 1 spellings · Step 3 scope). The numbers in this report depend on them.

`{SKILL_DIR}` is the absolute path of the directory this SKILL.md sits in
(`references/` · `_shared/` · `scripts/` are at the same level).

## What this report is, and is not

- It compares **Google search volume only**, in every country. For South Korea this leaves
  NAVER out, so the figure is called **"search size (Google)"** — never "market size".
  It is not sales, and it does not say which country to enter first.
- **Search size = the sum of the subject's own spellings.** Related keywords are never added
  into a size, because the number collected differs by country. They feed only the theme
  comparison, distinctive terms and words.
- Every volume on screen is the **monthly average of the last 12 months**; only the monthly
  trend chart shows actual monthly values.
- It needs **two or three countries** out of `kr` · `jp` · `us`. A single country is not a
  comparison — do not run this skill for one country.

## Inputs (ask the user in chat at Step 0)

| Input | Required | Note |
| --- | --- | --- |
| Subject | yes | One brand or one category. The report compares **one subject** across countries; it does not compare several brands with each other. |
| Countries (`markets`) | yes | Two or three of `kr` · `jp` · `us`. Never infer them, ask. |
| REPORT LANGUAGE (`lang`) | yes | `kr` (Korean), `jp` (Japanese) or `us` (English). The language of the report **and of the whole conversation**; independent of the countries analyzed (comparing Japan and the US in a Korean report is a normal combination). |

Ask for all of them **at once**, before any data call. Never decide them yourself.
If countries or report language are not explicit in the request, **ask once, in a single short
question, and do not guess.** Never infer the report language from the countries.

## Output

`{WORKDIR}/global-market-report.html` — a self-contained one-page HTML file.
`{WORKDIR}` is `tmp/reports/listeningmind-global-market-{subject}-{timestamp}/` inside the
running project.
Produce the artifact itself and tell the user its path. Do not stop at a plan.

## Who writes what

- **Code writes every number.** `global_aggregate.py` computes sizes, growth, rankings, lists
  and sums from the raw MCP responses.
- **You judge and you write sentences**: which spellings mean the subject, which related
  keywords are unrelated, which terms are candidates for a country's distinctive terms, which
  topics the keywords fall into and where the countries search differently, and the short texts
  of the report. When a sentence needs a number, copy it
  **exactly** from the digest the aggregator prints — `global_aggregate.py check` rejects any
  number that is not there.

---

## MCP call protocol

Data comes from the **ListeningMind MCP tools**. Because the caller is **you (the LLM)**
and not code, checking the cache and fetching the response file are your responsibility.

### Discover SKILL_DIR dynamically (at the top of every Bash command)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name lm-global-market-report 2>/dev/null \
    | grep -v '\.trash' | head -1)
[ -z "$SKILL_DIR" ] && echo "❌ skill path not found" >&2
echo "SKILL_DIR=$SKILL_DIR"
```

Install paths differ per host. The list above is only the set of known paths, so **if it comes
back empty, find the actual directory this SKILL.md sits in and use that** (the place where
`references/` · `_shared/` · `scripts/` are at the same level).

Use it in every later command · `python3 "$SKILL_DIR/scripts/mcp_cache.py" ...` · never hardcode a `cd`.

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
python3 "$SKILL_DIR/_shared/render/fetch_download.py" --meta "{WORKDIR}/meta_<file>.json" --out "{WORKDIR}/<file>.json"

# ③ store in the cache · --expect is the response's download.item_count
python3 "$SKILL_DIR/scripts/mcp_cache.py" store <tool> \
  --params '<the same JSON as ①>' --file "{WORKDIR}/<file>.json" --expect <item_count>
```

- `--params` (or `--params-file`) must be identical in ① and ③, or the next run will not hit the cache.
  It holds only the data parameters — not `response_format` · `user_query` · `is_skills` · `skill_desc`.
- If sha256 does not match, `fetch_download.py` fails → download once more. **Never proceed with a truncated file.**
- Do not read the file into context and copy it. **Pass files by path only** — the aggregator reads them.
- If a response is `result: FAILED`, tell the user the reason as given and stop (Lima balance, plan expiry, etc.).
  The one exception is "Too Many Requests": wait a moment and make the same call again, alone.
- Never shrink the query scope (number of keywords, `limit`, `data_type`) on your own. If it seems
  necessary, **do not proceed — tell the user.**

### Same call twice is not allowed

Check the cache before every call and store the response after it (steps ① and ③ above).
Never summarize or trim a response before storing it.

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
"skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}
```

> It is not attached automatically and is not part of the cache key — do not put it in
> `mcp_cache.py --params`.

## Don'ts

- Do not invent numbers. Use only values returned by the data tools.
- Do not state a conclusion the data does not support.
- Do not proceed with truncated data — if a response is short, redo the call.
- Do not run this skill for a single country, and do not skip the two confirmations with the user.
