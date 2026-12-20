#!/usr/bin/env python3
"""compare.py · 저장된 keyword_info 응답으로 기준 월 전후를 계산하고 표·엑셀을 만든다.

usage:
  python3 compare.py <응답.json> [<응답.json> ...] [--base YYYY-MM] [--groups groups.json]
                     [--xlsx out.xlsx] [--json out.json] [--today YYYY-MM-DD]

  --base    기준 월. 없으면 응답의 가장 최근 달.
  --groups  키워드 묶음 정의 {"묶음 이름": ["키워드", ...], ...}
  --today   "아직 반영 전" 판단에 쓰는 오늘 날짜 (기본: 실행한 날). 시험용.

stdout 에는 채팅에 붙일 마크다운(표 · 요청/응답 차이 · 기준 줄)을 낸다. --json 을 주면 같은 내용을 JSON 으로 쓴다.

계산 규칙 (엑셀 "계산식" 시트에 같은 내용이 들어간다)
  - 값이 없는 달(null 또는 키 없음)은 0 으로 치지 않고 계산에서 뺀다. 뺐다고 표시한다.
  - 0 인데 앞뒤 달이 둘 다 DIP_FLOOR 이상이면 미수집으로 보고 뺀다(규칙 3).
  - 0 이 아닌데 앞뒤 달 둘 다의 절반 아래면 "수집 이상 가능"으로 표시만 하고 계산에는 넣는다.
  - 구글 값이 사다리 한 칸만 움직인 증감은 "구간 값 한 칸"으로 표시한다(규칙 5).
  - 요청 키워드와 돌아온 키워드가 다르면 둘 다 적고, 묶음 합에 철자 변형 행을 더하지 않는다(규칙 8).
"""
import argparse
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lmdata as L  # noqa: E402

DIP_FLOOR = 100      # 꺼진 달 판단에 쓰는 앞뒤 달의 최소값 · 작은 값의 들쭉날쭉은 보지 않는다
DIP_RATIO = 0.5      # 앞뒤 달 둘 다의 이 비율 아래면 꺼진 달

REL_KO = {"same": "요청 그대로", "spacing": "띄어쓰기 병합 행", "spelling": "철자 변형 행",
          "unrequested": "요청하지 않은 행", "unknown": "요청 목록 모름(봉투 없음)", "group": "묶음"}


# ── 한 계열(키워드 × 매체)의 달별 상태 ─────────────────────────────

def series_status(months, medium):
    """{month: (value, status)} · status: ok | missing | zero_gap | dip"""
    keys = sorted(months)
    out = {}
    for i, ym in enumerate(keys):
        v = months[ym][medium]
        if v is None:
            out[ym] = (None, "missing")
            continue
        prev = months[keys[i - 1]][medium] if i > 0 else None
        nxt = months[keys[i + 1]][medium] if i + 1 < len(keys) else None
        if prev is not None and nxt is not None and min(prev, nxt) >= DIP_FLOOR and v < DIP_RATIO * min(prev, nxt):
            out[ym] = (v, "zero_gap" if v == 0 else "dip")
        else:
            out[ym] = (v, "ok")
    return out


def usable(st, ym):
    """계산에 쓸 값 · 없거나 미수집 0 이면 None"""
    if ym not in st:
        return None
    v, s = st[ym]
    return None if s in ("missing", "zero_gap") else v


def _rate(new, old):
    if new is None or old is None or old == 0:
        return None
    return new / old - 1


