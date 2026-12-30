#!/usr/bin/env python3
"""selftest.py · function test on the virtual fixed test set (tests/testset) — no MCP call, standard library only.

Runs the bundled scripts exactly as SKILL.md does (aio_parse → domain_alias → aio_check → summary for the first
diagnosis; run_state register / start / next / save / finish for the monthly runs) and compares with the values counted
by hand in tests/testset/cases.json (4 decimals). Also checks the fixed reply lines (scope first, closing line last),
English output codes, and the trap list D1–D17 against the code.

    python3 tests/selftest.py [-v]
"""
import csv, hashlib, json, pathlib, re, shutil, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SK = ROOT / "scripts"
TS = ROOT / "tests" / "testset"
FX = TS / "fixtures"
C = json.loads((TS / "cases.json").read_text(encoding="utf-8"))
V = "-v" in sys.argv
fails, checks = [], 0


CWD = None   # set to the temp folder in main(): scripts write dl/ under the working folder


def run(*args, ok=(0,)):
    p = subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, cwd=CWD)
    if p.returncode not in ok:
        raise SystemExit(f"✗ {' '.join(map(str, args[:3]))} exit {p.returncode}\n{p.stdout}\n{p.stderr}")
    if V:
        print(p.stdout)
    return p.stdout, p.returncode


def eq(label, want, got):
    global checks
    checks += 1
    if isinstance(want, float) or isinstance(got, float):
        good = want is not None and got is not None and abs(float(want) - float(got)) < 5e-5
    else:
        good = want == got
    if not good:
        fails.append(f"{label}: want {want!r} got {got!r}")


def nd(x):
    return [x.get("n"), x.get("d")]


def read_csv(p):
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def latest(store, pat):
    fs = sorted(store.glob(pat))
    return fs[-1] if fs else None


def feed(store, run_id, now, stop=None, src="runs"):
    """Answer each `next` with the fixture serp response, the way the LLM answers it with the MCP call."""
    by = json.loads((FX / src / f"{run_id}.json").read_text(encoding="utf-8"))
    n = 0
    while True:
        out, rc = run(SK / "run_state.py", "next", "--store", store, "--run", run_id, "-o", store / "_p.json", "--now", now, ok=(0, 10))
        if rc == 10 or (stop is not None and n >= stop):
            return n
        kw = json.loads((store / "_p.json").read_text(encoding="utf-8"))["keyword"]
        env = by[kw]
        if env.get("result") != "OK":
            run(SK / "run_state.py", "save", "--store", store, "--run", run_id, "--keyword", kw, "--failed", env["reason"], "--now", now)
        else:
            f = store / "_env.json"
            f.write_text(json.dumps(env, ensure_ascii=False), encoding="utf-8")
            run(SK / "run_state.py", "save", "--store", store, "--run", run_id, "--keyword", kw, "--envelope-file", f, "--now", now)
        n += 1


def finish(store, run_id, now, ok=(0,)):
    return run(SK / "run_state.py", "finish", "--store", store, "--run", run_id, "--now", now, "--today", now[:10], "--lang", "ko", ok=ok)


def summary_of(store, run_id):
    return json.loads(latest(store, f"aio_summary_{run_id}*.json").read_text(encoding="utf-8"))


def changes_of(store, run_id):
    return read_csv(latest(store, f"aio_changes_{run_id}*.csv"))


def ch_keys(rows):
    return sorted(f"{r['keyword']}|{r['change']}|{r['brand']}|{r['confidence']}" for r in rows if r["change"] != "not_refreshed")


def summary_unclassified_line():
    """The same fix item with no competitor domain approved must not call the top host a third party."""
    sys.path.insert(0, str(SK))
    import summary as SM
    s = {"fix_items": [{"type": "competitor_only", "keyword": "k", "competitors": ["c"], "top_third_party": "example-moon.com",
                        "top_party": "unclassified", "evidence_ids": "E001"}]}
    return SM.fix_lines(s, "ko")[0]


def zipfile_read(path, member):
    import zipfile
    raw = zipfile.ZipFile(path).read(member).decode()
    return raw if "sharedStrings" not in member else raw


def reply_lines(out):
    ls = [l for l in out.splitlines() if l.startswith(("scope_line:", "summary_line:", "closing_line:"))]
    return ls


