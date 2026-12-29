## Check the prerequisites

`{SKILL_DIR}/_shared/render/{global_aggregate.py,render_report.py,components.py,fetch_download.py}`,
`{SKILL_DIR}/scripts/mcp_cache.py` and
`{SKILL_DIR}/_shared/{styles,labels,templates}` must all be present.
Only python3 (standard library) is used.

This report compares how one subject (a brand or a category) is searched on **Google** in two or
three of South Korea · Japan · the United States. There is no cross-country API: the same tools are
called **once per country**, and the code lines the results up on one basis.

**Division of work.** Code computes every number. You make four judgments (spellings · unrelated
keywords · distinctive-term candidates · themes) and write the short texts. Two of the judgments are
**confirmed with the user** before the analysis goes on — do not skip them.

## Execution procedure

### Step 0 — Collect inputs + create the working folder

Data comes from the **ListeningMind MCP tools**. **Never ask for an API key** —
do not even look for a key in environment variables, `.env`, a DB or anywhere else.

You need these inputs (SKILL.md §Runtime inputs):

> Starting the search comparison by country.
> 1. **Subject** — one brand or one category (skip if you already gave it)
> 2. **Countries** — two or three of `kr` · `jp` · `us`
> 3. **REPORT LANGUAGE (`lang`)** — `kr` (Korean) · `jp` (Japanese) · `us` (English)

- The report takes **one subject**. If the user names several (other brands to compare with, two
  categories), say this report compares one subject across countries and ask which one to run.
  It does not compare brands with each other.
- **One country only → do not run this skill.** Tell the user this report compares countries and
  needs at least two.
- Countries other than `kr` · `jp` · `us` are not supported — say so and continue with the supported
  ones only if at least two remain.
- If the countries or the report language are not explicit, **ask once, in a single short question,
  and do not guess.** Never derive the report language from the countries.
From this point on, `<LANG>` is the report language and `<M>` stands for each country code in turn.
**Conduct the whole conversation with the user in REPORT LANGUAGE.**

**If the MCP connector is missing** · the first tool call fails with "tool not found".
Ask the user to **connect the ListeningMind MCP connector** and stop. Do not invent data.

```bash
SAFE_SUBJECT=$(echo "<SUBJECT>" | tr ' /\\:*?"<>|' '_')
TIMESTAMP=$(date +%Y%m%d-%H%M%S)
WORKDIR="$PWD/tmp/reports/listeningmind-global-market-${SAFE_SUBJECT}-${TIMESTAMP}"
mkdir -p "$WORKDIR"
echo "working folder: $WORKDIR"
```

From here on, substitute the absolute path above for `{WORKDIR}`.

> **Every MCP call takes 3 steps, without exception** (SKILL.md §MCP call protocol):
> ① `mcp_cache.py lookup` → ② (on a miss) call MCP with `"response_format": "download_url"`, save the
> response as `meta_<file>.json`, `fetch_download.py` → ③ `mcp_cache.py store`
>
> If ① returns **exit 0**, the file is already filled, so **do not call MCP** — move on.
> **Call one tool at a time** — parallel calls are refused. This skill makes **3 calls per country**
> (spellings · related list · keyword details) — 6 for two countries, 9 for three.

### Step 1 — Spellings → confirmation ①

The same subject is typed differently in each country, and what you choose here **is** the search
size. So propose the spellings, measure them, and let the user confirm.

**1a. Propose spelling candidates** and save them as `{WORKDIR}/gm_targets.json`:

```json
{
  "subject": "<display name of the subject, in REPORT LANGUAGE>",
  "markets": ["kr", "jp", "us"],
  "targets": [
    {"name": "<subject>", "own": true,
     "spellings": {"kr": ["러닝화", "런닝화"], "jp": ["ランニングシューズ", "ランシュー"], "us": ["running shoes", "running shoe"]}}
  ]
}
```

- There is exactly one target, the subject, with `"own": true`.
- Per country, give **3–8 candidates** for the subject: the local-language name, the romanized or
  original-language name where people use it, spacing and hyphen variants, common abbreviations.
- Write each spelling **the way people in that country type it**. Do not translate a spelling into
  the report language.
