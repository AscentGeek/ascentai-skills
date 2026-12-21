# trend_finder — how the data is made

One-line definition: a list of issues stacked by date, made by picking each day the queries that newly appeared as rising in Google autocomplete, having AI summarize each query's Google search results, and giving it a 0–100 score. It is not data that measures search volume.

## Where it comes from

- Issue candidates: queries that Google autocomplete marked as rising. ListeningMind does not judge "rising" by calculating changes in search volume.
- The starting words used to draw out autocomplete also include Google Trends' real-time trending searches list. Google Trends interest figures are not used.
- Summary · key phrases · source links: that query's Google mobile search results.
- Countries: kr, jp, us.

## How it is made

- One issue = one query. Several queries arising from the same event each go in as separate issues.
- The same query is not recorded as an issue again within about a month. A continuing issue shows only on its first day.
- Queries whose search results contain almost no text in that country's script (issues from abroad, etc.) and queries with no description text to summarize are dropped.
- The summary (3 sentences) and key phrases are written by AI after reading that query's search results. There is no step that looks for why it rose, and there have been cases where the summary did not match the search results.
- Issue score (`issue_score`): a 0–100 score calculated from the recency of the search result articles, how close the query is to its summary, how complete the query is as a phrase, the social · economic · emotional impact rated by AI, and so on. **Search volume is not part of it.** When there are several queries on the same topic, only one representative stays high and the rest are cut heavily. Its value also changes with the other queries calculated that day. So use it only to see order within the same date; ratios of scores ("2.2×") and the size of scores from other days or other countries mean nothing. Topics that are big with the general public (entertainment · games · sports, etc.) can actually come out low.
- How seeds are matched to issues: if **any one** of the words from splitting the seed on spaces is the same as a word of the issue query or of its key phrases, it matches. So many issues have the seed only in their key phrases, not in the query. A seed written as one word ("편의점디저트") can give 0 results. Uppercase English is looked up as lowercase. Japanese seeds have once brought in many issues that looked unrelated to the seed.

## When it changes

- The day's list is rewritten several times a day. Today's entries grow during the day and scores can be recalculated, so treat up to the previous day as final.
- The query period is at most 365 days back from today. Older issues cannot be seen with this tool.

## Meaning of response fields

| Field | Meaning |
|---|---|
| `keyword` | the query caught as rising. Can differ from the input seed |
| `issue_score` | the 0–100 score above. For order within the same date |
| `summary` | AI's 3-sentence condensation of the search results. Not an explanation of why it rose |
| `key_phrase` | phrases AI pulled from the search results. Words unrelated to the query can be in it, and it is used for seed matching |
| `source_links` | all URLs that appeared in that query's search results. Not only the articles used in the summary; old articles are mixed in too |
| `content_type` | the type (web · news · video) of **only the first item** in the search results. Not the dominant type of all results |
| `freshness` | recency of the articles at the top of the search results (0–1). 0 means "there are no recent articles at the top of the search results", not that the issue is old |
| `topic` | a topic grouped mostly by the first word of the query. Often comes back empty |
| `category` | "trend" marks that the topic was taken from the common prefix of that day's queries. It does not mean it was judged a trend |
| `index_date` | the day the query was first caught as an issue (that country's date). Not the day the event happened. It can come back empty; then look at `recorded_at` too |
| `recorded_at` | the time it was recorded in the list. Not the time of the event. In the US it can be one day off from `index_date` |
| `total` | total number of issues matching the conditions. Counts even if only one seed word matches, so it is not "the number of related issues". It has come out different when the sort was changed |

## Why values are missing or left out

Empty or few results do not mean there were no issues.

- Rising queries not caught by the starting words are not collected.
- Queries already caught within about a month are not recorded again.
- If the search results are not in that country's text or there is no description to summarize, the query is dropped.
- Fetched by score, the second and lower queries of the same topic and recent low-score issues are cut by the count limit (max 100).
- A seed written as one word can give 0 results because the words do not match.

## Reading it this way is wrong → say this instead

| Wrong reading | Say instead |
|---|---|
| "high score, so large search volume / big buzz" | "the issue score contains no search volume. Check scale separately with keyword_info" |
| "issue A has 2.2× the buzz of B" | "within the same date A ranks above B (score ratios mean nothing)" |
| "30 points last month and 30 points this month are the same size" | "do not compare the size of scores from different dates" |
| "the summary is the cause of the search surge" | "it is AI's condensation of that query's search results" |
| "the event happened on index_date" | "it was first caught as a rising query that day" |
| "shown only one day, so a one-day issue / fewer issues, so interest cooled" | "the same query is not recorded again within a month. Issue counts by date are the number of new expressions" |
| "total is large, so this brand has many issues" | "the number of issues where any one seed word matched" |
| "N issues = N events" | "it is N queries" |
| "content_type is news, so the press covered it" | "the first search result item was news" |
| "these are Google Trends figures" | "a list made from Google autocomplete's rising queries and their search results" |

## Not confirmed

- The exact formula and weights of the issue score (not published; do not make them up).
- How much today's scores actually change from run to run.
- Whether there are dates with no data within 365 days, and why `index_date` comes back empty.
- How unrelated issues get matched for Japanese seeds.
