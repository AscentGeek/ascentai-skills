# Metrics schema — columns and code values

Every file the scripts write uses English code names (CSV); the xlsx shows the same columns with names in the user's language
and ends with a «Column guide» sheet. Both come from one source, `scripts/columns.json`; the section below is generated from it
(`python3 scripts/columns.py md --lang en`) and `tests/selftest.py` fails if they differ or if any written column is missing.
Numbers: rates are 4-decimal fractions in files (0.3793) and `n/d (37.9%)` in replies. Translate code values in the reply with
the tables below.

<!-- GENERATED from scripts/columns.json by `python3 scripts/columns.py md` — do not edit by hand -->

Reading the brand columns: mention = the name is in the text; cite = a reference URL is on the brand's domain; body_link = a link inside the text is on that domain; title = the name is only in a reference card title (not a citation). A page used as a source without the name in the text gives citation 1 and mention 0, so citation can exceed mention.

### aio_keywords · Keyword table (one row per keyword)

| Column code (CSV) | Column name | Meaning | Example | How it is counted |
|---|---|---|---|---|
| `keyword` | Keyword | Registered keyword (first diagnosis: the returned keyword) | 로봇청소기 |  |
| `variants` | Space variants | Queries differing only by spaces, with their dates — counted as one row | 로봇 청소기 (2026-12-01) |  |
| `query` | Query of the screen | The original query the stored screen belongs to | 로봇청소기 |  |
| `volume` | Monthly volume | Monthly volume from ai_overview (fixed at registration). Blank in keyword list mode — this skill never gives volumes (lm-search-volume-tracker) | 33100 | Used only as the weight of weighted rates |
| `collected_at` | Stored at | When the Google screen was stored (UTC) — not now | 2026-12-04T10:53:07Z |  |
| `state` | State | State of the stored screen (see code table) | aio_present |  |
| `freshness` | Freshness | Monthly: stored time vs the previous valid observation (code table) | refreshed | Only refreshed keywords enter the change comparison |
| `kw_type` | Keyword type | brand = holds a registered brand's name or alias (held aliases included) · generic = does not · off_topic / other_company = unrelated or another company (left out of rates) · empty = no brand registered | generic | Brand keywords inflate their brand's mention, so the summary's lead rates count generic keywords only (*_generic) |
| `mention:{brand}` | Mention:{brand} | 1 = the brand name or a confirmed alias is in the AI Overview body (paragraphs, lists, bold, emphasis) · 0 = not · blank = no AI Overview | 1 | NFKC, spaces and case ignored, 2–3 letter Latin as whole words, held aliases not counted. Rate = keywords with 1 / keywords with an AI Overview |
| `emph:{brand}` | Emphasis:{brand} | 1 = the brand is inside a bold/emphasis phrase (a list heading…). Not a recommendation | 0 |  |
| `title:{brand}` | Ref title:{brand} | 1 = the brand is in a reference card title (third-party articles, place cards) — not a citation · blank = no references field | 1 |  |
| `cite:{brand}` | Citation:{brand} | 1 = a reference URL host is the brand's approved domain or a dot-separated subdomain · blank = no references field | 1 | Rate = keywords with 1 / AI Overviews with a references field. A page can be a source without the name in the text, so citation can exceed mention |
| `body_link:{brand}` | Body link:{brand} | 1 = a link inside the AI Overview text (not a reference card) is on the approved domain | 0 |  |
| `cite_any:{brand}` | Cited (any):{brand} | 1 = citation or body link — once per keyword | 1 |  |
| `top_domains` | Top cited domains | First three reference hosts (display form) | youtube.com \| blog.naver.com |  |
| `evidence_ids` | Evidence IDs | Rows of the evidence table behind this keyword | E001 E002 |  |
| `note` | Note | merged_space_variants · not_returned · no_references_field · not_refreshed | no_references_field |  |
| `dict_version` | Dictionary version | Version of the brand/domain dictionary used | 1 |  |
| `prev_collected_at` | Previous stored at | Monthly: stored time of the previous valid observation | 2026-11-21T15:31:48Z |  |
| `prev_run` | Previous run | Monthly: run ID of the previous observation (baseline = registration) | baseline |  |

### aio_evidence · Evidence table (one row per call)

