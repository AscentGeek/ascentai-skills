# segment — inputs and target segments (`product.json` → `data.json` · segment list)

> Shared module (`_modules/segment/`) · search-ad · ad-banner and other skills borrow it (`borrows: [segment]`) — a change here changes all of them.

Steps 0–6 of the run: the inputs and working folder, the product context, the seeds, the communities, the segments and their volumes, then (Step 6) the
segment list, the pick, more keywords for it and the intent group split. The skill's own document adds its extra input lines (if any) and goes on after Step 6. Every MCP call follows SKILL.md's **2 steps (cache lookup → fetch_dl)** and carries
`"response_format": "download_url"`, `"is_skills": true`, `"skill_desc"` and `user_query`. **Call MCP tools one at a time.**

## Execution procedure

### Step 0 — Inputs and working folder

1. Fix the **product input**, **target market `<gl>`** and **report language `<lang>`** (`kr` · `jp` · `us` each ·
   independent). If anything is missing, ask **once** with the input message below (drop what is already given). If
   everything is there, do not ask — start.
2. Create the working folder (`<skill>` = the skill folder name, e.g. `search-ad` · `ad-banner`).

```bash
SKILL_DIR=...   # the discovery command in SKILL.md
R="$SKILL_DIR/_shared/render"; CACHE="$SKILL_DIR/scripts/mcp_cache.py"
WORKDIR="$PWD/tmp/reports/listeningmind-<skill>-<PRODUCT>-$(date +%Y%m%d%H%M%S)"; mkdir -p "$WORKDIR"
```

**Input message · 1. 기본 정보** — ask once, in the chat language, dropping what is already given:

```
광고를 만들 제품을 알려 주세요.
주신 정보를 바탕으로 타겟 세그먼트를 찾고 카피를 써요. 정보가 구체적일수록 카피가 제품에 더 잘 맞고 다양해져요.

아래 중 편한 방법으로 알려 주세요.
1. **제품 페이지 주소 (추천)**: 상세페이지를 바탕으로 정리해요.
2. **상세페이지나 제품 소개 자료 업로드**: 올려 주신 자료를 바탕으로 정리해요.
3. **제품명 · 브랜드 · 카테고리**: 몇 가지 질문으로 제품 정보를 함께 채워요.

<the skill's extra lines, if its document has any>

이것도 함께 알려 주세요.
- **광고할 시장**: 한국 / 일본 / 미국
- **리포트 언어**: 한국어 / 일본어 / 영어
```

- **URL or material** → read the product name · brand · category from it; ask for any you could not find.
- **No URL or material** → product name · brand · category are required; **do not go on until all three are given** —
  never offer to proceed without a product. If any is missing, ask for it again. If the product is still not set after
  asking again, suggest one real product of that category as the example.
- The skill's document may add **extra lines** (what only that skill needs, e.g. ad-banner's product photo · references) —
  they go where the message marks them. Nothing else in this step differs between skills.
- In Japanese or English chat, translate with the same structure.

### Step 1 — Product context → `product.json`

Write `$WORKDIR/product.json` by the rules below.

- **URL** — fetch the page with the host's web fetch tool (if refused, the browser). If it cannot be read (blocked · login ·
  empty), say so in one line and ask for uploaded material or the name · brand · category instead.
- **Uploaded material** — read it like a page.
- **Name only** — **Gathering the facts** below (2. 제품 맥락: ask the user, then official pages → product.json),
  then 1a · 1b like every route — 1b is the only confirmation.

#### Gathering the facts

The copy may only say what the product facts say, so the facts must come from the page, the user's material, or the
user's confirmation — never from a guess. An estimated `feature` is never used.

