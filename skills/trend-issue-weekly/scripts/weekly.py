#!/usr/bin/env python3
"""주간 이슈 리포트 · 예약 실행용 진입점 (표준 라이브러리만).

하위 명령 (순서대로 쓰는 경우가 많다)
  state-extract  게시된 페이지 HTML → state.json
  fetch          구글 트렌드 급상승 목록 받기 (나라 하나, 7일)
  select         풀과 맞춰 이슈 후보 고르기 (+ decisions 반영)
  plan           이슈별 trend_finder 씨앗 · 예상 리마 (--fallback: 풀 이름으로)
  diff           지난 기록과 이번 주 후보 비교
  build          페이지 HTML · data.json · 새 state.json 만들기
  pool-import    키워드 풀 TSV · 묶음 JSON → pool.json
  fetch-download MCP 응답(download_url)을 내려받아 sha256 확인 후 저장

종료 코드: 0 성공 · 1 입력 오류 · 2 받기 실패(네트워크·HTTP) · 3 자료 없음/판정 대기 · 4 읽기 실패
실패하면 stdout 첫 줄에 'FAIL <코드> <사유>' 한 줄을 쓴다.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from wklib import build as buildmod  # noqa: E402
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


def rules_of(a):
    return load_json(a.rules or RULES)


def pool_of(a, rules, st=None):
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
                        prior=(pw or {}).get("issues"), exclude=exclude, field=field)
    write_json(a.out, res)
    print("OK select gt=%d pool=%d keep=%d needs_judgement=%d dropped=%d file=%s" % (
        res["gt_total"], res["pool_size"], res["counts"]["keep"], res["counts"]["needs_judgement"],
        res["counts"]["dropped"], a.out))
    _table([{"status": c["status"], "level": c["level"], "tier": c.get("tier", ""), "group": c["group"], "name": c["name"],
             "bucket": c["bucket"], "merged": "/".join(c["merged"]), "why": c["reasons"][0] if c["reasons"] else ""}
            for c in res["candidates"]], ["status", "level", "tier", "group", "name", "bucket", "merged", "why"])


def cmd_plan(a):
    rules = rules_of(a)
    if a.fallback:
        st = state_of(a.state)
        pool = pool_of(a, rules, st)
        if not pool:
            fail(1, "풀이 없음: --pool 또는 --state")
        res = planmod.plan_fallback(pool, rules, a.gl)
    else:
        if not a.selected:
            fail(1, "--selected 가 필요 (또는 --fallback)")
        res = planmod.plan(load_json(a.selected), rules, a.gl)
    write_json(a.out, res)
    for s in res["seeds"]:
        print("  seed  %-20s -> %s  (%s)" % (s["seed"], s["file"], s["issue"] or s.get("group")))
    for s in res["skipped"]:
        print("  skip  %-20s  %s" % (s["seed"], s["why"]))
    print("%s plan mode=%s calls=%d lima~%d file=%s" % (
        "OK" if not res["pending_judgement"] else "WAIT", res["mode"], res["calls"], res["lima_estimate"], a.out))
    if res["pending_judgement"] and not a.allow_pending:
        fail(3, "판정 대기 %d건: %s → decisions.json 을 쓰고 select --decisions 를 다시 돌리기" % (
            len(res["pending_judgement"]), ", ".join(res["pending_judgement"])))


def _issues_from_selected(sel, include_pending):
    out = []
    for c in sel["candidates"]:
        if c["status"] == "keep" or (include_pending and c["status"] == "needs_judgement"):
            out.append({k: c.get(k) for k in ("id", "name", "group", "bucket", "volume", "active", "merged", "start", "end")})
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
        hourly_path=a.hourly, ref_paths=refs or None, source="trend_finder_only" if a.no_gt else "google_trends",
        carry=carry, ki_asof=a.ki_asof, pf_asof=a.pf_asof)
    os.makedirs(a.out_dir, exist_ok=True)
    with open(os.path.join(a.out_dir, a.name), "w", encoding="utf-8") as f:
        f.write(page)
    write_json(os.path.join(a.out_dir, "data.json"), data)
    write_json(os.path.join(a.out_dir, "state.json"), new_st)
    for w in warnings:
        print("  warn  " + w)
    stale = [k for k, v in data["asof"].items() if not v["fresh"]]
    print("OK build issues=%d (우리 %d · 함께 볼 만한 %d)%s stale=%s compare=%s weeks=%d size=%d file=%s" % (
        len(data["issues"]), sum(i["tier"] == "우리" for i in data["issues"]),
        sum(i["tier"] != "우리" for i in data["issues"]), " 조용한 주" if data["quiet"] else "",
        ",".join(stale) or "-", "첫 주" if data["compare"]["first"] else data["compare"]["summary"],
        len(new_st["weeks"]), len(page.encode("utf-8")), os.path.join(a.out_dir, a.name)))
    if a.strict and warnings:
        fail(1, "경고 %d건 (--strict)" % len(warnings))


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
    p.add_argument("--gt", required=True)
    p.add_argument("--pool", help="pool.json 또는 TSV. 없으면 --state 의 pool")
    p.add_argument("--category", default="")
    p.add_argument("--market", default="kr")
    p.add_argument("--state")
    p.add_argument("--decisions")
    p.add_argument("--exclude", action="append", help="빼는 말 (기록의 exclude 에 더해 씀, 여러 번)")
    p.add_argument("--gt-category", type=int, action="append", help="고객 분야 구글 분류 번호 (기록의 field 대신, 여러 번)")
    p.add_argument("--field-name", help="고객 분야 이름 (--gt-category 와 함께)")
    p.add_argument("--out", default="selected.json")
    p.set_defaults(fn=cmd_select)

    p = sp.add_parser("plan")
    p.add_argument("--selected")
    p.add_argument("--fallback", action="store_true")
    p.add_argument("--pool")
    p.add_argument("--state")
    p.add_argument("--gl", default="kr")
    p.add_argument("--allow-pending", action="store_true")
    p.add_argument("--out", default="plan.json")
    p.set_defaults(fn=cmd_plan)

    p = sp.add_parser("diff")
    p.add_argument("--current", required=True, help="이번 주 select 결과")
    p.add_argument("--state", help="지난 기록")
    p.add_argument("--prev-selected", help="(시험용) 지난 select 결과를 기록 대신 쓴다")
    p.add_argument("--include-pending", action="store_true", help="needs_judgement 도 이슈로 본다")
    p.add_argument("--out", default="diff.json")
    p.set_defaults(fn=cmd_diff)

    p = sp.add_parser("build")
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
    p.add_argument("--hourly")
    p.add_argument("--ref", action="append", help="다른 나라 급상승: jp=path (여러 번)")
    p.add_argument("--out-dir", default="out")
    p.add_argument("--name", default="page.html")
    p.add_argument("--strict", action="store_true", help="경고가 있으면 실패")
    p.add_argument("--carry-from", help="지난 판 페이지 HTML. 새로 받지 않은 칸을 기준일 그대로 이어 붙인다")
    p.add_argument("--ki-asof", help="keyword_info 를 받은 날 (YYYY-MM-DD, 없으면 파일 시각)")
    p.add_argument("--pf-asof", help="path_finder 를 받은 날")
    p.set_defaults(fn=cmd_build)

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
