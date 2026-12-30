#!/usr/bin/env python3
"""selftest.py · lm-campaign-before-after function test (no MCP calls, no credits).

    python3 tests/selftest.py                    # virtual test set in tests/testset (what the repository keeps)
    python3 tests/selftest.py --testset <dir>    # another test set in the same layout (e.g. a local one that must not be
                                                 # committed) · compares every number in its expected/*.csv

What it checks
  1. SKILL.md (English and kr/) exists, has no template holes, and the protocol fields are in every call example
  2. every virtual case: plan_queries → before_after → numbers equal the independent oracle (expected/*.csv)
     · integers exactly, ratios to 4 decimals · status codes mapped (oracle new/gate → new_entry/low_base)
  3. decisions: proceed · ask_user (no date, someone can answer — never dated from the data) · estimated month only when
     nobody can answer · spike_check · not_judgeable (no post month in the data yet — the plan stops before any call)
     · the event month outside the post window unless it started on the 1st · provisional post window · reply lines
     (first_line · table_title · confirm_line · multi_event_line) · retry of an unreturned product with another spelling
     · past-years windows as long as this year's post window (provisional 1/3 → one month a year earlier too)
  4. trend_finder paging (sort date asc, window from base-1, next page from the last recorded day) and relevance counts
  5. output values are English codes (no Hangul outside keyword/summary columns)
  6. same input → same bytes (csv and xlsx)
  7. fixtures carry no data-API host or source field (repository pre-commit blocks the host string)
  8. the customer table (report.csv) carries no internal values: no English codes, no decimal ratios, no gate
  9. table.xlsx: first sheet 요약 (결론 · 비교한 달 · 잠정/추정 · 시사점), Korean headers on every sheet, no internal codes,
     a line chart on the monthly trend sheet · an engine swing that pulls the total is named (V15)
"""
import argparse, csv, hashlib, json, os, pathlib, re, shutil, subprocess, sys

TESTS = pathlib.Path(__file__).resolve().parent
SKILL = TESTS.parent
SCRIPTS = SKILL / "scripts"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
MAP = {"new": "new_entry", "gate": "low_base", "ok": "ok", "na": "na"}
CODE_COLS = {"before_after.csv": ["role", "match_status", "lift_status", "yoy_status", "seasonal_flag", "judge_basis",
                                  "post_status", "base_basis", "missing_reason", "label", "lift_status_gg", "lift_status_nv"],
             "spikes.csv": ["role", "pattern", "recent_12m", "label"],
             "month_check.csv": ["role", "label"],
             "matching.csv": ["role", "match_status"],
             "monthly.csv": ["role", "missing_reason", "window", "campaign", "label"],
             "issues.csv": ["relevance", "matched_on", "timing", "label"]}
HANGUL = re.compile(r"[가-힣]")

fails, passes = [], 0


def ok(cond, msg):
    global passes
    if cond:
        passes += 1
    else:
        fails.append(msg)
        print("  ✗", msg)


def run(script, *args, expect=(0,)):
    p = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True, env=ENV)
    if p.returncode not in expect:
        print(p.stdout, p.stderr)
        fails.append(f"{script} {' '.join(map(str, args))[:80]} → exit {p.returncode}")
    return p


def read(p):
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def same(e, g):
    if e == g:
        return True
    try:
        return abs(float(e) - float(g)) < 5e-5
    except (TypeError, ValueError):
        return MAP.get(e, e) == g


