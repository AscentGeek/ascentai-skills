# CHANGELOG · lm-product-positioning

## v1.1.0 · 2026-12-17

- Message check shows its evidence: each criterion carries the number of AI Overviews that name it and the table is sorted by that
  number (it was in the order the LLM wrote) · the passages are always on the slide, highlighted (first criterion open, also in print) · a passage opens the full text and cited sources
- "Questions people ask" removed from the message check: they repeated the criteria · what to prepare moved to the "our product" column
- New `scripts/aio_evidence.py` cleans the AI Overviews · sentences in which the overview asks the user back no longer count as
  evidence (the vacuum example cited one) · `render_report.py` needs `--aio` · criteria take a regex as their 5th value · `check.source` is written by code
- Overviews that say the same thing count once (`check.aio_same`) · queries about a different product can be excluded
- Mobile: the message check stacks into one column (it stayed in two)

## v1.0.0 · 2026-12-09

- Path slide: blocks with no paths (before / after) are not drawn, and blocks are numbered in drawn order (an empty "paths after" block read "of 1 outgoing paths")
- Conclusion KPI: the category's one-year change is coloured by its sign (it was always shown as a decline)
- Step 0: when features are assumed, the confirmation warns that the result may be a general proposal
- `aggregate.py` no longer stops when a group has no volume a year earlier (prints 「1년 전 검색량 없음」)
- Other candidates are no longer path-checked (`path_finder` 4 → 2): their Step 4b AI Overview is the evidence for why they were not chosen
- Step 4b: check 2–3 core candidates against AI Overviews before fixing the core, so paths are never bought twice (self-check c11) · one AI Overview file per group (`lm_aio_<group>.json`) · too little data: ask before widening (c09)
- Path note no longer names the tool (path_finder) · JP 「AI概要」 in the check table · tables wrap on mobile (self-check c11 +180px)
- Source line under the message-check slide says "AI 개요 / AI概要 / AI Overviews" instead of naming Google
- Slide fit: evidence slides are fixed at 1280×720 and long lists were cut off at the bottom; the page now hides
  the last rows of the longest list on an overflowing slide (keeps 3 per list) and adds a "More +N" button
  that opens the full list in a pop-up (same as the concept report)
- Google volume outside Korea: read `total` when the response has no `gg`/`nv` split (US · JP send only `total`);
  found in self-check, same fix as lm-product-concept
- First proposal version · positioning from search data (intent_finder · keyword_info · path_finder · ai_overview)
- Aligned with the skill authoring guide: English SKILL.md and references · `## MCP call protocol` with the
  three standard field sections · Don'ts · "ask and stop" rule in the body · description with triggers in three
  languages and the boundary with lm-product-concept
- Single-skill layout: aggregator, path summary, renderer, template and CSS moved from `_shared/` into `scripts/`
- Report language `--lang kr|jp|us`: report UI strings moved from the template into `labels/positioning.{kr,jp,us}.json`;
  market and report language are confirmed at Step 0
- Search volume is Google (`gg`) only (was Google + Naver `total`) · the source line says Google for every market
- `scripts/mcp_cache.py` replaced with the kit original (adds `serp` · failed-response guard · wider cache-key exclusion)
- Report CSS uses the brand tokens (`--accent: #7F18FF` · `--hl: #FF247A`) · increases shown in LM Violet
