#!/usr/bin/env python3
"""실자료 대조 · 저장소 밖 원자료로 select · diff · build · state-extract 를 돌려 표로 찍는다.

원자료(급상승 목록 전체, 풀, trend_finder 결과)는 저장소에 넣지 않으므로 경로를 받는다.

    python3 tests/reference_check.py \
      --pool <keywords_input.tsv> --category 기술 \
      --gt-prev <12/15 급상승.json> --gt-now <12/16 급상승.json> \
      --notes <notes.json> --raw <raw 폴더> --reference <손으로 만든 data.json> \
      [--ki ki.json] [--pf pf.json] [--hourly gt_hourly.json] [--out-dir 폴더]

종료 코드 0 = 실물과 핵심 숫자가 모두 같다 · 1 = 하나라도 다르다
"""
import argparse
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))

from wklib import build as buildmod  # noqa: E402
from wklib import diff as diffmod  # noqa: E402
from wklib import gt as gtmod  # noqa: E402
from wklib import pool as poolmod  # noqa: E402
from wklib import select as selmod  # noqa: E402
from wklib import state as statemod  # noqa: E402

RULES = os.path.join(os.path.dirname(HERE), "config", "select_rules.json")


def md_table(rows, cols):
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in rows:
        out.append("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |")
    return "\n".join(out)