def metrics(st, base, medium, gg_months=None):
    """기준 월 지표 + 표시 목록"""
    flags = []
    p3 = [L.month_add(base, -k) for k in (3, 2, 1)]
    p3v = [(ym, usable(st, ym)) for ym in p3]
    used = [v for _, v in p3v if v is not None]
    dropped = [ym for ym, v in p3v if v is None]
    avg = sum(used) / len(used) if used else None
    if dropped:
        flags.append("평균에서 뺀 달: " + ", ".join(f"{ym}({_why(st, ym)})" for ym in dropped))
    b = usable(st, base)
    pm = usable(st, L.month_add(base, -1))
    py = usable(st, L.month_add(base, -12))
    if b is None:
        flags.append(f"기준 월 {base} 값 {_why(st, base)} → 판단 유보")
    if pm is None and b is not None:
        flags.append(f"전월 {L.month_add(base, -1)} 값 {_why(st, L.month_add(base, -1))} → 전월비 없음")
    if py is None and b is not None:
        flags.append(f"전년 동월 {L.month_add(base, -12)} 값 {_why(st, L.month_add(base, -12))} → 전년비 없음")
    for ym in [base] + p3 + [L.month_add(base, -12)]:
        if ym in st and st[ym][1] == "dip":
            flags.append(f"수집 이상 가능: {ym}({st[ym][0]:,})")
    if medium == "gg":
        steps_m = L.ladder_steps(pm, b)
        steps_y = L.ladder_steps(py, b)
        if steps_m is not None and abs(steps_m) == 1:
            flags.append("구간 값 한 칸(전월비)")
        if steps_y is not None and abs(steps_y) == 1:
            flags.append("구간 값 한 칸(전년비)")
        if b is not None and used and all(L.ladder_steps(v, b) is not None and abs(L.ladder_steps(v, b)) <= 1
                                           for v in used) and any(v != b for v in used):
            flags.append("구간 값 한 칸(직전 3개월 대비)")
    return {
        "prev3_avg": None if avg is None else round(avg, 1), "prev3_used": len(used),
        "base": b, "prev_month": pm, "yoy": py,
        "d3": None if (b is None or avg is None) else round(b - avg, 1), "r3": _rate(b, avg),
        "dm": None if (b is None or pm is None) else b - pm, "rm": _rate(b, pm),
        "dy": None if (b is None or py is None) else b - py, "ry": _rate(b, py),
        "flags": flags,
    }


def _why(st, ym):
    if ym not in st:
        return "응답에 없음"
    return {"missing": "응답에 없음", "zero_gap": "0·앞뒤 달 큼 → 미수집"}.get(st[ym][1], "")


# ── 전체 계산 ─────────────────────────────────────────────

