# Trend Issue Report · Execution procedure

Numbers are computed by `scripts/tir.py`; you (the LLM) write only the issue type names, the
one-line descriptions and the interpretation in Step 6. `WORK` below is this run's working
folder — keep every intermediate file there.

```bash
SAFE=$(echo "<SEED>" | tr ' /\\:*?"<>|' '_')
WORK="$PWD/tmp/reports/listeningmind-trend-issue-${SAFE}-$(date +%Y%m%d-%H%M%S)"; mkdir -p "$WORK"
```

## Step 0 — Start questions

**Personal data comes first** · If the user's message contains personal data (phone number,
email address, ID / card / account number), stop here and ask them to resend it without that
part. Zero MCP calls before that is settled.

Ask these in one AskUserQuestion. Skip anything the user already said.

- **Market / language** · `kr` · `jp` · `us`. This sets `gl` on every call and the report language.
- **Method**
  1. **Keyword only** · just the keyword given. If there are few issues, do not widen — the
     scarcity is itself the finding.
  2. **Widen to category** · add category seeds you judge relevant (e.g. a mosquito mat →
     insecticide, mosquito). For a company keyword, add its main sub-brands.
  3. **Connected brands** · use cluster_finder to find brands searched alongside, and compare
     3–5. Say in the option text that **this needs an account with cluster_finder access**. If
     it fails on permissions, pass on the reason and ask whether to fall back to method 1 or 2.
- **Reference brand** · only when the keyword is a category or generic word. Offer 2–3 leading
  brands plus **"no reference brand — classify by issue type"**. If the keyword is itself a
  brand or product, that is the reference brand; do not ask.

Record the method and reference brand in `meta.json` so they appear in the report header.

## Step 1 — Notation check

Try 2–3 spellings (spaced, unspaced, English model name). Count how many of the returned
issues actually concern the keyword and keep the most accurate spelling.

Spaced spellings pull in large volumes of unrelated issues that share only one word. In a real
run, the spaced Korean spelling of "electric blanket" matched 1,375 issues, but **0 of the top
100 were about electric blankets** — car and EV issues had matched on the first word alone.

- Longer windows (365 days) match more loosely, so inspect the top 100 yourself.
- Tell the user which spelling you chose and why, in one line.
- **Do not merge the other spellings into the analysis.** Use only the chosen one, and note in
  a footnote that the others were checked but not merged.

## Step 2 — Collect

Default window is 14 days + 90 days. Use `sort=score`, `limit=100`,
`response_format=download_url`.

- **100 issues per call is the ceiling.** If `total` exceeds 100, fetch **`sort=date` 100 more
  for the same seed and window and merge them**, because score-sorted results drop recent
  low-score issues. Note "M of N, combining the top 100 by score and the latest 100".
- For methods 2 and 3, if brand issues are scarce (a handful over 90 days), widen to 180 days
  and add seeds. Say "there are almost no direct issues" in the first sentence of the summary.
- Seasonal products: pick a window that includes their season.
- Short seed names pull in unrelated issues that merely share the name. If a seed is almost
  entirely noise, note that you dropped it.

### Method 3 — connected brands

Call `cluster_finder` (`data_type: all`, `hop: 2`) for relations (`rels`) and communities. From
nodes that do not contain the seed name, pick brands, makers and product lines. Present them
with AskUserQuestion (multiSelect), one line each saying which searches connect them; attach
monthly volume from `keyword_info` as a size cue. The seed is always included — aim for 3–5
total. Fetch `trend_finder` for each chosen brand over the same window.

## Step 3 — Merge

```bash
python3 "$SKILL_DIR/scripts/tir.py" merge \
  --seed "<seed name>=$WORK/tf_a.json" --seed "<seed name>=$WORK/tf_b.json" \
  --out "$WORK/merged.json"
```

Identical keywords collapse into one, keeping which seeds they came from. Duplicate counts are
computed, not estimated.

## Step 4 — Classify

```bash
python3 "$SKILL_DIR/scripts/tir.py" classify --merged "$WORK/merged.json" --lang <kr|jp|us> \
  --out "$WORK/classified.json"
```

The five-word rule is applied by code. `kind`, `desc` and `risk` come back empty — you fill
them in Step 6.

**Risk words raise candidates, they do not decide.** The word list (safety, legal, reputation,
service — in the report language) is matched against the keyword, summary and key phrases, and
each hit is recorded in `risk_candidate` together with the surrounding text. A plain string
match cannot tell whether the word carries its meaning: in Korean 「자연기화식」 contains 연기
(smoke) across a syllable boundary, and 「유해가스 제거」 is a product claim, not a hazard.
**You decide in Step 6**, reading the surrounding text.

## Step 5 — Match

Fetch AI Overviews first, then top up with SERP only where needed.

- **AI Overview in batches** · `ai_overview` with `volume_threshold: 0`, `limit: 1000`,
  `download_url`. Seeds that expand into many related keywords crowd out low-volume recent
  issue keywords, so send **20–30 keywords per call**.
- **SERP top-up** · `serp` takes one keyword per call. Only fetch (a) keywords not matched in
  the batch, (b) keywords with no AI Overview, (c) top-score and risk issues.
- If a result is empty or collected more than a year ago, retry with the representative
  spelling.

```bash
python3 "$SKILL_DIR/scripts/tir.py" match --classified "$WORK/classified.json" \
  --aio "$WORK/aio.json" --volumes "$WORK/kw.json" --out "$WORK/data.json"
```

Volume comes from `keyword_info` (`ads_info`) for every issue keyword and seed. When a keyword
returns no volume, look for the representative spelling with `intent_finder` and query again;
if there is still nothing, leave it as no data.

## Step 6 — Write (the only step that is yours)

```bash
python3 "$SKILL_DIR/scripts/tir.py" brief --matched "$WORK/data.json" --out "$WORK/brief.md"
```

Read `brief.md` and fill these fields in `data.json`:

- **`kind`** · the issue type. With a reference brand, use brand relevance (direct / mentioned
  alongside / competitors only / category). Without one, use issue types (new product ·
  recommendation · price · safety · advertising · other). Rename or add types to fit the
  category, but **more than 7 types stops the render.**
- **`desc`** · one sentence saying what this issue is (an incident, a product, a broadcast).
  Distinguish the issue record date from a launch or incident date found in a source.
- **`drop`** · a reason here removes the issue from the report.
- **`top`** · `true` puts it in the key issues (max 10). Choose by score, keep one
  representative per repeated topic, and **include risk issues even when their score is low.**
- **`risk`** · the words that genuinely signal danger **to the brand, product or category**.
  Read the surrounding text shown under each candidate. Figurative use ("explosive
  popularity"), product claims ("removes harmful gases"), product names ("Fire TV") and
  syllable overlaps are not risks — leave `risk` empty for those. **A word not in the
  candidate list can still be a risk**: the list is a reminder, not the definition. Set
  `risk_done` to `true` once judged; the render stops while any candidate is unjudged.

Then write `meta.json` — the keys are listed in `report-features.md`.

## Step 7 — Render

```bash
python3 "$SKILL_DIR/scripts/tir.py" render --data "$WORK/data.json" --meta "$WORK/meta.json" \
  --lang <kr|jp|us> --out "$WORK/index.html"
```

The render stops if `kind` or `desc` is empty, or if there are more than 7 types. Afterwards
check the page at desktop (1280) and mobile (390) for console errors and horizontal overflow,
then publish it as an artifact.
