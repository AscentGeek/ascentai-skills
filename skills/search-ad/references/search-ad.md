# search-ad — Search Ad run order

## Check the prerequisites

The MCP tools used are `cluster_finder` · `keyword_info`, and `intent_finder` for 더 찾아보기 (Step 6) only. Do not call path_finder or trend_finder.
Every MCP call follows SKILL.md's **2 steps (cache lookup → fetch_dl)** and carries `"response_format": "download_url"`, `"is_skills": true`,
`"skill_desc": <the object in SKILL.md ### skill_desc>` and `user_query` (the user's words verbatim).
**Call MCP tools one at a time.** **User flow** below decides when the user is asked; the Steps decide how each step runs.
Steps 0–6 (inputs → segment list → intent groups) are in `references/segment.md`.

### User flow

This table decides **when the user is asked**. The Steps below decide **how each step runs** (commands, files).
Where they differ, this table wins. The user answers only at the ⏸ steps; everything else runs without a question.

| Step | You | User | Run |
|---|---|---|---|
| 1. Input | If anything is missing, ask **once** with the Step 0 input message — the URL first, since it fills the product context. | One message: URL (or uploaded material, or name · brand · category) + market + report language | Step 0 |
| 2. Product check ⏸ | **URL or upload:** read it (web fetch; if refused, the browser) → write product.json. **Name only:** ask for the product context (segment.md · Gathering the facts) → search → open the official product page → product.json. **Every route:** the product summary and its choice list in one message (segment.md 1b · chat only, no card) — then ask once; the paid MCP calls start right after. | 이대로 진행 / 고칠 곳이 있어요 — 1 question | Step 1 · 1b |
| 3. Market map | Seeds → cluster_finder → segments → keyword_info → build → intent group keywords (`pick`). No question in between. | Waits | segment.md Steps 2–6 · 6a |
| 4. Segment ⏸ | **Send the full segment list with SendUserMessage first** (text between tool calls is not shown to the user): the blocks `seg_build.py table` prints — name · volume, then 대표 키워드 · 검색 특징 · 타겟 적합 이유. Then the segment card. | Picks **one** segment | Step 6 |
| 4b. More keywords | Right after the pick, **always, without asking**: `segment.md` Step 6 · 6-3 (2–4 short seeds → intent_finder (1 call) → `expand-plan` → keyword_info (1 call) → `expand`). | Waits | Step 6 |
| 4c. Split | After 더 찾아보기, **without asking**: `segment.md` Step 6 · 6-4 (2–3 clearly different bundles with their own copy angles → `seg_build.py split`; exit 6 = keep one intent group) → `sa_build.py pick` (per intent group). Then tell the user with SendUserMessage: the intent groups made (name · 참고 n개 · 월 volume · the copy angle each takes). | Waits | Step 6 |
| 5. Keyword check ⏸ | Only when `brief` warns that the segment has fewer than 2 selected keywords: say it is too small to run as an intent group, and one card — 다른 세그먼트 고르기 (추천) / 그대로 진행. Otherwise skip. | Picks one | Step 7a |
| 6. Type · tone ⏸ | One card with two questions (유형 · 톤). **Never skip it** — not even when you have a good guess. | Picks type and tone | Step 7a |
| 7. Intent group | Write `ad_<id>.json` → `render_report.py add` → `render` → publish (or republish) the page. Then **send a 3–5 line summary with SendUserMessage** (intent group · keywords · copy angle with 1–2 example headlines) — before the next-step card. | Waits | Step 7b |
| 8. Next ⏸ | Right after the page, **always** the next-step stop: 추가로 만들기 / 다른 세그먼트도 만들기 / 여기까지 할게요. Then the intent group pick (2+ groups only) and the type · tone card for another copy version, the segment card (segments without an intent group), or the wrap-up (Step 8). | Picks one | Step 7c · 7e · 8 |

One segment per round — never several at once. A product URL that arrives after step 2 replaces the context: rewrite
product.json and ask step 2 once more. No MCP call before step 2 is confirmed.

### Principle — numbers and checks are code; you write words

```
product.json (you) → user confirms → seeds.json (you: 5 seeds) → MCP cluster × 5 → seg_build.py communities
  → segments.json (you) → seg_build.py plan → MCP keyword_info (assigned keywords only)
  → seg_build.py build (code: Google volumes · ranking) → data.json → sa_build.py pick (intent group keywords) → facts.md
  → per round: user picks 1 segment → 더 찾아보기 (always: MCP intent_finder → expand-plan → keyword_info → expand)
  → (fewer than 2 keywords?) → type · tone → ad_<id>.json (you: copy lines only)
  → render_report.py add (code: checks · keyword rows) → render_report.py render → publish the page
```

Code decides: segment volume and order, top keywords, the intent group keywords and their 기준, search intent, character
counts, headline order. You decide: the product context, the 5 seeds, the 더 찾아보기 seeds, segments (names · descriptions · fit · keyword
assignment, short names), the 핵심 소구점 and the copy. **You never pick keywords and never type a number into a file.**

### Intent group rules

- **Copy versions are not intent groups** — a different type · tone is a copy version of the same intent group, with the
  same keywords. When a segment is split (4c), each intent group has its own keywords (no overlap) and its own copy.
- **No overlap** — a keyword sits in one segment only, so intent groups never share keywords. Keywords found by 더 찾아보기
  that are already in another segment are skipped.
- **More keywords (더 찾아보기)** — the first seeds map the whole market, so a picked segment can miss its own variants
  (e.g. `수부지 쿠션` under an oily-skin segment). Seeds: 2–4 **short** phrases (segment word + product family, e.g.
  `지성 쿠션` · `수부지 쿠션`); add another wording the segment's keywords use (`지속력` · `밀착력`). intent_finder only
  returns keywords that contain a seed, so long seeds return almost nothing. Code lists the keywords not in any segment;
  **you keep only those that fit this segment and the product** (same judgement as when making segments — e.g. drop
  `지성 글로우 쿠션` for a matte cushion) and mark the ones with another brand's name. Code adds the kept ones and picks again.
- **Competitor brand keywords** — keywords with another brand's name stay in the segment: shown in the 전체 tab (labeled
  타 브랜드) and the charts and counted in the CPC median and the segment volume, but **never auto-selected** — the
  advertiser decides whether to use them. Mark them in segments.json `brand` and in the 더 찾아보기 review.
