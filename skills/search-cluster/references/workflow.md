# Search Cluster · execution steps

Looks at one point in time only. The deliverable is **a summary + marketing to-dos + the cluster map**, and the
cluster analysis is run by the user **inside the page** after picking a cluster on the map (it uses the user's Claude
and the ListeningMind connector, and saves the result). The numbers are computed by `scripts/scl.py`; you (the LLM)
only write the summary and the marketing to-dos at Step 5.

At the top of every Bash command, find `SKILL_DIR` the way SKILL.md describes. MCP calls follow "MCP call protocol"
in SKILL.md (`user_query` verbatim · `"is_skills": true` · `skill_desc` · cache lookup → call → store ·
**one at a time**).

## Step 0 — confirm inputs + working folder
**Check for personal data first** · if the user's message contains personal data such as a phone number · email · ID,
card or account number, stop here and ask them to send it again without the personal data (0 MCP calls · SKILL.md
"user_query").
**Decide HOST** · `claude` if you are Claude, `chatgpt` if you are ChatGPT. Do not ask the user.
**Connector name (`LM_SERVER`)** · the display name of the ListeningMind connector as it appears in this
conversation's tool list. If the tool shows as `mcp__<name>__serp`, read `<name>` with the underscores as spaces
(e.g. `ListeningMind MCP Server`). Pass the same value to Steps 6 · 7.
Inputs needed: the seed (one keyword) · TARGET MARKET (`gl`) · REPORT LANGUAGE (`lang`). If the market and the
language are not clear, ask for them together, once. There is no default.
State the cost briefly: "about 5 Lima per report (about 2 Lima more per 1,000 keywords beyond 1,000) · cluster
analysis is 0.1 Lima per SERP". Do not list the call breakdown.

```bash
SAFE=$(echo "<SEED>" | tr ' /\\:*?"<>|' '_')
WORKDIR="$PWD/tmp/reports/listeningmind-search-cluster-${SAFE}-$(date +%Y%m%d-%H%M%S)"; mkdir -p "$WORKDIR/serp"
```

## Step 1 — cluster graph (cluster_finder × 1)
`cluster_finder` returns the **clusters (communities) and the relations (rels)** together (`data_type: all`).
It carries no volume or intent.
```bash
python3 "$SKILL_DIR/scripts/mcp_cache.py" lookup cluster_finder \
  --params '{"keyword":"<SEED>","gl":"<MARKET>","data_type":"all","hop":2,"limit":10000,"orientation":"UNDIRECTED","time_point":"curr"}' \
  --out "{WORKDIR}/lm_cluster.json"
```
On a miss, call `cluster_finder` with the same parameters + `"response_format":"download_url"` + `user_query` +
`"is_skills":true` + `skill_desc`, then
```bash
python3 "$SKILL_DIR/scripts/fetch_download.py" --url "<download.browser_download_url>" --sha256 "<download.sha256>" --out "{WORKDIR}/lm_cluster.json"
python3 "$SKILL_DIR/scripts/mcp_cache.py" store cluster_finder --params '<the same JSON as ①>' --file "{WORKDIR}/lm_cluster.json"
```
- Do not pass `--expect` (`download.item_count` counts only the relations, while the file holds relations + clusters,
  so the counts differ).
- `limit` 10,000 is only a ceiling. The cost is the same whatever the limit, so **do not split the call or lower it.**
- If `communities` is empty, stop and say so (suggest broadening the seed). Do not make up data.

## Step 2 — search volume (keyword_info × once per 1,000 keywords)
```bash
python3 "$SKILL_DIR/scripts/scl.py" enrich-plan --cluster "{WORKDIR}/lm_cluster.json" --gl <MARKET> --seed "<SEED>" --out "{WORKDIR}/kw_params.json"
```
`enrich-plan` splits **every keyword** in the graph into batches of 1,000 as `kw_params_1.json`, `kw_params_2.json` …
and prints the number of calls and the response file names. The order is seed → each cluster's hub (the most
connected keyword) → 6 per cluster by connection count → the rest by connection count, so the important keywords land
in the first batch.

