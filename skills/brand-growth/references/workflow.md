# Brand Growth Strategy · Execution procedure

One run makes one page. The brand-strategy flow that ships inside this skill makes the page — in full,
by its own guide. The demand-shift flow runs only up to its compute step. `scripts/growth.py` then
puts the summary on top, adds one section and hides the section the summary replaces. Numbers come
from the scripts; you (the LLM) write what the sibling flows ask for, plus **one answer sentence per
question**.

At the very start of every Bash command, set `SKILL_DIR` as in SKILL.md ("Discover SKILL_DIR"), and

```bash
BS="$SKILL_DIR/borrowed/brand-strategy"; SD="$SKILL_DIR/borrowed/search-demand-report"
```

**Inside a sibling's step, that sibling's folder is `SKILL_DIR`.** Its guide gives the exact cache and
download commands; use them as written with that folder. The rules in SKILL.md "MCP call protocol"
(`user_query` · `is_skills` · `skill_desc` · one call at a time · failed calls) hold for every call.

`{RUN}` is the brand-strategy run folder (`runs/<slug>`). The demand-shift flow keeps its files in
a sub-folder of it, so one folder holds the whole run:

| Folder | Whose files |
|---|---|
| `{RUN}/config.json` · `data/` · `work/` · `report/` | brand-strategy |
| `{RUN}/demand/` | the demand-shift flow's WORKDIR |

## Step 0 — Inputs

**Personal data and keys first** · If the user's message contains personal data, an API key or a password,
stop here (0 MCP calls) and ask them to resend without it.

1. One brand name. Only a category given → ask which brand. Several brands → ask which one is the subject.
2. Confirm market and language in **one** question at most. Do not ask which analysis to run.
3. Only one of the "not questions of this skill" asked (SKILL.md) → answer in the conversation and stop.
   0 MCP calls.
4. State the cost line from SKILL.md and **wait for the user's go**. This is the only run-wide confirmation.
   If a later step would cost more than what was stated (for example a re-collection the sibling flow asks
   for), say so and ask again before calling.

## Step 1 — Run the brand-strategy flow in full

Read `$BS/GUIDE.md` and its `references/`, then follow that procedure **from its step 0 up to and
including its render (step 6). Stop before publishing** — that comes in Step 6 below.

- Wherever those files say `SKILL_DIR`, use `$BS`.
- Skip nothing in them. The existing summary is hidden on the final page, but the render needs it.
- Inputs already settled in Step 0 are not asked again. The seed is the brand (brand input, 1-A).
- In `work/strategy.json` write `title` as the brand, the market and "brand growth strategy" in the
  REPORT LANGUAGE (e.g. `<brand> <market> 브랜드 성장 전략`). Everything else is by its spec.
- **A brand name that is also another word or a person's name** (a film character, a bank, a tool
  maker): two things break silently, so check both before `analyze.py`.
  - Exclude words — keep them to **phrases that cannot occur in a sentence about the category**. Its
    analysis applies the same list to AI-overview text, so a common word there (a tool, a place, a
    lid part) erases the brand from every answer that mentions it.
  - The brand's path file — open it and read the recorded seed. If it is spelled or spaced
    differently from the brand, the brand rules will not match it; fetch the path for
    `<brand> <main category word>` and use that file as the brand's own path.
- Keep three things for the next step: the **subject brand**, the **confirmed rival set**, and the
  **main category word** (the first category word used for its category comparison).
- The result is `{RUN}/report/index.html`, `{RUN}/work/analysis.json` and `{RUN}/work/strategy.json`.

## Step 2 — Our trend against the market (demand-shift flow, compute only)

Read `$SD/GUIDE.md` and `$SD/references/workflow.md` (and the reference files it points to as you reach
them). With `SKILL_DIR` = `$SD` and `WORKDIR` = `{RUN}/demand`, do **its Step 0 through Step 4
(`build`). Stop there** — no `facts.md` reading for a narrative, no `narrative.json`, no render.

- Seed = the **subject brand**. Market and language as in Step 0. If the brand name is also another
  word, or the brand sells several categories, use `<brand> <main category word>` instead and say so
  in Step 7 — the trend is then that of the brand in its main category.
- The mode must come out as **entity** (brand / product). If its fitness check says the seed reads as a
  category or asks its fixed question, follow its `ask.md` — but a run that ends in category mode
  cannot answer q1; stop and tell the user.
- Its comparables are chosen by its own method. Where its method lets you choose, prefer the rivals
  confirmed in Step 1 so the two sections name the same brands. A Step 1 rival missing from its
  candidate list may still be added as a pick when its plan accepts it.