Three steps: **1. 기본 정보** (the skill's Step 0 message) **→ 2. 제품 맥락 → 3. 확인받기.**

**2. 제품 맥락** — key features · marketing context · brand context / don'ts.
- **URL or material** → read it (**product.json rules** · Fields).
- **No URL or material** → first ask (SendUserMessage, free-text answer), then wait:
  ```
  알고 계신 내용이 있으면 적어 주세요.
  - 핵심 특징: 성분 · 사양 · 수치 등
  - 마케팅 맥락: 타겟 고객 · 내세우는 포인트
  - 브랜드 맥락 / 금지사항: 말투 · 쓰면 안 되는 표현

  제품 페이지 주소나 상세페이지 · 제품 소개 자료가 있으면 더 정확해요.
  ```
  A URL or material in the answer → read it. What the user writes is used as given (source `사용자 입력`). Then search the web for the product name and **open the pages themselves** with web fetch — search
  snippets alone are not enough (they miss shades, puffs, test figures) — to fill what is still empty. Sources, in this
  order — go down only when the one above is missing or thin: 1) the brand's official site · 2) the brand's official
  store or brand hall (e.g. 스마트스토어 공식몰, 쿠팡 브랜드관) · 3) large retailers' product detail pages (e.g. 올리브영,
  쿠팡) and the brand's press releases — mostly brand-supplied. Do not use blogs, reviews, communities, Q&A or
  price-comparison sites. Collect concrete, checkable facts only: specs, figures with their source, ingredients, colors /
  options, compatibility. No price, discount, ranking or award unless a source above states it.
- Write `product.json` (**product.json rules** · Fields): `feature` = the facts found or given, grouped and with their
  source; `marketing` and the 브랜드 맥락 part of `brand_guideline` = at least 200 chars each — the user's words and the
  page first, inferred from name · brand · category when thin (`estimated: ["marketing"]` when you inferred the
  marketing); the 금지사항 part = only what the page / material states or the user says, never inferred.
- **Still no product facts after reading the URL / material or searching the official sources above** → tell the user
  (in the product summary, before the card):
  `제품 특징 없이 진행하면 타겟 세그먼트와 카피가 카테고리 전반에 맞춰지고, 이 제품만의 강점은 카피에 담기지 않아요.`

**3. 확인받기.** Send the Step 1b summary (every fact at once, each with its source) and one card with one question —
`위 제품 정보로 진행할까요?` 이대로 진행 (추천) · 고칠 곳이 있어요. A correction → update product.json, then continue.

#### product.json rules

The product context is what the copy is allowed to say — every fact in the ads must
trace back to it.

##### Shape

```json
{
  "name": "록시땅 시어 버터 핸드 크림 듀오",
  "brand": "록시땅",
  "category": "핸드크림",
  "url": "https://...",
  "feature": "...",
  "marketing": "...",
  "brand_guideline": "...",
  "estimated": []
}
```

Write the text fields in the **market language** (`<gl>` · brand and model names may stay in their original script) —
they feed the ad copy. `url` is the official product page you read (also for the name-only route); `""` if there is none.

`estimated` is `["marketing"]` when you wrote the marketing angle yourself, otherwise `[]`. `feature` is never estimated.

##### Fields

- **name** — the concrete product or model name (up to 40 chars, brand may be included). Look at schema `name` → `h1` →
  `h2` → `og:title`, and skip a value that is a site name (Store · Shop · Mall), a brand alone, a domain, a category or a slogan,
  or contains navigation words (search · list · catalog). If unsure, leave it empty and ask the user.
- **brand** — `product:brand` meta → the domain (`store.sony.co.kr` → Sony) → the brand inside the name → the page content.
- **category** — the product kind in one or two words (`라면`, `핸드크림`, `노트북`). **It is the type-B seed** (Step 2), so use
  the plain word people search, not a marketing term.
- **feature** — write it once any of name · brand · category is known. List the ingredients · specs · features that the
  page, the material or the user's input states, comma-separated, each with its source. Keep numbers exactly as the page
  states them, with their model (e.g. `Ultra 210W · Plus 170W`, `엉킴률 0% (SGS)`).
- **marketing** — once any of name · brand · category is known, **at least 200 chars, always**. First take the slogan ·
  target customer · sales strategy the page shows; if that is thin, infer from name · brand · category, concretely: the
  marketing points, key message, target customer traits and purchase drivers that fit this product.
- **brand_guideline** (브랜드 맥락 / 금지사항) — two parts:
  - **브랜드 맥락** — once any of name · brand · category is known, **at least 200 chars, always**. First take the tone
    and manner the page shows; if that is thin, infer from brand · category, concretely: the communication tone
    (formal / casual, emotional / functional …) and recommended expressions.
  - **금지사항** — only the banned expressions the page or material states and the user's don'ts. Never infer them;
    leave this part empty when there are none. The default copy rules (no superlatives, prices, other brands …) live in
    the skill's copy rules and always apply — do not repeat them here.