| Column code (CSV) | Column name | Meaning | Example | How it is counted |
|---|---|---|---|---|
| `evidence_id` | Evidence ID | E001… in keyword then brand order | E001 |  |
| `keyword` | Keyword | The keyword judged | 로봇청소기 |  |
| `collected_at` | Stored at | Stored time of that screen | 2026-12-04T10:53:07Z |  |
| `brand` | Brand | The brand | LG전자 |  |
| `party` | Party | Owned, competitor… (code table) | owned |  |
| `kind` | Kind | mention · citation · body_link | mention |  |
| `matched_alias` | Matched name | Name or alias that matched (mentions) | LG |  |
| `context` | Context | 80 characters each side (citations: the linking sentence) | …LG 코드제로 오브제… |  |
| `link_type` | Link type | How the sentence ties to a source (code table) | reference |  |
| `source_title` | Source title | Title of the linked source | LG전자 공식 |  |
| `url` | URL | Original source URL | https://www.lge.co.kr/… |  |
| `host` | Host | URL host (display form) | lge.co.kr |  |

### aio_owned_urls · Owned URL table

| Column code (CSV) | Column name | Meaning | Example | How it is counted |
|---|---|---|---|---|
| `url` | Owned URL | Owned page cited or linked | https://www.lge.co.kr/… |  |
| `host` | Host | Its host | lge.co.kr |  |
| `n_keywords` | Keywords | Keywords where this URL appears | 3 |  |
| `keywords` | Keyword list | Those keywords | lg 로봇청소기 \| 코드제로 |  |
| `status` | Status | observed (first) · kept · gained · lost (monthly) | kept |  |

### aio_domains · Cited domain ranking

| Column code (CSV) | Column name | Meaning | Example | How it is counted |
|---|---|---|---|---|
| `rank` | Rank | Rank by keywords citing (real domains only) · empty = a source left out of the ranking (shopping card · maps card · unknown, listed below) | 1 |  |
| `domain` | Domain | Display domain (www./m. merged) · rows without a rank: the card type | blog.naver.com |  |
| `raw_hosts` | Raw hosts | Hosts before merging | m.blog.naver.com \| blog.naver.com |  |
| `n_keywords` | Keywords citing | Keywords whose references cite it (once per keyword) | 19 | Only keywords with an AI Overview |
| `n_keywords_generic` | Generic keywords citing | Generic keywords (kw_type generic) whose references cite it | 7 | Empty when no brand is registered |
| `party` | Party | Owned/competitor/third party/unclassified/card (code table) | third_party |  |

### aio_changes · Change table (monthly)

| Column code (CSV) | Column name | Meaning | Example | How it is counted |
|---|---|---|---|---|
| `keyword` | Keyword | Keyword with a change | 로봇청소기 |  |
| `change` | Change | What changed (code table) | mention_gained | Refreshed pairs only; mention/citation changes only when both sides have an AI Overview |
| `brand` | Brand | Brand of a mention/citation change | 로보락 |  |
| `confidence` | Confidence | observed once · confirmed on the next refresh too | observed |  |
| `prev_value` | Previous value | 1/0 before | 0 |  |
| `cur_value` | This value | 1/0 now | 1 |  |
| `prev_collected_at` | Previous stored at | Previous screen time | 2026-11-21T15:31:48Z |  |
| `cur_collected_at` | This stored at | This screen time | 2026-12-22T15:31:48Z |  |
| `prev_run` | Previous run | Run ID of the previous observation | baseline |  |
| `freshness` | Freshness | Freshness of this row | refreshed |  |
| `evidence_ids` | Evidence IDs | Evidence rows of this screen | E003 |  |
| `note` | Note | reverted · held_since_<run> · vs_previous_observation · dict_recomputed | dict_recomputed |  |

### aio_fulltext · AI Overview full text

| Column code (CSV) | Column name | Meaning | Example | How it is counted |
|---|---|---|---|---|
| `keyword` | Keyword | Keyword | 로봇청소기 |  |
| `query` | Query | Original query of the screen | 로봇청소기 |  |
| `collected_at` | Stored at | Stored time | 2026-12-04T10:53:07Z |  |
| `state` | State | State (code table) | aio_present |  |
| `body` | Whole AI Overview text | Whole text in page order, never cut. ## heading · - list item · [n] = reference number the sentence cites | 로봇청소기는 … [1,3] |  |
| `n_references` | References | Number of references (blank without the field) | 8 |  |
| `references` | Reference list | Numbered [n] title — URL (source) | [1] … — https://… |  |
| `source_tool` | Source tool | ai_overview (first) or serp (monthly) | serp |  |