- **Keywords — code picks them** (`sa_build.py pick`, Google monthly volume only, floor 10, competitor brand keywords excluded):
  four criteria judged separately; a keyword meeting several carries all of them (the page shows short badges 볼륨 · 효율 · 빈틈 · 시즌).
  볼륨 = the top 10 by volume (fewer if fewer pass the floor). 효율 = 상업 or 거래 intent · CPC ≤ the segment's CPC
  median (median of every segment keyword that has a CPC, brand ones and any volume included; no CPC = excluded). 빈틈 = 상업 or 거래 intent · 경쟁도 낮음 or 보통. 시즌 = 상업 or 거래 intent · the next 2 months were ≥ 1.3× that
  year's average, year after year (2+ years of data · usual volume ≥ 30) — it can bring in a keyword the others missed. No filler keywords: a segment with fewer
  than 2 selected is too small for an intent group.
- **Copy** — 10 headlines by role (키워드 대응 3 · 혜택 2 · 기능 2 · 브랜드 1 · CTA 2) + 4 descriptions, each with 분류 · 역할,
  in the type and tone the user picked (Step 7b · Copy rules). The page never shows the type · tone.
- **Adding copy** — new headlines fill the empty slots up to 15 and sit under their 분류 (code sorts them). When 15 are
  used, replace 혜택 / 기능 lines instead. Descriptions stay 4.
- **Page** — republish after every intent group or copy change. It opens on the **most recently added** intent group. Copy is
  added only in chat (the next-step card or "<인텐트 그룹>에 카피 추가해줘") — the page has no add-copy button. The page has the
  Excel download — there is no separate report step.

### Progress names (what the user sees)

If the host has a to-do or task-list tool, **create the list with these items before Step 0** and mark each one done as
you finish it. Use these names in the chat language — never tool, file or script names. Add one item per intent group as
the user picks segments (e.g. `인텐트 그룹 만들기 · 수부지·복합성 피부`), so the panel keeps moving after the first round.

| # | kr | jp | en | Steps |
|---|---|---|---|---|
| 1 | 제품 정보 확인 | 製品情報の確認 | Confirm product info | 0–1b |
| 2 | 검색 데이터 수집 | 検索データの収集 | Collect search data | 2–5 |
| 3 | 타겟 세그먼트 분석 | ターゲットセグメント分析 | Analyse target segments | 6 |
| 4 | 세그먼트 · 유형·톤 선택 | セグメント・類型・トーンの選択 | Choose segment · type · tone | 6–7a |
| 5 | 인텐트 그룹 만들기 · <short name> | インテントグループ作成 · <short name> | Build intent group · <short name> | 7b |

