# Positioning from search data · execution steps

## Before you start

These must all exist: `{SKILL_DIR}/scripts/{aggregate.py,path_summary.py,render_report.py,mcp_cache.py}`,
`{SKILL_DIR}/scripts/{styles,templates}/` and `{SKILL_DIR}/labels/positioning.{kr,jp,us}.json`. python3 standard library only.

**Division of roles** · numbers come from scripts; judgment and writing from the LLM.
- LLM: picking queries, grouping same-meaning queries (group name · product fit), choosing the positioning, message and report text
- Scripts: volume sums · one-year change · vs category · spike flags · path counts · slide HTML

Number rules (all steps):
- Use only looked-up values. Never fill numbers from memory or estimation.
- Volume is **Google (`gg`) only**; `aggregate.py` ignores Naver.
- Monthly average is the last 12 months; one-year change compares it with the 12 months before.
- Search path numbers are counts of representative paths from path_finder, not people. Never write "N% of people".
- Queries that spiked in only a month or two (`aggregate.py` flags them as "spike mixed in") are not used for judgment, or are labeled when used.
- Say only what the data shows. For what you did not confirm, write "not seen in …".
- Do not use demographics (gender, age).

Every MCP call follows the two steps in SKILL.md (① lookup ② call · store) and carries
`"user_query": "<verbatim>"` · `"is_skills": true` · `"skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}`.
Call tools one at a time.

## Execution procedure

### Step 0 — Inputs + confirmation + working folder

Take the category and product features as in SKILL.md §Inputs. Then choose the seed keywords.
- **Category seeds**: 2–3 synonyms or spelling variants of the category name (e.g. 로봇청소기 · 로봇 청소기 · 로봇물걸레청소기)
- **Parent category**: 1 (e.g. 청소기)

If the user did not state the market (`gl`) and report language (`lang`), infer them from the message language.
Show the seeds, product features, market and report language in a table and ask **"Shall I proceed with this?"**.
Do not call any tool before confirmation. From here on, talk in the REPORT LANGUAGE.

```bash
SAFE=$(echo "<category>" | tr ' /\\:*?"<>|' '_')
WORKDIR="$PWD/tmp/reports/listeningmind-positioning-${SAFE}-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$WORKDIR/raw"
echo "working folder: $WORKDIR"
```

From here on, replace `{WORKDIR}` with this absolute path.

### Step 1 — Related queries (intent_finder · once per seed)

**Call separately for each seed** — 2–3 category synonyms and 1 parent category, once each.
- Putting them in one call makes the seeds share the limit: queries from large seeds (especially the parent
  category) fill the result and push out the worry and situation queries that only small seeds bring.
- With the same parameters as lm-queryfinder-report, seeds that skill already fetched in this conversation hit the cache.

Save to `{WORKDIR}/raw/lm_list_<i>.json` in order `<i>` = 1…N (category seeds first, parent category last).

```bash
# ① cache check · per seed
python3 "$SKILL_DIR/scripts/mcp_cache.py" lookup intent_finder \
  --params '{"keywords":["<SEED_i>"],"gl":"<MARKET>","limit":1000,"sort":"volume_avg","order":"desc","volume_threshold":0}' \
  --out "{WORKDIR}/raw/lm_list_<i>.json"
```

On a miss, call `intent_finder` (take the response in the body · it is a small array of query strings):

```json
{"keywords": ["<SEED_i>"], "gl": "<MARKET>", "limit": 1000,
 "sort": "volume_avg", "order": "desc", "volume_threshold": 0,
 "user_query": "<the user's message, verbatim>", "is_skills": true,
 "skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}}
```

Write the raw response as is with a heredoc and store it (`--expect` is the length of the `data` array):

```bash
cat > "{WORKDIR}/raw/lm_list_<i>.json" <<'DUMP_EOF'
<the full raw intent_finder response JSON>
DUMP_EOF
python3 "$SKILL_DIR/scripts/mcp_cache.py" store intent_finder \
  --params '<the same JSON as ①>' --file "{WORKDIR}/raw/lm_list_<i>.json" --expect <length of data>
```

The response's `data` is an array of query strings sorted by volume. Skim it for the Step 2 themes
(do not copy the whole list into the conversation).

**Too little data → ask before widening.** Call seed 1 (the category as the user said it) first. If its `data` is
empty or has **fewer than 30 queries**, stop here — do not call the other seeds and do not widen the category on
your own. Tell the user in the REPORT LANGUAGE and wait:

> "<seed 1>" has almost no search data. Shall I widen it to "<a broader category>" and look there?

