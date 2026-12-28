#!/usr/bin/env python3
"""selftest.py · lm-campaign-before-after function test (no MCP calls, no credits).

    python3 tests/selftest.py                    # virtual test set in tests/testset (what the repository keeps)
    python3 tests/selftest.py --testset <dir>    # another test set in the same layout (e.g. a local one that must not be
                                                 # committed) · compares every number in its expected/*.csv

What it checks
  1. SKILL.md (English and kr/) exists, has no template holes, and the protocol fields are in every call example
  2. every virtual case: plan_queries → before_after → numbers equal the independent oracle (expected/*.csv)
     · integers exactly, ratios to 4 decimals · status codes mapped (oracle new/gate → new_entry/low_base)
  3. decisions: proceed · ask_user · spike_check, estimated base month and basis, provisional post window
  4. trend_finder paging (sort date asc, window from base-1, next page from the last recorded day) and relevance counts
  5. output values are English codes (no Hangul outside keyword/summary columns)
  6. same input → same bytes (csv and xlsx)
  7. fixtures carry no data-API host or source field (repository pre-commit blocks the host string)
  8. follow-up tracking (F cases): 1/3 → 2/3 → 3/3 with the numbers of each step equal to the oracle, the conclusion change
     per keyword, the issue window of a regular run (new months only), a new state file per run (none edited), stop at 3/3;
     no new month → one probe call, no state, one run_log line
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
        if "plan" not in c or c.get("mode") == "follow_up":
            continue
        print(f"▶ {c['id']} · {c.get('title', '')}")
        pq = run("plan_queries.py", *c["plan"], "--today", today, "-o", d / "plan.json")
        plan = json.loads((d / "plan.json").read_text(encoding="utf-8"))
        ck = c.get("checks", {})
        if "issue_window" in ck:
            ok(plan["issue"]["status"] == ck["issue_window"], f"{c['id']}: issue_window {plan['issue']['status']} ≠ {ck['issue_window']}")
        ok("estimate:" in pq.stdout, f"{c['id']}: no estimate line")
        args = [ts / c["fixture"], "--plan", d / "plan.json", "--queried-at", today, "--outdir", d / "out", "--xlsx"]
        run("before_after.py", *args)
        summ = json.loads((d / "out" / "summary.json").read_text(encoding="utf-8"))
        for k in ("decision", "base_month", "base_basis", "post_status"):
            if k in ck:
                ok(summ.get(k) == ck[k], f"{c['id']}: {k} {summ.get(k)} ≠ {ck[k]}")
        # oracle tables · the expected base month may differ from the decision (e.g. V03 asks first)
        for e in c.get("expected", []):
            ep = ts / e
            m = re.search(r"_base(\d{4}-\d{2})", ep.name)
            outd = d / "out"
            if m and m.group(1) != summ.get("base_month"):
                outd = d / f"out_{m.group(1)}"
                run("before_after.py", ts / c["fixture"], "--plan", d / "plan.json", "--base", m.group(1),
                    "--base-basis", "user_confirmed", "--queried-at", today, "--outdir", outd)
            mm = re.search(r"_month(\d{4}-\d{2})", ep.name)
            if mm and summ.get("month_check") != mm.group(1):
                outd = d / f"out_m{mm.group(1)}"
                run("before_after.py", ts / c["fixture"], "--plan", d / "plan.json", "--month", mm.group(1),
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


ROLE_KO = {"브랜드": "--brand", "조합어": "--event", "카테고리": "--category", "경쟁": "--competitor", "제품": "--product"}


def plan_args(ts, c):
    """A follow-up case's plan: its own `plan`, or (local test sets) the keywords of an older campaign file."""
    if c.get("plan"):
        return list(c["plan"])
    inp = c.get("input") or {}
    camp = json.loads((ts / inp["campaign_file"].split(" ")[0]).read_text(encoding="utf-8"))
    args = []
    for k in camp.get("keywords", []):
        args += [ROLE_KO.get(k["role"], k["role"] if k["role"].startswith("--") else "--keyword"), k["keyword"]]
    for cat in camp.get("category") or []:
        args += ["--category", cat]
    return args + ["--base", inp.get("base") or camp["base_month"], "--gl", inp.get("gl") or camp.get("gl", "kr")]


def store_files(store):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in store.iterdir()}


