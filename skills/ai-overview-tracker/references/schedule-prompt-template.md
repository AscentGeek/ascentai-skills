# Monthly check — scheduled-run prompt template

Used in «Monthly registration»: this is the prompt the scheduled task runs. Copy what sits between `<!-- template start -->` and
`<!-- template end -->` and fill every `{{…}}` slot — `scripts/schedule_prompt.py` fills them from `aio_watch.json` and the storage folder.

Why it is this long: a ChatGPT web schedule runs in the cloud and cannot use a skill installed only on a Mac (lm-search-volume-tracker
test 2026-12-24: a short prompt failed; a prompt carrying the whole procedure passed the re-test on 2026-12-27). So **write the prompt
so that following it alone gives the same result, with or without the skill.** Use the same prompt for Claude schedules too — no
schedule environment is guaranteed to have the skill (`platform-schedules.md`). On every platform, set the ListeningMind and Drive
connector approvals to "Always allow".

How to fill it (from `aio_watch.json` and the storage folder)
- `{{name}}` registration name · `{{market}}` Korea/Japan/US · `{{gl}}` kr/jp/us · `{{keyword count}}` rows of watchlist.csv · `{{estimate}}` count × 0.1
- `{{folder URL}}` `{{folder ID}}` the Drive folder `ListeningMind AI개요점검/<name>/` (the `parentId` of a file uploaded at registration)
- `{{owner}}` the owner brand · `{{owner domains}}` the approved owner domains, comma-separated. Aliases, competitors and the dictionary
  version are read from the aio_dict file in storage
- For a local-folder (B) schedule, replace the storage line with that folder path and drop the create_file brackets. Keep the file rules.