- **Leave out a spelling that also means something else** (a short abbreviation, a common word, a
  person's name). An ambiguous spelling inflates the size with searches for another thing; if you
  are unsure, include it now and decide after seeing the numbers.
- The spellings must name **the subject itself** — not one of its products, not "subject + review".
  Those are related keywords and come in Step 2.

**1b. Look up the candidates** — `keyword_info` · **one call per country**.

```bash
python3 - "{WORKDIR}" <<'MKPARAM'
import json, sys, os
w = sys.argv[1]
T = json.load(open(os.path.join(w, "gm_targets.json"), encoding="utf-8"))
for m in T["markets"]:
    kws = list(dict.fromkeys(s for t in T["targets"] for s in t["spellings"][m]))
    json.dump({"keywords": kws, "gl": m, "data_type": "all"},
              open(os.path.join(w, f"gm_spellparams_{m}.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(m, len(kws), "spellings")
MKPARAM

# ① check the cache · repeat for each country <M>
python3 {SKILL_DIR}/scripts/mcp_cache.py lookup keyword_info \
  --params-file "{WORKDIR}/gm_spellparams_<M>.json" --out "{WORKDIR}/gm_spell_<M>.json"
```

On a miss, call the **`keyword_info` MCP tool** with the contents of `gm_spellparams_<M>.json` plus:

```json
"response_format": "download_url",
"user_query": "<the user's utterance, verbatim>", "is_skills": true,
"skill_desc": <the object in SKILL.md ### skill_desc>
```

**`data_type` must be `all`** — the monthly series is what the size is computed from.

```bash
# ② save the response as is → download
cat > "{WORKDIR}/meta_gm_spell_<M>.json" <<'DUMP_EOF'
<the full MCP response JSON, verbatim>
DUMP_EOF
python3 {SKILL_DIR}/_shared/render/fetch_download.py --meta "{WORKDIR}/meta_gm_spell_<M>.json" --out "{WORKDIR}/gm_spell_<M>.json"

# ③ store in the cache
python3 {SKILL_DIR}/scripts/mcp_cache.py store keyword_info \
  --params-file "{WORKDIR}/gm_spellparams_<M>.json" \
  --file "{WORKDIR}/gm_spell_<M>.json" --expect <download.item_count>
```

The tool returns fewer records than you sent when a spelling has no data, and it may return a
spelling under a normalized name (spaces removed). Both are handled by the aggregator — do not
edit the file.

**1c. Measure**

```bash
python3 {SKILL_DIR}/_shared/render/global_aggregate.py spellings \
  --targets "{WORKDIR}/gm_targets.json" --workdir "{WORKDIR}" --lang <LANG> \
  --out "{WORKDIR}/gm_spellings.json"
```

It prints, per country, each spelling's monthly average, which spellings Google
returns as one value (`A = B · counted once`), spellings with no data, and the seeds it will use for
the related-keyword lookup.

**1d. Confirmation ① — show the user and wait.** In REPORT LANGUAGE, as a short table per country:

- the spellings you will add up and each one's monthly average, and the resulting total;
- **every spelling you left out or dropped, with the reason** (ambiguous · zero · no data) — this is
  said here, in the conversation, and is not written in the report;
- a country where every subject spelling is zero or missing → propose dropping that country
  (the report needs at least two left), or ask for other spellings.

Ask: "Shall I go on with these spellings?" **Do not continue until the user answers.** If they add
or remove spellings, edit `gm_targets.json`, repeat 1b for any country whose list changed (new
spellings need a new lookup; removals do not), and run 1c again. The final `gm_targets.json` holds
**only the adopted spellings**.

### Step 2 — Related keywords (2 MCP calls per country)

**2a. Related keyword list** — `intent_finder` · one call per country, with that country's seeds
(the `seeds` array `gm_spellings.json` gives for the country — up to 3 of the subject's spellings,
largest first).

```bash
# ① check the cache · for each country <M>
python3 {SKILL_DIR}/scripts/mcp_cache.py lookup intent_finder \
  --params '{"keywords":<SEEDS_OF_M as a JSON array>,"gl":"<M>","limit":1000,"sort":"volume_avg","order":"desc","volume_threshold":0}' \
  --out "{WORKDIR}/gm_list_<M>.json"
```

On a miss, call the **`intent_finder` MCP tool**:

```json
{"keywords": <SEEDS_OF_M>, "gl": "<M>", "limit": 1000,
 "sort": "volume_avg", "order": "desc", "volume_threshold": 0,
 "response_format": "download_url",
 "user_query": "<the user's utterance, verbatim>", "is_skills": true,
 "skill_desc": <the object in SKILL.md ### skill_desc>}
```

> **`limit` stays 1000 and `volume_threshold` stays 0.** Cutting either removes the long tail and
> changes the distinctive terms and themes.

```bash
# ② save the response as is → download
cat > "{WORKDIR}/meta_gm_list_<M>.json" <<'DUMP_EOF'
<the full MCP response JSON, verbatim>
DUMP_EOF
python3 {SKILL_DIR}/_shared/render/fetch_download.py --meta "{WORKDIR}/meta_gm_list_<M>.json" --out "{WORKDIR}/gm_list_<M>.json"

# ③ store in the cache
python3 {SKILL_DIR}/scripts/mcp_cache.py store intent_finder \
  --params '<exactly the same parameter JSON as in ①>' \
  --file "{WORKDIR}/gm_list_<M>.json" --expect <download.item_count>
```

**2b. Keyword details** — `keyword_info` · one call per country, up to 1,000 keywords.

```bash
python3 {SKILL_DIR}/_shared/render/global_aggregate.py kwparams \
  --targets "{WORKDIR}/gm_targets.json" --workdir "{WORKDIR}"

# ① check the cache · for each country <M>
python3 {SKILL_DIR}/scripts/mcp_cache.py lookup keyword_info \
  --params-file "{WORKDIR}/gm_kwparams_<M>.json" --out "{WORKDIR}/gm_kw_<M>.json"
```

On a miss, call the **`keyword_info` MCP tool** with the contents of `gm_kwparams_<M>.json` +
`"response_format": "download_url"` + `user_query` + `"is_skills": true` +
`"skill_desc": <the object in SKILL.md ### skill_desc>`.
**`data_type` must be `all`, and every keyword in the file must be sent.**

```bash
# ② save the response as is → download
cat > "{WORKDIR}/meta_gm_kw_<M>.json" <<'DUMP_EOF'
<the full MCP response JSON, verbatim>
DUMP_EOF
python3 {SKILL_DIR}/_shared/render/fetch_download.py --meta "{WORKDIR}/meta_gm_kw_<M>.json" --out "{WORKDIR}/gm_kw_<M>.json"

# ③ store in the cache
python3 {SKILL_DIR}/scripts/mcp_cache.py store keyword_info \
  --params-file "{WORKDIR}/gm_kwparams_<M>.json" \
  --file "{WORKDIR}/gm_kw_<M>.json" --expect <download.item_count>
```

> **Forbidden** · do not ① send fewer keywords, ② lower `data_type`, or ③ rewrite the downloaded
> file. All three silently corrupt the numbers. If reducing scope seems unavoidable,
> **do not proceed — report it to the user.**

- If a response has `result` = `FAILED`, stop and report the reason as given ("Too Many Requests" → call again, alone).
- A country whose related list is empty still gets a size (from its spellings); its lists stay empty.

### Step 3 — Clean the keywords → confirmation ②

```bash
python3 {SKILL_DIR}/_shared/render/global_aggregate.py clean \
  --targets "{WORKDIR}/gm_targets.json" --workdir "{WORKDIR}"
```

It removes twin keywords (identical monthly series — Google returns one value for close variants,
so counting both would double the volume) and writes `gm_judge_<M>.tsv`: the keywords you must judge,
largest first (the ones covering 95% of the volume, or the top 300, whichever is more).

**3a. Judge "unrelated".** Read each `gm_judge_<M>.tsv` in full. A keyword is **unrelated** when it
is not about the subject at all:

- a different thing that shares the word (a homonym, another company or person with the same name,
  an unrelated product whose name contains the spelling);
- a generic head term far wider than the subject that only happens to be co-searched.

A keyword about the subject **stays**, even when it also names a retailer, a competitor, a price, a
review, a problem. When in doubt, keep it. Do not remove keywords to make a country look tidier.

**3b. Judge "not comparable".** Look at what each country's keywords are about. If in one country
the subject word **means a different thing** than in the others — its keywords are about another
kind of thing altogether, not the same thing asked about differently — that country cannot be
ranked against the others. It stays in the report with its own figures
but is left out of the size comparison. Use this sparingly: a difference in what people ask *about*
the same subject is the finding of the report, not a reason to exclude.

Save `{WORKDIR}/gm_scope.json`:

```json
{
  "unrelated": {"kr": ["<keyword exactly as in the file>"], "jp": [], "us": []},
  "not_comparable": {"kr": "<one sentence, in REPORT LANGUAGE, saying what the term means there>"}
}
```

`not_comparable` is `{}` when every country is comparable. Copy keywords byte for byte.

**3c. Confirmation ② — show the user and wait.** In REPORT LANGUAGE:

- per country: how many keywords remain, how many you removed as unrelated, and the 3–5 largest
  removed ones;
- any country you propose to leave out of the size comparison, and why;
- any country with very little search (the subject's monthly average is small, or few related
  keywords remain) — **say now that its detail sections will be thin.**

Ask whether to go on. **Do not continue until the user answers**; apply their changes to
`gm_scope.json`.

### Step 4 — Aggregate

```bash
python3 {SKILL_DIR}/_shared/render/global_aggregate.py aggregate \
  --targets "{WORKDIR}/gm_targets.json" --scope "{WORKDIR}/gm_scope.json" \
  --workdir "{WORKDIR}" --date <YYYY-MM-DD> \
  --out "{WORKDIR}/gm_result.json"
```

It writes `gm_result.json` (every number of the report) and `gm_keywords_<M>.tsv` — the cleaned
keywords of each country with their monthly average, which you read in Step 5.

### Step 5 — Distinctive-term candidates and topics (LLM) → gm_llm.json

Read **every** `gm_keywords_<M>.tsv` in full, then save `{WORKDIR}/gm_llm.json`:

```json
{
  "unique_candidates": {
    "kr": [{"expr": "<term as it appears in kr keywords>", "gloss": "<short meaning in REPORT LANGUAGE>",
            "equivalents": {"jp": ["<same meaning, as typed in jp>"], "us": ["<same meaning, as typed in us>"]}}],
    "jp": [], "us": []
  },
  "themes": [
    {"name": "<topic in REPORT LANGUAGE, 1-3 words>",
     "match": {"kr": ["<word as typed in kr keywords>"], "jp": ["<word as typed in jp>"], "us": ["<lowercase word as typed in us>"]},
     "leads": {"kr": [{"words": ["<word kr leads with for this theme>"], "gloss": "<short meaning in REPORT LANGUAGE>",
                       "equivalents": {"jp": ["<same meaning, as typed in jp>"], "us": ["<same meaning, as typed in us>"]}}],
               "jp": [], "us": []}}
  ]
}
```

**`unique_candidates`.** For each country, pick **10–18 terms** that people there seem
to attach to the subject noticeably more than people in the other countries would.

- What qualifies: a retailer or sales channel, a community or review site, a local system, program,
  event or sale, a product form or colour name, a local concern, a local trade or academic term.
- What does **not**: the subject's own spellings;
  **intent words every country uses** (difference, order, how to use, effect, review, price,
  recommendation, best, what is) and **the category's basic vocabulary** (the generic product noun,
  a spec every product has); place names; a term that appears in only one keyword.