- If no concrete product facts are found, say so with the line in **Gathering the facts** (2. 제품 맥락) — never fill a value by guessing or from another product.

Strip decorations from name · brand · category: symbols (•★☆※▶◆■●♥✓), emoji, promo tags (`[추천]`, `(인기)`, `★NEW★`, `(+에코백)`).

#### 1a · The skill's own step (only when its document has a Step 1a)

Right after product.json, before the summary: run the skill's **Step 1a** now (e.g. ad-banner · ad-storyboard: the product
photo). Every tool call of Step 1 ends here — 1b only writes the summary and its choice list (no card at 1b).

#### 1b · Confirm the product summary (every route · stop here)

The MCP calls that cost credits start right after this, and the seeds and the copy come from these facts.

**No card at this stop — the chat only.** Step 1a is done first (a summary written before a tool call is folded away on
some hosts). Then, as the last thing in your reply, **one message**, in this order: the skill's step line (if its document
has one) → the summary below → the skill's Step 1a line (if any, e.g. 📷 제품 사진) → the choice list (the skill's
`messages.md`, if it has one, shows it assembled). Then stop and wait for the answer in the chat (a number or words) — no tool call or message after it. One question on every route — never add others;
market and report language were settled in Step 0. (With SendUserMessage, send this one message with it.)

```
**타겟 세그먼트를 만들기 전에, 이 정보로 진행할게요.**

- **제품명**: <name>
- **브랜드**: <brand>
- **카테고리**: <category>
- **핵심 특징**: <feature — the confirmed facts exactly as product.json holds them, "·"-separated>
- **마케팅 맥락**: <marketing>  ← no source tag and no "(추정)" mark
- **브랜드 맥락 / 금지사항**: <brand_guideline, shortened to one line>

카피에는 핵심 특징에 있는 내용만 써요.

**위 제품 정보로 진행할까요?**
1. 이대로 진행 (추천)
2. 고칠 곳이 있어요
```

