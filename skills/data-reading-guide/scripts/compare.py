#!/usr/bin/env python3
"""compare.py · 저장된 keyword_info 응답으로 기준 구간과 비교 월을 계산하고 표·엑셀을 만든다.

usage:
  python3 compare.py <응답.json> [<응답.json> ...]
                     [--baseline YYYY-MM:YYYY-MM] [--months YYYY-MM,YYYY-MM,...] [--base YYYY-MM]
                     [--groups groups.json] [--md-max N]
                     [--xlsx out.xlsx] [--json out.json] [--today YYYY-MM-DD]

  --baseline  기준 구간(양 끝 포함). 구간 월평균을 기준값으로 쓴다. 예: 2026-06:2026-08
              없으면 첫 비교 월 바로 앞 3개월.
  --months    비교 월 여러 개. 예: 2026-09,2026-10,2026-11
  --base      비교 월 하나 (--months 한 개와 같다). 둘 다 없으면 응답의 가장 최근 달.
  --groups    키워드 묶음 정의 {"묶음 이름": ["키워드", ...], ...}
  --md-max    채팅용 표에 낼 키워드 수 상한(기본 30). 넘으면 묶음 전부 + 가장 최근 비교 월 합계가 큰
              키워드 N개만 내고, 나머지는 엑셀에 있다고 적는다. 계산은 키워드 수와 상관없이 전부 한다.
  --today     "아직 반영 전" 판단에 쓰는 오늘 날짜 (기본: 실행한 날). 시험용.

stdout 에는 채팅에 붙일 마크다운(비교 표 · 전월비/전년 동월비 · 계절성 · 요청/응답 차이 · 기준 줄)을 낸다.
--json 을 주면 계산 결과 전체를 JSON 으로 쓴다.

엑셀 시트: 요약표 · 월별 원자료 · 계산식 · 조회기록 (+ 최근 24개월 · 계절성)

계산 규칙 (엑셀 "계산식" 시트에 같은 내용이 들어간다)
  - 값이 없는 달(null 또는 키 없음)은 0 으로 치지 않고 계산에서 뺀다. 뺐다고 표시한다.
  - 0 인데 앞뒤 달이 둘 다 DIP_FLOOR 이상이면 미수집으로 보고 뺀다(규칙 3).
  - 0 이 아닌데 앞뒤 달 둘 다의 절반 아래면 "수집 이상 가능"으로 표시만 하고 계산에는 넣는다.
  - 구글 값이 사다리 한 칸만 움직인 증감은 "구간 값 한 칸"으로 표시한다(규칙 5).
  - 요청 키워드와 돌아온 키워드가 다르면 둘 다 적고, 묶음 합에 철자 변형 행을 더하지 않는다(규칙 8).
  - 같은 키워드가 여러 파일에 있으면 처음 것 하나만 쓴다.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lmdata as L  # noqa: E402

DIP_FLOOR = 100      # 꺼진 달 판단에 쓰는 앞뒤 달의 최소값 · 작은 값의 들쭉날쭉은 보지 않는다
DIP_RATIO = 0.5      # 앞뒤 달 둘 다의 이 비율 아래면 꺼진 달
TREND_MONTHS = 24

REL_KO = {"same": "요청 그대로", "spacing": "띄어쓰기 병합 행", "spelling": "철자 변형 행",
          "unrequested": "요청하지 않은 행", "unknown": "요청 목록 모름(봉투 없음)", "group": "묶음"}
YM_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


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


def _why(st, ym):
    if ym not in st:
        return "응답에 없음"
    return {"missing": "응답에 없음", "zero_gap": "0·앞뒤 달 큼 → 미수집"}.get(st[ym][1], "")


def _rate(new, old):
    if new is None or old is None or old == 0:
        return None
    return new / old - 1


def _diff(new, old):
    return None if new is None or old is None else new - old


def month_range(a, b):
    out, m = [], a
    while m <= b:
        out.append(m)
        m = L.month_add(m, 1)
    return out


def baseline_stats(st, months):
    vals = [(ym, usable(st, ym)) for ym in months]
    used = [v for _, v in vals if v is not None]
    dropped = [ym for ym, v in vals if v is None]
    flags = []
    if dropped:
        flags.append("기준 구간에서 뺀 달: " + ", ".join(f"{ym}({_why(st, ym)})" for ym in dropped))
    for ym in months:
        if ym in st and st[ym][1] == "dip":
            flags.append(f"수집 이상 가능: {ym}({st[ym][0]:,})")
    avg = sum(used) / len(used) if used else None
    if avg is None:
        flags.append("기준 구간 값 없음 → 기준 대비 계산 불가")
    elif avg == 0:
        flags.append("기준 구간 평균 0 → 기준 대비 증감률 계산 불가")
    return {"avg": avg, "used": len(used), "n": len(months), "values": used, "flags": flags}


def month_metrics(st, ym, base, medium):
    flags = []
    b = usable(st, ym)
    pm_ym, py_ym = L.month_add(ym, -1), L.month_add(ym, -12)
    pm, py = usable(st, pm_ym), usable(st, py_ym)
    if b is None:
        flags.append(f"{ym} 값 {_why(st, ym)} → 판단 유보")
    else:
        if pm is None:
            flags.append(f"전월 {pm_ym} 값 {_why(st, pm_ym)} → 전월비 없음")
        if py is None:
            flags.append(f"전년 동월 {py_ym} 값 {_why(st, py_ym)} → 전년비 없음")
    for m in (ym, pm_ym, py_ym):
        if m in st and st[m][1] == "dip":
            flags.append(f"수집 이상 가능: {m}({st[m][0]:,})")
    if medium == "gg":
        sm, sy = L.ladder_steps(pm, b), L.ladder_steps(py, b)
        if sm is not None and abs(sm) == 1:
            flags.append("구간 값 한 칸(전월비)")
        if sy is not None and abs(sy) == 1:
            flags.append("구간 값 한 칸(전년비)")
        used = base["values"]
        if b is not None and used and all(L.ladder_steps(v, b) is not None and abs(L.ladder_steps(v, b)) <= 1
                                           for v in used) and any(v != b for v in used):
            flags.append("구간 값 한 칸(기준 구간 대비)")
    avg = base["avg"]
    return {
        "value": b,
        "d_base": None if (b is None or avg is None) else round(b - avg, 1), "r_base": _rate(b, avg),
        "prev_month_value": pm, "d_prev": _diff(b, pm), "r_prev": _rate(b, pm),
        "yoy_value": py, "d_yoy": _diff(b, py), "r_yoy": _rate(b, py),
        "flags": flags,
    }


def seasonality(st, baseline, months):
    """같은 기준 구간·같은 비교 월을 1년씩 당겨 가며 비교 월 ÷ 기준 구간 평균 − 1 을 낸다."""
    have = sorted(st)
    if not have:
        return []
    out = []
    k = 0
    while True:
        bm = [L.month_add(m, -12 * k) for m in baseline]
        cm = [L.month_add(m, -12 * k) for m in months]
        if bm[0] < have[0]:
            break
        bs = baseline_stats(st, bm)
        row = {"year_back": k, "baseline": f"{bm[0]}~{bm[-1]}", "baseline_avg": bs["avg"],
               "baseline_used": bs["used"], "months": []}
        for m in cm:
            v = usable(st, m) if m <= have[-1] else None
            row["months"].append({"month": m, "value": v, "ratio": _rate(v, bs["avg"])})
        out.append(row)
        k += 1
    # 올해(k=0)가 과거 범위 안인지
    if len(out) > 1:
        for i in range(len(months)):
            past = [r["months"][i]["ratio"] for r in out[1:] if r["months"][i]["ratio"] is not None]
            cur = out[0]["months"][i]["ratio"]
            out[0]["months"][i]["past_min"] = min(past) if past else None
            out[0]["months"][i]["past_max"] = max(past) if past else None
            out[0]["months"][i]["within_past_range"] = (None if cur is None or not past
                                                        else min(past) <= cur <= max(past))
    return out


# ── 계열 모으기 (키워드 · 묶음) ─────────────────────────────────

def collect_series(files, groups):
    rel_rows, missing = L.match_requested(files)
    rel = {(r["file"], r["returned"]): r for r in rel_rows}
    entries, by_kw, dups = [], {}, []
    for f in files:
        for r in f["records"]:
            kw = r["keyword"]
            if kw in by_kw:
                dups.append({"keyword": kw, "file": f["file"], "kept": by_kw[kw]["file"]})
                continue
            rr = rel[(f["file"], kw)]
            e = {"kind": "keyword", "label": kw, "returned": kw, "requested": rr["requested"],
                 "relation": rr["relation"], "file": f["file"], "months": r["months"], "notes": [],
                 "st": {m: series_status(r["months"], m) for m in L.MEDIA}}
            entries.append(e)
            by_kw[kw] = e

    group_info = []
    for gname, members in (groups or {}).items():
        picked, notes_g = [], []
        for kw in members:
            e = by_kw.get(kw)
            if e:
                if e["relation"] == "spelling":
                    notes_g.append(f"{kw} → '{e['requested']}' 의 철자 변형 행이라 합에서 뺌")
                    continue
                if e["relation"] == "spacing" and e["requested"] in by_kw:
                    notes_g.append(f"{kw} → '{e['requested']}' 의 띄어쓰기 병합 행이라 합에서 뺌")
                    continue
                picked.append(e)
                continue
            merged = [by_kw[r["returned"]] for r in rel_rows
                      if r["requested"] == kw and r["relation"] == "spacing" and r["returned"] in by_kw]
            if merged:
                picked.append(merged[0])
                notes_g.append(f"{kw} → 띄어쓰기 병합 행 '{merged[0]['label']}' 사용")
            else:
                notes_g.append(f"{kw} 응답에 없음(합에서 빠짐)")
        uniq = []
        for e in picked:  # 같은 행을 두 번 더하지 않는다
            if all(e is not u for u in uniq):
                uniq.append(e)
        months = sorted({ym for e in uniq for ym in e["months"]})
        st_all, partial_all = {}, {}
        for m in L.MEDIA:
            st, partial = {}, []
            for ym in months:
                vals = [usable(e["st"][m], ym) for e in uniq]
                got = [v for v in vals if v is not None]
                if len(got) < len(vals):
                    partial.append(ym)
                st[ym] = (sum(got), "ok") if got else (None, "missing")
            st_all[m], partial_all[m] = st, partial
        gm = {ym: {m: st_all[m][ym][0] for m in L.MEDIA} for ym in months}
        entries.append({"kind": "group", "label": gname, "returned": " + ".join(e["label"] for e in uniq),
                        "requested": ", ".join(members), "relation": "group", "file": "",
                        "months": gm, "st": st_all, "notes": notes_g, "partial": partial_all,
                        "members_used": [e["label"] for e in uniq]})
        group_info.append({"group": gname, "members": members, "used_rows": [e["label"] for e in uniq],
                           "notes": notes_g})
    return entries, rel_rows, missing, dups, group_info


# ── 전체 계산 ─────────────────────────────────────────────

def compute(paths, months=None, baseline=None, base=None, groups=None, today=None):
    files = L.load_many(paths)
    latest = L.latest_month(files)
    if latest is None:
        raise SystemExit("❌ monthly_volume 이 있는 레코드가 없습니다")
    if months is None:
        months = [base] if base else [latest]
    months = sorted(dict.fromkeys(months))
    if baseline is None:
        baseline = (L.month_add(months[0], -3), L.month_add(months[0], -1))
    bmonths = month_range(*baseline)
    today = today or datetime.date.today()
    last_month = L.month_add(f"{today.year:04d}-{today.month:02d}", -1)

    notes = []
    if latest < last_month:
        notes.append(f"가장 최근 달은 {L.month_ko(latest)}이다. {L.month_ko(last_month)} 값은 아직 반영 전이다.")
    for m in months:
        if m > latest:
            notes.append(f"비교 월 {m} 값이 아직 응답에 없다 → 판단 유보.")
    if bmonths[-1] >= months[0]:
        notes.append(f"기준 구간({bmonths[0]}~{bmonths[-1]})이 비교 월({months[0]})과 겹친다.")

    entries, rel_rows, missing, dups, group_info = collect_series(files, groups)

    rows, seas, monthly = [], [], []
    for e in entries:
        for med in L.MEDIA:
            st = e["st"][med]
            bs = baseline_stats(st, bmonths)
            for m in months:
                mm = month_metrics(st, m, bs, med)
                flags = bs["flags"] + mm.pop("flags")
                if e["kind"] == "group":
                    crit = [ym for ym in e["partial"][med]
                            if ym in bmonths or ym in (m, L.month_add(m, -1), L.month_add(m, -12))]
                    if crit:
                        flags.append("일부 키워드 값 없이 더한 달: " + ", ".join(crit))
                    flags += e["notes"]
                rows.append({"kind": e["kind"], "label": e["label"], "returned": e["returned"],
                             "requested": e["requested"], "relation": e["relation"], "file": e["file"],
                             "medium": med, "baseline": f"{bmonths[0]}~{bmonths[-1]}",
                             "baseline_avg": None if bs["avg"] is None else round(bs["avg"], 1),
                             "baseline_used": bs["used"], "baseline_n": bs["n"], "month": m,
                             **mm, "flags": list(dict.fromkeys(flags))})
            seas.append({"kind": e["kind"], "label": e["label"], "medium": med,
                         "years": seasonality(st, bmonths, months)})
        for ym in sorted(e["months"]):
            mv = e["months"][ym]
            note = []
            for med in L.MEDIA:
                s = e["st"][med].get(ym, (None, "missing"))[1]
                codes = mv.get("codes") or {}
                if s == "missing":
                    note.append(f"{L.MEDIA_KO[med]} 응답에 없음"
                                + (f"({', '.join(f'{k}={v}' for k, v in codes.items())})" if codes else ""))
                elif s == "zero_gap":
                    note.append(f"{L.MEDIA_KO[med]} 0·앞뒤 달 큼 → 미수집으로 보고 계산에서 뺌")
                elif s == "dip":
                    note.append(f"{L.MEDIA_KO[med]} 수집 이상 가능")
            if e["kind"] == "group":
                part = [L.MEDIA_KO[med] for med in L.MEDIA if ym in e["partial"][med]]
                if part:
                    note.append("일부 키워드 값 없이 더함(" + "·".join(part) + ")")
            monthly.append({"kind": e["kind"], "keyword": e["label"], "requested": e["requested"],
                            "relation": e["relation"], "month": ym,
                            "gg": mv["gg"], "nv": mv["nv"], "total": mv["total"], "note": " · ".join(note)})

    queries = []
    for f in files:
        meta = f["meta"] or {}
        rd = meta.get("request_detail") or {}
        queries.append({"file": f["file"], "request_at": meta.get("request_at"), "gl": rd.get("gl"),
                        "data_type": rd.get("data_type"), "requested": rd.get("keywords"),
                        "returned_n": len(f["records"]),
                        "total_cost": (meta.get("cost_detail") or {}).get("total_cost")})
    costs = [q["total_cost"] for q in queries if isinstance(q["total_cost"], (int, float))]

    mtxt = ", ".join(months)
    basis = (f"기준: 기준 구간 {bmonths[0]}~{bmonths[-1][5:]} 월평균 대 {mtxt}"
             + (" 각각" if len(months) > 1 else " 단월")
             + " · 전월비·전년 동월비 · 구글/네이버/합계 각각 · "
             f"가장 최근 달 {L.month_ko(latest)}")
    return {"latest_month": latest, "months": months, "baseline": [bmonths[0], bmonths[-1]],
            "base_month": months[-1], "notes": notes, "basis_line": basis,
            "rows": rows, "seasonality": seas, "monthly": monthly, "relations": rel_rows, "missing": missing,
            "duplicates": dups, "groups": group_info, "queries": queries,
            "cost_sum": sum(costs) if costs else None,
            "cost_files_without_meta": [q["file"] for q in queries if q["total_cost"] is None],
            "keyword_count": sum(1 for e in entries if e["kind"] == "keyword")}


# ── 출력 ─────────────────────────────────────────────────

def _fmt(v, nd=0):
    return "–" if v is None else f"{v:,.{nd}f}"


def _pct(v):
    return "–" if v is None else f"{v * 100:+.1f}%"


def _label(r):
    label = r["label"] + (" (묶음)" if r["kind"] == "group" else "")
    if r["relation"] not in ("same", "group", "unknown"):
        label += f" [{REL_KO[r['relation']]}" + (f" · 요청 '{r['requested']}'" if r["requested"] else "") + "]"
    return label


def pick_labels(res, md_max):
    """채팅용 표에 낼 (kind, label) · 묶음은 전부, 키워드는 상한까지"""
    groups = list(dict.fromkeys(r["label"] for r in res["rows"] if r["kind"] == "group"))
    kws = list(dict.fromkeys(r["label"] for r in res["rows"] if r["kind"] == "keyword"))
    if len(kws) > md_max:
        last = res["months"][-1]
        size = {r["label"]: (r["value"] or 0) for r in res["rows"]
                if r["kind"] == "keyword" and r["medium"] == "total" and r["month"] == last}
        kws = sorted(kws, key=lambda k: -size.get(k, 0))[:md_max]
    return [("group", g) for g in groups] + [("keyword", k) for k in kws]


def to_markdown(res, md_max=30):
    out = [f"> {n}" for n in res["notes"]]
    if out:
        out.append("")
    months, b = res["months"], res["baseline"]
    picked = pick_labels(res, md_max)
    idx = {(r["kind"], r["label"], r["medium"], r["month"]): r for r in res["rows"]}
    btxt = f"기준 {b[0]}~{b[1][5:]} 평균"

    out.append("| 키워드 | 매체 | " + btxt + " | " + " | ".join(f"{m} (기준 대비)" for m in months) + " | 표시 |")
    out.append("|---|---|---:|" + "---:|" * len(months) + "---|")
    for kind, label in picked:
        for med in L.MEDIA:
            rs = [idx[(kind, label, med, m)] for m in months]
            flags = list(dict.fromkeys(f for r in rs for f in r["flags"]))
            cells = [f"{_fmt(r['value'])} ({_pct(r['r_base'])})" for r in rs]
            out.append(f"| {_label(rs[0])} | {L.MEDIA_KO[med]} | {_fmt(rs[0]['baseline_avg'])} | "
                       + " | ".join(cells) + f" | {'; '.join(flags)} |")
    out.append("")
    out.append("| 키워드 | 매체 | " + " | ".join(f"{m} 전월비 / 전년 동월비" for m in months) + " |")
    out.append("|---|---|" + "---:|" * len(months))
    for kind, label in picked:
        for med in L.MEDIA:
            rs = [idx[(kind, label, med, m)] for m in months]
            out.append(f"| {_label(rs[0])} | {L.MEDIA_KO[med]} | "
                       + " | ".join(f"{_pct(r['r_prev'])} / {_pct(r['r_yoy'])}" for r in rs) + " |")

    sidx = {(s["kind"], s["label"], s["medium"]): s for s in res["seasonality"]}
    sea_rows = []
    for kind, label in picked:
        s = sidx[(kind, label, "total")]
        if len(s["years"]) < 2:
            continue
        cur = s["years"][0]
        cells = []
        for mi in cur["months"]:
            rng = ("–" if mi.get("past_min") is None
                   else f"{_pct(mi['past_min'])}~{_pct(mi['past_max'])}")
            inside = {True: "안", False: "밖", None: "–"}[mi.get("within_past_range")]
            cells.append(f"{_pct(mi['ratio'])} (과거 {rng} · {inside})")
        sea_rows.append(f"| {label}{' (묶음)' if kind == 'group' else ''} | " + " | ".join(cells) + " |")
    if sea_rows:
        out.append("")
        out.append("계절성 (합계 · 비교 월 ÷ 같은 해 기준 구간 평균 − 1 · 과거 연도 범위와 비교):")
        out.append("")
        out.append("| 키워드 | " + " | ".join(f"{m}" for m in months) + " |")
        out.append("|---|" + "---:|" * len(months))
        out.extend(sea_rows)

    shown = sum(1 for k, _ in picked if k == "keyword")
    if res["keyword_count"] > shown:
        out.append("")
        out.append(f"키워드 {res['keyword_count']}개 중 {shown}개만 보였다(마지막 비교 월 합계 순). 전체는 엑셀 요약표에 있다.")

    unknown = sorted({r["file"] for r in res["relations"] if r["relation"] == "unknown"})
    if unknown:
        out.append("")
        out.append("요청 키워드 목록이 없는 파일(download_url 로 받은 data 배열 등): " + ", ".join(unknown)
                   + " · 이 파일들은 요청과 응답의 차이를 확인하지 못했다.")
    diffs = [r for r in res["relations"] if r["relation"] not in ("same", "unknown")]
    if diffs or res["missing"]:
        out.append("")
        out.append("요청과 응답이 다른 키워드 (합산하지 않음):")
        for r in diffs:
            out.append(f"- 돌아온 '{r['returned']}' · {REL_KO[r['relation']]}"
                       + (f" · 요청 '{r['requested']}'" if r["requested"] else ""))
        for m in res["missing"]:
            out.append(f"- 요청 '{m['requested']}' · 응답에 없음"
                       + (f" (띄어쓰기 병합 행 '{m['merged_into']}'으로 옴)" if m["merged_into"] else ""))
    if res["duplicates"]:
        out.append("")
        out.append("여러 파일에 같은 키워드 (한 번만 씀):")
        for d in res["duplicates"]:
            out.append(f"- '{d['keyword']}' 가 {d['file']} 에도 있음 · {d['kept']} 의 행만 씀")
    out.append("")
    out.append(res["basis_line"])
    return "\n".join(out)


def formulas(res):
    b = f"{res['baseline'][0]}~{res['baseline'][1]}"
    return [
        ("기준 구간 평균", f"기준 구간({b}) 안에서 계산에 쓸 수 있는 달 값의 산술평균. 값이 없는 달은 분모에서도 뺀다. 뺀 달은 '표시'에, 쓴 달 수는 '평균에 쓴 달 수'에 적는다."),
        ("비교 월", "--months 로 준 달들. 없으면 --base, 그것도 없으면 응답의 가장 최근 달."),
        ("기준 대비 증감 / 증감률", "비교 월 값 − 기준 구간 평균 / 비교 월 값 ÷ 기준 구간 평균 − 1."),
        ("전월비 증감 / 증감률", "비교 월 값 − 바로 앞 달 값 / 비교 월 값 ÷ 바로 앞 달 값 − 1. 앞 달 값이 0 이면 증감률을 비운다."),
        ("전년 동월비 증감 / 증감률", "비교 월 값 − 12개월 전 값 / 비교 월 값 ÷ 12개월 전 값 − 1."),
        ("구글 · 네이버 · 합계", "응답 monthly_volume 의 gg · nv · total 을 각각 따로 계산한다. 합계를 다시 더해 만들지 않는다."),
        ("값이 없는 달", "값이 null 이거나 키가 없는 달(nv_code 등 코드만 온 달 포함)은 0 으로 치지 않고 계산에서 뺀다. '응답에 없음'으로 표시한다."),
        ("미수집으로 본 0", f"값이 0 인데 앞뒤 달이 둘 다 {DIP_FLOOR} 이상이면 미수집으로 보고 계산에서 뺀다."),
        ("수집 이상 가능", f"0 이 아닌 값이 앞뒤 달 둘 다의 {DIP_RATIO:.0%} 아래(앞뒤 달 둘 다 {DIP_FLOOR} 이상일 때)면 표시만 하고 계산에는 넣는다."),
        ("구간 값 한 칸", "구글 값은 구간 값(10, 20, …, 1,000, 1,300, …)으로 온다. 비교한 두 값이 구간 사다리에서 한 칸 차이면 표시한다(기준 구간 대비는 구간의 모든 달이 비교 월과 한 칸 안일 때). 이 차이는 늘었다·줄었다고 쓰지 않는다."),
        ("요청과 다른 키워드", "띄어쓰기만 다른 행(띄어쓰기 병합 행)과 글자 하나 다른 행(철자 변형 행)은 요청 키워드와 함께 적는다. 철자 변형 행은 묶음 합에 더하지 않는다. 요청 키워드가 응답에 없고 띄어쓰기 병합 행만 왔으면 그 행을 한 번만 쓴다."),
        ("같은 키워드가 여러 파일에", "처음 읽은 파일의 행 하나만 쓴다. 조회기록 시트에 적는다."),
        ("묶음", "--groups 로 준 키워드들의 같은 달 값을 더한다. 어떤 키워드가 그 달 값이 없으면 나머지만 더하고 '표시'에 그 달을 적는다."),
        ("계절성", "기준 구간과 비교 월을 1년, 2년 … 씩 당겨 같은 계산을 한다: 그해 비교 월 값 ÷ 그해 기준 구간 평균 − 1. 올해 값이 과거 연도 값의 최소~최대 안에 있으면 '안'이다."),
        ("최근 24개월", f"가장 최근 달({res['latest_month']})까지 {TREND_MONTHS}개월의 값을 키워드·매체별 한 줄로 펼친다. 빈칸은 응답에 없는 달이다."),
        ("조회 비용", "응답 봉투의 cost_detail.total_cost 를 파일별로 더한다. 봉투가 없는 파일은 비용을 알 수 없다고 적는다."),
    ]


def to_xlsx(res, path):
    from xlsx_lite import Workbook, Num, Pct
    wb = Workbook()
    ws = wb.sheet("요약표", widths=[24, 22, 16, 8, 16, 14, 10, 10, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 70])
    ws.row(["키워드(돌아온 행)", "요청 키워드", "요청과의 관계", "매체", "기준 구간", "기준 구간 평균", "평균에 쓴 달 수",
            "비교 월", "비교 월 값", "기준 대비 증감", "기준 대비 증감률",
            "전월 값", "전월비 증감", "전월비 증감률", "전년 동월 값", "전년 동월비 증감", "전년 동월비 증감률",
            "", "표시"], header=True)
    for r in res["rows"]:
        ws.row([r["label"] if r["kind"] == "keyword" else f"{r['label']} (묶음: {r['returned']})",
                r["requested"] or "", REL_KO[r["relation"]], L.MEDIA_KO[r["medium"]], r["baseline"],
                Num(r["baseline_avg"], 1), Num(r["baseline_used"]), r["month"], Num(r["value"]),
                Num(r["d_base"], 1), Pct(r["r_base"]),
                Num(r["prev_month_value"]), Num(r["d_prev"]), Pct(r["r_prev"]),
                Num(r["yoy_value"]), Num(r["d_yoy"]), Pct(r["r_yoy"]), "",
                "; ".join(r["flags"])])
    ws.set_filter()
    ws.row([])
    for n in res["notes"]:
        ws.row([n])
    ws.row([res["basis_line"]])

    wm = wb.sheet("월별 원자료", widths=[24, 22, 16, 10, 12, 12, 12, 60])
    wm.row(["키워드(돌아온 행)", "요청 키워드", "요청과의 관계", "월", "구글(gg)", "네이버(nv)", "합계(total)", "비고"], header=True)
    for m in res["monthly"]:
        wm.row([m["keyword"] + (" (묶음)" if m["kind"] == "group" else ""), m["requested"] or "",
                REL_KO[m["relation"]], m["month"], Num(m["gg"]), Num(m["nv"]), Num(m["total"]), m["note"]])
    wm.set_filter()

    wf = wb.sheet("계산식", widths=[28, 110])
    wf.row(["열", "계산 방법"], header=True)
    for k, v in formulas(res):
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
    for d in res["duplicates"]:
        wq.row([f"중복 행: '{d['keyword']}' 가 {d['file']} 에도 있음 · {d['kept']} 의 행만 씀"])

    trend = [L.month_add(res["latest_month"], -k) for k in range(TREND_MONTHS - 1, -1, -1)]
    wt = wb.sheet("최근 24개월", widths=[24, 8] + [9] * len(trend))
    wt.row(["키워드", "매체"] + trend, header=True)
    by = {}
    for m in res["monthly"]:
        by.setdefault((m["kind"], m["keyword"]), {})[m["month"]] = m
    for (kind, kw), mm in by.items():
        for med in L.MEDIA:
            wt.row([kw + (" (묶음)" if kind == "group" else ""), L.MEDIA_KO[med]]
                   + [Num(mm[t][med]) if t in mm else None for t in trend])
    wt.set_filter()

    months = res["months"]
    wsz = wb.sheet("계절성", widths=[24, 8, 8, 18, 14] + [12, 12] * len(months))
    head = ["키워드", "매체", "몇 년 전", "기준 구간", "기준 구간 평균"]
    for m in months:
        head += [f"{m[5:]}월 값", f"{m[5:]}월 ÷ 기준 − 1"]
    wsz.row(head, header=True)
    for s in res["seasonality"]:
        for y in s["years"]:
            cells = [s["label"] + (" (묶음)" if s["kind"] == "group" else ""), L.MEDIA_KO[s["medium"]],
                     Num(y["year_back"]), y["baseline"], Num(y["baseline_avg"], 1)]
            for mi in y["months"]:
                cells += [Num(mi["value"]), Pct(mi["ratio"])]
            wsz.row(cells)
    wsz.set_filter()
    wb.save(path)


def _ym(s, what):
    if not YM_RE.match(s or ""):
        raise SystemExit(f"❌ {what} 는 YYYY-MM 형식: {s!r}")
    return s


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--base")
    ap.add_argument("--months")
    ap.add_argument("--baseline")
    ap.add_argument("--groups")
    ap.add_argument("--md-max", type=int, default=30)
    ap.add_argument("--xlsx")
    ap.add_argument("--json")
    ap.add_argument("--today")
    a = ap.parse_args(argv)
    groups = json.loads(Path(a.groups).read_text(encoding="utf-8")) if a.groups else None
    today = datetime.date.fromisoformat(a.today) if a.today else None
    months = [_ym(m.strip(), "--months") for m in a.months.split(",") if m.strip()] if a.months else None
    base = _ym(a.base, "--base") if a.base else None
    baseline = None
    if a.baseline:
        parts = a.baseline.split(":")
        if len(parts) == 1:
            parts = parts * 2
        if len(parts) != 2:
            raise SystemExit("❌ --baseline 은 YYYY-MM:YYYY-MM 형식")
        baseline = (_ym(parts[0], "--baseline"), _ym(parts[1], "--baseline"))
        if baseline[0] > baseline[1]:
            raise SystemExit("❌ --baseline 의 앞 달이 뒤 달보다 늦다")
    res = compute(a.files, months=months, baseline=baseline, base=base, groups=groups, today=today)
    if a.json:
        Path(a.json).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.xlsx:
        to_xlsx(res, a.xlsx)
    print(to_markdown(res, a.md_max))
    if a.xlsx:
        print(f"\n엑셀: {a.xlsx}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
