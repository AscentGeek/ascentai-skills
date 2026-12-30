#!/usr/bin/env python3
"""lm-search-volume-tracker 기능 시험(시범판 check-search-numbers 승계) — tests/testset 픽스처로 전 과정을 돌리고 기대값과 대조한다.

MCP 호출 없음. 공유 사본 `python3 tests/selftest.py`는 `scripts/selftest_*.py`를 찾아 이 파일도 돌리지만
실패 시 마지막 300자만 보여 주므로, 사례별 결과를 보려면 단독으로 실행한다:

    python3 tests/selftest_numbers.py [-v] [--only C03,X01]

기준: 정수 완전 일치 · 비율 소수 넷째 자리 일치 · 사례별 checks 중 자동 확인 가능한 것 전부 ·
같은 입력 두 번 실행 시 산출물 sha256 동일.
"""
import argparse, csv, hashlib, json, os, pathlib, shutil, subprocess, sys, tempfile, time

ROOT = pathlib.Path(__file__).resolve().parent.parent
S = ROOT / "scripts"
TS = ROOT / "tests" / "testset"   # 시험 자산은 zip 에 싣지 않는다
QAT = "2026-12-23"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
sys.path.insert(0, str(S))


class Fail(Exception):
    pass


def run(script, *args, cwd, ok=(0,)):
    r = subprocess.run([sys.executable, str(S / script), *map(str, args)], cwd=cwd, env=ENV,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode not in ok:
        raise Fail(f"{script} exit {r.returncode}: {(r.stdout + r.stderr)[-400:]}")
    return r


def rd(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def need(cond, msg):
    if not cond:
        raise Fail(msg)


def same_value(exp, got):
    if exp == "" or got == "":
        return exp == got
    try:
        if "." in exp or "." in got:
            return round(float(exp), 4) == round(float(got), 4)
        return int(exp) == int(got)
    except ValueError:
        return exp == got


def compare_expected(exp_path, table):
    exp = rd(exp_path)
    live = {}
    for r in table:
        if r["match_status"] != "미반환":
            live.setdefault(r["keyword"], r)
    n = 0
    for e in exp:
        g = live.get(e["keyword"])
        need(g is not None, f"기대 행 없음: {e['keyword']}")
        for col, v in e.items():
            need(col in g, f"열 없음: {col}")
            need(same_value(v, g[col]), f"{e['keyword']}.{col}: 기대 {v!r} ≠ 결과 {g[col]!r}")
            n += 1
    return n


def digest_dir(d):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(pathlib.Path(d).iterdir()) if p.is_file()}


def build_case(c, tmp, extra_build=()):
    inp = c["input"]
    kwf = tmp / "kw.json"
    if "keywords_file" in inp:
        shutil.copyfile(TS / inp["keywords_file"], kwf)
    else:
        kwf.write_text(json.dumps(inp["keywords"], ensure_ascii=False), encoding="utf-8")
    args = ["--file", kwf, "--gl", inp.get("gl", "kr"), "--today", QAT, "-o", tmp / "request.json"]
    groups = {}
    for g, mem in (inp.get("group") or {}).items():
        groups[g] = {"kind": "same", "members": mem}
    for g, mem in (inp.get("groups") or {}).items():
        groups[g] = {"kind": "distinct", "members": mem}
    if groups:
        args += ["--groups", json.dumps(groups, ensure_ascii=False)]
    if inp.get("demography"):
        args += ["--demography"]
    p = inp.get("period") or {}
    if p.get("from"):
        args += ["--from", p["from"], "--to", p["to"]]
    if p.get("months"):
        args += ["--months", p["months"]]
    if p.get("same_period_years"):
        args += ["--same-period-years", p["same_period_years"]]
    if inp.get("engine_split"):
        args += ["--engine-split"]
    run("parse_input.py", *args, cwd=tmp)
    run("merge_responses.py", TS / c["fixture"], "--request", tmp / "request.json", "-o", tmp / "merged.json", cwd=tmp)
    outs = []
    for k in (1, 2):   # 재계산 동일성
        od = tmp / f"out{k}"
        bargs = [tmp / "merged.json", "--request", tmp / "request.json", "--queried-at", QAT, "--outdir", od, *extra_build]
        if inp.get("output") == "xlsx" or c["id"] in ("C03", "C10", "X01"):
            bargs.append("--xlsx")
        t0 = time.time()
        r = run("build_table.py", *bargs, cwd=tmp)
        outs.append((od, r.stdout, time.time() - t0))
    d1, d2 = digest_dir(outs[0][0]), digest_dir(outs[1][0])
    need(d1 == d2, f"재계산 sha256이 다르다: {[k for k in d1 if d1[k] != d2.get(k)]}")
    od = outs[0][0]
    return {"dir": od, "table": rd(od / "table.csv"), "summary": json.loads((od / "summary.json").read_text(encoding="utf-8")),
            "stdout": outs[0][1], "secs": outs[0][2], "request": json.loads((tmp / "request.json").read_text(encoding="utf-8")),
            "sha": d1}


def sheet_names(path):
    import re, zipfile
    with zipfile.ZipFile(path) as z:
        return re.findall(r'<sheet name="([^"]+)"', z.read("xl/workbook.xml").decode("utf-8"))


def row(t, kw):
    for r in t:
        if r["keyword"] == kw:
            return r
    raise Fail(f"행 없음: {kw}")


def months_of(od):
    return sorted({r["month"] for r in rd(od / "monthly.csv") if r["month"]})


# ── 사례별 checks (자동 확인 가능한 것) — 기대 숫자는 픽스처에서 손계산한다(스킬 코드를 쓰지 않음)
def fx(c, kw):
    """픽스처에서 한 키워드의 월별 값(달 → 행)."""
    o = json.loads((TS / c["fixture"]).read_text(encoding="utf-8"))
    data = o["data"] if isinstance(o, dict) else o
    return {m["month"]: m for m in next(d for d in data if d["keyword"] == kw)["monthly_volume"]}


def hsum(s, end, n, key="total"):
    from trend_yoy import shift
    v = [s.get(shift(end, i), {}).get(key) for i in range(n)]
    return None if any(x is None for x in v) else sum(v)


def hyoy(s, end):
    from trend_yoy import shift
    cur, prev = hsum(s, end, 3), hsum(s, shift(end, 12), 3)
    return None if cur is None or prev is None or prev < 3000 else round(cur / prev - 1, 4)


def chk_C00(c, o):
    need(o["summary"]["header"] == f"기준월 2026-11 / 조회일 {QAT} / 지연 1개월", "표 머리")
    for kw in ("귤", "감귤"):
        s = fx(c, kw)
        need(same_value(str(hyoy(s, "2026-10")), row(o["table"], kw)["yoy_3m"])
             and same_value(str(hyoy(s, "2026-11")), row(o["table"], kw)["yoy_3m_incl_last"]), f"{kw} yoy 손계산")
    tmp = pathlib.Path(o["dir"]).parent
    run("trend_yoy.py", TS / c["fixture"], "-o", tmp / "trend.csv", cwd=tmp)
    ty = {r["keyword"]: r for r in rd(tmp / "trend.csv")}
    for kw in ("귤", "감귤"):
        need(same_value(ty[kw]["yoy_ex_last_month"], row(o["table"], kw)["yoy_3m"]), f"{kw} trend_yoy 교차확인(ex_last)")
        need(same_value(ty[kw]["yoy"], row(o["table"], kw)["yoy_3m_incl_last"]), f"{kw} trend_yoy 교차확인(incl)")


def chk_C01(c, o):
    t = o["table"]
    r = row(t, "딸기 잼")
    need(r["match_status"] == "표기 매칭" and r["requested_as"] == "딸기잼", "딸기잼 → 딸기 잼 매칭")
    un = {x["keyword"] for x in t if x["match_status"] == "미반환"}
    need(un == {"수제딸기잼", "딸기청", "딸기콩포트"}, f"미반환 {un}")
    need(all(row(t, k)["vol_12m"] == "" and "미반환" in row(t, k)["label"] for k in un), "미반환을 0으로 쓰지 않음")
    need(r["vol_12m"] == str(hsum(fx(c, "딸기 잼"), "2026-11", 12)) and r["missing_months_total"] == "4" and r["missing_reason"] == "",
         "12개월 합 · 창 밖 결측 4개월")


def chk_C02(c, o):
    t = o["table"]
    need(row(t, "스마트폰장갑")["match_status"] == "미반환", "스마트폰장갑 미반환")
    need(row(t, "니트 장갑")["requested_as"] == "니트장갑" and row(t, "털 장갑")["requested_as"] == "털장갑", "표기 매칭")
    ms = months_of(o["dir"])
    need(ms[0] == "2025-01" and ms[-1] == "2026-09" and len(ms) == 21, f"월별 기간 {ms[:1]}~{ms[-1:]} {len(ms)}")
    mo = rd(o["dir"] / "monthly.csv")
    need(list(mo[0].keys())[:6] == ["keyword", "engine", "ref_month", "queried_at", "value", "missing_reason"],
         f"monthly.csv 앞 여섯 열이 공통 열이 아니다 {list(mo[0].keys())[:6]}")
    m = [x for x in mo if x["keyword"] == "털 장갑"]
    need({x["engine"] for x in m} == {"total", "gg", "nv"} and all(x["value"] != "" for x in m), "구글·네이버 행 분리")
    need(len(m) == 21 * 3, f"털 장갑 21개월 × 3엔진 ({len(m)})")
    s, r = fx(c, "털 장갑"), row(t, "털 장갑")
    need(r["vol_12m_gg"] == str(hsum(s, "2026-11", 12, "gg")) and r["vol_12m_nv"] == str(hsum(s, "2026-11", 12, "nv")), "털 장갑 엔진 분리 값")


def chk_C03(c, o):
    t = o["table"]
    live = [x for x in t if x["match_status"] != "미반환"]
    need(len(o["request"]["keywords"]) == 14 and len(live) == 7, f"14 → 7 ({len(live)})")
    need(set(row(t, "호떡 믹스")["requested_as"].split("|")) == {"호떡믹스", "호떡 믹스"}, "호떡믹스·호떡 믹스 한 행")
    need(sum(1 for x in live if x["keyword"] == "호떡 믹스") == 1, "호떡 믹스 두 번 세지 않음")
    un = {x["keyword"] for x in t if x["match_status"] == "미반환"}
    need(un == {"씨앗호떡", "호떡반죽", "호떡만들기", "녹차호떡", "수제호떡"}, f"미반환 {un}")
    from xlsx_lite import read_xlsx
    xr = read_xlsx(o["dir"] / "table.xlsx", sheet="전체 지표")
    need(len(xr) == len(t) + 1, "xlsx 행 수")
    with open(o["dir"] / "table.csv", encoding="utf-8-sig", newline="") as f:
        cr = list(csv.reader(f))
    # 엑셀은 한국어 열 이름·상태 값(1.1.1) — «열 설명» 시트로 CSV 코드에 되돌리면 CSV 와 같다
    desc = read_xlsx(o["dir"] / "table.xlsx", sheet="열 설명")
    back = {(r[0], r[1]): r[2] for r in desc[1:]}
    st = {"정상": "ok", "기저 부족": "gate", "계산 불가": "na"}
    need([back[("전체 지표", h)] for h in xr[0]] == cr[0], "열 설명으로 CSV 열 코드 복원")
    body = [[st.get(v, v) if cr[0][i].startswith("status") else v for i, v in enumerate(r)] for r in xr[1:]]
    need([[str(v) for v in r] + [""] * (len(cr[0]) - len(r)) for r in body] == cr[1:], "xlsx 내용 = CSV")
    need(not any(h.isascii() and "_" in h for h in xr[0]), f"전체 지표 머리줄에 영문 코드가 남음 {[h for h in xr[0] if h.isascii()]}")
    need(o["summary"]["spacing_matches"] >= 1 and o["summary"]["unreturned"] == 5, "띄어쓰기·미반환 답변 재료")
    need(not rd(o["dir"] / "groups.csv") and "그룹" not in sheet_names(o["dir"] / "table.xlsx"),
         "그룹 입력이 없는데 빈 «그룹» 시트가 생겼다")


def chk_C04(c, o):
    t = o["table"]
    r = row(t, "슈크림 붕어빵")
    need(r["status"] == "gate" and r["yoy_3m"] == "" and "기저 부족" in r["label"], "슈크림 붕어빵 기저 부족")
    g = rd(o["dir"] / "groups.csv")[0]
    v = [hsum(fx(c, k), "2026-11", 12) for k in ("붕어 빵", "잉어빵", "슈크림 붕어빵")]
    need(g["vol_12m_low"] == str(max(v)) and g["vol_12m_high"] == str(sum(v)), f"그룹 하한(최댓값)·상한(합) {g['vol_12m_low']} {g['vol_12m_high']} {v}")
    need(len(months_of(o["dir"])) == 36, "36개월")
    need(r["missing_months_total"] == "1" and r["missing_reason"] == "" and r["vol_12m"] == str(v[2]), "창 밖 결측 영향 없음")


def chk_C05(c, o):
    need(o["request"]["data_type"] == "all", "성·연령 → all")
    r = row(o["table"], "고구마 말랭이")
    need((r["demo_female_pct"], r["demo_age30s_pct"], r["demo_age40s_pct"], r["demo_age50plus_pct"]) == ("61.6", "27.4", "30.1", "22.5"), "성·연령 값")
    need(set(r["requested_as"].split("|")) == {"고구마말랭이", "고구마 말랭이"}, "2개 → 1행")
    need(sum(1 for x in o["table"] if x["match_status"] != "미반환") == 1, "반환 1행")


def chk_C06(c, o):
    t = o["table"]
    need(all(x["vol_12m_gg"] == "" and x["vol_12m_nv"] == "" for x in t), "엔진 열 빈칸")
    need(o["summary"]["engines"].startswith("총량만"), "엔진 제공 안 됨 표시")
    need(row(t, "folding umbrella")["match_status"] == "추가 반환" and row(t, "travel umbrella")["match_status"] == "추가 반환", "추가 반환")
    need(row(t, "folding umbrella")["dup_of"] == "compact umbrella" and row(t, "travel umbrella")["dup_of"] == "compact umbrella"
         and row(t, "compact umbrella")["dup_of"] == "", "같은 시계열 중복 → 요청어 대표")
    need(row(t, "umbrella stand")["status"] == "gate", "umbrella stand 기저 부족")
    need("rounded" in (ROOT / "SKILL.md").read_text(encoding="utf-8") and "반올림" in (ROOT / "kr" / "SKILL.md").read_text(encoding="utf-8"), "미국 반올림 한계 문구(영문·한국어판)")


def chk_C07(c, o):
    sp = rd(o["dir"] / "same_period.csv")
    need({"sum_2024", "sum_2025", "sum_2026"} <= set(sp[0]), "연도별 동기간 열")
    need(all(x["status_2026"] == "ok" for x in sp), "결측 없는 연도는 계산")
    r = row(o["table"], "야채죽")
    need(r["vol_12m_gg"] == "" and r["status"] == "gate", "야채죽 구글 빈칸·기저 부족")
    # 결측 연도는 계산 불가 (S01 픽스처로)
    tmp = pathlib.Path(o["dir"]).parent / "c07_s01"; tmp.mkdir()
    s01 = {"id": "C07b", "input": {"keywords": c["input"]["keywords"], "gl": "kr", "period": {"same_period_years": 3}},
           "fixture": "fixtures/s01_missing_month_in_window.json"}
    o2 = build_case(s01, tmp)
    m = row(rd(o2["dir"] / "same_period.csv"), "팥죽")
    need(m["sum_2026"] == "" and m["status_2026"].startswith("계산 불가") and m["status_2025"] == "ok", "결측 연도 계산 불가")


def chk_C08(c, o):
    ms = months_of(o["dir"])
    need(ms == [f"2026-{i:02d}" for i in range(1, 11)], f"2026-01~10 ({ms[:1]}~{ms[-1:]})")
    need(o["summary"]["ref_month"] == "2026-11", "기준월은 머리에")
    need(row(o["table"], "겨울 이불")["requested_as"] == "겨울이불", "겨울이불 → 겨울 이불")


def chk_C09(c, o):
    need(len(months_of(o["dir"])) == 48, "48개월")
    t = o["table"]
    for kw in ("연탄", "손난로"):
        y = hyoy(fx(c, kw), "2026-10")
        need(y is not None and y < 0 and same_value(str(y), row(t, kw)["yoy_3m"]), f"{kw} 감소 {row(t, kw)['yoy_3m']}")
    need(row(t, "연탄")["peak_month_12m"] == "2025-12" and row(t, "손난로")["peak_month_12m"] == "2026-01", "정점 월")


def chk_C10(c, o):
    t = o["table"]
    for g, mem in c["input"]["groups"].items():
        for k in mem:
            need(row(t, k)["group"] == g, f"{k} 그룹 {g}")
    need(row(t, "참두립")["match_status"] == "미반환", "참두립 미반환")
    for k in ("냉이", "달래", "봄동"):
        need(row(t, k)["peak_month_12m"] == "2026-03", f"{k} 정점 3월")
    for k in ("머위", "취나물"):
        need(row(t, k)["peak_month_12m"] == "2026-04", f"{k} 정점 4월")
    gs = {g["group"]: g for g in rd(o["dir"] / "groups.csv")}
    s3 = sum(hsum(fx(c, k), "2026-11", 12) for k in ("냉이", "달래", "봄동"))
    need(gs["3월"]["vol_12m_low"] == gs["3월"]["vol_12m_high"] == str(s3), "3월 그룹 합")
    need(gs["4월"]["unreturned"] == "참두립", "그룹 안 미반환 표시")
    need("그룹" in sheet_names(o["dir"] / "table.xlsx"), "그룹 입력이 있으면 «그룹» 시트")


def chk_C11(c, o):
    tmp = pathlib.Path(o["dir"]).parent
    (tmp / "claims.json").write_text(json.dumps(c["input"]["claims"], ensure_ascii=False), encoding="utf-8")
    run("verify_claims.py", tmp / "claims.json", "--table", o["dir"] / "table.csv", "-o", tmp / "verdicts.csv", cwd=tmp)
    v = {r["id"]: r for r in rd(tmp / "verdicts.csv")}
    obs = hsum(fx(c, "보리차"), "2026-11", 12)
    claim = c["input"]["claims"][0]["value"]
    need(v["a"]["verdict"] == "맞음" and v["a"]["observed"] == str(obs) and same_value(str(round(obs / claim - 1, 4)), v["a"]["diff"]), f"a {v['a']}")
    need(v["b"]["verdict"] == "확인 불가" and "기저" in v["b"]["reason"], f"b {v['b']}")
    need(v["c"]["verdict"] == "다름" and same_value(str(hyoy(fx(c, "생수"), "2026-10")), v["c"]["observed"]), f"c {v['c']}")
    need(v["d"]["verdict"] == "확인 불가" and "판매" in v["d"]["reason"], f"d {v['d']}")
    need(all(r["label"] and r["reason"] for r in v.values()) and all(v[k]["period"] for k in "abc"), "근거·기간·라벨")
    need(v["e"]["verdict"] == "확인 불가" and "기간 불일치" in v["e"]["reason"] and v["e"]["latest_value"] == str(obs), f"e {v['e']}")


def chk_S01(c, o):
    r = row(o["table"], "팥죽")
    need(r["vol_12m"] == "" and r["status"] == "na" and r["yoy_3m"] == "", "계산 불가")
    need("2026-09 네이버 미제공" in r["missing_reason"] and "데이터 공백" in r["label"], f"missing_reason {r['missing_reason']}")


def chk_S02(c, o):
    need(o["summary"]["identical_rows_merged"] == 1 and "완전 중복 행 합침 1" in o["stdout"], "중복 1행 합침 알림")


def chk_S03(c, o):
    t = o["table"]
    need(row(t, "손난로")["last_month_flag"].startswith("이상의심"), "손난로 마지막 달 의심")
    s = fx(c, "손난로")
    need(same_value(str(hyoy(s, "2026-10")), row(t, "손난로")["yoy_3m"]) and same_value(str(hyoy(s, "2026-11")), row(t, "손난로")["yoy_3m_incl_last"]),
         "기본 지표(마지막 달 제외)는 영향 없음 · 포함 지표만 바뀜")
    need(o["summary"]["last_month_suspect_shared_rule"] == o["summary"]["last_month_suspect_check_refmonth"], "check_refmonth와 같은 판정")


def chk_X01(c, o):
    sm = o["summary"]
    for k, v in c["expect_counts"].items():
        need(sm[k] == v, f"{k}: 기대 {v} ≠ {sm[k]}")
    t = o["table"]
    need(all(x["match_status"] == "추가 반환" for x in t if x.get("possible_match")), "possible_match는 추가 반환 행에만")
    need(any(x.get("possible_match") for x in t), "미반환과 비슷한 추가 반환에 후보 표시")
    need(sum(1 for x in t if x["match_status"] == "미반환") == 86, "미반환 행은 그대로(자동 합치지 않음)")
    need(o["secs"] < 30, f"실행 시간 {o['secs']:.1f}초")
    need(sm["cost_detail"]["parts"][0]["total_cost"] is None, "배열 파일은 비용 미기록으로 남김")


def chk_X02(c, o):
    tmp = pathlib.Path(o["dir"]).parent / "c10"; tmp.mkdir()
    ref = build_case({"id": "C10b", "input": {"keywords": ["달래", "봄동", "냉이"], "gl": "kr"}, "fixture": "fixtures/c10.json"}, tmp)
    for k in ("달래", "봄동", "냉이"):
        need(row(o["table"], k)["vol_12m"] == row(ref["table"], k)["vol_12m"], f"{k} 배열 파일 값 = 봉투 값")


def files_of(store):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in store.iterdir()}


