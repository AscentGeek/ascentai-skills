# Follow-up tracking — scheduled-run prompt template

Used in follow-up tracking, «Register the schedule»: this is the prompt the scheduled task runs. Copy what sits between
`<!-- template start -->` and `<!-- template end -->` and fill every `{{…}}` slot.

Why it is this long: a ChatGPT web schedule runs in the cloud and cannot use a skill installed only on a Mac (lm-search-volume-tracker
test 2026-12-24: a short prompt failed; a prompt carrying the whole procedure passed the re-test on 2026-12-27). So **write the prompt
so that following it alone gives the same result, with or without the skill.** Use the same prompt for Claude schedules too — no
schedule environment is guaranteed to have the skill (`platform-schedules.md`). On every platform, set the ListeningMind and Drive
connector approvals to "Always allow".

How to fill it (read from the campaign.json that `follow_up.py init` saved)
- `{{name}}` campaign.json `name` · `{{market}}` Korea/Japan/US · `{{gl}}` kr/jp/us
- `{{folder URL}}` `{{folder ID}}` the storage folder (Drive `ListeningMind 캠페인추적/<name>/`) — read it from the `parentId` of a file uploaded at registration
- `{{base month}}` `base_month` · `{{base basis}}` given · dated by the brand+event keyword's first appearance (estimate) · user confirmed
- `{{keywords}}` the entries of `keywords` as "keyword (role)", comma-separated (roles stay English codes: brand · combo · product · brand_category · category · competitor). Up to 4; with more, the first 3 + "and n more" — the campaign file is the list of record and the run reads it. If the filled prompt is over the cap, shorten this list and the name first
- `{{probe keyword}}` `probe_keyword` · `{{issue seed}}` `issue_seed`
- `{{last ref month}}` `last_ref_month` · `{{months filled}}` `post_months_filled` · `{{last conclusion}}` the probe keyword's lift and post_yoy (e.g. "lift +175.1%, vs last year +180.7%")
- For a local-folder (B) schedule, replace the «Storage» line with that folder path and drop the create_file brackets. Keep the file
  rules. A local schedule on any platform runs only if the computer is awake and the app is running at that time — say so when registering.

Length: **3,600 characters at most** once filled (spaces included; the Korean template's cap is 2,400). The real prompt-length limit of
schedules was not confirmed `[assumption]` — if registration truncates or rejects it, shorten «Result summary» first; never shorten the
file rules, the ref-month check, the calculation rules or the stop rule. `tests/selftest_schedule.py` checks slots, rules and length.

<!-- template start -->
[{{name}}] ListeningMind campaign follow-up — run from this prompt alone (no skill needed).

Goal: redo the campaign's before/after search volume table, {{market}} (gl={{gl}}, never change it), each new month; stop at 3 post months.
Storage (this one place only): Drive folder {{folder URL}} (ID {{folder ID}}).
Campaign: base month B={{base month}} ({{base basis}}). Keywords (role): {{keywords}}. Probe keyword {{probe keyword}}.
At registration: ref month {{last ref month}}, post window {{months filled}}/3, {{last conclusion}}.
Approved cost: one ref-month check ≈ 2 credits; a new month adds a full call and an issue page ≈ 4. Before going over this, stop and ask a person.

File rules
- Write new files only (create_file, parentId={{folder ID}}, disableConversionToGoogleType true). Never edit, delete, rename or trash an existing file.
- State: campaign.json (first), then campaign_YYYY-MM.json. The one with the latest ref month is current. If a name exists: _r2.
- before_after/changes/issues_YYYY-MM.csv. A new run_log_YYYYMMDD-HHMM.csv per run (same minute: _2), columns run_at,name,step,result,prev_ref_month,ref_month,post_months,calls,credits,note

Steps
1. Read the latest campaign file and all run_logs. If status is complete, make no call; write only an already_complete run_log, ask to turn the schedule off.
2. Ref-month check: keyword_info(gl={{gl}}, data_type=ads_info) on the probe keyword only. Its last month with a total is R.
3. If R equals last_ref_month, write only a no_new_month run_log line and stop (no full query, no notice).
4. If new, query all campaign-file keywords in one call. Match with spaces removed. A keyword not returned is unreturned, not 0. If the last month that every row has equals last_ref_month, write only run_log not_new_month.
5. Compute: pre = B-3…B-1, post = B…min(B+2, R). lift = post average ÷ pre average − 1. Pre 3-month sum under 3,000, leave lift empty (low_base); pre sum 0 with post values → new_entry. post_yoy = post sum ÷ same months a year earlier − 1 (same gate). A month with no total (nv_code=1) is missing: never add it as 0, it empties that measure. An uncomputable status is na (unreturned too). With a category, excess = lift − category lift (%p).
6. Conclusion change: per keyword, previous → this lift (+175.1% → +124.7%). A change of 20%p or more, or a sign flip = "conclusion changed".
7. Issues (new months only): trend_finder(keyword={{issue seed}}, gl={{gl}}, sort=date, order=asc, limit=100, period_days = today − (first day of the month after last_ref_month) + 1), one page. Keep only issues with the brand as a whole word plus a context word (ad, launch …): "recorded in the same weeks". Never call one a cause.
8. New files: before_after_R.csv (columns keyword,role,base_month,ref_month,post_months,pre_avg,post_avg,lift,lift_status,post_yoy,yoy_status,excess_vs_category_pp,label), changes_R.csv, issues_R.csv, campaign_R.json (same keys, values updated), run_log.
9. At 3/3 set status=complete, give the final report, then "please turn this scheduled task off". Before 3/3 the reply's table header says "provisional (n/3 months)" (not inside a CSV).
10. On failure make no campaign file; log the failed step and the tool's reason in run_log. The next run starts again from the ref-month check.

Labels: returned and computed values [실제 데이터] / unreturned, missing, low_base [데이터 공백] / issues [추정].
Result summary (3–5 lines): ref month, post n/3 · probe keyword lift, post_yoy and change · issue count · credits, files.
<!-- template end -->

## Filled example — 별빛라면 (a virtual campaign; the folder ID is an example)

Name "별빛라면 Sep ad" · Korea (kr) · base month 2026-09 (given) · first answer at ref month 2026-09, post window 1/3, lift +200.6% →
`{{keywords}}` = "별빛라면 (brand), 별빛라면 광고 (combo), 별빛라면 라면 (brand_category), 라면 (category)".
`tests/selftest_schedule.py` fills the template with these values and checks missing slots, required rules and length.