def compare(case_id, exp_path, outdir):
    name = exp_path.name
    exp = read(exp_path)
    if "_detect" in name:
        got = read(outdir / "spikes.csv")
        gk = {(r["keyword"], r["spike_month"]): r for r in got}
        ok(len(got) == len(exp), f"{case_id} {name}: {len(exp)} spike rows expected, got {len(got)}")
        for r in exp:
            g = gk.get((r["keyword"], r["spike_month"]))
            ok(g is not None, f"{case_id} {name}: spike {r['keyword']} {r['spike_month']} missing")
            if g:
                for c in ("value", "median_prev12", "ratio"):
                    ok(same(r[c], g[c]), f"{case_id} {name}: {r['keyword']} {c} {r[c]} ≠ {g[c]}")
        return len(exp)
    got = read(outdir / ("month_check.csv" if "_month" in name else "before_after.csv"))
    gk = {r["keyword"]: r for r in got}
    n = 0
    for r in exp:
        g = gk.get(r["keyword"])
        ok(g is not None, f"{case_id} {name}: row {r['keyword']} missing")
        if not g:
            continue
        for c, v in r.items():
            if c == "keyword":
                continue
            n += 1
            ok(same(v, g.get(c)), f"{case_id} {name}: {r['keyword']} {c} {v} ≠ {g.get(c)}")
    return n


def check_codes(outdir, case_id):
    for fname, cols in CODE_COLS.items():
        p = outdir / fname
        if not p.exists():
            continue
        for r in read(p):
            for c in cols:
                v = r.get(c) or ""
                ok(not HANGUL.search(v), f"{case_id} {fname}: {c} has a non-code value '{v}'")


def static_checks():
    print("▶ documents")
    for gone in ("scripts/follow_up.py", "references/schedule-prompt-template.md", "references/platform-schedules.md"):
        ok(not (SKILL / gone).exists(), f"{gone}: follow-up tracking was removed in 1.1.0")
    for md in (SKILL / "SKILL.md", SKILL / "kr" / "SKILL.md"):
        ok(md.exists(), f"{md} missing")
        if not md.exists():
            continue
        body = md.read_text(encoding="utf-8")
        ok("⬜" not in body and "<skill-name>" not in body, f"{md.name}: template holes left")
        for w in ("is_skills", "skill_desc", "user_query", "mcp_cache.py lookup", "mcp_cache.py store"):
            ok(w in body, f"{md.relative_to(SKILL)}: '{w}' not found")
        blocks = re.findall(r"```json\n(.*?)```", body, re.S)
        calls = [b for b in blocks if '"gl"' in b]
        ok(len(calls) >= 2, f"{md.relative_to(SKILL)}: fewer than 2 call examples")
        for b in calls:
            ok('"is_skills": true' in b and "skill_desc" in b and "user_query" in b,
               f"{md.relative_to(SKILL)}: a call example lacks is_skills/skill_desc/user_query")
    kit = SCRIPTS / "mcp_cache.py"
    ok(kit.exists(), "scripts/mcp_cache.py missing")
    print("▶ fixtures carry no data-API host")
    host = "ascent" + "lab.io"
    for p in sorted((TESTS / "testset" / "fixtures").glob("*.json")):
        t = p.read_text(encoding="utf-8")
        ok(host not in t and '"source"' not in t, f"{p.name}: data-API host or source field present")


