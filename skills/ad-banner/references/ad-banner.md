# ad-banner — Banner Ad run order

## Check the prerequisites

The MCP tools used are `cluster_finder` · `keyword_info`, and `intent_finder` for 더 찾아보기 (`segment.md` Step 6) only. Do not call path_finder or trend_finder,
and never generate an image unless the user picks 「이미지 만들어 보기」 at ⑤ (Make the images, below).
Every MCP call follows SKILL.md's **2 steps (cache lookup → fetch_dl)** and carries `"response_format": "download_url"`, `"is_skills": true`,
`"skill_desc": <the object in SKILL.md ### skill_desc>` and `user_query` (the user's words verbatim).
**Call MCP tools one at a time.** Steps 0–6 (inputs → segment list → intent groups) are in `references/segment.md` (shared module).

### Principle — numbers, sizes and prompt assembly are code; you write words

```
product.json (you) → seeds.json (you) → MCP cluster × 5 → seg_build.py communities → segments.json (you)
  → seg_build.py plan → MCP keyword_info → seg_build.py build → seg_build.py table (chat) → user picks 1
  → segment.md Step 6 (pick · more keywords · intent groups = tabs) → ba_build.py select (brief.md) → intent group card (when 2+)
  → 2 options in chat (copy + visual points · a set) → user picks 1 (or 추가 생성하기 · picks type · tone → 1 more) → banner setting (ratio) → banner.json (you)
  → render_report.py (code: checks · prompts · page) → Step 9 summary → ⑤ 추가로 만들기 · 다른 세그먼트 · 이미지 3장 · 끝
```

Code decides: segment volumes and order, sizes, safe zones, the prompt (product · text rules · person safety line), character counts.
You decide: the product context, seeds, segments, the strategy and the options — each a copy with its visual points (the picture comes only from them).

### Progress names (what the user sees)

If the host has a to-do or task-list tool, **create the list with these items before Step 0** and mark each one done as
you finish it. Use these names in the chat language — never tool, file or script names. Each later round adds **one
item**: `추가로 만들기 · <intent group>` (jp 追加作成 · en Make more) or `다른 세그먼트 · <segment short>` (jp 別のセグメント ·
en Another segment) — done when its page is republished.

| # | kr | jp | en | Steps |
|---|---|---|---|---|
| 1 | 제품 확인 | 製品確認 | Product | 0–1b |
| 2 | 타겟 세그먼트 발견 | ターゲットセグメントを発見 | Discover target segments | 2–6 |
| 3 | 인텐트 그룹 선택 | インテントグループの選択 | Choose intent group | Intent group card |
| 4 | 카피 생성 | コピー生成 | Copy generation | 7a options |
| 5 | 배너 설정 | バナー設定 | Banner settings | Banner setting |
| 6 | 광고 배너 만들기 | 広告バナー作成 | Build banner | 7b–8 |

## Execution procedure

### Step 0 — Prepare

`references/segment.md` **Step 0** (inputs · working folder · `<skill>` = `ad-banner`), with these **extra lines** in the
input message:

```
- **제품 사진** · 제품 페이지 주소를 주시면 페이지의 제품 사진을 가져와요. 다른 사진을 쓰고 싶거나 주소가 없으면 올려 주세요.
- 원하는 분위기의 **레퍼런스 이미지**가 있으면 함께 올려 주세요 (선택 · 여러 장 가능).
```

- Note any product photo and reference images the user attached; do not ask again for them.
- If the user already named an **aspect ratio** (or where the banner runs, e.g. "인스타 스토리용"), use it for the first
  drafts and skip the banner setting stop (Step 7a). More ratios come with later drafts (⑤).

### Steps 1–6 — Product context → target segments → `references/segment.md`

Read `references/segment.md` and run its **Steps 1–6**: product context (gathering the facts · product.json · the 1b
confirmation) → seeds → cluster_finder × 5 → communities → segments → keyword_info → build → the segment list.
The product facts follow the same rules as every skill (a `feature` is never estimated). The banner run adds its
Step 1a, below (`segment.md` runs it right after product.json, before the 1b summary). The build's `data.json` is what Step 6 uses.

**Step lines** — every stop after the inputs opens with a step heading `## STEP <n> / 5 · <step name>`, a bold title, one
line under it and `---` (chat language · STEP numbers stay fixed even when a stop is skipped). The wording (kr · jp · us)
is in `references/messages.md`. The card question is the same title, except 1b and 6-2 (their own questions).

6-2 passes its step line to the list: `seg_build.py table … --step … --title … --line …` (the STEP line, title and line of
`messages.md` · 3, in the chat language) — the printed text is the whole message (`segment.md` 6-2).

#### Step 1a · product photo and reference images (after product.json · before 1b)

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

If the user gave reference images, copy them into the working folder as `reference_1.<ext>`, `reference_2.<ext>` ….

#### The 1b message — assembled (send it in this shape)

→ The message: `references/messages.md` · **2 제품 확인** (in this format).


### Step 6 — Pick · more keywords · intent groups (stop at the pick only)

`references/segment.md` **Step 6** — 6-2 pick card → 6-3 더 찾아보기 →
6-4 intent groups (each intent group = one appeal = one tab). Then:

```bash
python3 "$R/ba_build.py" select --data "$WORKDIR/data.json" --id <N>
```

It records the segment and writes `brief.md` — the segment's keywords (with the added ones) and, when 6-4 split it, each
intent group's keywords (tabs A · B · C in that order). These are the facts you use in Step 7.

#### Intent group card (stop here · only when there are 2 or more groups)

One card, one question — which intent group to make now (one per round). With one group there is no card; go on to Step 7.
The groups are listed with their state (`아직 없음` · `시안 n개`) and volume — groups without a tab first, the largest with
(추천); the line on why there are several is for the first round only.

→ The message: `references/messages.md` · **4 인텐트 그룹** (in this format).

In the card, each group option's description carries the state, the volume and the search pattern shortened
(`아직 없음 · 월 4,663 · 흡입력 · 브러시 등 바닥청소 성능을 찾는 검색`), so the card still makes sense alone.

### Step 7 — Banner plan → `banner.json`

1. Read `$WORKDIR/brief.md`.
2. **Look at the product photo** (`$WORKDIR/product_image.*`) and any reference images (`$WORKDIR/reference_*`) with the Read tool.
3. Read **Banner craft guide** below, then do 7a → 7b → 7c.

Banner copy is in the **market language** (`<gl>`); strategy, reasons and `text` fields are in the **report language**
(`<lang>`); `product_desc` and `reference_style` are in **English**.

#### Banner craft guide (how a senior banner designer thinks)

Read this before designing the directions and writing the visual points (Step 7a).
It is a guide, not a template: be bold where the segment allows it.

##### 1 · What a banner has to do

- **Stop the scroll in under a second, say one thing in three.** One message, one focal point, one action.
- **Hierarchy**: headline → product → button. If two things compete for attention, one of them goes.
- **The product is the hero or the proof** — never decoration. A viewer who sees only the image should know what is sold.
- **The segment is the audience.** Every choice (scene, mood, people, props) should feel like this segment's world —
  their situation, their worry, their moment — not a generic ad.

##### 2 · Angles that work

**Product clear** (a clean shot or a visual cue of how it works) · **staged still** (props or a set, no people) ·
**in use** (hands or the back of a person) · **person** (a fictional model) · **texture · ingredient** (a swatch, drop,
splash or macro) · **metaphor** (the benefit as an image: floating = lightness, shield = protection) · **colour block ·
graphic** · **context · place** (car, gym bag, desk, camp table) · **problem → relief mood** (no fake results).
These are starting points, not types to pick — the visual points describe the scene in their own words.

##### 3 · Choosing the directions

- Make them **truly different routes**, the way you would pitch options to a client — for example one
  product-clear route, one bold metaphor or set, one human or context route. Not variations of one shot.
- **Differentiation**: each pair differs in at least two of — subject (product only · with props · hands · face · place),
  background (clean · gradient · set · graphic · place), text position. Code checks only that no two drafts share the same scene (visual point 2); the rest is your judgement.
- `why` names the segment's motive or keywords the picture answers.

##### 4 · Composition

- **One focal point.** Everything else supports it or leaves.
- **Three layers give depth** — foreground: the product, sharp (or a prop or splash just in front of it) · middle: texture,
  props or floating elements that tell the benefit · background: simplified and softly blurred context. A flat single
  layer reads like a catalogue shot; a busy background reads like a stock photo.
- **One continuous picture — never a split panel.** The text sits on a calm, low-detail part of the same scene where
  `layout.preset` puts it (soft gradient, out-of-focus background, empty surface, sky, wall). Do not cut the frame into a
  photo half and a flat text half.
- **Rule of thirds** for the subject; wide frames read left → right, tall frames top → bottom.
- **Scale**: in narrow frames (9:16) and small link previews (1.91:1) the product needs to be big and simple — fewer props, larger subject.
- **Props**: 2–3 at most, each with a reason. Clutter reads cheap.
- **Angles**: eye level (honest, product-clear) · three-quarter (dimension) · top-down flat lay (sets, ingredients) ·
  macro (texture) · low angle (heroic, bold).

##### 5 · Background, colour and light

Choose the background **per direction** — it is one of the ways the directions differ.

| Background | When |
|---|---|
| Studio sweep · solid | A clean product shot on purpose (type 1) |
| Gradient · soft bokeh | Premium, airy; works behind text |
| Props · set | A benefit shown as objects (pedestal, ice, fabric, flowers) |
| Texture | The product's own texture or a material (smear, water ripple, marble, paper) |
| Graphic | Colour blocks, soft shapes, a round frame behind the product — young, bold, feed thumb-stop |
| Real place | Context routes (car, window table, gym, campsite) — keep the place's own colours |

- **Background colour per direction** — choose it freely for the idea; the directions may look quite different.
  It is **not** tied to the design guide.
- Text and button colours are left to the image model — pick a background with a calm area where text stays readable.
- Light sets the mood: soft diffused studio (clean, trustworthy) · hard light with crisp shadows (bold, graphic) ·
  window or golden-hour light (warm, lifestyle) · backlight or rim light (glow, premium) · cool daylight (fresh).

##### 6 · Text on the banner

The words are part of the design, not a label stuck on top. Code writes the text rules into every prompt — the exact words,
their order, the size hierarchy (headline largest · sub line smaller and lighter · a button for the CTA), a legible
sans-serif, strong contrast, the safe zone and no clipping. Colour, typeface and button look are left to the image model.
You choose only **where** the text sits (`layout.preset`) — on a calm, low-detail part of the picture.

##### 7 · People

- Only when the picture needs a person, and only what the segment supports (situation, life stage) — no job, age or look
  the keywords do not suggest. All people are **fictional**.
- Hands or back are often enough for use moments. Faces: natural skin and expression, the product clearly visible and
  correctly held. Avoid stock clichés (forced smile at the camera, thumbs up).

##### 8 · Platform notes

| Ratio · where | What matters |
|---|---|
| 1.91:1 · Kakao / Naver link (OG) image | Shown small next to a title: one big subject, very short headline, strong contrast |
| 1:1 · Instagram / Facebook feed | Thumb-stop: bold colour or striking subject, centre-weighted, headline readable at phone size |
| 4:5 · Instagram vertical feed | More height for a layered scene; subject in the middle, text top or bottom |
| 9:16 · Stories / Reels / TikTok | Full-bleed vertical scene; no text in the top 14% and bottom 35% (the app interface covers them); subject in the middle band |

##### 9 · Don'ts

- Generic stock imagery that could sell anything · clichés (sparkles everywhere, lens-flare overload, handshake, lightbulb).
- Visualising claims the product information does not support (fake before/after results, numbers, awards, medical effects).
- Competitor products, logos or look-alike packaging · real people or celebrities.
- Extra text in the scene (signs, labels, captions) — the only text is the banner copy code adds.
- A photo with a flat text panel beside it (split layout) · text colours that have nothing to do with the picture.
- "Searching" as a visual (search bars, magnifying glasses, phones showing results).

### Step 7a — Strategy and the directions (`banner.json` part 1)

One segment (brief.md). Work the way an agency creative team does — a copywriter and an art director side by side:

1. **Strategy** — what this segment needs to hear (**Strategy** below). This is the brief.
2. **The chosen intent group: copy and picture together** (**Banner directions** below · each copy draft
   carries its visual points): 2 options (copy + visual points) → the user picks one (or 추가 생성하기 · type · tone → 1 more) → the details.
3. **Facts** behind the copy (**Facts behind the copy** below).

**Banner craft guide** (Step 7) is the craft guide (angles · composition · colour · backgrounds · people · platforms) —
read it before the directions. **Step 7b** writes the product, reference and design fields (part 2) · code builds the prompt.

#### Who you write for

The segment name is **who this person is**. Start from that person's condition, worry and motive (brief.md: search
pattern · fit · keywords) so they feel "this is about me".

