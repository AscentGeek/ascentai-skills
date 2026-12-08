# Context Comparison · Execution procedure

Two path sets are compared. Numbers (monthly search volumes, path changes, overlap) are computed by `scripts/cc.py`; you (the LLM)
write only the summary, the 3 similarities, the 3 differences and the marketing to-dos in Step 5.

At the very start of every Bash command, locate `SKILL_DIR` using the SKILL.md method.

## Step 0 — Inputs + working folder

**Personal data first** · If the user's message contains personal data, stop here (0 MCP calls) and ask
them to resend without it.
**HOST** · `claude` if you are Claude, `chatgpt` if you are ChatGPT. Do not ask.

Inputs: seed · **MODE** (`keyword` + comparison keyword, or `time` + PERIOD `3m`/`6m`/`9m`/`12m`) ·
TARGET MARKET (`gl`) · REPORT LANGUAGE (`lang`) · PATHS (100 · 200 · 300, default 300).

**The comparison choice belongs to the user.** If MODE or its second input is not explicit, ask — in
**one** question that also covers any other missing input. Use the host's multiple-choice question tool
when there is one (e.g. AskUserQuestion), otherwise ask in plain text. Shape:

- Q1 "어떤 비교를 할까요?" → `다른 키워드와 비교` / `과거 시점과 비교`
- Q2 (if past) "몇 개월 전과 비교할까요?" → `3개월` / `6개월` / `9개월` / `12개월`
  (if keyword) ask for the comparison keyword as free text ("Other"), **and which keyword is the base (기준)** —
  options: the two keywords, the first one marked as default. The base goes on side A.
- Market and report language only if not clear; path count options 100 · 200 · 300, "default 300".

If the request already says e.g. "패딩 6개월 전이랑 비교" or "패딩 vs 경량패딩", do not ask about the mode.
If only the path count is missing, proceed with 300. A number outside 100 · 200 · 300 snaps to the
nearest value (say so). In `keyword` mode both keywords must be different; if they are the same, ask again.

State the plan and cost briefly: "<mode> · <A> vs <B> · <PATHS> paths each · about 7 Lima (estimate)".

```bash
SAFE=$(echo "<SEED>-<B or PERIOD>" | tr ' /\\:*?"<>|' '_')
WORKDIR="$PWD/tmp/reports/listeningmind-context-comparison-${SAFE}-$(date +%Y%m%d-%H%M%S)"; mkdir -p "$WORKDIR/serp"
```

## Step 1 — Paths (path_finder × 2, one after another)

| Mode | A → `lm_path_a.json` | B → `lm_path_b.json` |
|---|---|---|
| `time` | `{"keyword":"<SEED>","gl":"<MARKET>","time_point":"<PERIOD>","limit":<PATHS>}` | `{"keyword":"<SEED>","gl":"<MARKET>","time_point":"curr","limit":<PATHS>}` |
| `keyword` | `{"keyword":"<BASE>","gl":"<MARKET>","time_point":"curr","limit":<PATHS>}` | `{"keyword":"<COMPARED>","gl":"<MARKET>","time_point":"curr","limit":<PATHS>}` |

In `keyword` mode `<SEED>` below always means the base keyword and `<KEYWORD_B>` the compared one.