def run_cases(ts: pathlib.Path, work: pathlib.Path, virtual: bool):
    spec = json.loads((ts / "cases.json").read_text(encoding="utf-8"))
    today = spec.get("today", "2026-12-28")
    total = 0
    for c in spec["cases"]:
        d = work / c["id"]
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
        if "plan" not in c:
            continue
        print(f"▶ {c['id']} · {c.get('title', '')}")
        ck = c.get("checks", {})
        pe = c.get("plan_exit", 0)
        pq = run("plan_queries.py", *c["plan"], "--today", today, "-o", d / "plan.json", expect=(pe,))
        if pe:
            ok(f"decision: {ck.get('plan_decision')}" in pq.stdout and "estimate:" not in pq.stdout,
               f"{c['id']}: the plan must stop with {ck.get('plan_decision')} before any estimate or call")
            continue
        plan = json.loads((d / "plan.json").read_text(encoding="utf-8"))
        if "issue_window" in ck:
            ok(plan["issue"]["status"] == ck["issue_window"], f"{c['id']}: issue_window {plan['issue']['status']} ≠ {ck['issue_window']}")
        ok("estimate:" in pq.stdout, f"{c['id']}: no estimate line")
        fixture = ts / c["fixture"]
        if c.get("retry"):
            # STEP 3.5: first run → unreturned → retry plan (one call) → merge with the retry part last → rerun
            r1 = run("before_after.py", fixture, "--plan", d / "plan.json", "--queried-at", today, "--outdir", d / "out1")
            ok("retry_needed" in r1.stdout, f"{c['id']}: an unreturned product must ask for the retry step")
            rv = run("retry_variants.py", "plan", "--plan", d / "plan.json", "--matching", d / "out1" / "matching.csv",
                     "--add", json.dumps(c["retry"]["add"], ensure_ascii=False))
            pr = json.loads((d / "params_r1.json").read_text(encoding="utf-8"))
            want = [v for vs in c["retry"]["add"].values() for v in vs]
            ok(all(w in pr["keywords"] for w in want) and len(pr["keywords"]) <= 3 * len(c["retry"]["add"]),
               f"{c['id']}: retry batch {pr['keywords']}")
            again = run("retry_variants.py", "plan", "--plan", d / "plan.json", "--matching", d / "out1" / "matching.csv")
            ok("already retried" in again.stdout, f"{c['id']}: a second retry must be refused (one per question)")
            run("merge_responses.py", fixture, ts / c["retry"]["fixture"], "--request", d / "plan.json", "-o", d / "merged.json")
            fixture = d / "merged.json"
            plan = json.loads((d / "plan.json").read_text(encoding="utf-8"))
        args = [fixture, "--plan", d / "plan.json", "--queried-at", today, "--outdir", d / "out", "--xlsx"]
        ba_run = run("before_after.py", *args)
        summ = json.loads((d / "out" / "summary.json").read_text(encoding="utf-8"))
        for k in ("decision", "base_month", "base_basis", "post_status", "base_estimated", "marks_in_post"):
            if k in ck:
                ok(summ.get(k) == ck[k], f"{c['id']}: {k} {summ.get(k)} ≠ {ck[k]}")
        for k, v in ck.get("reply", {}).items():
            ok((summ.get("reply") or {}).get(k) == v and f"{k}: {v}" in ba_run.stdout, f"{c['id']}: reply {k} {(summ.get('reply') or {}).get(k)!r}")
        if summ.get("decision") in ("proceed", "spike_check"):
            ok("first_line: " in ba_run.stdout and "reply_files: " in ba_run.stdout, f"{c['id']}: first_line / reply_files missing")
            ok("closing_line" not in ba_run.stdout and "예약" not in ba_run.stdout, f"{c['id']}: no follow-up offer any more")
            rf = next(l.split(": ", 1)[1] for l in ba_run.stdout.splitlines() if l.startswith("reply_files: ")).split(" | ")
            ok(all(pathlib.Path(x).is_absolute() for x in rf), f"{c['id']}: reply_files must be full paths")
            if summ.get("post_status", "").startswith("provisional"):
                ok("confirm_line: " in ba_run.stdout and "table_header_mark: " in ba_run.stdout, f"{c['id']}: provisional needs confirm_line and table_header_mark")
            check_report(d / "out", c["id"])
            check_book(d / "out", c["id"], ck)
            if ck.get("report_header_contains"):
                with open(d / "out" / "report.csv", encoding="utf-8-sig") as f:
                    hdr = next(csv.reader(f))
                ok(ck["report_header_contains"] in hdr, f"{c['id']}: report header must name the compared months: {hdr}")
        # oracle tables · the expected base month may differ from the decision (e.g. V03 asks first)
        for e in c.get("expected", []):
            ep = ts / e
            m = re.search(r"_base(\d{4}-\d{2})", ep.name)
            outd = d / "out"
            if m and (m.group(1) != summ.get("base_month") or summ.get("decision") == "ask_user"):
                outd = d / f"out_{m.group(1)}"
                run("before_after.py", fixture, "--plan", d / "plan.json", "--base", m.group(1),
                    "--base-basis", "user_confirmed", "--queried-at", today, "--outdir", outd)
            mm = re.search(r"_month(\d{4}-\d{2})", ep.name)
            if mm and summ.get("month_check") != mm.group(1):
                outd = d / f"out_m{mm.group(1)}"
                run("before_after.py", fixture, "--plan", d / "plan.json", "--month", mm.group(1),
                    "--queried-at", today, "--outdir", outd)
            total += compare(c["id"], ep, outd)
        ba = {r["keyword"]: r for r in read(d / "out" / "before_after.csv")}
        for want in ck.get("rows", []):
            g = ba.get(want["keyword"])
            ok(g is not None, f"{c['id']}: row {want['keyword']} missing")
            for k, v in want.items():
                if g and k != "keyword":
                    ok(g.get(k) == v, f"{c['id']}: {want['keyword']} {k} '{g.get(k)}' ≠ '{v}'")
        if c.get("issues"):
            pages = [ts / p for p in c["issues"]]
            run("issue_filter.py", "page", "--plan", d / "plan.json", "-o", d / "params_tf_1.json")
            p1 = json.loads((d / "params_tf_1.json").read_text(encoding="utf-8"))
            ok(p1["sort"] == "date" and p1["order"] == "asc" and p1["limit"] == 100, f"{c['id']}: page params {p1}")
            n = 1
            while n < 3:
                r = run("issue_filter.py", "page", "--plan", d / "plan.json", "--after", *pages[:n], "-o",
                        d / f"params_tf_{n + 1}.json", expect=(0, 10))
                if r.returncode == 10:
                    break
                n += 1
            if "pages" in ck:
                ok(n == ck["pages"], f"{c['id']}: pages {n} ≠ {ck['pages']}")
            run("issue_filter.py", "filter", *pages[:n], "--plan", d / "plan.json", "-o", d / "out" / "issues.csv")
            rows = read(d / "out" / "issues.csv")
            cnt = {}
            for r in rows:
                cnt[r["relevance"]] = cnt.get(r["relevance"], 0) + 1
            cnt["brand_related_in_window"] = sum(1 for r in rows if r["relevance"] == "brand_related" and r["timing"] == "in_window")
            for k, v in ck.get("issue_counts", {}).items():
                ok(cnt.get(k, 0) == v, f"{c['id']}: issues {k} {cnt.get(k, 0)} ≠ {v}")
        if plan["issue"]["status"] == "out_of_range":
            r = run("issue_filter.py", "page", "--plan", d / "plan.json", "-o", d / "params_tf_1.json", expect=(3,))
            ok(r.returncode == 3 and not (d / "params_tf_1.json").exists(), f"{c['id']}: out-of-range must not plan a call")
        check_codes(d / "out", c["id"])
        if virtual:
            a = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (d / "out").glob("*") if p.suffix in (".csv", ".xlsx")}
            run("before_after.py", *args[:-3], "--outdir", d / "out2", "--xlsx")
            b = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (d / "out2").glob("*") if p.suffix in (".csv", ".xlsx")}
            ok(all(a[k] == b.get(k) for k in a if k != "issues.csv"), f"{c['id']}: output differs on a second run")
    return total


