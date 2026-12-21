---
name: lm-data-reading-guide
description: Reading rules for ListeningMind MCP data. ALWAYS read this first, before the first call to any ListeningMind MCP tool (keyword_info, intent_finder, path_finder, cluster_finder, trend_finder, serp, ai_overview) when no report skill is running, and before answering any question about search volume, trends, search paths, clusters, trending issues, search results, AI overviews or a ListeningMind API key. This skill never starts another skill: answer questions that do not ask for a report directly with the MCP tools. Only when the user asks for a report, page or dashboard, or an lm-* report skill is already running, follow that skill's steps in order, including asking for market and language, and use these rules only for numbers. English triggers — "search volume", "search path", "trending issues", "search results", "AI overview". Korean triggers — "검색량", "추이", "전년 대비", "늘었어 줄었어", "요일별", "지역별 검색량", "검색 경로", "클러스터", "묶음", "이슈", "뜨는", "검색 결과", "상위 노출", "AI 개요", "API 키", "리스닝마인드". Japanese — 「検索ボリューム」「検索数の推移」「前年比」.
allowed-tools: Bash, Read, Write, keyword_info, intent_finder, path_finder, cluster_finder, trend_finder, serp, ai_overview
metadata:
  author: AscentKorea
  category: analysis
  tags: listeningmind, search volume, data reading, guide
---

# lm-data-reading-guide — Reading rules for ListeningMind search data

Read this before calling a ListeningMind MCP tool, and follow the rules below when writing the answer. If another report skill is running at the same time, leave that skill's flow and output format as they are, and apply these rules only to how numbers are read and written.

**Write the answer in the user's language.** This document is in English, but the fixed phrases below come with their Korean wording (e.g. "아직 반영 전" = not yet reflected, "응답에 없음" = not in the response, the `기준:` basis line). For Korean users use the Korean wording as given; for Japanese or English users write the same meaning in that language.

## Prerequisites

- **The ListeningMind MCP connector must be connected.** Data comes only from `keyword_info` · `intent_finder` · `path_finder` · `cluster_finder` · `trend_finder` · `serp` · `ai_overview`. Never use another source and never invent numbers.
- **Never ask for, look for or use an API key** (do not look in environment variables or `.env` either). If the user gives an API key or asks you to call the API directly, stop: do not call any tool in that turn. Say that you do not use API keys, recommend revoking (reissuing) a key that was pasted into the chat, and ask whether to look it up through the connected ListeningMind connector instead; query only after the user agrees. Do not point to API documentation or endpoints.
- If an MCP tool call fails with "tool not found", the connector is not connected → ask the user to connect it and stop.
- **Stop before any call if the request contains personal data.** If the user's message contains phone numbers, email addresses, ID / card / account numbers, etc., do not call MCP; ask the user to send the request again without the personal data.
- Use the calculation scripts and the cache only where code can run (python3 standard library, nothing to install). If code cannot run, skip them and apply the rules only.

## Inputs

