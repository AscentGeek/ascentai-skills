#!/usr/bin/env python3
"""주간 이슈 리포트 · 예약 실행용 진입점 (표준 라이브러리만).

하위 명령 (순서대로 쓰는 경우가 많다)
  state-extract  게시된 페이지 HTML → state.json
  fetch          구글 트렌드 급상승 목록 받기 (나라 하나, 7일)
  select         풀과 맞춰 이슈 후보 고르기 (+ decisions 반영)
  plan           이슈별 trend_finder 시드 키워드 · 예상 리마 (--fallback: 풀 이름으로)
  diff           지난 기록과 이번 주 후보 비교
  build          페이지 HTML · data.json · 새 state.json 만들기
  pool-import    키워드 풀 TSV · 묶음 JSON → pool.json
  fetch-download MCP 응답(download_url)을 내려받아 sha256 확인 후 저장
  archive-add    받은 급상승 목록을 data/gt/<나라>/<날짜>.csv 로 쌓기 (아티팩트에 딸린 자료 파일)
  archive-list   다음 실행이 아티팩트에서 읽어 올 지난 파일 경로 (Artifact read 의 paths)
  archive-collect Artifact read 가 저장한 파일들을 작업 폴더의 data/gt 로 모으기
  archive-period 쌓인 파일에서 지난 기간(예: 지난주 월~일)의 급상승 목록을 다시 뽑기

종료 코드: 0 성공 · 1 입력 오류 · 2 받기 실패(네트워크·HTTP) · 3 자료 없음/판정 대기 · 4 읽기 실패
실패하면 stdout 첫 줄에 'FAIL <코드> <사유>' 한 줄을 쓴다.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from wklib import build as buildmod  # noqa: E402
from wklib import archive as archmod  # noqa: E402
from wklib import diff as diffmod  # noqa: E402
from wklib import download as dlmod  # noqa: E402
from wklib import gt as gtmod  # noqa: E402
from wklib import plan as planmod  # noqa: E402
from wklib import pool as poolmod  # noqa: E402
from wklib import select as selmod  # noqa: E402
from wklib import state as statemod  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES = os.path.join(HERE, "config", "select_rules.json")


def fail(code, reason):
    print("FAIL %d %s" % (code, reason))
    sys.exit(code)


def load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        fail(1, "파일 없음: %s" % path)
    except ValueError as e:
        fail(4, "JSON 읽기 실패: %s (%s)" % (path, e))


def write_json(path, obj):
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def watch_of(a, st):
    """지켜볼 목록: 기록의 watch + --watch-add + 환경 변수 WATCH_ADD(쉼표). select·plan·build 가 같은 목록을 본다."""
    removed = set(x.strip() for x in list(getattr(a, "watch_remove", None) or []) +
                  (os.environ.get("WATCH_REMOVE") or "").split(",") if x.strip())
    terms = [w["term"] for w in (st or {}).get("watch") or [] if not w.get("removed")]
    for x in list(getattr(a, "watch_add", None) or []) + (os.environ.get("WATCH_ADD") or "").split(","):
        x = x.strip()
        if x and x not in terms:
            terms.append(x)
    return [t for t in terms if t not in removed]


def topics_of(a):
    """관심 주제어: --topics, 없으면 환경 변수 TOPICS (쉼표). 둘 다 없으면 None → 기록(settings)의 값을 이어 쓴다."""
    from wklib.daily import topics_of as _t
    return _t(getattr(a, "topics", None) or os.environ.get("TOPICS") or "") or None


def watch_remove_of(a):
    return [x.strip() for x in list(getattr(a, "watch_remove", None) or []) + (os.environ.get("WATCH_REMOVE") or "").split(",")
            if x.strip()]


def rules_of(a):
    return load_json(a.rules or RULES)


def products_of(a):
    """우리 제품 이름: --product (여러 번) + 환경 변수 PRODUCTS(쉼표). 풀에 '우리'로 더한다."""
    out = []
    for x in list(getattr(a, "product", None) or []) + (os.environ.get("PRODUCTS") or "").split(","):
        x = x.strip()
        if x and x not in out:
            out.append(x)
    return out


def pool_of(a, rules, st=None):
    pool = _pool_of(a, rules, st)
    prods = products_of(a)
    if prods:
        pool = list(pool or [])
        have = set(p["keyword"].strip().lower() for p in pool)
        for x in prods:
            if x.lower() not in have:
                pool.append(poolmod.entry(x, "우리", brand=getattr(a, "brand", "") or "", origin=poolmod.ORIGIN_MANUAL))
    return pool


def _pool_of(a, rules, st=None):
    if getattr(a, "pool", None):
        if a.pool.endswith(".tsv"):
            return poolmod.load_tsv(a.pool, rules["group_map"], getattr(a, "category", "") or "",
                                    getattr(a, "market", "kr") or "kr")
        p = load_json(a.pool)
        return p.get("pool", p) if isinstance(p, dict) else p
    if st and st.get("pool"):
        return st["pool"]
    return None


def state_of(path):
    if not path:
        return None
    if not os.path.exists(path):
        fail(1, "state 파일 없음: %s" % path)
    return statemod.upgrade(load_json(path))


# ---------------- 하위 명령 ----------------
def cmd_state_extract(a):
    try:
        with open(a.page, encoding="utf-8") as f:
            html = f.read()
    except FileNotFoundError:
        fail(1, "페이지 파일 없음: %s" % a.page)
    try:
        st = statemod.extract(html)
    except statemod.StateError as e:
        fail(3, str(e))
    write_json(a.out, st)
    print("OK state v%d weeks=%d pool=%d last=%s file=%s" % (
        st["version"], len(st["weeks"]), len(st["pool"]),
        (st["weeks"][-1]["end"] if st["weeks"] else "-"), a.out))


def cmd_fetch(a):
    try:
        path, n = gtmod.fetch(a.geo, a.hours, a.category, a.out_dir)
    except gtmod.FetchError as e:
        fail(e.code, e.reason)
    print("OK %s rows=%d file=%s" % (a.geo.upper(), n, path))


def _table(rows, cols):
    w = [max(len(str(c)), *(len(str(r.get(c, ""))) for r in rows)) if rows else len(c) for c in cols]
    print("  ".join(str(c).ljust(x) for c, x in zip(cols, w)))
    for r in rows:
        print("  ".join(str(r.get(c, "")).ljust(x) for c, x in zip(cols, w)))


def cmd_select(a):
    rules = rules_of(a)
    st = state_of(a.state)
    pool = pool_of(a, rules, st)
    if not pool:
        fail(1, "풀이 없음: --pool 또는 pool 이 든 --state 가 필요")
    gt = gtmod.load(a.gt)
    dec = load_json(a.decisions) if a.decisions else None
    pw = statemod.last_week(st) if st else None
    if pw and pw.get("end") and gt["captured_at"][:10] == pw["end"]:
        pw = statemod.last_week(st, before_end=pw["end"])  # 같은 주 재실행이면 그 전 주
    exclude = list((st or {}).get("exclude") or []) + list(a.exclude or [])
    field = dict((st or {}).get("field") or {})
    if a.gt_category:
        field = {"name": a.field_name or field.get("name", ""), "gt_categories": a.gt_category}
    res = selmod.select(gt, pool, rules, aliases=(st or {}).get("aliases") or [], decisions=dec,
                        prior=(pw or {}).get("issues"), exclude=exclude, field=field, watch=watch_of(a, st))
    write_json(a.out, res)
    print("OK select gt=%d pool=%d keep=%d needs_judgement=%d dropped=%d file=%s" % (
        res["gt_total"], res["pool_size"], res["counts"]["keep"], res["counts"]["needs_judgement"],
        res["counts"]["dropped"], a.out))
    _table([{"status": c["status"], "level": c["level"], "tier": c.get("tier", ""), "group": c["group"], "name": c["name"],
             "bucket": c["bucket"], "merged": "/".join(c["merged"]), "why": c["reasons"][0] if c["reasons"] else ""}
            for c in res["candidates"]], ["status", "level", "tier", "group", "name", "bucket", "merged", "why"])


def cmd_plan(a):
    rules = rules_of(a)
    st = state_of(a.state) if a.state else None
    pool = pool_of(a, rules, st) or []
    page = None
    if a.carry_from and os.path.exists(a.carry_from):
        with open(a.carry_from, encoding="utf-8") as f:
            page = statemod.extract_page_data(f.read())
    settings = planmod.settings_from(st, page)
    if a.journey_seed:
        settings["journey_seed"] = a.journey_seed
    if a.base_keyword:
        settings["base_keywords"] = a.base_keyword
    budget = a.budget if a.budget is not None else int(os.environ.get("LIMA_BUDGET") or rules["plan"].get("budget", 30))
    if a.fallback:
        if not pool:
            fail(1, "풀이 없음: --pool 또는 --state")
        res = planmod.add_monthly(planmod.plan_fallback(pool, rules, a.gl), rules, a.gl, budget, settings, pool)
    else:
        if not a.selected:
            fail(1, "--selected 가 필요 (또는 --fallback)")
        sel = load_json(a.selected)
        yrec, ygt = None, None
        if a.mode == "daily" and a.archive_dir:
            today = (sel.get("captured_at") or "")[:10]
            days = {d: v for d, v in archmod.load_days(a.archive_dir, (sel.get("geo") or "kr")).items() if d < today}
            if days:
                ygt = days[max(days)]
            a.gt = None
            yrec = yday_record_of_date(a.archive_dir, today)
        res = planmod.plan(sel, rules, a.gl, budget=budget, settings=settings, pool=pool,
                           watch=watch_of(a, st), mode=a.mode, yday_record=yrec, yday_gt=ygt)
    res["settings_used"] = settings
    write_json(a.out, res)
    for q in res.get("calls_list") or res["seeds"]:
        print("  call  %-12s %-14s %-22s -> %s" % (q.get("kind", "trend_finder"), q.get("priority", ""), q["seed"], q["file"]))
    for q in res.get("reuse") or []:
        print("  reuse %-36s %s (%s 기록)" % (q["issue"], q["why"], q["from"]))
    for q in res.get("cut") or []:
        print("  cut   %-12s %-14s %-22s  %s" % (q["kind"], q["priority"], q["seed"], q["why"]))
    for s in res["skipped"]:
        print("  skip  %-20s  %s" % (s["seed"], s["why"]))
    if res.get("run_mode") == "daily":
        tgt = res.get("quiet_target", 10)
        print("  오늘 예상 %d리마 · 조용한 날 목표 %d리마 이하: %s" % (res["lima_estimate"], tgt,
              "OK" if res["lima_estimate"] <= tgt else "넘음 (새로 뜬·커진 이슈가 많은 날)"))
    print("%s plan mode=%s calls=%d lima~%d/%d cut=%d file=%s" % (
        "OK" if not res["pending_judgement"] else "WAIT", res["mode"], res["calls"], res["lima_estimate"],
        res.get("budget", 0), len(res.get("cut") or []), a.out))
    if res["pending_judgement"] and not a.allow_pending:
        fail(3, "판정 대기 %d건: %s → decisions.json 을 쓰고 select --decisions 를 다시 돌리기" % (
            len(res["pending_judgement"]), ", ".join(res["pending_judgement"])))


def _issues_from_selected(sel, include_pending):
    out = []
    for c in sel["candidates"]:
        if c["status"] == "keep" or (include_pending and c["status"] == "needs_judgement"):
            out.append({k: c.get(k) for k in ("id", "name", "group", "bucket", "volume", "active", "merged", "start", "end",
                                              "related", "google_name")})
    return out


def cmd_diff(a):
    st = state_of(a.state) if a.state else None
    if a.prev_selected:
        prev = _issues_from_selected(load_json(a.prev_selected), a.include_pending)
        aliases = []
    else:
        cur_end = (load_json(a.current).get("captured_at") or "")[:10] or None
        pw = statemod.last_week(st, before_end=cur_end) if st else None
        prev = pw["issues"] if pw else None
        aliases = (st or {}).get("aliases") or []
    cur = _issues_from_selected(load_json(a.current), a.include_pending)
    res, gone = diffmod.compare(prev, cur, aliases)
    out = {"first": prev is None, "issues": res, "gone": gone,
           "summary": diffmod.summary(res, gone) if prev is not None else None}
    write_json(a.out, out)
    rows = [{"status": i["status"], "name": i["name"], "prev": (i["prev"] or {}).get("bucket", "") +
             ("" if not i["prev"] or i["prev"].get("active") is not False else "(끝남)"),
             "now": (i["bucket"] or "") + ("" if i.get("active") is not False else "(끝남)")} for i in res]
    rows += [{"status": g["status"], "name": g["name"], "prev": g.get("bucket", ""), "now": "-"} for g in gone]
    _table(rows, ["status", "name", "prev", "now"])
    print("OK diff %s file=%s" % (out["summary"] or "첫 주 · 비교 없음", a.out))


def yday_record_of_date(archive_dir, today):
    d = os.path.join(archive_dir, "data", "daily")
    if not os.path.isdir(d):
        return None
    names = sorted(f for f in os.listdir(d) if f.endswith(".json") and (not today or f[:10] < today))
    return load_json(os.path.join(d, names[-1])) if names else None


def yday_record_of(a):
    """쌓인 자료 폴더의 data/daily/<날짜>.json 가운데 오늘보다 앞선 가장 최근 것 (어제 브리핑)."""
    if not getattr(a, "archive_dir", None):
        return None
    d = os.path.join(a.archive_dir, "data", "daily")
    if not os.path.isdir(d):
        return None
    today = ""
    if a.gt:
        today = (gtmod.load(a.gt).get("captured_at") or "")[:10]
    names = sorted(f for f in os.listdir(d) if f.endswith(".json") and (not today or f[:10] < today))
    return load_json(os.path.join(d, names[-1])) if names else None


def cmd_build(a):
    notes = load_json(a.notes)
    st = state_of(a.state) if a.state else None
    rules = rules_of(a)
    pool = pool_of(a, rules, st)
    refs = {}
    for r in a.ref or []:
        if "=" not in r:
            fail(1, "--ref 는 geo=path 모양: %s" % r)
        g, p = r.split("=", 1)
        refs[g.lower()] = p
    if not a.gt and not a.no_gt:
        fail(1, "--gt 가 필요 (구글 트렌드가 막힌 주는 --no-gt)")
    carry = None
    if a.carry_from:
        try:
            with open(a.carry_from, encoding="utf-8") as f:
                carry = statemod.extract_page_data(f.read())
        except FileNotFoundError:
            fail(1, "지난 판 페이지 없음: %s" % a.carry_from)
        if carry is None:
            print("  warn  지난 판에서 화면 데이터를 못 찾음 · 이어 붙일 칸 없음")
    page, data, new_st, warnings = buildmod.build(
        a.gt, notes, prev_state=st, raw_dir=a.raw, pool=pool, ki_path=a.ki, pf_path=a.pf,
        ref_paths=refs or None, source="trend_finder_only" if a.no_gt else "google_trends",
        carry=carry, ki_asof=a.ki_asof, pf_asof=a.pf_asof,
        selected=load_json(a.selected) if a.selected else None, plan_res=load_json(a.plan) if a.plan else None,
        mode=a.mode, yday_record=yday_record_of(a), watch_remove=watch_remove_of(a),
        watch_add=list(a.watch_add or []) + [x.strip() for x in (os.environ.get("WATCH_ADD") or "").split(",") if x.strip()],
        archive_dir=a.archive_dir, topics=topics_of(a))
    os.makedirs(a.out_dir, exist_ok=True)
    with open(os.path.join(a.out_dir, a.name), "w", encoding="utf-8") as f:
        f.write(page)
    write_json(os.path.join(a.out_dir, "data.json"), data)
    write_json(os.path.join(a.out_dir, "state.json"), new_st)
    for w in warnings:
        print("  warn  " + w)
    if data.get("topics"):
        print("  topics  %s · 칸에 든 가까운 줄 %d" % (", ".join(data["topics"]), data.get("category_near_count") or 0))
    for r in data.get("category_feed") or []:
        print("  category  %-28s %-6s %s | %s %s | %s%s" % (r["name"], r["bucket"], (r.get("dod") or {}).get("label", ""),
                                                        r.get("source", ""), r.get("category_name", ""), ", ".join(r["related"][:3]),
                                                        (" | 가까움: " + r["near_why"]) if r.get("near") else ""))
    # 분야 급상승 상위 후보 (상한보다 넉넉히). 글자가 안 겹쳐도 주제가 같은 줄은 notes.category_near 에 적고 다시 build
    for r in data.get("category_candidates") or []:
        print("  category-cand  %-24s %-6s %s %s | %s | %s" % (r["name"], r["bucket"], r.get("source", ""), r.get("category_name", ""),
                                                             ("가까움: " + r["near_why"]) if r["near"] else "-", ", ".join(r["related"])))
    for r in data.get("category_feed_dropped") or []:
        print("  category-drop  %-24s %-6s %s %s" % (r["name"], r["bucket"], r.get("source", ""), r["why"]))
    stale = [k for k, v in data["asof"].items() if not v["fresh"]]
    fresh = [k for k, v in data["asof"].items() if v["fresh"]]
    print("  sections fresh=%s stale=%s" % (",".join(fresh) or "-", ",".join(stale) or "-"))
    if data.get("new_volume_month"):
        print("  NEW_MONTH 새 달 검색량이 들어옴: %s → %s (월간 정리 대상)" % (
            data["new_volume_month"]["from"] or "-", data["new_volume_month"]["to"]))
    print("OK build issues=%d (우리 %d · 함께 볼 만한 %d)%s stale=%s compare=%s weeks=%d size=%d file=%s" % (
        len(data["issues"]), sum(i["tier"] == "우리" for i in data["issues"]),
        sum(i["tier"] != "우리" for i in data["issues"]), " 조용한 주" if data["quiet"] else "",
        ",".join(stale) or "-", "첫 주" if data["compare"]["first"] else data["compare"]["summary"],
        len(new_st["weeks"]), len(page.encode("utf-8")), os.path.join(a.out_dir, a.name)))
    if a.strict and warnings:
        fail(1, "경고 %d건 (--strict)" % len(warnings))


def cmd_hourly(a):
    """시간별 관심도는 스킬에서 뺐다. 구글 트렌드 탐색 화면(/explore)은 trends.google.com/robots.txt 가 자동 접근을
    막은 주소라 읽지 않는다. 옛 프롬프트가 불러도 실패하지 않고 건너뛴다고만 알린다."""
    print("SKIP hourly · 탐색 화면(/explore)은 trends.google.com robots.txt 가 막은 주소라 읽지 않는다. "
          "페이지는 급상승 목록의 시작·끝 막대를 쓴다")

def cmd_ref_candidates(a):
    """다른 나라 급상승에서 고를 후보: ① 이번 이슈와 같은 이름(합친 검색어·별칭 포함) ② 고객 분야 분류의 상위 검색어.
    고르는 것과 한국어 뜻은 에이전트가 notes.ref 에 적는다."""
    from wklib.text import compact
    st = state_of(a.state) if a.state else None
    cats = set(a.gt_category or ((st or {}).get("field") or {}).get("gt_categories") or [])
    names = {}
    if a.selected:
        for c in load_json(a.selected)["candidates"]:
            if c["status"] == "keep":
                for q in [c["name"]] + c.get("merged", []):
                    names.setdefault(compact(q), c["name"])
    for g in (st or {}).get("aliases") or []:
        hit = next((names[compact(x)] for x in g if compact(x) in names), None)
        if hit:
            for x in g:
                names.setdefault(compact(x), hit)
    out = {}
    for path in a.gt:
        g = gtmod.load(path)
        same = [{"kw": it["keyword"], "ko_hint": names[compact(it["keyword"])], "bucket": it["bucket"], "why": "이번 이슈와 같은 이름"}
                for it in g["items"] if compact(it["keyword"]) in names]
        field = sorted([it for it in g["items"] if cats & set(it["category_ids"]) and compact(it["keyword"]) not in names],
                       key=lambda it: -(it["volume"] or 0))
        field = [{"kw": it["keyword"], "ko_hint": "", "bucket": it["bucket"], "why": "고객 분야 분류 %s" % sorted(cats & set(it["category_ids"])),
                  "related": it["related"][:3]} for it in field[:a.max]]
        out[g["geo"] or os.path.basename(path)] = same + field
        print("== %s (%d건 중)" % (g["geo"], g["count"]))
        for r in same + field:
            print("  %-40s %-7s %s %s" % (r["kw"], r["bucket"], r["why"], (" | " + ", ".join(r.get("related", []))) if r.get("related") else ""))
    print("OK ref-candidates · 고른 것을 notes.ref 에 [원문, 한국어 뜻] 으로 적기")


def cmd_archive_add(a):
    for path in a.gt:
        g = gtmod.load(path)
        try:
            rel, n = archmod.write_day(g, a.root, geo=a.geo if len(a.gt) == 1 and a.geo else None)
        except ValueError as e:
            fail(1, str(e))
        print("OK archive %s rows=%d file=%s" % (rel, n, os.path.join(a.root, rel)))


def cmd_archive_list(a):
    st = state_of(a.state)
    before = a.before or dt_today()
    paths = []
    for geo in a.geo or ["kr", "jp", "us"]:
        paths += archmod.wanted(st.get("archive") or [], geo, before, a.days)
    # 매일 브리핑 기록 (어제 대비·어제 확인·주간·월간 정리에 쓴다)
    import datetime as _dt
    lim = (_dt.date.fromisoformat(before) - _dt.timedelta(days=a.days)).isoformat()
    paths += [e["path"] for e in st.get("daily") or [] if lim <= e["date"] < before]
    print(json.dumps(paths, ensure_ascii=False))
    print("OK archive-list files=%d (Artifact read 의 paths 로 넘기기)" % len(paths), file=sys.stderr)


def cmd_archive_collect(a):
    import re
    import shutil
    n = 0
    for dirpath, _, files in os.walk(a.src):
        for f in files:
            full = os.path.join(dirpath, f)
            m = re.search(r"data/gt/([a-z]{2})/(\d{4}-\d{2}-\d{2})\.csv$", full.replace(os.sep, "/"))
            if not m:
                continue
            dst = os.path.join(a.root, archmod.rel_path(m.group(1), m.group(2)))
            if os.path.abspath(dst) == os.path.abspath(full):
                n += 1
                continue
            if os.path.exists(dst) and not a.overwrite:
                continue  # 이번 실행이 쓴 오늘 파일을 지난 판의 같은 날 파일로 덮지 않는다
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(full, dst)
            n += 1
    print("OK archive-collect files=%d root=%s" % (n, a.root))


def cmd_archive_period(a):
    import datetime as _dt
    if a.last_week:
        today = _dt.date.fromisoformat(a.today or dt_today())
        mon = today - _dt.timedelta(days=today.weekday() + 7)
        start, end = mon.isoformat(), (mon + _dt.timedelta(days=6)).isoformat()
    else:
        if not (a.start and a.end):
            fail(1, "--from 과 --to (또는 --last-week) 가 필요")
        start, end = a.start, a.end
    days = archmod.load_days(a.root, a.geo)
    if not days:
        fail(3, "쌓인 파일이 없음: %s/data/gt/%s" % (a.root, a.geo.lower()))
    res = archmod.period(days, start, end)
    res["items"] = [dict(it, growth_pct=it.get("growth")) for it in res["items"]]
    write_json(a.out, res)
    cover = [d for d in res["files"]]
    print("OK archive-period %s~%s rows=%d files=%d(%s~%s) file=%s" % (
        start, end, res["count"], len(cover), cover[0] if cover else "-", cover[-1] if cover else "-", a.out))
    if res.get("uncovered"):
        print("  warn  쌓인 파일이 덮지 못한 날: %s — 그날 시작한 급상승은 빠졌을 수 있음" % ", ".join(res["uncovered"]))


def dt_today():
    import datetime as _dt
    return _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=9))).date().isoformat()


def cmd_period(a):
    st = state_of(a.state) if a.state else None
    notes = load_json(a.notes) if a.notes else {}
    page, data = buildmod.build_period(a.root, a.period, a.end or dt_today(), brand=a.brand or notes.get("brand", ""),
                                       prev_state=st, notes=notes, ki_path=a.ki, pf_path=a.pf, ki_asof=a.ki_asof, pf_asof=a.pf_asof)
    os.makedirs(a.out_dir, exist_ok=True)
    with open(os.path.join(a.out_dir, a.name), "w", encoding="utf-8") as f:
        f.write(page)
    write_json(os.path.join(a.out_dir, "period.json"), data)
    P = data["period"]
    print("OK period %s %s~%s 기록 %d일치(기간 %d일) 이슈 %d (직접 %d · 카테고리 %d · 살펴볼 %d) file=%s" % (
        a.period, P["from"], P["to"], len(P["record_days"]), len(P["range_days"]), len(P["issues"]),
        P["counts"]["직접"], P["counts"]["카테고리"], P["counts"]["살펴볼"], os.path.join(a.out_dir, a.name)))
    if P["missing_days"]:
        print("  warn  기록이 없는 날: %s (채워 넣지 않음)" % ", ".join(P["missing_days"]))


def cmd_fetch_download(a):
    try:
        n, warn = dlmod.download(a.url, a.sha256, a.out, a.expect)
    except dlmod.DownloadError as e:
        fail(3 if "0건" in str(e) else 2, str(e) + " · MCP 도구를 다시 부르지 말고 내려받기만 다시 하기")
    if warn:
        print("  warn  " + warn)
    print("OK download records=%d file=%s" % (n, a.out))


def cmd_pool_import(a):
    rules = rules_of(a)
    if a.groups_json:
        g = load_json(a.groups_json)
        if a.key:
            g = g[a.key]
        pool = poolmod.load_groups(g, rules["group_map"], a.brand or "", a.category or "", a.market, a.origin)
    elif a.tsv:
        pool = poolmod.load_tsv(a.tsv, rules["group_map"], a.category or "", a.market, a.origin)
    else:
        fail(1, "--tsv 또는 --groups-json 이 필요")
    write_json(a.out, pool)
    from collections import Counter
    print("OK pool=%d %s file=%s" % (len(pool), dict(Counter(p["group"] for p in pool)), a.out))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="weekly.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rules", help="select 규칙 파일 (기본 config/select_rules.json)")
    sp = ap.add_subparsers(dest="cmd", required=True)

    p = sp.add_parser("state-extract")
    p.add_argument("--page", required=True)
    p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_state_extract)

    p = sp.add_parser("fetch")
    p.add_argument("--geo", default="KR")
    p.add_argument("--hours", type=int, default=168, choices=[4, 24, 48, 168])
    p.add_argument("--category", type=int, default=0)
    p.add_argument("--out-dir", default="raw")
    p.set_defaults(fn=cmd_fetch)

    p = sp.add_parser("select")
    p.add_argument("--watch-remove", action="append", help="지켜볼 목록에서 뺄 말 (여러 번, 환경 변수 WATCH_REMOVE 쉼표도 읽음)")
    p.add_argument("--product", action="append", help="우리 제품 이름 (여러 번, 환경 변수 PRODUCTS 쉼표도 읽음)")
    p.add_argument("--brand", default="")
    p.add_argument("--gt", required=True)
    p.add_argument("--pool", help="pool.json 또는 TSV. 없으면 --state 의 pool")
    p.add_argument("--category", default="")
    p.add_argument("--market", default="kr")
    p.add_argument("--state")
    p.add_argument("--decisions")
    p.add_argument("--exclude", action="append", help="빼는 말 (기록의 exclude 에 더해 씀, 여러 번)")
    p.add_argument("--gt-category", type=int, action="append", help="고객 분야 구글 분류 번호 (기록의 field 대신, 여러 번)")
    p.add_argument("--field-name", help="고객 분야 이름 (--gt-category 와 함께)")
    p.add_argument("--watch-add", action="append", help="지켜볼 말 (여러 번, 환경 변수 WATCH_ADD 도 읽음)")
    p.add_argument("--out", default="selected.json")
    p.set_defaults(fn=cmd_select)

    p = sp.add_parser("plan")
    p.add_argument("--watch-remove", action="append", help="지켜볼 목록에서 뺄 말 (여러 번, 환경 변수 WATCH_REMOVE 쉼표도 읽음)")
    p.add_argument("--product", action="append", help="우리 제품 이름 (여러 번, 환경 변수 PRODUCTS 쉼표도 읽음)")
    p.add_argument("--brand", default="")
    p.add_argument("--selected")
    p.add_argument("--fallback", action="store_true")
    p.add_argument("--pool")
    p.add_argument("--state")
    p.add_argument("--gl", default="kr")
    p.add_argument("--allow-pending", action="store_true")
    p.add_argument("--watch-add", action="append", help="지켜볼 말 (여러 번, 환경 변수 WATCH_ADD 도 읽음)")
    p.add_argument("--mode", default="daily", choices=["daily", "weekly"], help="daily: 달라진 것만 조회(기본) · weekly: 주간 정리용")
    p.add_argument("--archive-dir", help="쌓인 자료 폴더 (어제 급상승·어제 브리핑 기록을 읽는다)")
    p.add_argument("--budget", type=int, help="이번 실행 리마 한도 (없으면 환경 변수 LIMA_BUDGET, 그것도 없으면 30)")
    p.add_argument("--carry-from", help="지난 판 페이지. 기록에 설정이 없을 때 기준 키워드·앞뒤 검색 시드 키워드를 여기서 가져온다")
    p.add_argument("--journey-seed", help="앞뒤 검색(path_finder) 시드 키워드를 직접 정함")
    p.add_argument("--base-keyword", action="append", help="원래 있던 수요 기준 키워드 (여러 번)")
    p.add_argument("--out", default="plan.json")
    p.set_defaults(fn=cmd_plan)

    p = sp.add_parser("hourly", help="(쓰지 않음) robots.txt 가 막은 화면이라 건너뛴다")
    p.add_argument("--term", action="append")
    p.add_argument("--from-plan")
    p.add_argument("--geo")
    p.add_argument("--out")
    p.add_argument("--dom-out")
    p.set_defaults(fn=cmd_hourly)

    p = sp.add_parser("ref-candidates")
    p.add_argument("--gt", action="append", required=True, help="다른 나라 급상승 파일 (여러 번)")
    p.add_argument("--selected", help="이번 주 select 결과 (이슈 이름·합친 검색어와 같은 것을 찾는다)")
    p.add_argument("--state", help="고객 분야(field)·별칭을 가져온다")
    p.add_argument("--gt-category", type=int, action="append", help="분야 구글 분류 번호 (기록 대신)")
    p.add_argument("--max", type=int, default=12)
    p.set_defaults(fn=cmd_ref_candidates)

    p = sp.add_parser("diff")
    p.add_argument("--current", required=True, help="이번 주 select 결과")
    p.add_argument("--state", help="지난 기록")
    p.add_argument("--prev-selected", help="(시험용) 지난 select 결과를 기록 대신 쓴다")
    p.add_argument("--include-pending", action="store_true", help="needs_judgement 도 이슈로 본다")
    p.add_argument("--out", default="diff.json")
    p.set_defaults(fn=cmd_diff)

    p = sp.add_parser("build")
    p.add_argument("--watch-remove", action="append", help="지켜볼 목록에서 뺄 말 (여러 번, 환경 변수 WATCH_REMOVE 쉼표도 읽음)")
    p.add_argument("--gt")
    p.add_argument("--no-gt", action="store_true", help="구글 트렌드가 막힌 주")
    p.add_argument("--notes", required=True)
    p.add_argument("--state")
    p.add_argument("--pool")
    p.add_argument("--category", default="")
    p.add_argument("--market", default="kr")
    p.add_argument("--raw", default="raw")
    p.add_argument("--ki")
    p.add_argument("--pf")
    p.add_argument("--ref", action="append", help="다른 나라 급상승: jp=path (여러 번)")
    p.add_argument("--out-dir", default="out")
    p.add_argument("--name", default="page.html")
    p.add_argument("--strict", action="store_true", help="경고가 있으면 실패")
    p.add_argument("--carry-from", help="지난 판 페이지 HTML. 새로 받지 않은 칸을 기준일 그대로 이어 붙인다")
    p.add_argument("--ki-asof", help="keyword_info 를 받은 날 (YYYY-MM-DD, 없으면 파일 시각)")
    p.add_argument("--pf-asof", help="path_finder 를 받은 날")
    p.add_argument("--mode", default="daily", choices=["daily", "weekly"], help="daily: 매일 브리핑(기본) · weekly: 예전 주간 화면")
    p.add_argument("--product", action="append", help="우리 제품 이름 (여러 번, 환경 변수 PRODUCTS 쉼표도 읽음)")
    p.add_argument("--brand", default="")
    p.add_argument("--archive-dir", help="쌓인 급상승 파일 폴더 (그 아래 data/gt/<나라>/<날짜>.csv). 최고 구간·창에서 밀려난 줄·쌓인 자료 칸")
    p.add_argument("--selected", help="이번 실행 select 결과 → 페이지의 '이번 실행이 본 자료' 칸")
    p.add_argument("--plan", help="이번 실행 plan 결과 → 조회한 시드 키워드와 받은 기록 수, 한도로 자른 것")
    p.add_argument("--watch-add", action="append", help="지켜볼 목록에 더할 말 (여러 번, 환경 변수 WATCH_ADD 쉼표 구분도 받음)")
    p.add_argument("--topics", help="관심 주제어 (쉼표). 없으면 환경 변수 TOPICS, 그것도 없으면 기록(settings)의 값")
    p.set_defaults(fn=cmd_build)

    p = sp.add_parser("archive-add")
    p.add_argument("--gt", action="append", required=True, help="fetch 가 받은 급상승 파일 (여러 번: 한국·일본·미국)")
    p.add_argument("--root", required=True, help="쌓는 폴더 (그 아래 data/gt/<나라>/<날짜>.csv)")
    p.add_argument("--geo")
    p.set_defaults(fn=cmd_archive_add)

    p = sp.add_parser("archive-list")
    p.add_argument("--state", required=True)
    p.add_argument("--geo", action="append", default=None)
    p.add_argument("--days", type=int, default=35)
    p.add_argument("--before", help="이 날짜보다 앞 파일만 (기본 오늘)")
    p.set_defaults(fn=cmd_archive_list)

    p = sp.add_parser("archive-collect")
    p.add_argument("--src", required=True, help="Artifact read 가 파일을 저장한 폴더")
    p.add_argument("--root", required=True)
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(fn=cmd_archive_collect)

    p = sp.add_parser("archive-period")
    p.add_argument("--root", required=True)
    p.add_argument("--geo", default="kr")
    p.add_argument("--from", dest="start")
    p.add_argument("--to", dest="end")
    p.add_argument("--last-week", action="store_true", help="지난주 월~일")
    p.add_argument("--today", help="(시험용) 오늘 날짜")
    p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_archive_period)

    p = sp.add_parser("period", help="매일 기록을 모아 주간·월간 정리 페이지")
    p.add_argument("--period", required=True, choices=["week", "month"])
    p.add_argument("--root", required=True, help="쌓인 자료 폴더 (그 아래 data/daily/<날짜>.json)")
    p.add_argument("--end", help="끝 날짜 (기본 오늘). week: end-6~end, month: 그달 1일~end")
    p.add_argument("--state")
    p.add_argument("--notes")
    p.add_argument("--brand", default="")
    p.add_argument("--ki")
    p.add_argument("--pf")
    p.add_argument("--ki-asof")
    p.add_argument("--pf-asof")
    p.add_argument("--out-dir", required=True)
    p.add_argument("--name", default="period.html")
    p.set_defaults(fn=cmd_period)

    p = sp.add_parser("fetch-download")
    p.add_argument("--url", required=True, help="응답 download 블록의 browser_download_url")
    p.add_argument("--sha256", required=True)
    p.add_argument("--expect", type=int, help="item_count")
    p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_fetch_download)

    p = sp.add_parser("pool-import")
    p.add_argument("--tsv")
    p.add_argument("--groups-json", help='{"우리": [...], "경쟁": [...]} 모양')
    p.add_argument("--key", help="groups-json 이 여러 사례를 담았을 때 그 키")
    p.add_argument("--brand", default="")
    p.add_argument("--origin", default=poolmod.ORIGIN_MANUAL, choices=poolmod.ORIGINS)
    p.add_argument("--category", default="")
    p.add_argument("--market", default="kr")
    p.add_argument("--out", default="pool.json")
    p.set_defaults(fn=cmd_pool_import)

    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
