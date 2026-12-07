#!/usr/bin/env python3
"""make_price.py · 가격 예시 HTML 을 만든다.

    EVAL_DIR=<평가 폴더> python3 make_price.py

**다시 돌려서 재지 않는다. 호출 수를 세어 계산한다.**

리스닝마인드 과금은 호출당 상수다 — 결과가 1건이든 10,000건이든 한 번 부르면
같은 값이 청구된다. 그래서 큰 카테고리의 비용을 알려고 큰 카테고리를 실제로
살 필요가 없다. 단가만 실측으로 확정하면 나머지는 산수다.

    비용 = (수집 호출 수 + 검색량 호출 수) × 단가
    검색량 호출 수 = 올림(키워드 수 ÷ 1,000)

이 공식은 세 곳에서 따로 확인됐다 (`references/pricing.md` 에 근거를 적었다).
자가진단 실행 기록(`grading/results.json`)에서 **단가를 읽어** 쓰므로, 요금이
바뀌면 다시 돌리기만 하면 가격표가 따라 움직인다. 손으로 옮겨 적지 않는다.

설정은 `cases.json` 의 `spec.pricing` 에 있다. 없으면 만들지 않는다 —
빈 표를 내는 것보다 안 내는 편이 낫다.
"""
from __future__ import annotations

import json
import math
import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from doc_style import CSS, e, mark, tbl  # noqa: E402  평가보고서와 같은 서식

EV = Path(os.environ.get("EVAL_DIR", Path(__file__).resolve().parent.parent))
CFG = json.load(open(EV / "cases.json", encoding="utf-8"))
SPEC = CFG.get("spec", {})
P = SPEC.get("pricing") or {}

if not P:
    sys.exit(
        "spec.pricing 이 없습니다 · cases.example.json 의 _pricing 설명을 보고 채우세요.\n"
        "가격 예시는 설정이 있을 때만 만듭니다 (빈 표를 내지 않습니다)."
    )

RES = EV / "grading" / "results.json"
R = json.load(open(RES, encoding="utf-8")) if RES.exists() else {}
F = json.load(open(EV / "findings.json", encoding="utf-8")) if (EV / "findings.json").exists() else {}

LIMA_PER_USD = 10  # 요금 안내 기준 · 10 Lima = US$1