#### Language and facts

- Banner copy (`copy.main` · `copy.sub` · `copy.cta`) is in the **market language** (`gl`).
- Strategy, concepts, visual points, reasons and titles are in the **report language** (`lang`).
- Facts only from brief.md's product information (feature · marketing). No price · discount · gift · ranking · award ·
  number you cannot see there. Never break the brand guide's don'ts.
- A field marked estimated (추정) in brief.md is a guess, not a fact: use it only as an angle — never as a product
  feature, ingredient or effect in the copy, `appeals` or `facts`.

#### Strategy (once for the segment)

| Field | What to write |
|---|---|
| `insight` | 1–2 sentences on what the segment's keywords show (which words dominate, what they look for). Words from brief.md only. |
| `need` | One sentence: the core emotion or need this person looks for in the product. |
| `message` | The core message every banner carries, short (a few words). |
| `appeals` | **One appeal per tab** — one per bundle from the split, in bundle order (A = ①), or exactly 1 when the keywords did not split · **appeals** (소구 · reasons to buy), each written as **`<fact> · <benefit>`**, short (20 characters at most · e.g. "플립 스트로 · 한 손으로 바로", "887ml · 한 번 담아 오래") — it is shown on the direction tab and the summary. The fact must be in the product information; its full wording and source go in the direction's `evidence.fact`. Each appeal is what its bundle's keywords search — never a product strength the keywords do not show. |