### aio_references · References (one row per reference)

| Column code (CSV) | Column name | Meaning | Example | How it is counted |
|---|---|---|---|---|
| `keyword` | Keyword | Keyword | 로봇청소기 |  |
| `collected_at` | Stored at | Stored time | 2026-12-04T10:53:07Z |  |
| `ref_no` | Ref no. | Same n as [n] in the body | 1 |  |
| `title` | Title | Reference card title | … |  |
| `source` | Source label | Source label given by Google | YouTube |  |
| `url` | URL | Reference URL (blank: place card…) | https://… |  |
| `host` | Host | Display host or card type | youtube.com |  |
| `party` | Party | Code table | third_party |  |
| `snippet` | Snippet | Reference card snippet | … |  |

### aio_trend · Trend (one row per run)

| Column code (CSV) | Column name | Meaning | Example | How it is counted |
|---|---|---|---|---|
| `run_id` | Run ID | baseline or YYYY-MM |  |  |
| `run_at` | Run at | When it ran |  |  |
| `status` | Run status | Code table (run status) |  |  |
| `refreshed` | Refreshed | Keywords with a new stored screen |  |  |
| `registered` | Registered | Watched keywords |  |  |
| `comparable` | Comparable | Pairs compared (valid on both sides) |  |  |
| `collected_min` | Stored from | First stored date |  |  |
| `collected_max` | Stored to | Last stored date |  |  |
| `owner_mention_n` | Owner mentions | Keywords mentioning the owner (numerator) |  |  |
| `owner_mention_d` | AI Overviews | Keywords with an AI Overview (denominator) |  |  |
| `owner_mention_rate` | Owner mention rate | n / d |  |  |
| `owner_mention_valid_rate` | Mention rate of valid screens | Mentions / valid screens (no AI Overview = not shown) |  |  |
| `owner_cite_n` | Owner citations | Keywords citing the owner domain |  |  |
| `owner_cite_d` | AI Overviews with references | Citation denominator |  |  |
| `owner_cite_rate` | Owner citation rate | n / d |  |  |
| `owner_mention_vw` | Volume-weighted mention | Σ(volume×mention)/Σvolume — a demand reference, not reach |  |  |
| `aio_shown_n` | AI Overview shown | Valid screens with an AI Overview |  |  |
| `aio_shown_d` | Valid screens | aio_present + snapshot_no_aio |  |  |
| `aio_shown_rate` | AI Overview rate | n / d (monthly only) |  |  |
| `aio_list_n` | AI Overviews in the list | Registered (listed) keywords with an AI Overview (numerator) | 7 |  |
| `aio_list_d` | Listed keywords | All registered (listed) keywords, no stored screen and errors included (denominator) | 10 |  |
| `aio_list_rate` | AI Overview rate of the list | n / d — keyword list mode and monthly (not on a seed first diagnosis: ai_overview returns only keywords with an AI Overview) | 0.7 | Unlike aio_shown_rate (of valid screens), no stored screen and errors stay in the denominator |
| `mention_share` | Registered-brand mention share | Brand mentions / sum over registered brands — not market share |  |  |
| `sample` | Sample | ok or insufficient_sample (<10 pairs or <50% of registered) |  |  |
| `dict_version` | Dictionary version | Dictionary version |  |  |

### run_log · Run log (one row per run)

| Column code (CSV) | Column name | Meaning | Example | How it is counted |
|---|---|---|---|---|
| `run_id` | Run ID | baseline or YYYY-MM |  |  |
| `run_at` | Run at | When it ran |  |  |
| `status` | Run status | Code table (run status) |  |  |
| `registered` | Registered | Watched keywords |  |  |
| `new_baseline` | New baseline | Keywords seen for the first time |  |  |
| `refreshed` | Refreshed | Keywords with a new stored screen |  |  |
| `same` | Same | Not compared: same stored time |  |  |
| `regressed` | Regressed | Earlier stored time (not compared) |  |  |
| `no_snapshot` | No stored screen | Keywords without a stored screen |  |  |
| `error` | Errors | Failed calls |  |  |
| `comparable` | Comparable | Pairs compared (valid on both sides) |  |  |
| `calls` | Calls | serp calls in this run (retries included) |  |  |
| `credits` | Credits | Sum of cost_detail |  |  |
| `retry_calls` | Retries | Calls repeated for the same keyword |  |  |
| `remaining` | Remaining | Left for the next run when partial |  |  |
| `dict_version` | Dictionary version | Dictionary version |  |  |
| `note` | Note | Reason |  |  |

