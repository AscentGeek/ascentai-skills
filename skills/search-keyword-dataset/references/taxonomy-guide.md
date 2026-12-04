# Writing taxonomy.json

`<run>/curate/taxonomy.json` is **the only judgment file the LLM writes**. `classify.py` applies this dictionary as is. The same dictionary should give the same result whoever runs it, so never move keywords one by one by hand — change the result by **fixing the dictionary (judging words)**.

Complete examples (all jp; subcategory and product line names in Japanese, types and exclusion reasons in Korean, with Japanese and Korean display names in `display`):
- `references/example_taxonomy_suv_jp.json` — SUV (2026-10 run, a dictionary taken through R3)
- `references/example_taxonomy_lotion_jp.json` — lotion (company → brand → line)
- `references/example_taxonomy_laptop_jp.json` — laptop (latin abbreviations · trouble types)
- `references/example_taxonomy_beer_jp.json` — beer (nicknames · brand names equal to place names)
- `references/example_taxonomy_sneaker_jp.json` — sneaker (short kana brands · parent companies with several brands)

The lotion, laptop, beer and sneaker dictionaries were built from the R1 result (one call, 10,000 keywords), so their product lines are less detailed than SUV. Use them as models of market structure and how to write.

## Structure

```json
{
  "market": "jp",
  "input": "ランクル",
  "input_type": "product",
  "seed": "SUV",
  "seed_aliases": ["suv", "ｓｕｖ", "エスユーブイ"],
  "subcategories": [ {"name": "軽SUV", "patterns": ["軽\\s*(自動車)?\\s*suv", "..."], "seeds": ["軽suv", "軽自動車 suv", "..."]}, ... ],
  "subcategory_axis": "body size / class",
  "fallback_subcategory": "SUV general",
  "facets": [ {"name": "drive", "column": true, "values": [ {"name": "4WD", "patterns": ["4wd", "四駆", "awd"]}, {"name": "2WD", "patterns": ["2wd", "ff"]} ]} ],
  "makers": [
    {"name": "トヨタ", "label_kr": "토요타", "aliases": ["トヨタ", "toyota"], "confirmed": true,
     "models": [
       {"name": "ランドクルーザー", "aliases": ["ランクル", "ランドクルーザー", "land cruiser"],
        "subcategory": "本格SUV・クロカン", "need_maker": false, "not": [], "seed": true}
     ]},
    {"name": "肌ラボ", "aliases": ["肌ラボ", "hada labo"], "company": "ロート製薬",
     "models": [
       {"name": "白潤", "aliases": ["白潤"]},
       {"name": "極潤", "aliases": ["極潤"]}
     ]}
  ],
  "needs": [
    {"name": "design / style", "groups": [
      {"name": "boxy", "patterns": ["四角い", "カクカク", "角ばった"]},
      {"name": "color", "items": [
        {"name": "black", "patterns": ["黒", "black", "ブラック"]},
        {"name": "matte black", "patterns": ["マットブラック"]} ]} ]}, ... ],
  "fallback_need": "type unspecified",
  "companies": [ {"name": "ロート製薬", "aliases": ["ロート製薬", "ロート", "rohto"], "label_kr": "로토제약"} ],
  "exclude": [ {"reason": "games / toys", "patterns": ["タルコフ", "トミカ", "1\\s*64"]} ],
  "display": {"kr": {"design / style": "디자인·스타일"}}
}
```

Key names stay as they are for compatibility (`makers` = brands, `models` = product lines, `needs` = types). `patterns` are regular expressions (case-insensitive). `aliases` are plain strings — latin / digit spellings of 3 characters or fewer (`x1` · `gx` · `glc`) get word boundaries from the code (`x1` does not match `x10`; `glc43` is GLC). Separator differences (space · hyphen · underscore · period · middle dot) are absorbed by the code: cx-5 · cx 5 · cx5 / sk-ii · sk ii · skii / x-trail · xtrail / rangerover · イ ヴォーク. Spellings that become 3 characters or fewer without separators (c-hr → chr) also get word boundaries. A 1–3 character kana spelling (`デル` · `オン` · `ホカ`) does not count as the brand inside a common noun listed in the Japanese dictionary (Sudachi) (`オンライン` · `スリップオン` are not On). Inside a word not in the dictionary or a proper noun (`ホカオネオネ` · `アサヒビール`), it counts only at the start of that word (`ホカオネオネ` · `ポーラカラハリ`) or when the part before it is used on its own in the data (`メンズビオレ` · `スニーカーナイキ`) (`モデル` is not Dell · `チャンピオン` is not On). Code decides this; write nothing in the dictionary for it. Keywords taken off a brand this way are not sent to the seed partial-match exclusion either; they stay as kept, without a brand.