Length: **3,600 characters at most** once filled (the Korean template's cap is 2,400). The real prompt-length limit of schedules was not
confirmed `[assumption]` — if registration truncates it, shorten «Result summary» first; never shorten the file rules, the state rule,
the comparison rules or the stop rule. `tests/selftest_schedule.py` checks slots, rules and length.

<!-- template start -->
[Google AI Overview monthly check · {{name}}] Run from this prompt alone (no skill needed).
Scope: Google AI Overviews · {{market}} (gl={{gl}}, never change it) · stored mobile screens. Storage (this one place only): {{folder URL}} (ID {{folder ID}}).
Approved cost: {{keyword count}} keywords × 0.1 ≈ {{estimate}} credits (retries apart). Before going over this, stop and ask a person.
File rules: Write new files only (create_file, parentId={{folder ID}}, disableConversionToGoogleType true). Never edit, delete, rename or trash a file. If a name exists: _r2.
1. Read aio_watch.json, watchlist.csv, aio_dict (highest _vN), every aio_snapshot_*.json and run_log_*.csv, and partial_<run ID>*.jsonl. Run ID = this month, YYYY-MM. If a run_log already has this ID as ok or no_new_snapshot, make no call and stop.
2. Skip keywords that already have a line in partial. For each other keyword call ListeningMind serp(keyword, gl={{gl}}, features=["ai_overview"]), one at a time, in order. After each call append one line (keyword, collected_at, state, data) to partial; every 10 calls upload it as a new file partial_<run ID>_cNNN.jsonl. On Too Many Requests wait a little and retry the same call once.
3. State: a failed call is error; no collected_at (missing or null) is no_snapshot; an ai_overview block in data is aio_present; empty data is snapshot_no_aio.
4. Freshness: per keyword compare collected_at with its previous valid observation (aio_present or snapshot_no_aio) — later is refreshed, equal is same, earlier is regressed. Compare refreshed keywords only. no_snapshot and error never mean "disappeared".
5. Rules: mention = the owner's name or an active alias in aio_dict (held ones excluded) is in the AI Overview body (snippet, list, bold, emphasis), NFKC, spaces and case ignored. citation = a references url host is {{owner domains}} or a dot-separated subdomain (a title match is not a citation). No references key → citation unknown.
6. Changes: aio_appeared / aio_disappeared need valid screens on both sides; mention and citation gained / lost need aio_present on both sides. A first change is observed; if the next refreshed observation keeps it, confirmed. Under 10 comparable pairs or under 50% of the registered: no rate comparison (insufficient sample).
7. Save: aio_snapshot_<run ID>.json (every observation), aio_changes_<run ID>.csv (keyword,change,brand,confidence,prev_collected_at,cur_collected_at), aio_trend_<run ID>.csv (previous rows + 1), run_log_YYYYMMDD-HHMM.csv (run_id,run_at,status,registered,new_baseline,refreshed,same,regressed,no_snapshot,error,comparable,credits,dict_version).
8. If nothing is refreshed, write no snapshot, only a run_log with status=no_new_snapshot. If every call failed, status=failed and tell the user now. If stopped half way, status=partial with the number left. A partial result never changes the baseline or a snapshot.
Result summary (3–5 lines, nothing before it): first line "Google AI Overviews · {{market}} · stored mobile screens · stored <range> · run <today> · one stored screen per keyword. May differ from what is shown now, AI Mode, the ChatGPT/Gemini apps and Naver AI Briefing." Then {{owner}} mentioned n/AI Overviews and cited n/d, compared n · changed n (nothing refreshed: "Run complete · refreshed 0/N · change cannot be judged"), credits. The last line is one next-step line: owner mentions 0 or below a competitor → AI Optimizer (50 Lima, never run here); nothing refreshed → rerun next month; otherwise → Search Console's generative AI report.
<!-- template end -->

## Korean template (for Korean-speaking users · same rules · cap 2,400)

`schedule_prompt.py --lang ko` fills this one. Keep it identical to the Korean edition's template (`tests/selftest_schedule.py` compares them).

<!-- 틀 시작 -->
[구글 AI 개요 월간 점검 · {{이름}}] 이 지시문만으로 실행(스킬 불필요).
범위: 구글 AI 개요 · {{시장}}(gl={{gl}}, 바꾸지 않음) · 모바일 저장 화면. 저장 위치(이곳 한 곳만): {{저장 위치}} (ID {{폴더 ID}}).
승인 비용: 키워드 {{키워드 수}}개 × 0.1 = 약 {{예상 비용}}크레딧(재시도 별도). 넘기 전에는 멈추고 사람에게 묻는다.
파일 규칙: 새 파일만 쓴다(create_file, parentId={{폴더 ID}}, disableConversionToGoogleType true). 수정·삭제·이름변경 금지. 같은 이름이 있으면 _r2.
1. 읽기: aio_watch.json, watchlist.csv, aio_dict(_vN이 가장 큰 것), aio_snapshot_*.json·run_log_*.csv 전부, partial_{실행 ID}*.jsonl. 실행 ID는 이번 달 YYYY-MM. run_log에 이 ID가 ok·no_new_snapshot이면 조회 없이 끝낸다.
2. partial에 결과가 있는 키워드는 건너뛴다. 나머지 keyword마다 ListeningMind serp(keyword, gl={{gl}}, features=["ai_overview"])를 한 번에 하나씩 순서대로 부른다. 한 건마다 결과 한 줄(keyword, collected_at, state, data)을 partial에 붙이고 10건마다 partial_{실행 ID}_cNNN.jsonl 새 파일로 올린다. Too Many Requests면 잠시 뒤 1회 다시 한다.
3. 상태: 호출 실패면 error, collected_at이 없거나 null이면 no_snapshot, data에 ai_overview 블록이면 aio_present, data가 비면 snapshot_no_aio.
4. 신선도: 키워드마다 직전 유효 관측(aio_present·snapshot_no_aio)과 collected_at을 비교해 나중이면 refreshed, 같으면 same, 이르면 regressed. refreshed만 비교한다. no_snapshot·error는 사라짐이 아니다.
5. 판정: 언급 = aio_dict의 이름과 active 별칭(held 제외)이 AI 개요 본문(snippet·list·bold·emphasis)에 있음(NFKC, 공백·대소문자 무시). 인용 = references url 호스트가 {{자사 도메인}} 또는 점으로 구분된 하위 도메인(제목 일치는 인용 아님). references 키가 없으면 인용은 모름.
6. 변화: aio_appeared·aio_disappeared는 양쪽 유효 화면, mention·citation gained/lost는 양쪽 aio_present일 때만 센다. 처음 바뀌면 observed, 다음 갱신에도 유지되면 confirmed. 비교 쌍이 10개 미만이거나 등록 수의 50% 미만이면 비율 비교 없이 표본 부족.
7. 저장: aio_snapshot_{실행 ID}.json(관측 전부), aio_changes_{실행 ID}.csv(keyword,change,brand,confidence,prev_collected_at,cur_collected_at), aio_trend_{실행 ID}.csv(이전 행+1행), run_log_YYYYMMDD-HHMM.csv(run_id,run_at,status,registered,new_baseline,refreshed,same,regressed,no_snapshot,error,comparable,credits,dict_version).
8. refreshed가 0이면 스냅숏을 만들지 않고 status=no_new_snapshot run_log만 쓴다. 모두 error면 status=failed로 바로 알린다. 중간에 멈추면 status=partial과 남은 수를 적는다. 부분 결과로 기준선·스냅숏을 바꾸지 않는다.
결과 요약(3~5줄, 앞에 다른 문장 없이): 첫 줄 "구글 AI 개요 · {{시장}} · 모바일 저장 화면 · 저장일 {범위} · 실행일 {오늘} · 키워드당 저장 화면 1장 기준. 지금 보이는 화면, AI 모드, ChatGPT·Gemini 앱, 네이버 AI 브리핑과 다를 수 있음." 다음 {{자사}} 언급 n/AI 개요 수·인용 n/d, 비교 n개·변경 n개(갱신 0이면 "실행 완료 · 갱신 0/N · 변화 판단 불가"), 크레딧. 마지막 줄은 다음 단계 한 줄: 자사 언급이 0이거나 경쟁사보다 적으면 AI 옵티마이저 안내(50리마, 실행 안 함), 갱신 0이면 다음 달 재실행, 그 밖엔 Search Console 생성형 AI 보고서.
<!-- 틀 끝 -->

## Filled example — 별빛렌터카 (a virtual registration; the folder ID is an example)

Name "별빛렌터카 장기렌트" · Korea (kr) · 30 keywords · owner domain example-starlight.com. `tests/selftest_schedule.py` fills the template
with these values and checks missing slots, required rules and length.