def as_issues(sel, include_pending=True):
    return [c for c in sel["candidates"] if c["status"] == "keep" or (include_pending and c["status"] == "needs_judgement")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True)
    ap.add_argument("--category", default="")
    ap.add_argument("--gt-prev", required=True)
    ap.add_argument("--gt-now", required=True)
    ap.add_argument("--notes", required=True)
    ap.add_argument("--raw", required=True)
    ap.add_argument("--reference", required=True)
    ap.add_argument("--decisions", help="에이전트 판정 흉내 (keep/drop/aliases/group)")
    ap.add_argument("--ki")
    ap.add_argument("--pf")
    ap.add_argument("--hourly")
    ap.add_argument("--out-dir")
    a = ap.parse_args()

    rules = json.load(open(RULES, encoding="utf-8"))
    pool = poolmod.load_tsv(a.pool, rules["group_map"], a.category)
    dec = json.load(open(a.decisions, encoding="utf-8")) if a.decisions else None
    gp, gn = gtmod.load(a.gt_prev), gtmod.load(a.gt_now)
    ok = True

    # 1) select (판정 전 / 판정 후)
    print("## 1. select\n")
    for label, g in (("12/15", gp), ("12/16", gn)):
        s = selmod.select(g, pool, rules)
        print("### %s · 급상승 %d건 · 판정 전 · %s\n" % (label, g["count"], s["counts"]))
        print(md_table([{"상태": c["status"], "단계": c["level"], "묶음": c["group"], "이슈": c["name"],
                         "검색 수": c["bucket"], "진행": "진행 중" if c["active"] else "끝남",
                         "합친 검색어": " / ".join(c["merged"]), "같은 시각 후보": ", ".join(x["keyword"] for x in c["possible_same"]),
                         "걸린 이유": c["reasons"][0]} for c in s["candidates"]],
                       ["상태", "단계", "묶음", "이슈", "검색 수", "진행", "합친 검색어", "같은 시각 후보", "걸린 이유"]))
        print()

    sp = selmod.select(gp, pool, rules, decisions=dec)
    sn = selmod.select(gn, pool, rules, decisions=dec)
    if dec:
        print("### 판정 반영 후 (decisions) · 12/15 %s · 12/16 %s\n" % (sp["counts"], sn["counts"]))

    # 2) diff: 12/15 판정 결과를 지난 기록으로, 12/16 을 이번 주로
    print("## 2. diff (12/15 → 12/16)\n")
    cur, gone = diffmod.compare(as_issues(sp, False), as_issues(sn, False))
    print(md_table([{"상태": i["status"], "이슈": i["name"], "12/15": (i["prev"] or {}).get("bucket", "-") +
                     ("(끝남)" if i["prev"] and i["prev"]["active"] is False else ""),
                     "12/16": i["bucket"] + ("(끝남)" if i["active"] is False else ""),
                     "변화": i["change"] or "-"} for i in cur] +
                   [{"상태": g["status"], "이슈": g["name"], "12/15": g["bucket"], "12/16": "-", "변화": "-"} for g in gone],
                   ["상태", "이슈", "12/15", "12/16", "변화"]))
    print("\n요약:", diffmod.summary(cur, gone))

    # 2-b) 급상승 목록 전체로 돌린 diff (규칙이 상태를 실제로 가르는지)
    allp = [{"name": c[0]["keyword"], "merged": [x["keyword"] for x in c], "bucket": c[0]["bucket"],
             "volume": c[0]["volume"], "active": c[0]["active"]}
            for c in [[gp["items"][j] for j in g] for g in selmod.cluster(gp["items"], rules)]]
    alln = [{"name": c[0]["keyword"], "merged": [x["keyword"] for x in c], "bucket": c[0]["bucket"],
             "volume": c[0]["volume"], "active": c[0]["active"]}
            for c in [[gn["items"][j] for j in g] for g in selmod.cluster(gn["items"], rules)]]
    c2, g2 = diffmod.compare(allp, alln)
    print("\n전체 목록 diff (묶은 뒤 %d → %d):" % (len(allp), len(alln)), diffmod.summary(c2, g2))
    for st in ("새로 뜸", "잦아듦"):
        ex = [i for i in c2 if i["status"] == st][:5]
        print("  %s 예: %s" % (st, ", ".join("%s(%s→%s%s)" % (i["name"], (i["prev"] or {}).get("bucket"), i["bucket"],
                                                              "" if i["active"] else ",끝남") for i in ex)))
    print("  사라짐 예: %s" % ", ".join(g["name"] for g in g2[:5]))

    # 3) build 12/16 → 실물 대조
    print("\n## 3. build 12/16 ↔ 실물 data.json\n")
    notes = json.load(open(a.notes, encoding="utf-8"))
    ref = json.load(open(a.reference, encoding="utf-8"))
    # 첫 실물의 알려진 결함을 대조 전에 고쳐 둔다: 출처 이름에서 'm.' 을 가운데서도 지워
    # 'instagram.com' 이 'instagracom' 으로 깨졌다 (2차에서 앞머리만 떼도록 고침). 건수는 그대로다.
    KNOWN_FIX = {"instagracom": "instagram.com"}
    for r in ref.get("top_sites") or []:
        r["site"] = KNOWN_FIX.get(r["site"], r["site"])
    out_dir = a.out_dir or tempfile.mkdtemp(prefix="weekly_ref_")
    page, data, st, warnings = buildmod.build(a.gt_now, notes, raw_dir=a.raw, pool=pool, ki_path=a.ki,
                                              pf_path=a.pf, hourly_path=a.hourly)
    os.makedirs(out_dir, exist_ok=True)
    open(os.path.join(out_dir, "page.html"), "w", encoding="utf-8").write(page)
    rows = []
    ref_by = {i["name"]: i for i in ref["issues"]}
    for i in data["issues"]:
        r = ref_by.get(i["name"], {})
        for k in ("bucket", "growth", "start", "end", "active", "tf_count", "tf_first", "merged"):
            same = i.get(k) == r.get(k)
            ok &= same
            rows.append({"이슈": i["name"], "항목": k, "새 코드": i.get(k), "실물": r.get(k), "같음": "O" if same else "X"})
        same = len(i["related"]) == len(r.get("related", [])) and i["related"] == r.get("related")
        ok &= same
        rows.append({"이슈": i["name"], "항목": "묶인 검색어", "새 코드": "%d건" % len(i["related"]),
                     "실물": "%d건" % len(r.get("related", [])), "같음": "O" if same else "X"})
        same = i["tf_days"] == r.get("tf_days")
        ok &= same
        rows.append({"이슈": i["name"], "항목": "날짜별 기록", "새 코드": [x["n"] for x in i["tf_days"]],
                     "실물": [x["n"] for x in r.get("tf_days", [])], "같음": "O" if same else "X"})
    # 첫 실물 data.json 은 우리 이슈 기록 수를 '<브랜드>_tf_total' 칸에 두었다
    tf_total_key = next((k for k in ref if k.endswith("_tf_total")), "our_tf_total")
    for k_new, k_ref in (("gt_total", "gt_total"), ("pool_size", "pool_size"), ("kept", "kept"),
                         ("our_tf_total", tf_total_key), ("own_link_items", "own_link_items"),
                         ("intents", "intents"), ("top_sites", "top_sites"), ("base_month", "base_month"),
                         ("journey", "journey")):
        same = data.get(k_new) == ref.get(k_ref)
        ok &= same
        v = data.get(k_new)
        rows.append({"이슈": "(페이지)", "항목": k_new, "새 코드": v if not isinstance(v, (list, dict)) else "…",
                     "실물": ref.get(k_ref) if not isinstance(v, (list, dict)) else "…", "같음": "O" if same else "X"})
    base_same = [(b["kw"], b["now"], b["prev"], b["last_year"]) for b in data.get("base", [])] == \
                [(b["kw"], b["now"], b["prev"], b["last_year"]) for b in ref["base"]]
    ok &= base_same
    rows.append({"이슈": "(페이지)", "항목": "원래 있던 수요 4개", "새 코드": "…", "실물": "…", "같음": "O" if base_same else "X"})
    if data.get("demo"):
        ds = data["demo"]["ages"] == ref["ages"] and data["demo"]["gender"] == ref["gender"]
        ok &= ds
        rows.append({"이슈": "(페이지)", "항목": "검색자 나이·성별", "새 코드": "…", "실물": "…", "같음": "O" if ds else "X"})
    todo_same = [t["b"] for t in data["todos"]] == [t["b"] for t in ref["todos"]]
    rows.append({"이슈": "(페이지)", "항목": "할 일 문장(자리표시 채움)", "새 코드": "…", "실물": "…", "같음": "O" if todo_same else "X"})
    ok &= todo_same
    print(md_table(rows, ["이슈", "항목", "새 코드", "실물", "같음"]))
    if warnings:
        print("\n경고:", warnings)

    # 4) state 왕복
    print("\n## 4. state-extract 왕복\n")
    back = statemod.extract(page)
    rt = back == json.loads(json.dumps(st, ensure_ascii=False))
    ok &= rt
    print("build 가 넣은 state 와 페이지에서 되읽은 state 가 같음:", rt, "· 주", len(back["weeks"]),
          "· 이슈", len(back["weeks"][-1]["issues"]), "· 풀", len(back["pool"]),
          "· 검색량 달", back["last_volume_month"], "· 별칭", back["aliases"],
          "· state 크기 %d바이트" % len(statemod.dumps(back).encode("utf-8")))
    print("\n결과:", "모두 같음" if ok else "다른 항목 있음", "· 페이지", os.path.join(out_dir, "page.html"))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