#### Banner directions (one intent group per round · copy and visual points as one set)

A direction is **one banner idea** for the chosen intent group (tab A = group 1 · B = 2 · C = 3): a headline and a picture
that work together.

1. **Write 2 options** — each option in two steps: first its **4 strategy lines** (Option strategy below ·
   the last is the visual direction), then the set — a copy (`copy.main` · `copy.sub` · `copy.cta`) and its 3 visual
   points (Writing brief · Copy rules · Visual points below), reflecting those lines. The two differ in copy type and
   tone · both from the group's appeal and evidence.
2. **Show them** (SKILL.md) as markdown, every option in full, ending with the choice list:

   → The message: `references/messages.md` · **5 카피 생성** (in this format).

   - Choice list and card: each option is its **main copy** (the headline), with its type · tone as the description;
     the option headings above keep the type · tone.

   - Heading = the option's copy type · tone only, in these names (the page tags use the same) — never a made-up name:

     | report language | copy type | tone |
     |---|---|---|
     | kr | 정보형 · 감성형 · 문제 해결형 · 후킹형 | 공식적·전문적 · 트렌디·젊음 · 감성적·공감 · 직접적·임팩트 |
     | jp | 情報型 · 感性型 · 課題解決型 · フック型 | フォーマル・専門的 · トレンディ・若々しい · 感性的・共感 · ダイレクト・インパクト |
     | us | Informational · Emotional · Problem-solving · Hook | Formal · expert · Trendy · young · Warm · empathetic · Direct · punchy |
   - Always end with the choice list — never a bare question.