## input · seed

- `seed_aliases` = the variant list of the broad keyword sent in R1 (exactly the R1 seeds). The partial-match exclusion checks "contains any of these" (with or without separators: `ノートパソコン` also matches `ノート パソコン`). Spellings with different words, like `ノート pc`, are added separately. Without it, only `seed` is used.
- `input` = what the user said, `input_type` = broad category / subcategory / product / brand, `seed` = the broad keyword (the word above) sent in R1. For a broad-category input, `input` = `seed`.
- **The input always has a place in the dictionary.** A subcategory goes in `subcategories`, a product in `models`, a brand in `makers`, and in the user-confirmed list. Never drop it because it is small in the data.

## head · scope — collect wide, keep in context

For a scoped input (SKILL.md "Scope — collect wide, keep in context"). Without these keys the run behaves as before (seed-only collection).

```json
"input_type": "scoped",
"seed": "마그네슘 영양제",
"seed_aliases": ["마그네슘 영양제", "마그네슘영양제", "마그네슘 보충제", "magnesium supplement"],
"head": ["마그네슘", "magnesium"],
"scope": {
  "reason": "범위 밖 (영양제 맥락 없음)",
  "category_patterns": ["영양제", "보충제", "건강\\s*기능\\s*식품", "supplement", "비타민", "미네랄", "약국", "tablets?", "capsules?"],
  "context_patterns": ["효능", "효과", "부작용", "복용", "섭취", "먹(?:는|으면|어도|을|기)", "권장량", "부족", "결핍", "추천", "후기", "음식", "함량", "흡수", "\\d+\\s*mg", "benefit", "side\\s*effect", "dosage", "deficien"],
  "context_facets": [],
  "context_needs": [],
  "context_seeds": ["마그네슘 효능", "마그네슘 부족 증상", "마그네슘 많은 음식", "마그네슘 눈떨림", "magnesium benefits", "magnesium for sleep"]
},
"subcategory_multi": "복합 고민"
```

- `head` = the core word(s) people type instead of the scope keyword, with all spellings. Used in R1 (with `seed_aliases`), R2 seeds and R3 brand seeds ("<brand> <head>").
- `scope.context_seeds` = the R1 context call (max 100): head + the category's need, concern and information words. Take them from the R0 / R1 tails and from what the category is for; **concern / symptom words first** for supplements (눈떨림 · 수면 · 변비 · 피로 · 두통 …).
- `scope.category_patterns` = words that name the category itself (영양제 · 보충제 · supplement · 약국 …). `context_patterns` = words that only make sense in the category's sense (효능 · 복용 · 권장량 · 부족 …). Do **not** put words that also fit the other senses of the head (가격 · 종류 · 용도 · 반응 · 화학식) here.
- `context_needs` = need (type) names whose judging words count as context. `context_facets` = facet names whose values count (only when the user asked for such columns; usually empty). Subcategory words and brands always count; put everything else in `context_patterns`.
- Order inside classify: `exclude` rules → R3 partial match → scope → classification. So write the explicit `exclude` rules (chemistry, industry, hospital injection …) for keywords that DO carry a context word but are still outside the category (산화마그네슘 분자량 has 산화마그네슘).
- After each classify read the `scope:` line (words left in scope-excluded keywords). A word that places keywords in the category goes into `context_patterns`; re-run. A misspelling (글리 네이트) goes into `context_patterns` too.

## subcategory_multi · axis_alternatives

- `subcategory_multi` (optional) = the value given to a keyword that matches two or more axis values. Use it when overlap is natural to the axis (concern / symptom: 수면 눈떨림; or form comparisons: 산화 vs 킬레이트 → 「형태 비교」). Those keywords are not counted as MECE overlap; `classify.py` prints how many. It is shown after the axis values and before "… general" in every sheet.
- `axis_alternatives` (required by `say.py subcats`) = 1–3 other axes the market could be split on, written in the **conversation** language: `{"axis": "배합 성분", "values": "단일 · 칼슘·마그네슘 · 마그네슘·아연", "fit": "어떤 조합 제품을 많이 찾는지 볼 수 있습니다."}`. `fit` = what the user would see by splitting this way, written as a proposal (one sentence, no "but" / weak points - it is a suggestion, not an evaluation). Shown after the table; the recommended axis stays the table.
- Supplements: for a broad 「영양제」 run the axis is main ingredient (below). For a scoped single-ingredient run (마그네슘 영양제) the ingredient is fixed, so prefer **concern / symptom** as the axis; salt / form, combined ingredients and dosage form are offered only as `axis_alternatives`, not added as columns (`references/example_taxonomy_magnesium_kr.json`).

## display — display names per sheet language

