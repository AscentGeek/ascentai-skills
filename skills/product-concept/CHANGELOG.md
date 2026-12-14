# CHANGELOG · lm-product-concept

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