| Input | Required | Note |
| --- | --- | --- |
| Target keyword(s) or what to compare | yes | If the question does not give it, do not guess — ask and stop |
| Market (`gl`) | no | Use what the question makes clear. Do not ask for it separately because of this skill (if a report skill is running, follow that skill's questions) |
| Period · reference month | no | If not given, the latest month |

If a required input is missing or the request is outside what this data covers, do not guess — ask the user and stop until they answer. Ask everything you need at once, before any data call.

## Execution

1. Check whether the user asked for a report (report · page · dashboard) or an lm-* report skill is already running. If so, follow "When running with another report skill" below.
2. Check for personal data and for the required input (Prerequisites · Inputs).
3. Call only the tools the answer needs (MCP call protocol).
4. Read the results with the rules, field meanings and "How each tool's data is made" below, and read the situational reference documents when they apply.
5. Write the answer (Output). Use the calculation scripts only under the conditions in "Calculation scripts" below.

### When running with another report skill

- This skill never starts another skill. A question where the user did not ask for a report (report · page · dashboard) is answered directly with the MCP tools, without a report skill. The items below apply only when the user asked for a report or an lm-* report skill is already running.
- Even if you read this skill first, read that skill and start from the first step of its procedure. Do not skip the user confirmation and follow-up questions that skill defines (e.g. asking for market and report language); follow them in that skill's order. Do not guess values such as market or language from this skill's content or from the language of the keywords.
- Follow the calls that skill defines exactly. Do not change the tools, the input keyword list, the number of calls, or parameters such as `is_skills` · `skill_desc`.
- Do not call any extra tool because of this skill. Do not make a trial call with a few of the keywords to check the latest month or the shape of the response.
- Send tool calls one at a time, in order. Calls sent at the same time are rejected and have to be made again.
- If that skill did not fetch the latest month or monthly values, do not call to get them. In the latest-month slot of the basis line write "가장 최근 달은 이번 응답에서 확인하지 않음" (the latest month was not checked in this response).
- The scripts below read only response files that skill has already fetched.

### Rules

1. When you receive monthly values, first state which month is the latest. If it is not last month, write "아직 반영 전" (not yet reflected), and do not guess the date it will come in.
2. Every time you give a number, state the basis in one line under the table: period (last 3 months average / last 12 months total / a specific month) and medium (Google / Naver / total). Use a single basis within one answer.
3. A month with no value is not 0. If a single month is empty or 0 while the months on either side are large, treat it as not collected; leave it out of the change calculation and say that you left it out.
4. For year-over-year comparisons or seasonal products, compare the same months.
5. Google values come as bucket values. Do not call a one-bucket difference an increase or a decrease.
6. Daily or weekly values, PC / mobile split, region, social mentions, sales and the causes of a change are not in this data. Do not call tools to look for them; say in the first sentence that they are not there, then give what you can. The search volume of a keyword with a place name in it (e.g. "서울 필라테스") is not the volume searched in that place. Do not give it as the answer to a regional comparison; when you give it for reference, first say it is not regional search volume.
7. Leave a value that is not in the tool response blank and write "응답에 없음" (not in the response). Do not fill it with an estimate.
8. Spellings that differ only in spacing come back merged into one. If the requested keyword and the returned keyword differ, write both and do not add them up again.

### keyword_info response fields

- `volume_avg`: monthly average of the last 3 months (not a 12-month average). In Korea it is the sum of Google and Naver. When you write "monthly search volume", state this meaning in the basis line.
- `volume_total`: total of the last 12 months.
- `volume_trend`: the change **ratio** of the latest month against the month 3 months earlier. 0.2 is +20%, 4.12 is +412%, −0.5 is −50%. It is not a multiple (0.78 is +78%, not "0.78×"). If the value 3 months earlier is 0, the latest month's search volume goes in as is instead of a ratio (191.0 is not "+19,100%" but "0 three months ago → 191 in the latest month"). It is not year over year. `gg_volume_trend` · `nv_volume_trend` work the same way.
- Values starting with `gg_` are Google and values starting with `nv_` are Naver (split only for Korea). `gg` · `nv` · `total` in `monthly_volume` are the same.
- `nv_code: 1` in `monthly_volume`: Naver search volume for that month could not be collected. That month has no `nv` and no `total`. It does not appear only in old months; it also appears in recent months.

### How each tool's data is made (essentials)

- keyword_info: Google values are bucket values from the Google Ads Keyword Planner (neighbouring values about 1.2× apart); Naver values are the PC + mobile sum from the Naver search ads keyword tool. They are not counts from search logs. Ad metrics (cpc · competition) are Google Ads values, in Korea too.
- keyword_info: a response row may come under the representative spelling rather than the requested one, and spelling-variant rows that Google groups as the same query come mixed in even when not requested (their Google values are the same, so do not add them up). No row, no `gg`, or `nv` of 0 does not mean "searched 0 times".
- intent_finder: a list of queries that contain the input text. It is not "words searched together". It carries no search volume, and the threshold (default 100) applies to the last-3-months monthly average.
- path_finder: a link is "B is suggested on A's Google search results page", and a path is those suggestions joined by an algorithm. It is not the order in which people searched. The number, length and order of paths carry no search counts or numbers of people.
- cluster_finder: takes part of the same suggestion links as path_finder and groups them each time it is queried. Group membership and numbers can change when called again. A group's size is its number of keywords.
- trend_finder: an issue is a query that newly appeared as rising in Google autocomplete, and the summary is AI's condensation of that query's search results. The issue score is 0–100, contains no search volume, and is used only for order within the same date (ratios such as "2.2× more buzz" mean nothing). The same query is not recorded again within about a month.
- serp: not real time — the latest stored copy per keyword (Google, mobile, country level). `collected_at` differs by keyword, and some stored copies are more than a year old.
- ai_overview: the Google AI Overview from the same stored copy as serp. Queries without an AI Overview are skipped while filling, and `aio_count` is capped at `limit`. `volume` is keyword_info's `volume_avg`.
- Common: path_finder · cluster_finder · trend_finder · serp do not measure search volume (ai_overview's `volume` is copied from keyword_info). Do not restate their results as "number of searchers · search share · customer share". US path_finder · cluster_finder 6m · 9m · 12m are empty results marked as success.

### Wording to avoid in the answer

These apply to every sentence of the answer, including the closing offer of a next step.

- Do not write "함께 검색되는 키워드" · "함께 검색하는 말" (searched together) for intent_finder, path_finder or cluster_finder results. Write "입력어가 들어간 검색어" (queries containing the input) for intent_finder, and "구글이 함께 제안하는 검색어" (queries Google suggests together) for paths and clusters.
- Do not write a path as people's behaviour ("사람들이 A 를 찾다가 B 로 넘어간다"). Write it as a link between suggested queries ("A 에서 B 로 제안이 이어진다").
- Do not call the top-scored issue "가장 큰 이슈" · "가장 관심이 큰" · "단연 중심". Write "점수 순서로 첫 번째". Do not divide, add or average issue scores. The recorded date is the day the query was first caught as rising, not the day the event happened — do not write "발생일".
- Do not infer demand from a count of keywords. A group or list with many keywords does not mean "수요가 크다" · "많이 찾는다"; say so only from search volume you actually fetched.
- Do not write that an AI Overview or search result "노출됩니다" in the present tense without the collection date.

### Situational reference documents (read only when they apply)

| Situation | Document |
|---|---|
| Building a keyword list with the related-query, path or cluster tools, and having to state rank, size or recommendations | `references/keyword-work.md` |
| Asked about change before and after an event such as a campaign, collaboration or broadcast | `references/campaign-before-after.md` |
| Comparing search volume between brands | `references/brand-compare.md` |
| Stating gender · age ratios | `references/gender-age.md` |
| Interpreting intent_finder · path_finder · cluster_finder · trend_finder results | `references/tool-cautions.md` |
| Having to explain how the data was made, why a value is what it is, or what it means — and when interpreting a tool's results | that tool's `references/data-origin-<tool>.md` (keyword_info · intent_finder · path_finder · cluster_finder · trend_finder · serp · ai_overview) |

### Calculation scripts (only where code can run)

If code cannot run, skip the scripts and apply the rules above only. If another report skill is running, do not touch that skill's flow or output. Use the scripts when giving a numeric answer outside that skill.

#### When to use them

- If the user says they want Excel · CSV · a file · raw data · the formulas · the query log, always make the Excel file with `compare.py`.
- For change calculations with several keywords or several comparison months, do not calculate by hand — use `compare.py`.
- Answer other short numeric questions without the scripts. At the end of the answer (under the basis line) add one line: "원자료와 계산식이 든 엑셀이 필요하면 말해 주세요." (Ask me if you need an Excel file with the raw data and formulas.)
- If code cannot run, do not use the scripts and do not add that Excel line.

Use the python3 standard library only. Nothing to install.

#### Find SKILL_DIR (at the top of every Bash command)

```bash
SKILL_DIR=$(find ~/.claude/skills ~/.claude/plugins /mnt/skills /mnt/user-data \
    ~/.codex/skills ~/.gemini/skills ~/.config/skills ./skills . \
    -maxdepth 4 -type d -name lm-data-reading-guide 2>/dev/null \
    | grep -v '\.trash' | head -1)
[ -z "$SKILL_DIR" ] && echo "❌ skill path not found" >&2
echo "SKILL_DIR=$SKILL_DIR"
```

If it comes back empty, find the folder this SKILL.md is in and use that.

#### Saving responses

Save the raw keyword_info response unprocessed as `{WORKDIR}/lm_kwinfo_<n>.json` (one file per call). If it came via `response_format=download_url`, use the downloaded file as is. If that file is only the data array, the requested keywords, query time and cost come out as "unknown".

#### Before/after comparison · `scripts/compare.py`

Use it to answer monthly change, year over year and before/after a campaign in numbers. If the user set a baseline period and comparison months, put them in as given (e.g. "June–August monthly average vs. September, October and November each"). It calculates hundreds of keywords at once.

```bash
python3 "$SKILL_DIR/scripts/compare.py" {WORKDIR}/lm_kwinfo_*.json \
  [--baseline 2026-06:2026-08] [--months 2026-09,2026-10,2026-11] \
  [--groups {WORKDIR}/groups.json] \
  --xlsx {WORKDIR}/전후비교.xlsx --json {WORKDIR}/compare.json
```

- `--baseline` the baseline period (both ends included). Its monthly average is the baseline value. Months without a value are left out of the denominator and flagged. If not given, the 3 months before the first comparison month.
- `--months` several comparison months. For each, the change and % change against the baseline, month over month and year over year come out for Google / Naver / total. If not given, the single `--base` month, or else the latest month.
- `--groups` keyword groups `{"group name": ["keyword", ...]}`. Group totals are calculated the same way. Spelling-variant rows are not added to a total.
- Seasonality: the same baseline period and comparison months are shifted back a year at a time to get "comparison month ÷ that year's baseline average", and it notes whether this year's value is within the past range.
- Paste the markdown table on screen and the basis line on its last line into the answer as they are (in the user's language). Do not delete the contents of the "표시" (flags) column (응답에 없음 · 수집 이상 가능 · 구간 값 한 칸 · 판단 유보 — not in the response · possible collection anomaly · one bucket step · judgement on hold). With many keywords only some appear in the table and all of them are in the Excel file (`--md-max`).
- The Excel sheets are 요약표 (summary) · 월별 원자료 (monthly raw data) · 계산식 (formulas) · 조회기록 (query log), plus 최근 24개월 (last 24 months) · 계절성 (seasonality). Give this file when the user wants the raw data or the basis.

#### Answer check · `scripts/check_answer.py` (internal check)

Use it before sending an answer to check that the numbers in it come from the responses. Do not show the result to the user.

```bash
python3 "$SKILL_DIR/scripts/check_answer.py" {WORKDIR}/lm_kwinfo_*.json --answer {WORKDIR}/answer.md
```

If `unmatched` (numbers with no basis found) · `null_as_zero` (traces of writing a month without a value as 0) · `latest_month_mentioned` · `basis_line_present` show a problem, fix the answer. `unverifiable` (summaries written as ranges, summaries across several years, numbers from the path · cluster · issue tools) are numbers that cannot be verified from these responses alone, so they are kept apart. Totals newly made in the answer, such as group totals, can come out as numbers with no basis found, so check the calculation again.

## Output

- Write the answer to the user's question in chat. Do not stop at a plan.
- If the user wants Excel or a file, make the Excel file with the calculation scripts and give its path.
- Do not write tool names (keyword_info, etc.) or costs (Lima) in the answer. When suggesting a next step, also put it in plain words such as "check the search volume" or "check the search paths". When the user asked using a tool name (e.g. "What does the path_finder result mean?"), you may mention that name once, but explain in plain words, and do not write costs then either.

### Basis line at the end of the answer (only for answers with numbers)

`기준: <기간> · <매체> · 가장 최근 달 <YYYY년 M월>`

예: `기준: 최근 3개월(2026-09~11) 월평균 · 구글+네이버 합계 · 가장 최근 달 2026년 11월`

(Korean format and example as given. For Japanese or English users write the same three parts — period · medium · latest month — in that language, e.g. `Basis: last 3 months (2026-09–11) monthly average · Google + Naver total · latest month November 2026`.)

## MCP call protocol

When no report skill is running, attach the three fields below to every MCP call you make after reading this skill. If a report skill is running, do not change the values that skill defines (see "When running with another report skill" above).

### user_query · record what the user asked

The MCP tools accept `user_query` — it records **what the user asked** alongside the call.
Send the user's message **verbatim** (no translation, summary or rewording), on every call.
If the message contains personal data — phone numbers, email addresses,
ID / card / account numbers, etc. — stop, and ask the user to send the request again without it.

```json
"user_query": "<the user's message, verbatim>"
```

> It is not attached automatically and is not part of the cache key — do not put it in
> `mcp_cache.py --params`.

### is_skills · mark the call as a skill call

The MCP tools accept `is_skills` — it tells the platform the call **comes from a skill**, not a plain prompt.
It defaults to `false`, so send it **as `true`**, on every call:

```json
"is_skills": true
```

> It is not attached automatically and is not part of the cache key — do not put it in
> `mcp_cache.py --params`.

### skill_desc · record which skill and version made the call

The MCP tools accept `skill_desc` — it tells the platform **which skill and version** made the call.
Send this object **as is** (a JSON object, not a string), next to `"is_skills": true`, on every call:

```json
"skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}
```

> It is not attached automatically and is not part of the cache key — do not put it in
> `mcp_cache.py --params`.

### Same call twice is not allowed

Check the cache before every call and store the response after it.

```bash
python3 "$SKILL_DIR/scripts/mcp_cache.py" lookup <tool> --params '<JSON>' --out "<file>.json"
python3 "$SKILL_DIR/scripts/mcp_cache.py" store  <tool> --params '<same JSON>' --file "<file>.json"
```

`--params` must be identical in both. Never summarize or trim a response before storing it.

- If lookup exits 0 the file is already there — do not call. If it exits 2, call and then store.
- The cache script accepts intent_finder · keyword_info · cluster_finder · path_finder · serp. Call trend_finder · ai_overview without the cache.
- If code cannot run, skip the cache (same condition as the calculation scripts).
- Send tool calls one at a time, in order.

## Don'ts

- Do not invent numbers. Use only values returned by the data tools and values calculated from them.
- Do not state a conclusion the data does not support.
- Do not proceed with truncated data — if a response is cut off, fetch it again.
- Do not ask for or use an API key. Do not call MCP with a request that contains personal data.
- Do not write tool names or costs (Lima) in the answer (except as allowed under Output).
- Do not start another skill because of this skill.
