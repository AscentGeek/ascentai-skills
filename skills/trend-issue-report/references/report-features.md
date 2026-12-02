# What goes into the report

The page is drawn by `tir.py render`. This file says **what gets drawn** and **what you must
write in `meta.json`**.

## Page structure

| Area | Content | Source |
|---|---|---|
| Cover card | Dark gradient header · eyebrow · headline · seed · meta row | `meta.json` |
| Purpose | Lead paragraph under the cover | `lead` |
| 4 number cards | Issue count · 1st type · 2nd type · risk count | computed |
| Issue map | Date × score scatter · colour by type · legend highlight · hover card · last-14-days shading | code |
| 1 Summary | Risk first, then types by score share | `summary_html` |
| 2 Key issues | Up to 10 · click to expand detail | issues with `top: true` |
| 3 Types and brands | Type table · seed comparison table | computed |
| 4 Timeline | Key issues in date order | code |
| 5 Implications | Including what to analyse next | `implications_html` |
| 6 All issues and volume | Space-insensitive search · reference volume table | code |
| 7 Issue score | Concept only — no formula, weights or thresholds | code + `score_read` |

Every section is an accordion and only the summary starts open. Long footnotes collapse behind
a `+` button.

## The map

- X axis is the **issue record date** (not a launch or incident date); Y axis is a **square-root
  scale** of the score, because one outlier otherwise flattens everything else.
- Clicking a legend entry highlights that type and fades the rest. Highlighted points get
  keyword labels, skipped where they would overlap. The highlighted keywords are listed under
  the legend with their scores.
- Hovering a point shows a card: **keyword · one-line description · date · type · risk · score**.
- The type where **at least half the issues are risk issues** takes the red (`--bad`). The rest
  follow the palette order. Risk points get a red ring regardless of type. Risk is decided by
  you in Step 6, not by the word match — see `workflow.md`.
- The last 14 days are shaded, with the count in that window.

## meta.json keys

| Key | Required | Content |
|---|---|---|
| `title` | yes | Browser tab and artifact name. A short noun phrase |
| `headline` | yes | One sentence answering the two questions. HTML allowed (`<b>`) |
| `lead` | yes | Lead paragraph. HTML allowed |
| `seed` | yes | The seed keyword, shown in the cover card |
| `gl` | yes | `kr` · `jp` · `us` |
| `method` | yes | The method name chosen in Step 0 |
| `brand` | | Reference brand. Omit when there is none |
| `asof` | yes | Retrieval date, `YYYY-MM-DD` |
| `period_days` | yes | Window in days |
| `summary_html` | yes | Body of the summary section |
| `method_note` | yes | Retrieval basis, notation check, excluded issues (collapsed footnote) |
| `implications_html` | yes | Implications and next analysis |
| `volume_note` | | How to read the volume table (collapsed footnote) |
| `score_read` | | How to read the score — use this report's own examples |
| `map_how` | | How to read the map (collapsed footnote) |
| `note` | | One extra line for the meta row |

Write `meta.json` in the report language (`--lang`), not in Korean by default.

## Rules for the prose

- **Only confirmed facts go in the body.** For allegations about a real person, state only what
  is confirmed and do not repeat the allegation as the report's own sentence. For safety
  allegations, cite only official findings, company statements or recall notices with dates; if
  a cause is not officially established, write that it is not established. Efficacy, performance
  figures and superlatives are the source's claim, not fact ("the maker describes it as…"). If
  any of these appear, add the footnote that they are the source's claims and not verified by
  this report.
- **Search results always carry their collection date.** If the collection date precedes the
  issue record date, do not claim the result confirms the issue — the page marks it
  "collected before the issue".
- Short declarative sentences. Label estimates as estimates.
- No tool names or costs in the body.
