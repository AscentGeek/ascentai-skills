---
name: lm-ad-banner
description: Plans banner ads from search data (ListeningMind MCP · cluster_finder · intent_finder · keyword_info). From a product URL or a product name · brand · category (plus a product photo and optional reference images) it finds 4–10 target segments (people, by entry motive), lets the user pick one, then splits its keywords into 1–3 appeals and, one intent group at a time, shows two options — copy (main · sub · CTA) with its visual points — to pick from, then designs the banner for the picked one with a ready-to-paste English image prompt per ratio. Images are made in an external tool. Output is one ad banner generation page (appeal tabs · versions · mock-up · copy · prompts · Excel) published as an artifact. Use it when the user asks for "banner ad", "ad banner", "Instagram ad image", "banner copy and image prompt for {product}", or in Korean — "배너 광고", "광고 배너 만들어줘", "배너 카피", "배너 이미지 프롬프트", "인스타 광고 이미지", "{제품} 배너" — or in Japanese — 「バナー広告」「広告バナー作成」「バナーコピー」「画像生成プロンプト」「{商品}のバナー」.
allowed-tools: Bash, Read, Write, WebFetch, cluster_finder, intent_finder, keyword_info
metadata:
  author: AscentKorea
  category: output
  tags: report, banner-ads, social-ads, copywriting, image-prompt
---

# lm-ad-banner — Banner Ads (배너 광고)

Turns search data into a ad-banner kit for **one target segment**: strategy, one banner direction per appeal (more versions on request), copy per size and English
image-generation prompts that already contain the copy. **The skill's code never generates images** — the user pastes the prompts into an image tool, or, only when this
conversation has an image tool and the user picks it at ⑤, you make three images (same copy and visual points · conservative · balanced · creative) and the page shows them.

## Prerequisites

- **The ListeningMind MCP connector must be connected.** Data comes only from `cluster_finder` · `intent_finder` · `keyword_info`.
  Never use another source and never invent numbers. Do not ask for an API key or look for one in environment variables or `.env`.
- python3 (standard library only).
- If an MCP tool call fails with "tool not found", the connector is not connected → ask the user to connect it and stop.
- Never call an image-generation API or service from code, and never generate an image the user did not ask for. Prompts are the output; three images (one version · one ratio) only from ⑤ 「이미지 만들어 보기」.

## Execution

When the user asks for banner ads, **you must Read `references/ad-banner.md` and `references/messages.md` first**, then run it from Step 0 in order.
Do not skip steps on your own. The user answers only at these steps; everything else runs without a question:

- ⏸ inputs (Step 0 · only what is missing) → ⏸ product check (1b · chat list, no card) → ⏸ one segment (6 · one card · skipped if already named) → ⏸ intent group (when 2+) → ⏸ copy + visual points (1 of 2 sets · or 추가 생성하기 → ⏸ type · tone → 1 more) → ⏸ banner setting (ratio · skipped if already named)
- After the page: ⏸ next step (⑤ · make more — any intent group, new tab or another draft / another segment / image / done)
- No MCP call before the product check is answered.
- **1 · Messages** — at every ⏸ stop, show the message in the format `references/messages.md` gives for it (same fixed
  sentences · labels · order; the sample values are examples — use this run's).
- **2 · End every ⏸ stop by showing its result as the message, with its numbered choice list.** Only when your tool list
  has **AskUserQuestion or ask_user_input**, show the card with the same options right after it — the card is the last thing.
  Otherwise the message is the last thing. Then wait for the user's answer.
- **3 · After every page** (new or republished) — the next-step stop, in the same turn; never end a turn on the page link.

- An image request (⑤ 「이미지 만들어 보기」 or 「이미지 만들어줘」 after the page) → `references/ad-banner.md` · **Make the images** — all five steps, ending with the page republished.

| File | When |
|---|---|
| `references/ad-banner.md` | Always, first · Step 0 · product photo · Steps 6–9 (craft guide · banner.json · render · image) |
| `references/messages.md` | Always, first, with the run document · the exact message to show the user at every ⏸ stop |
| `references/segment.md` | Steps 0–6 (inputs · working folder · product context → seeds → segments → Step 6 list · pick card · more keywords · intent groups) · shared module |

## Two runtime inputs: TARGET MARKET and REPORT LANGUAGE

1. **TARGET MARKET (`gl`)** — `kr`, `jp` or `us`. It goes to every MCP call and decides **the language of the banner copy**.
2. **REPORT LANGUAGE (`lang`)** — `kr`, `jp` or `us`: page UI, segment names, strategy and design notes.

Market and report language are independent. If the request does not make both explicit, **ask once, in a single short
question** (`references/segment.md` Step 0 · ad-banner.md adds the photo lines). No MCP call before both are fixed.

**Chat language** — everything you say in chat is in **the language of the user's latest message**. Search terms and
numbers are never translated.

## Inputs (Step 0)

1. **Product** — a **URL**, **uploaded material**, or **product name · brand · category** (all three required) — the same
   routes and fact rules as every skill (`references/segment.md` Step 1).
2. **Product photo** — taken from the URL (`og:image`) or uploaded by the user. Without it the prompts describe the product
   in words only — tell the user the product's shape may come out different.
3. **Reference images** (optional · any number) — banners or photos whose mood or composition the user wants to follow.
4. **Aspect ratio** — one or more of `1.91:1` · 1200×628 (Kakao · Naver link / OG image), `1:1` · 1080×1080 (Instagram ·
   Facebook feed), `4:5` · 1080×1350 (Instagram vertical feed), `9:16` · 1080×1920 (Stories · Reels · TikTok). Each ratio is one fixed size. Asked after the copy is picked, in the banner setting (one pick · skipped if the request named it); later drafts pick theirs at ⑤. Google responsive display
   images are not offered: Google does not allow text or logos on those images.
5. **TARGET MARKET (`gl`)** · 6. **REPORT LANGUAGE (`lang`)**

## Output

One ad banner generation page (fixed · code-built · do not hand-edit HTML/CSS), published as an artifact.
For the chosen segment — one page · every prompt also downloads as one Excel sheet.

| Area | Content |
|---|---|
| Header | Product name · page title · Excel download (prompts · keywords · every segment) · target segment dropdown (one page for every segment made · as in search-ad) |
| Tabs · versions | Intent group tabs (added one group per round) · the picked copy per tab, more from ⑤ (시안 1 · 2 buttons · copy type · tone tags on the preview) · ratio buttons per draft |
| Mock-up | Ratio buttons (this version's sizes) · layout guide / product photo (temp) · text placed at the direction's `layout.preset` |
| Copy · visual points | Selected copy (headline · sub · CTA · read-only) · the 3 visual points — to change copy, the user asks in chat and you edit banner.json and render again |
| Intent group | Every keyword of the tab's intent group, as in search-ad (avg. monthly searches · 3-month change · 12-month trend · CPC · competition · intent · sortable) · intent group panel (name · search pattern · key selling point · keywords) |
| Prompt dialog | 「프롬프트 보기」 · English prompt per version × ratio |

## MCP call protocol

### Discover SKILL_DIR (at the top of every Bash command)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name lm-ad-banner 2>/dev/null | grep -v '\.trash' | head -1)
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
- **exit 2 = miss** → call the tool as shown in the call example (`references/segment.md` · `references/ad-banner.md`), then ②.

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
- Do not use claims the brand guide forbids, unsupported superlatives ("best", "No.1", "perfect"), or competitor brand names.
- Do not describe a real person or celebrity in a prompt. People in prompts are fictional.
- Do not edit numbers in data.json, and do not hand-write the image prompt — code assembles it from the visual points.