- If its build warns that the verdict is unstable or that comparables are not close, keep the set its method
  chose and carry the warning into the `q1` answer in Step 4 (one clause saying the verdict changes when a
  named comparable is left out). Its guide's "add an insight line" does not apply — this skill stops that
  flow at build, so there is no insight line to write.
- The result is `{RUN}/demand/facts.json`.

## Step 3 — Digest

```bash
python3 "$SKILL_DIR/scripts/growth.py" digest --run "{RUN}" --out "{RUN}/digest.md"
```

Read `{RUN}/digest.md`. It holds every number the answers may use, grouped by question. If it stops with
an error naming a missing file or value, the step that makes that file is not finished — go back to it.

## Step 4 — Write the answers

Write `{RUN}/answers.json` in the REPORT LANGUAGE:

```json
{"q1": "…", "q2": "…", "q3": "…", "q4": "…", "q5": "…", "q6": "…"}
```

- **One sentence per question.** A sentence that states what the data shows, then stops.
- **Do not type numbers.** Every number in the digest has a reference next to it, like `18,733 {n12}`. Write
  the reference with its braces (`{n12}`) and `inject` puts the number in, sign and unit included. A reference
  works only in the question whose section it sits in. A number that is not in the digest — a count you
  made, a ratio or a multiple you worked out — is not written at all. Only periods ("6 months", "4 years")
  may be typed. Wrap search terms and brand names in 「」.
- State the period with every change: `q1` is the 4-year change, `q2`–`q4` are year over year.
- `q1` · state the demand-shift verdict **by its reference** (the digest gives the verdict a number like any
  figure; `inject` puts the wording in, in the report language, and refuses a `q1` without it). `hold` → say no verdict was made and why (too few comparables).
- `q2` · `q3` · name the purposes and situations at the top and bottom of the lists, reading the
  percentage **together with the change in volume** — a small group can show a large percentage. Groups the
  digest lists as having no prior-year value are neither growing nor shrinking; leave them out. The two
  lists cover different keyword sets: say which list a figure comes from, and do not add them up.
- `q4` · the rivals and their share **within the chosen brand set**, from the brand list. Do not call it
  market share.
- `q5` · where rivals are strong, from the position verdicts.
- `q6` · the priorities from `strategy.json`'s plan, by name. Do not invent a task that is not in the plan,
  and do not carry over the targets or KPI figures written in it — they were not computed from the data.
- `q1` · "the market" here is the median of the comparison brands, not the whole market. Say so.
- If a list holds clearly unrelated items (a purpose or category that is not about this market), do not
  build the answer on it, and say so in the sentence when it changes the ranking.

## Step 5 — Assemble and check

```bash
python3 "$SKILL_DIR/scripts/growth.py" inject --run "{RUN}" --answers "{RUN}/answers.json" --lang <lang>
python3 "$SKILL_DIR/scripts/growth.py" check  --run "{RUN}"
```

- `inject` does not redraw the sibling's numbers. It calls the demand-shift flow's own renderer for the sections it
  needs and places those screens in the page, so every file that render reads must be in its
  work folder (`{RUN}/demand`) — do not delete intermediate files.
- `inject` edits `{RUN}/report/index.html` in place. It can be run again after fixing an answer —
  everything it adds is replaced, not doubled.
- A `⚠` line names the answer and what is wrong — a typed number, an unknown reference, or a reference from
  another question → fix the sentence and run `inject` again. The page is not changed until every answer passes.
- A `❌` line that names a place it could not find means the sibling page's structure is not what this
  skill expects. Do not edit the page by hand; report it.
- Go on only when `check` prints no `✗`.

## Step 6 — Publish

Publish `{RUN}/report/index.html` exactly as the brand-strategy guide's publish step says (`$BS/GUIDE.md`
— including declaring the capability its in-page Q&A needs, in the order it gives). Never publish before
Step 5 passed.

## Step 7 — Tell the user

In the REPORT LANGUAGE, briefly:

1. the six answers, one line each;
2. the link or path of the page;
3. the cost and the number of MCP calls: run `python3 "$SKILL_DIR/scripts/pagekit.py" cost --dir "{RUN}"` and report its line as
   printed — **do not add the costs up yourself**. (After each MCP call that was not a cache hit, record it:
   `python3 "$SKILL_DIR/scripts/pagekit.py" cost --dir "{RUN}" --tool <tool> --cost <cost_detail.total_cost>`.)
4. anything the page does not answer that the user asked for (SKILL.md "Not questions of this skill").

Do not paste the page's tables into the conversation.

## Picking a run back up

Every step leaves files in `{RUN}`. To continue an unfinished run, check which of these exist and start
at the first missing one: `report/index.html` (Step 1) → `demand/facts.json` (Step 2) →
`digest.md` (Step 3) → `answers.json` (Step 4). Within the same conversation the session cache returns what was already fetched.