- `expr` must appear **literally** in that country's keywords, in at least two of them. Prefer the
  shortest form that is still unambiguous — the code matches it as a substring (English and numbers
  on word boundaries).
- `gloss` — a few words in REPORT LANGUAGE saying what the term is.
- `equivalents` — for **each other country**, the ways the same meaning is typed there (lowercase
  for English; several variants when there are several natural ones; `[]` only if there truly is no
  counterpart). **Be thorough.** The code decides by looking for these strings in the other
  countries' keywords: a missing counterpart makes a term look distinctive when it is not. For a
  local institution, give its functional counterpart in the other country (a local community site ↔
  the other country's community sites).
- Avoid a counterpart string that is a fragment of unrelated words (a 3-letter string inside longer
  words in a language without spaces); choose a longer, safer form.

The code then keeps a candidate only when (1) it appears in two or more of that country's keywords,
(2) the search-volume share of the counterparts in every other country is under one tenth of this
country's share, and (3) its monthly average is 50 or more. Expect many candidates to fail — that
is the check working. Do not pad the list to make more pass.

**`themes`.** Sort **all** the related keywords of every country into **12–20 topics**, and for the
topics the countries search differently say which word each country **leads with**. The report shows
two things from this one list: a table of the topics with each country's main keywords (and a
CSV file with the topic of every keyword), and below it a card
for every topic where the countries really differ. The code decides both; you only propose.

