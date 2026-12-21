# Cautions by tool

Read this when interpreting intent_finder · path_finder · cluster_finder · trend_finder results.

intent_finder · path_finder · cluster_finder do not give search volume. Get search volume separately with keyword_info.

## trend_finder issue score

The issue score (issue_score) is a 0–100 score and contains no search volume. It is calculated from recency, how close the query is to its summary, the impact rated by AI and so on, and when there are several queries on the same topic only one representative stays high. So use it only to see order within the same date (index_date). Do not compare its size with scores from other dates, other keywords or other countries, and do not turn it into "N times more buzz". The exact formula and weights are not published, so do not make them up. Check scale separately with keyword_info search volume (`data-origin-trend_finder.md`).

## path_finder time points

time_point is one of curr (now) and 3m · 6m · 9m · 12m (the point 3 · 6 · 9 · 12 months before the query date). A date or period cannot be set directly, so a before/after comparison aligned to an event date cannot be made. If an event falls between two points, say only "the paths at that point and now differ like this", and do not write that the difference is because of the event. Do not state which period of data each point's result was built from (the response has no reference date).

## cluster_finder group size · share

When asked about the size or share of groups (clusters), call with data_type `all` (or `communities`) to get the group information (communities). With `rels` only there are no groups, so do not make up groups by counting links. Count size as the number of keywords in the group, and give share as a ratio to the total number of keywords. State in the answer "키워드 수 기준이며 검색량 비중이 아니다" (by keyword count, not a share of search volume). Groups are calculated on every query, so the same query made again can give different membership and numbers. If a share of search volume is needed, query the keywords with keyword_info and calculate it separately.

## cluster_finder time points

Do not write "newly emerged interest" just because something is in cluster_finder now. To talk about change, query a past point once more with time_point (curr, 3m, 6m, 9m, 12m) and compare with now (each call costs). When comparing points, keep limit · hop the same, and compare by the keywords in the groups, not by group numbers. There is no basis that a group number points to the same group across points (group size · share within one point is obtained from group information as in the section above). For keywords that are only in the current result, say only "they were not in that past point's result", and say that search volume rose only after checking keyword_info monthly values.

## Status

- intent_finder · path_finder · cluster_finder responses contain no search volume — confirmed
- the trend_finder issue score is 0–100, contains no search volume, and is for order within the same date — confirmed
- the exact formula and weights of the trend_finder issue score — not published (do not make them up)
- the meaning of path_finder · cluster_finder time_point values and that dates cannot be set — confirmed
- which period of data each path_finder · cluster_finder point's result is built from — needs checking (documents differ)
- cluster_finder can be queried at a past point — confirmed
