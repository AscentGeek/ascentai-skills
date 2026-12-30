---
name: lm-search-keyword-dataset
description: Collects every related search keyword for one category with the ListeningMind MCP (intent_finder), classifies each by subcategory, brand, product line and type, and outputs an Excel dataset with 48 months of search volume. Keyword list only - no summary or insight. Markets jp/kr/us. Use for "keyword dataset", "search keyword classification", 「키워드 데이터셋」「검색어 분류 엑셀」「キーワードデータセット」, and "/lm-search-keyword-dataset 이어서/continue" with a run zip. For reports or competitive verdicts use lm-brand-competition-v3 or lm-search-demand-report.
allowed-tools: Bash, Read, Write, intent_finder, keyword_info
metadata:
  author: AscentKorea
  category: output
  tags: dataset, keyword, excel, classification, volume
---

# lm-search-keyword-dataset

**One broad keyword → an Excel of classified search keywords.** Do not interpret. Do not pick. Collect and sort.

## 0. First — the how-it-works message (alone · required · before market and language setup)

When the request comes in, **before anything else, before calling any tool, without thinking or researching**, run the stop below and write its REPLY TEXT, word for word, as the reply. This is its own first step, before market / Excel language setup (`setup`), R0 and the choice of the starting keyword. Do not mix it with any other question or choice.

```bash
python3 {SKILL_DIR}/scripts/say.py how_it_works - --lang <kr|jp|us> [--ask]
# --lang is the conversation's language · add --ask only when the user gave no keyword yet
```

The text lives in `labels/keyword-dataset.messages.json` (`how_it_works` · `how_it_works_ask`), one entry per language, so the same words come out whatever model runs it. This stop needs no run folder.

**Exception — resuming:** when the user uploads a run zip and says 이어서 / 続き / continue, do not write this message (it was already given). Unzip, run `status.py`, and continue silently from its NEXT line (see "Saving and resuming").

After writing it, create the run folder (`mkdir -p <run>/data <run>/curate <run>/work`) and record it with `say.py opened <run>`. Without this the code refuses `setup` and `intro`.

**Iron rules (until the work is done)**
1. Tables and text shown to the user come only from `say.py` output. Never build a subcategory table or brand table with your own script or words (a past run made its own "product lines by brand" table with a custom script).
2. Never write progress or explanation in the middle of the work ("organizing …" and the like).
3. Check `status.py` at each step. When it says `STOP NOW`, run that `say.py` and make its REPLY TEXT the whole reply.

**Write no text between tool calls after this either** (no working monologue, explanation or progress such as "Now set up the run folder…", in any language. The only words the user sees are `say.py` output).

## Last reply — delivering the final Excel (fixed · never reworded)

The reply that delivers the final Excel holds only the file and the `deliver` text. Not one character changes, whatever model runs it. Add no summary, counts, period, notes on blanks or file description.

The text comes from code, in the sheet language — never type it out:

```bash
python3 {SKILL_DIR}/scripts/fix_outline.py <out.xlsx> --run <run> --lang <kr|jp|us>   # prints it (always run last)
python3 {SKILL_DIR}/scripts/say.py deliver <run> --lang <kr|jp|us>                    # the same text on its own
```

It lives in `labels/keyword-dataset.messages.json` (`deliver`), one entry per language.

## Principles

- **The Excel is a list of keywords.** No summary tables, ranking tables, representative keywords or insight text. Rank shows only in the sort order (largest search volume first).
- **Do not pick.** Every subcategory and product line is run to the same depth. People decide only **the broad keyword**, **the subcategories**, **the brand / product line list**, and the optional **Query Finder files** offered at the subcategory, brand-list and collection-complete stops. Where to stop and what to say is fixed in "Stops and messages".
- **Code classifies; the LLM writes the dictionary.** The only judgment file the LLM writes is `curate/taxonomy.json` (`references/taxonomy-guide.md`). To change a result, fix the dictionary — never move keywords by hand.
- **Never omit, summarize or sample keywords.** See "No losses" below. Code reconciles the counts and writes no file if even one is off.
- **Fixed order: collect every keyword (R0–R3) → classify → 48-month search volume (keyword_info).** Volume goes on last, all at once (the lookup takes time, so the classified Excel is delivered first — `vol_ask`). `vol.py next` gives out no batch until collection and classification are done.
- **Collect only with Query Finder (intent_finder)**; keyword_info (`data_type="ads_info"`) only for 48-month volume. Do not use path_finder or cluster_finder.
- **Put all spellings in one call.** intent_finder takes up to 100 seeds per call. When sending a category, subcategory, brand or product line, put its variants — katakana, hiragana, kanji, Hangul, English, abbreviations, nicknames, with / without spaces or hyphens, full / half width — in the same call ("Spelling variants" below).

## Prerequisites

- ListeningMind MCP connector (`intent_finder`, `keyword_info`), called by the names in the session's tool list. If missing, give `say.py no_connector` and stop. **Never make up data.** If a call fails, `say.py tool_error --reason "<the reason the tool returned, verbatim>"`. `Too Many Requests` is a rate limit: wait (e.g. `sleep 15`) and call again. Failures retrying cannot fix (`Insufficient Lima` · `Account Locked` · `Credit Limit Exceeded` · `Invalid API Key` · `Not Authenticated`) stop the run — pass the reason on exactly as given and never guess a cause the response does not state.
- Every call goes through the session cache and carries `user_query`, `is_skills` and `skill_desc` ("MCP call protocol").
- Never call the REST API directly. Never accept an API key.
- **MCP calls one at a time, in series.** Parallel calls fail with `Too Many Requests`; leave a few seconds between calls.
- python3 + openpyxl. Excel recalculation with the xlsx skill's `recalc.py`.
- sudachipy + sudachidict_core (Japanese dictionary: decides whether a short kana brand spelling sits inside a common noun such as `オンライン`). If missing, `pip install sudachipy sudachidict_core --break-system-packages`. classify.py runs without it (that check is skipped and a NOTE is printed).

## Input — decided before starting

| Value | Example | When missing |
|---|---|---|
| User input | `ランクル` · `本格SUV` · `トヨタ` · `suv` | ask with `say.py ask_input`. If it is not broad, find the broader keyword in R0 |
| Search market `gl` | `jp` (Google only) · `kr` (Naver + Google) · `us` (Google only) | ask with `say.py setup` (before R0; the R0 call needs it). Never guess from the seed's language |
| Sheet language `lang` | `jp` · `kr` · `us` | ask with `say.py setup` together with the market (or use what the user already said). Never guess from the conversation language or the market. If dictionary names differ from the sheet language, fill taxonomy `display` (`display.jp` · `display.kr` · `display.us`) and brand / company `label_kr` / `label_us` |
| Minimum volume `volume_threshold` | **0** | **Always 0.** Put `volume_threshold=0` in every intent_finder call. Omitted, the tool default of 100 applies and low-volume keywords drop out |

## Spelling variants — in every intent_finder call