**Cover the keywords.** Read down each `gm_keywords_<M>.tsv` from the top and make sure every large
group of keywords has a topic: searches that name a brand or a product line, searches asking for a
recommendation, and every other large group you see in the lists. Do not stop at the topics that look different between the countries — a topic
both sides search the same way still belongs in the table.

- `name` — the topic, in REPORT LANGUAGE, 1–3 words. Name it by what the keywords are about.
- `match` — for **each compared country**, the words that mark the topic **in that country's
  keywords**, exactly as typed there (lowercase for English). List every natural variant you see:
  the code collects every keyword containing any of them (substring; English and numbers on word
  boundaries), sorts them by volume and sums them. You do not pick the keywords — the code does.
  English words match whole words only, so give the singular and the plural separately
  (the plural is not caught by the singular).
  - For a topic made of names (brands, shops, people), the names themselves are the matching words.
  - **Avoid one- or two-character words in languages written without spaces** — they sit inside
    unrelated words and pull in the wrong keywords. Use the longer form people actually type.
  - A country with nothing for a topic gets `[]`.
- `leads` — only for a topic the countries search **differently**: for each compared country,
  **up to 3** words that country leads with inside the topic. Leave `leads` out of a topic that
  shows no difference.
  - `words` — the word as typed in that country's keywords (add spelling variants of the same word;
    the first one is displayed). It should also be caught by that country's `match`.
  - `gloss` — its meaning in REPORT LANGUAGE, a few words.
  - `equivalents` — for **every other compared country**, how the **same thing** is typed there.
    Be generous and honest: list every way it could be typed, including the plain translation.
    Leaving this thin to make a word pass produces a false card.
  - A country with nothing distinctive in the topic gets an empty list. That is normal.
