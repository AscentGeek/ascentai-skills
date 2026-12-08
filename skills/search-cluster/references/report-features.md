# Required report features

The report's features come from `scripts/scl.py` (the HTML skeleton) · `scripts/page.js` (map · chat) ·
`scripts/page.css` · `scripts/labels.json` (kr · us · jp strings).
When you change them, change this list and `scripts/check_report.py` together. After Step 6, if `check_report.py`
reports even one ✗, do not hand the report over.

## Screen order (keep the content short)
1. **Header** · seed, market, date, the seed's monthly volume · keyword count · cluster count · connection count
2. **Cluster map** (top of the page · right below the section bar) (the main feature · a canvas mass map, the shape
   of the "Cluster Finder Test 1123" lab screen)
   - A point = a keyword (size = monthly volume, a small point when volume was not fetched), colour = cluster,
     line = a co-search connection
   - **Two-stage layout** · ① ForceAtlas2 inside each cluster (gravity 0.65 · strongGravity · scalingRatio 10 ·
     raised from the service default gravity 0.05) → spread evenly inside a circle by rank from the centre (keeping
     the angle, mixing in 20% of the original distance) — the keywords hanging off the hub fill a mass instead of
     forming a ring
     ② treat each cluster as a circle (radius ∝ √keyword count), pull them with a log weight on connection count and
     place them almost touching (gap 3), the seed's cluster in the middle. The seed is pinned, so it looks the same
     every time it is opened
   - Edges inside a cluster are drawn dark on top of the points (the hub's star shape); edges between clusters are
     grey, below the points
   - Cluster boundary (a convex hull with the outermost 3% from the centre removed, filled lightly in the cluster's
     colour) · cluster name ("A · hub", at the centre of the mass, in the cluster's colour, largest clusters first so
     they do not overlap) · keyword names (by descending volume, without overlapping)
   - The seed gets no extra outline (only the selected or hovered keyword is outlined)
   - **Cluster size basis** (picked in the map header): keyword count (default, radius ∝ √keyword count) / search
     volume (the sum over the keywords whose volume was fetched; the spread is wide, so area ∝ √volume with a
     minimum size).
     Changing it recomputes only ② — the mass sizes · layout · cluster-name priority · the right-hand list order and
     its numbers (keyword count / volume K·M) all change together. The cluster letters (A, B…) stay in keyword-count
     order
   - **Enlarge the selected cluster only** (map header toggle, off by default) · with it on, picking a cluster zooms
     to that cluster (10% margin) and does not draw the other clusters' points · boundaries · names, nor
     **the edges that leave the cluster**. It writes more keyword names (14 → 40) and only catches hover and clicks
     inside that cluster. Picking another cluster from the list moves and fits to it; clicking empty space clears the
     selection and returns to the whole map
   - Map header toggles: edges · cluster boundaries · fade the edges between clusters (off by default) · cluster
     names · auto-fit (on by default: fits the whole map when the window resizes or the selection is cleared) /
     ＋ · − · fit (fits the selected cluster when one is selected)
   - Wheel to zoom, drag to pan (8px threshold)
   - **Hovering a keyword** shows a card (keyword · cluster · monthly volume · intent · connection count) and
     highlights that keyword's neighbours
   - **Clicking a keyword or inside a cluster** selects that cluster → the other clusters fade and only the selected
     cluster's inbound and outbound connections are shown. Clicking empty space clears it (kept during an analysis) ·
     Esc also clears it
   - **Renaming a cluster** · selecting a cluster puts a ✎ on its row in the list and a "rename" button on the
     selection bar. Enter or save to apply, Esc or cancel to drop it, "original name" to restore the hub. Up to 40
     characters; empty or the same as the hub falls back to the original name
     - The letter (A, B…) and the link to saved analyses stay as they are; only the visible name changes: the map
       label · the list · the hover card · the selection bar · the connected-cluster chips · the chat · the keyword
       detail filter · the saved-analysis cards
     - The new name also goes into the conversation and the analysis request, with the hub given alongside as
       "hub «…»" (the keyword whose SERP is read stays the hub)
     - Storage: on Claude.ai a shared document at `clusterNames/<seed hash>` (everyone viewing this page sees the
       same names), with a copy in the browser (localStorage). The ChatGPT HTML stores it in the browser only
   - The **cluster list** on the right (colour · name · hub · keyword count) · click to select, click again to clear
   - Keyword search (a list by volume) → picking one zooms to that keyword and selects its cluster
   - **Evidence rendering** · the evidence codes in the to-dos · summary · in-page analysis results (E1-AI · E1-1 ·
     E6-1~3) are shown as "keyword" AI overview · "keyword" result #1 · the site name (scl.py `humanize_ev` ·
     page.js `evText`). The ChatGPT request is written with readable sources from the start
3. **Summary** (2-3 sentences) + **marketing to-dos** (M1… 3-5: the to-do, the reason, the execution, related
   keyword chips → clicking one selects that keyword and its cluster on the map)
