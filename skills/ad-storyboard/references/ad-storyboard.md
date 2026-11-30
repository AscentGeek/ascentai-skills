# ad-storyboard — Ad Storyboard run order

## Check the prerequisites

The MCP tools used are `cluster_finder` · `keyword_info`, and `intent_finder` for 더 찾아보기 (`segment.md` Step 6) only. Do not call path_finder or trend_finder,
and never generate an image unless the user asks at ⑤ (Make the images, below).
Every MCP call follows SKILL.md's **2 steps (cache lookup → fetch_dl)** and carries `"response_format": "download_url"`, `"is_skills": true`,
`"skill_desc": <the object in SKILL.md ### skill_desc>` and `user_query` (the user's words verbatim).
**Call MCP tools one at a time.** Steps 0–6 (inputs → segment list → intent groups) are in `references/segment.md` (shared module).

### Principle — numbers, times, roles and prompt assembly are code; you write words

```
product.json (you) → seeds.json (you) → MCP cluster × 5 → seg_build.py communities → segments.json (you)
  → seg_build.py plan → MCP keyword_info → seg_build.py build → seg_build.py table (chat) → user picks 1
  → segment.md Step 6 (pick · more keywords · intent groups = tabs) → sb_build.py select (brief.md) → setup card (group · when 2+)
  → 3 strategies → user picks 1 → video conditions (length · cuts · story type) → 2 scenarios → user picks 1 → storyboard.json (you) → render_report.py (code: checks · times · roles · scene prompts · page)
  → ⑤ make more (any intent group · a new tab or another scenario on the same page) · another segment · done
```

The strategy, scenario and storyboard rules come from the original ad storyboard prompts, **as they are**.

### Progress names (what the user sees)

If the host has a to-do or task-list tool, **create the list with these items before Step 0** and mark each one done as
you finish it. Use these names in the chat language — never tool, file or script names. Each later round adds **one
item**: `추가로 만들기 · <intent group>` (jp 追加作成 · en Make more) or `다른 세그먼트 · <segment short>` (jp 別のセグメント ·
en Another segment) — done when its page is republished.

| # | kr | jp | en | Steps |
|---|---|---|---|---|
| 1 | 제품 확인 | 製品確認 | Product | 0–1b |
| 2 | 타겟 세그먼트 발견 | ターゲットセグメントを発見 | Discover target segments | 2–6 |
| 3 | 인텐트 그룹 선택 | インテントグループの選択 | Choose intent group | Setup card |
| 4 | 영상 전략 | 動画戦略 | Video strategy | 7a |
| 5 | 영상 조건 | 動画条件 | Video conditions | Video conditions |
| 6 | 시나리오 생성 | シナリオ生成 | Scenario | 7b |
| 7 | 스토리보드 만들기 | 絵コンテ作成 | Build storyboard | 7c–8 |

## Execution procedure

### Step 0 — Prepare

`references/segment.md` **Step 0** (inputs · working folder · `<skill>` = `ad-storyboard`), with this **extra line** in the
input message:

```
- **제품 사진** (선택) · 제품 페이지 주소를 주시면 페이지의 제품 사진을 가져와요. 다른 사진을 쓰고 싶으면 올려 주세요.
```

- If the user already named a **length**, **cut count** or **story type**, use it and leave that question out of the video conditions card.

### Steps 1–6 — Product context → target segments → `references/segment.md`

Read `references/segment.md` and run its **Steps 1–6**. The storyboard run adds its Step 1a, below (`segment.md` runs it right after product.json, before the 1b summary).

**Step lines** — every stop after the inputs opens with a step heading `## STEP <n> / 6 · <step name>`, a bold title, one
line under it and `---`, as the setup screen (chat language · STEP numbers stay fixed even when a stop is skipped). The
wording (kr · jp · us) is in `references/messages.md`. The card question is the same title, except 1b and 6-2.

6-2 passes its step line to the list: `seg_build.py table … --step … --title … --line …` (the STEP line, title and line of
`messages.md` · 3, in the chat language) — the printed text is the whole message (`segment.md` 6-2).

#### Step 1a · product photo (after product.json · before 1b)

If the user uploaded a product photo, first copy it into the working folder as `product_image.<jpg|png|webp>` and set
`"image_file": "product_image.<ext>"` in product.json. Then run (plain GETs · it never stops the run):

```bash
python3 "$R/fetch_image.py" --product "$WORKDIR/product.json"
```

It keeps an uploaded photo; otherwise it finds the product photo on the product page (`url`) — JSON-LD `Product.image` first, then `og:image` · `twitter:image`, then a product `<img>`, skipping logos and banners — and saves it into
the working folder so the page carries it. In the 1b message, add the photo line that fits (report language) — so the user can upload
another if it is a logo or a banner:
- uploaded: `📷 제품 사진: 올려 주신 사진을 썼어요.`
- from the product page: `📷 제품 사진: 제품 페이지의 제품 사진을 썼어요. 다른 사진이 있으면 올려 주세요.`
- none: `📷 제품 사진: 찾지 못했어요. 프롬프트가 제품을 말로만 설명해서 모양이 다르게 나올 수 있어요. 사진을 올려 주시면 더 정확해져요.`

#### The 1b message — assembled (send it in this shape)

→ The message: `references/messages.md` · **2 제품 확인** (in this format).


### Step 6 — Pick · more keywords · intent groups (stop at the pick only)

`references/segment.md` **Step 6** — 6-2 pick card → 6-3 더 찾아보기 → 6-4 intent groups (each intent group = one tab). Then:

```bash
python3 "$R/sb_build.py" select --data "$WORKDIR/data.json" --id <N>
```

It records the segment and writes `brief.md` — the product facts, the segment and each intent group's keywords (tabs A · B · C).

#### Setup card — intent group (stop here · only when there are 2 or more groups)

One card, one question — which intent group to make now (one per round). With one group there is no card; go on to Step 7.
The groups are listed with their state (`아직 없음` · `시나리오 n개`) and volume — groups without a tab first, the largest with
(추천); the line on why there are several is for the first round only.

→ The message: `references/messages.md` · **4 인텐트 그룹** (in this format).

In the card, each group option's description carries the state, the volume and the search pattern shortened
(`아직 없음 · 월 4,663 · 흡입력 · 브러시 등 바닥청소 성능을 찾는 검색`), so the card still makes sense alone.


### Step 7 — Strategy → video conditions → scenario → storyboard (one intent group per round · three stops)

1. Read `$WORKDIR/brief.md` (and look at `product_image.*` if there is one). Work only on the **chosen intent group**.
2. **7a · 3 strategies** for that group — its step line, the 3 strategies and the choice list (as markdown) → ⏸ card
   (the same list):

   → The message: `references/messages.md` · **5 영상 전략** (in this format).

   - `전략 추가 생성` → 3 more strategies whose missions differ from every one shown (3 at a time) → show every
     strategy so far, numbered (earlier numbers kept), with the same list → card again.
3. **Video conditions** (stop here · skip what the user already named) — after the strategy. Its step line
   and three lists (as markdown) → ⏸ card with the same three questions · same options (wording from the setup
   screen · jp · us = that screen in that language):

   → The message: `references/messages.md` · **6 영상 조건** (in this format).

   - Cuts: 기본 컷 수 = the default for the chosen length. A number typed in the card's input or the chat is the cuts;
     직접 입력 picked without a number → ask the number in one chat line. Scenes per scenario = the cuts chosen (`cuts` ·
     2–20 · code checks it).
4. **7b · 2 scenarios** from the chosen strategy and conditions — its step line, the scenarios and the choice list (as
   markdown) → ⏸ card (the same list · edits come by chat · Edits keep the flow below):

   → The message: `references/messages.md` · **7 시나리오 생성** (in this format).

   - `시나리오 추가 생성` → 1 more scenario from the same strategy and conditions, different from those shown (1 at a time) →
     show every scenario so far, numbered, with the same list → card again.

   One table per scenario, one row per scene · headers in the report language (jp 時間 · シーン · ナレーション · us Time · Scene ·
   Voiceover) · scene time = length ÷ cuts, as the page.

   Both end with the choice list — never a bare question. A card holds 4 options at most: the 3 newest + the add option ·
   the chat list says the others can be picked by typing their number.

   **Edits keep the flow** — while choosing: change that option only → show it and the choice list again → card. After
   the page: change storyboard.json (only what was asked) → Step 8 → republish the same page → ⑤ card.
5. For the chosen scenario only, add the **storyboard shooting guide** per scene (composition · lighting · props) and write
   `$WORKDIR/storyboard.json` (Step 7c) — the chosen strategy and the chosen scenario. Then Step 8.

Language: strategy, scenario `title`, scene `description`, `shot` · `composition` · `lighting` · `props` and `point` in the
**report language** (`<lang>`) — camera and light terms keep the English term in parentheses, e.g. `미디엄 클로즈업(Medium
Close-up) 및 아이레벨 앵글(Eye-level Angle)` · `창가의 부드러운 윈도우 라이트(Soft Natural Window Light)`; scene `caption` and `voiceover` in the **market language** (`<gl>` · viewers read and hear them);
`visual_guide.palette` · `lighting` · `style` and `product_desc` in **English**.

#### 7a · Three strategies for the chosen group (video strategy prompt · as is)

`{{segment_name}}` = the chosen segment · the chosen intent group and its keywords narrow it. Write 3 strategies, each
following the rules below; the strategies "already drafted" are the others of these 3 (and every strategy already on the page for this
segment, in any tab) — each must take a different focus or angle.

##### Absolute rule — segment integrity (violation = failure)

- The protagonist of this video is exactly the person referenced by the segment name "{{segment_name}}". The protagonist's age range, gender, life stage, identity and typical behaviors must match the segment name / description. (e.g. if the segment is "older adults", the protagonist must be older — do not cast a young person. If it is an "XX gamer", they must be shown gaming, not doing unrelated things.)
- The product's role is interpreted to fit this segment's actual search intent and needs (description / representative keywords). When a generic marketing point conflicts with the segment's real usage context, defer to the segment context, not the marketing point. (e.g. when the segment intent is "nutrition supplementation", do not pivot a protein product to "workout / strength building".)
- Do not invent people, situations or behaviors that have nothing to do with the segment. Every choice must originate from this person's actual life.

##### Multi-attribute segments — focus on one type per strategy, vary across strategies

- A segment name may bundle 2–3 attributes / types / identities together (e.g. "someone who games AND watches dramas"). That is a legitimate segment held together by a shared underlying desire.
- This strategy picks exactly ONE of those types as its focus and goes deep on it. If the chosen type is "gamer", then mission, insight and example must all live inside the gaming context, infused with the desires, frustrations, specific situations and life patterns this person experiences as a gamer. Do not spread shallowly across multiple attributes.
- When a segment has multiple attributes, each strategy must focus on a different attribute (no overlap). If [strategies already drafted] above are shown, identify which attribute each used as its focus, and pick a DIFFERENT one for this strategy. (e.g. if the previous strategy was "gamer", this one is the "viewer" lens.)
- When a segment has only one attribute, do not fabricate extra attributes. Keep the single identity intact and differentiate strategies by angle (different desires, frustrations, situations, emotions, life moments, appeals). (e.g. same "gamer" — strategy 1: fatigue from long sessions, strategy 2: concentration right before a decisive match.)
- Any focus / angle, however, still starts from the same evidence: segment name, description and keywords.

##### Target level — award-winning advertising ambition

- This strategy aims not for ordinary product appeal but for a strong big idea that makes the viewer "forget to skip". Pack mission / insight / example with the texture of a single decisive punch — cinematic genre plays / worldbuilding / twists, witty wordplay, deadpan B-grade comedy that treats a trivial moment like a huge event, self-parody that flips brand weaknesses or memes head-on, or a soaring emotional narrative. The big idea must ultimately land squarely on the segment's desire and the product's utility (dial the intensity down for serious / trust-driven products and segments).

- 【No internal jargon】 Never use development / internal terms like "segment", "segment name", "target segment" in mission, insight or example. Refer to the person by their real-world shape (e.g. "long-session gamer", "rational shopper tired of price comparison") naturally.
- **mission** — The strategic objective of this video. Build on the three-part structure [customer's pain / emotion] - [turning point] - [result], but write it as a single natural sentence without delimiters (30–50 characters). Use a professional tone at the level of an ad-strategy brief. No vague emotional description. Make this person's concrete life and the brand's point of intervention crystal clear.
  - e.g. "Neutralize the doubt of price-weary rational shoppers through ingredient transparency and convert them to a first purchase."
- **insight** — The concrete rationale for choosing this strategy. Two or three sentences flowing as: "Looking at this person's [concrete life conditions / pain points], we observe [observation], and this product's [core feature] fits because [reason]." (Refer to them in their real-world shape — no internal jargon.)
- **example** — One concrete directorial hint (30–50 characters) for how to realize the mission on screen. Put a strong metaphor / twist FRONT AND CENTER — not as a timid garnish, but as a bold visual that drives the whole scene at a glance (let the situation itself become the metaphor). Direct product-explanation framing is forbidden. The metaphor must nevertheless connect clearly back to this person's desire and the product's utility (exaggeration without that landing is meaningless). Soften only when seriousness / trust is the heart of the product or segment.

#### 7b · Two scenarios from the chosen strategy (scenario + storyboard prompts · as is)

`{{scene_count}}` = the scenes for the length (30s 3 · 60s 4 · longer 5) · `{{scenario_count}}` = 2 · `{{segment_name}}` = the
chosen segment · the [video strategy] = the 7a strategy just chosen · story type keys: one-cut impact = `impactOnecut`,
problem · solution = `empathy-story`, before & after = `before-after`, product info = `spec-focus / productInfo`.

##### ■ Layer 1 — Absolute frame (deviation = failure)

- **Purpose of the ad = realizing the [video strategy] (NOT showcasing product strengths)**: This scenario's sole purpose is to realize the mission and insight from the [video strategy] above as a single advertising story. Focus only on the single appeal / angle / story the strategy locked in. Do not drag in other appeals or multiple product strengths to list or showcase. The purpose of an ad is not spec or strength flexing, but a story that moves this person's heart. (Even if the segment has multiple attributes, follow only the focus the strategy chose.)
- **Video conditions**: Faithfully follow the narrative structure of the story type above. Video length and exactly `{{scene_count}}` items in `scenes` array, exactly `{{scenario_count}}` items in `scenarios` array.
- **Segment integrity**: The protagonist is exactly the person referenced by "{{segment_name}}".
  · Character — Age range, gender, life stage, identity, and typical behaviors must match this person (older adults → an older person; "XX gamer" → a person gaming; no incongruous age / gender / action).
  · Situation — Every scene starts from real life and behaviors this person actually experiences.
  · Product role — The product appears only to the extent it supports the strategy's message, and in a form that resolves this person's actual need. Do not enumerate or showcase core features and marketing points, and do not pull in strengths unrelated to the strategy. (When a marketing point conflicts with the segment context, defer to the segment context — do not pivot protein from "nutrition supplementation" need into "muscle building".){{guide_rule}}

##### ■ Layer 2 — The single base world running through the whole video (visualGuide)

- `visualGuide` is **the single reference for the entire video, not for individual scenes**: `situation` (root situation) · `character` (cast — one person, or multiple/crowd) · `setting` (main backdrop) + `palette` · `lighting` · `style` (overall look).
- `character` directly reflects the segment integrity from Layer 1 and specifies the person's age, gender, identity as concrete appearance (hair, body type, outfit, mood) (no character that differs from the segment). `situation` and `setting` are real situations this person experiences and plausible spaces.
- This is the story's "base world." All scenes share the same person and worldview; the character's appearance must not change from scene to scene.
- `palette` / `lighting` / `style` are English keywords (e.g. `palette: "warm beige, soft cream, muted sage"` / `lighting: "soft natural window light, golden hour"` / `style: "photorealistic advertising still, shallow depth of field, cinematic"`).

##### ■ Layer 3 — The creative freedom you exercise within that frame

- **Target level (ambition)**: Aim not for an ordinary product-listing ad, but for a piece of content that makes the viewer "forget to skip" — burn it in with a single powerful big idea. Mobilize techniques boldly to fit the strategy — for example: cinematic direction / genre borrowings (horror, mystery, noir, human drama), immersive worldbuilding / mystery / audience-participatory storytelling, witty wordplay, deadpan B-grade comedy that treats a trivial moment with epic seriousness, self-parody that turns a brand's weakness or meme around as the concept itself, or a soaring emotional narrative. Develop this big idea from the strategy's metaphor / executional example, and aim for award-winning advertising-festival finish, freshness and surprise.
- **Continuity, no repetition**: All scenes connect as one story (a flow of character and emotion). Each scene differs in moment, line, and situation — no repeating similar scenes.
- **Cut count = granularity of slicing (NOT a new message)**: Even with `{{scene_count}}` scenes (cuts), do not add new messages, appeals, or product strengths. Many cuts mean: slice the single strategy / story more finely and develop it more closely. Use the extra cuts for transition cuts, insert cuts, detail cuts, reaction shots etc., to build rhythm and show the same narrative in finer detail — do not fill them with empty cuts or scatter messages across them. Added cuts must still flow naturally with adjacent cuts as one continuous beat (continuity).
- **Different framing per scene (enforced shotType variety)**: Specify `shotType` differently for each scene. Choose freely from the pool below, but no repeated medium shots: extreme long shot, long shot, wide shot, full shot, medium long shot, medium shot, medium close-up, close-up, extreme close-up, hyper close-up, detail cut, over-the-shoulder, POV, two-shot, group shot / crowd shot, low angle, high angle, overhead (top-down), Dutch angle, tracking, handheld, silhouette, reflection. (Not limited to these — pick what fits the scene content.) Reveal in `description` what the camera captures and how.
- **Cut / casting variety**: Mix product-only cuts / graphics or motion cuts that dramatize product effects / character + product + graphics + scenery cuts. When useful, include supporting cast, background extras, or crowds. Do not fill the whole spot with one protagonist in frontal medium shots (preserve their identity wherever they appear).
- **Advertising exaggeration / metaphor placed BOLDLY FRONT AND CENTER**: When the product is so good it spills into exaggeration / surrealism, do not tuck the metaphor away as a garnish — let it drive the scene as the dominant direction. Swooning at a scent / a crowd's standing ovation turning a space into a stage / flying like a superhero / lifting a trophy / floating as if walking on clouds / eyes flying wide — strong metaphors and twists readable at a glance. These are not "creations unrelated to the segment" but visualizations of this person's desire and the product's utility (only factual distortions of age, gender, or product use are forbidden). Exaggerated cuts still start from the same character and world, briefly amplify, then return. (Reduce intensity only for products and segments where seriousness / trust is the core.)
- **Wit and tone (optional)**: If the tone allows, weave in clever twists, deadpan humor, B-grade flavor, or a meme-able US-market viral-ad sensibility — at the cut level and / or as a single thread running through the entire scenario. When seriousness / trust is the core of the product or segment, hold back.

---

##### Story-type writing guide

- **impactOnecut (single-cut impact)**: No over-explaining. Design around one strong visual or situation; the entire set of scenes must converge on a single impact. Each Scene should carry one dominant visual / message, and never mix two or more messages within a single scene.
- **empathy-story (empathy-driven)**: Concrete everyday frictions and emotional arc must be clear. The viewer must clearly see the moment and emotional shift that makes them think, "that's me." The causality of the character's emotional arc must hold up, and each scene's emotional change must originate from the cause established in the previous scene.
- **before-after (before & after)**: Comparison on the same axis and a felt sense of change are the core. Before and after must be contrasted under the same situation, character, and space, and the change must be visually verifiable. The comparison axis must be identical between the before and after scenes — if the axes differ, the comparison does not hold.
- **spec-focus / productInfo (spec emphasis)**: The evidence — features, ingredients, numbers, structure, mechanism — is the core. Persuade with measurable facts and visual proof rather than abstract claims. It must be clear which feature, ingredient, or number each proof Scene ties to, and unsupported emotional description should be minimized.

**After the pick, per scene of the chosen scenario: the storyboard shooting guide** (storyboard prompt · code adds `role` · Hook · Body n · CTA):

- The **scenes array** must contain exactly the number of scenes provided in the input (`{{scene_count}}` items).
- Set **role** to `"Hook"` for the first scene, `"CTA"` for the last scene, and `"Body 1"`, `"Body 2"`, etc. for the scenes in between.
- Write **composition / lighting** as a short noun phrase or one-liner anchored to a key term — not a descriptive sentence. Examples) composition: `"Extreme Close-up"`, lighting: `"Cool blue low-key lighting"`. No verbose elaboration.
- Write **props** as a short comma-separated list of the essential items.
- **composition must stay consistent with each scene's [bracket] shot type** and vary per scene (no repeating the same frontal medium shot). Take the shot type as written inside the brackets of the `Scene N [shot_type]` format in [scene structure] above (e.g. wide shot, extreme close-up, over-the-shoulder, POV, low angle, high angle, overhead, Dutch angle, detail cut, tracking, handheld, etc. — as written by the scenario in its own language), and write the camera work for that shot concisely and clearly.
- **Subject variety**: The subject is not limited to a person — it can be the product, props, supporting cast, extras, or a crowd. Reflect diverse subjects in composition.
- **Shared-setting consistency**: The shooting guide must stay within [Video conditions], [Shared visual guide], segment, and strategy. In particular, lighting must stay consistent with the shared lighting look / palette, and props / composition must not contradict the shared background or character.
- **Cinematic finish**: Aim for award-winning advertising-festival image quality — composition, lighting, and prop choices should create the immersion and impact of a film. Stay bold in intent, but keep the wording short and clear in the format above.

**Field names** · `shotType` → `shot` · `visualGuide` → `visual_guide` · the rest as in the original output (`title` ≤10 ·
`caption` ≤20 characters including spaces · code checks). Plus, per scenario:

| Field | What to write |
|---|---|
| `appeal` | The tab number (A = 1 · B = 2 · C = 3) |
| `key` | Empty for the tab's first scenario (the one the user picked) · `A2` (`B2` · `C2`) … for more from ⑤ |
| `point` | 핵심 소구점 · the rule in `segment.md` (핵심 소구점) (one line · 60 characters) |

### Step 7c — Write `storyboard.json`

```json
{
  "segment": 4, "duration": 60, "cuts": 8, "story_type": "problemSolution",
  "product_desc": "…", "product_look": "…",
  "strategies": [{"appeal": 1, "mission": "…", "insight": "…", "example": "…"}],
  "scenarios": [
    {
      "appeal": 1, "title": "…", "point": "…",
      "visual_guide": {"situation": "…", "character": "…", "setting": "…", "palette": "…", "lighting": "…", "style": "…"},
      "scenes": [
        {"shot": "…", "description": "…", "caption": "…", "voiceover": "…", "composition": "…", "lighting": "…", "props": "…"}
      ]
    },
    {"appeal": 2, "…": "…"}
  ]
}
```

- `product_desc` (English, 3–4 sentences) describes the product precisely for an image model (from the photo if there is
  one, else from the product facts only) · `product_look` (report language) the same in a few words.
- `strategies` holds one chosen strategy **per scenario** (same `appeal` and `key` as that scenario) · `scenarios` the chosen scenarios.
- `duration` · `cuts` · `story_type` from the setup card (a scenario may override them with its own `duration` · `cuts` · `story_type`).
- More later (⑤ 추가로 만들기) **adds** to the same file: a strategy and its scenario — for a new tab, or with `key` `A2` … in a tab that has one (one file per segment).

### Step 8 — Render

```bash
OUT="$WORKDIR/ad-storyboard.html"
python3 "$R/render_report.py" --data "$WORKDIR/data.json" --storyboard "$WORKDIR"/storyboard*.json --out "$OUT"
```

- **One page for every segment.** Each segment has its own file (`storyboard.json` for the first · `storyboard_<id>.json`
  after), each with `"segment": <id>`; pass them all — the page shows a 타겟 세그먼트 dropdown, the newest first.
- exit 3 = review failed. **Fix only the listed fields** and render again.
- claude.ai: publish the HTML as an Artifact. Claude Code / Desktop: give the HTML path.
- **Then always** Step 9 summary → ⑤ card, in the same turn. A turn never ends on the page link (the render prints this reminder).

#### ⑤ Next step (stop here · every time after the page)

Send the Step 9 summary first, then **one card**: `다음으로 뭘 할까요? (<세그먼트>)`

| Option | Then |
|---|---|
| 추가로 만들기 (추천) | setup card with **every** intent group and its state — `아직 없음` (listed first · (추천)) or `시나리오 n개` → Step 7 for the chosen group, the same for every group (3 strategies → pick → video conditions → 2 scenarios → pick) → `아직 없음`: a new tab · `시나리오 n개`: the next scenario of that tab (`A2` …) → Step 8 → republish the **same** page |
| 다른 세그먼트로 만들기 | Step 6 (segments not on the page yet) → select → setup card → Step 7 (`storyboard_<id>.json` with `"segment": <id>`) → Step 8 with every storyboard file → republish the **same** page |
| 장면 이미지 만들어 보기 — **only when this conversation has an image tool and you can save its output as a file** | Make the images (below) |
| 여기까지 할게요 | the wrap-up · no card after |

Card labels and descriptions: `messages.md` · 8 — never tab letters (A · B) or keys (A2) in the chat or the card; use the intent group names.

The chat list, assembled (after the Step 9 summary · the card after it, same options · leave out option 3 without an image tool):

→ The message: `references/messages.md` · **8 다음 단계** (in this format).

#### Make the images (⑤ or a direct request after the page)

The 3 reference images first (character sheet · key visual · background), then **every scene** of the scenario
on screen — each scene with the character sheet attached, so the same person appears in every scene.

1. **Prompts** — print them in order (`<key>` = the scenario on screen: `A` · `A2` …, or `4-A2` when there are several
   segments):

   ```bash
   python3 "$R/render_report.py" --data "$WORKDIR/data.json" --storyboard "$WORKDIR"/storyboard*.json --out "$OUT" --prompts <key>
   ```

   Each block says the file name to save and what to attach. Give the tool each prompt **exactly as printed** — do not
   rewrite it. Say in one line first that you will make 3 reference images and n scene images, one by one.
2. **Make them one at a time, in the printed order** — character sheet → key visual → background → scene 1 … n. Attach
   what the block says (the product photo · the character sheet `generated_<key>_cs.png`). Each image is made fresh.
3. **Save** each as the printed name in `$WORKDIR` (`generated_A_cs.png` · `generated_A_kv.png` · `generated_A_bg.png` ·
   `generated_A_s1.png` …).
4. **Record** them in that scenario of storyboard.json: `"guide_images": {"character_sheet": "generated_A_cs.png",
   "key_visual": "generated_A_kv.png", "background_plate": "generated_A_bg.png"}` and, per scene, `"image": "generated_A_s1.png"`.
5. **Render again** (Step 8 · without `--prompts`) and republish the **same** page — the visual guide cards show the
   reference images, the scene cards the scenes (reduced copies · 800px · JPEG · need Pillow · if the render prints ⚠ the
   originals went in; say so in one line).
6. **Tell the user** how many were made and where the originals are (「원본 이미지는 `generated_…png`로 저장했어요」). Then ⑤ again.

- One image fails → skip it, go on with the rest, and say which in one line. Cannot get images as files → say in one line
  that they are not on the page and why — never stop silently.

### Step 9 — Chat summary

In the language the user wrote in, briefly:

- The segment used · per tab: each scenario's title and its strategy's mission in one line · the intent groups without a tab yet
- Where the page is (artifact link or HTML path) · 엑셀 다운로드 gives every scene and prompt in one sheet
- The number of MCP calls made (state cost only if confirmed)

#### When the user stops (여기까지 할게요)

A few lines in the chat language — no card after this: the pages made · how to pick up later
(e.g. "<세그먼트>로 시나리오 하나 더 만들어줘", "다른 세그먼트로도 만들어줘").
