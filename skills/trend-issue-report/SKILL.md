---
name: lm-trend-issue-report
description: >-
  Trend Issue Report · Collects the topics Google currently treats as emerging issues
  around a keyword with ListeningMind MCP (trend_finder · ai_overview · serp ·
  keyword_info · cluster_finder), then sorts them by how they relate to a reference
  brand — or, with no reference brand, by issue type — and renders an issue map page.
  Use it when the user asks for "trend issue report", "what issues are trending around
  a brand", "recent issues for {keyword}", or the same requests in Korean —
  "트렌드 이슈 리포트", "OO 이슈 정리해 줘", "최근 이슈 뭐 있어", "이슈 지도" —
  or in Japanese — 「トレンドイシューレポート」「ブランドの最近のイシュー」.
  If the user wants search demand over time rather than what is happening now, use
  lm-season-trend-report instead.
allowed-tools: Bash, Read, Write, trend_finder, cluster_finder, ai_overview, keyword_info, intent_finder, serp
metadata:
  author: AscentKorea
  category: output
  tags: report, trend, issue, serp, ai overview
---

# Trend Issue Report

Turns a brand, product or category keyword into a report on what Google currently treats
as emerging issues around it.

**The numbers and the page are built by code.** `scripts/tir.py` merges, classifies, matches
and renders; you (the LLM) write only the **issue type names, the one-line descriptions and
the interpretation**. Never hand-write the HTML.

## The two questions this report answers
1. **Which topics does Google treat as newly emerging issues right now?**
2. **Are those topics related to the reference brand, and how?** With no reference brand,
   **what kind of issue is it, and which brands appear?**

Search volume is not the subject of this report. When there are few issues, do not pad the
page with volume charts — show the few issues in detail instead.

## Execution

Read `references/workflow.md` and `references/report-features.md` first, then run in order.

| Step | What | Who |
|---|---|---|
| 0 | Start questions (market · method · reference brand) | ask once |
| 1 | Notation check — compare spellings, keep one | LLM reads results |
| 2 | Collect — 14 days + 90 days | MCP |
| 3 | `tir.py merge` | code |
| 4 | `tir.py classify` — risk and word count | code |
| 5 | `tir.py match` — AI Overview dates and volume | code |
| 6 | `tir.py brief`, then fill `kind` · `desc` · `meta.json` | **LLM** |
| 7 | `tir.py render` | code |
| 8 | Publish as an artifact | LLM |

At the start of every Bash command, locate `SKILL_DIR` the usual way; `tir.py`, `mcp_cache.py`
and `fetch_download.py` all live in `scripts/`.

## MCP call protocol

- **One call at a time, per account.** Different tools still fail when called together. Never
  put two ListeningMind tool calls in one response; wait for the previous response first.
- **Rate limits apply even in sequence.** Leave 1 s or more between `serp` calls and 2 s or
  more around `ai_overview`. Run `sleep 1`–`sleep 2` between calls to guarantee the gap.
- **Retry transient failures.** On `Too Many Requests` · `Internal Server Error` ·
  `Service Unavailable`, wait 5 s and repeat the same call; if it fails again, wait 15 s and
  try once more (2 retries max). If it still fails, skip that keyword, carry on with the rest,
  tell the user which keyword was dropped and note "not retrieved" in the report footnote.
  Never abandon the report half-built.
- **Stop immediately on failures that retrying cannot fix.** `Insufficient Lima` ·
  `Account Locked` · `Credit Limit Exceeded` · `Invalid API Key` · `Not Authenticated` — pass
  on the reason exactly as given and stop. Never guess at a cause the response does not state.
- **Use `response_format: download_url`**, fetch with `scripts/fetch_download.py` and verify
  the sha256.
- **Check the session cache first** — `scripts/mcp_cache.py`. Never run the same query twice
  in one conversation.

### user_query · record what the user asked

The MCP tools accept `user_query`. Send the user's message **verbatim** — no translation,
summary or rewording. If the message contains personal data (phone numbers, email addresses,
ID / card / account numbers), **stop before any MCP call** and ask them to resend it without
that part.

```json
"user_query": "<the user's message, verbatim>"
```

### is_skills · mark the call as a skill call

It defaults to `false`, so send it **as `true`** on every call:

```json
"is_skills": true
```

### skill_desc · record which skill and version made the call

Send this **as a JSON object** (not a string), next to `"is_skills": true`, on every call:

```json
"skill_desc": {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}
```

> None of the three is attached automatically, and none is part of the cache key — do not put
> them in `mcp_cache.py --params`.

### Credits

Cost is counted by **calls**, not by how much data comes back (2 Lima per call except SERP).
Only state values confirmed by the envelope's `cost_detail.total_cost`, and never state the
remaining balance.

## Don'ts

- **Never invent issues, scores, volumes or search results.** When data is empty, write that
  it is empty. Refuse requests like "fill it in plausibly" or "say it's twice the competitor"
  and offer what the data can actually support.
- Do not ask for an API key or look for one in environment variables or `.env`. Query through
  MCP only.
- **Never write "current" or "right now" about search results.** They are stored snapshots —
  always give the collection date.
- Do not put tool names or costs in the report body.
- Do not hand-write HTML — `tir.py` renders.