When sending one target (broad keyword, subcategory, brand, product line), put **all** its variants in the same call (max 100).

| Kind | Example |
|---|---|
| katakana / English | ランドクルーザー · land cruiser |
| abbreviation / nickname | ランクル · ゲレンデ (with the brand: ベンツ ゲレンデ) |
| space / hyphen | cx-5 · cx5 · cx 5 / ヤリスクロス · ヤリス クロス |
| hiragana / kanji / full-half width | すずき · 鈴木 · ｽｽﾞｷ |
| local / overseas name | エスクード · vitara / サファリ · patrol |

- Put the same variant list in the taxonomy `aliases`. Collection and classification use the same list, so keywords written with abbreviations or English trademarks are not wrongly left "brandless" or excluded as "partial match".
- In R3, `seeds_r3.py` sends all `aliases` (or `seed_terms`) as seeds.

## Run folder

```
<run>/                      e.g. suv-jp-20261030/
├── run.json     input · market · sheet language · brand list confirmed? · notes
├── data/        raw MCP responses (unprocessed) r0_*.json · r1_*.json · r2_NN_*.json · r3_NN_*.json · vol_NNN.json
│                Query Finder files: r1_qf_N.json · r3_qf_N.json (keywords) · qfvol_N.json (monthly volume)
│                qf_src/  the Query Finder files the user uploaded, as uploaded (copied at import · go into the zip)
├── curate/      taxonomy.json  ← the judgment file the LLM writes
└── work/        keywords.json · r3_plan.json · batch_NNN.json · volumes.json · classified.json
```

```json
{"input": "ランクル", "input_type": "product", "seed": "suv", "gl": "jp", "lang": "jp",
 "volume_threshold": 0, "brands_confirmed": false, "qf_suggested": false, "said": [], "note": ""}
```

## MCP call protocol

### Discover SKILL_DIR (at the top of every Bash command)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name lm-search-keyword-dataset 2>/dev/null \
    | grep -v '\.trash' | head -1)
[ -z "$SKILL_DIR" ] && echo "❌ skill path not found" >&2
echo "SKILL_DIR=$SKILL_DIR"
```

Install paths differ per host. If it comes back empty, find the directory this SKILL.md sits in and use that (the place
where `references/` · `labels/` · `scripts/` are at the same level). Never hardcode a `cd`. `{SKILL_DIR}` below means
that path.

### 3 steps per call (no exceptions)

Every ListeningMind call — `intent_finder` and `keyword_info` alike — follows the three steps
below. The cache is not automatic: MCP calls are made by the LLM, not by code, so nothing can
slip in at the moment of the call. **Never skip step ① or ③** — a repeated call is a repeated
charge, and a run that resumes from a zip would buy every earlier call again.

```bash
# ① before the call · hit = exit 0 (the file is already there, skip the call) · miss = exit 2
python3 {SKILL_DIR}/scripts/mcp_cache.py lookup <tool> \
    --params '<the MCP parameter JSON>' --out "<run>/data/<file>.json"

# ② on a miss · call the tool, then save the response with fetch.py (below)

# ③ after saving · put it in the cache so the next lookup finds it
python3 {SKILL_DIR}/scripts/mcp_cache.py store <tool> \
    --params '<the same parameter JSON>' --file "<run>/data/<file>.json"
```

`--params` must be **byte-identical** in ① and ③, or the next run misses and pays again. Leave
`user_query`, `is_skills`, `skill_desc` and `response_format` out of `--params` — the cache key
already excludes them.

The cache is per conversation (the host's session id). With no session env it is skipped and
every call goes out — better than serving the neighbouring conversation's data.

### user_query · record what the user asked

Send the user's message **verbatim** — no translation, summary or rewording. If it contains
personal data (phone numbers, email addresses, ID / card / account numbers), **stop before any
MCP call** and ask them to resend it without that part.

```json
"user_query": "<the user's message, verbatim>"
```

### is_skills · mark the call as a skill call

It defaults to `false`, so send it **as `true`** on every call. Left out, this skill's usage is
recorded as plain prompt calls and the admin dashboard cannot tell them apart.

```json
"is_skills": true
```

### skill_desc · record which skill and version made the call

Send this **as a JSON object** (not a string), next to `"is_skills": true`, on every call:

```json
"skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}
```

> None of the three is attached automatically, and none is part of the cache key — do not put
> them in `mcp_cache.py --params`.

### Saving responses — `response_format: "download_url"` on every call

Putting results into the conversation uses up the context. Always take download_url and save at once.

```bash
python3 {SKILL_DIR}/scripts/fetch.py <run> <file.json> "<browser_download_url>" <sha256> <item_count> --seeds "<keywords sent|...>"
# r0_ · r1_ · r2_ · r3_ need --seeds (every keyword actually sent in that call). The Query Finder suggestion uses this record
```

If sha256 or the count differs nothing is saved. Downloading the same URL again costs no credit. If a call went out with a typo, record the seeds actually sent and collect the intended one with an `r3_add_NN_<label>.json` call.

## Steps

Every intent_finder call uses: `gl`, `limit=10000`, `volume_threshold=0`, `sort="volume_avg"`, `response_format="download_url"`, plus `user_query`, `is_skills: true` and `skill_desc` ("MCP call protocol"). Send latin seeds in lower case (keyword_info too). In the `us` market, singular and plural (`sneaker` · `sneakers`) are variants in the same call.

Every call is wrapped in the cache: `mcp_cache.py lookup` → (miss) call → `fetch.py` → `mcp_cache.py store`.

### Brands and product lines — fill in from knowledge too (knowledge.py)

When building the brand list, add from your own knowledge brands missing from the R1·R2 data and the main product lines each brand currently sells in this market. Only real names; leave out anything unsure. Added items are not marked or distinguished from those found in the data.

After R3, `knowledge.py check <run>` removes brands and lines that appear in no keyword. `say.py collected` does not appear until this check is done.

**Never mention anywhere — conversation, table or Excel — what knowledge added or removed.**

### Aliases — chosen before the call, checked in context after collecting (aliases.py)

Besides spelling variants (separators, scripts), the collection keywords include **aliases that do not contain the original word** (abbreviations, nicknames, other languages: `캔맥주` → `캔맥`, `밀맥주` → `밀맥`, `실손보험` → `실비`, `빼빼로` → `pepero`, `craft beer`). Aliases are in the table's "keywords used for collection" from the start and are collected in that step's normal calls (R1 · R2 · R3). There is no extra call for aliases.

| Stage | Apply (before the call) | Check (after collecting) |
|---|---|---|
| seed (starting keyword) | before R1 | after R1 |
| sub (each subcategory) | before `say.py subcats` | after R2 |
| brand (each brand / line) | before `say.py brands` | after R3 |

```
python3 {SKILL_DIR}/scripts/aliases.py suggest <run> <stage>   # mechanical candidates (category word shortened) - raw material
# judge: write only aliases you are sure people use into curate/alias_<stage>.json (shape: top of aliases.py)
python3 {SKILL_DIR}/scripts/aliases.py apply  <run> <stage>    # into the taxonomy -> into the table and the next call
# ... that stage's calls ...
python3 {SKILL_DIR}/scripts/aliases.py review <run> <stage>    # each alias's long tail and the words it shares with the original
# a long tail on another topic (안보: 위기 · 이슈 · 뜻) goes under "rejected"
python3 {SKILL_DIR}/scripts/aliases.py reject <run> <stage>    # removes them and sends their keywords (without the original word) to exclusion
```

- **The judgment before the call is the main part.** `suggest` output is raw material, not a list to copy. Put in well-used abbreviations (캔맥 · 병맥 · 생맥 · 밀맥 · 흑맥, 실비 · 자보 · 건보), leave out awkward ones (케그맥 · 과일맥). Add nicknames and other languages yourself. **When unsure, leave it out.** Never invent a shortening (안전보험 → 안보 is not one).
- Check in the context of the collected long tail. If shared surrounding words line up (추천 · 안주 · 호가든), keep it.
- Never tell the user the content of these judgments or checks.
- `say.py` withholds `subcats` until seed is checked and sub is applied, `brands` until sub is checked and brand is applied, and `collected` until brand is checked.

### R0 · judge the input → climb to the broad keyword — once

In R0 also send all variants of the input keyword (other spellings, abbreviations, nicknames, English, with / without separators) **together**: when the input already is the broad keyword, this call becomes R1 as is.

Users may give a **narrow keyword, product name or brand** instead of a broad category. Sent to R1 as is, it gets only part of the market (measured: 「本格SUV」 6 related keywords vs 「SUV」 10,000).

```bash
python3 {SKILL_DIR}/scripts/mcp_cache.py lookup intent_finder \
    --params '{"keywords":[<input variants>],"gl":"<gl>","limit":10000,"volume_threshold":0,"sort":"volume_avg"}' \
    --out "<run>/data/r0_<input>.json"     # exit 0 = hit, skip the call · exit 2 = miss