def compute(paths, base=None, groups=None, today=None):
    files = L.load_many(paths)
    rel_rows, missing = L.match_requested(files)
    rel = {(r["file"], r["returned"]): r for r in rel_rows}
    latest = L.latest_month(files)
    if latest is None:
        raise SystemExit("❌ monthly_volume 이 있는 레코드가 없습니다")
    base = base or latest
    today = today or datetime.date.today()
    last_month = L.month_add(f"{today.year:04d}-{today.month:02d}", -1)

    notes = []
    if latest < last_month:
        notes.append(f"가장 최근 달은 {L.month_ko(latest)}이다. {L.month_ko(last_month)} 값은 아직 반영 전이다.")
    if base > latest:
        notes.append(f"기준 월 {base} 값이 아직 응답에 없다 → 판단 유보.")

    rows, monthly, series = [], [], {}
    for f in files:
        for r in f["records"]:
            rr = rel[(f["file"], r["keyword"])]
            st = {m: series_status(r["months"], m) for m in L.MEDIA}
            series[(f["file"], r["keyword"])] = (r, st)
            for m in L.MEDIA:
                rows.append({"kind": "keyword", "label": r["keyword"], "returned": r["keyword"],
                             "requested": rr["requested"], "relation": rr["relation"], "file": f["file"],
                             "medium": m, **metrics(st[m], base, m)})
            for ym in sorted(r["months"]):
                mv = r["months"][ym]
                note = []
                for m in L.MEDIA:
                    s = st[m][ym][1]
                    if s == "missing":
                        note.append(f"{L.MEDIA_KO[m]} 응답에 없음"
                                    + (f"({', '.join(f'{k}={v}' for k, v in mv['codes'].items())})" if mv["codes"] else ""))
                    elif s == "zero_gap":
                        note.append(f"{L.MEDIA_KO[m]} 0·앞뒤 달 큼 → 미수집으로 보고 계산에서 뺌")
                    elif s == "dip":
                        note.append(f"{L.MEDIA_KO[m]} 수집 이상 가능")
                monthly.append({"keyword": r["keyword"], "requested": rr["requested"], "relation": rr["relation"],
                                "month": ym, "gg": mv["gg"], "nv": mv["nv"], "total": mv["total"],
                                "note": " · ".join(note)})

    group_info = []
    for gname, members in (groups or {}).items():
        picked, notes_g = [], []
        for kw in members:
            exact = [k for k in series if k[1] == kw]
            if exact:
                rr = rel[exact[0]]
                # 철자 변형 행 · 요청 키워드가 이미 돌아온 띄어쓰기 병합 행은 원래 행과 같은 검색을 다시 센다
                if rr["relation"] == "spelling":
                    notes_g.append(f"{kw} → '{rr['requested']}' 의 철자 변형 행이라 합에서 뺌")
                    continue
                if rr["relation"] == "spacing" and any(k[1] == rr["requested"] for k in series):
                    notes_g.append(f"{kw} → '{rr['requested']}' 의 띄어쓰기 병합 행이라 합에서 뺌")
                    continue
                picked.append(exact[0])
                continue
            merged = [(r["file"], r["returned"]) for r in rel_rows if r["requested"] == kw and r["relation"] == "spacing"]
            if merged:
                picked.append(merged[0])
                notes_g.append(f"{kw} → 띄어쓰기 병합 행 '{merged[0][1]}' 사용")
            else:
                notes_g.append(f"{kw} 응답에 없음(합에서 빠짐)")
        picked = list(dict.fromkeys(picked))  # 같은 행을 두 번 더하지 않는다
        months = sorted({ym for k in picked for ym in series[k][0]["months"]})
        for m in L.MEDIA:
            st, partial = {}, []
            for ym in months:
                vals = [usable(series[k][1][m], ym) for k in picked]
                got = [v for v in vals if v is not None]
                if len(got) < len(vals):
                    partial.append(ym)
                st[ym] = (sum(got), "ok") if got else (None, "missing")
            met = metrics(st, base, m)
            critical = [ym for ym in partial if ym in [base, L.month_add(base, -1), L.month_add(base, -2),
                                                       L.month_add(base, -3), L.month_add(base, -12)]]
            if critical:
                met["flags"].append("일부 키워드 값 없이 더한 달: " + ", ".join(critical))
            met["flags"].extend(notes_g)
            rows.append({"kind": "group", "label": gname, "returned": " + ".join(k[1] for k in picked),
                         "requested": ", ".join(members), "relation": "group", "file": "",
                         "medium": m, **met})
        group_info.append({"group": gname, "members": members, "used_rows": [k[1] for k in picked], "notes": notes_g})

    queries = []
    for f in files:
        meta = f["meta"] or {}
        rd = meta.get("request_detail") or {}
        queries.append({"file": f["file"], "request_at": meta.get("request_at"), "gl": rd.get("gl"),
                        "data_type": rd.get("data_type"), "requested": rd.get("keywords"),
                        "returned_n": len(f["records"]),
                        "total_cost": (meta.get("cost_detail") or {}).get("total_cost")})
    costs = [q["total_cost"] for q in queries if isinstance(q["total_cost"], (int, float))]

    basis = (f"기준: {base} 단월 vs 직전 3개월({L.month_add(base, -3)}~{L.month_add(base, -1)[5:]}) 월평균 · "
             f"전월 {L.month_add(base, -1)} · 전년 동월 {L.month_add(base, -12)} · 구글/네이버/합계 각각 · "
             f"가장 최근 달 {L.month_ko(latest)}")
    return {"latest_month": latest, "base_month": base, "notes": notes, "basis_line": basis,
            "rows": rows, "monthly": monthly, "relations": rel_rows, "missing": missing,
            "groups": group_info, "queries": queries, "cost_sum": sum(costs) if costs else None,
            "cost_files_without_meta": [q["file"] for q in queries if q["total_cost"] is None]}


# ── 출력 ─────────────────────────────────────────────────

def _fmt(v, nd=0):
    if v is None:
        return "–"
    return f"{v:,.{nd}f}"


def _pct(v):
    if v is None:
        return "–"
    return f"{v * 100:+.1f}%"


