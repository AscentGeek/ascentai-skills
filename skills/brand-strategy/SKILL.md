---
name: lm-brand-strategy
description: >-
  Brand Strategy · From one brand or category word, reads 4 years of ListeningMind search
  data (intent_finder · cluster_finder · path_finder · keyword_info · ai_overview) to map the
  market, competitive set, needs, buying situations (CEP), AI overviews and search paths.
  Judges the subject brand's position as ahead · contested · behind, then writes a strategy
  and action plan as one HTML report (keyword detail table · in-page Q&A). Markets kr · jp · us
  and report languages Korean · Japanese · English, chosen separately. Use it for
  "brand strategy", "marketing strategy report", "competitive landscape",
  "where does our brand stand", or in Korean — "브랜드 전략", "마케팅 전략 세워줘",
  "{브랜드} 전략 리포트", "{카테고리} 시장 분석", "경쟁 구도", "우리 브랜드 위치" —
  or in Japanese — 「ブランド戦略」「マーケティング戦略レポート」「競合状況」.
  For the competitive map alone use lm-brand-competition; for demand change over time
  use lm-search-demand-report.
allowed-tools: Bash, Read, Write, intent_finder, cluster_finder, path_finder, keyword_info, ai_overview
metadata:
  author: AscentKorea
  category: output
  tags: report, brand strategy, competition, market, action plan
---

# lm-brand-strategy — Search-data marketing strategy

> Version is in `skill.yaml` · history in `CHANGELOG.md`. The build injects it into this
> frontmatter, the `skill_desc` examples and the report footer — do not write it here.

One input (a brand or a category word) runs the whole way: **define the market → organise the
data → judge the subject's position → write the action plan.** The report is a single HTML page:
00 summary · 01 market definition · 02 size and trend · 03 competitive set · 04 needs · situations ·
AI overview · 05 search paths · 06 subject position · 07 strategy and execution · keyword detail ·
Q&A · appendix (method · limits · how each number was computed).

Scripts produce every number, table, chart, calculation note, hover and disclosure.
**You (the LLM) write only two files** — `config.json` (the setup) and `strategy.json`
(the reading and the plan).

## Prerequisites

- **The ListeningMind MCP connector must be connected.** Data comes only from
  `intent_finder` · `cluster_finder` · `path_finder` · `keyword_info` · `ai_overview`.
  Never use another source and never invent numbers.
  Do not ask for an API key or look for one in environment variables or `.env`.
- python3 (standard library only). No pip install needed.
- If an MCP tool call fails with "tool not found", the connector is not connected →
  ask the user to connect it and stop.
- If a required input is missing or the request is out of scope, do not guess —
  ask the user and stop until they answer.
- If the request contains personal data (phone · email · ID / card / account numbers), stop before
  calling MCP and ask for the request again without it (see "user_query").

## Inputs (ask the user in chat at Step 0)

| Input | Required | Note |
| --- | --- | --- |
| Seed | yes | a brand name or a category word, in the target market's language |
| TARGET MARKET (`gl`) | yes | `kr` · `jp` · `us` · never infer it, ask |
| REPORT LANGUAGE (`lang`) | yes | `kr` · `jp` · `us` · independent of the market, never infer one from the other |
| Brand or category | only if ambiguous | words that can be both ("비타민B", "설화수") — ask in the same card |
| Subject brand | yes, in category mode | whose side the plan is written from |
| Competitor set | yes, in brand mode | confirmed by the user from candidates (subject included, 3 minimum) |
| Goal for this strategy | no | asked **after** the digest, at Step 4 · it orders the plan, never the judgement |

Ask for the first three (and the ambiguity, if any) **at once, in one AskUserQuestion, before any
data call.** Never decide them yourself. If the request already names them, still confirm.
If the user never answers, proceed with the market you inferred and the user's own language, and
say so in the first line of the reply.

## Execution

Read `references/method.md` first, then run the steps in order.
`{SKILL_DIR}` is the absolute path of the directory this SKILL.md sits in.

0. **Ask market · language · input type** (above). Create `runs/<slug>/{data,work,report}` and
   start `config.json` (`references/config-spec.md`, examples in `examples/`).
1. **Collect** — brand input: §1-A below. Category input: §1-B below.
2. **Write needs and situation clues** into `config.json` (§2).
3. **Analyse** — `python3 {SKILL_DIR}/scripts/analyze.py runs/<slug>` → `work/analysis.json`,
   `work/keywords.json` and a digest on screen. Read the digest and fix odd numbers before going on.