### Step lines and messages

Every stop after the inputs opens with a step heading `## STEP <n> / 3 · <step name>`, a bold title, one line under it and
`---` (chat language): 1 제품 확인 (1b) · 2 타겟 세그먼트 (6-2) · 3 카피 유형 · 톤 (7a). The other stops have no step line.
The message at every stop — wording in kr · jp · us — is in `references/messages.md`. The card question is the same title.

### Choices the user clicks

- Every choice is a clickable card when you have AskUserQuestion or ask_user_input; without one, ask in
  plain text with the same options. **Never** render choices with the Visualizer (`show_widget`) — it draws card by card
  and is too slow.
- Recommended option first, marked (추천 · 推奨 · Recommended). The chat message before a card stays short.

| Step | Question | Options |
|---|---|---|
| 1b | Proceed with this product info? (every route · **chat list, no card**) | 이대로 진행 (추천) · 고칠 곳이 있어요 |
| 6 · 7c | Which segment now? (**one question · one pick**) | 3–4 recommended segments without an intent group, full names, `월 <volume>` as description · others typed by number |
| 7a | Fewer than 2 selected keywords (only then) | 다른 세그먼트 고르기 (추천) · 그대로 진행 |
| 7a | Type and tone (two questions, one card) | the labels below, each with its description |
| 7c | Next step | 추가로 만들기 (추천) · 다른 세그먼트도 만들기 · 여기까지 할게요 |
| 7e | Which intent group? (2+ groups only) | the segment's intent groups · `카피 버전 n개 · 월 <volume>` |
| 7d | Add copy: type · tone (no direction question) | 지금과 같게 (추천) + the other 3 labels below, for each |

Card details:

- **Segment** — `segment.md` Step 6 · 6-2 (same card for every skill).
- **Type · tone** — 4 options each, every option with its description. Use exactly the labels below — never invent other names.
- **Next step** — `다음으로 뭘 할까요? (<세그먼트 short>)` · each option with its description (`messages.md` · 5). When every
  segment has an intent group, drop 다른 세그먼트도 만들기 and say so. 여기까지 할게요 → the wrap-up in Step 8.
- **Add copy** — from the next-step card, or the user writes "<인텐트 그룹>에 카피 추가해줘". **Do not ask a direction**: fill
  from the top of `brief`'s candidates (searches no headline answers yet · price/discount searches excluded). If the user
  names a direction ("수부지 방향으로"), use it. Card: `카피를 추가할게요. 유형과 톤은 어떻게 할까요? (<인텐트 그룹> · 헤드라인 n/15)`
  — 지금과 같게 (추천) (description = the current type / tone) + the other 3. After adding, one line:
  `헤드라인 n줄 추가 · n/15 · '<keyword>' 검색에 답하는 줄 위주`, then the next-step card. A request by 분류
  ("기능 헤드라인 추가해줘") adds only that 분류 (Step 7d). Lines go to the version on screen last (the newest), unless the
  user names another.
- **Copy versions** — 추가로 만들기 makes **another copy version for the same intent group** in a type · tone
  not used yet (Step 7e). The user compares versions on the page (buttons per 유형·톤) and picks one to use. Same keywords,
  same intent group; no count limit shown to the user.

Type and tone labels (kr · use the same meaning in jp · en):

| 유형 | description | 톤 | description |
|---|---|---|---|
| 정보형 | 제품 사양·성분·효과를 명확하게 전달 | 공식적·전문적 | 브랜드 권위와 신뢰를 강조하는 격식 있는 어조 |
| 감성형 | 감정적 공감과 스토리로 연결 | 트렌디·젊음 | 세련되고 젊은 감성의 어조 |
| 문제 해결형 | 고객 고민을 직접 언급 후 해결책 제시 | 감성적·공감 | 공감대를 형성하는 스토리텔링 어조 |
| 후킹형 | 호기심과 반전으로 클릭을 유도 | 직접적·임팩트 | 핵심 메시지를 강렬하고 간결하게 전달 |