def dp(store, *args, ok=(0,), cwd):
    """diff_previous.py 실행 + 기존 파일을 하나도 고치지 않았는지(새 파일만 생겼는지) 확인"""
    before = files_of(store) if store.is_dir() else {}
    r = run("diff_previous.py", args[0], "--store", store, *args[1:], cwd=cwd, ok=ok)
    after = files_of(store)
    changed = [k for k, h in before.items() if after.get(k) != h]
    need(not changed, f"{args[0]}: 기존 파일을 고쳤다(드라이브는 덮어쓰기 불가) {changed}")
    return r, sorted(set(after) - set(before))


def regular(cases, tmp):
    wl = TS / "fixtures" / "watchlist_v1.csv"
    store = tmp / "store"
    run("parse_input.py", "--file", wl, "--gl", "kr", "--today", QAT, "-o", tmp / "request.json", cwd=tmp)
    req = json.loads((tmp / "request.json").read_text(encoding="utf-8"))
    need(req["groups"].get("냉이") == "3월", "watchlist 그룹 열")
    def table_from(fix, name):
        run("merge_responses.py", TS / fix, "--request", tmp / "request.json", "-o", tmp / f"{name}.json", cwd=tmp)
        run("build_table.py", tmp / f"{name}.json", "--request", tmp / "request.json", "--queried-at", QAT, "--outdir", tmp / name, cwd=tmp)
        return tmp / name / "table.csv"
    def log_results():
        st = json.loads(run("diff_previous.py", "status", "--store", store, cwd=tmp).stdout)
        return st, [x["result"] for x in (rd(store / f) for f in st["run_log_files"]) for x in x]
    # R01 — 등록
    t1 = table_from("fixtures/s04_regular_prev_ref2026-10.json", "reg")
    compare_expected(TS / "expected" / "s04_regular_prev_ref2026-10.csv", rd(t1))
    _, new = dp(store, "register", "--name", "봄나물", "--table", t1, "--request", tmp / "request.json",
                "--now", "2026-11-23T09:00:00", "--calls", 1, "--credits", 2, cwd=tmp)
    need(new == ["run_log_20261123-0900.csv", "settings_20261123-0900.csv", "snapshot_2026-10.csv", "watchlist_20261123-0900.csv"],
         f"등록 파일 {new}")
    # R01 — 기준월 확인 (새 달) · 전체 조회·비교를 같은 분에 → run_log 이름이 겹치지 않아야 한다
    _, new = dp(store, "probe", "--name", "봄나물", "--probe", TS / "fixtures/s05_regular_probe_same_ref.json",
                "--now", "2026-12-23T09:00:00", "--credits", 2, cwd=tmp)
    need(new == ["run_log_20261223-0900.csv"], f"probe 파일 {new}")
    t2 = table_from("fixtures/c10.json", "new")
    _, new = dp(store, "diff", "--name", "봄나물", "--table", t2, "--now", "2026-12-23T09:00:30",
                "--calls", 1, "--credits", 2, cwd=tmp)
    need(new == ["changes_2026-11.csv", "run_log_20261223-0900_2.csv", "snapshot_2026-11.csv"], f"diff 파일 {new}")
    ch = rd(store / "changes_2026-11.csv")
    n = compare_expected(TS / "expected" / "r01_changes.csv", [dict(r, match_status="") for r in ch])
    need(row(ch, "참두립")["direction"] == "미반환 지속", "참두립 미반환 지속")
    st, res = log_results()
    need(res == ["ok", "새 달", "ok"], f"run_log 합친 결과 {res}")
    # R02 — 새 달 없음: run_log 한 파일만 새로 생긴다
    r, new = dp(store, "probe", "--name", "봄나물", "--probe", TS / "fixtures/s05_regular_probe_same_ref.json",
                "--now", "2026-12-30T09:00:00", "--credits", 2, cwd=tmp, ok=(10,))
    need(new == ["run_log_20261230-0900.csv"], f"새 달 없음인데 다른 파일이 생겼다 {new}")
    st, res = log_results()
    need(res[-1] == "새 달 없음" and st["last"]["calls"] == "1", "run_log 새 달 없음 1줄 · 조회 1회")
    # 실패 기록 → 이어서
    dp(store, "fail", "--name", "봄나물", "--step", "전체 조회", "--note", "Lima 부족", "--now", "2027-01-23T09:00:00", cwd=tmp)
    st, _ = log_results()
    need(st["resume_from"] == "전체 조회" and st["latest_snapshot"] == "2026-11", "실패 단계부터 이어서 · 스냅샷 유지")
    return n


