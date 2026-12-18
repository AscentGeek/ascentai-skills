#!/usr/bin/env python3
"""render_report.py · lm_data.json(숫자) + lm_report.json(글) → 16:9 장표 HTML 한 파일

사용:
  python3 render_report.py --data "{WORKDIR}/lm_data.json" --report "{WORKDIR}/lm_report.json" \
      --aio "{WORKDIR}/lm_aio.json" --lang kr --out "{WORKDIR}/positioning-report.html"

숫자(묶음 검색량·1년 변화·검색어 표)는 lm_data.json 에서 그대로 그린다.
메시지 점검의 기준마다 pattern 이 걸린 AI 개요를 lm_aio.json(aio_evidence.py)에서 세고, 많은 순서로 놓는다.
lm_report.json 에는 글과 구성만 쓴다(스키마: references/positioning.md Step 7).
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from aio_evidence import find_hits, norm

ROOT = Path(__file__).resolve().parent  # scripts/ · templates/ · styles/ 가 이 아래에 있다
LABELS = ROOT.parent / "labels"          # 리포트 UI 라벨 · positioning.<lang>.json
REPORT_LANGS = ("kr", "jp", "us")

REQUIRED = {
    "meta": ["product", "date"],
    "cover": ["lede", "items"],
    "positioning": ["situation", "title", "group", "statement", "message", "features"],
}


def check(report: dict, data: dict) -> list[str]:
    errs = []
    for sec, keys in REQUIRED.items():
        if sec not in report:
            errs.append(f"'{sec}' 가 없다")
            continue
        errs += [f"'{sec}.{k}' 가 없다" for k in keys if k not in report[sec]]
    ids = {r["id"] for r in data.get("rows", [])}
    pos = report.get("positioning", {})
    if pos.get("group") and pos["group"] not in ids:
        errs.append(f"positioning.group '{pos['group']}' 이 lm_data.json 묶음에 없다")
    if len(report.get("cover", {}).get("items", [])) != 3:
        errs.append("cover.items 는 3개(포지셔닝 · 메시지 초안 · 서브 메시지)")
    if not report.get("evidence"):
        errs.append("evidence 가 비어 있다")
    for i, e in enumerate(report.get("evidence", [])):
        if e.get("type") == "path":
            errs += [f"evidence[{i}].{k} 가 없다" for k in ("seed", "prev", "out", "out_total") if k not in e]
        else:
            for b in e.get("blocks", []):
                if b.get("group") and b["group"] not in ids:
                    errs.append(f"evidence[{i}] 블록의 group '{b['group']}' 이 lm_data.json 에 없다")
        for k in e.get("sub_keywords", []) or []:
            if k not in data["K"]:
                errs.append(f"하위 검색어 '{k}' 의 검색량이 lm_data.json 에 없다")
    return errs


def attach_evidence(chk: dict, aio: dict) -> list[str]:
    """기준마다 근거 개요를 붙이고 개수가 많은 순서로 정렬한다 · 문제가 있으면 고칠 목록을 돌려준다."""
    items, errs = aio["items"], []
    groups = [[norm(k) for k in g] for g in chk.get("aio_same", [])]
    errs += [f"check.aio_same 의 '{k}' 는 수집한 AI 개요가 아니다" for g in groups for k in g if k not in items]
    same = {k: f"#{i}" for i, g in enumerate(groups) for k in g}
    rows = []
    for c in chk.get("criteria", []):
        if len(c) < 5 or not c[4]:
            errs.append(f"check.criteria '{c[0]}' 에 pattern(5번째 값)이 없다")
            continue
        try:
            hits = find_hits(c[4], items, same)
        except re.error as e:
            errs.append(f"check.criteria '{c[0]}' 의 pattern 오류 · {e}")
            continue
        if not hits:
            errs.append(f"check.criteria '{c[0]}' 를 말한 AI 개요가 없다 · pattern 을 고치거나 기준을 뺀다")
        rows.append({"row": c[:4], "hits": hits})
    if errs:
        return errs
    rows.sort(key=lambda r: -len(r["hits"]))
    chk["criteria"] = [r["row"] for r in rows]
    used = {h["k"] for r in rows for h in r["hits"]}
    chk["aio"] = {"n": len(items) - sum(len(g) - 1 for g in groups), "dates": aio.get("dates", []),
                  "hits": [r["hits"] for r in rows],
                  "items": {k: {"lines": v["lines"], "refs": v["refs"]} for k, v in items.items() if k in used}}
    for r in rows:
        print(f"  {len(r['hits']):>2}개 · {r['row'][0]}")
        for h in r["hits"]:
            print(f"       {h['k']}{' 외 ' + str(len(h['also'])) if h['also'] else ''}: {items[h['k']]['body'][h['l']][:90]}")
    return []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--aio", help="aio_evidence.py 결과 · check 가 있으면 필수")
    ap.add_argument("--lang", required=True, choices=REPORT_LANGS, help="리포트 언어 · UI 라벨")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    data = json.loads(Path(a.data).read_text(encoding="utf-8"))
    report = json.loads(Path(a.report).read_text(encoding="utf-8"))
    errs = check(report, data)
    if report.get("check"):
        if a.aio:
            errs += attach_evidence(report["check"], json.loads(Path(a.aio).read_text(encoding="utf-8")))
        else:
            errs.append("check 가 있으면 --aio lm_aio.json 이 필요하다 (aio_evidence.py)")
    if errs:
        print("❌ lm_report.json 을 고쳐야 한다:")
        for e in errs:
            print("  -", e)
        return 1

    # 리포트에 쓰는 검색어만 남겨 파일을 가볍게 한다
    used = set()
    for e in report.get("evidence", []):
        used.update(e.get("sub_keywords", []) or [])
        for b in e.get("blocks", []) or []:
            used.update(b.get("keywords", []) or [])
    slim = {**data, "K": {k: v for k, v in data["K"].items() if k in used}}

    tpl = (ROOT / "templates" / "positioning.html").read_text(encoding="utf-8")
    css = (ROOT / "styles" / "positioning.css").read_text(encoding="utf-8")
    L = json.loads((LABELS / f"positioning.{a.lang}.json").read_text(encoding="utf-8"))
    title = L["title"].format(product=report["meta"]["product"])
    dump = lambda o: json.dumps(o, ensure_ascii=False).replace("</", "<\\/")
    html = (tpl.replace("{{TITLE}}", title).replace("{{CSS}}", css)
               .replace("{{HTML_LANG}}", L["html_lang"]).replace("{{FONT_URL}}", L["font_url"])
               .replace("{{FONT_FAMILY}}", L["font_family"]).replace("{{LABELS}}", dump(L))
               .replace("{{DATA}}", dump(slim)).replace("{{REPORT}}", dump(report)))
    Path(a.out).write_text(html, encoding="utf-8")
    print(f"✅ {a.out} ({len(html) // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
