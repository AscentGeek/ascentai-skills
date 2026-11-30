---
name: lm-ad-storyboard
description: Plans a short-form video ad storyboard from search data (ListeningMind MCP · cluster_finder · intent_finder · keyword_info). From a product URL or a product name · brand · category it finds 4–10 target segments (people, by entry motive), lets the user pick one, splits its keywords into 1–3 intent groups and, one intent group at a time, lets the user pick a strategy (of 3) and a scenario (of 2), then writes its scenes (shot · action · caption · voiceover · composition · lighting · props) and a ready-to-paste English image prompt per scene. Videos and images are made in external tools. Output is one ad storyboard page (intent group tabs · scenarios · scenes · prompts · Excel) published as an artifact. Use it when the user asks for "video ad storyboard", "ad storyboard", "short-form ad script", "storyboard for {product}", or in Korean — "광고 콘티", "광고 스토리보드", "숏폼 광고 콘티", "영상 광고 시나리오", "{제품} 콘티" — or in Japanese — 「広告絵コンテ」「広告ストーリーボード」「ショート動画広告の構成」「{商品}の絵コンテ」.
allowed-tools: Bash, Read, Write, WebFetch, cluster_finder, intent_finder, keyword_info
metadata:
  author: AscentKorea
  category: output
  tags: report, video-ads, short-form, storyboard, scenario, image-prompt
---

# lm-ad-storyboard — Ad Storyboard (광고 스토리보드)

Turns search data into a short-form video ad storyboard for **one target segment**: per intent group (one at a time), the
user picks a strategy and a scenario, which becomes a list of scenes with the shot, the action, the caption, the voiceover and the art direction, plus an
English image prompt per scene. **The skill's code never generates video or images** — the user takes the storyboard to
production or pastes the prompts into an image tool; only when this conversation has an image tool and the user asks at ⑤,
you make the 3 reference images (character sheet · key visual · background) and every scene image, and the page shows them.

## Prerequisites

- **The ListeningMind MCP connector must be connected.** Data comes only from `cluster_finder` · `intent_finder` · `keyword_info`.
  Never use another source and never invent numbers. Do not ask for an API key or look for one in environment variables or `.env`.
- python3 (standard library only).
- If an MCP tool call fails with "tool not found", the connector is not connected → ask the user to connect it and stop.
- Never call a video or image API from code, and never generate an image the user did not ask for.

## Execution

When the user asks for an ad storyboard, **you must Read `references/ad-storyboard.md` and `references/messages.md` first**, then run it from Step 0 in order.
Do not skip steps on your own. The user answers only at these steps; everything else runs without a question:

- ⏸ inputs (Step 0 · only what is missing) → ⏸ product check (1b · chat list, no card) → ⏸ one segment (6 · skipped if already named) → ⏸ intent group (when 2+) → ⏸ strategy (1 of 3 · or 전략 추가 생성 → 3 more) → ⏸ video conditions (length · cuts · story type) → ⏸ scenario (1 of 2 · or 시나리오 추가 생성 → 1 more)
- After the page: ⏸ next step (⑤ · make more — any intent group, from a new strategy · a new tab or the next scenario of that tab / another segment / images · reference 3 + every scene / done)
- No MCP call before the product check is answered.
- **1 · Messages** — at every ⏸ stop, show the message in the format `references/messages.md` gives for it (same fixed
  sentences · labels · order; the sample values are examples — use this run's).
- **2 · End every ⏸ stop by showing its result as the message, with its numbered choice list.** Only when your tool list
  has **AskUserQuestion or ask_user_input**, show the card with the same options right after it — the card is the last thing.
  Otherwise the message is the last thing. Then wait for the user's answer.
- **3 · After every page** (new or republished) — the next-step stop, in the same turn; never end a turn on the page link.

| File | When |
|---|---|
| `references/ad-storyboard.md` | Always, first · Step 0 · Steps 6–9 (video setup · storyboard.json · render · images) |
| `references/messages.md` | Always, first, with the run document · the exact message to show the user at every ⏸ stop |
| `references/segment.md` | Steps 0–6 (inputs · working folder · product context → seeds → segments → Step 6 list · pick card · more keywords · intent groups) · shared module |

## Two runtime inputs: TARGET MARKET and REPORT LANGUAGE

1. **TARGET MARKET (`gl`)** — `kr`, `jp` or `us`. It goes to every MCP call and decides **the language of captions and voiceover**.
2. **REPORT LANGUAGE (`lang`)** — `kr`, `jp` or `us`: page UI, segment names, strategy, scenario titles and scene descriptions.

Market and report language are independent. If the request does not make both explicit, **ask once, in a single short
question** (`references/segment.md` Step 0). No MCP call before both are fixed.

**Chat language** — everything you say in chat is in **the language of the user's latest message**. Search terms and
numbers are never translated.

## Inputs (Step 0)

1. **Product** — a **URL**, **uploaded material**, or **product name · brand · category** (all three required) — the same
   routes and fact rules as every skill (`references/segment.md` Step 1).
2. **Product photo** (optional) — taken from the URL (`og:image`) or uploaded · used in the scene prompts.
3. **Setup** — which intent group (when 2+), length `30` · `60` · `90` · `120` · `180` seconds and story type (one-cut impact ·
   problem · solution · before & after · product info). One card after the segment (skipped if the request named them). Scenes per scenario come
   from the length (30s 3 · 60s 4 · longer 5).
4. **TARGET MARKET (`gl`)** · 5. **REPORT LANGUAGE (`lang`)**

## Output

One ad storyboard page (fixed · code-built · do not hand-edit HTML/CSS), published as an artifact.

| Area | Content |
|---|---|
| Header | Product name · page title · Excel download (storyboard · keywords · every segment) · target segment dropdown |
| Tabs · scenarios | Intent group tabs (added one group per round) · the chosen scenario per tab, each with its own strategy (more from ⑤ · 시나리오 1 · 2 buttons · story type · length · scenes tags) |
| Visual guide | Shared by the whole video · situation · character · setting (color · light · style go into the prompts · the strategy was picked in chat) · the reference images (key visual · character sheet · background) once made · their 3 prompts open 「프롬프트 보기」 |
| Scenes | Per scene · time · role (Hook · Body · CTA) · shot · action · caption · voiceover · composition · lighting · props · 「프롬프트 보기」 (English scene image prompt · 4:3) |
| Intent group | Every keyword of the tab's intent group (avg. monthly searches · 3-month change · 12-month trend · CPC · competition · intent · sortable · as in search-ad) · intent group panel (name · search pattern · key selling point · keywords) |

## MCP call protocol

### Discover SKILL_DIR (at the top of every Bash command)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name lm-ad-storyboard 2>/dev/null | grep -v '\.trash' | head -1)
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
- **exit 2 = miss** → call the tool as shown in the call example (`references/segment.md` · `references/ad-storyboard.md`), then ②.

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
  cannot continue without cluster_finder and keyword_info. Stop and pass on the reason exactly as given; ask the user to check
  the connector, the seed, the market and the plan. Do not invent data.
- `Insufficient Lima` · `Account Locked` — stop and pass on the reason exactly as given.
- Never store a failed call in the cache.

### Credits

Cost is counted by **calls**, not keywords. keyword_info takes up to 1,000 keywords per call — do not split more than needed.
Only state values confirmed by the envelope's `cost_detail.total_cost`, and never state the remaining balance.

## Don'ts

- Do not invent product facts — numbers, certifications, prices, discounts, awards or rankings that are not on the page or in the user's input.
- Do not use claims the brand guide forbids, unsupported superlatives, or competitor brand names.
- Do not describe a real person or celebrity. People are fictional.
- Do not edit numbers in data.json, and do not hand-write the scene prompts, times or roles — code assembles them.
