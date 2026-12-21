# path_finder — how the data is made

One-line definition: a sequence of keywords made by an algorithm choosing and joining lines that come into and go out of the seed, in a picture where the "People also search for" · "Related searches" suggestions on Google search results pages are collected as links between keywords. It is not a record that followed people's search order.

## Where it comes from

- One link is "B appeared as a suggestion on A's Google search results page" (A → B). Search logs, sessions and user movement records are not used.
- Google search results are collected and the picture is built separately for each country (kr, jp, us). Naver search results are not used.
- Search results were collected on different days for different keywords. Even within one result, links collected at different times are mixed.
- It uses the same link picture as cluster_finder.

## How it is made

- When a request comes, a small picture is made from the links around the seed, and an algorithm chooses strongly connected lines to make paths. The same input gives the same result.
- One path has 3–8 keywords. 2-keyword paths are dropped and paths are cut at 8.
- The seed appears only at the start of a path (going out of the seed) or at the end (coming into the seed). It never appears in the middle.
- The going-out side and the coming-in side are picked separately and mixed. The ratio differs by keyword and time point.
- Reducing `limit` gives part of the larger result, but not the first N cut from the front.
- If the input spelling is not in the picture, it is looked up under another spelling (written together, plural, etc.). The response has no sign that it changed ("electric bike" → "electric bikes" in the seed slot). Check the keyword actually looked up by the keyword common to the starts and ends of the paths.

## When it changes

- The link picture is rebuilt periodically. The response has no reference date for the picture.
- `time_point` is one of curr (now) and 3m · 6m · 9m · 12m (points about 3 · 6 · 9 · 12 months earlier). The date cannot be set directly.
- In the US only curr and 3m return results. US 6m · 9m · 12m are empty results marked as success without an error. Do not read them as "there are no paths".

## Meaning of response fields

- `data`: an array of paths. One path is an array of keyword names.
- There are no number fields. No search volume, number of people moving, frequency or collection date.
- Left → right in a path is the same direction as "the right keyword is suggested on the left keyword's search results".
- The order of the paths is not by search volume (it does not match when checked against current search volume). What the order is based on is not confirmed.

## Why values are missing or left out

- Empty result: that spelling is not in the picture (it comes back as success, not an error). Or US 6m · 9m · 12m.
- A keyword is not in the paths: not collected yet, merged into a representative spelling, not on the lines the algorithm chose, or dropped by `limit`. It does not mean there is no interest.

## Reading it this way is wrong → say this instead

| Wrong reading | Say instead |
|---|---|
| "people search B after A" | "Google suggests B on A's search results" |
| "one path = one person's search order" | "a line joining suggestion links by an algorithm" |
| "30% of paths pass X = 30% of people go to X" | "the share of fetched paths that contain X (changes with the count limit and sort)" |
| "the first path is the most travelled route" | "the order is not by traffic or search volume" |
| "long path = long deliberation / end = drop-off" | "paths are cut to 3–8 keywords and the end is an endpoint set by the algorithm" |
| "searched as many times as the path length (or count)" | "paths carry no search counts" |
| "difference between curr and 3m = event effect" | "the suggestion links at the two points differ like this (the cause cannot be told from this data)" |

## Not confirmed

- What the order of the paths is actually based on.
- Exactly which period of data each point's (curr, 3m …) result was built from. The response has no reference date.
- The order in which the input spelling is replaced with other spellings.