For each: `mcp_cache.py lookup path_finder --params '<json>' --out "{WORKDIR}/lm_path_<a|b>.json"` → on a miss
call `path_finder` with the same parameters + `"response_format":"download_url"` + `user_query` + `"is_skills":true`
+ `skill_desc`, download with `fetch_download.py`, then `store`.
Log every call and every cache hit right away (all steps, including `keyword_info` and each `serp`). `--args` is the cache-key params; the script adds `is_skills` · `skill_desc` and records `--user-query`, so every log line shows the three fields that were sent:
```bash
python3 {SKILL_DIR}/scripts/call_log.py --log "{WORKDIR}/log.jsonl" --tool path_finder --args '<params json>' \
  --user-query "<the user message, verbatim>" --result OK --cost <cost_detail.total_cost> \
  --sha256 <download.sha256> --file "{WORKDIR}/<file>.json"     # serp: + --collected-at … --code E#
# --file is the same path you passed to fetch_download --out (for serp: "{WORKDIR}/serp/serp_E#.json").
# Do not point anything at serp/raw/ — fetch_download keeps the untouched download there and call_log finds it itself.
python3 {SKILL_DIR}/scripts/call_log.py --log "{WORKDIR}/log.jsonl" --tool path_finder --args '<params json>' \
  --user-query "<the user message, verbatim>" --cache-hit --cost 0
```
Never truncate a response fetched with a different `limit` (limit 100 ≠ the first 100 of limit 300).
If a `path_finder` response has **0 items** (`download.item_count: 0`), the keyword is usually indexed under another
spacing (「세팅파우더」 → 「세팅 파우더」). Retry **once** with the spacing variant, use that spelling as `<SEED>` from then on,
and tell the user (both calls are charged). If the variant is also empty, stop and say there is no path data.
Path data are **snapshots at a time point** (`curr`, `12m`…), not totals over a period; say so when the user asks for
"the last 12 months vs the previous 12 months" (search volumes do cover the two 12-month periods).

## Step 2 — Search volume (keyword_info × 1, both sides together)

```bash
python3 {SKILL_DIR}/scripts/cc.py kwparams --paths-a "{WORKDIR}/lm_path_a.json" --paths-b "{WORKDIR}/lm_path_b.json" \
  --seed-a "<SEED>" [--seed-b "<KEYWORD_B>"] --gl <MARKET> --out "{WORKDIR}/kw_params.json"
python3 {SKILL_DIR}/scripts/mcp_cache.py lookup keyword_info --params-file "{WORKDIR}/kw_params.json" --out "{WORKDIR}/lm_nodes.json"
```

