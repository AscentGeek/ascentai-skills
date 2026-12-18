# Product Concept Discovery · execution steps

## Before you start

These must all exist: `{SKILL_DIR}/scripts/{concept_aggregate.py,render_report.py,mcp_cache.py,fetch_download.py,check_fit.py}`,
`{SKILL_DIR}/scripts/templates/` and `{SKILL_DIR}/labels/product-concept.{kr,jp,us}.json`.

**Division of roles** · numbers (volume sums, growth rates, ranks, overview counts) are computed by
`concept_aggregate.py`. The LLM writes only interpretation, as JSON: exclusion rules (Step 2) · situation
groups and representative queries (Step 4) · concepts (Step 5) · AI Overview features (Step 6) · detailed needs and products (Step 7) ·
concept proposals (Step 8). If an LLM-written JSON contains a query that was not collected, the aggregator
drops it or stops.

Every MCP call follows the three steps in SKILL.md (① lookup ② call · fetch ③ store) and carries
`user_query` · `"is_skills": true` · `skill_desc`. Call tools one at a time.

## Steps

### Step 0 — Confirm inputs + working folder

Read the category from the user's message. Ask only if it cannot be read.

Choose 3–4 seed keywords. Seeds are broad names for the category (the item name, other names for the
same item, "{item} recommendation", etc.) — starting points for finding consumer situations. If the user
did not state the market (`gl`) and report language (`lang`), infer them from the message language.

Show all three in **one message** and get a single answer: proceed as is / change.

> The seed keywords for collecting search data are {A, B, C}. Shall I proceed with market {Korea} and report language {Korean}, or change anything?

If the user changes something, use the new values. From here on, talk in the REPORT LANGUAGE.

```bash
SEED1="<first seed>"
SAFE=$(echo "$SEED1" | tr ' /\\:*?"<>|' '_')
WORKDIR="$PWD/tmp/reports/product-concept-${SAFE}-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$WORKDIR"; echo "WORKDIR: $WORKDIR"
```

From here on, replace `{WORKDIR}` with this absolute path.

### Step 1 — Collect category queries (cluster_finder · once per seed)

Call **once per seed, in order**. File names are `cluster_<i>.json` (`<i>` = 1…N in seed order).

```json
{"keyword": "<SEED_i>", "gl": "<MARKET>", "data_type": "communities", "response_format": "download_url",
 "user_query": "<the user's message, verbatim>", "is_skills": true,
 "skill_desc": {"name": "lm-product-concept", "version": "__SKILL_VERSION__"}}
```

`--params` for `mcp_cache.py` holds only `keyword` · `gl` · `data_type` (not `response_format` · `user_query` · `is_skills` · `skill_desc`).

When all are in, merge them.

```bash
python3 "$SKILL_DIR/scripts/concept_aggregate.py" collect \
  --clusters "{WORKDIR}/cluster_1.json" "{WORKDIR}/cluster_2.json" ... \
  --seeds "<SEED_1>" "<SEED_2>" ... --out "{WORKDIR}/lm_collect.json"
```

Later steps use only the queries collected here and in Step 4b.

**Too little data → ask before widening.** Call seed 1 (the category as the user said it) first. If its result is
empty (`communities` is `{}`) or holds **fewer than 30 queries**, stop here — do not call the other seeds and do not
widen the category on your own. `collect` also warns when the merged total is under 30. Tell the user in the
REPORT LANGUAGE and wait:

> "<seed 1>" has almost no search data. Shall I widen it to "<a broader category>" and look there?