Names of types, detail groups, detail items, exclusion reasons, subcategories and product lines are written once, in one language. To show them in a sheet of another language, add a translation table. `build_xlsx.py --lang jp|kr|us` replaces names with it. Names missing from the table are shown as is, so put **every** name written in a language other than the sheet language into the table (after building, check no other-language text is left). Keywords themselves are never translated — the data is what was searched. Brand and company names show in Korean / English through `label_kr` / `label_us`.

## Rules per item

### subcategories

- **One axis, MECE.** Write the axis in `subcategory_axis` and make every subcategory a value of it — the criterion that changes the product itself. Values must not overlap and should together cover the market; whatever matches none falls to `fallback_subcategory`. `classify.py` reports keywords that match two or more axis values (`work/mece.json`); above 3% `say.py subcats` refuses.
- **Counter-examples (never subcategories):** price band and channel (デパコス = department-store cosmetics, プチプラ = drugstore cosmetics, premium, budget), target user (pregnant women, kids, men, seniors), need / concern (eye health, liver, sleep) when the axis is the product kind, origin (imported, Korean, Japanese) when it is not the axis. These are not classified unless the user asks; buying conditions and information seeking go into `needs`.
- Example — 「영양제」 (supplements, kr): axis = main ingredient (multivitamin · vitamins · minerals · omega-3 · probiotics · lutein · milk thistle · joint ingredients · collagen · antioxidants · ginseng / herbal · protein / amino acids · sleep ingredients · other functional ingredients); target user and need / concern are not classified unless the user asks; 「반려동물 영양제」 · 「식물 영양제」 · 「속눈썹 영양제」 · 「영양제 주사」 are `"adjacent": true`. A first draft that mixed target user, function and ingredient as subcategories put 「임산부 철분제」 in one place and 「철분 영양제」 in another only by list order — that is the failure this rule prevents.
- `adjacent: true` = a neighbouring product group that shares the category word but is a different product. Listed first, outside the axis and the MECE check.
- `facets` (optional, **only when the user asks** for an extra axis as a column) = `[{"name": ..., "column": true, "values": [{"name": ..., "patterns": [...]}]}]`. One Excel column each, one value per keyword (first matching value). Without `"column": true` a facet is not written to the Excel. Never add one on your own.
- **Take them from the modifiers in the R1 result.** Of the words around the broad keyword, only **words that divide product kinds** (size · seats · power · body · origin · grade · drive / for cosmetics: form · use · skin type …).
- Buying conditions and information seeking (used · new model · price · ranking · best) are **types**.
- Put same-meaning spellings into one subcategory's patterns (compact · small · smallish · B segment). The same spelling list becomes the R2 seeds.
- `seeds` = the seeds actually sent in R2 (search terms, not regular expressions). Used by the Query Finder suggestion.
- **Order = priority.** If a keyword matches two or more, the upper one wins. Put the axis that divides products most directly on top.
- Exclude sort expressions (`大きい順` · `小さい順`) with a negative lookahead (`大きい(?!順)`).

### makers / models — brands · product lines