Continue only with the category the user answers with (from Step 0's confirmation, with the new seeds).

### Step 2 — Search volume (keyword_info · once)

From the Step 1 lists, pick queries for the themes below and write them by theme to `{WORKDIR}/kw_pick.json`.
**Never add a query that is not in Step 1.**

| Theme | What | Example |
|---|---|---|
| Category | category name and recommendation · ranking · comparison | 로봇 청소기, 로봇청소기 추천 |
| Parent category | the parent category | 청소기, 청소기 추천 |
| Worry | category name + a problem word | 로봇청소기 문턱, 텀블러 물때 |
| Anxiety | concern about using the product itself | 로봇청소기 보안, 텀블러 납 |
| Situation | when · where · who uses it | 강아지 로봇청소기, 사무실 텀블러 |
| Brand · type | brands, products, types and forms in the related queries | 로보락 로봇청소기, 스팀 로봇청소기 |

```json
{"cat": ["로봇 청소기", "로봇청소기 추천"], "parent": ["청소기"],
 "threshold": ["로봇청소기 문턱", "로봇청소기 경사로"], "poop": ["로봇청소기 강아지 똥", "로봇청소기 대참사"]}
```

Look up all queries at once (1,000 or fewer):

```json
{"keywords": [<all queries in kw_pick.json>], "gl": "<MARKET>", "data_type": "ads_info",
 "response_format": "download_url", "user_query": "<the user's message, verbatim>", "is_skills": true,
 "skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}}
```
→ `{WORKDIR}/raw/lm_kw_1.json`

> The server may merge spelling variants and return fewer or more than requested. Put the received count in `--expect`.

### Step 3 — Grouping (LLM) → lm_groups.json → aggregate.py

Do not look at queries one by one; **group same-meaning queries** and look at the sums. This keeps volume
that moved between spelling variants from being mistaken for growth or decline.

- A query goes into one group only.
- Name worry · anxiety · situation groups not by product but as **one sentence of the consumer's situation**,
  ending in "when" in the REPORT LANGUAGE (Korean 「~할 때」「~하고 싶을 때」「~걱정될 때」 · Japanese 「〜とき」 · English "When …"). Include who / where (if the queries show it)
  and what the problem or wish is. Every word in the name must actually appear in the group's queries.
- **Product fit** (예 / 아니오 · yes / no): do the product's features directly answer what people running that search weigh?
  (e.g. people looking for a kids' tumbler weigh size, weight and straw — material alone does not answer it.)
- Brands and types are not grouped; look at them one query at a time (see Step 4).

```json
{"category": "로봇 청소기",
 "groups": [
  {"id": "poop", "side": "불안", "name": "바닥의 강아지 똥을 밟을까 걱정될 때", "fit": "예",
   "keywords": ["로봇청소기 강아지 똥", "로봇청소기 대참사", "로봇청소기 똥칠"]},
  {"id": "drain", "side": "고민", "name": "물통을 채우고 비우는 게 번거로울 때", "fit": "아니오",
   "keywords": ["로봇청소기 직배수", "직배수 로봇청소기"]}]}
```
`category` is the one category query used as the baseline (looked up in Step 2). `side` is 고민 (worry) ·
불안 (anxiety) · 상황 (situation); `fit` is 예 / 아니오 — the script sorts on these values.

```bash
python3 "$SKILL_DIR/scripts/aggregate.py" --kw "{WORKDIR}/raw/lm_kw_1.json" \
  --groups "{WORKDIR}/lm_groups.json" --out "{WORKDIR}/lm_data.json"
```

The screen shows per group: monthly average · one-year change · vs category (%p) · share of category (%) · spike mixed in.
Do Step 4 from this output only. If you look up more queries later, add `--kw` and run again.

### Step 4 — Choose candidates (LLM)

Compare the worry · anxiety · situation groups in one table. Ad competition is not used for judgment.

- **Core candidates**: 3 groups with product fit "예" that ① grow faster than the category and ② are large.
  Do not fix the core yet — Step 4b checks each candidate against the AI Overview first.
- **Sub message**: the next "예" group. Better if it is on a different side (worry / anxiety / situation) from the core.
- **Other positioning candidates**: the 2 core candidates Step 4b does not choose (so check 3 candidates there). Pick candidates from the table only (do not decide first and look for evidence later).
- **Reasons to revisit the conclusion**: groups that are large and growing but have fit "아니오", and brands or types
  that are large and growing but do not apply to the product (e.g. ceramic tumbler +43%). Change the conclusion if
  they would overturn it. Report large groups that became "아니오" only because of assumed features to the user in Step 8.

### Step 4b — Check the core candidates against AI Overviews (ai_overview · once per candidate) → fix the core

Before any path is collected, `ai_overview` (`limit: 30`, `download_url`) with 3–4 representative queries of **each
core candidate** → `{WORKDIR}/raw/lm_aio_<group>.json` (one file per group · never reuse a file name).

```bash
python3 "$SKILL_DIR/scripts/aio_evidence.py" --raw "{WORKDIR}/raw/lm_aio_<group>.json" --lang <MARKET> \
  --exclude '<regex of queries with a different meaning (optional)>' --out "{WORKDIR}/lm_aio_<group>.json"
```

Run it once per candidate and read the `.txt` it writes next to `--out`, not the raw file. Sentences in which the AI Overview
**asks the user back** ("do you also need wet cleaning?") are already removed there: they are not evidence that something matters.
Use `--exclude` for queries about a different product (e.g. corded or mop models when the product is a cordless vacuum).

- For each candidate, read what the AI Overview says to look at when choosing, and whether our features meet it.
- **Fix the core** as the candidate whose criteria our features meet best. A candidate where the AI Overview
  places our feature below what searchers compare (e.g. 8,000Pa vs the 20,000Pa+ models people look for) is not the core.
- Candidates not chosen become **other positioning candidates**; their AI Overview is the evidence for `why_not`.
- Once fixed, the core does not change in Step 5. Step 5 only deepens it.

### Step 5 — Deepen the positioning (path_finder · intent_finder · keyword_info · ai_overview)

**5a. Search paths** — `path_finder` (`limit: 300`, `response_format: "download_url"`) for the core group's
**representative query** and for the **category query** (Step 3 `category`), each → `{WORKDIR}/raw/lm_path_<query>.json`

```bash
python3 "$SKILL_DIR/scripts/path_summary.py" --raw "{WORKDIR}/raw/lm_path_<query>.json" \
  --seed "<query>" --brands "<brands seen in the related queries, comma-separated>" --out "{WORKDIR}/lm_path_<query>.json"
```
From the two paths, summarize:
- **Paths before**: the context where this worry starts
- **Paths after**: what people check next (recommendations · how-tos · reviews · brands) — what the message should hold
- **Products looked at together**: brands and products on the paths (the script drops "in English" · "meaning" paths)

Use only what serves as evidence on the evidence slide (search paths). If the paths contradict an earlier
judgment (product fit, etc.), fix it.

**5b. Sub-queries** — `intent_finder` with the same representative query (`limit: 100`, `volume_threshold: 10`).
Look up what you need plus the main queries on the paths with `keyword_info` (`ads_info`) → `{WORKDIR}/raw/lm_kw_2.json`,
and run `aggregate.py` again with two `--kw`.

**5c. Message check** — use the core group's AI Overview from Step 4b (`{WORKDIR}/lm_aio_<core group>.txt`) ·
do not call `ai_overview` again. Extract from that text:
- **Selection criteria and our product**: for each criterion the AI Overview says to look at when choosing, whether our features meet it (✓ / –).
  Features already in the criteria are baseline conditions and hardly differentiate.
  Give each criterion a regex (5th value) that catches the sentences **telling people to look at it** — not every mention of the word
  (a model's "up to 100AW suction" is a spec, not advice). The renderer counts the overviews, sorts the criteria by that count and
  shows the passages to the reader, so check the passages it prints and tighten a pattern that catches anything else.
  Do not write the counts yourself. A criterion the most overviews name but our features do not cover must be said in `lede`.
- `aio_same`: lists of queries whose overviews say the same thing (word-order variants, the same two products). Each list counts as one.
- **More to lead with**: features not in the criteria but connected to other content of the AI Overview or to the paths. If none, say so. Never cite a question the AI Overview asks back.
- In "our product", also write what has to be prepared or stated to answer the criterion (Korean example: 「본체 1.5kg · 손목 하중 측정치 준비 필요」).
- If the AI Overview states a limit (e.g. "cannot avoid 100%"), the message must not go beyond it.

AI Overviews are stored snapshots; the renderer writes their number and collection dates in the source line.

### Step 6 — Positioning and message (LLM)

- **Positioning statement**: "To people [in the core group's situation], lead with [this point]. The basis is [product feature]."
  (e.g. 「강아지 배변 사고가 걱정되는 집에, 배변을 알아보고 피한다는 점을 내세운다. 근거는 카메라·AI 장애물 회피다.」)
  Search paths support it on the evidence slide. Add a phrase to the statement only when a path is clear
  (e.g. 「납·뜨거운 물이 걱정돼」). Every word in the statement must appear in the group's queries or paths, and it
  must not go beyond limits the AI Overview stated.
- **Message drafts**: one main line + one sub-message line + 1–2 alternative copies. Link where the main line came from
  (paths before · paths after · sub-queries · AI Overview criteria), one line each. Put points beyond baseline conditions first.
- Check that it is not a feature boast a competitor could equally make.
- Make copy that exceeds efficacy or safety rules safe (e.g. 「납 0%」「무독성」「100% 회피」 are not used without evidence).

### Step 7 — Report text (LLM) → lm_report.json → render_report.py

**Wording**: write all report text in the REPORT LANGUAGE, in plain words (queries stay exactly as searched).
Do not show analysis terms such as "group", "%p" or "vs category" on screen
(Korean example: 「관련 검색 월 2,125」「로봇청소기 전체(−12%)와 달리 늘었다」). The examples below are Korean;
`meta.market` is the market name in the REPORT LANGUAGE. Conclusion first, evidence after.
Numbers in the text are copied as is from `lm_data.json` · `lm_path_*.json`. `**bold**` is allowed.

```json
{
 "meta": {"product": "<category>", "date": "2026-12-09", "market": "한국", "assumed": true},
 "cover": {
  "lede": "이 리포트는 <제품>을 어떤 고민을 가진 사람에게, 무엇을 내세워 팔지 정하기 위해 작성되었습니다. ListeningMind의 검색 데이터로 ‘<카테고리>’와 함께 검색되는 검색어를 모아, 제품 특징이 답할 수 있는 수요 가운데 한국 구글 검색량이 크고 1년 새 <카테고리> 전체보다 많이 늘어난 것을 포지셔닝으로 골랐습니다. 고른 포지셔닝은 검색 경로로 이전·이후에 무엇을 찾는지 확인하고, AI 개요로 메시지를 점검했습니다.",
  "items": [
   {"label": "포지셔닝", "line": "강아지 똥 사고가 걱정되는 집", "stat": "관련 검색 월 2,125 · 1년 **+108%**"},
   {"label": "메시지 초안", "line": "“강아지 똥, 보고 피합니다”", "stat": "한 줄 설명"},
   {"label": "서브 메시지", "line": "“…”", "stat": "근거 숫자 한 줄"}]},
 "positioning": {
  "situation": "강아지 똥 사고가\n걱정될 때", "title": "보고 피하는\n로봇청소기",
  "note": "어떤 검색을 합친 값인지 한 줄", "group": "<core group id>",
  "statement": "<positioning statement>",
  "message": {"main": "…", "sub": "…", "alt": ["…"], "links": [["메인의 이 말", "이전 경로"], ["…", "이후 경로"]]},
  "features": [["특징 이름", "설명"]]},
 "evidence": [
  {"type": "groups", "role": "포지셔닝", "topic": "짧은 주제", "title": "결론형 제목(숫자 포함)", "note": "한두 줄",
   "blocks": [{"label": "블록 이름", "sub": "작은 설명", "group": "<group id>", "cap": "표 아래 한 줄(선택)"},
              {"label": "…", "keywords": ["검색어", "…"]}]},
  {"type": "path", "role": "포지셔닝", "topic": "‘<대표 검색어>’ 검색 경로", "title": "…", "note": "…",
   "seed": "<representative query>", "prev": ["이전 경로 검색어", "…"],
   "out_total": 124, "out": [["이후 검색어", 95, "그다음 검색 요약"]],
   "products_total": 300, "products": [["로보락", 67]],
   "sub_keywords": ["하위 검색어"]},
  {"type": "groups", "role": "서브 메시지"}],
 "check": {
  "lede": "…", "criteria": [["기준", "AI 개요가 보라는 것", "우리 제품", true, "regex"]], "aio_same": [["검색어 a", "검색어 b"]],
  "extra": "더 내세울 점(없으면 없다고)"},
 "alternatives": {
  "lede": "…",
  "items": [{"title": "후보 이름", "situation": "~때", "evidence": [["근거", "작은 설명"]], "why_not": "고르지 않은 이유(데이터로)"}]}
}
```

- Evidence goes positioning first (size · growth → search paths), then sub-message evidence. Usually 3 evidence slides.
- A group table given by `group` draws all of the group's queries automatically (the rule for showing group queries).
- Write the alternatives' `why_not` from evidence (their Step 4b AI Overview · one-year change · product fit). Do not collect their search paths. With evidence alone, a candidate looks as good as the chosen one.
- `alternatives.items` holds 2 candidates, each with 3 `evidence` rows.

```bash
python3 "$SKILL_DIR/scripts/render_report.py" --data "{WORKDIR}/lm_data.json" \
  --report "{WORKDIR}/lm_report.json" --aio "{WORKDIR}/lm_aio_<core group>.json" --lang <REPORT_LANGUAGE> --out "{WORKDIR}/positioning-report.html"
```

It prints every criterion with its overviews and the matched sentence; read them once. If it prints `❌`, fix the listed items and run again. If a browser tool is available, check each slide once for overflow.

### Step 8 — Tell the user

If an artifact tool is available, publish `positioning-report.html`; otherwise send the file. In the chat, in the REPORT LANGUAGE, briefly:
1. One-line conclusion (positioning · main message)
2. 2–3 lines of evidence (with numbers)
3. **Things to check**: large groups that became "아니오" because of assumed features, limits the AI Overview stated, reasons to revisit the conclusion
