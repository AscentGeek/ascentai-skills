# CEP Analysis · Execution procedure

One run makes one page. The search-cluster flow that ships inside this skill makes the page — in full,
by its own guide. The two report flows run only their aggregate and analysis steps. `scripts/cep.py`
then puts the summary on top, draws three sections and hides the section the summary replaces. Numbers
come from the scripts; you (the LLM) write what the sibling flows ask for, plus **one answer sentence
per question**.

At the very start of every Bash command, set `SKILL_DIR` as in SKILL.md ("Discover SKILL_DIR"), and

```bash
P="$SKILL_DIR/borrowed/search-cluster"; C="$SKILL_DIR/borrowed/clusterfinder-report"; Q="$SKILL_DIR/borrowed/queryfinder-report"
```

Every MCP call in this procedure uses `$P/scripts/mcp_cache.py` and `$P/scripts/fetch_download.py`,
as SKILL.md "MCP call protocol" says.

## Step 0 — Inputs

**Personal data and keys first** · If the user's message contains personal data, an API key or a password,
stop here (0 MCP calls) and ask them to resend without it.

1. One seed keyword. Several given → ask which one.
2. Confirm market and language in **one** question at most. Do not ask which analysis to run.
3. Only demographics, a brand comparison or "what should we do" asked → answer in the conversation as
   SKILL.md says and stop. 0 MCP calls.
4. State the cost line from SKILL.md and **wait for the user's go**. No go → stop with 0 MCP calls. Do not
   repeat the sibling flows' own cost lines — the one line in SKILL.md is the cost of this run. If a later
   step would cost more than what was stated, say so and ask again before calling.

## Step 1 — Run the search-cluster flow in full

Read `$P/GUIDE.md` and `$P/references/workflow.md`, then follow that procedure **from its Step 0 up to
and including its Step 6 (render + check). Stop before its Step 7 (publish)** — that comes in Step 6 below.

- Wherever those files say `SKILL_DIR`, use `$P`.
- Skip nothing in them: the render needs the SERP step, the summary and the marketing to-dos. The
  summary is hidden on the final page; the to-dos are shown, so write them with care.
- Inputs already settled in Step 0 are not asked again.
- The result is `{WORKDIR}/report.html`, `{WORKDIR}/plan.json`, `{WORKDIR}/lm_cluster.json` and
  `{WORKDIR}/lm_keyword_info_<N>.json`.

## Step 2 — Demand by situation (clusterfinder flow, no MCP call)

The cluster data and its search volumes are already here. Merge the volume files into the one file the
clusterfinder flow reads:

```bash
mkdir -p "{WORKDIR}/cf" "{WORKDIR}/qf"
python3 "$SKILL_DIR/scripts/cep.py" merge-info --dir "{WORKDIR}" --out "{WORKDIR}/cf/lm_keyword_info.json"
```

Read `$C/references/cluster-landscape.md` and do its **Step 2, Step 3 and Step 4 only**, with
`SKILL_DIR` = `$C`:

- `--cluster` = `{WORKDIR}/lm_cluster.json` · `--keyword-info` = `{WORKDIR}/cf/lm_keyword_info.json`
- Write its files into `{WORKDIR}/cf/` (`lm_cluster_result.json` · `lm_groups_raw.json` · `lm_groups.json`)
  — the query flow uses the same file names.
- Its Step 3 (cluster groups and flows) is yours to write, by its rules. On this page a group is a
  **situation**: name each `title` as the situation people are in ("choosing which one to buy"), not as a
  topic label. The `insight` field **is shown on the page** under the situation — one sentence saying what the searches in
  the group show, with no number typed into it. A group is a set of keywords linked by related searches; do
  not describe it as people moving from one situation to another.
- Its cluster letters (A, B …) differ from the letters on the map. Do not put a letter into any text;
  `cep.py` maps them to the map's letters.
- **Skip its Step 0 · 1 (data), Step 5 · 5.5 (insights · translation) and Step 6 (render).**

## Step 3 — Search purposes and criteria (queryfinder flow)