Continue only with the category the user answers with (back to Step 0's confirmation, with the new seeds).

### Step 2 — Exclude unrelated queries (LLM → lm_exclude.json)

Read `{WORKDIR}/lm_collect.txt` and write exclusion rules as one regex per reason.

- Targets: meaning / English / dictionary lookups, homonyms (the same word used in another sense),
  unrelated fields (games, films, etc.), brand / retailer / shopping-mall queries, other product items.
- Write reason names in the REPORT LANGUAGE (they appear as-is under "excluded queries" in the report).
- Rules apply in the order written; a query is excluded under the first reason it matches only.

```json
{"<reason 1>": "regex1|regex2", "<reason 2>": "brandA|brandB", "<reason 3>": "lowest price|mall|buy"}
```

```bash
python3 "$SKILL_DIR/scripts/concept_aggregate.py" filter \
  --collect "{WORKDIR}/lm_collect.json" --exclude "{WORKDIR}/lm_exclude.json" \
  --gl <MARKET> --out-dir "{WORKDIR}"
```

Skim the kept list in `lm_keep.json`. If something that should go is still there, or something that
should stay was removed, fix the rules and run again. This produces `kw_params_1.json …` (1,000 queries each).

### Step 3 — Search volume (keyword_info · once per parameter file)

Call once per `kw_params_<i>.json`. The parameters are the file contents as is
(`data_type: ads_info` · `response_format: download_url`). Check the cache with `--params-file`.

```bash
python3 "$SKILL_DIR/scripts/mcp_cache.py" lookup keyword_info \
  --params-file "{WORKDIR}/kw_params_<i>.json" --out "{WORKDIR}/ki_<i>.json"
```

On a miss, call with the file contents + `"user_query": "<verbatim>"` · `"is_skills": true` ·
`"skill_desc": {"name": "lm-product-concept", "version": "__SKILL_VERSION__"}`, then fetch → store (same `--params-file`).

```bash
python3 "$SKILL_DIR/scripts/concept_aggregate.py" volumes \
  --raw "{WORKDIR}/ki_1.json" ... --keep "{WORKDIR}/lm_keep.json" --out "{WORKDIR}/lm_kv.json"
```

For each query this computes 48 months of Google volume, the last-12-month sum (`s12`), the previous-12-month
sum (`p12`), the monthly average and the growth rate. Queries with an identical trend are counted once.
The list for grouping is `lm_kv.csv` (`keyword, avg, growth`, by volume).

### Step 4 — Situation groups · fill the gaps · the user picks 1–3

`cluster_finder` returns queries searched **together** with the seeds, so large queries of a situation can be missing.
Group once (4a), search each situation's own words to fill the gaps (4b), regroup (4c), then let the user pick (4d).

#### 4a. First groups (LLM → lm_groups_raw.json)

Read `lm_kv.csv` and split the queries into **4–20** situation groups by "who · when · why".

**Group names**
- Describe the consumer's situation in one phrase, not a product name, ending in "when …"
  (Korean 「~할 때」「~하고 싶을 때」「~걱정될 때」 · Japanese 「〜とき」 · English "When …").
- Include who / where (if the queries show it) and what the problem or wish is.
- Write only what holds for most queries in the group. Add nothing the queries do not confirm. About 30 characters.

**Grouping rules**
- Give each group an inclusion regex (`pattern`). Use `include` for queries a regex cannot catch and `exclude` for wrong matches.
- A query may belong to two groups.
- Generic queries with no target, worry or situation (recommendation, ranking, price, how-to, etc.) go in no group.
- Queries that differ from a brand or retailer only in spelling go in no group.

```json
{"groups": [
  {"id": "short_id", "name": "When …", "pattern": "word1|word2", "include": [], "exclude": []}
]}
```

```bash
python3 "$SKILL_DIR/scripts/concept_aggregate.py" groups \
  --raw-groups "{WORKDIR}/lm_groups_raw.json" --kv "{WORKDIR}/lm_kv.json" --first --out "{WORKDIR}/lm_groups.json"
```

`--first` keeps every first group, so small ones are filled in 4b too. Do not show this list to the user.

#### 4b. Fill the gaps (LLM → lm_reps.json · intent_finder once · keyword_info once)

Write **1–2 representative queries for every group**, plus `_ungrouped` for queries in `UNGROUPED` that carry a target,
worry, material or situation but are too few to form a group (e.g. a material the category comes in).

- Take them from the collected queries and shorten them to **situation word + category word**
  (「군대 텀블러 추천 디시」 → 「군대 텀블러」). `intent_finder` returns queries that **contain** these words, so a long query finds almost nothing.
- Use words the queries use. Never the category word alone, or with only a general word (best, price). A seed that names a situation (「보온 텀블러」) is fine.
- Cover every group. If only some are filled, only those grow and the ranking is no longer comparable (`reps` stops on a missing group).
- A representative is only a search term. It enters the data only if a tool returns it.

```json
{"<gid 1>": ["query", "query"], "<gid 2>": ["query"], "_ungrouped": ["query", "query"]}
```

```bash
python3 "$SKILL_DIR/scripts/concept_aggregate.py" reps --reps "{WORKDIR}/lm_reps.json" \
  --groups "{WORKDIR}/lm_groups.json" --collect "{WORKDIR}/lm_collect.json" --gl <MARKET> --out "{WORKDIR}/intent_params.json"
```

Call `intent_finder` **once** with the contents of `intent_params.json` + `"user_query": "<verbatim>"` · `"is_skills": true` ·
`"skill_desc": {"name": "lm-product-concept", "version": "__SKILL_VERSION__"}` (cache: `--params-file "{WORKDIR}/intent_params.json"`) → `intent_1.json`. Then:

```bash
python3 "$SKILL_DIR/scripts/concept_aggregate.py" expand --workdir "{WORKDIR}" --intent "{WORKDIR}/intent_1.json" \
  --reps "{WORKDIR}/lm_reps.json" --exclude "{WORKDIR}/lm_exclude.json" --gl <MARKET>
```

Read `lm_expand.txt`. Brand and retailer queries the first rules did not know are common here: add them to `lm_exclude.json`
and run `expand` again until only category queries remain (it always restarts from the first collection). Over 1,000 new
queries, the aggregator takes them evenly by situation, not by volume, so small situations are not pushed out.

Call `keyword_info` **once** with `kw_params_expand.json` (as in Step 3) → `ki_expand.json`, then run `volumes` again with
**all** files: `--raw "{WORKDIR}/ki_1.json" ... "{WORKDIR}/ki_expand.json"`. If `expand` says there is nothing to add, skip both.

#### 4c. Regroup and rank

Read the new `lm_kv.csv` and update `lm_groups_raw.json` with the 4a rules: fix patterns that now catch wrong queries,
and **add groups for situations that were too small before**. End with 4–20 groups. 20 is a ceiling, not a target: do not split a situation to reach it.

```bash
python3 "$SKILL_DIR/scripts/concept_aggregate.py" groups \
  --raw-groups "{WORKDIR}/lm_groups_raw.json" --kv "{WORKDIR}/lm_kv.json" --out "{WORKDIR}/lm_groups.json"
```

The aggregator computes each group's monthly average volume (last-12-month sum ÷ 12) and year-on-year
growth, and ranks groups **by monthly average volume**. Growth is not part of the rank. Groups with no volume, and the
smallest beyond 20, drop out of the ranking. It recommends 3 (★): the **two largest**, and of the rest the **fastest growing** (▲) with
100 or more searches a month, skipping a group in which one query makes up over 80% (often a one-off surge).

If the output's `UNGROUPED` list still holds queries that show a situation, fix the rules and run again.
If a group name does not fit its queries (it fits only some of them), rename it.

#### 4d. The user picks 1–3 (stop)

Make the page that lists the situations (number · name · the 5 most searched queries · monthly average · 24-month line ·
growth · ★ recommendations marked · each row opens all of its queries). The page is for reading only: the user answers
in the chat with the numbers. The numbers on it come from `lm_groups.json`; write none yourself.

```bash
python3 "$SKILL_DIR/scripts/concept_aggregate.py" pickpage --groups "{WORKDIR}/lm_groups.json" --kv "{WORKDIR}/lm_kv.json" \
  --category "<category>" --gl <MARKET> --lang <REPORT_LANGUAGE> --out "{WORKDIR}/product-concept-pick.html"
```

Show `product-concept-pick.html` the way Step 10 shows the report: publish it as an artifact if an artifact tool is
available, otherwise send the file. Only if you cannot show an HTML page at all, show **every line of `lm_choices.txt`
as is** in the chat instead (keep the numbers).

Then send a short message in the REPORT LANGUAGE and **stop and wait**. Do not repeat the list in the chat:

> I split the searches for {category} into {n} situations — see the page. Which should I make concepts for? Tell me up to 3 numbers,
> e.g. "1, 4, 7" or just "4". My recommendation is {the ★ numbers and names}: the two largest and the fastest growing. For these, say "as recommended".

- If the aggregator said one query makes up most of a group's volume, add one line saying so. The surge may not last.
- 1 or 2 picked → go on with just those; do not add others. More than 3 → ask which 3 to keep.
- Something not on the list → say it is not in the collected data and ask for a pick from the list. Do not invent a group.
- If the user already said to go on without questions, use the ★ ones and say so.

Run `groups` once more with the picks (numbers or ids). Use this even for "as recommended".

```bash
python3 "$SKILL_DIR/scripts/concept_aggregate.py" groups \
  --raw-groups "{WORKDIR}/lm_groups_raw.json" --kv "{WORKDIR}/lm_kv.json" --out "{WORKDIR}/lm_groups.json" --pick "1,4,7"
```

**From here on, only the picked groups get concepts.** The ranking itself does not change.

### Step 5 — Concepts and evidence queries (LLM → lm_concepts_raw.json)

Read `lm_top_groups.csv` (queries, monthly averages and growth of the picked groups) and write **one**
concept per group. The concept must be a product in the category the user named.

- `line` **concept sentence**: concrete enough that the group's situation queries show. If it could fit any brand, rewrite it.
- `worry` **consumer worry**: one line, confirmed by the evidence queries.
- `evidence_keywords` **evidence queries**: group queries that directly support the concept sentence.
  The aggregator sorts them by volume and drops any not in the group or with zero volume.
- `feat` **search characteristics**: 2–3 sentences of facts seen in the group's queries — the largest
  queries, queries that rose or fell sharply, notable ways of searching. Refer to a query as
  **`{{kw:query}}`**; the renderer fills it as `"query" (monthly 786, +112% YoY)`.
  Do not write numbers in the sentence. Do not mention the group total (it is shown separately).
- `aio_seeds` **AI Overview lookup queries**, 1–5: queries that show the concept's situation — not the
  group's broad representative queries but ones matching the concept sentence, chosen from the collected queries.

Write text in the REPORT LANGUAGE and queries exactly as they appear in the csv.

```json
{"concepts": [
  {"gid": "short_id", "line": "concept sentence", "worry": "one-line consumer worry",
   "feat": "The largest query is {{kw:query A}}, and {{kw:query B}} grew sharply.",
   "evidence_keywords": ["query A", "query B"], "aio_seeds": ["query A", "query C"]}
]}
```

```bash
python3 "$SKILL_DIR/scripts/concept_aggregate.py" concepts \
  --raw "{WORKDIR}/lm_concepts_raw.json" --groups "{WORKDIR}/lm_groups.json" \
  --kv "{WORKDIR}/lm_kv.json" --out "{WORKDIR}/lm_concepts.json"
```

### Step 6 — AI Overviews per concept (ai_overview · once per concept)

**6a. Lookup** · once per concept, in order. File names are `aio_<gid>.json`.

```json
{"keywords": ["<aio_seeds…>"], "gl": "<MARKET>", "limit": 15, "response_format": "download_url",
 "user_query": "<the user's message, verbatim>", "is_skills": true,
 "skill_desc": {"name": "lm-product-concept", "version": "__SKILL_VERSION__"}}
```

The tool expands related queries itself, so do not look them up separately.

```bash
python3 "$SKILL_DIR/scripts/concept_aggregate.py" aio --gid <gid> --lang <REPORT_LANGUAGE> \
  --raw "{WORKDIR}/aio_<gid>.json" --exclude '<regex of queries with a different meaning (optional)>' \
  --out "{WORKDIR}/aio_<gid>_flat.json"
```

- The overview text is cleaned of **sentences in which the AI Overview asks the user back** ("if you tell me …").
- If fewer than 5 overviews are collected, add seeds and look up once more (`aio_<gid>_2.json`), passing both files to `--raw`.
- Use `--exclude` to drop overviews of queries whose meaning differs from the concept.

**6b. Features and usage scenes (LLM → lm_aio_raw.json)** · read `aio_<gid>_flat.txt` and write:

**Product features seen in AI Overviews**
- Pick the product features the overviews repeatedly mention when introducing this concept's products
  (capacity, weight, material, sealing, cleaning, etc.). Usage scenes and purchase purposes (gifts, etc.) are not features.
- End each item with what the source actually did — "introduces …", "mentions …" (Korean 「~를 소개한다」「~를 언급한다」).
  Do not add judgments the overviews did not make ("people choose by …", "first …").
- For the same feature, write the concrete content that differs by concept (capacity range, handle shape, etc.).
- Write in your own words; do not copy the source. Do not attach overview counts to items.
- Give each feature a regex (`pattern`) that catches expressions of it · the aggregator counts overviews with it.

**Usage scenes seen in AI Overviews** · the scenes the overviews mention while introducing products
(commuting, in the car, walks, etc.), in short words, each with a `pattern`.

**Same product** · overviews that speak of the same product (e.g. variant spellings of one product name)
are grouped in `same_product` and counted once.

```json
{"<gid>": {
  "features": [{"text": "introduces …", "pattern": "regex"}],
  "scenes":   [{"text": "scene", "pattern": "regex"}],
  "same_product": [["query X", "query X recommendation"]]
}}
```

```bash
python3 "$SKILL_DIR/scripts/concept_aggregate.py" aiocount \
  --flat <gid1>="{WORKDIR}/aio_<gid1>_flat.json" <gid2>="…" <gid3>="…" \
  --raw "{WORKDIR}/lm_aio_raw.json" --out "{WORKDIR}/lm_aio.json"
```

The aggregator keeps **only items found in 2 or more overviews**, ordered by overview count — up to 7
features and 6 scenes (marked ✓/✗). For every ✓ item, open the matched overviews in the `.txt` and check
that **the context really speaks of that feature**, not just the word. If not, narrow the `pattern` and run
again. A concept with fewer than 2 features is left as is; the report shows only what remains.

### Step 7 — Detailed needs · products in AI Overviews (LLM → lm_detail_raw.json)

For each picked group write two things. The aggregator produces the numbers.

- `needs` **2–3 detailed needs**: rules (`pattern`) that regroup the group's queries by need. Short names in the REPORT LANGUAGE.
  Write the rules so that **each query falls into one need only** (the board's ratio bar must sum to 100%).
  The aggregator warns on overlaps.
- `products` **brands / products in AI Overviews**: brand and product names from `aio_<gid>_flat.txt`
  that appear while introducing products, with a regex that catches each name. The aggregator counts overviews
  and keeps only names found in 2 or more. This is not a sales ranking.

```json
{"<gid>": {
  "needs":    [{"name": "need name", "pattern": "word1|word2"}],
  "products": [{"name": "brand", "pattern": "brand|romanized spelling"}]
}}
```

```bash
python3 "$SKILL_DIR/scripts/concept_aggregate.py" detail \
  --raw "{WORKDIR}/lm_detail_raw.json" --groups "{WORKDIR}/lm_groups.json" --kv "{WORKDIR}/lm_kv.json" \
  --concepts "{WORKDIR}/lm_concepts.json" --aio "{WORKDIR}/lm_aio.json" --gl <MARKET> \
  --flat <gid1>="{WORKDIR}/aio_<gid1>_flat.json" <gid2>="…" <gid3>="…" --out "{WORKDIR}/lm_detail.json"
```

The aggregator also computes:
- **Rising queries**: group queries with a previous-year monthly average of 10 or more (`--min-base`) that grew, up to 15 by growth rate
- **Search season**: a calendar-month index of the group's volume (that year's monthly average = 1), averaged over the last 4 years · the 2 peak months
- **Ad competition**: Google search ad competition of the evidence queries (volume-weighted average)

### Step 8 — Concept proposals (LLM → lm_strategy_raw.json)

Write **2–3 proposals** per concept. This is where the board's needs, common features and rising queries
are tied into "what to make", written as directions to review.

- `title` one-line proposal: product side only (form, function, spec, line). No launch timing, ads or marketing.
  Phrase it as a proposal ("consider …", "look at … as …"), never as a verdict. Each concept's proposals must differ
  (do not reuse a sentence).
- `evidence` one-line basis: no numbers written directly, only placeholders. The renderer fills them from data
  and stops on an unknown query or need.
  - `{{rise:query}}` → `query monthly 102 → 531 (+418%)`
  - `{{kw:query}}` → `query monthly 384`
  - `{{need:need name}}` → `need name monthly 1,114` (the need name exactly as in Step 7)
  - `{{aio_n}}` → that concept's AI Overview count · `{{peak}}` → peak months · `{{ci}}` → ad competition
- A mismatch inside the data (e.g. the group's top query names a different form than the common features)
  is worth pointing out as a proposal.

```json
{"<gid>": [
  {"title": "Consider a one-touch lid as the differentiator", "evidence": "{{rise:one-touch tumbler}} · top rising query"}
]}
```

### Step 9 — Render + screen check

```bash
python3 "$SKILL_DIR/scripts/render_report.py" --workdir "{WORKDIR}" \
  --category "<category>" --gl <MARKET> --lang <REPORT_LANGUAGE> --date <YYYY-MM-DD> \
  --aio-date <AI Overview lookup date> --out "{WORKDIR}/product-concept-report.html"

python3 "$SKILL_DIR/scripts/check_fit.py" "{WORKDIR}/product-concept-report.html" --shots "{WORKDIR}/shots"
```

The page is **2 slides + 3 per concept (11 with 3 concepts) at 16:9 (1280×720)**: cover → situation ranking by search demand (click a row for all its queries) → for each
concept three slides: board, search data, AI Overviews. Slides scale as a whole to the screen width and stack
vertically — the same in the Claude panel, a browser or a downloaded file.

- **Board**: left column (number · situation name · concept sentence · monthly average · YoY ·
  peak months · ad competition) + 01 consumer need (one-line worry · need ratio bar · top 3 queries per need) · 02 concept proposals
- **Search data**: 01 search characteristics · 02 group queries (all / rising tabs, 8 at a time ·
  "more" pop-up) · 03 search season
- **AI Overviews**: left, the common features, usage scenes and products / brands, each with its overview count ·
  right, the passages of the selected item with the matched words highlighted · clicking a passage opens
  that overview's full text and cited sources. The highlight is what the Step 6b / Step 7 `pattern` matched, so a loose
  pattern is visible to the reader. Overviews in one `same_product` group are one row and count once.

`check_fit.py` looks for overflow inside slides and for JS errors. If a slide overflows, cut what can be cut:
shorten common features to one line or drop those with the fewest overviews (**keep at least 5**), and cut concept proposals down to 2.
Without Playwright this check is skipped.

Screen rules (the template already follows them · for reference when editing):
- Queries with zero Google volume in the last 12 months are hidden from visible lists. Sums and averages are unchanged.
- Increases and decreases are marked by color and by a +/− sign.
- Print / PDF is one 16:9 slide per page; tabs show all queries only, the "more" button is hidden, and the AI Overviews slide prints the first feature's passages.

### Step 10 — Publish and reply

If an artifact tool is available, publish `product-concept-report.html` as an artifact (in a session's
first publish, read the tool's page guide first). Otherwise send the file to the user.

Reply in the REPORT LANGUAGE in one or two sentences: only the concept of the largest picked situation and its
supporting numbers (monthly average · growth). The result is a proposal, so do not assert.
