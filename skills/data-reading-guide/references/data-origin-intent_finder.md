# intent_finder — how the data is made

One-line definition: a list that returns, by name only, the queries among the keywords ListeningMind has collected **that contain the input text**, sorted by search volume. It is not a list of words people searched together.

## Where it comes from

- The keyword pool is queries collected by following "People also search for" · "Related searches" on Google search results pages. Search volume (Google, and Naver in Korea) is attached, and only those with valid Google search results are kept for lookup.
- Search sessions and user behaviour records are not used.

## How it is made

- The input is split on spaces, and keywords that **contain all the pieces** are found. Order does not matter ("비건 화장품" → "화장품 비건 뜻", "비건 인증 화장품").
- The results for a seed written as one word are part of the results for the same seed written with a space. "전기자전거" catches only words where "전기자전거" runs together; "전기 자전거" also catches words where the two are apart ("전기 세발 자전거"). To get a wider list, write it with a space.
- Uppercase English is looked up as lowercase.
- The search volume threshold (`volume_threshold`, default 100) applies to `volume_avg` (monthly average of the last 3 months, in Korea Google + Naver). A keyword with a large 12-month total is still left out if its 3-month average is below the threshold.
- Default sort is `volume_avg` descending, default count 100 (max 10,000). Several seeds come back merged into one list, and the count limit applies after merging.

## When it changes

- The keyword list and search volume are updated on the same basis as keyword_info. Search volume changes monthly.
- If the representative spelling changes, a spelling seen yesterday can appear as a different spelling today.

## Meaning of response fields

- `data`: an array of keyword strings. No search volume or rank values. Only the order follows the sort key.
- The order among keywords with the same search volume can change from call to call.
- The top of a list fetched with `sort: volume_trend` is often not "keywords that rose most" but keywords whose value 3 months earlier was 0, so the search volume number went into the trend slot (see volume_trend in `data-origin-keyword_info.md`).

## Why values are missing or left out

Not being on the list does not mean nobody searches it.

- Its 3-month average search volume is below the threshold.
- It was cut by the count limit (`limit`).
- It does not contain the seed text (aliases, abbreviations, English spellings and competitor brands do not appear however closely related).
- It has not been collected yet, or has no valid search results, so it is not available for lookup.
- It was grouped under another representative spelling.
- It was dropped by format rules (overly long queries, etc.) or an exclusion list.

## Reading it this way is wrong → say this instead

| Wrong reading | Say instead |
|---|---|
| "words searched together with this keyword" | "queries that contain this text" |
| "list order = popularity ranking in this field" | "order by last-3-months search volume among queries containing the seed text (with the default sort)" |
| "the gap between #1 and #2 is large" | "this tool has no search volume, so check the gap with keyword_info" |
| "N related keywords = breadth of interest" | "a count set by the threshold and the count limit" |
| "not on the list, so nobody searches it" | "below the threshold or without the seed text, so not caught by this lookup" |
| "all results are related words" | "anything that matches the text appears, so unrelated words can be mixed in" |

## Not confirmed

- Why keywords without the seed pieces occasionally appear (e.g. "lg 공기청정기" in the results for "lg 제습기").
- What goes into the exclusion list and on what basis.