Read `$Q/references/query-opportunity.md`, with `SKILL_DIR` = `$Q`. Do its **Step 1a** for the one seed,
with the file at `{WORKDIR}/qf/lm_keyword_list_1.json`: cache lookup → on a miss call `intent_finder` with
that guide's parameters + `"response_format":"download_url"`, fetch the file with `$P/scripts/fetch_download.py`
(`--expect <download.item_count>`), then store. **Do not use the heredoc dump (`cat > … <<'DUMP_EOF'`) shown in
that guide** — in this skill a response is never typed into a file; the rule in SKILL.md ("Response file
rules") wins wherever a sibling guide differs.

**Replace its Step 1b** with the three commands below — most of the difference is that keywords whose
volume the cluster flow already fetched are not sent again:

```bash
python3 "$SKILL_DIR/scripts/cep.py" query-plan --dir "{WORKDIR}" --list "{WORKDIR}/qf/lm_keyword_list_1.json" \
  --gl <MARKET> --out "{WORKDIR}/qf/kw_params.json"
python3 "$P/scripts/mcp_cache.py" lookup keyword_info --params-file "{WORKDIR}/qf/kw_params.json" \
  --out "{WORKDIR}/qf/lm_keyword_info_new.json"
```

On a miss, call `keyword_info` with the contents of `qf/kw_params.json` exactly as they are +
`"response_format":"download_url"` + `user_query` + `"is_skills": true` + `skill_desc`, fetch with
`fetch_download.py … --expect <download.item_count> --out "{WORKDIR}/qf/lm_keyword_info_new.json"`, then
`mcp_cache.py store keyword_info --params-file "{WORKDIR}/qf/kw_params.json" --file "{WORKDIR}/qf/lm_keyword_info_new.json"`.
**Never retype or shorten the keyword array.** If `query-plan` says there is nothing to send, skip the call
and leave out `--new` below.

```bash
python3 "$SKILL_DIR/scripts/cep.py" query-merge --dir "{WORKDIR}" --list "{WORKDIR}/qf/lm_keyword_list_1.json" \
  --new "{WORKDIR}/qf/lm_keyword_info_new.json" --out "{WORKDIR}/qf/lm_query.json"
```

Then do its **Step 2, Step 3 and Step 4**, writing into `{WORKDIR}/qf/`
(`lm_query_result.json` · `lm_groups_raw.json` · `lm_groups.json`):

- Its Step 3 is yours to write, by its rules. Give **every `intentGroups` entry a `kbf` list** (2–4 rows):
  `factor` = a criterion people weigh or a worry they have, in a short phrase; `evidence_keywords` = the
  csv keywords that show it. This is the whole content of the criteria section.
- **Write `"brandGroups": []`.** Brand groups are not part of this page.
- Assign every keyword by what it says, not by a pattern: a brand whose name contains a common word
  belongs with the brands.
- **Skip its Step 1b, Step 5 · 5.5 and Step 6.**

## Step 4 — Answers

```bash
python3 "$SKILL_DIR/scripts/cep.py" digest --dir "{WORKDIR}" --out "{WORKDIR}/digest.md"
```

Write `{WORKDIR}/answers.json` — **one sentence per question**, in the REPORT LANGUAGE:

```json
{"q1": "…", "q2": "…", "q3": "…", "q4": "…"}
```

- **Do not type numbers.** Every number in the digest has a reference next to it, like `18,733 {n12}`. Write
  the reference with its braces (`{n12}`) and `inject` puts the number in, sign and unit included. A reference
  works only in the question whose section it sits in. A number that is not in the digest — a count you
  made, a ratio or a multiple you worked out — is not written at all. Only periods ("6 months", "4 years")
  may be typed. Wrap search terms and brand names in 「」.
- `q1` · `q2` use the cluster data only, `q3` · `q4` the related-query data only. Never compare a number
  from one with a number from the other — the two cover different keywords.
- `q1` names the situations. `q2` says which is largest and how the rest compare, with the
  volumes and shares by reference (no multiples of your own).
- `q4` names the criteria before buying and the worries after, with the keywords that show them in 「」.
  **If the digest says there are no criteria keywords, leave `q4` out of `answers.json`** — the page then
  carries three answers and no criteria section, and you tell the user this data could not show the criteria.
  If the digest says there is no evidence for criteria, say that this data cannot show them — do not make
  them up.
- A cluster can contain searches unrelated to the product (a same-named service, a homonym). If the
  largest situation rests on such keywords, say so instead of presenting it as demand.
- No advice, no strategy. This skill answers what the searches show, not what to do about it.

## Step 5 — Put it together

```bash
python3 "$SKILL_DIR/scripts/cep.py" inject --page "{WORKDIR}/report.html" --dir "{WORKDIR}" \
  --answers "{WORKDIR}/answers.json" --lang <REPORT_LANGUAGE>
python3 "$P/scripts/check_report.py" "{WORKDIR}/report.html"
python3 "$SKILL_DIR/scripts/cep.py" check --page "{WORKDIR}/report.html" --dir "{WORKDIR}"
```

- A `⚠` line names the sentence and what is wrong — a typed number, an unknown reference, or a reference
  from another question (exit 1, the page is not changed) → fix the sentence from the digest and run `inject`
  again (it replaces what it added before).
- `inject` adds the summary under the cover, draws "demand by situation", "demand by search purpose" and
  "criteria and worries when choosing" after the map and its in-page analysis, and **hides the
  search-cluster page's summary**. Its marketing to-dos stay and move after the three sections, under their
  own heading. The sibling flow needs both written to render; write them as its procedure says.
- `check_report.py` is the sibling flow's own check; `cep.py check` checks the sections this skill added
  (each present once, the answers filled, the footer). If either shows ✗ or ❌, do not hand the page over.

## Step 6 — Publish

Do the search-cluster procedure's **Step 7 (publish)** exactly as written there (capabilities included).

## Step 7 — Tell the user (REPORT LANGUAGE)

- The answer sentences, one line per question.
- What the page offers below the answers (situation map with in-page analysis, demand by situation,
  demand by search purpose, criteria and worries, marketing to-dos). Do not mention the hidden summary.
- The cost of this run: run `python3 "$SKILL_DIR/scripts/pagekit.py" cost --dir "{WORKDIR}"` and report its
  line as printed. **Do not add the costs up yourself.** (`$P/scripts/mcp_cache.py store` records each call's
  cost by itself, so nothing needs recording by hand. If the line says the cost could not be fixed, say exactly that.)
- If demographics or a brand comparison were asked: one sentence that this page does not cover it.