### dict_history · Dictionary history

| Column code (CSV) | Column name | Meaning | Example | How it is counted |
|---|---|---|---|---|
| `version` | Version | Version after the change | 2 |  |
| `date` | Date | Date of the change | 2027-06-01 |  |
| `change` | Change | created · owned_domain_added:<domain> · alias_confirmed:<brand>:<alias> … | owned_domain_added:example.com |  |
| `reason` | Reason | Why | 사용자 확인 |  |

### state

| Code | Shown as | Meaning |
|---|---|---|
| `aio_present` | AI Overview | The stored screen shows an AI Overview |
| `snapshot_no_aio` | No AI Overview | Stored screen without an AI Overview — the only state that counts as disappeared |
| `no_snapshot` | No stored screen | No stored screen (out of denominators, not disappeared) |
| `error` | Error | Call failed (out of denominators, retried once) |
| `not_returned` | Not returned | Not returned by ai_overview on the first diagnosis |

### freshness

| Code | Shown as | Meaning |
|---|---|---|
| `new_baseline` | First seen | First observation (no comparison) |
| `refreshed` | Refreshed | Newer stored screen — compared |
| `same` | Same screen | Same screen — not compared |
| `regressed` | Earlier | Earlier stored time — not compared |
| `no_snapshot` | No stored screen | No stored screen this time |
| `error` | Error | Call failed this time |

### party

| Code | Shown as | Meaning |
|---|---|---|
| `owned` | Owned | Owner's approved domain |
| `competitor` | Competitor | A competitor's approved domain |
| `third_party` | Third party | Other sites (when competitor domains are approved) |
| `unclassified` | Unclassified | Not classified: no competitor domain approved |
| `google_shopping_card` | Google Shopping card | Google Shopping card |
| `google_maps_card` | Google Maps card | Google Maps place card |
| `unknown` | Unknown | Host unknown (no URL, Google redirect) |

### kind

| Code | Shown as | Meaning |
|---|---|---|
| `mention` | Mention | Name in the text |
| `citation` | Citation | A reference URL on an approved domain |
| `body_link` | Body link | A link inside the text on an approved domain |

### link_type

| Code | Shown as | Meaning |
|---|---|---|
| `reference` | Reference | The sentence points at a reference card |
| `snippet_link` | Link in sentence | A link inside the sentence |
| `same_screen` | Same screen | Not tied by the response — a source on the same screen |

### change

| Code | Shown as | Meaning |
|---|---|---|
| `aio_appeared` | AIO appeared | AI Overview appeared |
| `aio_disappeared` | AIO disappeared | AI Overview disappeared |
| `mention_gained` | Mention gained | Mention gained |
| `mention_lost` | Mention lost | Mention lost |
| `citation_gained` | Citation gained | Citation gained |
| `citation_lost` | Citation lost | Citation lost |
| `not_refreshed` | Not refreshed | Not compared: no new screen (never counted as absence) |
| `dict_changed` | Dictionary changed | Comparison stopped: dictionary changed |

### confidence

| Code | Shown as | Meaning |
|---|---|---|
| `observed` | Observed | Seen once |
| `confirmed` | Confirmed | Held on the next refresh |

### status (run_log · aio_trend)

| Code | Shown as | Meaning |
|---|---|---|
| `ok` | Done | Completed |
| `no_new_snapshot` | No new screen | No new stored screen — no snapshot |
| `partial` | Partial | Stopped — resume with the same run ID |
| `failed` | Failed | Every call failed |

### kw_type

| Code | Shown as | Meaning |
|---|---|---|
| `generic` | Generic | Generic keyword (no registered brand name) |
| `brand` | Brand | Brand keyword (holds a registered brand name or alias) |
| `off_topic` | Off-topic (left out) | Unrelated to the question (dictionary off_topic — toys, recipes, restaurant names …) · left out of every rate and ranking |
| `other_company` | Other company (left out) | A same-name other company or group affiliate (holds a dictionary not_brands phrase) · left out of every rate and ranking |

<!-- END GENERATED -->
