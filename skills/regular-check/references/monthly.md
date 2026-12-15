# Monthly check · procedure

Output language = report language (`--lang`). Search terms stay in the market's language.
At the top of every Bash command discover `SKILL_DIR` (SKILL.md). `{WORKDIR}` is one folder per
customer that is **reused every month** — the state file lives there.

```bash
WORKDIR="$PWD/regular-check/<customer>"; mkdir -p "$WORKDIR/raw"
```

If the user uploaded last month's `state.json`, copy it to `{WORKDIR}/state.json` first.

**Timing.** The base month is the last full month in the data. Run the monthly report early in
the following month; `rc.py build` stops when `--run-at` falls in the base month or before it.
When the user asks in a month's last week, offer the weekly digest instead and schedule the
monthly report for the first days of next month.

## Step 1 — Read the keyword list

Save a pasted list to `{WORKDIR}/keywords_input.tsv` exactly as pasted. Uploaded CSV · TSV · xlsx
files are read in place.

```bash
python3 "$SKILL_DIR/scripts/rc.py" ingest --in "<file>" --workdir "$WORKDIR" \
    [--brand "<name, when there is no brand column>"] [--sheet "<sheet>"] [--brands "A,B"]
```

It stops and lists the rows to fix when a group value is unknown. Group values starting with
고민 · 질문 · concern · question · 悩み become **concerns** (the whole value is the concern's name). Show the user the printed
counts (keywords · product lines · groups per brand) in one short block.

## Step 2 — Cost, then a yes

```bash
python3 "$SKILL_DIR/scripts/rc.py" plan --workdir "$WORKDIR" --market <kr|jp|us>
```

Tell the user: keyword count, `keyword_info` calls and Lima (2 Lima per call of up to 1,000
keywords), and — separately — that a cause search costs `cause_search_per_item_lima` per item plus
SERP (its cost is reported after the call) and will be asked about later. **Wait for a yes.**

Extra markets are separate runs of the whole procedure with `--market` (and their own Lima).
Only run them when the user turned them on.

## Step 3 — Search volume (keyword_info)

```bash
python3 "$SKILL_DIR/scripts/rc.py" request --workdir "$WORKDIR" --market <kr|jp|us>
```

For each `{WORKDIR}/requests/ki_main_NN.params.json`, **one at a time**:

```bash
python3 "$SKILL_DIR/scripts/mcp_cache.py" lookup keyword_info \
    --params-file "$WORKDIR/requests/ki_main_NN.params.json" --out "$WORKDIR/raw/ki_main_NN.json"
```

On a miss, call `keyword_info` with the file's contents (`keywords` · `gl` · `data_type` — `"all"` for
Korea, which adds age and gender shares; `"ads_info"` for Japan and the US, which have none)
plus `"response_format": "download_url"`, `user_query`, `"is_skills": true` and
`"skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}`. Then:

```bash
python3 "$SKILL_DIR/scripts/fetch_download.py" --url "<browser_download_url>" --sha256 "<sha256>" \
    --expect <item_count> --out "$WORKDIR/raw/ki_main_NN.json"
python3 "$SKILL_DIR/scripts/mcp_cache.py" store keyword_info \
    --params-file "$WORKDIR/requests/ki_main_NN.params.json" --file "$WORKDIR/raw/ki_main_NN.json"
```

The files must be named `ki_main_NN.json` — the build takes registered keywords from them first.

## Step 4 — What changed

```bash
python3 "$SKILL_DIR/scripts/rc.py" changes --workdir "$WORKDIR" --market <kr|jp|us>
```

It prints, per brand, the change lines (this month ≥ `min_volume` and ≥ `change_pct` away from the
same month last year, ranked by size of change × volume × group weight, at most one line per group
within a product line), the `cause_targets` (top `cause_top_n`) and `missing_in_raw` (registered
keywords the data has no row for — tell the user, do not drop them silently).

## Step 5 — Causes (ask separately)

Show the cause targets and the cost per item, and ask whether to run them. If no, skip to Step 6
without `causes`. If yes, for each target, **one call at a time**, each with the cache two steps
and the three logging fields:

| Call | Parameters | Save as |
|---|---|---|
| `intent_finder` | `keywords: [<target>]`, `gl`, `sort: "volume_trend"`, `limit: 100` | `raw/if_<n>.json` |
| `keyword_info` | the related keywords worth checking from that result (up to 1,000), `data_type: "ads_info"`, download_url | `raw/ki_cause_<n>.json` |
| `trend_finder` | `keyword: <target>`, `gl`, `period_days: 60` (retry once with 120 when empty) | `raw/tf_<n>.json` |
| `serp` | `keyword: <target>`, `gl`, download_url (`--collected-at` from the response) | `raw/serp_<n>.json` |

Save responses unchanged. Every link you cite later must come from these files.

## Step 6 — notes.json

