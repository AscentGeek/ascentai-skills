# Scheduled-run prompt template

Used in regular mode, "Register the schedule": this is the prompt the scheduled task runs. Copy what sits between
`<!-- template start -->` and `<!-- template end -->` and fill every `{{…}}` slot.

Why it is this long: a ChatGPT web schedule runs in the cloud and cannot use a skill installed only on a Mac (tested 2026-12-24).
A short prompt such as "search volume tracker regular mode, registration X" failed there, while a prompt that carried the whole
procedure succeeded without the skill (a prompt made from this template passed the ChatGPT re-test on 2026-12-27). So **write the
prompt so that following it alone gives the same result, with or without the skill.** Use the same prompt for Claude schedules too —
a Claude desktop schedule with no folder runs in the cloud with the account's uploaded skills, but no schedule environment is
guaranteed to have the skill (when it does, the skill's rules are the same). Where each platform runs is in `platform-schedules.md`.
On every platform, set the ListeningMind and Drive connector approvals to "Always allow".

How to fill it
- `{{name}}` registration name · `{{market}}` Korea/Japan/US · `{{gl}}` kr/jp/us · `{{engines}}` "Google and Naver" for kr, "Google (no engine split)" for jp·us
- `{{folder URL}}` `{{folder ID}}` the registration folder (Drive `ListeningMind 정기갱신/<name>/`) — read it from the `parentId` of a file uploaded at registration
- `{{first keywords}}` the first 5 registered keywords + "and n more" (never all of them — the folder's watchlist is the list of record) · `{{keyword count}}` · `{{first ref month}}` the first snapshot's reference month
- `{{full calls}}` = ⌈keyword count ÷ 1,000⌉ · `{{full credits}}` = 2 × full calls · `{{total credits}}` = 2 + full credits (one new-month run)
- `{{cadence}}` e.g. "weekly (4 checks a month)" · `{{monthly credits}}` = 2 × runs per month + full credits (a new month comes once a month) — copy the «견적» (estimate) lines printed by `diff_previous.py register`
- Market (gl), group kinds and thresholds are in the `settings_*.csv` made at registration. The gl in the prompt must equal the gl in settings (so a Japanese list never runs as kr)
- Template edition: **svt-table/v2 (skill 1.0.0)**. The snapshot columns equal `CORE_COLS` in `build_table.py` (= the first 20 columns of `table.csv`) — manual tables and scheduled tables share one layout, so either can be compared or verified against the other. `tests/selftest_schedule.py` checks the two lists are equal
- For a local-folder (B) schedule, replace the «Storage» line with that folder path and drop the create_file brackets. Keep the file rules. A local schedule on any platform runs only if the computer is awake and the app is running at that time — tell the user when registering.

Length: aim for **about 2,000–3,000 characters** once filled (spaces included, 3,600 at most for this English template; the Korean
template's cap is 2,400). The real prompt-length limit of ChatGPT and Claude schedules was not confirmed `[assumption]` —
if registration truncates or rejects it, shorten «Result summary» from its second line first; never shorten file rules, the reference-month check or the calculation rules.

<!-- template start -->
[{{name}}] ListeningMind search volume update — run from this prompt alone (no skill needed).

Goal: update {{engines}} monthly search volume of the registered keywords, {{market}} (gl={{gl}}, never change it), with ListeningMind keyword_info and compare with the last run.
Storage (this one place only): Drive folder {{folder URL}} (ID {{folder ID}}). Read and write every file here.
First registration: {{first keywords}} ({{keyword count}} keywords), first ref month {{first ref month}}. Every run uses the latest watchlist in this folder.
Approved cost: one reference-month check ≈ 2 credits; a new ref month adds {{full calls}} full call(s) (≈ {{full credits}}), total ≈ {{total credits}}. At {{cadence}} ≈ {{monthly credits}} credits a month. Before a paid retry or going over this range, stop and ask a person.

File rules
- Write new files only (create_file, parentId={{folder ID}}, contentMimeType text/csv, disableConversionToGoogleType true). Never edit, delete, rename or trash an existing file.
- watchlist_YYYYMMDD-HHMM.csv (keyword,group), settings_YYYYMMDD-HHMM.csv (key,value): use the latest name.
- snapshot_YYYY-MM.csv, changes_YYYY-MM.csv. Same-month rerun: _r2, _r3… (compare as numbers, use the latest).
- Run log: a new run_log_YYYYMMDD-HHMM.csv per run (same minute: _2). Columns run_at,name,step,result,prev_ref_month,ref_month,calls,credits,note
- Several files with one name: use the latest modifiedTime.

Steps
1. Read the latest watchlist and settings, the latest snapshot, and every run_log.
2. Ref-month check: keyword_info(gl={{gl}}, data_type=ads_info) on the first watchlist keyword; its last month is the ref month.
3. If it equals the latest snapshot's ref month, write only a "새 달 없음" (no new month) line in a new run_log file and stop.
4. If new, query the whole watchlist (≤1,000 per call). Match requested keywords with spaces removed. A keyword not returned is unreturned, not 0. If the last month that every row has equals the latest snapshot, write only run_log "새 달 아님".
5. Compute: vol_12m=12 months ending at the ref month (gg and nv separately too), avg_12m=÷12, sum_3m·avg_3m=3 months ending at the ref month. yoy_3m=latest 3 months excluding the last month (ref month) ÷ same 3 months a year earlier − 1; if that prior-year sum is under 3,000, leave the change empty (base too small). A month with nv_code=1 is missing — never add it as 0; in a window it empties that sum, average and ratio (no partial sums).
6. snapshot columns (in this order): keyword,group,requested_as,match_status,canonical,gl,ref_month,queried_at,vol_12m,vol_12m_gg,vol_12m_nv,avg_12m,sum_3m,avg_3m,yoy_3m,status,peak_month_12m,missing_reason,label,table_schema(=svt-table/v2).
changes columns: keyword,group,prev_vol_12m,vol_12m,delta_pct_vol_12m,direction,prev_yoy_3m,yoy_3m,delta_yoy_3m,surge,unreturned_streak,label. direction: 늘어남/줄어듦 when the 12-month change ≥ settings th_vol_12m (default ±10%) or the yoy_3m change ≥ th_yoy_3m (default ±20%p), else 변화 작음. Others: 새로 등록, 새로 생김, 사라짐, 미반환 지속 (unreturned twice or more in a row), 비교 불가. surge: 새 급등 when yoy_3m first crosses +50%. Then one run_log line.
7. On failure make no snapshot; log the failed step and the tool's own reason in run_log.

Labels: response values, sums, ratios [실제 데이터] / unreturned, missing, base too small [데이터 공백].
Result summary (3–5 lines): ref month · number up/down · 3 keywords with the biggest change · unreturned streaks · credits used and files uploaded.
<!-- template end -->

## Filled example — spring greens (the folder ID is an example)

Name "spring greens volume" · Korea (kr) · 9 keywords · first ref month 2026-11 · folder `https://drive.google.com/drive/folders/1AbCdEfGhIjKlMnOpQrStUvWxYz012345` →
`{{first keywords}}` = "냉이, 달래, 봄동, 참두릅, 취나물 and 4 more", 1 full call · 2 credits, total ≈ 4 credits, weekly (4 checks a month) ≈ 10 credits a month.
`tests/selftest_schedule.py` fills the template with these values and checks missing slots, required rules and length.