def to_markdown(res):
    out = []
    for n in res["notes"]:
        out.append(f"> {n}")
    if res["notes"]:
        out.append("")
    out.append(f"| 키워드 | 매체 | 직전 3개월 평균 | 기준 월 {res['base_month']} | 전월비 | 전년 동월비 | 표시 |")
    out.append("|---|---|---:|---:|---:|---:|---|")
    for r in res["rows"]:
        label = r["label"] + (" (묶음)" if r["kind"] == "group" else "")
        if r["relation"] not in ("same", "group"):
            label += f" [{REL_KO[r['relation']]}" + (f" · 요청 '{r['requested']}'" if r["requested"] else "") + "]"
        out.append(f"| {label} | {L.MEDIA_KO[r['medium']]} | {_fmt(r['prev3_avg'])} | {_fmt(r['base'])} | "
                   f"{_pct(r['rm'])} | {_pct(r['ry'])} | {'; '.join(r['flags'])} |")
    diffs = [r for r in res["relations"] if r["relation"] not in ("same",)]
    if diffs or res["missing"]:
        out.append("")
        out.append("요청과 응답이 다른 키워드 (합산하지 않음):")
        for r in diffs:
            out.append(f"- 돌아온 '{r['returned']}' · {REL_KO[r['relation']]}"
                       + (f" · 요청 '{r['requested']}'" if r["requested"] else ""))
        for m in res["missing"]:
            out.append(f"- 요청 '{m['requested']}' · 응답에 없음"
                       + (f" (띄어쓰기 병합 행 '{m['merged_into']}'으로 옴)" if m["merged_into"] else ""))
    out.append("")
    out.append(res["basis_line"])
    return "\n".join(out)


FORMULAS = [
    ("직전 3개월 평균", "기준 월 앞 3개월(M-3, M-2, M-1) 중 계산에 쓸 수 있는 달 값의 산술평균. 뺀 달이 있으면 '표시'에 적고, 쓴 달 수를 따로 적는다."),
    ("기준 월", "--base 로 준 달. 없으면 응답의 가장 최근 달."),
    ("전월비 증감 / 증감률", "기준 월 값 − M-1 값 / 기준 월 값 ÷ M-1 값 − 1. M-1 값이 0 이면 증감률을 비운다."),
    ("전년 동월비 증감 / 증감률", "기준 월 값 − M-12 값 / 기준 월 값 ÷ M-12 값 − 1."),
    ("직전 3개월 대비 증감 / 증감률", "기준 월 값 − 직전 3개월 평균 / 기준 월 값 ÷ 직전 3개월 평균 − 1."),
    ("구글 · 네이버 · 합계", "응답 monthly_volume 의 gg · nv · total 을 각각 따로 계산한다. 합계를 다시 더해 만들지 않는다."),
    ("값이 없는 달", "값이 null 이거나 키가 없는 달(nv_code 등 코드만 온 달 포함)은 0 으로 치지 않고 계산에서 뺀다. '응답에 없음'으로 표시한다."),
    ("미수집으로 본 0", f"값이 0 인데 앞뒤 달이 둘 다 {DIP_FLOOR} 이상이면 미수집으로 보고 계산에서 뺀다."),
    ("수집 이상 가능", f"0 이 아닌 값이 앞뒤 달 둘 다의 {DIP_RATIO:.0%} 아래(앞뒤 달 둘 다 {DIP_FLOOR} 이상일 때)면 표시만 하고 계산에는 넣는다."),
    ("구간 값 한 칸", "구글 값은 구간 값(10, 20, …, 1,000, 1,300, …)으로 온다. 비교한 두 값이 구간 사다리에서 한 칸 차이면 표시한다. 이 차이는 늘었다·줄었다고 쓰지 않는다."),
    ("요청과 다른 키워드", "띄어쓰기만 다른 행(띄어쓰기 병합 행)과 글자 하나 다른 행(철자 변형 행)은 요청 키워드와 함께 적는다. 철자 변형 행은 묶음 합에 더하지 않는다. 요청 키워드가 응답에 없고 띄어쓰기 병합 행만 왔으면 그 행을 한 번만 쓴다."),
    ("묶음", "--groups 로 준 키워드들의 같은 달 값을 더한다. 어떤 키워드가 그 달 값이 없으면 나머지만 더하고 '표시'에 그 달을 적는다."),
    ("조회 비용", "응답 봉투의 cost_detail.total_cost 를 파일별로 더한다. 봉투가 없는 파일은 비용을 알 수 없다고 적는다."),
]