def regular_files(tmp):
    """R03 — 폴더에 같은 종류 파일이 여러 개일 때 올바른 것을 고르는지 (드라이브: 새 파일만 쌓이는 구조)"""
    wl = TS / "fixtures" / "watchlist_v1.csv"
    store = tmp / "store"
    run("parse_input.py", "--file", wl, "--gl", "kr", "--today", QAT, "-o", tmp / "request.json", cwd=tmp)
    def table_from(fix, name):
        run("merge_responses.py", TS / fix, "--request", tmp / "request.json", "-o", tmp / f"{name}.json", cwd=tmp)
        run("build_table.py", tmp / f"{name}.json", "--request", tmp / "request.json", "--queried-at", QAT, "--outdir", tmp / name, cwd=tmp)
        return tmp / name / "table.csv"
    t1 = table_from("fixtures/s04_regular_prev_ref2026-10.json", "reg")
    t2 = table_from("fixtures/c10.json", "new")
    dp(store, "register", "--name", "봄나물", "--table", t1, "--request", tmp / "request.json", "--now", "2026-11-23T09:00:00", cwd=tmp)
    dp(store, "diff", "--name", "봄나물", "--table", t2, "--now", "2026-12-23T09:00:00", cwd=tmp)
    # (a) 같은 달 재실행 → _r2 접미사, 원래 파일은 그대로
    r_, new = dp(store, "diff", "--name", "봄나물", "--table", t2, "--now", "2026-12-23T09:30:00", cwd=tmp, ok=(11,))
    need(new == ["run_log_20261223-0930.csv"], f"공통 기준월이 그대로인데 snapshot·changes를 만들었다 {new}")
    _, new = dp(store, "diff", "--name", "봄나물", "--table", t2, "--now", "2026-12-23T10:00:00", "--allow-same-month", cwd=tmp)
    need("snapshot_2026-11_r2.csv" in new and "changes_2026-11_r2.csv" in new, f"같은 달 재실행 접미사 {new}")
    need(rd(store / "changes_2026-11_r2.csv")[0]["prev_ref_month"] == "2026-10", "재실행도 지난달(2026-10)과 비교")
    # 가장 늦은 재실행본을 쓰는지 보려고 _r10 을 만든다(이름순이면 _r2 가 _r10 보다 늦다 — 숫자로 골라야 한다)
    snap = rd(store / "snapshot_2026-11_r2.csv")
    for r_ in snap:
        if r_["keyword"] == "냉이":
            r_["vol_12m"] = "7"
    with open(store / "snapshot_2026-11_r10.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(snap[0].keys())); w.writeheader(); w.writerows(snap)
    st = json.loads(run("diff_previous.py", "status", "--store", store, cwd=tmp).stdout)
    need(st["latest_snapshot_file"] == "snapshot_2026-11_r10.csv", f"최신 스냅샷 {st['latest_snapshot_file']}")
    # (b) watchlist 여러 개: 예전 이름 watchlist.csv · 등록보다 이른 이름의 파일 · 등록본(11/23) → watchlist 명령은 등록본 위에 새 파일
    with open(store / "watchlist.csv", "w", encoding="utf-8-sig", newline="") as f:
        f.write("keyword,group\n옛목록,\n")
    with open(store / "watchlist_20261101-0000.csv", "w", encoding="utf-8-sig", newline="") as f:
        f.write("keyword,group\n중간목록,\n")
    _, new = dp(store, "watchlist", "--add", "쑥", "--group", "4월", "--remove", "참두립", "--now", "2026-12-24T08:00:00", cwd=tmp)
    need(new == ["watchlist_20261224-0800.csv"], f"watchlist 새 파일 {new}")
    cur = rd(store / "watchlist_20261224-0800.csv")
    ks = [r_["keyword"] for r_ in cur]
    need("쑥" in ks and "참두립" not in ks and "냉이" in ks and not {"중간목록", "옛목록"} & set(ks),
         f"watchlist 명령이 이름이 가장 늦은 목록(watchlist_20261123-0900)을 바탕으로 하지 않았다 {ks}")
    # (c) 다음 달(2026-12) diff: 지난 스냅샷 = 2026-11 중 가장 늦은 _r10, 목록 = 가장 늦은 watchlist
    t3 = tmp / "t3.csv"
    rows3 = rd(t2)
    for r_ in rows3:
        r_["ref_month"] = "2026-12"
    with open(t3, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows3[0].keys())); w.writeheader(); w.writerows(rows3)
    _, new = dp(store, "diff", "--name", "봄나물", "--table", t3, "--now", "2027-01-23T09:00:00", cwd=tmp)
    ch = rd(store / "changes_2026-12.csv")
    need(row(ch, "냉이")["prev_vol_12m"] == "7", f"지난 스냅샷으로 _r10 을 쓰지 않았다 (냉이 prev {row(ch, '냉이')['prev_vol_12m']})")
    req_ = {r_["requested"]: r_["direction"] for r_ in ch}
    need(req_.get("쑥") == "새로 등록" and "참두립" not in req_ and "옛목록" not in req_, f"가장 늦은 watchlist 사용 {sorted(req_)}")
    # (d) run_log 여러 개: 예전 run_log.csv 는 가장 앞, 같은 분 _2 는 원본 뒤, 마지막 줄 기준으로 이어하기
    with open(store / "run_log.csv", "w", encoding="utf-8-sig", newline="") as f:
        f.write("run_at,name,step,result,prev_ref_month,ref_month,calls,credits,note\n2026-10-01T00:00:00,봄나물,전체 조회,failed,,,,,옛 기록\n")
    with open(store / "run_log_dup2.csv", "w", encoding="utf-8-sig", newline="") as f:   # 드라이브 같은 이름 둘째 사본
        f.write("run_at,name,step,result,prev_ref_month,ref_month,calls,credits,note\n2026-10-02T00:00:00,봄나물,전체 조회,failed,,,,,옛 기록 사본\n")
    dp(store, "fail", "--name", "봄나물", "--step", "저장", "--note", "드라이브 승인 대기", "--now", "2027-01-23T09:00:10", cwd=tmp)
    st = json.loads(run("diff_previous.py", "status", "--store", store, cwd=tmp).stdout)
    files = st["run_log_files"]
    need(files[:2] == ["run_log.csv", "run_log_dup2.csv"] and files.index("run_log_20270123-0900.csv") < files.index("run_log_20270123-0900_2.csv"),
         f"run_log 순서 {files}")
    need(st["resume_from"] == "저장" and st["last"]["note"] == "드라이브 승인 대기", f"이어하기 {st['resume_from']}")
    need(st["watchlist"] == "watchlist_20261224-0800.csv", f"현재 watchlist {st['watchlist']}")


# ── v0.2.0 새 사례 (리뷰 반영) ──────────────────────────────────────────────
def months48(ref="2026-11"):
    from trend_yoy import window
    return window(ref, 48)


def write_json(p, o):
    p.write_text(json.dumps(o, ensure_ascii=False), encoding="utf-8")
    return p


def pipeline(tmp, kws, data, gl="kr", extra_parse=(), extra_build=(), name="out"):
    kwf = write_json(tmp / f"{name}_kw.json", kws)
    run("parse_input.py", "--file", kwf, "--gl", gl, "--today", QAT, "-o", tmp / f"{name}_req.json", *extra_parse, cwd=tmp)
    write_json(tmp / f"{name}_resp.json", data)
    run("merge_responses.py", tmp / f"{name}_resp.json", "--request", tmp / f"{name}_req.json", "-o", tmp / f"{name}_m.json", cwd=tmp)
    od = tmp / name
    r = run("build_table.py", tmp / f"{name}_m.json", "--request", tmp / f"{name}_req.json", "--queried-at", QAT, "--outdir", od,
            *extra_build, cwd=tmp)
    return od, rd(od / "table.csv"), r.stdout


