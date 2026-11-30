---
name: lm-search-ad
description: "Builds Google search intent groups (keywords + search ad copy) from search data (ListeningMind MCP · cluster_finder · intent_finder · keyword_info). From a product URL, uploaded material, or a product name · brand · category, it splits co-searched keywords into 4–10 target segments (people, by entry motive); the user picks one segment at a time (its keywords can be expanded) and a copy type and tone. Each intent group gets keywords chosen by code on Google volume and search ad copy (10–15 headlines · 4 descriptions, checked against Google's limits). Output: one intent group page with copy versions, keyword table and Excel download, published as an artifact. Use it for \"search ad copy\", \"Google ads copy\", \"RSA headlines\", \"ad groups and keywords for {product}\", \"검색광고 카피\", \"구글 광고 문구\", \"광고 헤드라인 만들어줘\", \"{제품} 검색광고\", \"타겟 세그먼트와 광고 카피\", 「検索広告コピー」「Google 広告の見出し」「{商品}の検索広告」."
allowed-tools: Bash, Read, Write, WebFetch, cluster_finder, intent_finder, keyword_info
metadata:
  author: AscentKorea
  category: output
  tags: report, search-ads, google-ads, copywriting
---

# lm-search-ad — Search Ads (검색광고)

Turns search data into Google search **intent groups** — keywords grouped by search intent, each with search ad copy.
Keywords searched together with the category are split into target segments by **why a person comes to the category**;
each intent group gets keywords chosen by code, then copy written to answer them, checked against Google's limits.
**Intent group** = the keywords of a segment that share one search intent, shown together with the copy written for them.

## Prerequisites

- **The ListeningMind MCP connector must be connected.** Data comes only from `cluster_finder` · `intent_finder` · `keyword_info`.
  Never use another source and never invent numbers. Do not ask for an API key or look for one in environment variables or `.env`.
- python3 (standard library only). The Excel file is made by the page itself (download button).
- If an MCP tool call fails with "tool not found", the connector is not connected → ask the user to connect it and stop.

## Execution

When the user asks for search ad copy, **you must Read `references/search-ad.md` and `references/messages.md` first**, then run it from Step 0 in order.
Do not skip steps on your own. The user answers **only at the ⏸ steps** (search-ad.md **User flow**); everything else runs
without a question:

