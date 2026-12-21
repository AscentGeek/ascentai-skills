# ai_overview — how the data is made

One-line definition: among the queries containing the seed text, it gathers those that had a Google AI Overview in the same Google mobile search results stored copies as serp, in order of search volume, and returns those AI Overviews. Answers from other AIs (ChatGPT, etc.) are not included.

## Where it comes from

- The **same stored copy** as serp. For the same keyword, `collected_at` and the AI Overview content are exactly the same as in serp. So the limits on collection date, device and region are the same as serp (`data-origin-serp.md`).
- Only the AI Overview on Google search results pages. No ChatGPT, Gemini app, Perplexity, Google AI Mode or Naver AI Briefing.

## How it is made

- The seed is expanded the same way as intent_finder (queries containing the seed text). The default search volume threshold is 10 (different from intent_finder's 100).
- The expanded queries are scanned in order of search volume and **only those with an AI Overview** are taken, up to `limit`. Queries without an AI Overview are skipped silently. So the N received are not "the top N by search volume".

## When it changes

- It changes when the serp stored copy is recollected. Even within one response, the collection date differs by keyword.
- An AI Overview can appear or not for the same query. What is here is from that one collection.

## Meaning of response fields

| Field | Meaning |
|---|---|
| `summary.total_keywords` | the number of expanded queries at or above the threshold (with or without an AI Overview). Same as the intent_finder result count at the same threshold |
| `summary.aio_count` | the number of queries with an AI Overview counted in search volume order up to `limit`, i.e. the smaller of `limit` and "the number of queries with an AI Overview" |
| `data[].volume` | the same value as keyword_info's `volume_avg` (monthly average of the last 3 months, in Korea Google + Naver) |
| `data[].collected_at` | the collection time of that query's stored copy |
| `references[]` | the list of sources the AI Overview cited (title · excerpt · source name · URL). There is no citation count field, so count them; take the domain from the URL |
| `text_blocks` | the AI Overview body. Sometimes comes back empty |

## Why values are missing or left out

"No AI Overview" means "Google does not show one" in only one of these cases.

- The search volume is below the threshold (default 10). Then `aio_count` is 0 even if serp has an AI Overview (calling with `volume_threshold: 0` brings it).
- The number of expanded queries is 0 (the seed is not available for lookup, or everything is below the threshold).
- Its search volume rank is beyond `limit`.
- There is no stored copy.
- There was no AI Overview that one time it was collected.

## Reading it this way is wrong → say this instead

| Wrong reading | Say instead |
|---|---|
| "`aio_count ÷ total_keywords` = AI Overview exposure rate" | "it is a stored-copy-based ratio only when `limit` was set at or above `total_keywords`. If smaller, it is capped at `limit`" |
| "the 10 received = the top 10 by search volume" | "the top 10 by search volume among queries with an AI Overview" |
| "`aio_count` 0 → AI Overviews don't appear for this topic" | "there were none within the threshold · stored-copy range. Check that query directly with serp" |
| "this is how AI talks about our brand" | "this is what the Google AI Overview said on the `collected_at` date" |
| "AI Overviews for this whole topic" | "AI Overviews of queries containing the seed text" |
| stating citation counts as an overall share | "citation counts counted within the received range (`limit` items)" |

## Not confirmed

- Whether old stored copies are filtered out separately (serp has no such step).
- How an AI Overview where Google returned an error message comes back.