def case_V01(tmp):
    """A — 검증 모드 차단급 3건: 결측 부분합·0 대 0·비율 방향+고정 5%p, 그리고 주장 조건 고정."""
    from verify_claims import judge
    ms = months48()
    flat = [{"month": m, "gg": 1000, "nv": 1000, "total": 2000} for m in ms if m != "2026-10"]
    flat.insert(ms.index("2026-10"), {"month": "2026-10", "gg": 1000, "nv_code": 1})   # 10월 네이버 결측
    zero = [{"month": m, "gg": 0, "nv": 0, "total": 0} for m in ms]
    full = [{"month": m, "gg": 1000, "nv": 1000, "total": 2000} for m in ms]
    data = [{"keyword": "평탄", "ads_metrics": {}, "monthly_volume": flat},
            {"keyword": "영", "ads_metrics": {}, "monthly_volume": zero},
            {"keyword": "꽉참", "ads_metrics": {}, "monthly_volume": full}]
    od, t, _ = pipeline(tmp, ["평탄", "영", "꽉참"], data)
    r = row(t, "평탄")
    need(r["sum_3m"] == "" and r["avg_3m"] == "" and r["status_incl_last"] == "na", f"결측 창 부분합이 남았다 sum_3m={r['sum_3m']}")
    need(r["vol_12m"] == "" and r["avg_12m"] == "" and r["sum_6m"] == "" and "2026-10" in r["missing_reason"], "결측이면 12·6개월 합·평균 공란 + 사유")
    need(r["sum_3m_gg"] == "3000" and r["sum_3m_nv"] == "", "엔진별: 구글은 계산, 네이버는 결측이라 공란")
    P = lambda a, b: {"from": a, "to": b}
    K = {"gl": "kr", "engine": "total"}
    cl = [dict(id="p1", keyword="평탄", metric="sum_3m", value=4000, unit="건", period=P("2026-09", "2026-11"), **K),
          dict(id="z0", keyword="영", metric="vol_12m", value=0, unit="건", period=P("2025-12", "2026-11"), **K),
          dict(id="z1", keyword="꽉참", metric="vol_12m", value=0, unit="건", period=P("2025-12", "2026-11"), **K),
          dict(id="n1", keyword="꽉참", metric="vol_12m", value=24000, unit="건", period=P("2025-12", "2026-11")),
          dict(id="g1", keyword="꽉참", metric="vol_12m", value=24000, unit="건", period=P("2025-12", "2026-11"), gl="jp", engine="total"),
          dict(id="w1", keyword="꽉참", metric="vol_12m", value=24000, unit="건", period=P("2025-01", "2025-12"), **K),
          dict(id="e1", keyword="꽉참", metric="vol_12m", value=12000, unit="건", period=P("2025-12", "2026-11"), gl="kr", engine="nv"),
          dict(id="u1", keyword="꽉참", metric="vol_12m", value=24000, unit="%", period=P("2025-12", "2026-11"), **K)]
    write_json(tmp / "claims.json", cl)
    run("verify_claims.py", tmp / "claims.json", "--table", od / "table.csv", "-o", tmp / "v.csv", cwd=tmp)
    v = {x["id"]: x for x in rd(tmp / "v.csv")}
    need(v["p1"]["verdict"] == "확인 불가" and "결측" in v["p1"]["reason"], f"부분합 4,000을 맞음으로 판정 {v['p1']}")
    need(v["z0"]["verdict"] == "맞음", f"0 대 0 {v['z0']}")
    need(v["z1"]["verdict"] == "다름" and v["z1"]["diff"] == "24000" and "inf" not in json.dumps(v["z1"]).lower(), f"0 대 양수 {v['z1']}")
    need(v["n1"]["verdict"] == "확인 불가" and "조건 누락" in v["n1"]["reason"], "시장·엔진 없는 주장")
    need(v["g1"]["verdict"] == "확인 불가" and "시장 불일치" in v["g1"]["reason"], "시장 불일치")
    need(v["w1"]["verdict"] == "확인 불가" and "기간 불일치" in v["w1"]["reason"] and v["w1"]["latest_value"] == "24000", "기간 불일치 + 지금 값")
    need(v["e1"]["verdict"] == "맞음" and v["e1"]["observed"] == "12000", f"엔진 지정(네이버) {v['e1']}")
    need(v["u1"]["verdict"] == "확인 불가" and "단위" in v["u1"]["reason"], "단위 불일치")
    need(all(x["queried_at"] == QAT for x in v.values() if x["matched_keyword"]), "판정에 조회일")
    # 비율 — 방향 + 고정 5%p (경계 5%p · 5.01%p · 보합 · 방향 반대 · 예전 오판 +100% vs +108%)
    def T(obs, kw="가"):
        return [{"keyword": kw, "canonical": kw, "requested_as": kw, "match_status": "요청 일치", "gl": "kr",
                 "ref_month": "2026-11", "queried_at": QAT, "yoy_3m": obs, "status": "ok"}]
    R = dict(metric="yoy_3m", unit="%", period=P("2026-08", "2026-10"), **K, keyword="가")
    cases = [("0.15", 0.10, "맞음", "경계 5%p"), ("0.1501", 0.10, "다름", "5.01%p"), ("0.05", 0.10, "맞음", "아래 경계 5%p"),
             ("0.0499", 0.10, "다름", "아래 5.01%p"), ("0.03", "보합", "맞음", "보합 ±5%p 안"), ("-0.05", 0, "맞음", "보합 경계"),
             ("0.0501", 0, "다름", "보합 밖"), ("-0.02", 0.02, "다름", "방향 반대(차이 4%p)"), ("1.08", 1.0, "다름", "+100% 대 +108%"),
             ("-0.22", -0.2, "맞음", "감소 같은 방향 2%p")]
    for obs, val, want, why in cases:
        got = judge(dict(R, id=why, value=val), T(obs), 0.10)
        need(got["verdict"] == want, f"비율 {why}: 실측 {obs} 주장 {val} → {got['verdict']} (기대 {want}) {got['reason']}")
    two = T("0.1", "가") + [dict(T("0.3", "가 ")[0], keyword="가 ", canonical="가", requested_as="")]
    got = judge(dict(R, id="m", value=0.1), two, 0.10)
    need(got["verdict"] == "확인 불가" and "후보 여러 개" in got["reason"], f"다중 후보 {got}")
    return "부분합 차단 · 0 대 0/양수 · 비율 경계 10건 · 다중 후보·시장·기간·엔진·단위 고정"


def case_P01(tmp):
    """B — 엑셀/CSV 열 판단: 둘째 열을 무조건 그룹으로 읽지 않는다."""
    from xlsx_lite import write_xlsx
    files = {"a.csv": "키워드,검색량,비고\n털장갑,100,\n목도리,\"1,200\",메모\n",
             "b.csv": "털장갑,100\n목도리,200\n",
             "c.csv": "냉이,3월\n달래,3월\n머위,4월\n",
             "d.csv": "검색어,분류\n냉이,3월\n머위,4월\n",
             "e.csv": "털장갑,겨울 소품\n목도리,방한용품\n",
             "f.csv": "순위,검색어\n1,냉이\n2,달래\n"}
    for n, body in files.items():
        (tmp / n).write_text(body, encoding="utf-8")
    write_xlsx(tmp / "g.xlsx", [("목록", [["키워드", "검색량"], ["귤", 5000], ["감귤", 3000]])])
    def parse(f, *extra):
        r = run("parse_input.py", "--file", tmp / f, "--today", QAT, "-o", tmp / f"{f}.json", *extra, cwd=tmp)
        return json.loads((tmp / f"{f}.json").read_text(encoding="utf-8")), r.stdout
    q, out = parse("a.csv"); need(q["keywords"] == ["털장갑", "목도리"] and q["groups"] == {} and "검색량" in out, f"키워드,검색량,비고 → 그룹 없음 {q['groups']}")
    q, out = parse("b.csv"); need(q["groups"] == {} and "숫자" in out, f"머리줄 없는 숫자 둘째 열 → 그룹 아님 {q['groups']}")
    q, _ = parse("c.csv"); need(q["groups"] == {"냉이": "3월", "달래": "3월", "머위": "4월"}, f"되풀이되는 글 → 그룹 {q['groups']}")
    q, _ = parse("d.csv"); need(q["keywords"] == ["냉이", "머위"] and q["groups"] == {"냉이": "3월", "머위": "4월"}, "검색어·분류 머리줄")
    q, out = parse("e.csv"); need(q["groups"] == {} and "애매" in out, "되풀이 없는 글 → 애매 → 그룹 없음 + 안내")
    q, _ = parse("e.csv", "--group-col", "2"); need(q["groups"] == {"털장갑": "겨울 소품", "목도리": "방한용품"}, "--group-col로 지정")
    q, _ = parse("f.csv"); need(q["keywords"] == ["냉이", "달래"] and q["groups"] == {}, f"키워드가 둘째 열 {q['keywords']}")
    q, _ = parse("g.xlsx"); need(q["keywords"] == ["귤", "감귤"] and q["groups"] == {}, f"xlsx 키워드,검색량 {q}")
    q, _ = parse("c.csv", "--no-group"); need(q["groups"] == {}, "--no-group")
    return "머리줄·숫자 열·되풀이 판단 · 애매하면 그룹 없음 + 안내 · --col/--group-col/--no-group · xlsx"


def hand(series_rows, kw):
    return {m["month"]: m for m in next(d for d in series_rows if d["keyword"] == kw)["monthly_volume"]}


def case_M01(tmp):
    """C — 평균·6개월·엔진별 3개월·48개월 계절 피크·유효 개월 수를 손계산(독립 구현)과 대조. 기존 12개월 합 유지."""
    from trend_yoy import shift
    raw = json.loads((TS / "fixtures" / "x02_3_download.json").read_text(encoding="utf-8"))
    od, t, _ = pipeline(tmp, ["냉이", "달래", "봄동"], raw)
    ref = "2026-11"
    n = 0
    for kw in ("냉이", "달래", "봄동"):
        s, r = hand(raw, kw), row(t, kw)
        W = lambda end, k, key="total": [s[shift(end, i)][key] for i in range(k)]
        need(int(r["vol_12m"]) == sum(W(ref, 12)), f"{kw} 12개월 합 {r['vol_12m']}")
        exp = {"avg_12m": round(sum(W(ref, 12)) / 12, 1), "sum_6m": sum(W(ref, 6)), "avg_6m": round(sum(W(ref, 6)) / 6, 1),
               "avg_3m": round(sum(W(ref, 3)) / 3, 1), "avg_3m_ex_last": round(sum(W(shift(ref, 1), 3)) / 3, 1),
               "sum_6m_gg": sum(W(ref, 6, "gg")), "sum_6m_nv": sum(W(ref, 6, "nv")),
               "sum_3m_gg": sum(W(ref, 3, "gg")), "sum_3m_nv": sum(W(ref, 3, "nv")),
               "avg_12m_gg": round(sum(W(ref, 12, "gg")) / 12, 1), "avg_12m_nv": round(sum(W(ref, 12, "nv")) / 12, 1),
               "valid_months_12m": 12, "valid_months_48m": 48}
        for key in ("gg", "nv"):
            c_, p_ = sum(W(shift(ref, 1), 3, key)), sum(W(shift(ref, 13), 3, key))
            exp[f"yoy_3m_{key}"] = round(c_ / p_ - 1, 4) if p_ >= 3000 else ""
        for col, e in exp.items():
            need(same_value(str(e), r[col]), f"{kw}.{col}: 손계산 {e} ≠ {r[col]}"); n += 1
        # 48개월 정점과 해마다 정점(기준월로 끝나는 12개월 창 4개)
        allm = [shift(ref, i) for i in range(47, -1, -1)]
        best = max(s[m]["total"] for m in allm)
        need(r["peak_month_48m"] == "|".join(m for m in allm if s[m]["total"] == best), f"{kw} 48개월 정점")
        yp = []
        for k in (3, 2, 1, 0):
            w = [shift(shift(ref, 12 * k), i) for i in range(11, -1, -1)]
            b = max(s[m]["total"] for m in w); yp.append(next(m for m in w if s[m]["total"] == b))
        need(r["season_peak_by_year"] == "|".join(yp), f"{kw} 해마다 정점 {r['season_peak_by_year']} ≠ {yp}"); n += 2
    need(row(t, "냉이")["season_peak_month"] == "03" and row(t, "냉이")["season_repeat"] == "4/4" and row(t, "냉이")["season_pattern"] == "매년 반복", "냉이 매년 3월")
    need(row(t, "달래")["season_repeat"] == "3/4" and row(t, "달래")["season_pattern"] == "대체로 반복", "달래 4년 중 3번 3월")
    need(row(t, "봄동")["season_pattern"] == "반복 없음", "봄동 정점 달이 해마다 다름")
    # 결측이 있으면 평균·합 공란과 사유 (S01 픽스처)
    s01 = json.loads((TS / "fixtures" / "s01_missing_month_in_window.json").read_text(encoding="utf-8"))
    _, t2, _ = pipeline(tmp, ["팥죽"], s01, name="s01")
    r = row(t2, "팥죽")
    need(r["avg_12m"] == "" and r["avg_3m"] == "" and r["sum_6m"] == "" and r["avg_6m"] == "" and r["valid_months_12m"] == "11"
         and "2026-09" in r["missing_reason"], f"결측 → 평균·합 공란 {r['avg_12m']!r} {r['valid_months_12m']}")
    need(r["table_schema"] == "svt-table/v2" and r["gl"] == "kr" and "12개월 2025-12~2026-11" in r["period_note"], "표 규격·시장·관측 기간 열")
    return f"3개 키워드 손계산 {n}칸 일치 · 계절 반복 3갈래(매년·대체로·없음) · 결측 시 공란"


def case_D01(tmp):
    """D — 임의 기간 창(합·평균·전년 대비)과 기준월 이후 «미반영»."""
    raw = json.loads((TS / "fixtures" / "x02_3_download.json").read_text(encoding="utf-8"))
    od, t, out = pipeline(tmp, ["냉이", "달래", "봄동"], raw, extra_parse=("--from", "2026-01", "--to", "2026-08"),
                          extra_build=("--same-period-years", "2", "--same-months", "01-08", "--xlsx"))
    s = hand(raw, "냉이"); r = row(t, "냉이")
    cur = sum(s[f"2026-{m:02d}"]["total"] for m in range(1, 9)); prev = sum(s[f"2025-{m:02d}"]["total"] for m in range(1, 9))
    need(r["custom_sum"] == str(cur) and r["custom_sum_prev_year"] == str(prev) and same_value(str(round(cur / prev - 1, 4)), r["custom_yoy"])
         and r["custom_months"] == "8" and same_value(str(round(cur / 8, 1)), r["custom_avg"]), f"1~8월 vs 전년 동기 {r['custom_sum']} {r['custom_yoy']}")
    sp = row(rd(od / "same_period.csv"), "냉이")
    need(sp["months"] == "01~08" and sp["sum_2026"] == str(cur) and sp["sum_2025"] == str(prev) and same_value(sp["yoy_last_year"], r["custom_yoy"]),
         "동기간 01~08 = 지정 기간")
    need("동기간" in sheet_names(od / "table.xlsx"), "동기간 시트")
    od2, t2, out2 = pipeline(tmp, ["냉이", "달래", "봄동"], raw, extra_parse=("--from", "2026-06", "--to", "2027-01"),
                             extra_build=("--same-period-years", "2", "--same-months", "01-12"), name="late")
    r = row(t2, "냉이")
    need(r["custom_sum"] == "" and r["custom_status"].startswith("미반영") and r["custom_months"] == "8", f"미반영 포함 창 {r['custom_status']}")
    mo = [x for x in rd(od2 / "monthly.csv") if x["keyword"] == "냉이" and x["engine"] == "total"]
    need([x["month"] for x in mo][-2:] == ["2026-12", "2027-01"] and all(x["value"] == "" and "미반영" in x["missing_reason"] for x in mo[-2:]),
         "기준월 이후 달을 자르지 않고 «미반영»")
    sm = json.loads((od2 / "summary.json").read_text(encoding="utf-8"))
    need(sm["unreflected_months"] == ["2026-12", "2027-01"] and "미반영" in out2, "요약·화면 안내")
    need(row(rd(od2 / "same_period.csv"), "냉이")["status_2026"].startswith("미반영"), "동기간 올해 12월 미반영")
    return "1~8월 vs 전년 동기 합·평균·전년 대비 · 동기간 01~08 · 기준월 이후 2개월 «미반영» 표시·안내"