3. **⏸ Card** `광고 배너에 사용할 카피를 선택하세요.` — the same choice list: each option's main copy as its label, type · tone as
   its description · 추가 생성하기 with 「카피 유형과 톤을 골라 1개 더 만들어요」.
   - `추가 생성하기` → ⏸ one card, two questions: `카피 유형` (the 4 types) · `톤` (the 4 tones) — a type · tone not shown
     yet first with (추천) → **1 more set** in that type · tone (one draft at a time) → show every option so
     far, numbered (earlier numbers kept), with the same choice list → card again.
   - The card holds 4 options at most: the 3 newest + `추가 생성하기` · the chat list says the others can be picked by
     typing their number.
   - The type · tone message, assembled (the card after it, same two questions · (추천) on a type · tone not used yet):

     → The message: `references/messages.md` · **5-1 추가 생성하기 · 유형 · 톤** (in this format).
4. **After the pick** — keep the picked set's copy and visual points **as shown** (do not rewrite them) — that set is
   used for all three images. Then the **banner setting** stop (below), then `concept` · `point` · `evidence` · `product_mode` · `layout` · `why` · `title` · `ratios` (from the banner setting).
   The picture shows what words cannot; never describe in words what the image already shows.
5. Add it to banner.json as the tab's first draft (no `key`) → Step 8.

**Banner setting (stop here · skip it when the user already named the ratio or where the banner runs)** — after the pick.
⏸ one card, one question (**one pick** · the four ratios, 1:1 with (추천)):

→ The message: `references/messages.md` · **6 배너 설정** (in this format).

- More drafts — for this group or another — come from ⑤ 「추가로 만들기」 (same steps · a new tab, or `key` `A2` … in an existing one).
- If the user named an appeal, a copy type or tone, or a style in the request, follow it.
- **Edits keep the flow** — the user may change wording at any time:
  - While choosing (before the page) → change that option only → show the changed option and the choice list again → card.
  - After the page → change banner.json (only what was asked) → Step 8 → republish the same page → ⑤ card. If that draft
    has images, say in one line they show the old copy and a new image needs 「이미지 만들어 보기」.

