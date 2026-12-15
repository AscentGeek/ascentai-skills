# Weekly issues · procedure (optional, off by default)

Run only when the user turned weekly issues on. It reuses the monthly `{WORKDIR}` and its
`keywords.json`. **No browser tool → skip the whole weekly part and say so in one line.**

The weekly page is about this week's rising searches. It does **not** repeat the monthly snapshot,
"what changed" or the competitor table. Other countries are reference only; to-dos are written for
the customer's own market.

## Step W1 — Read Google Trends (browser)

Open the last-7-days rising list for the market and the user's interest category, e.g.
`https://trends.google.com/trending?geo=KR&hours=168&category=5` (5 = food & drink; ask which
category when unsure). Copy what the screen shows into `{WORKDIR}/raw/gt_<category>_<market>.json`:

```json
{"source": "<the URL you opened>", "captured_at": "<ISO time>",
 "items": [{"keyword": "...", "bucket": "2만+", "start": "12/10",
            "news_title": "...", "news_url": "<article URL or null>", "trends_url": "<item URL>"}]}
```

Copy only what is on the screen. When an article URL cannot be copied, leave `news_url` null and
use `trends_url` as the news link. When the category list is thin, the all-topics list may be read
into a second file — its issues are marked source `all`.

## Step W2 — Keep only what is attached to the customer's searches

```bash
python3 "$SKILL_DIR/scripts/weekly.py" filter --workdir "$WORKDIR" --gt "$WORKDIR/raw/gt_<...>.json" \
    [--brand "<brand>"] [--related "<rising term>=$WORKDIR/raw/if_w_<n>.json" ...]
```

An item stays when it shares text with a registered keyword or product line, or when its related
searches (an `intent_finder` result saved for that rising term — ask before spending on it) contain
a registered keyword. **Exit 3 prints one line saying nothing is attached — say that line and stop
the weekly part.** Do not pad the page.

## Step W3 — Judge each kept issue

For each item write a verdict: `direct` (about our products) · `via` (touches us through a
situation) · `watch` · `none` · `hold` (cannot tell yet). Attach supporting volume from a saved
`keyword_info` file and the news link. State the issue's source: `category` list, `all` list, or
`monthly` volume (an issue you found in monthly data, not in this week's list — say so).

## Step W4 — Closer look (only for issues that touch us strongly)

Only for `direct` issues (and at most two): ask for the cost first, then, one call at a time with
the cache two steps and the logging fields:

| Call | Parameters | Save as |
|---|---|---|
| `path_finder` | `keyword: <seed>`, `gl`, `time_point: "curr"`, `limit: 300`, download_url | `raw/pf_<n>.json` |
| `cluster_finder` | `keyword: <seed>`, `gl`, `data_type: "communities"`, `limit: 10000`, download_url | `raw/cf_<n>.json` |
| `keyword_info` | the cluster's keywords (up to 1,000), `data_type: "ads_info"`, download_url | `raw/ki_cl_<n>.json` |

Name the clusters you show (3–6, largest first) with short plain names and two example queries each.

## Step W5 — weekly.json and render

```json
{"brand": "...", "week": "2026-12-08~2026-12-14", "captured_at": "2026-12-15", "market": "kr",
 "issues": [{
   "keyword": "...", "market": "kr", "source": "category | all | monthly", "gt_file": "gt_food_kr",
   "verdict": "direct | via | watch | none | hold",
   "summary": "one line", "reason": "why this verdict",
   "evidence": [["<ki file>", "<keyword>", "<YYYY-MM>"]],
   "news": [{"url": "...", "title": "..."}],
   "deep": {"pf": "pf_1", "seed": "...", "cf": "cf_1", "ki": "ki_cl_1", "month": "2026-11",
            "clusters": [["<community id>", "<name>", ["<example>", "<example>"]]]}
 }],
 "todo": ["one line per to-do, for the customer's own market"]}
```

Text fields may not contain numbers (three or more digits, separators, %) — numbers come only from
`evidence`, the rising bucket and the closer look. An issue from a rising list needs a news link.

```bash
python3 "$SKILL_DIR/scripts/weekly.py" render --workdir "$WORKDIR" --spec "$WORKDIR/weekly.json" \
    --lang <kr|jp|us> [--terms "$WORKDIR/ko_terms.json"]
python3 "$SKILL_DIR/scripts/verify.py" --workdir "$WORKDIR" "$WORKDIR/out/<brand>/weekly_<week>.html" --stamp
```

**Korean report, Japanese or English search terms**: every such term on the page gets its Korean
meaning in brackets from `ko_terms.json` (`{"スンドゥブ": "순두부찌개"}`). When a term is missing the
render stops and lists all missing terms — add them (translate plainly, do not guess brand names;
write the brand in Korean reading) and render again.