4. **Ask the goal** — one AskUserQuestion, built from what the digest actually shows (§4).
5. **Write `work/strategy.json`** — the reading and the plan (`references/strategy-spec.md`).
6. **Render and publish** — `python3 {SKILL_DIR}/scripts/render.py runs/<slug>` → `report/index.html` (§6).

### Market (gl) and report language (lang) — decided separately

| | kr | jp | us |
| :-- | :-- | :-- | :-- |
| Search volume source | Naver + Google | Google | Google |
| Gender · age | yes → 02 "who searches", 06 "searchers" | **no** → show search intent (T·C·I·N) instead and say so in the limits | no (same) |
| Spelling-variant merge | off (default) | **on** (default) | **on** (default) |

- `gl` is the market analysed, `lang` is the language of the report and the conversation.
  **They are independent** — a US market report can be written in Japanese.
- Names in `needs` · `cep` · `own_lines` and `need_title` appear on screen, so write them in the
  **report language**; clues and brand aliases in the **market language** (US market, Japanese
  report → name 「ランニング」, clue "running"). Brand keys use the report-language spelling.
- Seeds, brand aliases and need/situation clues are in the **market language** (for Japan include
  both katakana and latin: 「ナイキ」「nike」, 「エアマックス」「air max」).
- Screen wording comes from `labels/<lang>.json` — the three files must have identical keys, or
  render stops. Market names and sources live in every language file (`country.*`, `source.*`).
- Sentences in `strategy.json` (titles · readings · plans · roadmap · KPI · question examples ·
  limits) are in the **report language**. `kind` accepts the internal code or the report-language
  name (방어·극복·기회·장기 / 防衛·挽回·機会·長期 / Defend·Catch up·Opportunity·Long-term).
- If market language ≠ report language, write a `{original: translation}` file of the keywords that
  appear on screen and point `config.translations` at it — a "translate keywords" toggle appears.
- **Spelling variants in jp · us**: Google Keyword Planner gives the same volume to re-ordered,
  mis-typed or re-spaced forms (「nike」「nikep」「にけ」). Summing them inflates the market 1.5–1.7×
  and skews every share. `analyze.py` groups keywords whose 48-month values are identical and counts
  one representative (`dedupe_variants`, `references/method.md`). Check the "spelling variants"
  line at the top of the digest.
- In jp, paths that cross between brands are very rare (1 of 969 from Nike). If a path row has too
  few paths, leave it out of `judge` and say so.

### 1-A. Brand input

1. **Find competitor candidates** — call `cluster_finder` (data_type rels), `path_finder`
   (limit 1000) and `intent_finder` on the input brand. Run
   `python3 {SKILL_DIR}/scripts/collect.py tokens runs/<slug> <file…>` and pick brands from the
   words that co-occur.
2. **Confirm the set** — show each candidate with its keyword count in one AskUserQuestion
   (multiSelect). There is no upper limit and the user may add their own.
   **If fewer than 3 including the subject, stop** and say why.
3. **Collect** — `intent_finder` per confirmed brand (volume_threshold 10, limit 10000). Then
   `collect.py batches runs/<slug> <intent file…>` keeps only keywords containing a brand name and
   writes `work/kw_params_*.json`. Over 3,000 keywords → raise volume_threshold on **every** seed
   together and refetch (`references/method.md`).
4. **Category comparison** — 1–3 category words through `intent_finder`, then about 600 brand-free
   keywords through `keyword_info` into `files.category_keyword_info`.
5. `keyword_info` (data_type all, 1,000 at a time) → `files.keyword_info`.
6. `path_finder` — the subject, 1–2 comparison brands (to check the reverse direction), and
   1–2 category words.
7. `ai_overview` — category words (AI overview of brand-free searches) and the brand names
   (situations in brand AI overviews), limit 300–400.

### 1-B. Category input

1. **Collect** — the category word plus synonyms, spacing and typo variants (「클렌징폼」「폼클렌징」
   「클렌징 폼」「폼클렌저」「세안폼」…) through `intent_finder` (volume_threshold 10, limit 10000).
   `category_regex` must be wide enough for infixes (「클렌징 젤 폼」) and typos (「폼 크린싱」).
   `collect.py batches` keeps the matches. The 3,000 rule is the same.
2. **Find the brands** — from `collect.py tokens` and the top keywords, write `brands` and the
   **product → brand** groupings (「녹두」 → 비플레인). Retailers go in `channels`.