| Field | What to write |
|---|---|
| `appeal` | The number of this direction's appeal in `appeals` · tab A = 1, B = 2, C = 3 · a version (`A2`) takes its tab's number |
| `ratios` | The sizes of this direction: any of `1:1` · `4:5` · `9:16` · `1.91:1` · default `["1:1"]` · one prompt per ratio |
| `evidence` | Why this appeal fits: `segment` (from the segment's description · fit — required) · `fact` (the product fact — required) · the page's keyword table shows every keyword of this tab's intent group (code) |
| `concept` | The picture in one line (e.g. "Product floating over ice shards, mint-to-lavender gradient") |
| `strategy` | The option's 4 strategy lines (Option strategy below · copy type selection · core emotion / need · core selling point · visual direction) · not shown on the page |
| `visual_points` | Exactly 3 sentences — see below · the same for all three images |
| `title` | A short name for the direction (e.g. "One message: stays cold") |
| `point` | 핵심 소구점 · the rule in `segment.md` (핵심 소구점) (one line · 60 characters · required). |
| `why` | Not shown on the page — your own check. One or two sentences: which of the segment's motives or keywords this picture answers · **say only what the data shows**: cite the segment's keywords when they back it; when they do not, say so plainly (e.g. "comes for the straw · no search evidence for cold retention in this segment") — never cite a keyword with no volume as the segment's interest |
| `product_mode` | `photo` (the product photo is used as is) or `scene` (the product is rendered inside a new scene) |
| `layout` | `preset` = where the text block sits: `left` · `right` · `top` · `bottom` · `center` |

##### Visual points (3 sentences · the picture half of the set)

Same rule as the banner copy prompt (`mainCopy` = `copy.main` · `copyType` = `copy_type` · `tone` = `tone`):

- **visualPoints** — Exactly 3 sentences. Visualize through an original metaphor that connects the segment's life/struggle/motivation to the core concept of mainCopy. Not a thumbnail that shows the product directly — the goal is an ad scene that twists or personifies this person's story so story and wit come through.
  The starting point of the metaphor must always be [the segment's life/struggle] + [the core concept of mainCopy]. Metaphors unrelated to the segment are forbidden.
  · **Sentence 1** — The core metaphor that connects the segment's life/struggle to mainCopy. Pick one of analogy/personification/exaggeration/contrast and deliver it in one sentence. Vary the direction of the metaphor by copyType:
    · Informational: Visualize the criteria the segment cares about as numbers/facts, impressively or with humor.
    · Emotional: Express the segment's emotion or moment poetically or sensorially.
    · Problem-solving: Symbolize the contrast or turning point between the segment's struggle and the resolution.
    · Hooking: Twist the segment's stereotypes or daily life into an unexpected scene. The instant reaction should be "Wait, what?"
  · **Sentence 2** — The concrete scene that brings that metaphor to life (subjects, situation, composition).
  · **Sentence 3** — Color, atmosphere, emotional tone. Tune it to the chosen tone:
    · Formal / professional: Refined composition, calm palette, restrained direction.
    · Trendy / youthful: Bright, lively palette, dynamic composition.
    · Emotional / empathic: Warm, soft palette, natural lighting.
    · Direct / high-impact: Strong contrast, bold composition, intense colors.
  ※ Do not invent ingredients, scents, efficacies, or colors that are not in the product information.
  ※ The concept of "search" must never be used as visual material. Scenes, emotions, situations, or metaphors evoked by search are also forbidden.

- Write each sentence as a full sentence in the report language (e.g. "…순간을 연출합니다." · "…장면입니다." · "…표현합니다.") — the page shows them as they are.
- They go into the image prompt **as they are**, in priority order (#1 the most important) — the picture comes only from
  them. Text position and safe zones are added by code — do not write them here.
- Write what to show, never "no …" — there is no negative prompt (e.g. "a dry matte surface", not "no condensation").
- Nothing here is printed on the banner.

##### Rules for the directions

- **Differentiation** — tabs differ in their appeal; versions of one appeal (`A2` …) differ in style (subject ·
  background · text position · Banner craft guide · Choosing the directions). Code checks: one tab per bundle (1 when not
  split) with appeals ①②③ in order · two directions on the same appeal
  never share the same scene (visual point 2) · `ratios` from the four sizes.
- A face only when the picture needs it and the segment supports it — the person is fictional and set from the
  segment's name, search pattern and keywords, never from a guess beyond them.

##### Copy (the words half of the set)

Choose **one copy type** and **one tone** per direction (`copy_type` · `tone`) and say why in `type_why`. Directions may
use different types and tones. If the user named a type or tone, use it.

| Copy type | `copy_type` | Tone | `tone` |
|---|---|---|---|
| Informational | `informational` | Formal · expert | `formal` |
| Emotional | `emotional` | Trendy · young | `trendy` |
| Problem-solving | `problem_solving` | Emotional · empathetic | `emotional_tone` |
| Hook | `hooking` | Direct · impactful | `direct` |

###### Option strategy (banner strategy prompt · as is · one per option, before its copy)

`{{target_market}}` = `gl` · `{{segment_name}}` = the chosen segment · type · tone hint = the option's copy type · tone.
Write the 4 lines into the option's `strategy` (in the report language) — the copy and visual points must reflect them.

Reflect the consumer behavior, culture, and visual codes of the `{{target_market}}` market (kr/jp/us) in your analysis.

| Market Code | Consumer Behavior Characteristics |
|---|---|
| `kr` | Trend-sensitive, instant SNS sharing, pursues practicality and value simultaneously |
| `jp` | Trusts detail, accuracy, and quality; prefers calm, restrained tone |
| `us` | Direct self-expression, emphasizes personal values and lifestyle |

Analyze each of the four points below in **one sentence**. You must factor in the consumer behavior of the (`{{target_market}}`) market, but do not use search keywords themselves directly as visual metaphors.

1. **Copy type selection**: Among informational / emotional / problem-solving / hooking, which type best fits this market-segment-product combination, with the reasoning
2. **Core emotion / need**: The emotion and core need this person — as described by the segment name — is looking for in the product
3. **Core selling point**: The product strength this audience will respond to (use only facts stated in the product information)
4. **Visual direction**: An original visual hint that stops the segment's scroll (avoid clichés; connect to product and brand information)

###### Writing brief (banner copy prompt · as is)

You are a seasoned ad banner copywriter. Write copy and visuals that stop the segment's scroll on search and display banners.

Segment link: Start from "{{segment_name}}"'s struggle/situation and apply the type-specific technique below.
Segment link: Decide how to speak to "{{segment_name}}" based on the tone-specific positioning below.

**Diversity Requirement** — `{{draft_index}}` of `{{total_drafts}}` = this option's number among the options shown so far.
This is draft {{draft_index}} of {{total_drafts}}. Its starting point, hook, and mode of expression must be fundamentally different from the other drafts. Near-duplicate copy that swaps just one word in the same sentence is strictly forbidden.

**Main copies already generated** = every `copy.main` already in this tab and in the options shown so far — approach
from a completely different angle.

**Diversity** — This is draft `{{draft_index}}` of `{{total_drafts}}` — take a completely different visual direction from the other drafts. (e.g., draft 1 = everyday-use scene, draft 2 = product detail / ingredient focus, draft 3 = emotional / psychological close-up.)

###### Copy rules (banner copy prompt · as is)

Same rules as the banner copy prompt — `mainCopy` = `copy.main` · `subCopy` = `copy.sub` · `ctaText` = `copy.cta` ·
`{{segment_name}}` = the chosen segment · `copyType` · `tone` = `copy_type` · `tone`. Code rejects lines over the limits and
adds the arrow to the CTA.

**Per-copy-type writing guide**

- **Informational** — Start with verifiable facts: numbers, ingredients, certifications, duration. Bake specific data into the copy ("contains X%", "#1 for N years running"). Forbidden: overuse of abstract adjectives like "great / best / perfect"; sentences opening with emotional language. Sentence structure: [a fact/data point that directly answers {{segment_name}}'s concern] + [product name or core feature].
- **Emotional** — No product description. The consumer is the protagonist. Use feeling- and mood-centric phrasing: "Your ...", "That moment", "The feeling of ...". Forbidden: mentions of ingredients, numbers, or features; sentences where the product is the subject. Sentence structure: [the specific emotion of the moment {{segment_name}} needs this product] → [the brand understands that emotion].
- **Problem-solving** — Must open by raising the problem. Use forms like "If you're struggling with ..." or "Are you still ...?". The product appears only as the answer. Forbidden: listing product advantages without naming the problem. Sentence structure: [name {{segment_name}}'s pain directly] → [product is the answer].
- **Hooking** — Use paradox, reversal, shocking numbers, or taboo words. The first word should already be unexpected. Forbidden: clichés like "right now", "the best", "a special experience". Sentence structure: [a hook that {{segment_name}} would find unexpected] → [tie back to the product].

**Per-tone writing guide**

- **Formal / professional** — Written register. Use forms like "We are pleased to..." / honorifics. Forbidden: colloquialisms, contractions, exclamations. Feel: trust, authority, refinement. Positioning: The brand speaking to {{segment_name}} as an expert conveying trust.
- **Trendy / youthful** — Conversational register. Short rhythm. Use "right?", "you know". Contractions and neologisms allowed. Forbidden: long expository sentences, stiff nominalization. Feel: Gen-Z sensibility — light but never tacky. Positioning: The brand speaking at eye level with {{segment_name}}, closing the empathy gap.
- **Emotional / empathic** — Speak directly to the listener: "you", "we". Poetic phrasing, onomatopoeia, and mimetic words OK. Forbidden: direct imperatives, blatant CTAs. Feel: soft and warm. Positioning: The brand understanding {{segment_name}}'s emotion first and resonating with it before naturally bridging to the product.
- **Direct / high-impact** — Imperative and declarative. "Do this." / "It is...". Verb-driven. Minimal modifiers. Forbidden: soft hedging, long explanations. Feel: no filler, only the essential. Positioning: The brand giving {{segment_name}} a clear answer and prompting immediate action.

**Output rules (copy lines)**

- **mainCopy** — Up to 20 characters including spaces (in the language of the {{target_market}} market). Generic phrasing that could be used for any product (e.g., "Your choice", "Experience it now", "A new beginning") is strictly forbidden.
  Start from a different point depending on the chosen copyType:
  · Informational: Respond with verifiable facts/numbers grounded in the criteria this segment cares about. The evidence this person was looking for must be in the copy.
  · Emotional: Start from an emotion or moment this segment resonates with. No product description.
  · Problem-solving: Open with this segment's struggle or pain situation. Must take the form of a problem statement.
  · Hooking: Twist this segment's stereotypes, expectations, or daily life into an unexpected paradox or reversal. The starting point of the hook must be this person's situation.
- **subCopy** — Up to 30 characters including spaces. Complement mainCopy from a different angle. Saying the same thing differently is forbidden.
  Play a different role depending on the chosen copyType:
  · Informational: Back up mainCopy with additional evidence or numbers.
  · Emotional: Expand the emotion, or connect it to a message that the brand empathizes.
  · Problem-solving: In one sentence, show that the product is the answer to that struggle.
  · Hooking: Release the hook's tension and bridge naturally to the product.
- **ctaText** — Up to 10 characters including spaces. For the banner button. The next action that naturally closes out the copy flow (mainCopy → subCopy).
  Informational · Problem-solving → "Check / Learn more" family / Emotional → "Experience / Begin" family / Hooking → a short, strong line.

#### Facts behind the copy (`facts`)

For every factual claim in the copy (a feature, a number, "reviews say …"), add `{"claim", "basis", "status"}`:
`basis` = where it comes from (product page · reviews on the page · user input), `status` = `pass` when the source states it
directly, `check` when it needs the advertiser to confirm (e.g. a review quote). List the claims marked `check` in the Step 9 chat summary so the advertiser confirms them.

### Step 7b — Product look, references and design guide (`banner.json` part 2)

Each direction already has its idea and picture — `concept` and `visual_points` (Step 7a). Code builds the English image
prompt from them in a fixed structure; you write only the product, reference and design fields below. Look at the
product photo and any reference images first (Read tool).

| Prompt part | From |
|---|---|
| Product | "Image 1 is the product" + `product_desc` (`product_mode`: photo = keep the photo as is · scene = render the same product in the scene) |
| Reference style | `reference_style` (only if references were given) |
| Picture | the 3 `visual_points` in priority order + one safety line (any person is fictional) |
| Layout | size · `layout.preset` · safe zone (4:5 12% · 9:16 10% · others 8%) · story interface |
| Text | code: the exact copy, order, size hierarchy by length, legible sans-serif, no clipping, logo space, no other text |

#### Product

- `product_desc` (English, 3–4 sentences) — describe the product with extreme precision so an image model can recreate it:
  overall shape and silhouette, every colour (specific names like "pearl white", "matte forest green"), material and surface
  (glossy · matte · metallic), visible text or branding, container type, size impression, distinctive details. Without a
  photo, describe only what the product information states.
- `product_look` (report language, short) — the same in a few words for the report (e.g. "cream body · coral lid · straw up").

#### Reference images (only if the user gave them)

- `reference_style` (English, 3–4 sentences) — what to follow from all references together: composition and layout
  (subject placement, framing, negative space, depth), dominant and accent colours, lighting (direction, quality,
  temperature), mood and photographic style (editorial · lifestyle · commercial · minimal), depth of field.
- `reference_note` (report language, one line) — what was taken from the references.
- Leave both `""` when there are none.

#### Design guide (`design`)

- `colors` — the **brand colours** for the page mock-up only (they are **not** in the prompts) · 2–4 colours with `name`,
  `hex` (`#RRGGBB`), `role` and `use` (report language). Roles `text` and `button` are required; `sub` and `background`
  are optional. Take approximate values from the product and brand (dark tones with strong contrast).
- `donts` — 3–6 items in the report language: unconfirmed numbers, superlatives, price or discount without a confirmed
  benefit, other brands, and any product-specific visual to avoid (e.g. "water droplets on the tumbler").

### Step 7c — Write `banner.json`

Write `$WORKDIR/banner.json` — **parts 1 and 2 are one file**.

#### Output format — part 1 · strategy and directions

```json
{
  "segment": 4, "insight": "…", "need": "…", "message": "…", "appeals": ["…", "…", "…"],
  "directions": [
    {
      "appeal": 1, "evidence": {"segment": "…", "fact": "…"},
      "strategy": ["…", "…", "…", "…"], "concept": "…", "visual_points": ["…", "…", "…"],
      "title": "…", "why": "…",
      "product_mode": "photo", "layout": {"preset": "bottom"},
      "copy_type": "informational", "tone": "direct", "type_why": "…",
      "copy": {"main": "…", "sub": "…", "cta": "…"}
    },
    {"appeal": 2, "layout": {"preset": "left"}, "…": "…"}
  ],
  "facts": [{"claim": "…", "basis": "…", "status": "pass"}]
}
```

- `segment` — the segment number picked in Step 6 (`ba_build.py select --id`).
- `appeals` — one short line per intent group, in group order (all groups, even those without a tab yet).
- `directions` — only the tabs made so far. Another intent group later (⑤) **adds** its draft; more drafts of a tab are
  appended with `key` `A2` (`B2` …) and show inside the tab as 시안 2 · 3.

#### Output format — part 2 · product and design

```json
{
  "product_desc": "…", "product_look": "…",
  "reference_style": "", "reference_note": "",
  "design": {
    "colors": [
      {"name": "Ice Mint", "hex": "#C7DADA", "role": "background", "use": "…"},
      {"name": "Deep Navy", "hex": "#17323A", "role": "text", "use": "…"},
      {"name": "Deep Navy", "hex": "#17323A", "role": "button", "use": "…"},
      {"name": "Slate", "hex": "#2C4A54", "role": "sub", "use": "…"}
    ],
    "donts": ["…", "…"]
  }
}
```

### Step 8 — Render

```bash
OUT="$WORKDIR/ad-banner.html"
python3 "$R/render_report.py" --data "$WORKDIR/data.json" --banner "$WORKDIR"/banner*.json --out "$OUT"
```

- **One page for every segment.** Each segment has its own file (`banner.json` for the first · `banner_<id>.json` after),
  each with `"segment": <id>`; pass them all — the page shows a 타겟 세그먼트 dropdown (as in search-ad), the newest first.

- exit 3 = review failed. It lists each problem (`방향 B · copy.main · 23/20 · …`, a missing field, two directions that are too alike …).
  **Fix only the listed fields** in banner.json and render again. Shorten copy by cutting words, not the meaning.
- On success it writes one HTML page (the banner prompt builder). It finds the product photo through `image_file` in
  `product.json` (or `product_image.*`) next to data.json and puts it inside the page.
- claude.ai: publish the HTML as an Artifact. Claude Code / Desktop: give the HTML path.
- **Then always** Step 9 summary → ⑤ card, in the same turn. A turn never ends on the page link (the render prints this reminder).

#### ⑤ Next step (stop here · every time after the page)

Send the Step 9 summary first, then **one card**: `다음으로 뭘 할까요? (<세그먼트>)`

| Option | Then |
|---|---|
| 추가로 만들기 (추천) | intent group card with **every** intent group and its state — `아직 없음` (a new tab · listed first · (추천)) or `시안 n개` (one more draft in that tab) → 2 options · copy + visual points (for an existing tab: types · tones it has not used · a scene not used yet) → pick (or 추가 생성하기) → banner setting → add (new tab · no `key`) or append (`A2` …) → Step 8 → republish the **same** page |
| 다른 세그먼트로 만들기 | Step 6 (pick card with only the segments not on the page yet → more keywords → intent groups) → select → intent group card → Step 7 (`banner_<id>.json` with `"segment": <id>`) → Step 8 with every banner file → republish the **same** page (the dropdown gains the segment) |
| 이미지 만들어 보기 (지금 버전 · 비율) — **only when this conversation has an image tool and you can save its output as a file** | Make the images (below) |
| 여기까지 할게요 | the wrap-up (Step 9 · When the user stops) · no card after |

Card labels and descriptions: `messages.md` · 7 — never tab letters (A · B) or keys (A2) in the chat or the card; use the intent group names.

The chat list, assembled (after the Step 9 summary · the card after it, same options · leave out option 3 without an image tool):

→ The message: `references/messages.md` · **7 다음 단계** (in this format).

#### Make the images (⑤ 「이미지 만들어 보기」 or a direct request after the page)

You judge whether this conversation can make images — an image tool in your tool list (a built-in image generator or a
connected image MCP) **and** a way to get the result as a file in `$WORKDIR`. Both missing or unsure → leave the option out
of ⑤. A direct request ("이미지 만들어줘") runs the same steps.

**Before step 1 · only when there is no product photo** (no `product_image.*` in `$WORKDIR`) — ask once (⏸ one card):
→ The message: `references/messages.md` · **8 이미지 만들기 전 · 제품 사진** (in this format).
- Uploaded → copy it as `product_image.<ext>` · set `image_file` in product.json · look at it and rewrite `product_desc`
  · **render again (Step 8)** so the page's prompt carries the photo line — then step 1 uses that new prompt.
- 이대로 만들기 → go on without a photo. Do not ask again in this conversation.

Do **all five** — making the image is not the end:

1. **Three images** — the version and ratio asked (one card if several are open · default: the one on screen), made in
   one go: the same copy and visual points, a different interpretation (conservative · balanced · creative) and
   text design each (code) so the three pictures come out different. Get the three prompts from code — never write your own:
   ```bash
   python3 "$SKILL_DIR/_shared/render/render_report.py" --data "$WORKDIR/data.json" --banner "$WORKDIR/banner.json" --out "$WORKDIR/ad-banner.html" --prompts <key> <ratio>
   ```
   It prints `=== 1 ===` · `=== 2 ===` · `=== 3 ===` (the same text as the page's 「프롬프트 보기」 이미지 1 · 2 · 3). Give the
   tool each prompt **exactly as printed** — do not rewrite, shorten, translate or add to it. Attach the product photo and
   references if the tool takes images. Make each image as a **new generation** — never as an edit of the previous one
   (some tools reuse the last image in the same chat).
2. **Save** them as `$WORKDIR/generated_<key>_<ratio, : → x>_<1|2|3>.png` (e.g. `generated_A_1x1_1.png`).
3. **Record** them in that direction of banner.json in prompt order: `"images": {"1:1": ["generated_A_1x1_1.png",
   "generated_A_1x1_2.png", "generated_A_1x1_3.png"]}` (the ratio must be in its `ratios` · `null` for one that failed).
4. **Render again** (Step 8) and republish the **same** page — the preview shows image 1 with the three as thumbnails below.
5. **Tell the user** the page now shows them, and in one line where the originals are: 「원본 이미지는
   `generated_<key>_<ratio>_1~3.png` (<width>×<height>)로 저장했어요. 광고에는 원본을 쓰세요. 페이지에는 가볍게 줄인 사본을
   넣었어요.」 Then ⑤ again.
   The render puts a reduced copy in the page (800px · JPEG · needs Pillow); if it prints ⚠ (no Pillow · the original went
   in), add one line: 「이미지를 줄이지 못해 원본을 넣었어요. 페이지가 커서 미리보기가 느리거나 안 열릴 수 있어요.」

- Cannot get the image as a file (some hosts show it only in the chat) → say in one line that it is not on the page and why
  — **never stop silently** — and point to 엑셀 다운로드 · 프롬프트 보기.
- The image was made with the copy at that time; later copy changes need a new image.

### Step 9 — Chat summary

In the language the user wrote in, briefly:

- The segment used · the tabs (one line each: group · title · main copy · drafts) · the intent groups without a tab yet
- Claims to confirm (`facts` with `check`) · one line each
- How many prompts (each version × its ratios × 3 · image 1 · 2 · 3 differ in interpretation and text design) and how to use them: attach the product photo (and references) in the image tool,
  paste the prompt per size, then check the text letter by letter
- Where the page is (artifact link or HTML path) · to change copy, ask in chat (you edit banner.json and render again) · 엑셀 다운로드 gives every prompt in one sheet
- The number of MCP calls made (state cost only if confirmed)

#### When the user stops (여기까지 할게요)

A few lines in the chat language — no card after this: the pages made (segment · directions with their appeals · link or
path) · how to pick up later (e.g. "<세그먼트>로 소구 하나 더 만들어줘", "다른 세그먼트로도 만들어줘").