These six items, in this order and with these names, every time (jp 製品名 · ブランド · カテゴリ · 主な特徴 ·
マーケティング文脈 · ブランド文脈/禁止事項; en Product · Brand · Category · Key features · Marketing context · Brand
context / don'ts). Market and report language are not repeated here.

핵심 특징 may be grouped in short lines (용량 · 성능 · 구조 · 소재 …) instead of one long line.
Answer 1 · 이대로 · 네 → continue. A correction → update product.json, then continue. Ask once.

### Step 2 — Seeds → cluster_finder (keywords searched together)

#### 2a · Pick 5 seeds → `seeds.json`

Read product.json (name · brand · category · feature · marketing) and write **5 seed keywords** that people in the market
actually type into a search box — 1 of type A, 1 of type B, 3 of type C. Pick them directly; do not list extra candidates.

- **A · brand / product (1)** — brand + category (`다이슨 청소기`, `록시땅 핸드크림`), or a well-known model or line name
  only if it is widely known (`갤럭시 S25`).
- **B · category (1)** — the category itself, no brand (`핸드크림`, `무선청소기`).
- **C · target · ingredient · situation (3)** — no brand. Turn what feature · marketing actually say into general search
  words: a target person (`남자 핸드크림`), an ingredient or function (`시어버터 핸드크림`, `시카 크림`), a situation or
  problem (`손 갈라짐 크림`, `반려동물 청소기`). Make the three **different axes** (not three close variants of one idea).
  If feature · marketing are empty, take them from the product name and the category.

Rules (all seeds):

- cluster_finder returns communities only for words with search volume — **no ultra-long-tail combos** of model number ·
  ingredient · size (`닥터지 레드블레미쉬 클리어 수딩 크림 70ml` returns nothing).
- A brand's coined product name is broken into general words (`레드블레미쉬 클리어 수딩` → `시카`, `진정`).
- Never copy marketing slogans as seeds — use the plain words people search.
- Market language (`<gl>`); foreign brands in their local search form (Sony → 소니). No duplicates. brand_guideline is not used.

For each **C** seed, record where it came from: `from` = the product.json field (`feature` · `marketing` · `name`) and
`quote` = a few of that field's own words, in the report language — so you can say why a seed was chosen if asked.
A · B need no source.

```json
{"seeds": [
  {"type": "A", "keyword": "록시땅 핸드크림"},
  {"type": "B", "keyword": "핸드크림"},
  {"type": "C", "keyword": "시어버터 핸드크림", "from": "name", "quote": "시어 버터"},
  {"type": "C", "keyword": "남자 핸드크림", "from": "marketing", "quote": "남성 고객"},
  {"type": "C", "keyword": "손 갈라짐 크림", "from": "feature", "quote": "건조한 손 보습"}
]}
```

#### 2b · cluster_finder × 5

Call cluster_finder once per seed, **in the order of seeds.json** — seed 1 → `lm_cluster_seed_1.json`, seed 2 →
`lm_cluster_seed_2.json` … (the file number is the seed's position).

| File | Parameters (`--params`) |
|---|---|
| `lm_cluster_seed_<n>.json` | `{"keyword":"<SEED n>","gl":"<gl>","data_type":"all","hop":2,"limit":500,"orientation":"UNDIRECTED","time_point":"curr"}` |

Each call also carries `"response_format": "download_url"`, `"is_skills": true`, `"skill_desc"` and `"user_query"`
(SKILL.md) — not in `--params`. Run fetch_dl without `--items`. `limit` is 500 per seed, as in the original target-segment pipeline — five seeds of 500
give many smaller communities instead of a few large ones.

If Step 3 warns that a seed has no communities, replace that seed **once** with another of the same type, update seeds.json,
call cluster_finder again for that file number, and tell the user which seed was replaced. If it is empty again, drop it
(remove its file and its entry) and continue with the rest.

### Step 3 — Communities for reading (keywords only)

```bash
python3 "$R/seg_build.py" communities --seeds "$WORKDIR/seeds.json" --cluster "$WORKDIR"/lm_cluster_seed_*.json \
  --out "$WORKDIR/communities.md"
```

Communities are listed per seed. Community ids are `<seed number>-<community number>` (e.g. `2-4`) — use these ids in
segments.json. The same keyword may appear in communities of different seeds.

Read **all** of `communities.md` (every community, every keyword) before writing segments. There are no volumes yet —
segments are made from the keywords; volumes are fetched only for the keywords you assign (Step 5).

### Step 4 — Segments → `segments.json` → check

Write `$WORKDIR/segments.json` in the **report language `<lang>`**
(keywords stay exactly as written in communities.md), by the **Segment rules** below.

```bash
python3 "$R/seg_build.py" plan --product "$WORKDIR/product.json" --segments "$WORKDIR/segments.json" \
  --cluster "$WORKDIR"/lm_cluster_seed_*.json --gl <gl> --out-dir "$WORKDIR"
```

- exit 3 = check failed (segment count outside 4–10 · keyword not in a community · keyword in 2+ segments · empty field)
  → fix only what it lists in segments.json and run again. No MCP call is needed for this.
- On success it writes `kw_params_1.json`, `kw_params_2.json` … with **only the keywords assigned to segments**.

#### Segment rules

Input is `communities.md`: groups of keywords that are **searched together**
(behavioural similarity, not meaning). Keywords in one community appear in the same search context — the same problem,
situation, purchase goal or use. So a community is evidence of **a real group of people who share an entry motive**.

A segment is not "a meaningful group in the data" — it is **a type of person you can pick as an ad target right away.**

##### Concepts

- **CEP** (Category Entry Point): the **situation or trigger** in which a consumer first thinks of the category.
- **What defines a target segment** = "**why does this person come to the category**" — split people by entry motive ·
  situation · problem · desire.

##### Input

- **Product name · category · brand** — from product.json (`name` · `category` · `brand`).
- **communities.md** — the communities of every seed (ids such as `2-4`).

##### Rule zero — no imagination

Do not guess a job, age, gender, feeling or lifestyle that the keywords do not show. Interpret only **what they search** and
**what that search means**.

##### From communities to segments

- **The criterion is "why does this person come to the category"** — entry motive · situation · problem · desire.
- **Default: one community = one segment.** Merge communities only when their keywords are clearly the same kind.
- **Split**: if one large community mixes clearly different entry motives, split them into separate segments.
- **Diversity first**: an entry motive that needs a different marketing message gets its own segment even if its volume is small.
- **Drop noise**: a community whose keywords do not hold together in one context.
- **Drop category exits**: a community made only of keywords for a different product family than the category.
  Accessories · peripherals · substitutes of the same family stay.
- **4–10 segments in total.** Do not force merges that kill diversity, and do not split similar groups artificially.
- **One keyword, one segment.** When a keyword could fit two, put it where it fits best. Code rejects a keyword in 2+ segments.
- Keywords you leave out of every segment (noise · exits) are simply not used.

##### Each segment

- **name** — `[a concrete type of person] + [the life situation or trigger they are in]`: a snapshot of the situation this person is in now.
  - **Never** end with a search-action verb: searching · checking · finding · looking into · wanting · comparing · reviewing ·
    trying to understand · deciding (kr: 탐색하는 · 확인하는 · 찾는 · 알아보는 · 원하는 · 얻으려는 · 비교하는 · 검토하는 · 파악하려는 · 이해하려는 · 구하는 · 결정하려는).
  - **Never** use "user", "consumer" or "customer" alone as the person type.
  - No coined words or jargon — plain words anyone understands at once.
  - No leap to person attributes (a specific job, age …) the keywords do not support. Characterise **within what the
    searches show**.
  - Each segment's person and situation must clearly differ from the others; merge or re-split similar ones.
  - Good: "노부모 요양원 입소를 갑자기 결정해야 하는 간병 초보 40대 장남" · "배우자 장기 입원으로 간병 비용을 처음 직접 부담하게 된 60대 은퇴자" ·
    "건강 이상 신호를 받고 자신의 노후를 처음 진지하게 고민하는 50대" · "겨울마다 손 갈라짐이 반복되는 야외 근무 직장인"
  - Bad: "간병비 정보를 탐색하는 사용자" (search verb + no person) · "보장 범위를 확인하려는 환자 가족" (search verb) ·
    "보험료 비교를 원하는 60대" (search verb)
- **short** — the intent group name: the segment's person in 2–4 words in the report language (e.g. `수부지·복합성 피부`,
  `순한 성분 선호형`, `빨대로 한 손에`) — one phrase, no `·`. Every skill's page names the intent group with it (Step 6 results).
- **description** — the segment's main search intent, explained from its assigned keyword data, and the decisive trait that
  sets it apart from the other segments.
- **fit** — one sentence on which core value or feature of the product this segment's search intent and behaviour match,
  making it an attractive target. **Within 50 characters, required for every segment.**
  - **No plain description of the segment.** It must not end in "…한 상태", "…한 상황" or "…한 사람". The match between the
    segment's intent and the product's value must show.
  - Good: "모니터 교체 시점이라 스마트 모니터 수요로 직결됩니다." · "주변 소리 청취 인텐트가 골전도 방식과 정확히 일치합니다." ·
    "통증 완화 절박감이 즉각 전환으로 이어집니다."
  - Bad: "~한 상태." / "~한 상황." (plain description) · "광고 효율이 높다." (unrelated to the product) ·
    "후기 키워드가 많다." (describes the data)
- **communities** — the community ids it came from, as written in communities.md (e.g. `2-4`).
- **keywords** — the keywords **related to this segment's motive**, chosen from its community(ies) after the motive is set
  from what the community shows (not the other way round). Keywords that do not belong — another product family, noise —
  are left out. Copy them **character for character** from communities.md.
- **brand** — the keywords in `keywords` that contain another brand's name or product name (`정샘물 쿠션 지성`). Retailers
  and channels (`올리브영`, `쿠팡`) are not brands. Empty list if none. Code keeps them in the segment (전체 tab, labeled 타 브랜드) but never auto-selects them.

##### Self-check before writing the file

1. Does any name end in a search-action verb?
2. Do the segments' person types and situations differ from each other?
3. Can you picture each person's situation from the name alone?
4. Did any attribute jump beyond what the keywords show?
5. Is every keyword in one segment only?

##### Shape

Names, short names, descriptions and fit are in the **report language** (`<lang>`); keywords stay as they are.

```json
{
  "segments": [
    {
      "name": "...",
      "short": "...",
      "description": "...",
      "fit": "...",
      "communities": ["2-4"],
      "keywords": ["키워드1", "키워드2"],
      "brand": []
    }
  ]
}
```

Do not number or sort the segments — code ranks them by volume.

### Step 5 — keyword_info (assigned keywords only) → build

For each `kw_params_<n>.json` the plan printed, call keyword_info **one at a time, in order**. The content of each file is the
`<PARAMS>` as is. Name the saved files `lm_keyword_info_1.json`, `lm_keyword_info_2.json` ….

```bash
P=$(cat "$WORKDIR/kw_params_1.json")
python3 "$CACHE" lookup keyword_info --params "$P" --out "$WORKDIR/lm_keyword_info_1.json"
# exit 2 → keyword_info(<P> + response_format download_url + is_skills true + skill_desc + user_query)
#        → fetch_dl.py --tool keyword_info --params "$P"
```

Then build:

```bash
python3 "$R/seg_build.py" build --product "$WORKDIR/product.json" --segments "$WORKDIR/segments.json" \
  --cluster "$WORKDIR"/lm_cluster_seed_*.json --kw "$WORKDIR"/lm_keyword_info_*.json \
  --seeds "$WORKDIR/seeds.json" --gl <gl> --lang <lang> --out-dir "$WORKDIR"
```

It writes `data.json` (segments ranked by Google volume · each with its keywords). The skill's own document may add to
it afterwards (e.g. search-ad picks the intent group keywords). Do not change segments.json after this.

### Step 6 — Segment list → pick → more keywords → intent groups

One flow in four parts: show the list, the user picks one, add more keywords for it, decide whether it splits into intent
groups. Only part 2 asks the user.

#### 6-1 · List

Read the printed table and go on. **Do not merge, drop or rewrite segments here** — segments are settled once in Step 4 and
the run goes straight through (no second plan, no second keyword_info). A small segment stays as it is; its volume is shown
in the list, and the user decides whether to use it.

Then print the segment list for the user:

```bash
python3 "$R/seg_build.py" table --data "$WORKDIR/data.json"
```

A skill with step lines adds its own `--step` · `--title` · `--line` (its document gives the values) — the output is then
the whole message: the step heading, title and line, then one block per segment.

#### 6-2 · Pick one segment (stop here)

The skill makes its output **one segment at a time**.

**Send the printed text as your message, exactly as printed** (SendUserMessage, or as your reply text when the host shows
it — text written between tool calls is not shown to the user). Do not reword it, rename a label, drop a line, or add an
intro or a recommendation — (추천) goes in the card only. Then **one card,
one question** (clickable · AskUserQuestion / ask_user_input · plain text with the same options if there is none):

| Question | Options |
|---|---|
| 어떤 세그먼트로 진행할까요? (**one pick**) | 3–4 recommended segments, best first with (추천) · `<n>. <full name exactly as in data.json>` · `월 <volume>` as description · the question adds `다른 세그먼트는 번호로 적어 주세요.` |

- **One question only** — never split it into several (the user could then answer more than one).
- No card when the user already named a segment. If the user names several at once, take the first now and the others later.
- From the second round on, offer only the segments not used yet (say so in the question).
- Do not merge, drop or rewrite segments. In Japanese or English chat, translate with the same structure.

Then 6-3.

#### 6-3 · More keywords for the picked segment (no question)

Right after the pick, always run 더 찾아보기 — do not ask.

더 찾아보기:

1. Pick 2–4 **short** seeds (rules below) from the segment's keywords in data.json — e.g. `지성 쿠션` ·
   `수부지 쿠션`, or `지속력 쿠션` · `밀착력 쿠션`. Two words each; no `추천` / `더쿠` endings.
2. intent_finder **once** with all seeds (it takes a list), the cache protocol as usual:

| File | Parameters (`--params`) |
|---|---|
| `expand_<id>_intent.json` | `{"keywords":["<seed>", …],"gl":"<gl>","limit":300,"volume_threshold":10}` |

```bash
python3 "$R/seg_build.py" expand-plan --data "$WORKDIR/data.json" --seg <id> \
  --intent "$WORKDIR/expand_<id>_intent.json" --out "$WORKDIR/expand_<id>_kw_params.json"
```

   exit 4 = no new keyword → go on to 6-4.
   exit 5 = it printed the candidates and wrote `expand_<id>_cand.json`. Review them **as when making segments**: keep only
   keywords that fit this segment's person and the product (drop opposite finishes or other product families, e.g.
   `지성 글로우 쿠션` · `지성 선쿠션` for a matte cushion), and mark the kept ones that contain another brand's name. Write
   `$WORKDIR/expand_<id>_review.json` — `{"keep": [...], "brand": [...]}`, keywords copied exactly — and run again with
   `--review "$WORKDIR/expand_<id>_review.json"`. Then it writes the keyword_info params (exit 4 if nothing was kept).
