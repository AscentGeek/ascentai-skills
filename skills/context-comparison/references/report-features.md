# Required report features

Drawn in code by `scripts/cc.py render`. When you change the renderer, change this list and
`scripts/check_report.py` together. If `check_report.py` reports even one ✗, do not hand the report over.

## Screen order

The **path maps come first**, right below the header. Then the summary (with a one-line note that conclusions are based on
search volume), **"Similarities and differences by search volume"**, the similarities S1–S3, the differences D1–D3
(sorted by monthly volume), the to-dos, the right-before/after table and the chat.

**Collapsible sections.** Every section title is a toggle (click, Enter or Space) and the bar above the maps has
"Expand all" / "Collapse all". All sections start open. Jumping to the map from a keyword chip opens it if collapsed.

**Similarities and differences.** The report shows "Similarities" (S1–S3: shared branches as black both-sides rows with
each side's keyword monthly volume) before "Differences" (D1–D3). The size section has two tables **side by side**, numbers
only (no bars): left, branches both keywords take, ordered by the smaller of the two keywords' monthly volumes; right,
branches only one side takes, ordered by the keyword's monthly volume.

**Path analysis (from lm-search-context).** Selecting a keyword (map, table, chip, or a step in a similarity /
difference row) shows, under the maps (a bar that sticks to the bottom of the screen) and in the chat's selection bar,
**for each side** the path from that side's seed to the keyword (the row's own path when picked from an S/D card,
otherwise the most frequent one), how many sampled paths run through it, and "Analyze the {side} path". Analysis
fetches a SERP for every keyword on the path (① SERPs embedded when the report was built ② the page store ③ the
ListeningMind `serp` tool), then Claude returns JSON: final search purpose, a reading of the whole path, a per-keyword
reading with SERP evidence, verdict (met / partly / not met), 1-3 insights and 1-3 to-dos for the base side's marketer.
The result appears as a card in the chat and is saved to "Saved path analyses" (numbered cards, one open at a time,
"Show on map" / delete). Comparing two paths with each other is not offered (too open-ended); ask in the chat instead.
When the page cannot call Claude (a file preview) the same request is copied for the Claude chat; on ChatGPT it is
copied for the ChatGPT chat.

**Keyword search.** The search box above the maps matches keywords on both sides (spaces ignored), lists them by monthly
volume with the count, volume and which side has them. Clicking a result, Enter or "Find" selects the keyword, expands
both maps to it, highlights every path through it, and zooms to centre it; a side without it says so.

**Expand all · collapse all.** Each map header has "Expand all" / "Collapse all", and the view row above the maps has
"Expand both maps" / "Collapse both maps". Expanding shows every branch down to the map depth; while anything is expanded
the map is not height-capped, so labels stay readable and the page scrolls.

**One map large.** Above the maps, "Map view: side by side · {A} only (large) · {B} only (large)", and an "Enlarge" button
in each map's header, show one map at full width (press again for side by side). Selection, highlighting and path
analysis keep working.

**No path share.** Path share (how many sampled paths take a branch) is not shown or used anywhere: rows, tables,
hover cards, keyword search and the selection bar show monthly search volume and whether the keyword is on each side.
The maps order branches and size their lines by monthly volume.

**Search volume only.** The report never shows estimates (path share × seed volume). Sizes are the branch keyword's monthly
search volume.

**Volume first.** Path rows show the keyword's monthly volume.
Keyword chips, hover cards and the selected-keyword bar show monthly volume and whether the keyword is on each side.
The right-before/after table shows each side's keyword monthly volume (no bars), sorted by volume.
Non-marketing branches (stock price, jobs…) carry a "not a marketing signal" tag, are muted and sorted last.

