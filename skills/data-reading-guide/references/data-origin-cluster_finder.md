# cluster_finder — how the data is made

One-line definition: part of the keyword links joined by the "People also search for" · "Related searches" suggestions on Google search results pages, fetched around the seed and divided into densely linked clumps each time it is queried. It is not a group of people who searched together.

## Where it comes from

- It uses the same link picture as path_finder. One link is "B appeared as a suggestion on A's Google search results page". Search logs, sessions and per-person records are not used.
- Built separately per country. Search results were collected on different days for different keywords.

## How it is made

- Links are followed from the seed up to `hop` steps and fetching stops at `limit`. There is no fixed order for which links are caught first, so with the defaults (hop 2, limit 500) sometimes only the area around one of the seed's neighbours is captured.
- Changing `hop` does not attach more to the same thing; a completely different piece can come back.
- Groups (communities) are not divided in advance; they are calculated **on every query** from only the links fetched. Calling the same input again can change group membership and numbers. The links (rels) themselves come back the same for the same input.

## When it changes

- The link picture is rebuilt periodically. The response has no reference date for the picture.
- `time_point` is one of curr and 3m · 6m · 9m · 12m. In the US only curr and 3m return results, and US 6m · 9m · 12m are empty results marked as success.

## Meaning of response fields

- `rels`: an array of [A, B] pairs. Even when called to ignore direction (UNDIRECTED), the order in a pair is the stored direction, i.e. "B is suggested on A's search results".
- `communities`: {group number: [keywords…]}. The numbers are only serial numbers given in order, carry no meaning, and change from call to call.
- `data_type`: `rels` has no groups, `communities` has no links, `all` has both.
- No search volume, group names or link strength come back.
- Group size = the number of keywords in the group, counted within the fetched range (hop · limit).

## Why values are missing or left out

- A keyword is not in the result: cut by `limit`, not collected yet, or merged into another representative spelling. You cannot say "there is no relation".
- Empty result: that spelling is not in the picture, or it is US 6m · 9m · 12m.

## Reading it this way is wrong → say this instead

| Wrong reading | Say instead |
|---|---|
| "A and B are searched together" | "Google suggests B on A's search results" |
| "same group = same intent / same customers" | "a clump of keywords with dense suggestion links (several intents and homonyms can be mixed)" |
| "largest group = largest demand" | "the group with the most keywords (by keyword count, not a share of search volume)" |
| "group 3 got bigger than 12 months ago" | "numbers change from call to call, so compare only after pairing groups by keyword overlap" |
| "only in the current result, so newly emerged interest" | "it was not in that past point's result (a difference mixing suggestion changes, recollection timing and the range cut)" |
| comparing the number of groups between results with different limit · hop | "the fetched ranges differ, so they cannot be compared" |

## Not confirmed

- The rule for which links are caught first when `limit` is hit.
- Exactly which period of data each point's result was built from.