def read_book(path):
    """Every sheet of an xlsx as {name: [[text, …], …]} (inline strings and numbers; the writer is xlsx_lite)."""
    import zipfile, html
    z = zipfile.ZipFile(path)
    names = re.findall(r'<sheet name="([^"]+)"', z.read("xl/workbook.xml").decode())
    book = {}
    for i, n in enumerate(names, 1):
        x = z.read(f"xl/worksheets/sheet{i}.xml").decode()
        rows = []
        for r in re.findall(r"<row[^>]*>(.*?)</row>", x, re.S):
            rows.append([html.unescape(re.sub(r"<[^>]+>", "", c)) for c in re.findall(r"<c [^>]*>(.*?)</c>", r, re.S)])
        book[html.unescape(n)] = rows
    book["_charts"] = [n for n in z.namelist() if n.startswith("xl/charts/")]
    return book


INTERNAL = ("low_base", "new_entry", "judge_basis", "lift_status", "seasonal_flag", "brand_category", "actual_data", "provisional_",
            "cba-table", "extra_return", "unreturned", "no_total", "spike_month", "combo_entry")


def check_book(outdir, case_id, ck):
    """table.xlsx is for the customer: Summary first, Korean headers, no internal codes, a trend chart."""
    p = outdir / "table.xlsx"
    ok(p.exists(), f"{case_id}: table.xlsx missing")
    if not p.exists():
        return
    book = read_book(p)
    names = [n for n in book if n != "_charts"]
    ok(names[0] == "요약", f"{case_id}: first sheet must be 요약, got {names[:3]}")
    for want in ck.get("xlsx_sheets", []):
        ok(want in names, f"{case_id}: sheet {want} missing ({names})")
    ok("before_after" not in names and "info" not in names, f"{case_id}: English code sheets must not be in the workbook ({names})")
    for n in names:
        head = " ".join(book[n][0]) if book[n] else ""
        ok(HANGUL.search(head) is not None, f"{case_id}: sheet {n} header is not Korean: {head[:60]}")
        body = " ".join(" ".join(r) for r in book[n])
        for bad in INTERNAL:
            ok(bad not in body, f"{case_id}: sheet {n} shows the internal value '{bad}'")
    if "월별 추이" in names:
        ok(len(book["_charts"]) == 1, f"{case_id}: the monthly trend sheet must carry one chart")
    summ = " ".join(" ".join(r) for r in book["요약"])
    for want in ck.get("summary_contains", []):
        ok(want in summ, f"{case_id}: 요약 lacks «{want}»")
    ok("결론" in summ and "비교한 달" in summ and "시사점" in summ, f"{case_id}: 요약 needs 결론 · 비교한 달 · 시사점")