- ⏸ product check (1b · chat list, no card) → ⏸ one segment (6) → ⏸ keyword check (7a · only when warned) → ⏸ type · tone (7a) → ⏸ next step (7c · make more — intent group (when 2+) → type · tone / another segment / done)
- One segment per round. No MCP call before the product check is confirmed.
- **1 · Messages** — at every ⏸ stop, show the message in the format `references/messages.md` gives for it (same fixed
  sentences · labels · order; the sample values are examples — use this run's).
- **2 · End every ⏸ stop by showing its result as the message, with its numbered choice list.** Only when your tool list
  has **AskUserQuestion or ask_user_input**, show the card with the same options right after it — the card is the last thing.
  Otherwise the message is the last thing. Then wait for the user's answer.
- **3 · After every page** (new or republished) — the next-step stop, in the same turn; never end a turn on the page link.

| File | When |
|---|---|
| `references/search-ad.md` | Always, first · user flow · choices · Step 0 · Steps 6–8 · copy rules |
| `references/messages.md` | Always, first, with the run document · the exact message to show the user at every ⏸ stop |
| `references/segment.md` | Steps 0–6 · inputs · working folder · product context → seeds → communities → segments → Step 6 (list · pick card · more keywords · intent groups) |

## Two runtime inputs: TARGET MARKET and REPORT LANGUAGE

1. **TARGET MARKET (`gl`)** — `kr`, `jp` or `us`. Goes to every MCP call and decides **the language of the ad copy**.
2. **REPORT LANGUAGE (`lang`)** — `kr`, `jp` or `us`. Language of segment names, descriptions and the page UI (buttons ·
   column names · Excel headers). Passed to `seg_build.py build --lang`.

Market and report language are independent (`gl us · lang kr` = English ads explained in Korean). Never infer one from the
other. If the request does not make both explicit, ask once (segment.md Step 0).

**Chat language** — everything you say in chat is in **the language of the user's latest message**. Search terms and
numbers are never translated.

## Inputs (ask the user in chat at Step 0)

1. **Product** — a **URL** (brand site · own shop; large marketplaces may block fetching), **uploaded material** (detail page capture · product sheet · brand guide),
   or **product name · brand · category** (all three required). How to gather and confirm it: `references/segment.md` Step 1.
2. **TARGET MARKET (`gl`)** · 3. **REPORT LANGUAGE (`lang`)**

Never ask for target, concept or marketing context — the search data finds the segments and their needs.

## Output

One intent group page per run, published as an artifact (fixed · code-built · do not hand-edit HTML/CSS).

| Part | Content |
|---|---|
| Header | brand · product / 구글 검색광고 키워드 세팅 / 엑셀 다운로드 |
| Segment | dropdown of the segments made (full names) · 인텐트 그룹 chips when split · 카피 버전 n개 · 헤드라인 n/15 · 설명 n/4 |
| Ad preview | version buttons (유형 · 톤, shown from the first version) · Google-style preview cycling headline combinations · 카피 전체 보기 (헤드라인 then 설명 on one screen: 분류 · 역할 · 문구 · 글자 수 · 복사) — all for the version selected |
| 인텐트 그룹 키워드 | ⓘ criteria · 기준 filter chips (전체 · 볼륨 · 효율 · 빈틈 · 시즌, on both tabs; a criterion chip shows a chart: 볼륨 · 효율 · 빈틈 = a histogram of the segment's keywords (검색량 · CPC · 경쟁도) with the selected ones in the criterion color and the cut-off line, hover lists the keywords; 시즌 = a keyword × month heatmap (years averaged; up to 10 keywords, selected first), the upcoming months outlined) · 참고 / 전체 tabs · keyword · 검색 의도 · 월 검색량 · CPC (USD) · 경쟁도 · 기준 · sortable |
| 인텐트 그룹 세팅 | intent group name · 검색 특징 (the segment's description, or the bundle's `desc` when split) · 핵심 소구점 (`point` of the version on screen) · keywords (copy) |

Excel (from the page): 카피 (인텐트 그룹 · 유형 · 톤 · 구분 · 분류 · 역할 · 문구 · 글자 수 · 제한) · 키워드 (인텐트 그룹 · 키워드 · 검색 의도 · 월
검색량 · CPC · 경쟁도 · 기준). Match types are not set — the advertiser chooses them in Google Ads.

## MCP call protocol

### Discover SKILL_DIR (at the top of every Bash command)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name lm-search-ad 2>/dev/null | grep -v '\.trash' | head -1)
[ -z "$SKILL_DIR" ] && echo "❌ skill path not found" >&2
R="$SKILL_DIR/_shared/render"; CACHE="$SKILL_DIR/scripts/mcp_cache.py"
```

If it is empty, use the folder this SKILL.md is in (`references/` · `_shared/` · `scripts/` are on the same level).

### 2 steps per call (no exceptions)

```bash
# ① Before the call · check the cache
python3 "$CACHE" lookup <tool> --params '<MCP parameter JSON>' --out "$WORKDIR/<file>.json"
```

- **exit 0 = hit** → do not call MCP.
- **exit 2 = miss** → call the tool as shown in the call example (`references/segment.md` · `references/search-ad.md`), then ②.

```bash
# ② Download → verify → store in the cache (one command)
python3 "$R/fetch_dl.py" --url "<browser_download_url>" --out "$WORKDIR/<file>.json" \
  --sha256 <download.sha256> --items <download.item_count> --tool <tool> --params '<the same JSON as ①>'
```

- `--params` **must be identical** in ① and ②. If they differ, the next run will not hit the cache.
- The cluster_finder envelope has no `item_count` → drop `--items`.
- **Do not use `curl`.** If the result says it was saved to a host file (`Tool result too large…stored at …`), that is not a failure —
  `cp "<saved path>" "$WORKDIR/<file>.json"` then `mcp_cache.py store <tool> --params '<same JSON>' --file "$WORKDIR/<file>.json"`. Do not call again.
- Never shrink the keyword count · `limit` · `data_type`, and never summarise or excerpt records because a response is large.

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

### Failed calls

- `Too Many Requests` — concurrency limit. Repeat the same call a little later. **Never call two MCP tools at once.** One at a time.
- Any other failure (`result` = `FAILED`, `Not Authenticated` · `Invalid API Key` from the plan, a server error) — this skill
  cannot continue without cluster_finder and keyword_info (a failed intent_finder only skips 더 찾아보기). Stop and pass on the reason exactly as given; ask the user to check
  the connector, the seed, the market and the plan. Do not invent data.
- `Insufficient Lima` · `Account Locked` — stop and pass on the reason exactly as given.
- Never store a failed call in the cache.

### Credits

Cost is counted by **calls**, not keywords. keyword_info takes up to 1,000 keywords per call — do not split more than needed.
Only state values confirmed by the envelope's `cost_detail.total_cost`, and never state the remaining balance.

## Don'ts

- Do not show a card for something the user has not seen — the product summary (1b), the segment list (6) and what was made (7b · 7d · 7e) are sent with SendUserMessage **before** the next card. Making something and going straight to a card leaves the user with nothing to read.

- Do not invent product facts — numbers, certifications, prices, discounts, awards or rankings that are not on the page, in the user's material, or among the facts the user confirmed.
- Do not ask the user for features, target, concept or marketing context at the start — the search data answers those.
- Do not write another brand's name in the copy.
- Do not ask whether to find more keywords (4b) or whether to split into intent groups (4c) — just do it.
- Do not use claims the brand guide forbids. Superlatives or rankings ("best", "No.1", "1위"), prices or discounts, and comparisons with other brands only when a confirmed source supports them — otherwise never.
- Do not restate search volume as sales, market share or expected clicks. Do not add budget splits or bid amounts.
- Do not edit numbers in data.json, facts.md or page.json, and do not pick intent group keywords yourself — code does.
- Do not hand-edit the page HTML; change ad_<id>.json and run `render_report.py add` + `render` again.