def follow_up_cases(ts: pathlib.Path, work: pathlib.Path):
    """F cases: init on the first fixture, update on each later one (numbers vs expected), stop at 3/3; a probe-only case
    reuses the previous case's state at the same ref month and must make no state, no table, one run_log line."""
    spec = json.loads((ts / "cases.json").read_text(encoding="utf-8"))
    today = spec.get("today", "2026-12-28")
    total, states = 0, {}
    for c in spec["cases"]:
        if c.get("mode") != "follow_up":
            continue
        print(f"▶ {c['id']} · {c.get('title', '')}")
        d = work / c["id"]
        shutil.rmtree(d, ignore_errors=True)
        store = d / "store"
        store.mkdir(parents=True)
        steps = c.get("steps", [])
        if steps and ("probe" in steps[0] or "expected" not in steps[0]):
            st = steps[0]
            probe = ts / (st.get("probe") or st["fixture"])
            pm = json.loads(probe.read_text(encoding="utf-8"))
            rows = pm if isinstance(pm, list) else pm.get("data", [])
            ref = max(r["month"][:7] for x in rows for r in x.get("monthly_volume", []) if r.get("total") is not None)
            src = states.get(ref)
            ok(src is not None, f"{c['id']}: no earlier follow-up state at ref month {ref}")
            if not src:
                continue
            shutil.rmtree(store)
            shutil.copytree(src, store)
            before = store_files(store)
            r = run("follow_up.py", "status", "--store", store, "--now", "2026-12-28 10:00")
            run("follow_up.py", "probe-params", "--store", store, "-o", d / "params_probe.json")
            pp = json.loads((d / "params_probe.json").read_text(encoding="utf-8"))
            ok(len(pp["keywords"]) == 1, f"{c['id']}: the probe must be one keyword, got {pp['keywords']}")
            r = run("follow_up.py", "probe", "--store", store, "--probe", probe, "--credits", 2, "--now", "2026-12-28 10:01",
                    expect=(10,))
            after = store_files(store)
            new = sorted(set(after) - set(before))
            ok(r.returncode == 10 and "no_new_month" in r.stdout, f"{c['id']}: probe must stop with no_new_month (exit 10)")
            ok(all(after[k] == v for k, v in before.items()), f"{c['id']}: an existing file changed")
            ok(len(new) == 1 and new[0].startswith("run_log_"), f"{c['id']}: only one new run_log file expected, got {new}")
            if new:
                lg = read(store / new[0])
                ok(lg[0]["result"] == "no_new_month" and lg[0]["calls"] == "1", f"{c['id']}: run_log {lg}")
            continue
        args = plan_args(ts, c)
        run("plan_queries.py", *args, "--today", today, "-o", d / "plan.json")
        prev_ref = ""
        for i, st in enumerate(steps):
            sd = d / f"step{i + 1}"
            sd.mkdir()
            planf = d / "plan.json"
            if i:
                run("follow_up.py", "plan", "--store", store, "--today", today, "-o", sd / "plan.json")
                planf = sd / "plan.json"
                if "issue_period_days" in st:
                    run("issue_filter.py", "page", "--plan", planf, "-o", sd / "params_tf_1.json")
                    tf = json.loads((sd / "params_tf_1.json").read_text(encoding="utf-8"))
                    ok(tf["period_days"] == st["issue_period_days"] and tf["sort"] == "date",
                       f"{c['id']} step {i + 1}: issue window period_days {tf['period_days']} ≠ {st['issue_period_days']} (new months only)")
            run("before_after.py", ts / st["fixture"], "--plan", planf, "--queried-at", today, "--outdir", sd / "out")
            summ = json.loads((sd / "out" / "summary.json").read_text(encoding="utf-8"))
            if "post_status" in st:
                ok(summ["post_status"] == st["post_status"], f"{c['id']} step {i + 1}: post_status {summ['post_status']} ≠ {st['post_status']}")
            if st.get("expected"):
                total += compare(f"{c['id']} step {i + 1}", ts / st["expected"], sd / "out")
            now = f"2026-12-28 1{i}:00"
            if i == 0:
                r = run("follow_up.py", "init", "--store", store, "--plan", planf, "--outdir", sd / "out", "--name", c["id"],
                        "--calls", 2, "--credits", 4, "--now", now)
                ok("upload: campaign.json" in r.stdout, f"{c['id']}: init must list campaign.json to upload")
                # the reply's closing line comes from the script, not from the model (owner test 2026-12-28: the offer was dropped)
                lines = dict(l.split(": ", 1) for l in r.stdout.splitlines() if l.startswith(("closing_line:", "table_header_mark:", "reply_files:")))
                n_post = int(summ["post_status"][12]) if summ["post_status"].startswith("provisional_") else 3
                if n_post < 3:
                    want = ("후 구간 3개월 중 {n}개월만 차서 결론이 더 바뀔 수 있어요. 새 달이 들어올 때마다 이 표를 다시 계산하고 "
                            "3/3이 되면 스스로 끝나는 월 1회 예약을 만들어 드릴까요?").format(n=n_post)
                    ok(lines.get("closing_line") == want, f"{c['id']}: closing_line {lines.get('closing_line')!r}")
                    ok(lines.get("table_header_mark") == f"잠정 ({n_post}/3개월)", f"{c['id']}: table_header_mark {lines.get('table_header_mark')!r}")
                    ok((store / "closing_line.txt").read_text(encoding="utf-8").strip() == want, f"{c['id']}: closing_line.txt")
                else:
                    ok(lines.get("closing_line", "").startswith("(none"), f"{c['id']}: no offer at 3/3, got {lines.get('closing_line')!r}")
                rf = (lines.get("reply_files") or "").split(" | ")
                ok(all(pathlib.Path(x).is_absolute() and pathlib.Path(x).exists() for x in rf) and any(x.endswith("campaign.json") for x in rf),
                   f"{c['id']}: reply_files must be existing full paths incl. campaign.json: {rf}")
            else:
                r = run("follow_up.py", "update", "--store", store, "--outdir", sd / "out", "--calls", 3, "--credits", 6, "--now", now)
            state = json.loads(sorted(store.glob("campaign*.json"), key=lambda p: (len(p.name), p.name))[-1].read_text(encoding="utf-8"))
            ok(state["post_months_filled"] == i + 1 + (3 - len(steps)) or "status" not in st,
               f"{c['id']} step {i + 1}: post_months_filled {state['post_months_filled']}")
            if "status" in st:
                ok(state["status"] == st["status"], f"{c['id']} step {i + 1}: status {state['status']} ≠ {st['status']}")
            if i:
                ch = {x["keyword"]: x for x in read(store / f"changes_{summ['ref_month']}.csv")}
                for kw, code in (st.get("change") or {}).items():
                    ok(ch.get(kw, {}).get("change") == code, f"{c['id']} step {i + 1}: {kw} change {ch.get(kw, {}).get('change')} ≠ {code}")
                for x in ch.values():
                    ok(x["prev_ref_month"] == prev_ref, f"{c['id']} step {i + 1}: prev_ref_month {x['prev_ref_month']} ≠ {prev_ref}")
                    print(f"    {x['keyword']}: lift {x['prev_lift'] or '—'} → {x['lift'] or '—'} ({x['change']})")
            prev_ref = summ["ref_month"]
            snap = d / f"state_{prev_ref}"
            shutil.copytree(store, snap)
            states[prev_ref] = snap
            check_codes(sd / "out", c["id"])
        if steps and state["status"] == "complete":
            r = run("follow_up.py", "status", "--store", store, expect=(12,))
            ok(r.returncode == 12, f"{c['id']}: a complete campaign must stop before any call (status exit 12)")
        n_state = len(list(store.glob("campaign*.json")))
        ok(n_state == len(steps), f"{c['id']}: {n_state} state files for {len(steps)} runs (one new file per run, none edited)")
        logs = sorted(store.glob("run_log_*.csv"))
        ok(len(logs) == len(steps), f"{c['id']}: {len(logs)} run_log files for {len(steps)} runs")
    return total