- Give only the countries in this run as keys of `match`, `leads` and `equivalents`.

How the code judges:

- **Topic table.** It collects the keywords of every topic and reports how much of each country's
  related search volume the topics cover. The table is shown only when
  the topics cover **at least 70% in every country** (see "Fill the gaps" below).
- **Difference cards.** A topic can become a card only when **every** compared country has
  matching keywords with a monthly average total of 50 or more.
- A lead word **passes** when its monthly average is 50 or more, it is at least 5% of this
  country's topic, and, in **every** other country,
  the share of its `equivalents` inside that country's topic is at most **one third** of the
  word's share inside this country's topic. So a word both countries use in the same proportion
  fails, even when it is the top keyword on one side.
- A topic with **no passing lead word gets no card** — it stays in the table. Expect most topics to
  have no card; that is the check working.
- Up to 5 cards are shown (countries with a passing word first, then the largest gap).

```bash
python3 {SKILL_DIR}/_shared/render/global_aggregate.py enrich \
  --result "{WORKDIR}/gm_result.json" --workdir "{WORKDIR}" \
  --llm "{WORKDIR}/gm_llm.json" --lang <LANG>
```

It judges the candidates, collects the keywords of each topic, and writes
**`gm_digest.md`** — every number you may use in the texts, already formatted the way the report
shows it. It also prints which sections the report will have and **which insight tags are allowed**.

**Fill the gaps — once.** `enrich` prints, per country, how much of the related search volume your
topics cover and the largest keywords that fell into **no topic**. Read those lists: add the
missing matching words to the topic they belong to, or add a topic for a group you missed, then run
`enrich` again. One round is normally enough; do a second only if a country is still under 70%.
Do not invent a catch-all topic or stretch a matching word just to raise the figure — keywords that
truly belong nowhere stay in "Other", and the report says how large that is.

### Step 6 — Write the texts (LLM) → gm_narrative.json → check

Read `{WORKDIR}/gm_digest.md`, then save `{WORKDIR}/gm_narrative.json`:

```json
{
  "overview": "2-3 sentences",
  "insights": [
    {"tag": "size", "title": "one-line conclusion", "text": "1-2 sentences of evidence",
     "stat": ["<one number from the digest>", "<what the number is, short>"]}
  ],
  "theme_notes": {"<theme name exactly as in the digest>": {"title": "one-line conclusion", "text": "1-3 sentences"}},
  "expr_note":   {"top": "one sentence across the countries", "kr": "one sentence", "jp": "one sentence", "us": "one sentence"}
}
```

**Rules for every text**

- **Language** = REPORT LANGUAGE. Keywords, spellings and terms stay exactly as searched, and
  **always inside quotes** (`'…'`); add a short gloss in parentheses when the reader may not read it.
- **Numbers come from the digest, copied exactly** — same digits, same unit, same sign. Never
  compute a new number (no differences, no ratios, no "about N times", no rounded versions). Every
  volume is a monthly average; say so where it is not obvious. Small counts ("3 countries") are fine.