1. **Header** · mode chip (시점 비교 / 키워드 비교), A → B cards, market, date, path and keyword counts per side
2. **Summary** (2-3 sentences)
   + **Differences D1…** (3-5), each tied to a **path change C#**: title, then the **path comparison** — the A-only
     path (green tag) and the B-only path (red tag) written out from the seed, the changed step highlighted, its monthly search volume,
     what it continues into ("이어서" / "그 전에") and where it rejoins — then the detail and keyword chips (monthly volume).
     Clicking a step selects that keyword
   + **Marketing to-dos M1…** (3-5; to-do, why = judgement citing D# and the SERP, how, keyword chips)
     + **SERP evidence** under every to-do, taken only from keywords on the changed paths: AI overview items (point +
       expandable excerpt + collection date) and organic result 1-3 items (rank · site, title, point). The title links
       only when the SERP has a real URL. The report is not built if a to-do has no evidence
   Clicking a chip selects that keyword (both maps + chat) and scrolls to the maps
3. **How big each difference is (search volume)** · `.svs` seed volume cards (A / B; time mode: past = 3-month average at
   that time, trend line with the past point marked) and `.sdgrid` with two `.ctb.imp` tables side by side: shared branches (A volume · B volume) and one-sided branches (volume).
   Difference cards carry `.gb` importance badges; path rows show monthly volume
4. **Two path maps** (the main view)
   - **Always left and right**: `#map-A` left (time: N months ago · keyword: seed), `#map-B` right (time: now ·
     keyword: comparison keyword). No stacked layout
   - Seed in the middle, left = before, right = after, **3 levels**, branch order and line thickness = monthly search volume
   - **Top 3 per level**, rest behind "+N more" (click expands, "− collapse" folds)
   - **Path colours (legend)** · a path segment is the same step sequence from the seed (e.g. seed → X → Y).
     **Black** = it exists on both sides · **green** = only on A (time: only in the past) · **red** = only on B
     (time: only now). **In keyword mode: blue = only the base keyword, orange = only the compared keyword**
     (`body.mode-keyword`), black stays "both"; the diff column also turns blue (base larger) / orange (compared larger).
     The header, legend and left map are labelled "기준". In keyword mode the seed's own name is ignored when matching
     (「나이키 신발」 = 「아디다스 신발」).
     Lines and keyword labels take the colour; "+N more" stays grey. Table rows carry the same
     both / A-only / B-only tag
   - Wheel zoom, drag to pan (8px threshold), ＋ / − / 맞춤 per map
   - **Hover a keyword** → its paths highlight **in both maps** and a card shows its monthly search volume and whether it is on each side, with "Ask about this" / "Select"
   - **Click a keyword** → selection pinned in both maps (ancestors expanded so it is visible);
     a side without it shows "이 쪽 경로에는 없음", or "맵 범위 밖" if it is deeper than 3 levels.
     Clicking empty map space clears the selection
   - **Keyword search** over both sides (ordered by monthly search volume, shows which side has it)
5. **Right before / after table** · searched right after / right before the seed: keyword + status tag and each
   side's monthly search volume (no bars); rows select the keyword. Below: shared / A-only / B-only keyword counts and Jaccard
6. **Question chat** about paths and marketing
   - Selected-keyword bar (monthly volume, on each side or not, clear)
   - Suggested questions: none selected → biggest difference / new flow (time) or how the audiences differ
     (keyword) / three marketing moves; selected → how it differs / before-after comparison / marketing with it
   - Evidence for answers: both sides' branches, the computed diffs, overlap, the report's summary · differences ·
     to-dos, embedded SERP snippets, and up to 20 paths per side through the selected keyword
   - Keywords in 「」 in answers become chips that select the keyword

## Differences by execution tool (`render --host`)

- **claude** · answers stream from the user's Claude (`sample`); the conversation is kept per viewer
  (`data/users/me/chat/…`, `db`); missing permission → guidance + "Open permissions"
- **chatgpt** · a question builds and copies a request text (data + earlier questions + question) to paste into
  ChatGPT, with "Copy again". No Claude wording in visible text, no saved chat

## What we do not do

- Stacked (top/bottom) map layout
- In-page SERP lookups (the chat uses the SERPs fetched when the report was built)
- Past-time-point SERPs (SERPs are current snapshots, also in time mode)
- Comparing more than two sides, or different markets on the two sides