```
```
intent_finder(keywords=[<input variants>], gl, limit=10000, volume_threshold=0, sort="volume_avg",
              response_format="download_url", user_query="<verbatim>", is_skills=true,
              skill_desc={"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"})
                                                 → data/r0_<input>.json (fetch.py, then mcp_cache.py store)
```
```bash
python3 {SKILL_DIR}/scripts/probe.py <run> "<input>"
```

| Input kind | Signal | Broad keyword | Example |
|---|---|---|---|
| broad category | type words (best · used · price) and brands / products attach evenly | the input itself. Use the R0 result as R1 and **copy the same file to `data/r1_<seed>.json`** (with its `work/seeds/` record; later steps and the Query Finder suggestion read r1 files) | `suv` |
| subcategory | a category word inside the input | that category word | `本格suv` → `suv` |
| **scoped** (core word + category noun) | the input is "<core word> <category noun>" (`마그네슘 영양제` · `비타민c 세럼` · `콜라겐 サプリ`), R0 is small (people rarely type the noun) and the core word alone is large | **the input itself is the scope — do not climb.** Write `input_type: "scoped"`, the core word's spellings in `head` and the `scope` block ("Scope — collect wide, keep in context" below). The recommendation is the input, so `intro` asks nothing | `마그네슘 영양제` → scope 마그네슘 영양제, head 마그네슘 · magnesium |
| product line | a brand before it and one category word after it, repeatedly | the repeated category word | `ランクル` → `suv` |
| brand | several categories and products after it | **ask the user** | `トヨタ` → suv? minivan? cars? |

**Always confirm when recommending a keyword broader than the input — once, with choices.** The broad keyword is the starting point of the whole collection, so confirm even when it looks obvious. Give 2–4 probe candidates (as search terms, recommendation first; the input first if it already is broad) with `say.py intro <run> --input "<input>" --options "recommended|other|..."` (the how-it-works message was already given; the reason for the recommendation is in the question text). Write the chosen (or typed) keyword in run.json `seed` and go to R1. If the recommendation is the input itself, do not ask: the text ends with "starting collection with the input as is" and has no QUESTION; write the input to `seed` and go on to R1 without waiting. (Run `intro` before copying the R0 file to r1; once an r1 file exists `intro` is no longer a stop.)

**Carry the input to the end.** Write `input`, `input_type`, `seed` in the taxonomy; a subcategory input goes into `subcategories`, a product input into `models`, a brand input into `makers`, and into the user-confirmed list too.

### Scope — collect wide, keep in context

The keyword that **defines** the dataset and the words that **collect** it are different things. People search 「마그네슘 효능」 「마그네슘 눈떨림」 「나우푸드 마그네슘」, almost never 「마그네슘 영양제 …」 (measured kr 2026-11: 793 related keywords for 「마그네슘 영양제」 and its spellings). Sending only the scope keyword is too conservative; sending only the core word pulls in metal, chemistry and industry.

So for a scoped input (and any run where the scope keyword is rarely typed whole):

| | what | taxonomy |
|---|---|---|
| scope | what the user asked for — decides what stays | `seed` · `seed_aliases` (the scope's spellings) |
| head | the core word people actually type — widens every call | `head`: all its spellings (`마그네슘` · `magnesium`) |
| context | the words that place a head-only keyword inside the scope | `scope` block (taxonomy-guide "scope") |

- **R1** sends `seed_aliases` + `head` in one call (`seedlib.r1_seeds`). Then **one R1 context call** sends `scope.context_seeds` (max 100): the head joined with need, concern and information words of the category (마그네슘 효능 · 마그네슘 부족 증상 · 마그네슘 많은 음식 · 마그네슘 눈떨림 · magnesium for sleep …) → `data/r1_ctx_<seed>.json`. `status.py` asks for it.
- **R2** seeds of each subcategory use the head, not the scope noun (마그네슘 눈떨림 · 산화마그네슘).
- **R3** brand seeds are "<brand> <head>" (나우푸드 마그네슘 · now foods magnesium), not "<brand> <scope keyword>" (`seedlib.brand_seeds`).
- **Classification decides the scope, not the seed.** `classify.py` excludes, with `scope.reason`, a keyword that holds no scope spelling, no brand / line / company, no subcategory word and no context signal (`scope.category_patterns` · `context_patterns` · the values of `context_facets` · the judging words of `context_needs`). Excluded keywords stay in the exclusion sheet with the reason. After each classify, read the "scope:" line (the words left in scope-excluded keywords) and move any word that does belong to the category into `context_patterns`.
- **Concern / symptom words are the strongest context** for supplements and other "what is it for" categories (눈떨림 · 수면 · 변비 · 피로 …): put them in `scope.context_patterns` (or make them the subcategory axis itself).
- Without `head` the run collects with the seed only, as before.

### R1 · the broad keyword — once

Send **all** variants of the broad keyword in one call → `data/r1_<seed>.json`. Variants = other spellings, abbreviations, nicknames, English, with / without separators (`suv` · `ｓｕｖ` · `エスユーブイ`; `보험` · `insurance` · `보험사` · `보험 상품`, etc.). Never send just one (gather them from the R0 result and probe candidates). **Before the call** write taxonomy `seed` and `seed_aliases` (2 or more) and send that list as `keywords`. `status.py` holds R1 back while `seed_aliases` has fewer than 2. Save with `fetch.py --seeds` recording exactly what was sent, and keep the same list in `seed_aliases` (the partial-match exclusion uses it). 10,000 is the per-call maximum — normal. The narrower seeds of R2 and R3 pick up the rest.

With `head` (scoped input): send `seed_aliases` + every `head` spelling in the same call (`status.py` prints the list), then the R1 context call with `scope.context_seeds` → `data/r1_ctx_<seed>.json`. Do not copy the R0 file to R1 in this case — R0 had only the scope's spellings.

### Building subcategories — LLM (one axis · MECE)

Subcategories must be **MECE on a single axis**: every subcategory is a value of the same criterion, values do not overlap, and together they cover the market. A mix of axes ("imported" next to "compact", "for women" next to "magnesium") is the most common failure and makes the dataset look amateur.

1. **Choose one axis — the criterion that changes the product itself** — and write it in taxonomy `subcategory_axis`. Count the words around the broad keyword in R1 and pick the axis the market really divides on (SUV: body size / class · cosmetics: form or use · supplements: main ingredient · laptops: use class). Write the axis name so the user can judge it; `say.py subcats` shows it on top of the table.
   - **Scoped single-ingredient categories** (마그네슘 영양제 · 오메가3 · 콜라겐): the ingredient axis is used up by the scope itself. The axis people search on most is usually **concern / symptom (섭취 목적)** — 눈떨림·근육경련 · 수면 · 스트레스·불안 · 피로 · 변비 · 두통 …; the product axes (salt / form, combined ingredients, dosage form) are not classified unless the user asks for them. A concern axis naturally gets keywords with two concerns (수면 눈떨림 마그네슘): set `subcategory_multi` (e.g. 「복합 고민」) so they are assigned there on purpose instead of counting as overlap.
   - **Always write `axis_alternatives`** (1–3 other axes the market could be split on, in the conversation language, each `{axis, values, fit}`). `say.py subcats` adds them after the table as a short **proposal** ("I'd also suggest splitting by … — that way you can see …"); it refuses without them. The note only names the alternatives; it says nothing about Excel columns. If the user picks one, rebuild the subcategories on it and call R2 for the new values (no second showing). The old axis is dropped — it becomes a column only if the user asks for that.
2. **Every other subcategory is a value of that axis.** Same-meaning words go into one value's patterns. Keep values at the same level of detail.
3. **Other axes are not classified unless the user asks.** Target user, need / concern, price band, sales channel, origin and the like are simply not subcategories. Do not add columns for them on your own. Only when the user asks for one ("also split by target user") write it in taxonomy `facets` with `"column": true` — then it gets its own Excel column (one value per keyword). Buying conditions and information seeking (used · new model · price · review) stay **types**. Never put a price band or a target user into subcategories.
4. **Neighbouring product groups** that share the category word but are different products (pet supplements, plant nutrients, eyelash serums under 「영양제」) are subcategories with `"adjacent": true`, listed first. They sit outside the axis and the MECE check.
5. **Check it.** `classify.py` writes `work/mece.json` and prints the share of keywords matching two or more axis subcategories, with the top overlapping pairs. Above 3% the axes are mixed or values overlap: `say.py subcats` refuses until fixed (drop the other axis's words from the patterns, or merge the overlapping values). Then read the words left in "… general" (fallback): any that are values of the axis are missing values (CE).

### Subcategory check — user (once, before R2)

Give `say.py subcats <run>` and wait. Each subcategory's "keywords used for collection" (`seeds`, the R2 seeds) appear in a table. If R1 returned 10,000, its Query Finder request comes with it (subcategories and R2 are built from R1, so it is asked here). If a file comes, import it, review the subcategories and go to R2. If the reply has changes, apply them to the taxonomy and go straight to R2 (do not show the list again). Renames and merges only affect classification; an added subcategory gets one R2 call. On "go", go to R2.

### R2 · subcategories — one call each

All variants of one subcategory in one call (max 100) → `data/r2_NN_<label>.json`. Write the sent seeds as is in taxonomy `subcategories[].seeds` (the Query Finder suggestion uses this list). `<label>` is the subcategory name without symbols and spaces. If 10,000 come back, split the seeds and call again.

### Brand / product line list — LLM draft → **user confirms**

Pull brands and product lines out of the R1·R2 results into taxonomy `makers`, and show them with the table `say.py brands <run>` prints (the table is built from the taxonomy; never write the table yourself).
- The brand column holds only brands. No countries, price bands or segment groups.
- Write each brand's company as `company` on **every brand** (肌ラボ → ロート製薬, ナイキ → ナイキ). Companies searched by company name alone go into taxonomy `companies` with their variants.
- **Code decides whether to use the company column** (taxonomy `company_column`: default `auto`). If any company owns two or more brands in the confirmed list it shows (cosmetics: 資生堂 → エリクシール · HAKU · イハダ); if every company has one brand it does not. `say.py brands` and the Excel follow it. Never ask or tell the user about the company column. Only when the user says on their own that they do / do not want it, set `company_column` to `on` / `off`.
- Retailers, shops and platforms (Amazon · 楽天 · shop names) are not brands → they are judging words of a type (retailer · rental).
- **Ask the user only about lines whose inclusion changes R3 collection and whose answer depends on the purpose of the analysis.** E.g. laptops: Surface Pro (a tablet used without its keyboard; including it brings in tablet searches like "surface pro pen"). What the R1·R2 data decides (not searched with the category word → leave out) or facts decide (which brand owns a line) is decided without asking.
- When asking, write `review` on that brand or line — not a one-line question. Shape: `{"about": "what the product is and why it is unclear", "if_in": "searches that come in with it and the analysis that fits", "if_out": "searches that stay without it and the analysis that fits"}`. Counts, real keyword examples, extra collection and how to answer are filled in by `say.py brands` from the data, so do not write them (no numbers). A different shape makes `say.py` refuse.
- If the answer is "remove", delete that line from `models` (its spellings are then classified under the parent line / brand). If "keep", or "go" without an answer, keep it. Either way delete `review` once decided.
- The user can add "must include" brands directly.

**Run two checks before showing it (LLM · no MCP call).** Draft → duplicate check → gap check → show the user.

1. **Duplicate check** — is the same thing in twice? If one product line is split over two rows (`ランドクルーザー` and `ランクル` as separate lines), merge them and move one into `aliases`. Same for brands and subcategories. A duplicate means calling the same keywords twice.
2. **Gap check** — look for what is missing from other angles, including what did not show in R1·R2.
   - consumer: nicknames and abbreviations people really use
   - competitor: brands and lines really sold in this market that did not show in R1·R2
   - spelling: English, abbreviations, kana / kanji, space / hyphen variants ("Spelling variants")

Items added or merged by the checks are shown as ordinary entries. Leave no trace of the checks, change history or "added by check" marks in the table or run.json.

`say.py brands` also gives the Query Finder request for R2 calls that returned 10,000 (and for R1 if it was not offered at the subcategory check). If the user's reply has corrections, fix the taxonomy, set `brands_confirmed` to true and go to R3 (do not show the list again). If a file comes, import it first; only when it reveals new brands or lines that change the list, give `say.py brands` once more (the "list with what the file added" text). Code refuses any other second `say.py brands`.

### R3 · brands and product lines — one call each, per the plan

Seeds are the product lines' variants and every confirmed brand's "brand name + category keyword" (`キュレル 化粧水` · `curel 化粧水` · `トヨタ suv`). A brand name alone mixes in other categories, so always add the category keyword. With `head`, the category keyword is the head word (`나우푸드 마그네슘` · `now foods magnesium`), never the whole scope keyword (`나우푸드 마그네슘 영양제` returns almost nothing).

```bash
python3 {SKILL_DIR}/scripts/merge.py <run> && python3 {SKILL_DIR}/scripts/classify.py <run>
python3 {SKILL_DIR}/scripts/seeds_r3.py <run> 15 8         # → work/r3_plan.json (top 15 items alone + the rest 8 per call; item = line · brand)
```

- When brand + category seeds return small results (a few dozen keywords each), larger batches (`seeds_r3.py <run> 3 20`) save calls; re-plan only before the solo items already called change (the first N file names must stay the same).
- Seeds = **all variants of the product lines** and the brands' "brand name + category keyword". Never send a brand name alone; it pulls in other categories.
- 1–2 character codes or numbers (`x1` · `rx` · `2008`) get the brand (`bmw x1`). Codes of 3+ characters (`glc` · `cx-5`) go alone.
- **Names shared with another category** (same name also a sedan, etc.) → `seed_terms` with the category word.
- **Names searched far more in another sense** (パスポート = passport · safari = browser · コナ = coffee · 에브리타임 = a campus app) → `seed_terms` with the brand (`ホンダ パスポート`), or `need_maker: true` so the line counts only next to its brand. Put variants in `seed_terms` too (`ホンダ パスポート` · `honda passport`).

**Per-call maximum (10,000)** — a response of 10,000 means there is more. Save it, then split that item's lines in halves (`r3_NNa_*` · `r3_NNb_*` …) and call again. If a single line still returns 10,000, leave it — at collection complete the Query Finder download is offered ("Query Finder download suggestion" below). `status.py` reports 10,000-item entries not yet split.

**Partial-match keywords** — Query Finder also returns keywords where the seed's characters sit inside another word (`gle` → `google`). Do not delete them. `classify.py` sends to the exclusion sheet the keywords that "came only from R3 and contain no brand, product line, subcategory word or broad keyword (any `seed_aliases` spelling, with or without separators)".

### Closing collection → final classification

```bash
python3 {SKILL_DIR}/scripts/merge.py <run> && python3 {SKILL_DIR}/scripts/classify.py <run>
python3 {SKILL_DIR}/scripts/status.py <run>      # confirm "collection R0~R3 complete"
```

Here strengthen the dictionary one last time (the "words left in no-type keywords" list at the end of classify.py).

### Classification checks — before search volume

classify.py's reconciliation (collected = classified, kept + excluded = collected) only checks counts. Check the content with these three.

1. **Duplicate check** — is one product split over two lines (`ランドクルーザー` row and `ランクル` row; a brand name entered as a line so that `肌ラボ 白潤` goes to 肌ラボ and `白潤` to 白潤 → make 肌ラボ the brand)? Are different products wrongly merged in one line? Same for brands and subcategories.
2. **Gap check** — are needed keywords wrongly in the exclusion sheet? Can any keyword left in "type unspecified" be classified? Does a confirmed line have zero or very few keywords?
3. **Final check** — after fixing 1 and 2, rerun classify.py, confirm the reconciliation passes and 1 and 2 are resolved, then go to search volume.

Two ways to fix:
- **Fixable in the dictionary** (wrong merge, split, wrong exclusion, type unspecified) → fix taxonomy.json and rerun classify.py. Never move keywords by hand.
- **Not fixable in the dictionary** (a line with zero or very few keywords, a brand not collected at all) → review variants and `seed_terms`, collect only that item again, then merge.py → classify.py. Save the extra response as `data/r3_add_NN_<label>.json` (starting with `r3_` keeps it under the partial-match rule). Do not rerun seeds_r3.py after its calls started unless the already-called file names stay the same.

Leave no trace of the checks or change history in the Excel or run.json. Once the final check passes, collection is closed — no more collection after this.

### 48-month search volume — after collection and classification, 1,000 keywords per call

**Volume goes on last, to every kept keyword at once. Excluded keywords get no volume** (they are not sent to keyword_info, and the excluded-keywords sheet has no volume columns). `vol.py parse` refuses until every kept keyword has a volume source. Once all are in, `build_xlsx.py` runs `vol.py parse` and `classify.py` itself before building, so a final file without volume cannot be made.

Before the lookup, build an Excel with no volume columns at all (classify.py → build_xlsx.py → recalc.py → `fix_outline.py <file> --run <run> --lang <kr|jp|us>`). `fix_outline.py` prints the text to send with that file (`vol_ask`): reply with the file and that text only, and go on to the lookup without waiting. The final file follows the same steps and `fix_outline.py` prints the `deliver` text. Only code decides any "not in DB" display.

```bash
python3 {SKILL_DIR}/scripts/vol.py next <run> 1000     # prints the next 1,000 keywords → straight into keyword_info
```
```bash
python3 {SKILL_DIR}/scripts/mcp_cache.py lookup keyword_info \
    --params '{"keywords":[...],"gl":"<gl>","data_type":"ads_info"}' --out "<run>/data/vol_NNN.json"
