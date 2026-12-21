# serp — how the data is made

One-line definition: the most recent stored copy of a keyword's Google **mobile** search results page, from those ListeningMind collected in advance. It is not the search result at this moment.

## Where it comes from

- Google only. No Naver search results.
- Mobile pages only. The location is country level, not city.
- It does not search in real time. It returns what was stored.

## How it is made

- Not every keyword is recollected on a fixed cycle. Within the collection capacity, high-priority keywords are recollected first, so the collection date differs by keyword.
- Korean keywords usually have stored copies from within a few weeks, but the US · Japan and keywords with small search volume sometimes return copies more than a year old (for small Japanese keywords this was the case most of the time).
- There is no step that filters out old stored copies.

## When it changes

- It changes only when that keyword is recollected. Calling again in between returns the same stored copy (the same `collected_at`).
- There is no input to choose a past point. It is always the single latest stored copy.

## Meaning of response fields

| Field | Meaning |
|---|---|
| `collected_at` | the time the stored copy was collected. This is the date to attach when you talk about the results. Not `request_at` (the time the tool was called) |
| `type` | the kind of page block (organic results, AI Overview, related questions, related searches, images, etc.) |
| `sequence` | the block's position on the whole page |
| `position` | rank counted among organic results only |
| `num` (input) | does not change the response. The stored copy comes back as is. "20 results" is not the number of organic results |

No field in the response body states device, region or language (the device shows only as mobile in the request details).

## Why values are missing or left out

- Keyword with no stored copy: a success response with empty `data` and no `collected_at` key at all.
- A particular block (e.g. AI Overview) is missing: it was not on the page that one time it was collected. It does not mean it is missing now.

## Reading it this way is wrong → say this instead

| Wrong reading | Say instead |
|---|---|
| "it ranks 3rd on Google now" | "it was 3rd among organic results in the stored copy of `collected_at` (date)" |
| `sequence` 3 → "search rank 3" | "it is the third block on the page. Rank is `position`" |
| "the rank went up / was pushed down" | "this tool is a single stored copy, so it cannot tell change" |
| "it is like this on PC too / seen from Seoul" | "based on the Google mobile, country-level page" |
| describing several keywords' results as one day's pages | "collection dates differ by keyword (write each `collected_at`)" |
| "Naver search results are like this too" | "there are Google search results only" |

## Not confirmed

- The login · personalization state at collection.
- The overall distribution of collection dates by country and keyword (what was seen is a partial sample).
- How an AI Overview stored as an error message comes back.