3. keyword_info **once** with `expand_<id>_kw_params.json` as `<PARAMS>` → `expand_<id>_kw.json` (cache protocol as in Step 5).
4. Add them:

```bash
python3 "$R/seg_build.py" expand --data "$WORKDIR/data.json" --seg <id> --kw "$WORKDIR/expand_<id>_kw.json" \
  --review "$WORKDIR/expand_<id>_review.json" --seeds "<seed>" …
```

   It adds only the kept keywords (brand ones marked) to the segment and rewrites data.json (volume · keyword count ·
   top keywords). Then 6-4.

##### More keywords rules

- **More keywords (더 찾아보기)** — the first seeds map the whole market, so a picked segment can miss its own variants
  (e.g. `수부지 쿠션` under an oily-skin segment). Seeds: 2–4 **short** phrases (segment word + product family, e.g.
  `지성 쿠션` · `수부지 쿠션`); add another wording the segment's keywords use (`지속력` · `밀착력`). intent_finder only
  returns keywords that contain a seed, so long seeds return almost nothing. Code lists the keywords not in any segment;
  **you keep only those that fit this segment and the product** (same judgement as when making segments — e.g. drop
  `지성 글로우 쿠션` for a matte cushion) and mark the ones with another brand's name. Code adds the kept ones.