def case_E01(tmp):
    """E — 정기 모드 임계값(변화 작음)·시장·그룹 종류 유지·비용 견적."""
    store = tmp / "store"
    # 일본 목록 등록 → 다음 실행 request가 jp로 유지되는지 (v0.1.x는 --gl 생략 시 kr로 돌아감)
    c06 = json.loads((TS / "fixtures" / "c06.json").read_text(encoding="utf-8"))
    od, t, _ = pipeline(tmp, ["umbrella case", "umbrella stand", "compact umbrella", "umbrella"], c06, gl="jp",
                        extra_parse=("--groups", json.dumps({"우산": {"kind": "same", "members": ["umbrella", "compact umbrella"]}}, ensure_ascii=False)))
    r = run("diff_previous.py", "register", "--store", store, "--name", "우산", "--table", od / "table.csv",
            "--request", tmp / "out_req.json", "--now", "2026-12-01T09:00:00", cwd=tmp)
    need("견적: 실행당 새 달 없음 2 · 새 달 4" in r.stdout and "약 10" in r.stdout, f"실행당·월간 견적 {r.stdout[-200:]}")
    run("diff_previous.py", "request", "--store", store, "-o", tmp / "next_req.json", "--now", "2026-12-08T09:00:00", cwd=tmp)
    nq = json.loads((tmp / "next_req.json").read_text(encoding="utf-8"))
    need(nq["gl"] == "jp" and nq["group_kinds"].get("우산") == "same" and nq["groups"].get("umbrella") == "우산", f"시장·그룹 종류 유지 {nq['gl']} {nq['group_kinds']}")
    st = json.loads(run("diff_previous.py", "status", "--store", store, cwd=tmp).stdout)
    need(st["settings"]["gl"] == "jp" and st["settings"]["th_vol_12m"] == "0.1", "status에 설정")
    # 임계값 설정 바꾸기 → 새 settings 파일, 기존 파일 그대로
    _, new = dp(store, "settings", "--th-12m", "0.001", "--now", "2026-12-09T09:00:00", cwd=tmp)
    need(new == ["settings_20261209-0900.csv"], f"설정 새 파일 {new}")
    run("diff_previous.py", "request", "--store", store, "-o", tmp / "next2.json", cwd=tmp)
    need(json.loads((tmp / "next2.json").read_text(encoding="utf-8"))["gl"] == "jp", "설정을 바꿔도 시장 유지")
    # R01 데이터로 임계값 효과: 기본(10%·20%p)이면 1건만 늘어남, 0.1%면 대부분 늘어남·줄어듦
    wl = TS / "fixtures" / "watchlist_v1.csv"
    def dirs(th):
        st_ = tmp / f"st_{th or 'def'}"
        run("parse_input.py", "--file", wl, "--gl", "kr", "--today", QAT, "-o", tmp / "wreq.json", cwd=tmp)
        tabs = []
        for fix, nm in (("fixtures/s04_regular_prev_ref2026-10.json", "a"), ("fixtures/c10.json", "b")):
            run("merge_responses.py", TS / fix, "--request", tmp / "wreq.json", "-o", tmp / f"w{nm}.json", cwd=tmp)
            run("build_table.py", tmp / f"w{nm}.json", "--request", tmp / "wreq.json", "--queried-at", QAT, "--outdir", tmp / f"w{nm}", cwd=tmp)
            tabs.append(tmp / f"w{nm}" / "table.csv")
        extra = ("--th-12m", th) if th else ()
        run("diff_previous.py", "register", "--store", st_, "--name", "봄", "--table", tabs[0], "--request", tmp / "wreq.json",
            "--now", "2026-11-23T09:00:00", *extra, cwd=tmp)
        run("diff_previous.py", "diff", "--store", st_, "--name", "봄", "--table", tabs[1], "--now", "2026-12-23T09:00:00", cwd=tmp)
        return {x["requested"]: x for x in rd(st_ / "changes_2026-11.csv")}
    d0, d1 = dirs(None), dirs("0.001")
    need(d0["취나물"]["direction"] == "늘어남" and "3개월 전년 대비 +" in d0["취나물"]["change_basis"], f"취나물 {d0['취나물']}")
    need(sum(x["direction"] == "변화 작음" for x in d0.values()) == 7, "기본 임계값: 작은 변화 7건은 «변화 작음»")
    need(d1["머위"]["direction"] == "줄어듦" and d1["봄동"]["direction"] == "늘어남", "임계값 0.1%: 작은 변화도 늘어남·줄어듦")
    need(d0["취나물"]["surge"] == "" and "급등 +50%" in d0["취나물"]["thresholds"], "급등 기준 표시")
    return "기본 10%·20%p → 8건 중 7건 «변화 작음» · 임계값 설정 유지 · 일본 목록 jp 유지 · 그룹 종류 유지 · 실행당 2/4·월간 10"