def to_xlsx(res, path):
    from xlsx_lite import Workbook, Num, Pct
    wb = Workbook()
    ws = wb.sheet("요약표", widths=[22, 22, 16, 8, 14, 10, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 60])
    ws.row(["키워드(돌아온 행)", "요청 키워드", "요청과의 관계", "매체", "직전 3개월 평균", "평균에 쓴 달 수",
            f"기준 월({res['base_month']})", "전월 값", "전년 동월 값",
            "직전3개월 대비 증감", "직전3개월 대비 증감률", "전월비 증감", "전월비 증감률",
            "전년 동월비 증감", "전년 동월비 증감률", "", "표시"], header=True)
    for r in res["rows"]:
        ws.row([r["label"] if r["kind"] == "keyword" else f"{r['label']} (묶음: {r['returned']})",
                r["requested"] or "", REL_KO[r["relation"]], L.MEDIA_KO[r["medium"]],
                Num(r["prev3_avg"], 1), Num(r["prev3_used"]), Num(r["base"]), Num(r["prev_month"]), Num(r["yoy"]),
                Num(r["d3"], 1), Pct(r["r3"]), Num(r["dm"]), Pct(r["rm"]), Num(r["dy"]), Pct(r["ry"]), "",
                "; ".join(r["flags"])])
    ws.row([])
    for n in res["notes"]:
        ws.row([n])
    ws.row([res["basis_line"]])

    wm = wb.sheet("월별 원자료", widths=[22, 22, 16, 10, 12, 12, 12, 60])
    wm.row(["키워드(돌아온 행)", "요청 키워드", "요청과의 관계", "월", "구글(gg)", "네이버(nv)", "합계(total)", "비고"], header=True)
    for m in res["monthly"]:
        wm.row([m["keyword"], m["requested"] or "", REL_KO[m["relation"]], m["month"],
                Num(m["gg"]), Num(m["nv"]), Num(m["total"]), m["note"]])

    wf = wb.sheet("계산식", widths=[28, 110])
    wf.row(["열", "계산 방법"], header=True)
    for k, v in FORMULAS:
        wf.row([k, v])

    wq = wb.sheet("조회기록", widths=[36, 26, 6, 12, 70, 10, 12])
    wq.row(["파일", "request_at", "gl", "data_type", "요청 keywords", "돌아온 행 수", "total_cost"], header=True)
    for q in res["queries"]:
        wq.row([q["file"], q["request_at"] or "봉투 없음", q["gl"] or "", q["data_type"] or "",
                ", ".join(q["requested"]) if q["requested"] else "봉투 없음(요청 목록 모름)",
                Num(q["returned_n"]), Num(q["total_cost"])])
    wq.row(["합계", "", "", "", "", Num(sum(q["returned_n"] for q in res["queries"])), Num(res["cost_sum"])])
    if res["cost_files_without_meta"]:
        wq.row(["비용을 알 수 없는 파일: " + ", ".join(res["cost_files_without_meta"])])
    wb.save(path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--base")
    ap.add_argument("--groups")
    ap.add_argument("--xlsx")
    ap.add_argument("--json")
    ap.add_argument("--today")
    a = ap.parse_args(argv)
    groups = json.loads(Path(a.groups).read_text(encoding="utf-8")) if a.groups else None
    today = datetime.date.fromisoformat(a.today) if a.today else None
    if a.base and not (len(a.base) == 7 and a.base[4] == "-"):
        raise SystemExit("❌ --base 는 YYYY-MM 형식")
    res = compute(a.files, base=a.base, groups=groups, today=today)
    if a.json:
        Path(a.json).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.xlsx:
        to_xlsx(res, a.xlsx)
    print(to_markdown(res))
    if a.xlsx:
        print(f"\n엑셀: {a.xlsx}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
