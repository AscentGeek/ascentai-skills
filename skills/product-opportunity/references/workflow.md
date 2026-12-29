# Product Opportunity · Execution procedure

One run is one flow. This skill only picks the flow; the flow's own guide does the rest.

At the very start of every Bash command, set `SKILL_DIR` as in SKILL.md ("Discover SKILL_DIR").

## Step 0 — Choose the flow

**Personal data and keys first** · If the user's message contains personal data, an API key or a password,
stop here (0 MCP calls) and ask them to resend without it.

Read the user's message against SKILL.md "Choosing the flow".

- It can be told → say in one line, in the user's language, which flow you are starting and why
  ("You have not decided on a product yet, so I will look for what to make."), and go on.
- It cannot be told → ask the one question in SKILL.md and stop until the user answers.

Then set the flow's folder:

```bash
P="$SKILL_DIR/borrowed/product-concept"        # Concept
P="$SKILL_DIR/borrowed/product-positioning"    # Positioning
```

State the cost line from SKILL.md ("Data call cost") and **wait for the user's go**. Do not call any MCP
tool in this step.

## Step 1 — Run the chosen flow in full

Read `$P/GUIDE.md` and the procedure file it names under `$P/references/`, then follow that procedure
**from its Step 0 to its last step**, with `SKILL_DIR` = `$P`. Do not skip, reorder or shorten its steps.

- The flow asks for its own inputs (category, seeds, product features, market, report language) and
  its own confirmations. What the user already said in this conversation is not asked again.
- Its cache, download and render commands are used as written, with `$P` in place of `SKILL_DIR`.
- `user_query` · `is_skills` · `skill_desc` go on every call, as SKILL.md says.
- **Cost record** · the flow's guide does not mention it. After every MCP call that was not a cache hit,
  run `python3 "$SKILL_DIR/scripts/pagekit.py" cost --dir "{WORKDIR}" --tool <tool> --cost <cost_detail.total_cost>`
  (here `SKILL_DIR` is this skill's folder, not `$P`), and report the total as SKILL.md says.
- **`ai_overview` is not cached** · `mcp_cache.py` does not take it. Call it directly, fetch the file, and
  record its cost. Every other tool goes through lookup → call → store.
- **Send keyword arrays from the params file as they are.** Never retype a keyword array; a single changed
  keyword changes what comes back.
- The result, where it is saved and how it is shown or published are the flow's own.

## Step 2 — Tell the user

The flow's last step already tells the user the result. Add **one line** after it, in the REPORT
LANGUAGE, naming the other flow:

- after Concept · once a product and its features are decided, this skill can also find what to lead
  with (positioning).
- after Positioning · for a category with no product yet, this skill can also find what to make
  (concepts).

Do not start the other flow unless the user asks.