On a miss, call with the contents of `kw_params.json` + `download_url` + `user_query` + `is_skills` + `skill_desc`,
download, then `store`. `kw_params.json` asks for `data_type: "ads_info"` (current volume + 48 months of monthly
volume). **Check the result**: the API has been seen to garble some Hangul syllables in the request (「숏」→「슟」), so
those keywords come back empty. If a main branch keyword has volume 0 in `plan`, re-query just those keywords (or reuse the
same keyword's record fetched earlier in this conversation) and merge them into `lm_nodes.json`. Keep it: in `time` mode `plan` uses the monthly volume to compute the **past** side's volumes (3-month
average up to N months ago), so the past side is not judged with today's seasonality.

## Step 3 — Plan (diff computed by code)

```bash
# time
python3 {SKILL_DIR}/scripts/cc.py plan --mode time --period <PERIOD> --seed "<SEED>" \
  --paths-a "{WORKDIR}/lm_path_a.json" --paths-b "{WORKDIR}/lm_path_b.json" --nodes "{WORKDIR}/lm_nodes.json" \
  --gl <MARKET> --lang <REPORT_LANGUAGE> --date <YYYY-MM-DD> --show <PATHS> --out "{WORKDIR}/plan.json"
# keyword
python3 {SKILL_DIR}/scripts/cc.py plan --mode keyword --seed "<SEED>" --seed-b "<KEYWORD_B>" \
  --paths-a "{WORKDIR}/lm_path_a.json" --paths-b "{WORKDIR}/lm_path_b.json" --nodes "{WORKDIR}/lm_nodes.json" \
  --gl <MARKET> --lang <REPORT_LANGUAGE> --date <YYYY-MM-DD> --show <PATHS> --out "{WORKDIR}/plan.json"
```

It also attaches each branch keyword's **monthly search volume** (no estimates): each change gets an **importance**
(high / mid / low) from the summed volume of its one-sided branch keywords against the largest change, and changes are
ordered by it. It lists **similar paths** (`similar`): steps both sides take in the same order, at any depth, ranked by
the smaller of the two branch keywords' monthly volumes.
It finds the **path changes C1…**: walking both path trees from the seed, every point where the same path
(same steps before / after the seed) splits — the branch that exists only on A, the branch that exists only on B,
what each branch continues into, whether it rejoins keywords the other side already had, and the side branches that
stayed. In `keyword` mode "the same path" ignores the seed's own name: 「나이키 신발」 and 「아디다스 신발」 are the same step
(`◆ 신발`), so the comparison shows where the two brands' paths really part (e.g. 신발 → 가격 vs 신발 → 핑크) instead
of treating every brand-named keyword as different.
It then prints the SERP targets — **only keywords on the changed paths** (never the seed): first each
branch keyword (time: the new branches only now; keyword: both sides) **in order of monthly search volume**,
then the next search each branch leads to, max 10. Path share is not used.

## Step 4 — SERP of the changed paths (serp × number of E codes, one at a time)

One `{WORKDIR}/serp/serp_<code>.json` per code. Call `serp` as
`{"keyword":…,"gl":…,"num":10,"response_format":"download_url","user_query":…,"is_skills":true,"skill_desc":{"name":"__SKILL_NAME__","version":"__SKILL_VERSION__"}}`
and download each with `fetch_download.py … --collected-at "<collected_at>"` (copy a file already downloaded in
this conversation for the same keyword instead of calling again).

```bash
python3 {SKILL_DIR}/scripts/cc.py serp-trim --plan "{WORKDIR}/plan.json" --serp-dir "{WORKDIR}/serp" --out "{WORKDIR}/evidence.json"
python3 {SKILL_DIR}/scripts/cc.py brief --plan "{WORKDIR}/plan.json" --evidence "{WORKDIR}/evidence.json" --out "{WORKDIR}/brief.md"
```

SERPs are **current stored snapshots**. In `time` mode they are not the SERP of the past time point — never
describe them as such.

## Step 5 — Summary + differences + to-dos (LLM) → `analysis.json`

Read `brief.md` and write **short**.

- **3 similarities, then 3 differences.** Looking only for differences pushes small branches to the top. First write
  `similarities` (exactly 3) from brief.md's 「유사점 후보」 — branches both keywords take, by the smaller of the two
  monthly volumes; each with `branches` (the shared branch keyword, A or B name), `title`, `detail`, `keywords`.
  When few paths share the same order, the list also
  holds keywords that appear on both sides at different steps ("두 쪽 경로에 모두 나옴"); write those as a shared
  interest, not a shared path. Then
  `differences` (exactly 3) from 「차이점 후보」 — branches only one side takes, by monthly volume. Similarities are where
  the two compete head-on; differences are where only one side is. Never lead with a small one-sided branch just
  because it is unique. To-dos may come from either (cite S1… or D1… in `why`).
- **Leave out non-marketing searches.** Searches made by investors or job seekers rather than consumers — stock price,
  shares, dividends, earnings (주가·주식·배당 / 株価 / stock), jobs and salary (채용·연봉 / 採用·年収 / careers) — are
  marked by `plan` (`nonMkt`) and excluded from the candidate lists, importance, the order of differences, SERP targets and to-dos.
  They stay on the maps. Mention them in the summary in one clause at most ("투자 관심 검색은 마케팅 대상이 아니라 뺐다");
  never put them in a difference title or a to-do. If the user names other keywords to drop (or to keep), rerun
  `plan` with `--exclude "a,b"` / `--keep "c"`.
- **Judge by the path's search volume only.** What counts as a similarity or difference, their order, and the priority
  of to-dos are decided by the branch keyword's **monthly search volume**. Do not use or write path shares, path counts or
  estimates anywhere — a path either exists on a side or not. A branch with large volume is important even if few sampled
  paths take it.
- `summary`: 2-3 sentences. The single biggest shift (time) or contrast (keyword) **by search volume**, and what it means.
  In `time` mode mention the seed's volume at the two points when it moved a lot (seasonality).
- `differences`: **exactly 3 items, each one a path change** from "경로 변화 (C1…)" in brief.md, most important first.
  A difference is **not** "keyword X appeared". It explains how the **continuous path** changed once X entered or
  left it: at which point the path splits (the shared part before it), which branch it replaced or sat beside,
  what the branch leads to next (the conditions or brands that follow), and whether it rejoins the old path.
  e.g. "6개월 전 「패딩 → 롱패딩 추천 → 남성/코디」로 가던 자리에 지금은 「패딩 → 숏패딩 추천 → 여성/가격」이 들어와,
  추천 탐색이 기장과 여성·가격 조건으로 옮겨 갔다".
  Fields: `change` (`"C1"`, or a list of up to 2), `branches` (the branch keywords of that change you are talking
  about, e.g. the old and the new one — the page shows only these rows; omit to show the top rows), `title` (one line),
  `detail` (1-2 sentences with the path written out and the monthly search volumes from brief.md), `keywords` (1-4, as in brief.md).
  Several differences may use the same change with different `branches`. A difference without a valid `change` is dropped.
  **Order differences by importance (monthly volume), and say how big each one is** — the branch keyword's monthly
  volume. Separate "common in the path sample but small in real demand" (e.g. monthly 28)
  from changes that carry real volume; the page shows an importance badge per difference computed from the branches
  you list.
  In `keyword` mode read every change from the **base's** side: what path the base owns that the compared keyword
  lacks, and where the compared keyword's people go that the base does not reach (or where the base's path leaks
  into the compared keyword). Also say where the two paths meet (kept branches, merges).
