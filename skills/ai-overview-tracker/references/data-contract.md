# Data contract — ai_overview and serp (measured 2026-12-28, API v1.0.41)

What the two tools return, what the empty answers mean, and the traps this skill handles. Every statement here was checked on
real responses (a pre-development probe and the T7 run of 30 serp calls) unless marked `[assumption]`.

## ai_overview — first diagnosis

- Input: seed keywords (1–100), `gl`, `limit` (top N by volume), `volume_threshold` (default 10).
- It expands the seeds into related keywords and returns, **only for keywords whose stored screen shows an AI Overview**, the
  full AIO body and its references. `summary.aio_count` = the number of items returned. It fills up to `limit` with keywords that
  have an AIO and skips those that do not: a seed whose own screen has no AIO (checked with serp) was simply absent from a
  `limit 10` answer that still had 10 items. So **no AIO appearance rate can be computed from it** (D2). Seven seeds × limit 30
  returned 30 each.
- Each item: `keyword` · `feature_type` "aio" · `volume` (monthly average) · `collected_at` (when the stored screen was taken) ·
  `data` (the AIO block: `text_blocks`, `references`).
- Cost: `cost_detail.total_cost` 2 per call, whatever the `limit` (30 and 100 both 2 on 2026-12-28; 300 also 2 on 2026-12-30 —
  10 seeds, `total_keywords` 762, `aio_count` 300, file 2.07 MB · skill-value review comparison S3 q3). The first diagnosis uses 300.
- Items are sorted by volume, so brand searches ("달빛렌터카 장기렌트") fill the top: with one seed and `limit 30`, 20 of 30
  were brand keywords (same comparison). Hence `kw_type` and generic-first rates (D18).
- `response_format: download_url` → the file holds **the item array only**; `summary` and `cost_detail` are in the response body.
- Space-only variants come back as separate items with their own screens (e.g. "모델y" / "모델 y"), same volume (D3).

## serp — baseline and monthly check

- Input: one `keyword`, `gl`, `features: ["ai_overview"]` (one feature at most), `device` mobile (fixed).
- It returns the **last stored** mobile screen, not a live search. `collected_at` = when that screen was stored.
- Cost: 0.1 per call — also when there is no stored screen.
- `download_url` → the file holds **the block array only** (`data`); `collected_at` and `cost_detail` are in the response body.

### The four states (D13)

| Response | State | Meaning | Counts as |
|---|---|---|---|
| `result` not OK/SUCCESS, or the call failed | `error` | no information | left out of every denominator, retried once |
| no `collected_at` key (it is left out, not null) or `null` · `data: []` | `no_snapshot` | no stored screen for this keyword | left out of every denominator; never "disappeared" |
| `collected_at` + a block with `type: ai_overview` | `aio_present` | the stored screen shows an AIO | valid screen with an AIO |
| `collected_at` + `data: []` | `snapshot_no_aio` | the stored screen has no AIO | valid screen without an AIO — the only state that can mean "disappeared" |