def check_report(outdir, case_id):
    """The customer table: the user's words, whole numbers and percentages — no codes, no 4-decimal ratios, no gate."""
    p = outdir / "report.csv"
    ok(p.exists(), f"{case_id}: report.csv missing")
    if not p.exists():
        return
    with open(p, encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    ok(rows and rows[0][0] == "키워드", f"{case_id}: report.csv header must be in the user's language")
    body = " ".join(" ".join(r) for r in rows[1:])
    for bad in ("low_base", "new_entry", "judge_basis", "gate", "seasonal_flag", "brand_category", "actual_data", "provisional_"):
        ok(bad not in body, f"{case_id}: report.csv shows the internal value '{bad}'")
    ok(not re.search(r"(?<![\d.])-?0\.\d{3,}", body), f"{case_id}: report.csv shows a decimal ratio")
    ok("효과" not in " ".join(rows[0]), f"{case_id}: the table must not be titled as an effect")


def misc(work):
    print("▶ inputs")
    d = work / "misc"
    d.mkdir(parents=True, exist_ok=True)
    r = run("plan_queries.py", "--gl", "kr", "-o", d / "p.json", expect=(1,))
    ok(r.returncode == 1 and "missing_input" in (r.stderr + r.stdout), "no brand and no keyword must stop with missing_input")
    run("plan_queries.py", "--brand", "하늘사이다", "--base", "2026-08-17", "--today", "2026-12-28", "-o", d / "p.json")
    p = json.loads((d / "p.json").read_text(encoding="utf-8"))
    ok(p["base_month"] == "2026-08" and p["base_straddle"] is True, "a mid-month date must mark base_straddle")
    ok(p["estimate"]["lima"] == [4, 10], f"estimate lima {p['estimate']['lima']} ≠ [4, 10] (retry included in the upper bound)")
    ok(p["post_start"] == "2026-09" and p["event_month_separate"] is True, "a mid-month start must keep the event month out of post")
    run("plan_queries.py", "--brand", "하늘사이다", "--base", "2026-08-01", "--today", "2026-12-28", "-o", d / "p1.json")
    p1 = json.loads((d / "p1.json").read_text(encoding="utf-8"))
    ok(p1["post_start"] == "2026-08" and p1["event_month_separate"] is False, "a start on the 1st puts the event month in post")
    r = run("plan_queries.py", "--brand", "하늘사이다", "--base", "2026-11-20", "--today", "2026-12-28", "-o", d / "p5.json", expect=(5,))
    ok(r.returncode == 5 and "not_judgeable" in r.stdout, "post month 2026-12 with data to 2026-11 must stop as not_judgeable")
    r = run("plan_queries.py", "--brand", "하늘사이다", "--base", "2026-06-20", "--extra-event", "2026-06-01:preview",
            "--today", "2026-12-28", "-o", d / "p6.json", expect=(1,))
    ok(r.returncode == 1 and "base_not_earliest" in (r.stderr + r.stdout), "--base must be the earliest of several event dates")
    ok(json.loads((d / "params_kw.json").read_text(encoding="utf-8")) == {"data_type": "ads_info", "gl": "kr", "keywords": ["하늘사이다"]},
       "params_kw.json must hold keywords · gl · data_type only")
    # a busy seed: 100 issues on one day → page 2 must not repeat page 1; it jumps to the base month's first day
    dense = d / "dense.json"
    dense.write_text(json.dumps([{"keyword": f"x{i}", "recorded_at": "2026-07-01 20:00:00"} for i in range(100)]), encoding="utf-8")
    run("issue_filter.py", "page", "--plan", d / "p.json", "-o", d / "tf1.json")
    r = run("issue_filter.py", "page", "--plan", d / "p.json", "--after", dense, "-o", d / "tf2.json")
    p1 = json.loads((d / "tf1.json").read_text(encoding="utf-8"))
    p2 = json.loads((d / "tf2.json").read_text(encoding="utf-8"))
    ok(p1["period_days"] == 181 and p2["period_days"] == 150 and "dense_day" in r.stdout,
       f"dense day: page 2 must start 2026-08-01 (period_days 150), got {p2['period_days']}")
    dense2 = d / "dense2.json"
    dense2.write_text(json.dumps([{"keyword": f"y{i}", "recorded_at": f"2026-08-0{5 + i % 2} 20:00:00"} for i in range(100)]), encoding="utf-8")
    r = run("issue_filter.py", "page", "--plan", d / "p.json", "--after", dense2, "-o", d / "tf2b.json", expect=(10,))
    ok(r.returncode == 10, "a dense day already past the next window month must stop paging (no one-day pages)")
    # trend_finder cache: the kit mcp_cache.py stays unchanged; tf_cache.py adds the tool name
    env = dict(ENV, HOME=str(d), LIMA_SESSION_ID="selftest")
    for k in ("CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_REMOTE_SESSION_ID"):
        env.pop(k, None)
    pg = TESTS / "testset" / "fixtures" / "v04_tf_page2.json"
    (d / "tfp.json").write_text(json.dumps({"keyword": "하늘사이다", "gl": "kr", "period_days": 10, "limit": 100,
                                            "sort": "date", "order": "asc"}), encoding="utf-8")
    codes = []
    for args in (["lookup", "--params-file", d / "tfp.json", "--out", d / "tfo.json"],
                 ["store", "--params-file", d / "tfp.json", "--file", pg, "--expect", "3"],
                 ["lookup", "--params-file", d / "tfp.json", "--out", d / "tfo.json"]):
        codes.append(subprocess.run([sys.executable, str(SCRIPTS / "tf_cache.py"), *map(str, args)], capture_output=True,
                                    text=True, env=env).returncode)
    ok(codes == [2, 0, 0] and (d / "tfo.json").read_bytes() == pg.read_bytes(), f"tf_cache miss/store/hit {codes}")
    # reply lines in English and Japanese (V07: provisional 1/3) from the outputs the cases left in the work folder
    for lang, want in (("en", "provisional (1/3 months)"), ("ja", "暫定（1/3か月）")):
        r = run("before_after.py", TESTS / "testset" / "fixtures" / "v02_soda.json", "--plan", work / "V07" / "plan.json",
                "--queried-at", "2026-12-28", "--outdir", d / f"v07_{lang}", "--lang", lang, "--xlsx")
        ok(f"table_header_mark: {want}" in r.stdout and "confirm_line: " in r.stdout, f"V07 {lang}: reply lines")
        first = {"en": "Summary", "ja": "要約"}[lang]
        bk = read_book(d / f"v07_{lang}" / "table.xlsx")
        ok(next(iter(bk)) == first and len(bk["_charts"]) == 1, f"V07 {lang}: workbook starts with {first} and has a chart")
    # --notes: the reply's own sentences go into the Summary sheet
    nf = d / "notes.txt"
    nf.write_text("- 보고서 문장 하나\n- 시사점 둘\n", encoding="utf-8")
    run("before_after.py", TESTS / "testset" / "fixtures" / "v02_soda.json", "--plan", work / "V07" / "plan.json",
        "--queried-at", "2026-12-28", "--outdir", d / "v07_notes", "--xlsx", "--notes", nf)
    summ = " ".join(" ".join(r) for r in read_book(d / "v07_notes" / "table.xlsx")["요약"])
    ok("답에서 옮긴 문장" in summ and "보고서 문장 하나" in summ and "시사점 둘" in summ, "--notes lines must appear in 요약")
    # runtime not_judgeable: a confirmed date whose first post month is past the data
    r = run("before_after.py", TESTS / "testset" / "fixtures" / "v02_soda.json", "--plan", work / "V07" / "plan.json",
            "--base", "2026-11-05", "--base-basis", "user_confirmed", "--outdir", d / "nj")
    ok("decision: not_judgeable" in r.stdout and "not_judgeable_line: " in r.stdout, "post window with no month in the data → not_judgeable")
    # work folder: $WORKDIR wins (cloud hosts without it fall back to their outputs folder, else the current folder)
    r = subprocess.run([sys.executable, str(SCRIPTS / "workdir.py"), "--stamp", "20261228-0900"], capture_output=True,
                       text=True, env=dict(ENV, WORKDIR=str(d / "wd")))
    ok(r.stdout.strip() == str((d / "wd" / "cba_work" / "20261228-0900").resolve()) and (d / "wd" / "cba_work" / "20261228-0900").is_dir(),
       f"workdir under $WORKDIR: {r.stdout.strip()!r}")
    empty = d / "empty.json"
    empty.write_text(json.dumps({"data": [{"keyword": "없는말", "monthly_volume": []}]}), encoding="utf-8")
    r = run("before_after.py", empty, "--plan", d / "p.json", "--outdir", d / "eout", expect=(4,))
    ok(r.returncode == 4 and "empty_data" in r.stdout, "an empty response must stop with empty_data")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--testset", help="a test set folder with cases.json · fixtures · expected (same layout)")
    ap.add_argument("--work", default=None, help="work folder (default: tests/_work, deleted at the end)")
    a = ap.parse_args()
    work = pathlib.Path(a.work) if a.work else TESTS / "_work"
    work.mkdir(parents=True, exist_ok=True)
    try:
        if a.testset:
            n = run_cases(pathlib.Path(a.testset), work, virtual=False)
        else:
            static_checks()
            n = run_cases(TESTS / "testset", work, virtual=True)
            misc(work)
    finally:
        if not a.work:
            shutil.rmtree(work, ignore_errors=True)
    print(f"\n{'✓' if not fails else '✗'} checks {passes} passed · {len(fails)} failed · oracle values compared {n}")
    return 1 if fails else 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
