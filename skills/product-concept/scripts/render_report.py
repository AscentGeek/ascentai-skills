#!/usr/bin/env python3
"""render_report.py · 제품 컨셉 발굴 슬라이드 페이지를 만든다.

작업 폴더의 집계 결과(lm_*.json)를 읽어 화면 데이터(D)를 만들고,
템플릿(scripts/templates/product-concept.html)에 라벨(labels/product-concept.<lang>.json)과 함께 넣는다.
화면에 보이는 수치는 모두 여기서 집계 결과를 옮긴 것이다 · 새로 계산하지 않는다.

사용:
  python3 scripts/render_report.py --workdir "{WORKDIR}" \
      --category "<카테고리>" --gl kr --lang kr --date 2026-12-09 \
      --out "{WORKDIR}/product-concept-report.html"
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
TEMPLATE = SKILL_DIR / "scripts" / "templates" / "product-concept.html"  # 16:9 슬라이드형 컨셉 보드
LABELS = SKILL_DIR / "labels"
PH = re.compile(r"\{\{kw:([^}]+)\}\}")


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def norm(k):
    return re.sub(r"\s+", " ", str(k).strip().lower())


def pct(v):
    if v is None:
        return "–"
    s = f"{v:.1f}" if abs(v) < 100 and v % 1 else f"{math.floor(v + 0.5)}"  # 화면(JS Math.round)과 같은 반올림
    return ("+" if v > 0 else "") + s.replace("-", "−") + "%"


def num(n, lang):
    return f"{n:,}"  # 세 나라 모두 천 단위 쉼표


def used_items(ai, dt):
    """화면에서 열어 볼 수 있는 개요만 싣는다 · 특징·사용 상황·제품 중 하나라도 걸린 것."""
    used = {h["k"] for x in ai["pts"] + ai["scenes"] + (dt or {}).get("products", []) for h in x["hits"]}
    return {k: v for k, v in ai["items"].items() if k in used}


def main():
    p = argparse.ArgumentParser(description="제품 컨셉 발굴 · HTML 렌더")
    p.add_argument("--workdir", required=True)
    p.add_argument("--category", required=True)
    p.add_argument("--gl", required=True, choices=["kr", "jp", "us"])
    p.add_argument("--lang", required=True, choices=["kr", "jp", "us"])
    p.add_argument("--date", required=True, help="작성일 YYYY-MM-DD")
    p.add_argument("--aio-date", help="AI 개요 조회일 · 없으면 --date")
    p.add_argument("--out", required=True)
    p.add_argument("--template", default="product-concept.html", help="scripts/templates 안의 템플릿 파일 이름")
    a = p.parse_args()

    W = Path(a.workdir)
    L = load(LABELS / f"product-concept.{a.lang}.json")
    col, keep, kvd = load(W / "lm_collect.json"), load(W / "lm_keep.json"), load(W / "lm_kv.json")
    gdat, cons, aio = load(W / "lm_groups.json"), load(W / "lm_concepts.json")["concepts"], load(W / "lm_aio.json")
    detail = load(W / "lm_detail.json") if (W / "lm_detail.json").exists() else {}
    strat = load(W / "lm_strategy_raw.json") if (W / "lm_strategy_raw.json").exists() else {}
    min_base = detail.get("_meta", {}).get("min_base", 10)
    if min_base == int(min_base):
        min_base = int(min_base)
    kv = kvd["kv"]
    gmap = {g["id"]: g for g in gdat["groups"]}

    def kwfmt(m):
        k = norm(m.group(1))
        r = kv.get(k)
        if r is None:
            sys.exit(f"❌ 검색 특징의 '{k}' 는 조회한 검색어가 아닙니다")
        f = L["kw_fmt"] if r["g"] is not None else L["kw_fmt_nog"]
        return f.format(k=k, avg=num(r["avg"], a.lang), g=pct(r["g"]))

    SPH = re.compile(r"\{\{(rise|kw|need|peak|ci|aio_n)(?::([^}]+))?\}\}")

    def fill_strategy(text, gid, c):
        dt, ai = detail.get(gid) or {}, aio.get(gid) or {}

        def rep(m):
            kind, arg = m.group(1), (m.group(2) or "").strip()
            if kind in ("rise", "kw"):
                k = norm(arg)
                if k not in kv:
                    sys.exit(f"❌ {gid} 전략 근거의 '{arg}' 는 조회한 검색어가 아닙니다")
                r = kv[k]
                if kind == "kw":
                    return L["st_kw"].format(k=k, avg=num(r["avg"], a.lang))
                return L["st_rise"].format(k=k, b=num(round(r["p12"] / 12), a.lang), v=num(r["avg"], a.lang), g=pct(r["g"]))
            if kind == "need":
                nd = next((x for x in dt.get("needs", []) if x["name"] == arg), None)
                if not nd:
                    sys.exit(f"❌ {gid} 전략 근거의 니즈 '{arg}' 가 세부 니즈에 없습니다")
                return L["st_need"].format(k=arg, avg=num(nd["avg"], a.lang))
            if kind == "peak":
                return L["list_sep"].join(L["months_long"][x - 1] for x in dt.get("peak", []))
            if kind == "ci":
                v = dt.get("ci")
                lv = L["ci_hi"] if v is not None and v >= 67 else L["ci_mid"] if v is not None and v >= 34 else L["ci_lo"]
                return "–" if v is None else f"{v}({lv})"
            if kind == "aio_n":
                return str(ai.get("n", 0))
        return SPH.sub(rep, text)

    concepts = []
    for c in cons:
        g = gmap[c["gid"]]
        evset = {k for k, _ in c["ev"]}
        riset = {r[0] for r in (detail.get(c["gid"]) or {}).get("rising", [])}
        grows = [{"k": k, "avg": kv[k]["avg"], "g": kv[k]["g"], "t": kv[k]["t"][-24:], "ev": k in evset,
                  "up": k in riset and kv[k]["g"] is not None and g["g12"] is not None and kv[k]["g"] > g["g12"]}
                 for k in g["kws"] if kv[k]["s12"] > 0]          # 검색량 0인 검색어는 화면에서 뺀다
        ai = aio.get(c["gid"])
        concepts.append({
            "gid": c["gid"], "name": g["name"], "rank": g["rank"], "avg": g["avg"], "g12": g["g12"], "n": g["n"],
            "feat": PH.sub(kwfmt, c["feat"]), "grows": grows, "detail": detail.get(c["gid"]),
            "strategy": [{"t": x["title"], "e": fill_strategy(x["evidence"], c["gid"], c)} for x in strat.get(c["gid"], [])][:3],
            "props": [{"line": c["line"], "rows": [[L["worry"], c["worry"]]], "ev": c["ev"],
                       "aio": ({"n": ai["n"], "pts": ai["pts"], "scenes": ai["scenes"], "seeds": c["aio_seeds"], "collected": ai.get("collected", []),
                                "items": used_items(ai, detail.get(c["gid"]))} if ai else None)}]})

    # ▲ 가장 빨리 느는 상황 3개 · 월평균 100 이상에서만 고른다 (작은 수에서 튄 증감률을 막는다)
    fast = {g["id"] for g in sorted((g for g in gdat["groups"] if g["avg"] >= 100 and (g["g12"] or 0) > 0),
                                    key=lambda g: -g["g12"])[:3]}
    groups = [{"id": g["id"], "name": g["name"], "fast": g["id"] in fast,
               "t": [sum(v) for v in zip(*(kv[k]["t"][-24:] for k in g["kws"]))], "avg": g["avg"], "g12": g["g12"], "rank": g["rank"], "sel": g["sel"],
               "kws": [[k, kv[k]["avg"]] for k in g["kws"] if kv[k]["s12"] > 0]} for g in gdat["groups"]]

    country = L["countries"][a.gl]
    removed = L["list_sep"].join(L["removed_item"].format(k=k, n=len(v)) for k, v in keep["removed"].items() if v)
    aio_dates = sorted({d for v in aio.values() for d in v.get("collected", [])})
    fill = {
        "date": a.date, "country": country, "seeds": L["list_sep"].join(col["seeds"]),
        "n_coll": num(col["n_coll"], a.lang), "n_keep": num(len(keep["keep"]), a.lang),
        "zero": num(kvd["zero"], a.lang), "removed": removed or "–", "month": kvd["last_month"],
        "top": len(concepts), "aio_date": a.aio_date or a.date,
        "aio_seeds": L["group_sep"].join(L["list_sep"].join(c["aio_seeds"]) for c in cons),
        "min_base": num(min_base, a.lang),
        "drop_note": L["drop_note"].format(n=gdat["n_drop"]) if gdat.get("n_drop") else "",
    }
    D = {"months": kvd["months"][-24:], "concepts": concepts, "groups": groups,
         "meta": {"category": a.category, "seeds": col["seeds"], "date": a.date, "last_month": kvd["last_month"],
                  "country": country, "fill": fill, "min_base": min_base, "aio_snapshot": aio_dates}}

    html = (TEMPLATE.parent / a.template).read_text(encoding="utf-8")
    title = L["title"].format(category=a.category)
    for k, v in {"{{HTML_LANG}}": L["html_lang"], "{{TITLE}}": title, "{{FONT_URL}}": L["font_url"],
                 "{{FONT_FAMILY}}": L["font_family"],
                 "{{FONT_SERIF}}": L.get("font_serif", L["font_family"]), "{{FONT_URL_SERIF}}": L.get("font_url_serif", L["font_url"])}.items():
        html = html.replace(k, v)
    js = lambda o: json.dumps(o, ensure_ascii=False).replace("</", "<\\/")
    html = html.replace("/*__DATA__*/null", js(D)).replace("/*__LABELS__*/null", js(L))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(html, encoding="utf-8")
    print(f"✓ {a.out} · 상황 {len(groups)}개 · 컨셉 {len(concepts)}개 · {len(html):,} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