Probe responses (2026-12-28): "선크림 추천" → date + 1 block · "유튜브" → date 2026-12-02 + `[]` · a made-up keyword → no
`collected_at` key + `[]`. The tool description says the same ("data [] … the feature simply did not appear on the stored
snapshot"; "collected_at: null if no stored data").

In T7 the serp `collected_at` of all 30 keywords equalled the `ai_overview` `collected_at` of the same keywords: both read the
same stored screens.

## Rates by mode (what the denominator is)

| Mode | Source | AI Overview rate | Mention / citation |
|---|---|---|---|
| Seed first diagnosis | `ai_overview` | **none** — it returns only keywords with an AI Overview (D2) | n / AIO returned · citation n / AIO with a references key |
| Keyword list (first diagnosis = baseline) | `serp` per listed keyword | **n / N listed** (`aio_rate_list`: no_snapshot and error count as not shown) and **n / valid screens** (`aio_rate_valid`) | n / AIO · n / N listed · citation as above |
| Monthly check (both modes) | `serp` per registered keyword | n / valid screens (`aio_rate_valid`) and n / registered (`aio_rate_list`) | n / AIO · n / valid screens |

A keyword list has no volume (this skill never gives volumes): the volume column stays empty, volume-weighted rates are
`not_computable`, and core keywords for the `review` alert are the first 20% of the list in its order.

## The AIO block

```
text_blocks[]   paragraph · list (nested list[] items) — snippet · bold[] · emphasis[] · snippet_links[{text,url}] ·
                reference_indexes[] (which references back the unit) · is_heading · follow_up_queries
references[]    index · title · snippet · source · url · origin_url
```

- Some AIOs come **without a `references` key** (4 of 30 in a US local seed) — citations are unknown there (D6).
- A reference may have **no url** with `source: "Google"` and an address in the snippet — a Google Maps place card (D7).
- A reference url may be a **Google redirect** `/goto?url=…` with no host; `source` names the site (Instagram, Yelp …). The host
  cannot be read, so it is `unknown` and its citation cannot be judged (D7, seen in a US seed).
- `google.com/search?…prds=…` is a Google Shopping card (D8). `m.` / `www.` hosts appear for the same site (D9).

## Traps and where they are handled

| # | Trap | Handled |
|---|---|---|
| D1 | stored dates differ per keyword (KR mostly last month, US up to 10 months back) | scope line date range · stale warning (> 30% older than 90 days) `[assumption]` · forward-moving pairs only |
| D2 | ai_overview returns AIO keywords only | first-diagnosis rates over "AIO returned"; never a baseline |
| D3 | space variants | merged on spaces removed for the diagnosis; registered keyword fixed for monitoring |
| D4 | owner domains | candidates (stem · title_match) approved once on the screen; exact host or dot-subdomain |
| D5 | short aliases | held until confirmed; NFKC; any alias of ≤ 3 characters only as a word of its own (a Korean particle may follow); never inside a not_brands phrase |
| D6 | no references key | out of citation denominators, counted |
| D7 | no url / redirect | google_maps_card · unknown |
| D8 | shopping card | google_shopping_card · with maps cards and unknown hosts, not ranked (card_sources) |
| D9 | m. / www. | merged for display, raw kept |
| D10 | 0% | a result, with n/d |
| D11 | citation > mention | shown as is |
| D12 | cost | 2 per ai_overview call (any limit) · 0.1 per serp keyword |
| D13 | empty serp | four states |
| D14 | AIO volatility | observed / confirmed · minimum sample |
| D15 | denominator trap | mention/citation changes on both-AIO pairs only |
| D16 | dictionary change | versioned; recomputed from raw bodies or stopped; never an alert |
| D17 | earlier date than before | regressed, not compared |
| D18 | brand keywords | kw_type brand / generic; generic-first rates; a competitor's own name search is no fix-first item |
| D19 | few generic keywords | limit 300 · `generic_short` under 30 |
| D20 | same-name other company / group affiliate | not_brands: no mention inside one; keyword → other_company, out of rates |
| D21 | unrelated searches in the seed expansion | off_topic terms (STEP 2b) → out of rates and the domain ranking |

## Labels

- `[actual data]` — returned bodies, references, dates, and the fixed arithmetic on them.
- `[estimate]` — candidates and picks the scripts propose (owned-domain candidates, fix-first items), competitors' official domains counted by default.
- `[assumption]` — thresholds and unit costs (90 days · 30% · 2 · 0.1 · cap 50 · limit 300 · 30 generic). The minimum sample (10 pairs · 50%) and the alert values (top 20% · −10%p · 2 runs in a row) are confirmed (owner approval 2026-12-29).
- `[data gap]` — no_snapshot · error · not_returned · no_references_field · unknown hosts.

## Limits

- One stored mobile screen per keyword. The refresh cycle of stored screens is not documented (KR mostly within a month in
  December 2026; US older) `[assumption]` — two runs in a row without a refresh raise `collection_check`.
- Not covered: real impressions or clicks, AI Mode, ChatGPT, Gemini app, Naver AI Briefing, desktop screens.
- One call at a time per account (`Too Many Requests` otherwise).