- Brand = the brand name consumers use. **Never make a country, price band or segment group a brand.**
- **In markets where company and brand names differ, write brands in `makers`.** For cosmetics, not ロート製薬 but 肌ラボ · メラノCC, not 資生堂 but エリクシール · HAKU: each brand searched on its own under the company is a `makers` entry, and its series (肌ラボ's 白潤 · 極潤) are `models`. The company goes in the brand's `company` (below). Making the company a `makers` entry with its brands in `models` makes a brand compete with its own series on the same level: `肌ラボ 白潤 化粧水` goes to 肌ラボ and `白潤 化粧水` to 白潤. In markets where a company has only one brand, put the company name in that brand's `aliases`. A company-only search of a multi-brand company (`ロート製薬 化粧水`) has no brand; only the company column gets the company.
- `label_kr` / `label_us` (brand · company · optional) = the name shown in Korean / English sheets and the conversation. Without it, `name` is used. If the sheet language is `us`, write `label_us` for brands and companies with Japanese or Korean names, and `display.us` for subcategory, type and product line names.
- `company` (on the brand) = that brand's company. It decides whether the column is shown, so write it on every brand even where a company column seems unnecessary. The Excel "company" column fills by going up product line → brand → company, so `白潤 化粧水` without a company name also gets ロート製薬. A search with a company and its own brand (`ロート製薬 肌ラボ`) is not a multi-brand comparison. Without it, the company column is empty.
- `company_column` = `auto` (default) · `on` · `off`. `auto` shows the company column in the Excel and the brand table only when a company owns two or more brands in the confirmed list. Never ask the user. Only when the user says on their own that they do / do not want it, set `on` / `off`.
- `companies` (optional) = companies searched by company name alone, with their variants (`ロート製薬` · `ロート` · `rohto`) and Korean display `label_kr`. Used to set the company of brandless `ロート製薬 化粧水`. A company written in `company` shows in the column even if not listed here. Never put a company name in a brand's `aliases` (all that company's brands' searches would become that brand).
- In markets where product lines are searched on their own, fill `models`. R3 seeds are the models' variants and the brands' "brand name + category keyword" (never a brand name alone).
- **Put every variant in `aliases`**: katakana · English · abbreviations (ランクル) · nicknames · hiragana / kanji · common misspellings (nexus → レクサス, auti → アウディ). This list is used both for R3 seeds and classification. If an English trademark or abbreviation is missing, its keywords become "brandless" or are excluded as "partial match".
- `subcategory` = the line's default subcategory, used only when the keyword has no category word. Leave empty if unknown (→ fallback).
- `need_maker: true` = spellings accepted only together with a brand spelling (`2008`, which overlaps with years; a line name that is also an app or song, like 에브리타임).
- `not` = contexts that are not the line (パイロット overlapping with the tire 「パイロットスポーツ」 → `["スポーツ", "sport", "ミシュラン"]`).
- `seed_terms` = R3 seeds written directly. **Include every variant.**
  - Names shared with another category → add the category word (`["クラウン suv", "クラウン クロスオーバー", "crown suv", …]`).
  - Names searched far more in another sense (パスポート · safari · ラングラー · カイエン · コナ · ゲレンデ …) → add the brand (`["ホンダ パスポート", "honda passport"]`). Sent as is, the 10,000 limit fills with keywords of the other sense. The SUV example has 60-odd cases.
- `seed: false` = a label-only line (when another category's product is searched with the broad keyword). Left out of R3 seeds.
- `review` (on a brand or line · optional) = only when inclusion can be decided only by the purpose of the analysis. Three fields `{"about": ..., "if_in": ..., "if_out": ...}` (SKILL.md "Brand / product line list"). `say.py brands` adds counts and examples from collected keywords, extra collection and how to answer, under "items to confirm". Delete it once the user decides.
- `confirmed: false` = a brand not in the user-confirmed list but found in the data and added for labeling. Shown in the classification rules sheet.
- Retailers, shops and platforms are not brands → judging words of a type (retailer · rental).

### needs — types (type → detail group → detail item)

- **Write in 3 levels.** Type = a broad interest (design / style), detail group = a concrete kind within it (boxy · retro · color), detail item = only when it divides further (color → black · white).
- **Build groups only from words that actually appear in the data.** First count all judging words of one type (frequency table), gather same-meaning words, and decide groups and items. Never make groups ahead of the data. Never drop a judging word — if it fits nowhere, put it in a "… general" group (color general · design general).
- **Unify spellings in items.** 黒 · black · ブラック → "black". The original word stays in the judging-word column.
- **Order = priority.** Between types, closest to purchase first: buy / sell → price → new model → reputation → comparison → ranking → accessories → custom → upkeep → size → performance → design → lifestyle → retailer → overseas → definition → list. Groups and items are also judged top down — put the specific (matte black) above the general (black).
- Types are judged on **what is left after removing subcategory words and brand / line names** (so "mid-size" is not taken twice as the "size" type — code handles it).
- Check that judging words do not match hidden inside other words. Real cases: `toyo` (tires) ⊂ `toyota` · `ランク` ⊂ `ランクル` · `suv land` (shop) ⊂ `suv land cruiser` · `model` ⊂ `model x` → block with a negative lookahead (`toyo(?!ta)`, `ランク(?!ル)`).
- Keywords with no judging word stay in `fallback_need` as is. **Never force them into another type.**
- 1 keyword = 1 type. If words of two types appear together, the earlier one in order wins.

### exclude

- Exclude only meanings unrelated to the market: games · toys · homonyms · other industries.
- Never exclude "because it seems of little interest". Excluded keywords also stay in the sheet with a reason.
- Separately, `classify.py` excludes as "seed partial match (unrelated)" the keywords that came only from R3 and have no brand, product line, subcategory word or broad keyword (rename with `partial_match_reason`). Homonyms that contain the name (e.g. a company's stock price) stay, so add words to exclude if needed.

## How to fix

Read `classify.py` output: the share of `subcategory = fallback`, the share of `need = fallback`, and the last line, "words left in no-type keywords" (frequency of words left after removing brand and category words). Put words that express a type into the right needs group, brands and lines into makers, misspellings into aliases, and run again. For SUV this list found 新車 (new-car purchase) · 2014–2018 (model year) · 左ハンドル (steering side) · 駐車場 (parking) · police (exclusion). What does not shrink after 2–3 rounds really was searched with only the category word. Leave it.