# ──────────────────────────────────────────────────────────────────
# 단가 · 실행 기록에서 읽는다 (설정에 적힌 값은 못 읽었을 때만 쓴다)
# ──────────────────────────────────────────────────────────────────
def measured_unit_costs() -> dict:
    """log.jsonl 에서 도구별 단가를 뽑는다 · 값이 하나로 모이는 것만 인정한다.

    한 도구가 호출마다 다른 값으로 청구됐다면 '호출당 상수' 라는 전제가 깨진
    것이므로 단가로 쓰지 않는다 — 그런 도구는 경고로 남기고 설정값을 쓴다.
    """
    seen: dict[str, set] = {}
    for c in CFG.get("cases", []):
        log = c.get("log")
        if not log or not Path(log).exists():
            continue
        for line in open(log, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            cost = rec.get("cost")
            if cost is None:
                continue
            tool = (rec.get("tool") or "").rsplit("__", 1)[-1]
            seen.setdefault(tool, set()).add(float(cost))
    out, mixed = {}, []
    for tool, vals in seen.items():
        nz = {v for v in vals if v > 0}
        if not nz:
            continue              # 비용이 안 드는 보조 스크립트
        if len(nz) == 1:
            out[tool] = nz.pop()
        else:
            mixed.append((tool, sorted(nz)))
    return {"unit": out, "mixed": mixed}


MEAS = measured_unit_costs()
UNIT = dict(P.get("unit_cost") or {})     # 설정값
for tool, cost in MEAS["unit"].items():   # 실측이 있으면 그것을 쓴다
    UNIT[tool] = cost

COLLECT_TOOL = P.get("collect_tool") or next(iter(UNIT), "intent_finder")
VOLUME_TOOL = P.get("volume_tool") or "keyword_info"
VOLUME_BATCH = int(P.get("volume_batch") or 1000)

collect_unit = float(UNIT.get(COLLECT_TOOL, 0) or 0)
volume_unit = float(UNIT.get(VOLUME_TOOL, 0) or 0)


def volume_calls(keywords: int) -> int:
    return math.ceil(keywords / VOLUME_BATCH) if keywords else 0


# ──────────────────────────────────────────────────────────────────
# 카테고리별 계산
# ──────────────────────────────────────────────────────────────────
rows = []
for cat in P.get("categories", []):
    kw = int(cat.get("keywords") or 0)
    cc = int(cat.get("collect_calls") or 0)
    vc = cat.get("volume_calls")
    vc = int(vc) if vc is not None else volume_calls(kw)
    lima = round(cc * collect_unit + vc * volume_unit, 2)
    rows.append({
        "name": cat.get("name") or "",
        "keywords": kw,
        "collect": cc,
        "volume": vc,
        "calls": cc + vc,
        "lima": lima,
        "usd": round(lima / LIMA_PER_USD, 2),
        "note": cat.get("note") or "",
        "measured": bool(cat.get("measured")),
    })
rows.sort(key=lambda r: r["lima"])


def f(n) -> str:
    return f"{n:,.0f}" if float(n) == int(float(n)) else f"{n:,.2f}"


# ──────────────────────────────────────────────────────────────────
# 글
# ──────────────────────────────────────────────────────────────────
NAME = P.get("skill") or SPEC.get("name") or "스킬"
TODAY = P.get("date") or str(date.today())
UNITS_SEEN = sorted(MEAS["unit"].items())

# ──────────────────────────────────────────────────────────────────
# 글 · 평가보고서와 **같은 뼈대**를 쓴다 (목차 + 본문 820px)
#
# 두 문서는 같은 실행 기록에서 나오므로 같아 보여야 한다. 뼈대가 다르면
# 읽는 사람은 다른 사람이 만든 다른 문서로 받아들인다.
# ──────────────────────────────────────────────────────────────────
SECTIONS = [
    ("1", "unit", "단가", "호출당 얼마"),
    ("2", "how", "비용이 정해지는 방식", "공식"),
    ("3", "scale", "카테고리 크기별 비용", f"예시 {len(rows)}건"),
    ("4", "basis", "근거 · 유의사항", "실측 · 조건"),
]


def toc_html(cls=""):
    lis = "".join(
        '<li><span class="n">%s</span><a href="#%s">%s</a><small>%s</small></li>'
        % (n, anchor, e(label), e(small))
        for n, anchor, label, small in SECTIONS)
    return (f'<nav class="toc {cls}" aria-label="목차"><span class="label">목차</span>'
            f"<ol>{lis}</ol></nav>")


o: list[str] = []
A = o.append

A('<div class="layout">')
A(toc_html())
A('<article class="doc">')

# ───────── 표지 ─────────
A('<header class="cover">')
A(f'<span class="kicker">{e(NAME)} · 가격 예시</span>')
A(f"<h1>{e(NAME)} 가격 예시</h1>")
A(f'<p class="lead">{mark(P.get("lead") or "이 스킬을 한 번 돌릴 때 드는 리마입니다.")}</p>')
A('<dl class="meta">')
meta = [("스킬", NAME), ("기준일", TODAY)]
if P.get("market"):
    meta.append(("시장", P["market"]))
meta.append(("요금 단위", f"{LIMA_PER_USD} Lima = US$1"))
for k, v in meta:
    A(f"<dt>{e(k)}</dt><dd>{mark(v)}</dd>")
A("</dl>")
A(toc_html("toc-inline"))
A("</header>")

# ───────── 1 · 단가 ─────────
A('<section id="unit"><div class="head"><h2><span class="no">1</span>단가</h2>'
  "<p class=\"note\">호출당 상수입니다. <b>한 번 부르면 결과가 1건이든 "
  f"{f(VOLUME_BATCH)}건이든 같은 값이 청구됩니다.</b> 그래서 비용은 결과 "
  "크기가 아니라 <b>호출 횟수</b>로 정해집니다.</p></div>")
unit_rows = []
for tool, cost in sorted(UNIT.items()):
    if not cost:
        continue
    how = ('<span class="st ok">실측</span>' if tool in MEAS["unit"]
           else '<span class="st na">설정값</span>')
    desc = (P.get("unit_note") or {}).get(tool, "")
    if tool == VOLUME_TOOL and not desc:
        desc = f"키워드 {f(VOLUME_BATCH)}개마다 1회"
    unit_rows.append([f"<code>{e(tool)}</code>", f"{f(cost)} Lima", how, mark(desc)])
A(tbl(["도구", "1회 비용", "출처", "설명"], unit_rows))
if MEAS["mixed"]:
    A('<p class="note warn">호출마다 값이 다른 도구가 있습니다 — '
      + " · ".join(f"<code>{e(t)}</code> {v}" for t, v in MEAS["mixed"])
      + ". 호출당 상수라는 전제가 맞는지 확인하세요.</p>")
A("</section>")

# ───────── 2 · 공식 ─────────
A('<section id="how"><div class="head">'
  '<h2><span class="no">2</span>비용이 정해지는 방식</h2></div>')
A('<div class="formula">비용 = (수집 호출 + 검색량 호출) × 단가'
  f'<br>검색량 호출 = 올림(키워드 수 ÷ {f(VOLUME_BATCH)})</div>')
A('<ul class="obs">'
  f"<li><b>수집</b>(<code>{e(COLLECT_TOOL)}</code>) · 키워드를 모으는 "
  "호출입니다. 카테고리가 넓을수록 여러 번 나눠 부릅니다.</li>"
  f"<li><b>검색량</b>(<code>{e(VOLUME_TOOL)}</code>) · 모은 키워드에 48개월 "
  f"검색량을 붙입니다. {f(VOLUME_BATCH)}개씩 끊어 부르므로 <b>키워드 수에 "
  "비례</b>합니다.</li>"
  "<li>캐시에 있는 데이터는 청구되지 않습니다. 같은 시드를 다시 만들면 "
  "그만큼 줄어듭니다.</li></ul>")
A("</section>")

# ───────── 3 · 카테고리별 ─────────
A('<section id="scale"><div class="head">'
  '<h2><span class="no">3</span>카테고리 크기별 비용</h2>'
  '<p class="note">작은 카테고리부터 큰 카테고리까지 늘어놓았습니다. '
  "<b>키워드 수는 돌려 보기 전에는 알 수 없어</b>, 예상보다 큰 시드는 비용이 "
  "몇 배로 늘 수 있습니다.</p></div>")
cat_rows = []
for r in rows:
    nm = e(r["name"]) + (' <span class="st ok">실측</span>' if r["measured"] else "")
    cat_rows.append([nm, f(r["keywords"]), f(r["collect"]), f(r["volume"]),
                     f(r["calls"]), f"<b>{f(r['lima'])}</b>", f"${f(r['usd'])}"])
A(tbl(["카테고리", "키워드", "수집 호출", "검색량 호출", "총 호출", "Lima", "달러"],
      cat_rows, cls="num-table"))
if any(r["note"] for r in rows):
    A('<ul class="obs">' + "".join(
        f"<li><b>{e(r['name'])}</b> · {mark(r['note'])}</li>"
        for r in rows if r["note"]) + "</ul>")
A("</section>")

# ───────── 4 · 근거 ─────────
A('<section id="basis"><div class="head">'
  '<h2><span class="no">4</span>근거 · 유의사항</h2></div>')
ev = []
if UNITS_SEEN:
    tot = (R.get("numbers") or {}).get("cost_total")
    line = ("단가는 <b>이 스킬을 실제로 돌려 받은 청구액</b>"
            "(응답의 <code>cost_detail.total_cost</code>)입니다 — "
            + " · ".join(f"<code>{e(t)}</code> {f(c)} Lima" for t, c in UNITS_SEEN))
    if tot:
        line += f". 그 실행의 합계는 {f(tot)} Lima 였습니다"
    ev.append(line + ".")
ev.append(f"Lima 는 리스닝마인드 요금 단위로, 요금 안내 기준 "
          f"<b>{LIMA_PER_USD} Lima = US$1</b> 입니다.")
ev += [mark(x) for x in (P.get("caveats") or [])]
A('<ul class="obs">' + "".join(f"<li>{x}</li>" for x in ev) + "</ul>")
if P.get("not_charged"):
    A('<p class="note"><b>돈이 들지 않는 것</b> · '
      + " · ".join(mark(x) for x in P["not_charged"]) + "</p>")
A("</section>")

A("</article></div>")

EXTRA = """
.formula{font-family:var(--f-mono);font-size:.92rem;background:color-mix(in srgb,var(--ink) 4%,var(--paper));
  border-left:3px solid var(--accent);padding:14px 16px;line-height:2}
.warn{color:var(--mark)}
.num-table td:nth-child(n+2){text-align:right;font-variant-numeric:tabular-nums}
.num-table td:first-child{text-align:left}
"""

html_out = ('<!doctype html><html lang="ko"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{e(NAME)} 가격 예시</title>"
            f"<style>{CSS}{EXTRA}</style></head><body>{''.join(o)}</body></html>")

out = EV / "grading" / "가격예시.html"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(html_out, encoding="utf-8")
print(f"→ {out} ({len(html_out):,} bytes)")
for r in rows:
    print(f"  {r['name']:<14} 키워드 {r['keywords']:>8,} · 호출 {r['calls']:>4} "
          f"· {r['lima']:>8,.1f} Lima · ${r['usd']:,.2f}")