4. **Questions · cluster analysis chat** · **only the current conversation is shown**: reopening the page leaves it
   empty (past conversations are not restored), and pressing "analyse cluster" again or "view saved analyses" / a
   saved analysis's "show on map" starts it afresh with that one analysis. Picking a cluster other than the one being
   discussed clears it (kept during an analysis). "Clear conversation" sits in the header. Past analyses remain under
   "saved analyses"
   - **Quick answer** · when asked, the in-page Claude (`sample`) answers from the data, and calls ListeningMind
     `serp` directly through the `serp_lookup` tool only when it needs search content. At most 3 new keywords per
     question (repeating the same keyword does not count), and SERPs already fetched (the initial evidence · the
     store's cache) are not fetched again. Below the answer sits "fetched results «keyword» collected on". Sources
     are written as "keyword" AI overview · result #N
   - **Deep answer** · "ask in the chat window with web search": copies a request carrying the question + the page
     data + the to-dos, creates `deepAsk/<request ID>` (status waiting) in the store and watches that document
     (onSnapshot, falling back to a 5-second poll for 30 minutes). When the user pastes it into the side chat, that
     Claude answers with web search and db_writes the same answer as
     `{id, q, answer, sources[{title,url}], answeredAt, status:"answered"}` → the page shows "chat window answer"
     with its sources (https links only)
     - It only comes back if sent from a chat window by someone who can write to the store (owner · edit rights).
       Otherwise it shows "the answer stays in the chat window"
     - The ChatGPT HTML has neither feature (a question just copies the request)
(below the map)
   - **Selected cluster bar**: the cluster (colour · name · hub), keyword count · volume sum, "analyse cluster" /
     "view saved analyses" / "clear selection", top keyword chips by volume (→ selects that keyword), and the most
     connected cluster chips (connection count · → selects that cluster)
   - **Conversation area**: when the user asks, the user's Claude (`sample`) answers right away
     **grounded only in this page's cluster data** (streaming)
     - Grounding: the top 30 clusters (hub · size · volume · top keywords · connected clusters), 40 keywords of the
       selected cluster plus the ones whose volume was not fetched, the saved analyses, the report's summary and
       to-dos, and the earlier conversation
     - Keywords in the answer («…») appear as chips that select them on the map · if the question needs a SERP it
       suggests "analyse cluster"
   - **Cluster analysis**: the SERPs of the hub + the top keywords by volume (up to 5) → the user's Claude analyses
     them as JSON (purpose · search behaviour · interpretation · a read per keyword · where people come from and go
     to · insight · to-dos)
     - SERPs are looked up in this order: ① the SERPs fetched while building the report (E1…, embedded in the page)
       ② the page's store ③ ListeningMind `serp` · a SERP already fetched is never bought again
     - The per-keyword read keeps only the keywords that are actually in that cluster
   - **Suggested question chips**: different when nothing is selected (the purpose of the large clusters · the
     clusters most connected to the seed · marketing opportunities) and when something is (analyse this cluster ·
     where it leads · similar clusters)
   - Input box: Enter to send, Shift+Enter for a newline · when Claude or the connector is not connected or not
     allowed, a notice and "open permission settings"
   - The conversation is not stored (current conversation only). Cluster analysis results remain under
     "saved analyses"
   - Do not use `alert` or `confirm` — they are blocked in the sandbox (deleting takes two presses to confirm,
     permission notices use a banner)
5. **Keyword detail** (keyword_info metrics · the `ads` array in `plan`)
   - Columns: keyword · cluster · monthly average volume · yearly total volume · change rate (against 3 months ago,
     + blue / − red) · trend (a 12-month sparkline) · CPC (USD, "-" when absent) · ad competition (0–100, green <34 ·
     yellow <67 · orange) · search intent (I · N · C · T badges, several possible)
   - Clicking a column name sorts (default: monthly average volume, descending). The "sort" select box (monthly
     average · **yearly total volume** · change rate · CPC · ad competition, descending) and the column sort stay in
     sync. Clicking the "search intent" column groups by I → C → N → T (by the combination when there are several),
     and within a group by descending monthly average volume (clicking again only reverses the group order). Ties are
     always broken by descending monthly average volume
   - **Search intent filter** · I informational · C commercial · N navigational · T transactional buttons (picking
     several matches a keyword with any of them), used together with the cluster selection and the keyword search
     filter, with paging (« ‹ numbers › », 25 · 50 · 100 per page, default 50 · showing "a–b of N"). Changing the
     sort · filter · cluster returns to page 1
   - "Follow the cluster picked on the map" (on by default): picking a cluster on the map moves the table to that
     cluster; clearing the selection returns it to everything
   - Clicking a keyword unfolds the map and zooms to that keyword
   - Rendering with an older plan (no metrics) shows "this appears when you build it again"
6. **Folding sections** · the summary · cluster map · questions·cluster analysis · keyword detail · saved analyses
   each have "fold/unfold" at the right of their header, plus the section bar under the KPIs (click to fold/unfold ·
   unfolding scrolls to that section) and "fold all / unfold all".
   The folded state is remembered per seed in this browser (localStorage, still works if it fails). While the map is
   folded, clicking a to-do chip · a table keyword · a saved analysis's "show on map" unfolds it again
7. **Saved analyses** · a numbered card per analysis (purpose · cluster · date · "show analysis ▾ / fold ▴"), only
   one unfolded at a time, with "show on map" · "delete"

## Differences per running tool (`render --host`)
- **claude** · 4 and 5 above as written (the user's Claude `sample` + ListeningMind `serp` + the store `db`)
- **chatgpt** · the page never calls an LLM
  - "Copy cluster analysis request": copies the cluster data + the analysis instructions (ChatGPT fetches the SERPs
    one at a time through the ListeningMind connector's `serp`, evidence codes E1-AI · E1-1…, answer in readable prose)
  - Question box: copies a request carrying the cluster data as grounding + the earlier questions + the question ·
    "copy again"
  - The Claude connection and permission notices and the saved analyses do not appear. No visible string may contain
    "Claude"

## What it does not do
- Comparison against a past point in time, purpose-group cards · From→To flow cards (those belong to
  lm-clusterfinder-report), live re-layout in the browser