- `actions`: 3-5 items. **Every to-do is judged from the SERP — the AI overview (AIO) and organic results 1-3 —
  of the keywords on the changed path it addresses** (the SERPs in brief.md are exactly those; there is no seed SERP),
  and that SERP is shown as its evidence. In `keyword` mode every to-do is **what the base keyword's marketer does**
  (defend the base's own paths, take the compared keyword's paths, stop leaks):
  - `title` (one line). Order to-dos by the importance of the difference they answer; prefixing the title with
    `[우선순위 1]`… or `[낮음]` is encouraged.
  - `why` (1-2 sentences, the judgement): which difference (D1, D2…) makes it matter **and what the SERP shows
    about it** — what the AIO says or leaves out, who holds 1-3 (retailer, wiki, competitor, own brand), and where
    the gap between the searcher's purpose and the SERP is. Name sources in words (`"패딩 조끼" AI 개요`,
    `"아크테릭스" 검색 결과 2위(무신사)`), never codes.
  - `how` (1-2 sentences: content, SERP visibility / AIO citation, product page, ad keywords, price visibility…)
    that answers that gap.
  - `keywords` (1-4, as in brief.md).
  - `evidence` (**1-4 items, required**): `{"keyword": "<a keyword that has a SERP in brief.md>", "source": "aio" | "1" | "2" | "3",
    "point": "<what this item shows, one sentence>"}`. Use the AIO and the top results together whenever the SERP has
    both. `render` shows each item with the AIO excerpt or the result's site, title and link, and stops if a to-do has
    no valid evidence. Never cite a SERP marked "SERP 없음", and never invent a position.
- Principles: no fact or keyword that is not in brief.md. Sizes are the branch keywords' monthly search volumes from brief.md — never path shares or
  estimates. If evidence is weak, say "estimated".
  Output language = REPORT LANGUAGE; keywords stay in the original.

