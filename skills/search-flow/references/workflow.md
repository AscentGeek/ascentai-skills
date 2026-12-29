# Search Flow Check · Execution procedure

One run makes one page. The comparison flow that ships inside this skill makes the page — in full, by its
own guide. The pathfinder flow's journey steps run on the same path file. `scripts/flow.py` then puts the
answers on top, draws the journey section and hides the summary the answers replace. Numbers come
from the scripts; you (the LLM) write what the sibling flows ask for, plus **one answer sentence per question**.

At the very start of every Bash command, set `SKILL_DIR` as in SKILL.md ("Discover SKILL_DIR").

## Step 0 — Inputs

**Personal data and keys first** · If the user's message contains personal data, an API key or a password,
stop here (0 MCP calls) and ask them to resend without it.

1. QUESTIONS = `q1 q3`, plus `q2` when the seed has no brand name in it. Every run answers all of them.
   - Only drop-off · conversion, or only A→B / a two-keyword comparison asked → answer in the
     conversation as SKILL.md says and stop. 0 MCP calls.
2. PERIOD = what the request says (`3m` · `6m` · `9m` · `12m`), **`6m` when it says nothing. Do not ask.**
3. Confirm the remaining inputs in **one** question at most (market · language · anything the comparison
   flow's Step 0 needs). **Do not ask which comparison to run** — it is always `time`.
4. State the cost line from SKILL.md and **wait for the user's go**. No go → stop with 0 MCP calls. Do not
   repeat the sibling flows' own cost lines — the one line in SKILL.md is the cost of this run. If a later
   step would cost more than what was stated, say so and ask again before calling.
5. **From the first call on, record every MCP call that was not a cache hit**, right after it:
   `python3 "$SKILL_DIR/scripts/pagekit.py" cost --dir "{WORKDIR}" --tool <tool> --cost <cost_detail.total_cost>`.
   Step 7 reports the total from this record. The sibling flow's own call log is kept as its guide says.

## Step 1 — Run the comparison flow in full (the only step with MCP calls)

Set `P="$SKILL_DIR/borrowed/context-comparison"`. Read `$P/GUIDE.md` and `$P/references/workflow.md`,
then follow that procedure with MODE `time` **from its Step 0 up to and including its render + check
step. Stop before its publish step** — that comes in Step 6 below.

- Wherever those files say `SKILL_DIR`, use `$P`.
- Skip nothing in them: the render needs the SERP step, the summary and the marketing to-dos. The
  summary is hidden on the final page; the to-dos are shown, so write them with care.
- Inputs already settled in Step 0 are not asked again.
- The result is `{WORKDIR}/report.html`, `{WORKDIR}/plan.json`, `{WORKDIR}/lm_nodes.json`,
  `{WORKDIR}/lm_path_a.json` (seed, PERIOD ago) and `{WORKDIR}/lm_path_b.json` (seed, now).

## Step 2 — Journey data (pathfinder flow, no MCP call)

Set `J="$SKILL_DIR/borrowed/pathfinder-report"`. Read `$J/references/path-opportunity.md` and do its
**Step 2, Step 3 and Step 4 only**, with `SKILL_DIR` = `$J`. The data is already here:

- `--paths` = `{WORKDIR}/lm_path_b.json` · `--nodes` = `{WORKDIR}/lm_nodes.json` · `--seed` = the seed
- Its Step 3 (main routes and branch points) is yours to write, by its rules, **with one exception**: do
  not write that people drop off, leave or convert. The path data is a graph of related searches with no
  volume of movement, so write where routes **split** and where they **meet**, and what kind of search
  follows. Its `flowType` field still takes its own values (`conversion` · `comparison` · `risk`) — pick by
  what kind of search the route ends in; the page shows them under this skill's own labels. Do not type a number into this text. The `action` / `actions` fields are required by its format
  but are **not shown** on this page — one short sentence each.
- **Skip its Step 0 · 1 (data), Step 5 (insights) and Step 6 (render).** This skill draws the journey
  section itself, in the page's own design, from the two result files:
  `{WORKDIR}/lm_paths.json` and `{WORKDIR}/lm_path_result.json`.

## Step 3 — Numbers for `q1` (no MCP call)

```bash
python3 "$SKILL_DIR/borrowed/search-context/scripts/sc.py" plan --paths "{WORKDIR}/lm_path_b.json" --nodes "{WORKDIR}/lm_nodes.json" \
  --seed "<SEED>" --gl <MARKET> --lang <REPORT_LANGUAGE> --date <YYYY-MM-DD> --show <PATHS> --out "{WORKDIR}/plan_q1.json"
```

It also prints a list of keywords to fetch SERPs for. **Ignore that list** — this step makes no MCP call.

## Step 4 — Numbers for `q2`

Only when the seed has no brand name in it. No MCP call.

Build the brand list **from the path data**, not from memory:

```bash
python3 "$SKILL_DIR/scripts/flow.py" keywords --paths "{WORKDIR}/lm_path_b.json" --seed "<SEED>"
```

Read the whole list and write `{WORKDIR}/brands.json` with **every brand that appears in it** (and the
user's own brand, even if it does not appear):

```json
{"스탠리": ["스탠리", "stanley"], "스타벅스": ["스타벅스", "스벅"]}
```

- Key = the brand name shown on the page. Value = the spellings to match (lowercase is enough).
- A retailer or marketplace (쿠팡 · 다이소 · Amazon) is a brand only if it sells the category under its own name.
- A brand left out of this file is silently missing from the page — go through the list to the end.

```bash
python3 "$SKILL_DIR/scripts/flow.py" brands --paths "{WORKDIR}/lm_path_b.json" --seed "<SEED>" --gl <MARKET> \
  --brands "{WORKDIR}/brands.json" [--own "<the user's brand key>"] --out "{WORKDIR}/q2.json"
```

## Step 5 — Answers

```bash
python3 "$SKILL_DIR/scripts/flow.py" digest --dir "{WORKDIR}" --out "{WORKDIR}/digest.md"
```

Write `{WORKDIR}/answers.json` — **one sentence per asked question**, in the REPORT LANGUAGE:

```json
{"q1": "…", "q3": "…", "q2": "…"}
```

Rules for every sentence:

- **Do not type numbers.** Every number in the digest has a reference next to it, like `18,733 {n12}`. Write
  the reference with its braces (`{n12}`) and `inject` puts the number in — with its sign, and with a unit only where the digest shows one next to it
  (a bare count such as a number of paths gets no unit; write the counter word yourself after the reference). A reference
  works only in the question whose section it sits in. A number that is not in the digest — a count you
  made, a ratio or a multiple you worked out — is not written at all. Only periods ("6 months", "4 years")
  may be typed. Wrap search terms and brand names in 「」.
- A count is a **number of paths**, never people, sessions or a share of all searches.
- **Do not rank by path count alone.** Many paths can share one beginning and differ only at the end, so a
  keyword with a large path count can be a small search. Name a keyword as the main one only when its
  monthly search volume supports it; otherwise give both, by reference.
- Do not lean on a keyword whose monthly search volume is tiny (under about 100) as the evidence.
- `q3` · both sides are samples taken at two points in time, and they only partly overlap. Say which
  branches appear only now and which appeared only before — "in the paths received, … is now …". Do not
  compare path counts between the two, and do not say people's behaviour changed.
- `q2` · order by number of routes. Name the top brands **with their route counts (by reference)** and the
  main point where the routes reach the brand — `inject` draws the brand table (routes · paths · entry points per brand) under the answers,
  so the sentence names the top brands and the table carries the rest. A route count is not a number of people or a share.
- No advice, no strategy. This skill answers what the flow is, not what to do about it.

## Step 6 — Put the answers onto the page, then publish

```bash
python3 "$SKILL_DIR/scripts/flow.py" inject --page "{WORKDIR}/report.html" --dir "{WORKDIR}" \
  --answers "{WORKDIR}/answers.json" --questions <QUESTIONS> --lang <REPORT_LANGUAGE> \
  --journey "{WORKDIR}/lm_paths.json" --journey-meta "{WORKDIR}/lm_path_result.json"
python3 "$P/scripts/check_report.py" "{WORKDIR}/report.html"
```

- A `⚠` line names the sentence and what is wrong — a typed number, an unknown reference, or a reference
  from another question (exit 1, the page is not changed) → fix the sentence from the digest and run `inject`
  again (it replaces what it added before).
- `inject` adds the answer box under the cover, draws the journey section (flow diagram · main routes ·
  branch points) before the maps from the pathfinder data, draws the brand table when `q2` is answered, and **hides the comparison page's summary** — the answers are the conclusion of this page. The marketing
  to-do section stays as the sibling flow wrote it. The sibling flow needs both written to render; write
  them as its procedure says.
- `check_report.py` is the sibling flow's own check. If there is even one ✗, do not hand the page over.
- Then do the sibling procedure's **publish step** exactly as written there (capabilities included).

## Step 7 — Tell the user (REPORT LANGUAGE)

- The answer sentences, one line per question.
- What the page offers below the answers (two maps, main routes and branch points, the table of routes that lead to each brand, marketing to-dos, in-page analysis, cost per SERP). Do not mention the
  hidden summary.
- The cost of this run: run `python3 "$SKILL_DIR/scripts/pagekit.py" cost --dir "{WORKDIR}"` and report its
  line as printed. **Do not add the costs up yourself.** (After each MCP call that was not a cache hit, record
  it: `python3 "$SKILL_DIR/scripts/pagekit.py" cost --dir "{WORKDIR}" --tool <tool> --cost <cost_detail.total_cost>`.)
- If drop-off or conversion was asked: one sentence that search paths cannot show it.
- If A→B was asked: one sentence that search paths carry no count of people, so it cannot be measured.
- If a two-keyword comparison was asked: one sentence pointing to lm-context-comparison.