For each batch (**one at a time, in order**):
```bash
python3 "$SKILL_DIR/scripts/mcp_cache.py" lookup keyword_info --params-file "{WORKDIR}/kw_params_<N>.json" --out "{WORKDIR}/lm_keyword_info_<N>.json"
```
On a miss, call it with the contents of `kw_params_<N>.json` exactly as they are + `"response_format":"download_url"`
+ `user_query` + `"is_skills":true` + `skill_desc`, fetch with
`fetch_download.py … --expect <download.item_count> --out "{WORKDIR}/lm_keyword_info_<N>.json"`, then
`mcp_cache.py store keyword_info --params-file "{WORKDIR}/kw_params_<N>.json" --file "{WORKDIR}/lm_keyword_info_<N>.json"`.
Do not reduce the number of keywords.
- **Never retype the keyword array.** Read `kw_params_<N>.json` and paste the `keywords` array character for
  character (a typo or an omission loses that keyword's volume).
- **Confirm delivery for every batch** (even on a cache hit):
  ```bash
  python3 "$SKILL_DIR/scripts/scl.py" check-sent --params "{WORKDIR}/kw_params_<N>.json" --resp "{WORKDIR}/lm_keyword_info_<N>.json" --out "{WORKDIR}/kw_params_<N>r.json"
  ```
  If it warns, call `kw_params_<N>r.json` (only the keywords missing from the response) once more the same way and
  fetch it as `lm_keyword_info_<N>r.json`. If some are still missing, carry on and say how many were lost.
- If the first batch fails the report cannot be built, so stop. If a later batch fails, retry once as described in
  SKILL.md "Failed calls"; if it still fails, carry on with the batches you have and say so.

## Step 3 — plan
Pass **all** of the `lm_keyword_info_<N>.json` files you fetched (including the re-fetched `…_<N>r.json`) to `--info`,
comma-separated (just one if there is only one batch).
```bash
python3 "$SKILL_DIR/scripts/scl.py" plan --cluster "{WORKDIR}/lm_cluster.json" --info "{WORKDIR}/lm_keyword_info_1.json,{WORKDIR}/lm_keyword_info_2.json" \
  --seed "<SEED>" --gl <MARKET> --lang <REPORT_LANGUAGE> --date <YYYY-MM-DD> --out "{WORKDIR}/plan.json"
```
- Names the clusters A, B, C… in descending keyword count, and computes the hub · keyword count · volume sum ·
  connected clusters.
- Prints the keywords whose SERP will be read (E1 = the seed, E2… = the hubs of the clusters with the largest volume
  sums, up to 6).
- If the seed differs from the graph only in spacing, align it to the graph's spelling and say so.

## Step 4 — SERP (serp × the number of E codes, one at a time)
One `{WORKDIR}/serp/serp_<code>.json` per code. Call `serp` as
`{"keyword":…,"gl":…,"num":10,"response_format":"download_url","user_query":…,"is_skills":true,"skill_desc":{"name":"__SKILL_NAME__","version":"__SKILL_VERSION__"}}`
**one at a time, in order**, and fetch with `fetch_download.py … --collected-at "<the response's collected_at>"`
(if the same conversation already has a file for the same keyword, copy it).
```bash
python3 "$SKILL_DIR/scripts/scl.py" serp-trim --plan "{WORKDIR}/plan.json" --serp-dir "{WORKDIR}/serp" --out "{WORKDIR}/evidence.json"
python3 "$SKILL_DIR/scripts/scl.py" brief --plan "{WORKDIR}/plan.json" --evidence "{WORKDIR}/evidence.json" --out "{WORKDIR}/brief.md"
```

## Step 5 — summary + marketing to-dos (LLM) → `marketing_raw.json`
Read brief.md and write **short**. The user does not want a lot of content.
- `summary`: 2-3 sentences. Which groups (clusters) the people searching this seed split into, what the large groups
  are looking for and where they lead.
- `actions`: 3-5. Things a marketer can do right away. Each item has `title` (one line), `why` (1-2 sentences citing
  the cluster name (A·B…) · connections · SERP evidence, including codes such as `E2-AI` `E3-1`), `how` (1-2 sentences
  of concrete execution: content, SERP presence, product pages, ad keywords and so on), and `keywords` (1-4 keywords
  exactly as they appear in brief.md).
- You may write the evidence codes (E2-AI · E3-1 · E6-1~3) as they are. `render` turns them into "keyword" AI
  overview · "keyword" result #1 · site name on screen (a bare code tells the user nothing about the evidence).
- Rules: do not invent facts, keywords or clusters that are not in brief.md. Volume was fetched for only part of the
  graph, so do not state numbers as definitive. If the evidence is weak, say "estimated". Do not pin a cluster's
  purpose to a gender or an age. Output language = REPORT LANGUAGE; keywords stay in their original form.

```json
{"summary": "…", "actions": [{"title": "…", "why": "… (cluster B · E2-AI)", "how": "…", "keywords": ["…"]}]}
```

## Step 6 — render + check
```bash
python3 "$SKILL_DIR/scripts/scl.py" render --plan "{WORKDIR}/plan.json" --evidence "{WORKDIR}/evidence.json" \
  --analysis "{WORKDIR}/marketing_raw.json" --lang <REPORT_LANGUAGE> --host <HOST> --lm-server "<LM_SERVER>" --out "{WORKDIR}/report.html"
python3 "$SKILL_DIR/scripts/check_report.py" "{WORKDIR}/report.html"
```
Do not hand it over if there is even one ✗. If you see "dropped keywords that are not in the graph" or
"cluster does not exist", fix marketing_raw.json and render again.

## Step 7 — publish (the step that turns on in-page cluster analysis)
Cluster analysis and saving only work in an **artifact published on Claude.ai** (the page uses the user's Claude, the
ListeningMind connector and the store).
- If the Artifact tool is available on Claude.ai: check the runtime contract (capabilities) and publish with these
  capabilities.
  ```json
  {"sample": {}, "mcp": {"servers": [{"server": "<LM_SERVER>", "tools": ["serp"]}]}, "db": {}, "user": {}}
  ```
  `<LM_SERVER>` is the connector's display name. If the tool shows as `mcp__<name>__serp`, read `<name>` with the
  underscores as spaces (e.g. `mcp__ListeningMind_MCP_Server__serp` → `ListeningMind MCP Server`). Use the same value
  as render's `--lm-server`.
  Publish a new page first, then declare the capabilities.
  The page reads a `serp` response as the input `{"gl","keyword","num"}` plus `payload.data[]` (type `ai_overview` ·
  `organic_results`).
- A Claude environment without the Artifact tool (Claude Code etc.): hand over the HTML file and say that the map is
  visible but cluster analysis needs it published on Claude.ai.
- **HOST = chatgpt**: there is no publish step. Hand `report.html` over as a download. Tell the user that picking a
  cluster and pressing "copy cluster analysis request", or typing a question, copies a request they can paste into the
  ChatGPT chat window (the SERP is fetched by the ListeningMind connector attached to ChatGPT). There is no saving.

### Fetching data when running on ChatGPT
`fetch_download.py` downloads files from github.com. ChatGPT's code execution environment may have no outbound
network, so **when HOST = chatgpt, check before the first call** with
`python3 -c "import urllib.request;urllib.request.urlopen('https://github.com',timeout=5)"`.
If it is blocked, do not proceed with `cluster_finder` and say so (it is too large to receive in the body).
Call `keyword_info` · `serp` without `response_format` (JSON body) and write the whole response to a file following
the "when the response comes in the body" rule in SKILL.md.

## Step 8 — tell the user (REPORT LANGUAGE)
Give just a line or two of the summary and the marketing to-do titles, and explain that picking a cluster on the map
and pressing "analyse cluster" runs the analysis and saves it.
Also mention that the first analysis shows a prompt asking to allow Claude and ListeningMind, and that cluster
analysis costs 0.1 Lima per SERP.
**Cost.** Add up `cost_detail.total_cost` from the responses you received.

- Sanity-check the total before you say it. A report is normally **5-15 Lima**; with 10,000 keywords it is
  about 25. If your figure is far outside that, you have added up the wrong field — the volume numbers in a
  `keyword_info` response are in the same JSON and are thousands of times larger.
- If the responses carry no `cost_detail` (some runners return the body without it), **do not invent a number.**
  Count the calls instead — the price per call is fixed:
  `cluster_finder` 2 · `keyword_info` 2 per 1,000 keywords · `serp` 0.1 each.
  Say it as "about N Lima (counted from M calls)".
- Never print a bare number with no unit. State Lima, or say you could not determine it.