Codes for `ad_<id>.json`: 정보형 `informational` · 감성형 `emotional` · 문제 해결형 `problem_solving` · 후킹형 `hooking` /
공식적·전문적 `formal` · 트렌디·젊음 `trendy` · 감성적·공감 `emotional_tone` · 직접적·임팩트 `direct`.
Recommend the pair that fits the segment's search pattern (the option descriptions can say why in a few words).

## Execution procedure

### Step 0 — Prepare

`references/segment.md` **Step 0** (inputs · working folder · `<skill>` = `search-ad`). No extra input lines.

### Steps 1–6 — Target segments → `references/segment.md`

Read `references/segment.md` and run its Steps 1–6: product context (with the 1b confirmation) → seeds → communities →
segments → keyword_info → build → the segment list. Then Step 5a here, before the segment card.
→ The message at 1b: `references/messages.md` · **2 제품 확인** (in this format).

### Step 5a — Intent group keywords (code · no question)

```bash
python3 "$R/sa_build.py" pick --data "$WORKDIR/data.json" --kw "$WORKDIR"/lm_keyword_info_*.json
```

It picks each segment's intent group keywords by the four 기준 (Intent group rules · Keywords), adds them to `data.json` and
writes `facts.md` (what you read when writing copy). A segment marked ⚠ (fewer than 2 selected keywords) is handled when
the user picks it (Step 7a). The segment list does not change.

### Step 6 — Pick · more keywords · intent groups (stop at the pick only)

`references/segment.md` **Step 6** — 6-2 pick card → 6-3 더 찾아보기
→ 6-4 intent groups. Then pick the intent group keywords with every keyword file, the new one included:

6-2 passes its step line to the list: `seg_build.py table … --step … --title … --line …` (the STEP line, title and line of
`messages.md` · **3 타겟 세그먼트**, in the chat language) — the printed text is the whole message (`segment.md` 6-2).

```bash
python3 "$R/sa_build.py" pick --data "$WORKDIR/data.json" --kw "$WORKDIR"/lm_keyword_info_*.json "$WORKDIR/expand_<id>_kw.json"
```

It rewrites data.json and facts.md with the same criteria — **per intent group** when 6-4 split the segment. If 6-3 found
nothing new and 6-4 did not split, skip the pick. Then Step 7a.

#### When 6-4 split the segment

- The one-line message per intent group says 참고 n개 (from the pick) and the copy angle each takes:
  `키워드 성격이 달라 인텐트 그룹 <n>개로 나눴어요.` From here every `brief` / `add` takes `--group <a|b|c>` (gid as printed).
- One type · tone card for all groups; write `ad_<id><gid>.json` per group (code names each intent group with its bundle name, e.g. `수부지 쿠션`), add each, render once,
  then a SendUserMessage summary with one line per intent group. 추가로 만들기 later → ask which intent group first (Step 7e).

### Step 7a — Keywords and type · tone (stop here)

```bash
python3 "$R/render_report.py" brief --data "$WORKDIR/data.json" --seg <id> --page "$WORKDIR/page.json"
```

It prints the intent group keywords code picked, any ⚠ and the copy direction candidates.

- **Keywords used by an earlier intent group** → `brief` lists them; say in one line which were dropped (intent groups never share a keyword).
- **⚠ fewer than 2 selected keywords** → say in one line that the segment is too small to run as an intent group, then the card
  (다른 세그먼트 고르기 (추천) · 그대로 진행 · `messages.md` · 3-1). 다른 세그먼트 → back to Step 6.
- Then the type · tone card (two questions). **Always ask it**, even if you could guess.
  → The message: `references/messages.md` · **4 카피 유형 · 톤** (in this format).

### Step 7b — Intent group → page

1. Read **Copy rules** (below) and the segment's section of `$WORKDIR/facts.md`. Write `$WORKDIR/ad_<id>.json`
   (10 headlines by role + 4 descriptions, in the chosen type and tone, market language).
2. Check and add it to the page data:

   ```bash
   python3 "$R/render_report.py" add --data "$WORKDIR/data.json" --seg <id> --ad "$WORKDIR/ad_<id>.json" \
     --page "$WORKDIR/page.json"
   python3 "$R/render_report.py" render --page "$WORKDIR/page.json" --out "$WORKDIR/ad-page.html"
   ```

   `add` exit 3 = a line is too long, a count is off, a role is missing or two lines are the same → fix **only the listed
   lines** in ad_<id>.json (cut words, keep the meaning and role) and run it again. Never pass failing copy.