`{WORKDIR}/notes.json` is the only thing you write. Numbers go in as tokens; the build replaces
them with sourced values and **stops** on a raw number (three or more digits, thousands separators
or %) or on causal wording (`causal_words` in config).

| Token | Shows |
|---|---|
| `[[v:키워드]]` · `[[v:키워드:2026-10]]` | volume this month · in that month |
| `[[yoy:키워드]]` · `[[mom:키워드]]` | change vs same month last year · last month (small-base and range rules applied) |
| `[[sum:키워드1;키워드2]]` · `[[sum:키워드1;키워드2:2025-11]]` | total of several keywords (identical typo variants counted once) |
| `[[sumyoy:키워드1;키워드2]]` | change of that total vs the same month last year |
| `[[ratio:키워드:2026-11:2026-10]]` | how many times the later month is of the earlier one |
| `[[demo:키워드:a50_ratio]]` | an age or gender share (Korea only · `f_gender_ratio`, `a30_ratio` …) |
| `[[link:URL|이름]]` | a link — the URL must appear in a raw file |

Keywords in tokens must exist in some `raw/ki_*.json`.

```json
{"brands": {"<brand>": {
  "headlines": {"<changed keyword>": "one plain sentence, may use tokens"},
  "causes": [{
    "keyword": "<one of cause_targets>",
    "title": "...", "summary": "...",
    "grade": "strong | medium | weak",
    "confirmed": true,
    "evidence": [{"label": "확인된 근거", "text": "... [[link:URL|기사]]"},
                 {"label": "함께 움직인 검색", "text": "X [[v:X]] ([[yoy:X]])"},
                 {"label": "근거 강도", "text": "why this grade"}]
  }],
  "concerns": {"<concern name as in the list>": {
    "answer": "a direct answer with tokens", "grade": "strong | medium | weak",
    "evidence": ["one line per supporting point", "what the data cannot answer"]}},
  "watch": [{"keyword": "...", "check": "what to look at next month"}],
  "followups": {"<last month's watch keyword>": "one-line reading"},
  "add_terms": ["terms worth adding to next month's list"]
}}}
```

- Without `headlines`, a neutral default sentence is used.
- **Grades**: strong = dates match and two or more independent sources plus searches that moved
  together; medium = one source or one SERP snapshot; weak = candidates only. With
  `"confirmed": false` the card says **cause not confirmed**; a confirmed cause needs at least one link.
- Write possibilities ("dates overlap with", "candidates are"), never causation.
- Without `watch`, last month's list is carried over and unconfirmed causes are added.
- **Concerns**: answer each concern in one or two sentences first, then the evidence. The page
  adds the concern's keyword table, their total and "who searches" (Korea) by itself. Say what
  the listed keywords cannot answer, and put the missing terms in `add_terms`.
- **First run**: there is nothing to follow up. Write only `watch` (what to check next month);
  the page shows the baseline and "what comes this month and next".
- `--notes <file>` reads another notes file (e.g. one per month) instead of `{WORKDIR}/notes.json`.

## Step 7 — Build

```bash
python3 "$SKILL_DIR/scripts/rc.py" build --workdir "$WORKDIR" --market <kr|jp|us> --lang <kr|jp|us> \
    --run-at <YYYY-MM-DD> [--actions "$WORKDIR/actions.csv"] [--columns "line,group,keyword,now,last,yoy"]
```

- `--run-at` is today's date (the retrieval date shown on the page and in the CSV).
- Action log CSV columns: `날짜,무엇,관련 키워드[,브랜드]` (also `date,what,keywords,brand`); several
  keywords separated by `;`. Logged actions stay in `state.json` for `keep_action_months`.
  The page compares the month before the action with the action's month, and puts this year's
  ratio next to **the same period last year** and **the category keywords of the same product
  line** — seasonal searches always look up against last month alone.
- Weekly runs saved in `state.json` (see `references/weekly.md`) are followed up automatically:
  each finding with `check` terms is marked confirmed (up `change_pct` or more on last year, or
  new), did not grow, or not on the list; `add_terms` from those weeks are suggested for next month.
- `--columns` maps the user's own form onto column ids (`brand, line, group, item, keyword, now,
  prev, last, yoy, mom, fetched_at, source`). It is saved in `state.json`, so later months keep it.
- Running the build twice for the same month is safe: the previous month's watch list is taken
  from the stored run, not from the file being overwritten.

## Step 8 — Check

```bash
for f in "$WORKDIR"/out/*/check_*.html; do python3 "$SKILL_DIR/scripts/verify.py" --workdir "$WORKDIR" "$f" --stamp; done
```

Exit 1 lists every problem. Fix the cause (usually `notes.json`), rebuild, check again. Never
edit the page by hand to make it pass.

## Step 9 — Hand over

Give the page (publish it as an artifact if the host supports it), the CSV(s), and `state.json`.
Say in one line that `state.json` must be kept and uploaded next month when the work folder is
not kept between conversations. Mention any keywords that were not retrieved.