def misc(work):
    print("▶ inputs")
    d = work / "misc"
    d.mkdir(parents=True, exist_ok=True)
    r = run("plan_queries.py", "--gl", "kr", "-o", d / "p.json", expect=(1,))
    ok(r.returncode == 1 and "missing_input" in (r.stderr + r.stdout), "no brand and no keyword must stop with missing_input")
    run("plan_queries.py", "--brand", "하늘사이다", "--base", "2026-08-17", "--today", "2026-12-28", "-o", d / "p.json")
    p = json.loads((d / "p.json").read_text(encoding="utf-8"))
    ok(p["base_month"] == "2026-08" and p["base_straddle"] is True, "a mid-month date must mark base_straddle")
    ok(p["estimate"]["lima"] == [4, 8], f"estimate lima {p['estimate']['lima']} ≠ [4, 8]")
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
    # closing_line in English (V07 provisional 2/3) and none at 3/3 (V01) — init on the outputs the cases left in the work folder
    for cid, lang, want in (("V07", "en", "Only 2 of the 3 post months are in, so this may still move. Want a monthly scheduled run "
                                           "that redoes this table as each month arrives and stops by itself at 3/3?"),
                            ("V01", "ko", None)):
        cd = work / cid
        st = d / f"store_{cid}"
        r = run("follow_up.py", "init", "--store", st, "--plan", cd / "plan.json", "--outdir", cd / "out", "--name", cid,
                "--lang", lang, "--now", "2026-12-28 09:00")
        got = next((l.split(": ", 1)[1] for l in r.stdout.splitlines() if l.startswith("closing_line:")), None)
        ok(got == want if want else (got or "").startswith("(none"), f"{cid}: closing_line ({lang}) {got!r}")
        if want:
            ok("table_header_mark: provisional (2/3 months)" in r.stdout, f"{cid}: English table_header_mark")
    # work folder: $WORKDIR wins (cloud hosts without it fall back to their outputs folder, else the current folder)
    r = subprocess.run([sys.executable, str(SCRIPTS / "follow_up.py"), "workdir", "--stamp", "20261228-0900"], capture_output=True,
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
            n += follow_up_cases(pathlib.Path(a.testset), work)
        else:
            static_checks()
            n = run_cases(TESTS / "testset", work, virtual=True)
            n += follow_up_cases(TESTS / "testset", work)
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