3. **Publish the page.** First round: publish `ad-page.html` as an artifact (title `<brand> <product> · 구글 검색광고`)
   and declare the **downloads** capability, which the Excel button uses. Later rounds: republish the same artifact.
   Without an artifact tool, present the HTML file.
4. **Send a short summary with SendUserMessage** — its own call, **before** the 7c card (text written between tool calls is
   folded away and not shown; without SendUserMessage, write it as visible reply text before the card). 3–5 lines:
   - the intent group made (short name · 유형 · 톤) and its keywords (count · top keyword with volume);
   - the copy angle in one line, with 1–2 example headlines quoted exactly;
   - anything you deliberately did not write (an appealing claim with no confirmed fact, e.g. "순한" without a source).

#### Copy rules · `ad_<id>.json`

One segment per round. For each intent group you write the ad copy (the intent group name comes from the segment's `short` — `segment.md` Step 6 results):
**10 headlines by role and 4 descriptions**, in the copy type and tone the user chose. Code checks every line
(`render_report.py add`) and builds the page — you never write HTML, numbers or keywords.

##### Who you write for

The segment name is **who this person is** — the first trigger of the copy. Start from that person's condition, worry and
motive so they feel "this is about me". Read the segment's section of facts.md: description · fit · intent group keywords ·
other keywords.

##### Language and facts

- Copy lines are in the **market language** (`gl`: kr Korean · jp Japanese · us English) and follow that market's ad
  conventions. The 핵심 소구점 (`point`) and the 역할 notes are in the report language.
- Facts only from product.json `feature` (confirmed facts). `marketing` is an angle (who, when, why), never a claim.
- Never break product.json `brand_guideline`. By default: no superlatives or rankings, no price / discount / gift, no
  comparisons — unless a confirmed source supports them.
- **Never write another brand's name in the copy**, even when the keyword has one.
- A test figure goes with its condition (e.g. "지속력 만족 97%(여성 35명·3일 사용)"). If the condition does not fit in 30,
  put the figure in a description or leave it out.
- A keyword is not a fact. "예민 피부 쿠션" in the keywords does not allow "예민 피부에 순한" in the copy unless a confirmed
  fact says so. Answer the search with what the facts do say, and tell the user in one line what you left out.

##### Copy — roles

Responsive search ads mix headlines and descriptions, so every line must stand alone and no two lines may say the same
thing (similar lines lower Ad Strength).

| Headlines (`h` · 10 at first, up to 15) | `c` | count | Role |
|---|---|---|---|
| 키워드 대응 | `kw` | 3 | Answer the top intent group keywords directly — the searcher sees their words. Different keywords or angles. |
| 혜택 | `benefit` | 2 | What this person gets — the outcome for their worry. |
| 기능 | `feature` | 2 | The confirmed fact behind the benefit (spec · ingredient · figure). |
| 브랜드 | `brand` | 1 | Brand + product name. |
| CTA | `cta` | 2 | What to do next (find a shade · check · switch), in the chosen tone. |

| Descriptions (`d` · exactly 4) | `c` | Role |
|---|---|---|
| 1 | `benefit` | The value proposition for this person's worry. |
| 2 | `feature` | The evidence, from a different angle than 1. |
| 3 | `feature` or `trust` | A second proof, or what removes their doubt. |
| 4 | `cta` | Options and next step (shades · sizes), with a call to act. |

`role` is a short note (a few words) of what the line does, e.g. `수부지 쿠션 검색에 답`, `속당김 근거`. It shows in the
page's copy table.

##### File

```json
{"type": "problem_solving", "tone": "emotional_tone",
 "point": "번들거림과 속당김을 함께 잡는 매트 쿠션 · 수부지 고민에 답",
 "h": [{"c": "kw", "role": "수부지 쿠션 검색에 답", "t": "수부지 쿠션 찾고 계셨죠?"},
       {"c": "benefit", "role": "번들·당김 해결", "t": "번들거림도 속당김도 없이"}],
 "d": [{"c": "benefit", "role": "고민 → 해결", "t": "매트하면 당기고 촉촉하면 번들거려 고민이셨죠? …"}]}
```

- `type` · `tone` — the codes in Step 7a.
- `point` — 핵심 소구점 · the rule in `segment.md` (핵심 소구점) (one line · 60 characters · required).
- Write the lines straight into the file as plain text. Order does not matter: code sorts headlines by 분류.

##### Adding copy (Step 7d)

- Keep every existing line. Add lines for the new direction until the headlines reach 15 — usually 1 키워드 대응 for the
  direction keyword plus 혜택 or 기능 lines that answer it.
- At 15, replace 혜택 / 기능 lines (tell the user which ones) — never 키워드 대응 lines that answer intent group keywords.
- The new lines use the type and tone chosen for this addition; they must not repeat an existing line's wording or idea.

##### Copy type guides

- **Informational** (정보형)
  - How: start from verifiable facts — figures · ingredients · certifications · durations. Work concrete data into the copy.
  - Don't: overuse abstract adjectives (good · best · perfect); open with emotion.
  - Structure: [a fact that answers the segment's worry directly] + [product name or key feature].
  - Reader: "so that's what it is".
- **Emotional** (감성형)
  - How: no product description. The consumer is the hero — "your …", "that moment", "the feeling of …".
  - Don't: ingredients · numbers · features; the product as the subject.
  - Structure: [the feeling of the moment this person needs the product] → [the brand understands that feeling].
  - Reader: "this brand understands me".
- **Problem-solving** (문제 해결형)
  - How: always open with the problem ("If … is bothering you", "Still …?"). The product appears only as the answer.
  - Don't: list strengths without the problem; jump to a conclusion without the question.
  - Structure: [the segment's discomfort or worry, named directly] → [the product is the answer].
  - Reader: "this will fix my problem".
- **Hook** (후킹형)
  - How: paradox · reversal · a striking number · a taboo word. Unexpected from the first word; break the usual ad grammar.
  - Don't: clichés ("right now", "the best", "a special experience"); a predictable first line.
  - Structure: [a hook or twist this person will not expect] → [link to the product].
  - Reader: stops — "wait, what?".

##### Tone guides

- **Formal · expert** (공식적·전문적)
  - Voice: written style, polite and honorific (kr "~입니다", "~드립니다"). Brand name up front.
  - Don't: casual speech, abbreviations, exclamations, a bouncy rhythm.
  - Feel: trust · authority · dignity, without exaggeration.
  - Position: the brand, as an expert, conveys trust to this person.
- **Trendy · young** (트렌디·젊음)
  - Voice: conversational, short breaths (kr "~지?", "~잖아요"). Abbreviations and new words allowed. Repeated short sentences.
  - Don't: long explanations, stiff noun endings, a pushy tone.
  - Feel: young and light, but never tacky.
  - Position: the brand talks at this person's eye level and closes the distance.
- **Emotional · empathetic** (감성적·공감)
  - Voice: speaks to the reader ("you", "we"). Long breaths. Poetic expressions and onomatopoeia are fine.
  - Don't: direct commands, dry lists of numbers, a blunt CTA tone.
  - Feel: soft and warm; resonates with the consumer's feeling.
  - Position: the brand first understands and shares this person's feeling, then links the product naturally.
- **Direct · impactful** (직접적·임팩트)
  - Voice: imperative or declarative (kr "하세요", "입니다"). Verb-led, minimal modifiers.
  - Don't: soft hedging, long explanations, emotional modifiers.
  - Feel: only the core, strong and short.
  - Position: the brand gives this person a clear answer and prompts action now.

##### Rules for every line

- **Length (Google rule)** — headline ≤ 30, description ≤ 90, where **double-width characters (Korean · Japanese ·
  Chinese) count as 2**. A Korean or Japanese headline holds about **15 characters**, a description about **45**. Write
  short from the start; code rejects longer lines.
- No emoji, no `!!`, no all-caps words, no brand names other than the product's own.

##### When the check fails

`render_report.py add` lists each failing line. Rewrite **only those lines** — keep the line's role, cut words. Do not touch
lines that passed.

### Step 7c — Next step (stop here)

Right after 7b, **always**: the message in `references/messages.md` · **5 다음 단계** (in this format).

- **추가로 만들기 (추천)** → Step 7e (another copy version).
- **다른 세그먼트도 만들기** → the segment card with **only the segments that have no intent group yet** (one question,
  3–4 recommended, others typed by number) → Step 6 from 6-3.
- **여기까지 할게요** → Step 8.

When every segment has an intent group, drop 다른 세그먼트도 만들기 and say so. After 7d or 7e, ask this again.

### Step 7d — Adding copy (when the user asks)

Copy lines are added when the user writes e.g. "<인텐트 그룹>에 카피 추가해줘" — the page has no add-copy button. Lines go to
the newest version's file (`ad_<id>.json` or the latest `ad_<id>_v<n>.json`) unless the user names a version.

1. `brief --ad "$WORKDIR/ad_<id>.json" --page "$WORKDIR/page.json"` → direction candidates (searches no headline answers
   yet · price/discount searches excluded), the headline count and the current type · tone.
2. **No direction question.** Take the top candidates (or the direction the user named). One card, two questions (`messages.md` · 6):
   `카피를 추가할게요. 유형과 톤은 어떻게 할까요? (<인텐트 그룹> · 헤드라인 n/15)` — 유형: 지금과 같게 (추천) (description: the
   current type) + the other 3 types · 톤: 지금과 같게 (추천) (description: the current tone) + the other 3 tones. A direction
   typed into the card's free-text answer is used as the direction.
3. Append lines to ad_<id>.json — fill the empty slots up to 15 (e.g. a direction keyword in 키워드 대응, plus 혜택 or 기능).
   At 15, replace 혜택 / 기능 lines with the new direction instead. Descriptions stay 4; a fact that needs its test
   condition (e.g. "열 노출 후 측정") goes into a description, never a headline.
4. Run `add` + `render` again and republish. Tell the user in one line **with SendUserMessage**: `헤드라인 n줄 추가 · n/15 · '<keyword>' 검색에 답하는
   줄 위주` (the page's 카피 전체 보기 shows every line). Then the 7c card.

**By 분류** ("기능 헤드라인 추가해줘", "CTA 바꿔줘"): add lines of that 분류 only (기능 = confirmed facts not used in a
headline yet · 혜택 = outcomes those facts support · CTA · 키워드 대응 = top `brief` candidates). At 15, replace that 분류's
lines instead. If no unused fact is left for 기능, say so in one line and rewrite an existing 기능 line from another angle.
Same type · tone card as above.

Other edits ("헤드라인 3 더 짧게", "이 줄 빼줘") work the same way: change ad_<id>.json, `add`, `render`, republish.

### Step 7e — Another copy version (유형·톤)

The same intent group's copy written in another type · tone, for the user to compare and pick. Keywords stay.

1. **Which intent group** — when the segment has 2+ intent groups, ask first (`messages.md` · 5-1 · each with `카피 버전 n개`);
   with one group, skip it. Then one card, two questions: `어떤 유형·톤으로 만들어 볼까요? (<인텐트 그룹>)` (`messages.md` · 5-2) — 유형: a type not used yet (추천) + the other
   types; 톤: a tone not used yet (추천) + the others (4 options each, labels as in 7a). Never offer a type · tone pair that
   already exists.
2. Write a **new file** `ad_<id>_v<n>.json` (n = 2, 3 …): 10 headlines by role + 4 descriptions, the new
   `type` · `tone`, answering the same keywords (Copy rules).
3. `render_report.py add --data … --seg <id> --ad "$WORKDIR/ad_<id>_v<n>.json" --page …` → a new version (a pair that already
   exists would be replaced instead). `render`, republish — the page opens on the new version, with buttons per version.
4. **SendUserMessage before the 7c card** (as in 7b step 4): `<유형·톤> 버전을 만들었어요. 페이지의 버전 버튼으로 비교할 수 있어요.`,
   then one line per version — 유형·톤 · the angle · one example headline quoted exactly. Then the 7c card.

### Step 8 — When the user stops (여기까지 할게요, or "그만할게" in their words)

Wrap up in a few lines, in the chat language — no card after this:

1. **The intent groups made, one line each**: segment (short name) · 유형·톤 · 키워드 n개 · 헤드라인 n/15.
   When a group got copy added in another type or tone, list both (e.g. `문제 해결형·트렌디 + 정보형·트렌디`).
2. **Excel**: one line — `엑셀은 페이지의 '엑셀 다운로드' 버튼으로 받을 수 있어요.`
3. **Picking up later**: one line — say e.g. "<세그먼트 short> 세그먼트도 만들어줘" or "<인텐트 그룹>에 카피 추가해줘"
   to continue on the same page.

Do not repeat the page link (the page card already carries it). More detail (seeds · segment count · MCP calls · cost only
if confirmed) only if the user asks.