3. `keyword_info` (all) → run `analyze.py` once to see the brand share ranking.
4. **Confirm** (one AskUserQuestion): how many brands to show separately (default top 20 + other),
   whether to keep the product groupings, and **which brand is the subject**.
5. `path_finder` — 2 category words, the subject, the subject's lead product, the share leader.
   `ai_overview` — the category words, limit 300.

### 2. Needs and situation clues

From the top keywords, write `needs` (what they want to know or choose: recommendations,
ingredients, price and where to buy, skin type …) and `cep` (the situation: removing sunscreen,
military PX, exams …).
After running, **always read** the digest's top keywords per need and situation, and fix any clue
that caught the wrong thing (a clue inside a brand name, a product name that looks like a situation).

### 4. Ask the goal — after the data is organised, not before

**After** reading the digest, one AskUserQuestion: "Is there a goal for this strategy?" Build the
options from what the digest showed (e.g. "follow the data (recommended)", "lead on the low-pH
need", "win the men's segment", "recover share"). The judgement is made from data only; the goal
changes **only the order** of the action plan. No answer → follow the data.

### 5. Write the reading and the plan

Write `work/strategy.json` (`references/strategy-spec.md`, example `examples/strategy.cleansing.json`).
- Numbers inside sentences must already exist in the digest or `analysis.json`. Never add or divide
  two numbers yourself, and never quote a number from another run — if a new figure is needed,
  compute it in `analyze.py` and name it.
- Read paths in order of how many paths take them; if a flow was only seen in one file, say so.
- Give every `judge` row an action-plan number. Plans run defend → catch up → opportunity →
  long-term (a stated goal moves its own row to the front).

### 6. Render and publish

**Style** — the same ListeningMind tokens as lm-queryfinder-report (`assets/lm-theme.css`:
Noto Sans KR · JP · Latin, blue-grey greys, LM coral · purple, white cards with a thin grey border,
dark gradient cover, grey tab contents). i18n picks the typeface from `lang`. Change colour or card
shape in `lm-theme.css`, never in `report.css`.

**Order on screen** — search purposes and situations appear everywhere (tables, judgement, filters,
AI overview) sorted by **12-month search volume**; render does the sorting. The judgement table runs
market share → purpose → situation → AI overview (all first) → paths, and within each group by
volume. `judge` in `strategy.json` only chooses which rows appear. The order of `needs` · `cep` in
config is only the priority for "first match wins".

```
python3 {SKILL_DIR}/scripts/render.py runs/<slug>       # → report/index.html
```

- Open it in a browser: no script errors, and the judgement and path tables are not empty.
- Publish with the Artifact tool if there is one. The **Q&A** area calls Claude from the page, so a
  new artifact is publish → `declare_capabilities({"sample": {}})`, an existing one is declare →
  publish. Where that is unavailable the area becomes a short notice instead.
- Talk in the report language, unless the user writes in another one — then answer in theirs.
- Final reply: 2–3 lines of conclusion (the market, the subject's position, the first action) and
  the limits the user should know (paths seen from one direction only, rule-based classification
  error, and so on).

## Output

`runs/<slug>/report/index.html` — one self-contained HTML page (light/dark).
On Claude.ai publish it as an artifact and give the link; on other hosts hand over the file path.
Produce the artifact itself. Do not stop at a plan.

## Data call cost (tell the user up front)

Tell the user in one line, in the REPORT LANGUAGE, before collecting:

- **One report: roughly 50–90 Lima** (measured 2026-12-09 · 5 brands, brand mode) —
  `intent_finder` × (brands + category words), `keyword_info` × (one per batch),
  `path_finder` × 3, `ai_overview` × 1, `cluster_finder` × 1.

> Measured: **kr 74 Lima** (11,381 keywords · 19 batches) · **us 48 Lima** (7,030 · 8 batches).
> `keyword_info` dominates the bill, and the batch count — not the keyword count — is what you pay
> for. Two things drive it up: a dense market, and a market language that escapes (kr · jp), where
> batches are cut by size rather than by the 1,000 cap. **Raising `volume_threshold` is the lever**
> — in the US run, 100 → 1,000 cut 31 batches to 8 and the bill from ~62 to 16 Lima for the same
> analysis, while also fixing truncated seeds. Tell the user the range before collecting, and the
> measured total after.

Do not quote per-tool unit prices. After the run, report the real cost as the sum of
`cost_detail.total_cost` from the responses.

## Scripts

| File | What it does |
| :-- | :-- |
| `fetch_dl.py` · `mcp_cache.py` | fetch `download_url`, verify sha256 and item count, session cache |
| `collect.py` | `tokens` (material for brand candidates) · `batches` (keyword_info request files, warns past 3,000) |
| `i18n.py` | report-language wording (`labels/`), market names and sources, short numbers (만·万·K/M), Korean particles |
| `lmkit.py` | read config, read keyword_info and AI overview, match brands · channels · needs · situations |
| `analyze.py` | spelling variants (jp·us) · market · composition · season · searchers · brand share · needs · situations · AI overview · paths · judgement · gaps → `analysis.json`, `keywords.json`, digest |
| `render.py` | analysis + strategy → HTML (uses `report_kit` · `kw_detail` · `qa_section`) |
| `report_kit.py` | line · bar · season charts (hover), disclosure, tooltips |
| `kw_detail.py` | keyword detail table (filter · sort · intent · pages · sparkline) |
| `qa_section.py` | the Q&A area (answers from the report body and the keyword data) |

---

## MCP call protocol

Data comes from the **ListeningMind MCP tools**. Because the caller is **you (the LLM)**, two things
are your responsibility: ① check the cache ② secure the response file.

### Discover SKILL_DIR (at the top of every Bash command)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name lm-brand-strategy 2>/dev/null \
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
  --params '<MCP parameter JSON>' --out "runs/<slug>/data/<file>.json"
```

- **exit 0 = hit** · the file is filled → **do not call MCP.**
- **exit 2 = miss** · go to ②.

```bash
# ② Call MCP → save the raw response verbatim to a file → store it in the cache
python3 "$SKILL_DIR/scripts/mcp_cache.py" store <tool> \
  --params '<exactly the same JSON as in ①>' --file "runs/<slug>/data/<file>.json" \
  --expect <length of the envelope's data array>
```

`--params` must be **identical character for character** in ① and ②.

### Response file rules

- **Pass files around by path only.** Never pull the contents into your context and rewrite them.
- **No summarizing · excerpting · restructuring. Do not drop a single record.**
- If the host saved the result to a file (`Tool result too large…stored at …`),
  **do not call again** — copy that file to the run's `data/` directory.
- **Forbidden** · reducing keywords queried, lowering `limit`, or excerpting records because the
  response is large. If reducing scope seems unavoidable, stop and tell the user.

### Fetch large responses with `download_url` (default for every tool)

Call the tools with `"response_format": "download_url"` and fetch with:

```bash
python3 "$SKILL_DIR/scripts/fetch_dl.py" \
  --url "<download.browser_download_url>" --sha256 "<download.sha256>" \
  --items <download.item_count> --out "runs/<slug>/data/<file>.json"
```

- On failure, **do not call the tool again** — only redo the download.
- If the download is blocked by network policy, do not drop `response_format` and call again — tell
  the user and ask how to proceed (it would buy the same data twice).
- `response_format` · `user_query` · `is_skills` · `skill_desc` are excluded from the cache key.

### Session cache

`~/.lima-agents/mcp-cache/<session>/` · the same `(tool + parameters)` is not bought twice in one
conversation, including calls made by sibling skills. `LIMA_MCP_REFRESH=1` bypasses the cache.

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

**Never call MCP tools in parallel.** `path_finder` in particular allows one request at a time
(per account, whichever tool) — send every data call one after another.

### Failed calls

If a tool error comes back, read the reason; never guess a cause.

- `Too Many Requests` — wait a moment, retry the same call **once**; if it fails again, stop and report.
- `Insufficient Lima` — balance exhausted; stop, report as given, say a top-up is needed.
- `Account Locked` — plan expired; stop and report (not a balance problem).
- `Not Authenticated` · `Invalid API Key` — stop, report, ask to check the connector and plan.
- `Internal Server Error` · `Service Unavailable` · other — server-side; stop and report as given.
- **Never store a failed response in the cache.** Do not invent data.
- If `intent_finder` or `keyword_info` fails, the report cannot be built — stop. One failing
  `ai_overview` or a competitor's `path_finder` is survivable; say which part is missing.
- State only costs confirmed from `cost_detail.total_cost`; never state the remaining balance.

## Don'ts

- Do not invent numbers. Use only values returned by the data tools.
- Do not state a conclusion the data does not support.
- Do not proceed with truncated data — if a response is short, redo the call.
- Do not add, divide or carry over numbers between runs — compute them in `analyze.py` and name them.
- Do not show gender · age for `jp` or `us`; those markets do not return it.