```json
{"summary":"…",
 "similarities":[{"branches":["경량패딩"],"title":"…","detail":"「패딩 → 경량패딩」 과거 ~X · 현재 ~Y/월","keywords":["…"]}],
 "differences":[{"change":"C1","branches":["롱패딩 추천","숏패딩 추천"],"title":"…","detail":"「패딩 → 롱패딩 추천 → …」(20.1%) 자리에 「패딩 → 숏패딩 추천 → …」(21.6%)","keywords":["…"]}],
 "actions":[{"title":"…","why":"D1 · … AI 개요는 …만 다루고 1~3위는 …","how":"…","keywords":["…"],
   "evidence":[{"keyword":"…","source":"aio","point":"…"},{"keyword":"…","source":"1","point":"…"}]}]}
```

## Step 6 — Render + check

```bash
python3 {SKILL_DIR}/scripts/cc.py render --plan "{WORKDIR}/plan.json" --evidence "{WORKDIR}/evidence.json" \
  --analysis "{WORKDIR}/analysis.json" --lang <REPORT_LANGUAGE> --host <HOST> --out "{WORKDIR}/report.html"
python3 {SKILL_DIR}/scripts/check_report.py "{WORKDIR}/report.html"
```

`render` exits if there are fewer than 3 differences, no actions, or a to-do without SERP evidence — rewrite `analysis.json`
(warnings like `검색 결과 3위가 없어 근거에서 뺐습니다` mean an evidence item was dropped).
If `⚠ 경로에 없는 키워드를 뺐습니다` appears, fix that item's keywords and render again.
If `check_report.py` shows even one ✗, do not hand the report over.

## Step 7 — Publish

- **Claude.ai with the Artifact tool — publish first, do not hand over a download first.** The report is meant to be
  opened as a Claude.ai page (path analysis and the chat only work there). Publish `report.html` as a new artifact,
  then declare the capabilities below (new page: publish, then declare), and give the user the page link as the
  deliverable. Do not send the HTML file as a download unless the user asks for it or publishing fails; if it fails,
  say so in one line and only then send the file. Capabilities:
  ```json
  {"sample": {}, "mcp": {"servers": [{"server": "ListeningMind", "tools": ["serp"]}]}, "db": {}, "user": {}}
  ```
  Path analysis uses the user's Claude (`sample`) and the ListeningMind connector's `serp` (`mcp`, only for keywords
  whose SERP is not already in the page), and saves results and the conversation (`db`). Use the connector's display
  name from this conversation's tool list for `server` and pass the same name to `render --lm-server`.
  Tell the user: the first analysis asks them to allow Claude and ListeningMind on the page; each new SERP costs 0.1 Lima.
- Claude without the Artifact tool, or when publishing is refused: hand over the HTML file; the maps, tables,
  similarities and differences work, and path analysis / questions copy a request (with the path data and the SERPs
  already in the page) to paste into the Claude chat, where Claude looks up the remaining SERPs with the connector. Answers inside the page need the published Claude.ai page. Tell the user this in one line.
- **HOST = chatgpt**: hand over `report.html` as a download. A question in the page copies a request text
  with both path sets and the differences, to paste into the ChatGPT conversation. No saved chat.

### Getting the data when running on ChatGPT

`fetch_download.py` downloads from github.com. When HOST = chatgpt, check first with
`python3 -c "import urllib.request;urllib.request.urlopen('https://github.com',timeout=5)"`; if blocked,
call without `response_format` from the start and write the full raw body to the file. If you already
called with download_url, do not call again — tell the user.

## Step 8 — Tell the user (REPORT LANGUAGE)

One or two lines of summary, the D1… titles, and the M1… titles with the SERP evidence behind each. Explain the
colours (black = both, green = past / A only, red = now / B only) and that clicking a keyword highlights
its paths in both maps and that the chat below answers questions about the paths and marketing (on Claude.ai
a permission prompt for Claude appears on the first question). Report the cost from `call_log.py --log "{WORKDIR}/log.jsonl" --sum` (the sum of the responses'
`cost_detail.total_cost`).
