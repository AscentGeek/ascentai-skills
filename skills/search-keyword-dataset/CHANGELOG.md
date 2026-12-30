# lm-search-keyword-dataset — changelog

## 2026-12-30 · v1.0.1 · 네이버 미수집 달 (AR-61)

Why: 김태영님 제보 — kr 네이버 미수집 달(`nv_code: 1`)은 `total` 이 없어 48개월 열에 0 이 들어갔다(스탠리 퀜처 2022-12 구글 260 → 0).

- `vol.py parse`: 달 값 = `total` → 없으면 `gg + nv`(구글 값만) → 둘 다 없으면 빈칸(데이터 없음 · 0 아님).
  그런 달은 `volumes.json` 의 `nvmiss` 에 남기고 `classify.py` 가 행에 `volmiss` 로 넘긴다.
- 엑셀: 구글 값만 든 달은 노란 칸, 값이 없는 달은 회색 빈칸. 목차 시트에 두 색의 뜻과 「네이버 미수집 달은 구글 값만 포함」
  안내를 넣는다(그런 달이 있을 때만 · `nvmiss_note` · `nodata_note` · kr · jp · us).
- 재현: 스탠리 퀜처 2022-12 · 01 · 02 = 0 · 0 · 0 → 260 · 140 · 170, 48개월 합 762,020 → 762,590(응답 원자료 합과 같다).
  jp · us 는 `total` 만 와서 바뀌지 않는다.

## 2026-12-05 · v1.0.0 · ascent-skills-saas 편입

Why: 전달받은 소스가 빌드 파이프라인을 타지 않아, MCP 과금 집계와 카탈로그 기록이 규약(`AGENTS.md`)과 어긋났다.

- **MCP 호출 규약 (§1·§2)**: `mcp_cache.py` 를 싣고 SKILL.md 에 "MCP call protocol" 절을 추가 —
  `lookup` → (미적중) 호출 → `fetch.py` → `store` 3단계. R0 · keyword_info 호출 예시에도 직접 넣었다.
  `user_query` · `is_skills: true` · `skill_desc` 를 모든 호출에 붙인다 (빠지면 사용량이
  프롬프트 호출로 집계되고, 캐시가 없으면 같은 대화에서 같은 데이터를 두 번 산다).
- **`skill.yaml`** 신설 · 버전의 출처를 한 곳으로 (`standalone: true` — 산출물이 엑셀이라 공용 렌더러를 쓰지 않는다)
- **frontmatter**: `allowed-tools` · `metadata`(author · category · tags) 추가. `version` 은 빌드가 박는다
- **라벨 작명 통일**: `labels/{kr,jp,en}.json` → `labels/keyword-dataset.{kr,jp,us}.json`,
  `messages.json` → `keyword-dataset.messages.json`. 언어 코드를 전 구간 `kr|jp|us` 로 맞췄다
  (CLI `kr/jp` → 내부 `ko/ja/en` → 파일명 `kr/jp/en` 세 갈래였다). `label_en`·`display.en` → `label_us`·`display.us`
- **사용자 노출 텍스트를 코드로**: SKILL.md 본문에 3언어로 박혀 있던 오프닝·종료 멘트를
  `how_it_works`(+`how_it_works_ask`) 스톱과 기존 `deliver` 스톱으로 옮겼다. 문서는 스톱을 가리키기만 한다
- **SKILL_DIR 탐색 블록** 추가 (설치 경로가 호스트마다 다르다)
- `say.py` 의 안내 문구가 없어진 제목(`0. 最初に`)을 가리키던 것을 고쳤다
- `scripts/build.sh`: `standalone` 스킬도 `labels/` 와 `references/*.json` 을 싣도록 확장
  (언어 3종 누락은 빌드가 막는다)

## 2026-11-25

Why: a run on 「마그네슘 영양제」 (kr) collected only 793 related keywords for the scope keyword itself — people search 「마그네슘 효능」「마그네슘 눈떨림」「나우푸드 마그네슘」, rarely 「… 영양제」. Seeds were too conservative; deciding what is in scope belongs to classification, not to the seed.

- **head · scope** (SKILL.md "Scope — collect wide, keep in context", taxonomy-guide "head · scope"): new input kind *scoped* (core word + category noun). The scope keyword stays the dataset's definition; collection uses the head word.
  - R1 = `seed_aliases` + `head`; new **R1 context call** (`scope.context_seeds`: head + need / concern / information words) → `data/r1_ctx_<seed>.json`. `status.py` asks for both; R0 is not copied to R1 when `head` is set.
  - R3 brand seeds = "<brand> <head>" (+ one latin spelling with the latin head), `seedlib.brand_seeds`.
  - `classify.py` excludes keywords with no scope spelling, brand, subcategory word or context signal (`scope.category_patterns` · `context_patterns` · `context_facets` · `context_needs`) as `scope.reason`, and prints the words left in them for review. Shown as a row of the exclusion rules.
  - Concern / symptom words are documented as the strongest supplement context.
- **subcategory_multi**: keywords matching 2+ axis values go to one named value (「복합 고민」「형태 비교」) instead of counting as MECE overlap. Shown in every sheet before "… general".
- **axis_alternatives** (required): `say.py subcats` ends the table with 1–3 other axes as a short proposal (`{axis, values, fit}`: what splitting that way lets the user see); the user can switch; the old axis is dropped unless the user asks to keep it as a column.
- Axis guidance: scoped single-ingredient supplements → concern / symptom axis.
- **Extra axes are opt-in**: other axes are no longer added as Excel columns by default. A facet becomes a column only when the user asks for it (`"column": true`).
- **Fewer columns**: grouped sheets carry only keyword + volume (brand sheet also the subcategory) since the group rows already show the classification; the flat All keywords sheet keeps subcategory · brand · line · type · detail group for filters; brand class, detail item and judging word columns are gone (judging words stay in the Classification rules sheet); the excluded sheet is keyword + reason.
- **Contents sheet explains every sheet**: by-type sheets get their keyword count (no group-order column); Excluded keywords, Classification rules and All keywords each get a one-line description.
- **Totals as numbers**: keyword 48-month totals and group header totals are written as values, not SUM / SUBTOTAL formulas, so they show in any viewer even without recalculation.
- New example: `references/example_taxonomy_magnesium_kr.json`.
- Without `head` / `scope` / `subcategory_multi` the run collects with the seed only, as before.