def main():
    global CWD
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="aio_selftest_"))
    CWD = str(tmp)
    dd = C["dict"]
    dict_args = ["init", "--owner", dd["owner"], "--domain", dd["domain"], "-o", tmp / "aio_dict.json"]
    for x in dd["owner_alias"]:
        dict_args += ["--owner-alias", x]
    for x in dd["competitors"]:
        dict_args += ["--competitor", x]
    for x in dd["competitor_domain"]:
        dict_args += ["--competitor-domain", x]
    for x in dd["generic"]:
        dict_args += ["--generic", x]
    run(SK / "domain_alias.py", *dict_args)

    # ── V01 first diagnosis
    e = C["V01"]["expect"]
    run(SK / "aio_parse.py", "ai-overview", FX / "v01_aio.json", "--gl", "kr", "-o", tmp / "obs.json")
    run(SK / "aio_check.py", "diagnose", tmp / "obs.json", "--dict", tmp / "aio_dict.json", "--outdir", tmp / "out", "--run-date", "2026-12-29", "--xlsx")
    s = json.loads((tmp / "out" / "summary.json").read_text(encoding="utf-8"))
    O, Cp, Q = "별빛렌터카", "달빛렌터카", "QXR"
    eq("V01 aio_present", e["aio_present"], s["aio_present"])
    eq("V01 merged", e["merged_space_variants"], s["merged_space_variants"])
    eq("V01 no_references_field", e["no_references_field"], s["no_references_field"])
    b = s["by_brand"]
    for k, (brand, m) in {"owner_mention": (O, "mention"), "owner_emph": (O, "emph"), "owner_title": (O, "title"), "owner_cite": (O, "cite"),
                          "owner_body_link": (O, "body_link"), "owner_cite_any": (O, "cite_any"), "comp_mention": (Cp, "mention"),
                          "qxr_mention": (Q, "mention"), "comp_cite": (Cp, "cite")}.items():
        eq(f"V01 {k}", e[k], nd(b[brand][m]))
    eq("V01 owner_mention_vw", e["owner_mention_vw"], b[O]["mention_vw"]["rate"])
    for n, v in e["share"].items():
        eq(f"V01 share {n}", v, s["mention_share"][n])
    dom = {x["domain"]: x for x in s["domains"] + s["card_sources"]}
    cards = ("google_shopping_card", "google_maps_card", "unknown")
    eq("V01 cards are not ranked (re-eval 3)", ([], sorted(cards)),
       ([x["domain"] for x in s["domains"] if x["domain"] in cards], sorted(x["domain"] for x in s["card_sources"])))
    eq("V01 ranks run 1..n over real domains", list(range(1, len(s["domains"]) + 1)), [x["rank"] for x in s["domains"]])
    drows = read_csv(tmp / "out" / "aio_domains.csv")
    eq("V01 aio_domains.csv: cards after the ranked rows, rank empty", True,
       all(r["rank"] == "" for r in drows if r["domain"] in cards) and [r["domain"] for r in drows][-3:] == [x["domain"] for x in s["card_sources"]])
    for h, c in e["domains"].items():
        eq(f"V01 domain {h}", c, dom.get(h, {}).get("n_keywords"))
    for h, pty in e["domain_party"].items():
        eq(f"V01 party {h}", pty, dom.get(h, {}).get("party"))
    eq("V01 held", e["held_aliases"], [x["alias"] for x in s["held_aliases"]])
    eq("V01 stale", e["stale_over_90d"], s["stale_over_90d"])
    eq("V01 fix keywords", e["fix_keywords"], [x["keyword"] for x in s["fix_items"]])
    eq("V01 fix top third", e["fix_top_third_party"], s["fix_items"][0]["top_third_party"])
    ev = read_csv(tmp / "out" / "aio_evidence.csv")
    lt = {f"{r['keyword']}|{r['brand']}|{r['kind']}": r["link_type"] for r in ev}
    for k, v in e["evidence_link_types"].items():
        eq(f"V01 evidence {k}", v, lt.get(k))
    eq("V01 evidence ids sequential", [f"E{i:03d}" for i in range(1, len(ev) + 1)], [r["evidence_id"] for r in ev])
    for fx in s["fix_items"]:
        ids = fx["evidence_ids"].split()
        eq(f"V01 fix {fx['keyword']} has evidence", True, bool(ids) and all(i in {r["evidence_id"] for r in ev} for i in ids))
    run(SK / "domain_alias.py", "screen", "--dict", tmp / "aio_dict.json", "--obs", tmp / "obs.json", "--keywords", tmp / "out" / "aio_keywords.csv",
        "-o", tmp / "out" / "confirm.json")
    cf = json.loads((tmp / "out" / "confirm.json").read_text(encoding="utf-8"))
    cand = {c["host"]: c["reason"] for c in cf["owned_domain_candidates"]}
    for h, why in e["owned_domain_candidates"].items():
        eq(f"V01 candidate {h}", why, cand.get(h))
    eq("V01 screen has 4 sections", True, all(k in cf for k in ("owned_domain_candidates", "held_aliases", "watch_candidates", "competitor_domain_candidates")))
    out, _ = run(SK / "summary.py", "first", "--summary", tmp / "out" / "summary.json", "--lang", "ko")
    rl = reply_lines(out)
    eq("V01 first line is scope", True, rl[0].startswith("scope_line: 구글 AI 개요 · 한국 · 모바일 저장 화면 · 저장일 2026-08-20~2026-12-20"))
    eq("V01 last line is closing", True, rl[-1].startswith("closing_line: 다음 단계:"))
    eq("V01 next step", e["next_step"], re.search(r"next_step: (\w+)", out).group(1))
    eq("V01 fix line says third party (competitor domain approved)", True, "인용 1위 제3자 blog.example.net" in out)
    eq("V08 fix line says unclassified without competitor domains", True, "미분류" in summary_unclassified_line())
    eq("V01 numerator/denominator shown", True, "5/11" in out)
    eq("V01 xlsx", True, (tmp / "out" / "table.xlsx").is_file())
    # full AI Overview text: every snippet of every returned item is in the body, uncut; references listed one per row
    ft = {r["keyword"]: r for r in read_csv(tmp / "out" / "aio_fulltext.csv")}
    rf = read_csv(tmp / "out" / "aio_references.csv")
    items = {i["keyword"]: i for i in json.loads((FX / "v01_aio.json").read_text(encoding="utf-8"))}

    def snippets(bs):
        for b in bs or []:
            if b.get("snippet"):
                yield b["snippet"]
            yield from snippets(b.get("list"))
    miss = [(k, t) for k, r in ft.items() for t in snippets(items[k]["data"]["text_blocks"]) if t not in r["body"]]
    eq("V01 full text: every sentence uncut", [], miss)
    eq("V01 full text rows = AIOs", 11, len(ft))
    eq("V01 references rows", sum(len(items[k]["data"].get("references") or []) for k in ft), len(rf))
    eq("V01 no references field written as such", "(no references field)", ft["단기 렌트"]["references"])
    eq("V01 reference party", "competitor", next(r["party"] for r in rf if r["url"].startswith("https://example-moon.com")))
    eq("V01 full-text page", True, "aio_present" in (tmp / "out" / "aio_fulltext.html").read_text(encoding="utf-8"))
    import zipfile
    wb = zipfile.ZipFile(tmp / "out" / "table.xlsx").read("xl/workbook.xml").decode()
    eq("V01 xlsx full-text and column-guide sheets (Korean names)", True, all(x in wb for x in ("AI 개요 전문(표)", "AI 개요 참조", "열 설명")))
    sys.path.insert(0, str(SK))
    import columns as CL
    eq("V01 xlsx headers in Korean", True, "언급:별빛렌터카" in zipfile.ZipFile(tmp / "out" / "table.xlsx").read("xl/worksheets/sheet2.xml").decode())
    for lang in ("en", "ja"):
        o2, _ = run(SK / "summary.py", "first", "--summary", tmp / "out" / "summary.json", "--lang", lang)
        eq(f"V01 scope {lang}", True, reply_lines(o2)[0].startswith("scope_line: Google AI Overviews" if lang == "en" else "scope_line: Google AI による概要"))

    # ── V11 re-evaluation fixes (2026-12-30): brand / generic split · default competitor domains · one page header
    eq("V11 fixture: every keyword generic (no brand name in any)", {"generic": 11, "brand": 0, "status": "ok"}, s["kw_types"])
    eq("V11 summary leads with generic rates", True, "일반 검색어(브랜드명 없는 키워드) AI 개요 11개 기준: 별빛렌터카 언급 5/11·인용 3/10" in out)
    eq("V11 generic short said (11 < 30)", True, "일반 검색어가 11개뿐" in out)
    eq("V11 volume-weighted rate says it is not the exposure rate", True, "실제 노출률 아님" in out)
    bk = tmp / "bk"
    bk.mkdir()
    items = json.loads((FX / "v01_aio.json").read_text(encoding="utf-8"))
    ren = {"렌트 견적": "달빛렌터카 렌트 견적", "중고차 렌트": "별빛렌트 중고차", "렌트 가격": "qxr 렌트 가격"}
    for it in items:
        it["keyword"] = ren.get(it["keyword"], it["keyword"])
    (bk / "aio.json").write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    run(SK / "aio_parse.py", "ai-overview", bk / "aio.json", "--gl", "kr", "-o", bk / "obs.json")
    run(SK / "domain_alias.py", "init", "--owner", dd["owner"], "--domain", dd["domain"], "--owner-alias", "별빛렌트",
        "--competitor", "달빛렌터카=달빛렌트", "--competitor", "QXR=qxr", "--competitor-domain-default", "달빛렌터카=example-moon.com",
        "--generic", "렌트", "-o", bk / "dict.json")
    run(SK / "aio_check.py", "diagnose", bk / "obs.json", "--dict", bk / "dict.json", "--outdir", bk / "out", "--run-date", "2026-12-29", "--xlsx")
    sb_ = json.loads((bk / "out" / "summary.json").read_text(encoding="utf-8"))
    kt = {r["keyword"]: r["kw_type"] for r in read_csv(bk / "out" / "aio_keywords.csv")}
    eq("V11 kw_type per keyword", {"달빛렌터카 렌트 견적": "brand", "별빛렌트 중고차": "brand", "qxr 렌트 가격": "brand", "전기차 렌트": "generic"},
       {k: kt.get(k) for k in ("달빛렌터카 렌트 견적", "별빛렌트 중고차", "qxr 렌트 가격", "전기차 렌트")})
    eq("V11 generic / brand counts", (8, 3), (sb_["kw_types"]["generic"], sb_["kw_types"]["brand"]))
    gm = {k: v for k, v in ((n, sb_["by_brand"][n]["mention_generic"]) for n in sb_["brands"])}
    allm = {n: sb_["by_brand"][n]["mention"] for n in sb_["brands"]}
    eq("V11 generic denominators = generic AIOs", {8}, {x["d"] for x in gm.values()})
    eq("V11 generic numerators never above all-keyword ones", True, all(gm[n]["n"] <= allm[n]["n"] for n in gm))
    eq("V11 competitor domain default counted and marked assumed", ({"달빛렌터카": ["example-moon.com"]}, "ok"),
       (sb_["competitor_domains_assumed"], sb_["competitor_citation_ranking"]))
    eq("V11 a competitor's own brand keyword is no fix-first item", True,
       all(x["keyword"] not in ren.values() for x in sb_["fix_items"] if x["type"] == "competitor_only"))
    o3, _ = run(SK / "summary.py", "first", "--summary", bk / "out" / "summary.json", "--lang", "ko")
    eq("V11 assumed line in the reply", True, "공식 도메인 기본값" in o3 and "example-moon.com" in o3)
    eq("V11 brand keywords said apart", True, "브랜드 검색어 3개는 따로" in o3)
    run(SK / "domain_alias.py", "screen", "--dict", bk / "dict.json", "--obs", bk / "obs.json", "--keywords", bk / "out" / "aio_keywords.csv",
        "-o", bk / "screen.json")
    sc_ = json.loads((bk / "screen.json").read_text(encoding="utf-8"))
    eq("V11 screen lists assumed domains apart from given ones", ({"달빛렌터카": ["example-moon.com"]}, {}),
       (sc_["competitor_domains_assumed"], sc_["competitor_domains_given"]))
    run(SK / "domain_alias.py", "apply", "--dict", bk / "dict.json", "--drop-competitor-domain", "달빛렌터카=example-moon.com",
        "--store", bk, "--date", "2026-12-30")
    d2 = json.loads((bk / "aio_dict_v2.json").read_text(encoding="utf-8"))
    eq("V11 drop: no competitor domain left", [], next(b for b in d2["brands"] if b["name"] == "달빛렌터카")["domains"])
    _, rc = run(SK / "domain_alias.py", "init", "--owner", "x", "--competitor-domain-default", "없는사=a.com", "-o", bk / "bad.json", ok=(1,))
    eq("V11 default domain for an unnamed competitor refused", 1, rc)
    wb1 = zipfile_read(tmp / "out" / "table.xlsx", "xl/worksheets/sheet1.xml")
    eq("V11 one page: first-diagnosis title and stored date range at the top", True,
       "첫 진단" in wb1 and "저장일 2026-08-20~2026-12-20" in wb1 and "실제 노출률 아님" in wb1)
    pa = tmp / "params.json"
    out_p, _ = run(SK / "aio_parse.py", "params-aio", "--seed", "장기렌트", "--gl", "kr", "-o", pa)
    eq("V11 first diagnosis limit 300 at the same 2 credits", (300, True),
       (json.loads(pa.read_text(encoding="utf-8"))["limit"], "limit 300 · 2 credits" in out_p))

    # ── V12 short aliases · other companies · off-topic keywords · Korean summary sheet (2026-12-30 excel comparison)
    from aio_evidence import find_in_text as FIT
    for label_, (txt, term, ex, strict, want) in {
            "short Latin before Hangul (KB국민카드)": ("KB국민카드 최대 3만원", "KB", (), True, False),
            "short Latin in a list (현대·DB·KB)": ("대형사(현대·DB·KB): 보상망", "KB", (), True, True),
            "short Latin + particle (KB의)": ("KB의 다이렉트 상품", "KB", (), True, True),
            "short Latin inside a not_brands phrase": ("KB 법인카드 인증", "KB", ("KB 법인카드",), True, False),
            "short Hangul before Hangul (삼성생명)": ("삼성생명 보험료", "삼성", (), True, False),
            "short Hangul + particle (삼성은)": ("삼성은 보상망이 넓다", "삼성", (), True, True),
            "keyword: short alias at the start (kb자동차보험)": ("kb자동차보험 긴급출동", "KB", (), False, True),
            "keyword: Latin right edge kept (kbs)": ("kbs 뉴스", "KB", (), False, False),
            "long alias still ignores spaces": ("KB 다이렉트 가입", "KB다이렉트", (), True, True),
            "long alias inside a not_brands phrase": ("(주)비락 우유", "비락", ("(주)비락",), True, False)}.items():
        eq(f"V12 {label_}", want, FIT(txt, term, ex, strict) is not None)
    v12 = tmp / "v12"
    v12.mkdir()
    items = json.loads((FX / "v01_aio.json").read_text(encoding="utf-8"))
    base_kw = {r["keyword"]: r for r in read_csv(tmp / "out" / "aio_keywords.csv")}
    quiet = [k for k, r in base_kw.items() if r["mention:별빛렌터카"] == "0" and r["state"] == "aio_present"]
    k_false, k_true = quiet[0], quiet[1]
    for it in items:
        if it["keyword"] == k_false:
            it["data"]["text_blocks"].append({"type": "paragraph", "snippet": "별빛마트 할인과 별빛카드 적립, 별빛 법인카드 혜택도 있습니다."})
        if it["keyword"] == k_true:
            it["data"]["text_blocks"].append({"type": "paragraph", "snippet": "대형사(달빛·별빛)는 보상망이 넓습니다."})
        if it["keyword"] == "렌트 가격":
            it["keyword"] = "별빛마트 렌트 가격"
    (v12 / "aio.json").write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    run(SK / "aio_parse.py", "ai-overview", v12 / "aio.json", "--gl", "kr", "-o", v12 / "obs.json")
    out_k, _ = run(SK / "aio_parse.py", "keywords", v12 / "obs.json")
    eq("V12 keyword list for the off-topic pick", True, "keywords: 11 with an AI Overview" in out_k)
    run(SK / "domain_alias.py", "init", "--owner", dd["owner"], "--domain", dd["domain"], "--owner-alias", "별빛렌트", "--owner-alias", "별빛",
        "--confirm", "별빛", "--competitor", "달빛렌터카=달빛렌트", "--competitor-domain", "달빛렌터카=example-moon.com",
        "--not-brand", "별빛 법인카드", "--not-brand", "별빛마트", "--off-topic", "서울", "--generic", "렌트", "-o", v12 / "dict.json")
    out12, _ = run(SK / "aio_check.py", "diagnose", v12 / "obs.json", "--dict", v12 / "dict.json", "--outdir", v12 / "out", "--run-date", "2026-12-29",
                   "--xlsx", "--lang", "ko")
    kw12 = {r["keyword"]: r for r in read_csv(v12 / "out" / "aio_keywords.csv")}
    eq("V12 confirmed short alias: no mention from 별빛마트 / 별빛카드 / 별빛 법인카드", "0", kw12[k_false]["mention:별빛렌터카"])
    eq("V12 confirmed short alias: a mention when it stands alone (달빛·별빛)", "1", kw12[k_true]["mention:별빛렌터카"])
    eq("V12 keyword holding a not_brands phrase is other_company", "other_company", kw12["별빛마트 렌트 가격"]["kw_type"])
    eq("V12 off_topic term marks the keyword", "off_topic", kw12["렌트 서울"]["kw_type"])
    s12 = json.loads((v12 / "out" / "summary.json").read_text(encoding="utf-8"))
    eq("V12 excluded counted apart, out of every rate", ({"off_topic": 1, "other_company": 1}, 9, 11),
       (s12["excluded"], s12["by_brand"]["별빛렌터카"]["mention"]["d"], s12["returned_all"]))
    eq("V12 short alias report", True, any(h["alias"] == "별빛" and h["keywords_only_by_this_alias"] == 2 for h in s12["short_alias_hits"])
       and "short_alias:" in out12)
    run(SK / "domain_alias.py", "screen", "--dict", v12 / "dict.json", "--obs", v12 / "obs.json", "--keywords", v12 / "out" / "aio_keywords.csv",
        "-o", v12 / "screen.json")
    sc12 = json.loads((v12 / "screen.json").read_text(encoding="utf-8"))
    eq("V12 screen shows excluded keywords and the lists", (["렌트 서울"], ["별빛마트 렌트 가격"], ["별빛 법인카드", "별빛마트"]),
       (sc12["excluded_keywords"]["off_topic"], sc12["excluded_keywords"]["other_company"], sc12["not_brands"]))
    run(SK / "domain_alias.py", "apply", "--dict", v12 / "dict.json", "--add-not-brand", "별빛카드", "--add-off-topic", "re:^단기",
        "--store", v12, "--date", "2026-12-30")
    d12 = json.loads((v12 / "aio_dict_v2.json").read_text(encoding="utf-8"))
    eq("V12 apply adds not_brands / off_topic", (True, True), ("별빛카드" in d12["not_brands"], "re:^단기" in d12["off_topic"]))
    import zipfile
    zx = zipfile.ZipFile(v12 / "out" / "table.xlsx")
    wbx = zx.read("xl/workbook.xml").decode()
    sh1 = zx.read("xl/worksheets/sheet1.xml").decode()
    sh3 = zx.read("xl/worksheets/sheet3.xml").decode()
    eq("V12 first sheet is the Korean summary", True, ">요약<" in wbx or 'name="요약"' in wbx)
    eq("V12 summary: conclusion · key numbers · priorities · stored range", True,
       all(x in sh1 for x in ("1. 결론", "2. 핵심 지표", "3. 시사점 · 실행 우선순위", "저장일 2026-11-30", "별빛렌터카는", "P1")))
    eq("V12 summary: excluded keywords said", True, "모든 비율에서 뺐습니다" in sh1)
    eq("V12 evidence sheet: Korean headers and code values", (True, False), ("근거 ID" in sh3 and "자사" in sh3 and "인용" in sh3,
                                                                          ">owned<" in sh3 or ">citation<" in sh3))

    # ── registration + baseline (V02)
    store = tmp / "store"
    extra = (FX / "watch_extra.txt").read_text(encoding="utf-8").split()
    reg = ["register", "--store", store, "--name", "렌트 감시", "--gl", "kr", "--dict", tmp / "aio_dict.json", "--keywords", tmp / "out" / "aio_keywords.csv",
           "--top", "30", "--today", "2026-12-29", "--now", "2026-12-29 10:00"]
    for k in extra:
        reg += ["--add", " ".join([k])] if False else []
    reg += ["--add", "렌트 추천"]
    run(SK / "run_state.py", *reg)
    eq("V02 watchlist rows", 12, len(read_csv(store / "watchlist.csv")))
    out, _ = run(SK / "run_state.py", "start", "--store", store, "--today", "2026-12-29")
    eq("V02 first run id is baseline (A4)", True, "run_id: baseline" in out)
    feed(store, "baseline", "2026-12-29 10:05")
    out, _ = finish(store, "baseline", "2026-12-29 10:30")
    sb = summary_of(store, "baseline")
    eq("V02 baseline status", C["V02"]["expect"]["baseline_status"], sb["status"])
    eq("V02 baseline new", C["V02"]["expect"]["baseline_new"], sb["result"]["new_baseline"])
    base_sha = hashlib.sha256((store / "aio_snapshot_baseline.json").read_bytes()).hexdigest()

    # ── 2027-01
    je = C["V02"]["expect"]["jan"]
    feed(store, "2027-01", "2027-01-05 09:00")
    out, _ = finish(store, "2027-01", "2027-01-05 09:30")
    sj = summary_of(store, "2027-01")
    ftj = {r["keyword"]: r for r in read_csv(store / "aio_fulltext_2027-01.csv")}
    eq("V02 jan full text is this month's body", True, "대형사" in ftj["장기렌트 비교"]["body"] and ftj["장기렌트 비교"]["collected_at"].startswith("2027-01"))
    eq("V02 jan full text keeps no_snapshot / error rows", ("no_snapshot", "error"), (ftj["신차 렌트"]["state"], ftj["렌트 후기"]["state"]))
    eq("V02 snapshot keeps raw blocks", True, all("blocks" in o for o in json.loads((store / "aio_snapshot_2027-01.json").read_text(encoding="utf-8"))["observations"] if o["state"] == "aio_present"))
    r = sj["result"]
    for k in ("refreshed", "same", "regressed", "no_snapshot", "error", "comparable"):
        eq(f"V02 jan {k}", je[k], r[k])
    eq("V02 jan sample", je["sample"], r["same_set"]["sample"])
    eq("V02 jan events", je["events"], r["change_events"])
    eq("V02 jan changed keywords", je["changed_keywords"], r["changed_keywords"])
    eq("V02 jan confirmed", je["confirmed"], r["confirmed_events"])
    eq("V02 jan changes", sorted(je["changes"]), ch_keys(changes_of(store, "2027-01")))
    eq("V02 jan alerts", je["alerts"], [a["alert"] for a in r["alerts"]])
    eq("V02 jan aio rate valid", je["aio_rate_valid"], nd(sj["aio_rate_valid"]))
    eq("V02 jan compared with baseline, not first diagnosis (A4)", True,
       all(x["prev_run"] in ("baseline", "") for x in read_csv(latest(store, "aio_keywords_2027-01*.csv"))))
    eq("V02 jan sample line", True, "표본 부족" in out)
    nr = [x for x in changes_of(store, "2027-01") if x["change"] == "not_refreshed"]
    eq("V02 jan no_snapshot never counted as disappeared (D13)", True,
       not any(x["change"] == "aio_disappeared" and x["keyword"] == "신차 렌트" for x in changes_of(store, "2027-01")) and
       any(x["keyword"] == "신차 렌트" and x["freshness"] == "no_snapshot" for x in nr))

    # ── 2027-02
    fe = C["V03"]["expect"]
    feed(store, "2027-02", "2027-02-03 09:00")
    out, _ = finish(store, "2027-02", "2027-02-03 09:30")
    sf = summary_of(store, "2027-02")
    r = sf["result"]
    for k, kk in (("refreshed", "refreshed"), ("comparable", "comparable"), ("events", "change_events"), ("changed_keywords", "changed_keywords"),
                  ("confirmed", "confirmed_events")):
        eq(f"V03 feb {k}", fe[k], r[kk])
    eq("V03 feb sample", fe["sample"], r["same_set"]["sample"])
    chf = changes_of(store, "2027-02")
    eq("V03 feb changes", sorted(fe["changes"]), ch_keys(chf))
    eq("V03 feb reverted", fe["reverted"], [x["keyword"] for x in chf if "reverted" in x["note"]])
    eq("V03 same-set mention", fe["same_set_mention"], r["same_set"]["owner_mention"])
    eq("V03 same-set citation", fe["same_set_citation"], r["same_set"]["owner_citation"])
    eq("V03 same-set vw", fe["same_set_vw"], r["same_set"]["owner_mention_vw"])
    al = {}
    for a in r["alerts"]:
        al[a["alert"]] = al.get(a["alert"], 0) + 1
    for k, v in fe["alerts"].items():
        eq(f"V03 alerts {k}", v, al.get(k, 0))
    eq("V03 alert words", True, "우선 조치" in out and "수집 점검" in out)

    # ── 2027-04 (March skipped)
    ae = C["V04"]["expect"]
    feed(store, "2027-04", "2027-04-02 09:00")
    finish(store, "2027-04", "2027-04-02 09:30")
    sa = summary_of(store, "2027-04")
    r = sa["result"]
    eq("V04 refreshed", ae["refreshed"], r["refreshed"])
    eq("V04 sample", ae["sample"], r["same_set"]["sample"])
    eq("V04 events", ae["events"], r["change_events"])
    eq("V04 collection_check", ae["collection_check"], sum(1 for a in r["alerts"] if a["alert"] == "collection_check"))
    kwr = read_csv(latest(store, "aio_keywords_2027-04*.csv"))
    eq("V04 gap noted (A7)", ae["gap_note_keyword"], next((x["keyword"] for x in kwr if x["freshness"] == "refreshed"), None))
    gaps = [x for x in changes_of(store, "2027-04")]
    eq("V04 previous observation date kept", True, all(x["prev_collected_at"] for x in kwr if x["freshness"] == "refreshed"))

    # ── 2027-05 nothing refreshed (T8)
    feed(store, "2027-05", "2027-05-04 09:00")
    out, _ = finish(store, "2027-05", "2027-05-04 09:30")
    eq("V05 status", True, "status: no_new_snapshot" in out)
    eq("V05 no snapshot", False, (store / "aio_snapshot_2027-05.json").exists())
    eq("V05 full text written for the quiet month", 12, len(read_csv(store / "aio_fulltext_2027-05.csv")))
    fr5 = [x["freshness"] for x in read_csv(store / "aio_keywords_2027-05.csv")]
    eq("V05 run proof table: 12 rows, none refreshed", (12, 0), (len(fr5), fr5.count("refreshed")))
    ev5 = {r["evidence_id"] for r in read_csv(store / "aio_evidence_2027-05.csv")}
    ids5 = [i for x in read_csv(store / "aio_keywords_2027-05.csv") for i in x["evidence_ids"].split()]
    eq("V05 every evidence id in the table has its row", True, bool(ids5) and all(i in ev5 for i in ids5))
    rl = reply_lines(out)
    eq("V05 three lines + closing", 3, len([l for l in rl if not l.startswith("closing_line")]))
    eq("V05 wording", True, "갱신 0/12" in out and "변화 판단 불가" in out)
    eq("V05 run_log row", True, any(x["run_id"] == "2027-05" and x["status"] == "no_new_snapshot"
                                    for p in store.glob("run_log_*.csv") for x in read_csv(p)))

    # ── dictionary v2, 2027-06 stopped then resumed (T10 · D16)
    out, _ = run(SK / "domain_alias.py", "apply", "--dict", store / "aio_dict.json", "--approve-domain", "starlight-rent.example",
                 "--reason", "confirmed by the user", "--store", store, "--date", "2027-06-01")
    eq("V06 dict v2 written", True, (store / "aio_dict_v2.json").is_file() and (store / "dict_history_v2.csv").is_file())
    n1 = feed(store, "2027-06", "2027-06-02 09:00", stop=5)
    out, rc = finish(store, "2027-06", "2027-06-02 09:10", ok=(3,))
    eq("V06 partial exit", 3, rc)
    eq("V06 partial wording", True, "중단" in out and "같은 실행 ID" in out)
    eq("V06 baseline unchanged after partial", base_sha, hashlib.sha256((store / "aio_snapshot_baseline.json").read_bytes()).hexdigest())
    eq("V06 no snapshot after partial", False, (store / "aio_snapshot_2027-06.json").exists())
    out, _ = run(SK / "run_state.py", "start", "--store", store, "--today", "2027-06-03")
    eq("V06 resume same run id", True, "run_id: 2027-06" in out and "left 7" in out)
    n2 = feed(store, "2027-06", "2027-06-03 09:00")
    eq("V06 resume calls only the rest", 7, n2)
    out, _ = finish(store, "2027-06", "2027-06-03 09:30")
    s6 = summary_of(store, "2027-06")
    eq("V06 status", "ok", s6["status"])
    eq("V06 events", 0, s6["result"]["change_events"])
    eq("V06 dict recomputed", True, s6["result"]["dict_recomputed"])
    k4 = next(x for x in read_csv(latest(store, "aio_keywords_2027-06*.csv")) if x["keyword"] == "법인 렌트")
    eq("V06 K4 now cited with v2", "1", k4.get("cite:별빛렌터카"))
    eq("V06 no act alert from the dictionary", 0, sum(1 for a in s6["result"]["alerts"] if a["alert"] in ("act", "review")))
    eq("V06 baseline unchanged after full run", base_sha, hashlib.sha256((store / "aio_snapshot_baseline.json").read_bytes()).hexdigest())

    # ── 2027-07 every call fails
    feed(store, "2027-07", "2027-07-02 09:00")
    out, rc = finish(store, "2027-07", "2027-07-02 09:30", ok=(5,))
    eq("V07 exit", 5, rc)
    eq("V07 failed wording", True, "실행 실패" in out and "모두 오류" in out)
    eq("V07 trend file has every run", ["baseline", "2027-01", "2027-02", "2027-04", "2027-05", "2027-06"],
       [x["run_id"] for x in read_csv(latest(store, "aio_trend_2027-06*.csv"))])

    # ── V08 zero denominators
    z = tmp / "zero"
    zr = ["register", "--store", z, "--name", "zero", "--gl", "kr", "--dict", tmp / "aio_dict.json", "--today", "2026-12-29"]
    for k in json.loads((FX / "zero" / "baseline.json").read_text(encoding="utf-8")):
        zr += ["--add", k]
    run(SK / "run_state.py", *zr)
    feed(z, "baseline", "2026-12-29 11:00", src="zero")
    finish(z, "baseline", "2026-12-29 11:10")
    sz = summary_of(z, "baseline")
    ze = C["V08"]["expect"]
    eq("V08 aio rate", ze["aio_rate_valid"], nd(sz["aio_rate_valid"]))
    eq("V08 owner mention", ze["owner_mention_status"], sz["by_brand"][O]["mention"]["status"])
    eq("V08 owner mention valid", ze["owner_mention_valid"], nd(sz["by_brand"][O]["mention_valid"]))
    eq("V08 vw", ze["vw_status"], sz["by_brand"][O]["mention_vw"]["status"])
    eq("V08 share", ze["share_status"], sz["mention_share_status"])

    # ── V10 keyword list mode (no ai_overview · the serp baseline is the first diagnosis)
    lt = tmp / "list"
    lt.mkdir()
    out, _ = run(SK / "aio_parse.py", "list-input", "--text", "장기렌트 비교, 전기차 렌트\n렌트 보험 · 신차 렌트", "--text", "장기 렌트 비교 | 렌트 후기",
                 "-o", lt / "list_a.csv")
    eq("V10 list from text: separators split, space-variant duplicate dropped", ["장기렌트 비교", "전기차 렌트", "렌트 보험", "신차 렌트", "렌트 후기"],
       [r["keyword"] for r in read_csv(lt / "list_a.csv")])
    eq("V10 list estimate is serp only", True, "no ai_overview call" in out and "0.5 credits" in out)
    (lt / "in.csv").write_text("번호,키워드\n1,렌트 가격\n2,Running Shoes\n", encoding="utf-8")
    sys.path.insert(0, str(SK))
    from xlsx_lite import write_xlsx
    write_xlsx(str(lt / "in.xlsx"), [("s", [["keyword"], ["단기 렌트"], ["렌트 가격"]])])
    run(SK / "aio_parse.py", "list-input", "--file", lt / "in.csv", "--file", lt / "in.xlsx", "-o", lt / "list_b.csv")
    eq("V10 list from CSV (키워드 column) and xlsx, English lower-cased, duplicate dropped", ["렌트 가격", "running shoes", "단기 렌트"],
       [r["keyword"] for r in read_csv(lt / "list_b.csv")])
    out, _ = run(SK / "aio_parse.py", "list-input", "--text", ", ".join(f"키워드{i}" for i in range(55)), "-o", lt / "list_c.csv")
    eq("V10 cap 50: first 50 kept, the rest listed apart", (50, 5), (len(read_csv(lt / "list_c.csv")), len(read_csv(lt / "list_over_cap.csv"))))
    eq("V10 cap 50 said", True, "over_cap: 5" in out)
    _, rc = run(SK / "aio_parse.py", "list-input", "--text", " , ", "-o", lt / "list_d.csv", ok=(1,))
    eq("V10 empty list stops", 1, rc)
    lst = json.loads((FX / "list" / "baseline.json").read_text(encoding="utf-8"))
    (lt / "list.csv").write_text("keyword\n" + "".join(k + "\n" for k in lst), encoding="utf-8")
    ls = lt / "store"
    out, _ = run(SK / "run_state.py", "register", "--store", ls, "--name", "렌트 목록", "--gl", "kr", "--dict", tmp / "aio_dict.json",
                 "--list", lt / "list.csv", "--storage", "C", "--today", "2026-12-29")
    eq("V10 register: list order kept, no volume", ([*lst], [""] * 6), ([r["keyword"] for r in read_csv(ls / "watchlist.csv")],
                                                                     [r["volume"] for r in read_csv(ls / "watchlist.csv")]))
    eq("V10 register estimate: first diagnosis = baseline, 0.6", True, "keyword list mode" in out and "0.6 credits" in out and "no ai_overview" in out)
    eq("V10 watch mode", "list", json.loads((ls / "aio_watch.json").read_text(encoding="utf-8"))["mode"])
    feed(ls, "baseline", "2026-12-29 12:00", src="list")
    out, _ = finish(ls, "baseline", "2026-12-29 12:30")
    sl = summary_of(ls, "baseline")
    eq("V10 list rate n/N (all listed, no_snapshot and error included)", [3, 6], nd(sl["aio_rate_list"]))
    eq("V10 valid-screen rate n/valid", [3, 4], nd(sl["aio_rate_valid"]))
    eq("V10 owner mention over AIOs", [2, 3], nd(sl["by_brand"][O]["mention"]))
    eq("V10 list diagnosis line", True, "목록 6개 중 AI 개요 있음 3개" in out and "저장 화면 있는 4개 중 3개" in out and "목록 6개 중 2" in out)
    eq("V10 no 'baseline saved' line", False, "기준선 저장 완료" in out)
    eq("V10 volume blank in the keyword table", True, all(x["volume"] == "" for x in read_csv(ls / "aio_keywords_baseline.csv")))
    tr = read_csv(ls / "aio_trend_baseline.csv")[-1]
    eq("V10 trend list columns", ("3", "6"), (tr["aio_list_n"], tr["aio_list_d"]))
    eq("V10 full text for every listed keyword", 6, len(read_csv(ls / "aio_fulltext_baseline.csv")))
    out, rc = run(SK / "run_state.py", "start", "--store", ls, "--today", "2026-12-30", ok=(12,))
    eq("V10 same month after the list diagnosis: no second call", 12, rc)
    out, _ = run(SK / "run_state.py", "start", "--store", ls, "--today", "2027-01-05")
    eq("V10 next month runs", True, "run_id: 2027-01" in out)
    run(SK / "domain_alias.py", "screen", "--dict", ls / "aio_dict.json", "--obs", ls / "aio_snapshot_baseline.json", "--keywords",
        ls / "aio_keywords_baseline.csv", "--list-mode", "-o", lt / "screen.json")
    sc = json.loads((lt / "screen.json").read_text(encoding="utf-8"))
    eq("V10 screen: the watch section is the user's list, in order", ([*lst], "user_list"),
       ([c["keyword"] for c in sc["watch_candidates"]], sc["watch_source"]))
    run(SK / "domain_alias.py", "screen", "--dict", tmp / "aio_dict.json", "--obs", tmp / "obs.json", "--keywords", tmp / "out" / "aio_keywords.csv",
        "--exclude", lt / "list.csv", "-o", lt / "screen_seed.json")
    ss_ = json.loads((lt / "screen_seed.json").read_text(encoding="utf-8"))
    eq("V10 seed + list: seed proposes only keywords not in the list", (False, "seed_new_keywords"),
       (any(c["keyword"] in lst for c in ss_["watch_candidates"]), ss_["watch_source"]))
    import aio_diff as ADF
    eq("V10 core keywords without volume = first 20% of the list", {"a", "b"},
       ADF.core_keywords([{"keyword": k, "volume": None} for k in "abcdefghij"]))

    # ── V09 serp states
    sys.path.insert(0, str(SK))
    import aio_parse as AP
    blk = [{"type": "ai_overview", "text_blocks": [{"type": "paragraph", "snippet": "x"}], "references": []}]
    st = {"aio_present": AP.serp_state({"result": "OK", "collected_at": "2026-12-01T00:00:00Z"}, blk),
          "empty_with_date": AP.serp_state({"result": "OK", "collected_at": "2026-12-01T00:00:00Z"}, []),
          "no_collected_at": AP.serp_state({"result": "OK"}, []),
          "null_collected_at": AP.serp_state({"result": "OK", "collected_at": None}, []),
          "failed": AP.serp_state({"result": "FAILED", "reason": "Internal Server Error"}, [])}
    for k, v in C["V09"]["expect"].items():
        eq(f"V09 {k}", v, st[k])

    # ── every column written to a CSV is described in columns.json (the one source of the guide, the headers and metrics-schema)
    import columns as CL
    fmap = {"aio_keywords": "aio_keywords", "aio_evidence": "aio_evidence", "aio_owned_urls": "aio_owned_urls", "aio_domains": "aio_domains",
            "aio_changes": "aio_changes", "aio_fulltext": "aio_fulltext", "aio_references": "aio_references", "aio_trend": "aio_trend", "run_log": "run_log", "dict_history": "dict_history"}
    missing = set()
    for p in list(store.glob("*.csv")) + list((tmp / "out").glob("*.csv")):
        f = next((v for k, v in fmap.items() if p.name.startswith(k)), None)
        if not f:
            continue
        with open(p, encoding="utf-8") as fh:
            cols = next(csv.reader(fh), [])
        missing |= {f"{f}.{c}" for c in cols if CL.entry(f, c)[0] is None}
    eq("every output column is in columns.json", [], sorted(missing))
    known = {v["value"] for vals in CL.COL["codes"].values() for v in vals}
    seen = set()
    for p in store.glob("*.csv"):
        if p.name.startswith("dict_history"):
            continue
        for x in read_csv(p):
            for c in ("state", "freshness", "party", "kind", "link_type", "change", "confidence"):
                if x.get(c):
                    seen.add(x[c])
            if p.name.startswith(("run_log", "aio_trend")) and x.get("status"):
                seen.add(x["status"])
    eq("every code value written has its meaning in columns.json", [], sorted(seen - known))
    for md, lang in ((ROOT / "references" / "metrics-schema.md", "en"), (ROOT / "kr" / "references" / "metrics-schema.md", "ko")):
        eq(f"{md.parent.parent.name}/metrics-schema.md carries the generated column section ({lang})", True, CL.md(lang) in md.read_text(encoding="utf-8"))

    # ── output codes are English (state · freshness · change · confidence · party · alert)
    codes = set()
    for p in store.glob("aio_*_2027-0*.csv"):
        for x in read_csv(p):
            for c in ("state", "freshness", "change", "confidence", "party", "link_type", "kind", "status"):
                if x.get(c):
                    codes.add(x[c])
    eq("codes are English", True, all(re.fullmatch(r"[a-z_]+", c) for c in codes))

    shutil.rmtree(tmp, ignore_errors=True)
    print(f"selftest: {checks - len(fails)}/{checks} passed")
    for f in fails:
        print("  ✗", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
