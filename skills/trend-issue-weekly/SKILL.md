---
name: lm-trend-issue-weekly
description: >
  Weekly Issue Report (draft, scheduled runs) · Every week, matches the Google Trends
  "Trending now" list (7 days, one country) against a keyword pool, keeps the issues that
  concern the brand, its competitors or its category, pulls their issue records with
  ListeningMind MCP trend_finder, and renders one weekly issue page that also stores the
  history (state) so next week can show what continued, rose, faded or disappeared. Use it
  for "weekly issue report", "주간 이슈", "주간 이슈 리포트", "이번 주 이슈 정리",
  「週間イシュー」 when it runs as a scheduled routine. For a one-off issue map around a
  keyword, use lm-trend-issue-report instead.
allowed-tools: Bash, Read, Write, trend_finder, keyword_info, path_finder
metadata:
  author: AscentKorea
  category: output
  tags: report, trend, issue, weekly, schedule
---

# Weekly Issue Report (draft)

A scheduled routine starts on an empty machine every week. It checks out this repository,
reads last week's published page, runs the scripts, calls `trend_finder` once per seed, writes
the verdict notes and republishes the page **at the same URL**. The page is both the report and
the record store (`<pre id="state">`).

**Numbers and the page are built by code** (`scripts/weekly.py`). You write only the verdicts
and sentences in `notes.json`, with placeholders instead of numbers. Never hand-write HTML.

## Run

Follow [RUNBOOK.md](RUNBOOK.md) step by step — it is written so it can be pasted as the
scheduled routine's prompt.

| Step | Command | Who |
|---|---|---|
| A | read the artifact → `weekly.py state-extract` | LLM + code |
| B | `weekly.py fetch` → `select` → decisions → `plan` | code, LLM judges `needs_judgement` |
| C | `trend_finder` once per seed, raw saved verbatim | LLM (MCP) |
| D | write `notes.json` | LLM |
| E | `weekly.py diff` → `build` | code |
| F | republish to the same URL | LLM |

Reference: [state v2](references/state-v2.md) · [select rules](references/select-rules.md) ·
[notes.json](references/notes.md).

## MCP call protocol

- `trend_finder`, `keyword_info` and `path_finder`, only the calls listed in `plan.json` (`calls_list`).
  One call at a time; never two ListeningMind calls in one response.
- Use exactly the `call` object `plan.json` gives (`response_format` download_url, `is_skills` true and the
  `skill_desc` object are already filled in). The run budget is `LIMA_BUDGET` (default 30); plan cuts by priority.
- Retry `Too Many Requests` · `Internal Server Error` · `Service Unavailable` twice (5 s, 15 s).
  Stop on `Insufficient Lima` · `Account Locked` · `Credit Limit Exceeded` · `Invalid API Key` ·
  `Not Authenticated` and report the reason as given.
- Do not exceed the calls in `plan.json` (`lima_estimate` ≤ `budget`).
- Google Trends: the only URL read automatically is `/trending` (one request per country per run, no retry).
  The Explore page is disallowed by trends.google.com/robots.txt, so hourly interest is not read. Values from the
  Trending list are shown with "자료: Google 트렌드".

## Tests

```bash
python3 -m unittest discover -s skills/trend-issue-weekly/tests -v
```
