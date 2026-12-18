# CHANGELOG · lm-product-concept

## v1.1.0 · 2026-12-17

- Fill the gaps (Step 4b): after the first grouping, representative queries of every situation go to `intent_finder` once, and
  the missed queries get volumes and are regrouped · `cluster_finder` returns only queries searched together with the seeds, so
  large ones were missing (tumbler KR: 「세라믹 텀블러」 1,150 a month) · about 4 Lima more per run
- The situations to pick from are shown on a page, not as a chat list (Step 4d · new `pickpage`): number, volume bar, 24-month line, growth and the 5 most searched queries per row, recommendations marked, each row opening all of its queries · the user answers in the chat with the numbers · the chat list remains for hosts that cannot show a page
- The list to pick from shows the 5 most searched queries under each situation (word-order and spacing variants count as one)
- The user picks 1–3 situations (Step 4d) instead of the top 3 by volume being taken · recommended: the two largest + the fastest
  growing (100+ a month · no single query over 80%) · a pick of 1 or 2 is used as is, giving a 5- or 8-slide report · report wording "top 3" → "picked"
- Up to 20 situations in the list (was 15) · situations with no search volume are left out
- Ranking slide redrawn: the map is gone · one row per situation in rank order with a volume bar, year-over-year change and its
  largest queries · a 24-month line per situation, so a one-off surge can be told from steady growth · only the three fastest
  growing (100+ a month) stand out with ▲, other changes are grey · clicking a row opens all of that situation's queries · situations that get a concept are purple
- Ranking slide lighter to read: two queries per row (the rest under +n), plain +n instead of a pill, fainter lines, only the picked situations in bold, volumes right-aligned before the bar
- New AI Overviews slide per concept (8 → 11 slides): features, usage scenes and brands sit together, and selecting one shows the
  overview passages it came from, highlighted; a passage opens the full text and cited sources · no extra Lima, the data was already there
- Board keeps the conclusion only (needs with their top queries · proposals) · the evidence slide is now search data only
- Brand counts also count overviews of the same product once, as features already did · `detail` needs `--aio lm_aio.json`
- Growth rates round the same way in sentences and tables (858.5% showed as +858% and +859%) · the query table's growth header always takes two lines

## v1.0.0 · 2026-12-09

- Evidence slides: when a slide still overflows, query names are cut to one line (full name on hover and in More), then the product table shrinks to 3 rows, then the query table to 3 rows, so the source line is never cut (examples: KR 9px · JP 42px · US 97px)
- Too little data: if seed 1 comes back empty or under 30 queries, ask before widening the category · `collect` no longer stops on an empty `cluster_finder` result (self-check c09)
- Mobile (390px): ranking-table headers and situation names may wrap · Japanese headers such as 「増減率(前年比)」
  pushed the page 20px wider (self-check c11)
- Google volume outside Korea: read `total` when the response has no `gg`/`nv` split (US · JP send only `total`);
  found in self-check c10, where every US query counted as 0
- First proposal version · Product Concept Discovery (cluster_finder · keyword_info · ai_overview)
- Aligned with the skill authoring guide: English SKILL.md and references · `## MCP call protocol` with the
  three standard field sections · Don'ts · description with triggers in three languages and neighbour-skill boundaries
- Single-skill layout: renderer, aggregator and template moved from `_shared/` into `scripts/` · report UI labels
  (kr · jp · us) in `labels/`
- `scripts/mcp_cache.py` is the kit original plus the two-line `cluster_finder` fix from search-cluster
  (a download_url file has no `data` envelope, so the original counted 0 records and refused to cache it)
- Report template uses the brand tokens (`--accent: #7F18FF` · `--hl: #FF247A`) · increases shown in LM Violet