- **Say what is different, not what the table already shows.** Do not restate the size row by row.
- **Wording that is not allowed**
  - "market size", "largest market" and similar — this is Google search volume, so write
    "search size" / "searched more".
  - anything claiming a term exists **only** in a country or is absent elsewhere. Write "searched
    markedly more in X" or "stands out in X". The comparison is within the looked-up keywords.
  - calling two countries "similar" / "about the same" unless the digest lists them as within 10%.
  - a ranking sentence that includes a country marked NOT COMPARED.
  - advice or next steps ("should enter", "we recommend") — the report states findings only.
  - Markdown. For emphasis use `<strong>…</strong>` only, and sparingly.
- South Korea's figure leaves NAVER out. **Do not add a caveat sentence about it** in these texts —
  the cover and the method section state the basis. But never write that Korea "searches less than"
  another country as a statement about interest in general; keep it to "on Google".

**`overview`** — 2–3 sentences for the cover: which country searches the subject most and where it
is growing, then the most notable difference in *how* it is searched. If a country is NOT COMPARED,
say so in one clause.

**`insights`** — one card per section the report has, in the order of the page, using only the tags
`enrich` printed: `size` (always first) · `theme` · `expr`. So up to 3 cards (2 or more
whenever two tags are allowed).

- `title` — the conclusion in one line, as a statement (not a label, not a question).
  It must read in the report language alone: give a foreign search term as its meaning here and
  keep the original for `text`.
- `text` — 1–2 sentences of evidence with the numbers behind the title.
- `stat` — the single most telling number for the card, copied from the digest, and a short label
  saying what it is (country + what is measured).
- `size`: the size relationship between the countries. `theme`: the single clearest contrast among the words marked
  `MAY STATE` in the digest.
  `expr`: what each country attaches to the subject.

**`theme_notes`** — one entry per theme the digest lists under "themes compared", keyed by the theme
name exactly as written there.

- `title` — one line built **only from the words the digest marks `MAY STATE`**: "country A
  searches X" is allowed only for such a word. A country with no `MAY STATE` word is left out of
  the title or described neutrally (it searches the theme in several words). A word marked
  `MUST NOT STATE` must not appear in the title — the other countries search the same thing, and
  `check` rejects it.
  **Write the title so that it reads in the report language alone**: a word from another country's
  language goes in as its meaning, not as the word typed in that country. The reader may not read that language. The original stays in `text` (in
  quotes, with its meaning) and the card shows it. `check` rejects a title carrying such a word.
- `text` — 1–3 sentences: the passing words with their numbers from the digest, and where it helps,
  how small the same-meaning words are in the other countries (the percentages in the digest).
  Do not build a contrast out of each country's top keyword when those words did not pass.
- **Never compare a theme's total between countries** (the number of related keywords differs by
  country). Omit the whole key when the digest lists no themes compared.

**`expr_note`** — `top`: one sentence contrasting the countries; then one sentence per country
naming the kinds of terms that stand out. Omit a country with no passing term, and omit the whole
key when the report has no distinctive-term section.

```bash
python3 {SKILL_DIR}/_shared/render/global_aggregate.py check \
  --result "{WORKDIR}/gm_result.json" --narrative "{WORKDIR}/gm_narrative.json" --lang <LANG>
```

It rejects numbers that are not in the digest, the wording listed above, and wrong tags. **Fix the
text and run it again until it passes.** Fix by rewriting the sentence — never by editing
`gm_result.json` or the digest.

### Step 7 — Render the HTML

```bash
python3 {SKILL_DIR}/_shared/render/render_report.py --skill global-market \
  --result "{WORKDIR}/gm_result.json" \
  --narrative "{WORKDIR}/gm_narrative.json" \
  --lang <LANG> \
  --out "{WORKDIR}/global-market-report.html"
```

### Step 8 — Tell the user

Write this message in REPORT LANGUAGE, keeping the paths and the command exactly as they are:
```
✅ Search comparison by country created: {WORKDIR}/global-market-report.html
Open it in a browser: search size and growth by country, search topics and themes compared across countries,
distinctive terms and words are on one page. The figures are Google search volume (monthly average
of the last 12 months).
Open it immediately on macOS: open {WORKDIR}/global-market-report.html
```

Then add, in one or two sentences, the single most notable finding. Do not repeat the report.