#### 6-4 · Intent groups (no question)

Look at the picked segment's keywords (data.json). **Split only when it means something**: 2–3 bundles that differ in a word
people type (e.g. 수부지 / 지성 / 겨울 · 빨대 / 대용량 / 보냉) **and** the product facts give each bundle a different copy
angle. Otherwise skip — one intent group. Do not ask the user — decide and tell them.

1. Write `$WORKDIR/split_<id>.json` — `{"groups":[{"name":"<bundle name · it becomes the intent group name, e.g. 수부지 쿠션>","words":["<word>", …],"desc":"<검색 특징 of this bundle · the description rule below>"}, …]}`.
   A keyword goes to the **first** bundle whose word it contains, so list the narrower bundle first (e.g. 겨울 before
   수부지 · 지성). Keywords with no word go to the largest bundle.
   `desc` follows the same rule as the segment **description** (Step 4), applied to the bundle: the bundle's main search
   intent, explained from its keywords, and the decisive trait that sets it apart from the other bundles.
2. ```bash
   python3 "$R/seg_build.py" split --data "$WORKDIR/data.json" --seg <id> --split "$WORKDIR/split_<id>.json"
   ```
   exit 6 = a bundle has fewer than 3 keywords of monthly volume 10 or more that are not another brand → keep one intent
   group, say nothing about splitting.
3. exit 0 → run the same command with `--apply` (it writes `segments[].groups` and each keyword's group to data.json), then
   tell the user in one line per intent group as printed (name · keywords · monthly volume).

Then the skill's own document goes on (search-ad picks keywords per intent group · ad-banner writes brief.md with a tab per group).

## Step 6 results · and the shared 핵심 소구점 rule

Every skill that borrows this module uses these the same way — its own document points here instead of restating them,
and code checks them with the same functions (`seg_common.py`).

### Step 6 results (in data.json)

| What | Rule |
|---|---|
| **Keywords** | Only the picked segment's keywords (with those 6-3 added) — and, when 6-4 split it, only that intent group's. Never another segment's keywords, as copy material or as evidence. |
| **Intent group name** | Code makes it: the segment's `short` (Step 4), or the bundle `name` alone when 6-4 split it. Do not write it again. |

### 핵심 소구점 (`point`) · written by each skill

One line per copy version, in the report language, at most 60 characters: what this version leads with and the worry it
answers (e.g. 번들거림과 속당김을 함께 잡는 매트 쿠션 · 수부지 고민에 답). Required. Shown in 인텐트 그룹 세팅.

