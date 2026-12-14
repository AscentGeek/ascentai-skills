#!/usr/bin/env python3
"""render_report.py · lm_data.json(숫자) + lm_report.json(글) → 16:9 장표 HTML 한 파일

사용:
  python3 render_report.py --data "{WORKDIR}/lm_data.json" --report "{WORKDIR}/lm_report.json" \
      --lang kr --out "{WORKDIR}/positioning-report.html"

숫자(묶음 검색량·1년 변화·검색어 표)는 lm_data.json 에서 그대로 그린다.
lm_report.json 에는 글과 구성만 쓴다(스키마: references/positioning.md Step 7).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--lang", required=True, choices=REPORT_LANGS, help="리포트 언어 · UI 라벨")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    data = json.loads(Path(a.data).read_text(encoding="utf-8"))
    report = json.loads(Path(a.report).read_text(encoding="utf-8"))
    errs = check(report, data)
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