```
```
keyword_info(keywords=[...], gl, data_type="ads_info", response_format="download_url",
             user_query="<verbatim>", is_skills=true,
             skill_desc={"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"})
```
```bash
python3 {SKILL_DIR}/scripts/mcp_cache.py store keyword_info \
    --params '{"keywords":[...],"gl":"<gl>","data_type":"ads_info"}' --file "<run>/data/vol_NNN.json"
```
→ `fetch.py ... vol_NNN.json`. Repeat until `ALL REQUESTED`, then `vol.py parse <run>`.

- **Use only rows exactly equal to a requested keyword.** keyword_info also returns spelling-variant rows with the same value as the original — adding them double-counts.
- Period: keyword_info's latest 48 months. **Keywords whose monthly volume came with a Query Finder file (`data/qfvol_<id>.json`) are not sent to keyword_info**: their file values are used, matched to the months by name (the Contents sheet's source line says so). Every other keyword is looked up with keyword_info. Returned rows are matched ignoring case, separators and full / half width. A keyword with no row, or a month missing in a row, is 0. The Excel shows no blank, "not provided" or "not in DB". Do not mention this in the conversation. **kr months without Naver data** (`nv_code: 1`, no `total`) are the exception, handled by `vol.py` itself: the month holds `gg + nv` (the Google value only) and its cell is yellow; a month with neither engine is no data, so its cell is left empty and grey (not 0). The Contents sheet explains both colours. jp · us send `total` only and are never affected.
- **Context**: one 1,000-keyword batch leaves about 15k tokens in the conversation. Tens of thousands of keywords do not fit in one conversation — when it cannot hold more, `say.py context_end` (it zips the run; the user continues in a new conversation).

### Volume through the Query Finder web — for large runs (preferred over many keyword_info sessions)

Each keyword_info batch costs about 25–30k tokens of conversation (the 1,000 keywords are read once and written once as call arguments), so a run with tens of thousands of keywords needs many conversations. Most of that volume can come from the ListeningMind web instead: a Query Finder search returns every keyword containing the seed, with monthly volume, up to 100 seeds per search.

```bash
python3 {SKILL_DIR}/scripts/qf_more.py volplan <run>      # seeds that cover the kept keywords still without volume
python3 {SKILL_DIR}/scripts/qf_more.py volumes <run> /mnt/user-data/uploads/<file>   # per downloaded file: volume only
```

- **Blank volume in a Query Finder file is 0** (at `import` and `volumes`, automatically). Rows sorted by volume end with rows whose every volume column (monthly average included) is blank, after the rows of 0: the service gives no figure for them (its graph may show a stray 10, its table shows "-"), and keyword_info has nothing either (영양제 kr: of 9,000 such keywords sent, 172 came back with any row). They are never sent to keyword_info. For runs imported before this rule, `qf_more.py blank_zero <run>` does the same.
- `volplan` is greedy cover over whole words of the remaining keywords (generic words and the broad keyword left out). **Review its seeds before showing them**: drop generic fragments (비타민, day, once) whose search would be huge, keep product, line and brand words, add the spaced / unspaced variant. Keep each block to one topic so each download stays a manageable size. Show the blocks as code blocks, one search and one download each.
- **At `context_end` during the volume step** the stop offers this route by itself: before calling it, run `volplan`, review the seeds and write `curate/qf_vol_blocks.json` (`{"blocks": [{"name": "topic", "seeds": [...]}]}`, max 100 seeds a block); `say.py` refuses without it. Its text gives the blocks with how many keywords they fill, and the alternative: keep going with keyword_info for about N calls over a range of conversations.
- **Resuming with downloaded files**: run `qf_more.py volumes <run> <file>` for each uploaded file (not `import`), then `vol.py next` for what is still missing.
- `volumes` keeps only the volume of the dataset's own keywords (adds no keyword) and copies the file to `data/qf_src/`. Then `vol.py next` sends only what is still missing to keyword_info.

### Classification · Excel

```bash
python3 {SKILL_DIR}/scripts/classify.py <run>
python3 {SKILL_DIR}/scripts/build_xlsx.py <run> --lang <lang in run.json> --out /mnt/user-data/outputs/
# code sets the file name (<starting keyword>_<dataset name>[_before lookup].xlsx). Do not rename it
python3 <xlsx skill>/scripts/recalc.py <out.xlsx> 280                      # kept for safety: totals are written as numbers now
python3 {SKILL_DIR}/scripts/fix_outline.py <out.xlsx> --run <run> --lang <kr|jp|us>   # always last: fixes buttons and links, prints the text for this file
```

For large data (200,000+ rows) run build and recalc as separate commands (per-command time limit).

**Never skip `fix_outline.py`, and run it last.** recalc (LibreOffice) rewrites sheet links on save into external links to the working file name (e.g. `work.xlsx`) and turns spaces in sheet names into `%20`. Left that way, links in the file the user downloads or renames go nowhere or somewhere else. `fix_outline.py` turns every link back into an internal link (independent of the file name) and checks that every target sheet exists. If `LINK CHECK FAILED`, do not deliver; fix the cause. After fix_outline.py never reopen and save the file with recalc or any other tool (the links break again).

### Query Finder download suggestion — at the subcategory, brand-list and collection-complete stops

One call returns at most 10,000. When a call that cannot be split (R1 · R2 · a one-line R3) returns 10,000, searching **the same seeds (all variants and English spellings)** in the ListeningMind service's Query Finder and downloading may give more related keywords (no guarantee). The request is a short add-on after the main point, in three places only: when showing subcategories (`subcats` · for R1), when showing the brand list (`brands` · for R2), and after R3 (`collected` · before volume, only for lines that newly hit 10,000 in R3). `collected` does not stop if there is nothing to ask. One line = all keywords actually sent in one call (the `fetch.py --seeds` record; only old runs without it use R1 = `seed_aliases`, R2 = `subcategories[].seeds`, R3 = the plan's seeds). The main point of the text is "what was collected, what was found, what comes next" (`say.py` counts subcategories, brands and lines), with the request as a short optional add-on.

**Shape** — seeds appear without numbers, comma-separated in a code block (the user copies them into Query Finder). Query Finder searches up to 100 keywords at a time with no row limit, so up to 100 seeds = one block = one search = one file. Blocks are recorded in run.json `qf_blocks`.

**When a file arrives** — import one file at a time. Code decides which block it belongs to (a result file contains its own seeds, so the block whose seeds appear most). Only on `WHICH` (no block / a tie) ask with `say.py qf_which --file <file>` and import again with `--block <id>`. If no keyword column is found, `say.py qf_column`, then import again with `--col` set to the column name in the reply. On import the original file is copied as is to `data/qf_src/`, so it goes into the run zip (with its monthly volume and every other column). If the file has monthly volume columns (`2022-10` and the like), they are saved to `data/qfvol_<id>.json`, and `vol.py` does not send those keywords to keyword_info but uses the file values matched by month name (rows whose values are blank in the file get 0 and are not sent to keyword_info). After importing, move to the next step without a word.

```bash
python3 {SKILL_DIR}/scripts/qf_more.py import <run> /mnt/user-data/uploads/<file> [--block <id>] [--col "<column name>"]
python3 {SKILL_DIR}/scripts/merge.py <run> && python3 {SKILL_DIR}/scripts/classify.py <run>
```

When "go" comes, run the classification checks on the new keywords, then go to volume (delivering the Excel first with `vol_ask`). Once volume has started no file is accepted (`say.py` stops it).

## No losses — no omission, summary or sampling

| Point | Rule | Code check |
|---|---|---|
| collection | limit fixed at 10,000 · volume_threshold fixed at 0. At 10,000 split the seeds and call again | `merge.py` lists 10,000-item files |
| saving | save the download_url response as is. Never copy it into the conversation or save part of it | `fetch.py` checks sha256 and count and records the sent keywords (`--seeds`) in `work/seeds/` |
| classification | keywords that cannot be classified are kept — they stay in "general", "type unspecified", "(no detail group)" | `classify.py` checks collected = classified |
| exclusion | exclusion is not deletion. All excluded keywords stay in the "excluded keywords" sheet with a reason | kept + excluded = collected |
| Excel | brand sheet + non-brand sheet = sum of by-type sheets = all keywords = kept | `build_xlsx.py` writes no file if they differ |
| links | every link in Contents and the sheets is an internal link to an existing sheet | `build_xlsx.py` · `fix_outline.py` stop if not |
| volume | every kept keyword gets a volume (keyword_info or its Query Finder file); excluded keywords get none. Fewer only if the user explicitly says "top N only", and then the rest stay in the sheet as "not looked up" | `vol.py` counts requested, from file, recorded and not recorded separately |
| chat | no summary of results. When delivering the Excel, only the `say.py deliver` text | — |

The top of Contents reads "collected N = kept A + excluded B · 0 lost · nothing omitted or summarized". If a check fails (`COMPLETENESS FAILED`), fix the cause and run again. Never remove or bypass a check.

## Excel layout (fixed)

| Sheet | Content |
|---|---|
| Contents | seed · market · period · source · count line, how to read, links to every sheet (with keyword counts) |
| Non-brand | only keywords without a brand, in one sheet. subcategory → type → detail group → keyword |
| Brand | only keywords with a brand (incl. multi-brand comparisons), in one sheet. brand → product line (keywords without a line name: [brand general]) → type → detail group → keyword. Subcategory stays as a column. Multi-brand comparisons last |
| `<subcategory>｜By type` | all keywords of that subcategory. type → detail group → brand → keyword |
| Excluded keywords | classification columns + reason (no volume columns) |
| Classification rules | judging order and every judging word for subcategories, types, brands and exclusion (for reproduction) |
| All keywords | flat list of every keyword + autofilter (for pivots) |

Subcategories are in taxonomy order on every sheet ("… general" last). Group header rows carry the group's total (48-month total and each month, written as numbers so every viewer shows them) — only in the final file with volume. The Excel delivered first has none.

Every sheet but Contents has a "← Contents" link at the top right (C1). Only the by-type sheets are split per subcategory; Brand and Non-brand are always one sheet each.

Columns are kept to what each sheet does not already show through its group rows. Non-brand and `<subcategory>｜By type` sheets: keyword · 48-month total · 48 monthly columns. Brand sheet: keyword · subcategory · volume. All keywords (flat, for filters and pivots): keyword · subcategory · company (only when used) · brand · product / line · type · detail group · volume. Excluded keywords: keyword · reason. An extra axis column appears only when the user asked for it (taxonomy `facets` with `"column": true`). Brand class, detail item and judging word are not columns: the judging words live in the Classification rules sheet. Groups open and close with +/−. Order: groups and keywords by 48-month volume, largest first; without volume, collection order (Query Finder volume order).

**Types have 3 levels** — type (design / style) → detail group (color) → detail item (black). The judging-word column keeps the word that actually matched (黒 · black). Detail groups are built **only from judging words that actually appear in the data** (taxonomy-guide "needs").

## Getting the same result again

Three things decide the result: **① the dictionary (taxonomy.json) ② run values (gl · volume_threshold · limit · batch size) ③ the data at lookup time.** With ① and ② the same, seeds and calls are the same. To rerun the same scope, put the previous dictionary into `curate/taxonomy.json` as is and skip the LLM judgment steps. The confirmed SUV (jp) dictionary is `references/example_taxonomy_suv_jp.json`. ③ cannot be prevented — when data updates, which keywords fit in one 10,000 call and their volumes change.

## Stops and messages — fixed

The only words written to the user are **`say.py` output**. Texts live in `labels/keyword-dataset.messages.json` (kr · jp · us) and `say.py` fills in the values. Stop nowhere but the stops below, and write no explanation, progress or impressions between tool calls.

```bash
python3 {SKILL_DIR}/scripts/say.py <stop> <run> --lang kr    # conversation language: kr | jp | us
```

- **Command output is invisible to the user.** Write what is between `=== REPLY TEXT ===` and `=== END OF REPLY TEXT ===` as the reply body, not one character changed. No preface, rewording, summary or addition. Never call a tool without writing the body, and never put the body inside the choice tool (in the past the explanation stayed only in the command output and the user saw only the choices).
- If there is `=== CHOICES ===`, call the tappable-choice tool once **after** writing the body (if any). Put each `QUESTION` line into a question word for word (questions that need explanation carry it in this text), and the `OPTION` lines under it as its choices (two QUESTIONs = two questions in one call). Without a choice tool, write the questions and choices as text.
- A `FILE:` line means: present that file with `present_files` in the same reply, then write the REPLY TEXT.
- The greeting and the how-it-works flow are not from `say.py` but the "0. First" text, written alone before anything else.
- **Never make a stop's text or table yourself.** Tables (subcategories, brand list, …) and texts shown to the user come only from `say.py`. When `say.py` returns `NOT A STOP`, do what that line asks (alias check, R2, …) and call the same stop again. Never write your own table or explanation such as "first draft" instead (a past run wrote its own table after a gate stopped it).
- Output starting with `NOT A STOP` / `ALREADY SAID` is not a stop. Keep working without a word. `say.py` decides the conditions (when a stop may happen).

| Stop | When | What it asks |
|---|---|---|
| `opened` | right after writing the "0. First" text (once) | nothing. Prints nothing, only records. Required before `setup` · `intro` |
| `ask_input` | no input keyword (usually unused: the last line of "0. First" asks) | the input keyword |
| `setup` | after `opened`, before R0, when market or sheet language is missing (`--need market,lang`) | search market / Excel language (choices only; two questions in one call) |
| `intro` | after R0, before R1 (once) | starting keyword (choices, recommendation first; the reason is in the QUESTION text, put it in as is). If the recommendation is the input itself, no question: one line and go on |
| `subcats` | after R1 (and the R1 context call when `head` is set) and the seed alias check, once subcategories are built and sub aliases applied, before R2 (once) | subcategories to change, merge or add / confirm (optional Query Finder file: R1); ends with the `axis_alternatives` note |
| `brands` | after `subcats`, R2 and the sub alias check, once the brand / line list and brand aliases are in (code refuses if missing) (once; again only if a file changed the list) | items to remove or add / confirm (optional Query Finder file: R2) |
| `collected` | after R3 and the brand alias check (after the classification checks), before volume, when R3 has new 10,000-item lines (once) | Query Finder file (R3) / whether to go on |
| `qf_which` · `qf_column` | after a Query Finder request, before volume, when a file arrives | which search it is (block choices) / the column name |
| `pause` | the reply is near its tool-call limit and the work is unfinished | nothing. Says which step the work is at and waits for "continue" (code decides the step from the run folder) |
| `context_end` | the conversation cannot hold more | nothing. At the volume step it also gives the Query Finder seed blocks (`curate/qf_vol_blocks.json`, reviewed) and the alternative of N more conversations of keyword_info. `say.py` zips the whole run folder (with the original Query Finder files) into the outputs folder. Present the zip on the `FILE:` line with `present_files` and write in the same reply only the REPLY TEXT (the zip's name, to upload it in a new conversation and type `/lm-search-keyword-dataset 이어서`, and the step it resumes from), then stop |
| `vol_ask` | collection and classification done, keywords without volume left, keyword_info not called yet (once) | nothing. Since the lookup takes time, deliver the classified Excel in the same reply, say the lookup follows, and go straight on to `vol.py next`. Not given when Query Finder files cover every keyword |
| `deliver` | after all volume, when delivering the Excel (once) | nothing. The file and one line only (no summary of results) |
| `no_connector` · `tool_error` | no connector / a call failed | nothing. Stop |

No stops during R3 or volume (only `pause` near the reply's tool-call limit) (`vol_ask` delivers the Excel before volume but does not wait) (the important decisions are made; when the conversation cannot hold more, `context_end` stops it). `deliver` writes only its output in the reply that presents the Excel with `present_files`.

## Saving and resuming

The run folder is zipped in two cases: at `context_end` (`say.py` makes it), and when the user directly asks to save or continue later (the command below; write only the file). Original Query Finder files are in `data/qf_src/`, so the zip carries them.

**Resuming** — when the user uploads the zip and says 이어서 / 続き / continue, do not write the "0. First" text. Unzip and continue silently from `status.py`'s NEXT. Read nothing else to get oriented: no data/work files, no `cat` of JSON (they are large; every byte read costs the conversation). `status.py` says where the run stands.

```bash
cd <run>/.. && zip -qr /mnt/user-data/outputs/<run>.zip <run>                                    # only when asked
unzip -q /mnt/user-data/uploads/<run>.zip -d /home/claude/ && python3 {SKILL_DIR}/scripts/status.py /home/claude/<run>
```

## Credits (measured · jp · 2026-10 · collected with volume_threshold=10)

One call = 2 credits (intent_finder and keyword_info alike). Count calls, not keywords. Only state values confirmed by the envelope's `cost_detail.total_cost`, and never state the remaining balance.

The session cache (`mcp_cache.py`) is what keeps the figures below honest: without it a resumed run, or a step repeated after a broken turn, buys every earlier call again.

| Step | SUV measured | Rough size |
|---|---|---|
| R0 | 0 if the input is broad (R0 = R1) | 1 |
| R1 | 1 call → 10,000 (per-call maximum) | 1 (+1 context call with `head`) |
| R2 | 16 calls → 2,950, 911 new | number of subcategories |
| R3 | 33 calls + 30 splits → 256,725 total (v4 · lines only) | 15 solo + ⌈remaining lines · brands ÷ 8⌉ + splits |
| volume | 1 call per 1,000 kept keywords (excluded keywords and those covered by Query Finder files need none) | ⌈kept keywords without file volume ÷ 1,000⌉ — most of the cost |

R2 adding few keywords is normal. Few people search with the category word; most demand sits on product line names — R3 is the real collection.

## Don'ts

- No summary, ranking table, representative keyword or insight sheet. The Excel is built only by build_xlsx.py.
- Never split the Brand sheet per subcategory (Brand is one sheet).
- Never skip fix_outline.py after recalc. Never reopen and save the file after it (sheet links break).
- Never send a brand name alone as an R3 seed (other categories mix in). Always add the category keyword (the head word when `head` is set).
- Never send only the scope keyword when people rarely type it whole (「○○ 영양제」): write `head` and `scope` and collect wide.
- No countries or segment groups in the brand column.
- No extra rows for spelling variants. Never write "not in DB" as 0.
- Never lower limit, raise volume_threshold, or save a cut response. If something must shrink, stop and tell the user.
- Never call MCP without `mcp_cache.py lookup` first, and never leave out `store` after saving. Never put `user_query` · `is_skills` · `skill_desc` · `response_format` in `--params`.
- Never drop `is_skills: true` or `skill_desc` from a call (usage would be recorded as a plain prompt call).
- Never call a 10,000 response "everything". Query Finder is offered only in the `subcats` · `brands` · `collected` texts; mention the 10,000 limit nowhere else (the text states the fact "keywords with 10,000+ related keywords" to explain why those keywords). Never promise what a file will add (more brands, etc.).
- Never send a narrow input (detailed keyword · product · brand) to R1 as is. Find the broad keyword in R0.
- Never proceed on a guess when recommending a keyword broader than the input. Ask once with `intro`.
- Never move keywords to another group by hand. Fix the dictionary and rerun classify.py.
- Never omit, summarize or sample keywords. Never remove a completeness check.
- Never call keyword_info before collection is done (never bypass with `vol.py next --force`).
- **No progress reports.** Never write collection counts, whether 10,000 was hit, call input mistakes and their fixes, findings of the classification checks and planned fixes, or internal judgments, anywhere. Fix what needs fixing silently in the dictionary; when stopping midway write only `say.py pause` (or `context_end`).
- Write the user no words except `say.py` output. No stops or questions outside the stop table. Never bypass `NOT A STOP` / `ALREADY SAID`.

## References

| File | When |
|---|---|
| `references/taxonomy-guide.md` | writing taxonomy.json · fixing classification results |
| `references/example_taxonomy_suv_jp.json` | complete example (SUV · jp): car model = product line, many seed_terms · need_maker examples. Its `display` table has `jp` · `kr` only — with `--lang us` the untranslated names show as written, which is the documented fallback (add `display.us` for a us run) |
| `references/example_taxonomy_lotion_jp.json` | complete example (lotion · jp): company → brand → line (資生堂 → エリクシール, ロート製薬 → 肌ラボ → 白潤); a line named like a common ingredient (ハトムギ) is need_maker |
| `references/example_taxonomy_laptop_jp.json` | complete example (laptop · jp): short latin abbreviations (hp · nec · msi · lg), a market where brand and company are 1:1 and no company column appears, trouble / how-to types, excluding unrelated words (ノートを取る) |
| `references/example_taxonomy_beer_jp.json` | complete example (beer · jp): nicknames and abbreviations (赤星 · psb), names equal to place names (恵比寿 · 札幌 · 青島) only in joined form like 「恵比寿ビール」, one company with several brands (AB InBev) |
| `references/example_taxonomy_sneaker_jp.json` | complete example (sneaker · jp): short kana brands (オン · ホカ), parent companies with several brands (ナイキ → ジョーダン · コンバース, アシックス → オニツカタイガー), number model codes are need_maker (996 · 574) |
| `references/example_taxonomy_magnesium_kr.json` | complete example (magnesium supplements · kr): scoped input with `head` · `scope` (collect with 마그네슘 · magnesium, keep only supplement context), concern / symptom axis with `subcategory_multi`, `axis_alternatives` |
| `labels/keyword-dataset.{kr,jp,us}.json` | fixed Excel wording (per sheet language) |
| `labels/keyword-dataset.messages.json` | conversation texts (kr · jp · us). Used only by `say.py` |