def case_R04(tmp):
    """F — 465개(+그룹 9개) 정기 갱신 재현: 등록 → 새 달 없음 → 새 달 → 2회 연속 미반환 «미반환 지속». MCP 호출 없음.
    1,000개 규모 픽스처(X01)의 요청어 앞 465개를 목록으로, 지난달 응답은 같은 응답을 2026-10까지 자른 것으로 만든다."""
    from series_dedup import canon
    reqs = json.loads((TS / "fixtures" / "x01_1000_request_keywords.json").read_text(encoding="utf-8"))[:465]
    groups = [f"묶음{i % 9 + 1}" for i in range(465)]
    with open(tmp / "watchlist_465.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(["keyword", "group"]); w.writerows(zip(reqs, groups))
    run("parse_input.py", "--file", tmp / "watchlist_465.csv", "--gl", "kr", "--today", QAT, "-o", tmp / "req.json", cwd=tmp)
    req = json.loads((tmp / "req.json").read_text(encoding="utf-8"))
    need(len(set(req["groups"].values())) == 9 and req["estimate"]["calls"] == 1, f"그룹 9개·호출 1회 {len(set(req['groups'].values()))}")
    want = {canon(k) for k in req["keywords"]}
    full = [d for d in json.loads((TS / "fixtures" / "x01_1000_download.json").read_text(encoding="utf-8"))
            if canon(d["keyword"]) in want]
    prev = [dict(d, monthly_volume=[m for m in d["monthly_volume"] if m["month"] <= "2026-10"]) for d in full]
    returned = sorted({canon(d["keyword"]) for d in full})
    drop = set(returned[:5])                      # 이번 달에만 빠진 5개 → «사라짐»(연속 1회)
    new = [d for d in full if canon(d["keyword"]) not in drop]
    def table(data, nm):
        write_json(tmp / f"{nm}.json", data)
        run("merge_responses.py", tmp / f"{nm}.json", "--request", tmp / "req.json", "-o", tmp / f"{nm}_m.json", cwd=tmp)
        t0 = time.time()
        r = run("build_table.py", tmp / f"{nm}_m.json", "--request", tmp / "req.json", "--queried-at", QAT, "--outdir", tmp / nm, cwd=tmp)
        return tmp / nm / "table.csv", json.loads((tmp / nm / "summary.json").read_text(encoding="utf-8")), time.time() - t0
    store = tmp / "store"
    t1, s1, _ = table(prev, "prev")
    need(s1["ref_month"] == "2026-10", f"지난달 기준월 {s1['ref_month']}")
    r, new_files = dp(store, "register", "--name", "목록9묶음", "--table", t1, "--request", tmp / "req.json",
                      "--now", "2026-11-09T07:41:00", "--calls", 1, "--credits", 2, cwd=tmp)
    need("새 달 4" in r.stdout and "약 10" in r.stdout, f"465개 견적 {r.stdout[-160:]}")
    first = next(d for d in prev if canon(d["keyword"]) == canon(req["keywords"][0])) if any(canon(d["keyword"]) == canon(req["keywords"][0]) for d in prev) else prev[0]
    write_json(tmp / "probe_old.json", [first])
    write_json(tmp / "probe_new.json", [next(d for d in full if d["keyword"] == first["keyword"])])
    # 주 1회: 새 달 없음 세 번(각 2크레딧) → 넷째 주 새 달
    for day in ("16", "23", "30"):
        _, nf = dp(store, "probe", "--name", "목록9묶음", "--probe", tmp / "probe_old.json", "--now", f"2026-11-{day}T07:41:00",
                   "--credits", 2, cwd=tmp, ok=(10,))
        need(nf == [f"run_log_202611{day}-0741.csv"], f"새 달 없음인데 다른 파일 {nf}")
    dp(store, "probe", "--name", "목록9묶음", "--probe", tmp / "probe_new.json", "--now", "2026-12-14T07:41:00", "--credits", 2, cwd=tmp)
    run("diff_previous.py", "request", "--store", store, "-o", tmp / "req2.json", cwd=tmp)
    req2 = json.loads((tmp / "req2.json").read_text(encoding="utf-8"))
    need(req2["keywords"] == req["keywords"] and req2["groups"] == req["groups"] and req2["gl"] == "kr", "저장 목록으로 같은 request 재구성")
    t2, s2, secs = table(new, "new")
    _, nf = dp(store, "diff", "--name", "목록9묶음", "--table", t2, "--now", "2026-12-14T07:43:00", "--calls", 1, "--credits", 2, cwd=tmp)
    need(sorted(nf) == ["changes_2026-11.csv", "run_log_20261214-0743.csv", "snapshot_2026-11.csv"], f"diff 파일 {nf}")
    ch = rd(store / "changes_2026-11.csv")
    need(len(ch) == len(req["keywords"]) and {x["group"] for x in ch} == set(groups), f"465행·그룹 9개 {len(ch)}")
    cnt = {}
    for x in ch:
        cnt[x["direction"]] = cnt.get(x["direction"], 0) + 1
    keep = [x for x in ch if x["direction"] == "미반환 지속"]
    gone = [x for x in ch if x["direction"] == "사라짐"]
    need(len(keep) == s1["unreturned"] and all(x["unreturned_streak"] == "2" and "미반환" in x["label"] for x in keep),
         f"2회 연속 미반환 {len(keep)} ≠ 지난번 미반환 {s1['unreturned']}")
    need(len(gone) == sum(1 for k in req["keywords"] if canon(k) in drop) and all(x["unreturned_streak"] == "1" for x in gone), f"사라짐 {len(gone)}")
    small = cnt.get("변화 작음", 0) + cnt.get("변화 없음", 0)
    need(small > len(ch) // 2, f"임계값 없이 대부분이 변화로 잡힌다 {cnt}")
    st = json.loads(run("diff_previous.py", "status", "--store", store, cwd=tmp).stdout)
    res = [x["result"] for f_ in st["run_log_files"] for x in rd(store / f_)]
    need(res == ["ok", "새 달 없음", "새 달 없음", "새 달 없음", "새 달", "ok"], f"실행 기록 {res}")
    credits = sum(int(x["credits"] or 0) for f_ in st["run_log_files"] for x in rd(store / f_) if x["step"] != "등록")
    need(credits == 10, f"한 달(확인 4회 + 새 달 전체 조회 1회) 크레딧 {credits}")
    return (f"465개·그룹 9개 · 새 달 없음 3회(각 2) → 새 달 · 미반환 지속 {len(keep)}개(연속 2회) · 사라짐 {len(gone)}개 · "
            + " · ".join(f"{k} {v}" for k, v in sorted(cnt.items(), key=lambda x: -x[1])) + f" · 월 10크레딧 · 표 {secs:.1f}초")


def case_Y01(tmp):
    """AR-62 결함 2 — 12·6개월 전년 대비는 표에 보이는 12·6개월 합과 같은 창(기준월까지)으로 계산한다.
    1.0.0 은 한 달 앞선 창(R−12~R−1)이라 표의 12개월 합과 다른 숫자가 나왔다(블라인드 비교 S1 q2: −13.7%·+82.4% vs 표 기간 −12.9%·+71.1%)."""
    from trend_yoy import shift
    raw = json.loads((TS / "fixtures" / "x02_3_download.json").read_text(encoding="utf-8"))
    od, t, _ = pipeline(tmp, ["냉이", "달래", "봄동"], raw)
    ref = "2026-11"
    n = 0
    for kw in ("냉이", "달래", "봄동"):
        s, r = hand(raw, kw), row(t, kw)
        W = lambda end, k: sum(s[shift(end, i)]["total"] for i in range(k))
        need(int(r["vol_12m"]) == W(ref, 12), f"{kw} 12개월 합")
        for k, col in ((12, "yoy_12m"), (6, "yoy_6m")):
            c_, p_ = W(ref, k), W(shift(ref, 12), k)
            e = round(c_ / p_ - 1, 4) if p_ >= 3000 * k // 3 else ""
            old = round(W(shift(ref, 1), k) / W(shift(ref, 13), k) - 1, 4)
            need(same_value(str(e), r[col]), f"{kw}.{col}: 표 창 손계산 {e} ≠ {r[col]} (옛 창 값 {old})"); n += 1
    sm = json.loads((od / "summary.json").read_text(encoding="utf-8"))
    yw = sm.get("yoy_windows") or {}
    need(yw.get("yoy_12m") == "2025-12~2026-11 vs 2024-12~2025-11", f"계산 창 머리 {yw.get('yoy_12m')}")
    need(yw.get("yoy_3m", "").startswith("2026-08~2026-10 vs 2025-08~2025-10"), f"3개월 창 머리 {yw.get('yoy_3m')}")
    need("12개월 전년 대비 2025-12~2026-11 vs 2024-12~2025-11" in row(t, "냉이")["period_note"], "period_note 에 12개월 비교 창")
    return f"3개 키워드 12·6개월 전년 대비 {n}칸 = 표 창 손계산 · summary.yoy_windows · period_note"


def case_Q01(tmp):
    """AR-62 결함 1 — 1차 미반환 키워드만 표기 후보로 한 번 더 조회하고, 찾은 값에는 조회 표기를 남긴다."""
    ms = months48()
    def series(base):
        return [{"month": m, "gg": base, "nv": base * 2, "total": base * 3} for m in ms]
    kws = ["호떡믹스", "털장갑ai", "딸기잼", "장우산", "고구마순"]
    first = {"data": [{"keyword": "호떡 믹스", "monthly_volume": series(100)}],
             "cost_detail": {"total_cost": 2}}
    od, t, out1 = pipeline(tmp, kws, first)
    need(sum(1 for r in t if r["match_status"] == "미반환") == 4, "1차 미반환 4개")
    need("retry_variants.py" in out1, "미반환이 있으면 재조회 안내 줄")
    req = tmp / "out_req.json"
    r = run("retry_variants.py", "plan", "--request", req, "--matching", od / "matching.csv",
            "--add", json.dumps({"딸기잼": ["딸기 잼", "딸기쨈"], "장우산": ["장 우산"], "고구마순": ["고구마 순"],
                                 "호떡믹스": ["호떡 믹스"]}, ensure_ascii=False), cwd=tmp)
    need("호떡믹스" in r.stdout and "무시" in r.stdout, "1차에 돌아온 키워드의 후보는 무시")
    rq = json.loads(req.read_text(encoding="utf-8"))
    v = rq["retry"]["variants"]
    need(v["털장갑ai"] == ["털장갑 ai"], f"자동 후보(한글↔영문 경계) {v.get('털장갑ai')}")
    need(v["딸기잼"] == ["딸기 잼", "딸기쨈"] and "호떡믹스" not in v, f"후보 {v}")
    need(all(len(x) <= 3 for x in v.values()), "키워드당 후보 3개 이하")
    pr = json.loads((tmp / "params_r1.json").read_text(encoding="utf-8"))
    need(pr["keywords"] == rq["retry"]["batch"] and pr["gl"] == "kr", "캐시 키 params_r1.json")
    # 재조회 응답: 딸기 잼(같은 canonical) · 딸기쨈(다른 표기, 순서상 뒤라 붙지 않음) · 장 우산 · 털장갑 ai 는 없음
    retry = [{"keyword": "딸기 잼", "monthly_volume": series(50)}, {"keyword": "딸기쨈", "monthly_volume": series(7)},
             {"keyword": "장 우산", "monthly_volume": series(20)}]
    write_json(tmp / "r1.json", {"data": retry, "cost_detail": {"total_cost": 2}})
    run("merge_responses.py", tmp / "out_resp.json", tmp / "r1.json", "--request", req, "-o", tmp / "m2.json", cwd=tmp)
    m2 = json.loads((tmp / "m2.json").read_text(encoding="utf-8"))
    need(m2["cost_detail"]["total_cost"] == 4, f"크레딧 1차 2 + 재조회 2 = {m2['cost_detail']['total_cost']}")
    od2 = tmp / "out2"
    run("build_table.py", tmp / "m2.json", "--request", req, "--queried-at", QAT, "--outdir", od2, cwd=tmp)
    t2 = rd(od2 / "table.csv")
    rr = row(t2, "딸기 잼")
    need(rr["match_status"] == "재조회 매칭" and rr["retry_query"] == "딸기 잼" and rr["requested_as"] == "딸기잼"
         and int(rr["vol_12m"]) == 150 * 12, f"딸기잼 ← 딸기 잼 {rr['match_status']} {rr['retry_query']}")
    need(row(t2, "장 우산")["retry_query"] == "장 우산", "장우산 ← 장 우산")
    need(row(t2, "딸기쨈")["match_status"] == "추가 반환", "다른 표기 후보는 같은 표기가 찾은 뒤에는 붙이지 않음")
    gone = [r for r in t2 if r["match_status"] == "미반환"]
    need(sorted(r["keyword"] for r in gone) == ["고구마순", "털장갑ai"], f"그래도 미반환 {[r['keyword'] for r in gone]}")
    need(all("재조회" in r["missing_reason"] and r["retry_query"] for r in gone), "미반환 행에 시도한 표기")
    need(row(t2, "호떡 믹스")["match_status"] == "표기 매칭" and not row(t2, "호떡 믹스")["retry_query"], "1차 매칭 행은 그대로")
    sm = json.loads((od2 / "summary.json").read_text(encoding="utf-8"))
    need(sm["unreturned"] == 2 and sm["retry"]["found_as"] == {"딸기잼": "딸기 잼", "장우산": "장 우산"}, f"summary.retry {sm['retry']}")
    mt = rd(od2 / "matching.csv")
    need(any(x["requested"] == "딸기잼" and x["match_status"] == "재조회 매칭" and x["retry_query"] == "딸기 잼" for x in mt), "matching.csv")
    # 다른 표기만 돌아오면 «재조회 매칭(다른 표기)» 로 붙고 라벨에 확인 문구
    req2 = tmp / "q_req.json"; rq2 = dict(rq); rq2["retry"] = {**rq["retry"], "variants": {"딸기잼": ["딸기쨈"]}, "batch": ["딸기쨈"]}
    write_json(req2, rq2)
    write_json(tmp / "r2.json", {"data": [retry[1]], "cost_detail": {"total_cost": 2}})
    run("merge_responses.py", tmp / "out_resp.json", tmp / "r2.json", "--request", req2, "-o", tmp / "m3.json", cwd=tmp)
    run("build_table.py", tmp / "m3.json", "--request", req2, "--queried-at", QAT, "--outdir", tmp / "out3", cwd=tmp)
    r3 = row(rd(tmp / "out3" / "table.csv"), "딸기쨈")
    need(r3["match_status"] == "재조회 매칭(다른 표기)" and "같은 대상인지 확인" in r3["label"], f"다른 표기 {r3['match_status']} {r3['label']}")
    # 미반환이 없으면 재조회하지 않는다(파일도 쓰지 않는다)
    (tmp / "none").mkdir()
    write_json(tmp / "none" / "req.json", {"keywords": ["호떡믹스"], "gl": "kr"})
    (tmp / "none" / "m.csv").write_text("requested,response_keyword,match_status\n호떡믹스,호떡 믹스,표기 매칭\n", encoding="utf-8")
    r = run("retry_variants.py", "plan", "--request", tmp / "none" / "req.json", "--matching", tmp / "none" / "m.csv", cwd=tmp / "none")
    need("재조회 없음" in r.stdout and not (tmp / "none" / "params_r1.json").exists()
         and "retry" not in json.loads((tmp / "none" / "req.json").read_text(encoding="utf-8")), "미반환 0 → 재조회 없음")
    return "1차 미반환 4 → 재조회 1회(후보 5) → 찾음 2(조회 표기 기록) · 그래도 미반환 2 · 크레딧 2+2 · 다른 표기 라벨"


def case_L01(tmp):
    """재평가 고칠 점 2·3 — 장표용 표(deck.csv · xlsx 첫 시트 «장표용»): 입력 행 순서 · 반환 여부 · 조회 표기 ·
    열 이름에 실제 비교 월과 마지막 달 제외 · 출처·기준월 각주 · 이 xlsx 를 다시 목록으로 넣으면 요청 키워드가 읽힌다."""
    from xlsx_lite import read_xlsx
    raw = json.loads((TS / "fixtures" / "x02_3_download.json").read_text(encoding="utf-8"))
    kws = ["봄동", "없는말", "냉이", "달래"]
    od, t, out = pipeline(tmp, kws, raw, extra_build=("--xlsx",))
    need([r["input_row"] for r in t if r["match_status"] != "추가 반환"] == ["1", "2", "3", "4"]
         and [r["keyword"] for r in t][:4] == ["봄동", "없는말", "냉이", "달래"], f"표가 입력 순서가 아니다 {[r['keyword'] for r in t]}")
    with open(od / "deck.csv", encoding="utf-8-sig", newline="") as f:
        dk = list(csv.DictReader(f))
    head = list(dk[0].keys())
    need(head[:4] == ["행", "키워드", "반환 여부", "조회 표기"], f"장표용 앞 열 {head[:4]}")
    need("12개월 합 (2025-12~2026-11)" in head and "전년 대비 3개월 (2026-08~10 vs 2025-08~10 · 마지막 달 2026-11 제외)" in head
         and "전년 대비 12개월 (2025-12~2026-11 vs 2024-12~2025-11)" in head, f"열 이름에 비교 월 {head}")
    need(dk[1]["키워드"] == "없는말" and dk[1]["반환 여부"].startswith("미반환") and dk[1]["12개월 합 (2025-12~2026-11)"] == "",
         "미반환은 0이 아니라 빈칸 + 반환 여부")
    for d, r in zip(dk, t):
        if r["match_status"] == "미반환":
            continue
        need(d["12개월 합 (2025-12~2026-11)"] == r["vol_12m"], f"{r['keyword']} 12개월 합 표와 다름")
        y = r["yoy_12m"]
        need(d["전년 대비 12개월 (2025-12~2026-11 vs 2024-12~2025-11)"] == (f"{float(y):+.1%}" if y else "기저 부족"),
             f"{r['keyword']} 12개월 전년 대비 {d}")
    sheets = sheet_names(od / "table.xlsx")
    need(sheets[:2] == ["요약", "장표용"], f"첫 시트 «요약», 둘째 «장표용» {sheets}")
    xr = read_xlsx(od / "table.xlsx", sheet="장표용")
    need(xr[0][:4] == ["행", "키워드", "반환 여부", "조회 표기"] and xr[-1][0].startswith("출처: 기준월 2026-11")
         and "마지막 달은 덜 집계됐을 수 있어서다" in xr[-1][0], f"장표용 각주 {xr[-1]}")
    info = dict((r + [""])[:2] for r in read_xlsx(od / "table.xlsx", sheet="정보")[1:])
    need("장표용" in info.get("장표에 쓸 시트", "") and "덜 집계" in info.get("마지막 달을 빼는 이유", ""), "정보 시트 안내")
    r = run("parse_input.py", "--file", od / "table.xlsx", "--gl", "kr", "--today", QAT, "-o", tmp / "again.json", cwd=tmp)
    again = json.loads((tmp / "again.json").read_text(encoding="utf-8"))["keywords"]
    need(again == kws, f"장표용 xlsx 를 다시 목록으로 넣으면 요청 키워드 {again}")
    sm = json.loads((od / "summary.json").read_text(encoding="utf-8"))
    need(sm["deck_columns"] == head and "기준월 2026-11" in sm["deck_note"], "summary.deck_columns·deck_note")
    return "입력 순서 1~4(미반환 포함) · 열 이름에 비교 월·마지막 달 제외 · 값 = 표 · 첫 시트 «장표용» + 출처 각주 · 다시 넣으면 요청 목록"


def case_N01(tmp):
    """재평가 고칠 점 4 — 같은 기준월로 다시 조회하면 «새 데이터 없음»을 맨 먼저 · 정기 등록은 예약 없이도 된다."""
    raw = json.loads((TS / "fixtures" / "x02_3_download.json").read_text(encoding="utf-8"))
    od, t, _ = pipeline(tmp, ["냉이", "달래", "봄동"], raw)
    _, _, out = pipeline(tmp, ["냉이", "달래", "봄동"], raw, extra_build=("--previous", od / "table.csv"), name="again")
    need(out.splitlines()[0].startswith("새 데이터 없음 — 기준월 2026-11 = 지난번 기준월 2026-11"), f"첫 줄 {out.splitlines()[0]}")
    sm = json.loads((tmp / "again" / "summary.json").read_text(encoding="utf-8"))
    need(sm["new_data"] is False and sm["previous_ref_month"] == "2026-11", f"summary {sm['new_data']} {sm['previous_ref_month']}")
    write_json(tmp / "old_summary.json", {"ref_month": "2026-10"})
    _, _, out2 = pipeline(tmp, ["냉이", "달래", "봄동"], raw, extra_build=("--previous", tmp / "old_summary.json"), name="newer")
    need(out2.splitlines()[0] == "새 데이터 — 기준월 2026-11 (지난번 2026-10)", f"새 달 첫 줄 {out2.splitlines()[0]}")
    need(json.loads((tmp / "newer" / "summary.json").read_text(encoding="utf-8"))["new_data"] is True, "new_data true")
    sm0 = json.loads((od / "summary.json").read_text(encoding="utf-8"))
    need(sm0["new_data"] is None and sm0["previous_ref_month"] is None, "--previous 없으면 판단 안 함")
    store = tmp / "store"
    r = run("diff_previous.py", "register", "--store", store, "--name", "봄", "--table", od / "table.csv",
            "--request", tmp / "out_req.json", "--now", "2026-12-01T09:00:00", "--no-schedule", cwd=tmp)
    st = json.loads(run("diff_previous.py", "status", "--store", store, cwd=tmp).stdout)["settings"]
    need(st["schedule"] == "예약 없음(사람이 부를 때)" and st["runs_per_month"] == "1" and st["long_csv"] == "0", f"예약 없음 설정 {st}")
    need("견적: 실행당 새 달 없음 2 · 새 달 4" in r.stdout and "예약 없음(사람이 부를 때) = 월 1회 확인" in r.stdout and "약 4" in r.stdout,
         f"예약 없음 견적 {r.stdout[-200:]}")
    probe = {"data": [d for d in raw["data"] if d["keyword"] == "냉이"]} if isinstance(raw, dict) else [d for d in raw if d["keyword"] == "냉이"]
    write_json(tmp / "probe.json", probe)
    r = run("diff_previous.py", "probe", "--store", store, "--name", "봄", "--probe", tmp / "probe.json", cwd=tmp, ok=(10,))
    need(r.stdout.startswith("새 데이터 없음 — 기준월 2026-11"), f"probe 새 데이터 없음 {r.stdout[:80]}")
    return "같은 기준월 → 첫 줄 «새 데이터 없음» · 새 달 → «새 데이터» · 예약 없이 등록(월 1회 견적 4) · probe 문구"


def case_G01(tmp):
    """재평가 고칠 점 5 — 정기 모드 긴 형식 CSV(long_YYYY-MM.csv · 선택): 켠 등록만 새 달에 만들고 올릴 파일에 넣는다."""
    wl = TS / "fixtures" / "watchlist_v1.csv"
    run("parse_input.py", "--file", wl, "--gl", "kr", "--today", QAT, "-o", tmp / "wreq.json", cwd=tmp)
    tabs = []
    for fix, nm in (("fixtures/s04_regular_prev_ref2026-10.json", "a"), ("fixtures/c10.json", "b")):
        run("merge_responses.py", TS / fix, "--request", tmp / "wreq.json", "-o", tmp / f"w{nm}.json", cwd=tmp)
        run("build_table.py", tmp / f"w{nm}.json", "--request", tmp / "wreq.json", "--queried-at", QAT, "--outdir", tmp / f"w{nm}", cwd=tmp)
        tabs.append(tmp / f"w{nm}")
    res = {}
    for on in (True, False):
        store = tmp / f"st_{on}"
        run("diff_previous.py", "register", "--store", store, "--name", "봄", "--table", tabs[0] / "table.csv",
            "--request", tmp / "wreq.json", "--now", "2026-11-23T09:00:00", *(("--long-csv",) if on else ()), cwd=tmp)
        r, new = dp(store, "diff", "--name", "봄", "--table", tabs[1] / "table.csv", "--monthly", tabs[1] / "monthly.csv",
                    "--now", "2026-12-23T09:00:00", cwd=tmp)
        res[on] = (r.stdout, new, store)
    out, new, store = res[True]
    need("long_2026-11.csv" in new and "long_2026-11.csv" in out.split("올릴 파일:")[-1], f"켠 등록: long 파일·올릴 파일 {new}")
    lg = rd(store / "long_2026-11.csv")
    mo = rd(tabs[1] / "monthly.csv")
    need(list(lg[0].keys()) == ["name", "gl", "ref_month", "queried_at", "keyword", "group", "engine", "month", "value",
                                "missing_reason", "label"], f"긴 형식 열 {list(lg[0].keys())}")
    need(len(lg) == len(mo) and all(x["name"] == "봄" and x["ref_month"] == "2026-11" for x in lg)
         and [(x["keyword"], x["engine"], x["month"], x["value"]) for x in lg] == [(x["keyword"], x["engine"], x["month"], x["value"]) for x in mo],
         "긴 형식 = monthly.csv 행 + 등록 이름")
    need(not any(x["value"] == "0" and x["missing_reason"] for x in lg), "결측을 0으로 쓰지 않음")
    need(not any(n.startswith("long_") for n in res[False][1]), "끈 등록(기본)은 long 파일 없음")
    return f"켠 등록만 long_2026-11.csv {len(lg)}줄(= monthly.csv + 등록 이름) · 올릴 파일에 포함 · 기본은 만들지 않음"


def case_K01(tmp):
    """엑셀 비교(스킬 없음 + "엑셀로 정리해줘") 후속 — 첫 시트 한국어 «요약»(답·핵심 숫자·기간별 비교·시사점·기준·결측 안내·
    월별 추이 차트) · 다른 시트 한국어 열 이름 · 영문 코드는 «열 설명»에만 · 결측은 차트에서도 0이 아니라 빈칸."""
    import re, zipfile
    from xlsx_lite import read_xlsx
    ms = months48()
    def ser(base, hole=None):
        return [({"month": m, "gg": base, "nv_code": 1} if m == hole else {"month": m, "gg": base, "nv": base * 2, "total": base * 3})
                for m in ms]
    data = {"data": [{"keyword": "호떡", "monthly_volume": ser(1000)},
                     {"keyword": "털장갑", "monthly_volume": ser(400, hole="2026-06")},
                     {"keyword": "장우산", "monthly_volume": ser(50)}], "cost_detail": {"total_cost": 2}}
    od, t, _ = pipeline(tmp, ["호떡", "털장갑", "장우산", "없는말"], data, extra_build=("--xlsx",))
    x = od / "table.xlsx"
    names = sheet_names(x)
    need(names[:3] == ["요약", "장표용", "월별"] and names[-1] == "열 설명", f"시트 구성 {names}")
    sm = read_xlsx(x, sheet="요약")
    first = [r[0] for r in sm if r]
    need(first[0] == "검색량 요약" and sm[1][0].startswith("기준월 2026-11 / 조회일"), "제목·기준월 줄")
    for sec in ("1. 질문에 대한 답", "2. 해석", "3. 핵심 숫자", "4. 기간별 비교", "5. 연도별", "6. 시사점", "7. 데이터 기준", "8. 결측 안내", "9. 월별 추이"):
        need(any(str(v).startswith(sec) for v in first), f"요약 절 없음: {sec}")
    i1 = next(k for k, v in enumerate(first) if v.startswith("1. ")); i2 = next(k for k, v in enumerate(first) if v.startswith("2. "))
    ans = [v for v in first[i1 + 1:i2] if v.startswith("· ")]
    need(3 <= len(ans) <= 5 and "미반환 1개(없는말)" in ans[0], f"답 3~5줄 {ans}")
    need(any("털장갑" in v and "2026-06" in v for v in first) and any("없는말" in v and "0건으로 적지 않았다" in v for v in first),
         "결측 안내에 결측 달·미반환")
    hr = next(k for k, r in enumerate(sm) if r and r[0] == "달")
    head = sm[hr]; jan = next(r for r in sm[hr:] if r[0] == "2026-06")
    need(jan[head.index("털장갑")] == "" and jan[head.index("호떡")] == "3000", f"차트 자료: 결측 달은 빈칸 {jan}")
    with zipfile.ZipFile(x) as z:
        ch = z.read("xl/charts/chart1.xml").decode("utf-8")
        need("<c:lineChart>" in ch and 'dispBlanksAs val="gap"' in ch, "꺾은선 차트 · 빈칸은 끊김")
        need("xl/styles.xml" in z.namelist(), "서식(천 단위 쉼표·굵은 머리줄)")
    for sh in ("전체 지표", "월별_엔진", "매칭", "정보"):
        hd = read_xlsx(x, sheet=sh)[0]
        need(not [h for h in hd if re.fullmatch(r"[a-z0-9_]+", h)], f"{sh} 머리줄에 영문 코드 {hd}")
    full = read_xlsx(x, sheet="전체 지표")
    need("정상" in full[1] and not any(v in ("ok", "gate", "na") for r in full[1:] for v in r), "상태 값 한국어")
    eng = read_xlsx(x, sheet="월별_엔진")
    need(not any(r[1] in ("total", "gg", "nv") for r in eng[1:]), "엔진 값 한국어")
    hole = [r for r in eng[1:] if r[0] == "털장갑" and r[1] == "네이버" and r[6] == "2026-06"]
    need(hole and hole[0][4] == "" and "0이 아니라 결측" in hole[0][5], f"네이버 미수집 달은 빈칸 {hole}")
    desc = read_xlsx(x, sheet="열 설명")
    need(["전체 지표", "전년 대비 12개월", "yoy_12m"] == desc[[r[2] for r in desc].index("yoy_12m")][:3], "열 설명: 시트·이름·코드")
    with open(od / "table.csv", encoding="utf-8-sig", newline="") as f:
        need(next(csv.reader(f))[:2] == ["keyword", "group"], "CSV 는 영문 코드 그대로")
    # LLM 이 질문에 맞춰 쓴 문장(--notes)
    write_json(tmp / "notes.json", {"answer": ["호떡이 가장 많다(12개월 36,000건).", "털장갑은 2026-06 결측으로 12개월 합 계산 불가.", "장우산 1,800건."],
                                    "implications": ["호떡 중심으로 장표를 짠다."]})
    run("build_table.py", tmp / "out_m.json", "--request", tmp / "out_req.json", "--queried-at", QAT, "--outdir", tmp / "nt",
        "--xlsx", "--notes", tmp / "notes.json", cwd=tmp)
    f2 = [r[0] for r in read_xlsx(tmp / "nt" / "table.xlsx", sheet="요약") if r]
    need("· 호떡이 가장 많다(12개월 36,000건)." in f2 and "1. 질문에 대한 답" in f2 and "· 호떡 중심으로 장표를 짠다." in f2
         and any(v.startswith("· 원인(") for v in f2), "--notes 문장 + 원인 안내 줄")
    return f"시트 {len(names)}장(요약 첫 시트 · 열 설명 끝) · 요약 7절 · 답 {len(ans)}줄 · 차트 결측 빈칸 · 머리줄 한국어 · --notes"


def case_K02(tmp):
    """1.1.2 고객 질문 근거 컬럼 — 네이버 비중 · 연도별 12개월 합(4개년) · 순위 · 계절 반복 · «해석» 3~5줄 · --ads «광고 지표» 시트.
    결측 달이 든 해는 빈칸, 응답에 없는 광고 값도 빈칸."""
    from xlsx_lite import read_xlsx
    from trend_yoy import shift, window
    ms = months48()
    def ser(base, step=0, hole=None):
        out = []
        for i, m in enumerate(ms):
            g, n = base + step * (i // 12), (base + step * (i // 12)) * 3
            out.append({"month": m, "gg": g, "nv_code": 1} if m == hole else {"month": m, "gg": g, "nv": n, "total": g + n})
        return out
    data = {"data": [{"keyword": "호떡", "monthly_volume": ser(1000, 200),
                      "ads_metrics": {"competition": "HIGH", "competition_index": 90, "cpc": 0.55, "low_bid_micros": 200000, "high_bid_micros": 1500000}},
                     {"keyword": "털장갑", "monthly_volume": ser(400, -50, hole="2023-03"), "ads_metrics": {"competition": "LOW"}},
                     {"keyword": "장우산", "monthly_volume": ser(2000, 0)}], "cost_detail": {"total_cost": 2}}
    od, t, _ = pipeline(tmp, ["털장갑", "호떡", "장우산"], data, extra_build=("--xlsx", "--ads"))
    r = row(t, "호떡")
    need(float(r["nv_share_12m"]) == 0.75, f"네이버 비중 {r['nv_share_12m']}")
    ref = "2026-11"
    s = {x["month"]: x for x in data["data"][0]["monthly_volume"]}
    for k in (1, 2, 3):
        e = sum(s[m]["total"] for m in window(shift(ref, 12 * k), 12))
        need(int(r[f"vol_12m_prev{k}"]) == e, f"{k}년 전 12개월 합 {r[f'vol_12m_prev{k}']} ≠ {e}")
    need(row(t, "털장갑")["vol_12m_prev3"] == "", "결측 달이 든 해는 빈칸(0 아님)")
    need([row(t, k)["rank_vol_12m"] for k in ("장우산", "호떡", "털장갑")] == ["1", "2", "3"], "순위(12개월 합)")
    need(row(t, "호떡")["rank_yoy_12m"] == "1", "순위(전년 대비)")
    x = od / "table.xlsx"
    names = sheet_names(x)
    need(["연도별", "월별_48개월", "광고 지표"] == [n for n in names if n in ("연도별", "월별_48개월", "광고 지표")], f"새 시트 {names}")
    yr = read_xlsx(x, sheet="연도별")
    ho = next(rw for rw in yr if rw[0] == "호떡"); tg = next(rw for rw in yr if rw[0] == "털장갑")
    need(ho[9] == "3년 연속 증가" and tg[2] == "" and "판단 불가" in tg[9], f"연도별 흐름·결측 {ho} {tg}")
    m48 = read_xlsx(x, sheet="월별_48개월")
    need(len(m48[0]) == 50 and m48[0][2] == "2022-12", "48개월 월별")
    ad = read_xlsx(x, sheet="광고 지표")
    ah = next(rw for rw in ad if rw[0] == "호떡"); at = next(rw for rw in ad if rw[0] == "털장갑")
    need(ah[1:6] == ["HIGH", "90", "0.55", "0.2", "1.5"] and at[1] == "LOW" and at[3] == "", f"광고 지표 {ah} {at}")
    dk = read_xlsx(x, sheet="장표용")
    need({"순위 (12개월 합)", "네이버 비중 (12개월)", "계절 반복 (4년 정점 월)"} <= set(dk[0]) and any(h.startswith("전년 12개월 합") for h in dk[0]),
         f"장표용 근거 컬럼 {dk[0]}")
    sm = [rw[0] for rw in read_xlsx(x, sheet="요약") if rw]
    i2 = sm.index(next(v for v in sm if v.startswith("2. 해석"))); i3 = sm.index(next(v for v in sm if v.startswith("3. ")))
    lines = [v for v in sm[i2 + 1:i3] if v.startswith("· ")]
    need(3 <= len(lines) <= 5 and any(v.startswith("· 추이: «호떡»") and "3년 연속 증가" in v for v in lines)
         and any(v.startswith("· 구글/네이버:") and "75%" in v for v in lines) and any(v.startswith("· 피크:") for v in lines), f"해석 줄 {lines}")
    od2, _, _ = pipeline(tmp, ["털장갑", "호떡", "장우산"], data, extra_build=("--xlsx",), name="noads")
    need("광고 지표" not in sheet_names(od2 / "table.xlsx"), "--ads 없으면 광고 지표 시트 없음")
    return f"네이버 비중 · 3년 전까지 12개월 합 · 순위 2종 · 연도별·48개월·광고 지표 시트 · 해석 {len(lines)}줄 · 결측 빈칸"


def case_K03(tmp):
    """1.1.3 채점에서 찾은 결함 — 지정 기간 상태가 엑셀에 ok·gate·na 영문으로 보임 · 작은 기저의 해마다 증감률(+2483% 등)을 해석·연도별에 씀."""
    from xlsx_lite import read_xlsx
    ms = months48()
    def ser(vals):
        return [{"month": m, "gg": v, "nv": v, "total": 2 * v} for m, v in zip(ms, vals)]
    small = [5] * 36 + [200] * 12          # 12개월 합 4,800 vs 전년 120 → 비율은 크지만 기저 부족
    big = [3000] * 48
    data = {"data": [{"keyword": "작은말", "monthly_volume": ser(small)}, {"keyword": "큰말", "monthly_volume": ser(big)}],
            "cost_detail": {"total_cost": 2}}
    od, t, _ = pipeline(tmp, ["작은말", "큰말"], data, extra_parse=("--from", "2026-03", "--to", "2026-03"), extra_build=("--xlsx",))
    x = od / "table.xlsx"
    bad = []
    for sh in ("요약", "장표용", "전체 지표", "연도별"):
        for rw in read_xlsx(x, sheet=sh):
            bad += [(sh, v) for v in rw if v in ("ok", "gate", "na")]
    need(not bad, f"영문 상태 값이 엑셀에 남음 {bad[:5]}")
    yr = read_xlsx(x, sheet="연도별")
    sm = next(rw for rw in yr if rw[0] == "작은말")
    need("기저 부족" in sm and not any(v.endswith("%") and abs(float(v[:-1])) > 1000 for v in sm if v.endswith("%")), f"연도별 작은 기저 {sm}")
    summ = [rw[0] for rw in read_xlsx(x, sheet="요약") if rw]
    need(not any("«작은말»" in v and "%" in v and v.startswith("· 추이") for v in summ), f"해석에 작은 기저 % {[v for v in summ if '작은말' in v]}")
    return "지정 기간 상태 한국어 · 작은 기저 해마다 증감률은 «기저 부족» · 해석에 % 안 씀"


NEW_CASES = [("V01", "검증 모드 차단급 — 결측 부분합·0·비율 경계·주장 조건", case_V01),
             ("P01", "입력 열 판단 — 둘째 열 그룹 오인 수정", case_P01),
             ("M01", "평균·6개월·엔진별 3개월·48개월 계절 피크 손계산", case_M01),
             ("D01", "임의 기간 창·기준월 이후 미반영", case_D01),
             ("E01", "정기 임계값·시장·그룹 종류 유지·비용 견적", case_E01),
             ("R04", "465개 정기 갱신 재현(등록→새 달 없음→새 달→미반환 지속)", case_R04),
             ("Y01", "12·6개월 전년 대비 = 표의 12·6개월 창 (AR-62)", case_Y01),
             ("Q01", "미반환 재조회 — 표기 후보 1회 · 조회 표기 기록 (AR-62)", case_Q01),
             ("L01", "장표용 표 — 입력 순서 · 반환 여부 · 열 이름에 비교 월 (재평가 2·3)", case_L01),
             ("N01", "같은 기준월 재조회 «새 데이터 없음» · 예약 없는 등록 (재평가 4)", case_N01),
             ("G01", "정기 모드 긴 형식 CSV(선택) (재평가 5)", case_G01),
             ("K01", "한국어 엑셀 — 첫 시트 «요약»·한국어 열 이름·열 설명·월별 추이 차트 (엑셀 비교 후속)", case_K01),
             ("K02", "고객 질문 근거 컬럼 — 네이버 비중·연도별·순위·계절 반복·해석·광고 지표 (1.1.2)", case_K02),
             ("K03", "채점 결함 — 지정 기간 상태 한국어 · 작은 기저 증감률 (1.1.3)", case_K03)]


def main():
    for s_ in (sys.stdout, sys.stderr):
        try:
            s_.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(); ap.add_argument("-v", action="store_true"); ap.add_argument("--only")
    a = ap.parse_args()
    cases = json.loads((TS / "cases.json").read_text(encoding="utf-8"))["cases"]
    only = set(a.only.split(",")) if a.only else None
    fails, lines = [], []
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        for c in cases:
            if only and c["id"] not in only:
                continue
            if c["mode"] == "regular":
                continue
            tmp = td / c["id"]; tmp.mkdir()
            try:
                o = build_case(c, tmp)
                n = compare_expected(TS / c["expected"], o["table"]) if c.get("expected") else 0
                chk = globals().get(f"chk_{c['id']}")
                if chk:
                    chk(c, o)
                lines.append(f"  ✓ {c['id']} {c['title']} — 값 {n}칸 일치 · checks 통과 · 재계산 sha256 동일"
                             + (f" · {o['secs']:.2f}초" if c["id"].startswith("X") else ""))
            except Fail as e:
                fails.append(c["id"]); lines.append(f"  ✗ {c['id']} {c['title']} — {e}")
        if not only or only & {"R01", "R02", "R03"}:
            tmp = td / "R"; tmp.mkdir()
            try:
                n = regular(cases, tmp)
                lines.append(f"  ✓ R01 정기 모드 · 새 달 갱신 — 지난번 대비 {n}칸 일치 · 참두립 미반환 지속 · run_log 3줄")
                lines.append("  ✓ R02 정기 모드 · 새 달 없음 — 기준월 확인 1회로 종료 · run_log 새 파일 1개만 · 기존 파일 그대로")
            except Fail as e:
                fails.append("R01/R02"); lines.append(f"  ✗ R01/R02 — {e}")
            tmp = td / "R3"; tmp.mkdir()
            try:
                regular_files(tmp)
                lines.append("  ✓ R03 정기 모드 · 파일 여러 개 — 같은 달 재실행 _r2·_r10 중 가장 늦은 것 · watchlist 여러 개 중 가장 늦은 것 · "
                             "run_log_* 이름순 합치기로 이어하기 · 기존 파일 덮어쓰기 0건")
            except Fail as e:
                fails.append("R03"); lines.append(f"  ✗ R03 — {e}")
        for cid, title, fn in NEW_CASES:
            if only and cid not in only:
                continue
            tmp = td / f"N_{cid}"; tmp.mkdir()
            try:
                lines.append(f"  ✓ {cid} {title} — {fn(tmp)}")
            except Fail as e:
                fails.append(cid); lines.append(f"  ✗ {cid} {title} — {e}")
        if not only:
            tmp = td / "F"; tmp.mkdir()
            try:   # 내려받기 sha256 대조 (file:// 로 네트워크 없이)
                src = TS / "fixtures" / "x02_3_download.json"
                h = hashlib.sha256(src.read_bytes()).hexdigest()
                run("fetch_download.py", src.resolve().as_uri(), "--sha256", h, "--size", src.stat().st_size, "-o", tmp / "ok.json", cwd=tmp)
                run("fetch_download.py", src.resolve().as_uri(), "--sha256", "0" * 64, "-o", tmp / "bad.json", cwd=tmp, ok=(2,))
                need((tmp / "ok.json").read_bytes() == src.read_bytes() and not (tmp / "bad.json").exists(), "sha256 불일치 파일을 남김")
                lines.append("  ✓ F01 내려받기 — sha256 일치 시 저장 · 불일치 시 거부")
            except Fail as e:
                fails.append("F01"); lines.append(f"  ✗ F01 내려받기 — {e}")
    print("\n".join(lines))
    total = len(lines)
    if fails:
        print(f"\n실패 {len(fails)}건: {', '.join(fails)}")
        return 1
    print(f"\n통과 — 사례 {total}건 (MCP 호출 없음)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
