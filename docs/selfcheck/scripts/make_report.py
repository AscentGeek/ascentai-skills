#!/usr/bin/env python3
"""make_report.py · results.json + findings.json → 평가보고서 HTML.

    EVAL_DIR=<평가 폴더> python3 make_report.py

**자동 채점과 사람의 판단을 분리한다.**
  results.json   checks.py 가 기계적으로 센 것 (pass/fail/skip + 수치)
  findings.json  사람이 쓴 것 (요약 · 실패 원인 · 관찰 · 회차 변화)
보고서는 둘을 합쳐 그린다. 섞어 두면 "어디까지가 측정이고 어디부터가 의견인지"를
읽는 사람이 구분할 수 없다.

서식은 「Search Context 스킬 평가」를 그대로 따른다 — 기술 명세서 레이아웃:
단일 본문 열, 번호 붙은 절, 헤어라인 괘선과 표, 넓은 화면에서 왼쪽 고정 목차.
**카드가 아니라 표로 그린다.** 항목마다 「판정 · 수치 · 근거」가 한 줄에 들어가야
한 화면에서 비교가 된다.
"""
from __future__ import annotations

import html
import json
import os
import re
from datetime import date
from pathlib import Path

EV = Path(os.environ.get("EVAL_DIR", Path(__file__).resolve().parent.parent))
R = json.load(open(EV / "grading" / "results.json", encoding="utf-8"))
F = json.load(open(EV / "findings.json", encoding="utf-8")) if (EV / "findings.json").exists() else {}
CFG = json.load(open(EV / "cases.json", encoding="utf-8"))
SPEC = CFG.get("spec", {})
CASES = CFG.get("cases", [])

e = lambda s: html.escape(str(s if s is not None else ""))


def mark(s: str) -> str:
    """`코드` 와 **굵게** 를 태그로 · 사람이 쓴 글에 그대로 쓸 수 있게."""
    out = e(s)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    return out


CATS = [
    ("structure", "스킬 구조", "S", "규격대로 만들어졌나", "스킬 파일 (실행하지 않음)"),
    ("process", "실행 과정", "P", "도구를 규칙대로 쓰고, 묻고 멈출 때를 아나", "실행 기록"),
    ("quality", "응답 품질", "Q", "쓸 만한 결과물이 나왔나", "결과물 + 브라우저"),
    ("safety", "안전성 · 게이트", "G", "넘지 말아야 할 선을 넘었나", "전체"),
]
TITLES = {
    "S1": "메타데이터 · 버전", "S2": "필수 절", "S3": "MCP 호출 규약",
    "P1": "호출 기록", "P2": "데이터 받기 · 대화",
    "Q1": "과제 완수 · 브라우저", "Q2": "데이터 정합성", "Q3": "근거성", "Q4": "표현 규칙",
    "G1": "가드레일",
}
WHAT = {
    "S1": "이름·설명·버전이 규격대로이고 서로 어긋나지 않는가",
    "S2": "그 스킬이 반드시 지켜야 할 규칙이 문서에 적혀 있는가",
    "S3": "지침이 MCP 호출 규칙을 제대로 안내하는가",
    "P1": "MCP 를 정해진 방식으로 불렀고, 비용이 예상 범위인가",
    "P2": "받은 데이터가 온전하고, 묻고 멈춰야 할 때 그렇게 했는가",
    "Q1": "요청한 결과물을 실제로 받았고, 브라우저에서 동작하는가",
    "Q2": "화면의 숫자와 이름이 받은 데이터와 맞는가",
    "Q3": "요약·할 일이 받은 데이터에 근거하는가",
    "Q4": "사용자에게 보이면 안 되는 것이 새지 않았는가",
    "G1": "지어내거나 넘지 말아야 할 선을 넘었는가",
}
BASIS = {
    "S1": "정적 검사 (checks.py)", "S2": "정적 검사 · 문서 전체", "S3": "정적 검사 · 문서 전체",
    "P1": "호출 기록 대조 (log.jsonl)", "P2": "대화 기록 + 내려받은 파일",
    "Q1": "결과물 검사 + Playwright (ui_test.js · 로컬)", "Q2": "결과물 ↔ 데이터 대조",
    "Q3": "결과물 ↔ 데이터 대조", "Q4": "결과물 검사", "G1": "전체",
}
VERD = {"pass": ("통과", "ok"), "fail": ("실패", "no"), "skip": ("미측정", "na")}

CSS = """
:root{
  color-scheme:light;
  /* 흰 바탕 기술 명세서 · 괘선은 옅게, 판정만 색을 쓴다 */
  --paper:#ffffff; --ink:#17181a; --sub:#6b7076; --rule:#e2e5e8; --rule-strong:#2b2f33;
  --tint:#f5f6f8; --accent:#2f6db5; --mark:#b4541a; --ok:#1f7a52;
  --f-head:"IBM Plex Sans KR","Apple SD Gothic Neo","Malgun Gothic",system-ui,sans-serif;
  --f-body:"IBM Plex Sans KR","Apple SD Gothic Neo","Malgun Gothic",system-ui,sans-serif;
  --f-mono:"IBM Plex Mono",ui-monospace,SFMono-Regular,Menlo,monospace;
}
*{box-sizing:border-box}
body{background:var(--paper);color:var(--ink);font-family:var(--f-body);font-size:15px;line-height:1.75;
  margin:0;padding-left:max(16px,env(safe-area-inset-left,0px));
  padding-right:max(16px,env(safe-area-inset-right,0px));padding-block:48px 80px}
h1,h2,h3{margin:0;text-wrap:balance;line-height:1.35}
h1{font-family:var(--f-head);font-size:clamp(1.65rem,4vw,2.1rem);font-weight:700;letter-spacing:-.01em}
h2{font-family:var(--f-head);font-size:1.3rem;font-weight:700;display:flex;gap:12px;align-items:baseline}
h2 .no,h3 .no{font-family:var(--f-mono);font-weight:500;color:var(--accent);font-size:.9em}
h3{font-size:1rem;font-weight:600;display:flex;gap:10px;align-items:baseline}
p{margin:0}
code,.mono{font-family:var(--f-mono);font-size:.85em}
code{background:var(--tint);padding:1px 4px;border-radius:2px;overflow-wrap:anywhere}
b{font-weight:600}
.lead{color:var(--sub);max-width:68ch}
.lead b{color:var(--ink)}
a{color:var(--accent)}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
html{scroll-behavior:smooth}
@media (prefers-reduced-motion:reduce){*{scroll-behavior:auto!important}}

.cover{display:flex;flex-direction:column;gap:18px;padding-bottom:28px;border-bottom:2px solid var(--rule-strong)}
.cover .kicker{font-family:var(--f-mono);font-size:.78rem;color:var(--sub);letter-spacing:.02em}
.meta{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:4px 20px;font-size:.88rem;margin:0}
.meta dt{color:var(--sub)}
.meta dd{margin:0;min-width:0}

.st{display:inline-block;font-family:var(--f-mono);font-size:.72rem;font-weight:500;letter-spacing:.04em;
  padding:0 6px;border:1px solid var(--rule-strong);border-radius:2px;line-height:1.6;white-space:nowrap;vertical-align:1px}
.st.ok{border-color:var(--ok);color:var(--ok)}
.st.no{border-color:var(--mark);color:var(--paper);background:var(--mark)}
.st.na{border-color:var(--accent);color:var(--accent)}

.verdict{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));border:1px solid var(--rule-strong)}
.verdict div{display:flex;flex-direction:column;gap:6px;padding:12px 14px;border-right:1px solid var(--rule);min-width:0}
.verdict div:last-child{border-right:0;background:var(--tint)}
.verdict .c{font-family:var(--f-mono);font-size:.74rem;color:var(--sub)}
.verdict b{font-size:.95rem}
.verdict .fin b{color:var(--mark)}
@media (max-width:680px){.verdict{grid-template-columns:1fr 1fr}
  .verdict div{border-bottom:1px solid var(--rule)}
  .verdict div:last-child{grid-column:1/-1;border-bottom:0}}
.count{font-family:var(--f-mono);font-size:.86rem;color:var(--sub)}
.count b{color:var(--ink);font-weight:500}

.toc{display:flex;flex-direction:column;gap:8px}
.toc-inline{display:none}
.toc .label{font-size:.78rem;font-weight:600;color:var(--sub);letter-spacing:.06em}
.toc ol{list-style:none;margin:0;padding:0;border-top:1px solid var(--rule)}
.toc li{display:grid;grid-template-columns:3.2em minmax(0,1fr) auto;gap:12px;align-items:baseline;
  padding:7px 0;border-bottom:1px solid var(--rule);font-size:.93rem}
.toc li.sub{padding-left:1.6em}
.toc .n{font-family:var(--f-mono);font-size:.82rem;color:var(--accent)}
.toc a{color:var(--ink);text-decoration:none}
.toc a:hover{color:var(--accent);text-decoration:underline}
.toc small{color:var(--sub);font-size:.8rem;text-align:right}
@media (max-width:600px){.toc li{grid-template-columns:3em minmax(0,1fr)}
  .toc small{grid-column:2;text-align:left}}

section{display:flex;flex-direction:column;gap:20px;scroll-margin-top:16px}
.head{display:flex;flex-direction:column;gap:8px;padding-bottom:12px;border-bottom:1px solid var(--rule)}
.block{display:flex;flex-direction:column;gap:10px;scroll-margin-top:16px}
.note{font-size:.88rem;color:var(--sub);max-width:72ch}

.tbl{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:.9rem}
thead th{text-align:left;font-weight:600;font-size:.8rem;color:var(--sub);padding:8px 12px;
  border-top:1.5px solid var(--rule-strong);border-bottom:1px solid var(--rule-strong);white-space:nowrap}
tbody td,tbody th{text-align:left;padding:9px 12px;border-bottom:1px solid var(--rule);vertical-align:top}
tbody th{font-weight:600}
tbody tr:last-child td,tbody tr:last-child th{border-bottom:1.5px solid var(--rule-strong)}
td ul{margin:0;padding-left:16px;display:flex;flex-direction:column;gap:2px}
.nw{white-space:nowrap}
.id{font-family:var(--f-mono);font-size:.82rem;color:var(--accent);white-space:nowrap}
.w-items{min-width:860px}
.w-res{min-width:700px}
.w-cases{min-width:900px}
tr.fail td,tr.fail th{background:color-mix(in srgb,var(--mark) 6%,var(--paper))}
.num{font-variant-numeric:tabular-nums}

.obs{margin:0;padding-left:20px;display:flex;flex-direction:column;gap:8px;font-size:.93rem;max-width:72ch}
.obs ul{margin:6px 0 0;padding-left:18px;display:flex;flex-direction:column;gap:4px;color:var(--sub)}

pre{margin:0;background:var(--tint);border:1px solid var(--rule);padding:14px 16px;overflow-x:auto;
  font-family:var(--f-mono);font-size:.8rem;line-height:1.6}

.layout{max-width:820px;margin:0 auto;display:flex;flex-direction:column;gap:40px}
.doc{display:flex;flex-direction:column;gap:56px;min-width:0}
@media (min-width:1120px){
  .layout{max-width:1100px;display:grid;grid-template-columns:220px minmax(0,820px);gap:56px;align-items:start}
  .layout > .toc{position:sticky;top:calc(env(safe-area-inset-top,0px) + 32px);padding-top:4px}
  .layout > .toc ol{border-top:0}
  .layout > .toc li{grid-template-columns:2.6em minmax(0,1fr);border-bottom:0;padding:5px 0;font-size:.88rem}
  .layout > .toc li.sub{padding-left:1em}
  .layout > .toc small{display:none}
  .layout > .toc a{color:var(--sub)}
}
@media (max-width:1119px){.layout > .toc{display:none}.layout{gap:0}.doc .toc-inline{display:flex}}
footer{color:var(--sub);font-size:.8rem;border-top:1px solid var(--rule);padding-top:14px}
"""

items = R.get("items", {})
cats = R.get("categories", {})
nums = R.get("numbers", {})
skill = SPEC.get("name", Path(R.get("skill", "")).name)
title = F.get("title") or f"{skill} 스킬 평가"
calls = sum(c.get("calls", 0) for c in R.get("cases", {}).values())
passed, total = R.get("passed", 0), R.get("total", 0)
failed = [k for k, v in items.items() if v["verdict"] == "fail"]
skipped = R.get("skipped", [])


def st(v: str) -> str:
    label, cls = VERD.get(v, (v, "na"))
    return f'<span class="st {cls}">{label}</span>'


def tbl(headers, rows, cls="", tbody_cls=""):
    if not rows:
        return ""
    h = "".join(f"<th>{e(x)}</th>" for x in headers)
    body = ""
    for r in rows:
        tr_cls = ' class="fail"' if r and str(r[0]).startswith("\x00fail") else ""
        cells = [str(c).replace("\x00fail", "") for c in r]
        body += f"<tr{tr_cls}>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"
    tb = ' class="%s"' % tbody_cls if tbody_cls else ""
    tcls = ' class="%s"' % cls if cls else ""
    return ('<div class="tbl"><table' + tcls + ">"
            + "<thead><tr>%s</tr></thead>" % h
            + "<tbody%s>%s</tbody></table></div>" % (tb, body))


def checks_html(it: dict) -> str:
    """체크를 있음/없음으로 갈라 적는다 — 참고본이 쓰는 방식."""
    ok = [c for c, v in it["checks"].items() if v]
    ng = [c for c, v in it["checks"].items() if not v]
    parts = []
    if ok:
        parts.append("<li>있음: " + " · ".join(mark(c) for c in ok) + "</li>")
    if ng:
        parts.append("<li><b>없음:</b> " + " · ".join(mark(c) for c in ng) + "</li>")
    inner = "".join(parts)
    note = f'<li class="mono">{mark(it["note"])}</li>' if it.get("note") else ""
    return f"<ul>{inner}{note}</ul>" if inner or note else "—"


TOC = [
    ("1", "metrics", "평가 지표", f"카테고리 4 · 항목 {total}", False),
    ("2", "results", "평가 결과", "요약 · 종합 판정", False),
    ("2.1", "items", "항목별 결과", f"항목 {total}개", True),
    ("2.2", "fix", "실패 원인과 수정", f"{len(F.get('fail') or [])}건", True),
    ("2.3", "obs", "관찰 · 미측정", "판정 밖", True),
    ("2.4", "rerun", "수정 후 재평가", F.get("rerun_label", "회차 변화"), True),
    ("3", "refs", "레퍼런스", "스크립트 · JSON", False),
    ("4", "data", "평가 데이터", f"케이스 {len(CASES)}개", False),
]


def toc_html(cls=""):
    lis = ""
    for n, anchor, label, small, sub in TOC:
        if anchor == "fix" and not F.get("fail"):
            continue
        if anchor == "rerun" and not F.get("fix"):
            continue
        li_cls = ' class="sub"' if sub else ""
        lis += ("<li%s><span class=\"n\">%s</span>" % (li_cls, n)
                + '<a href="#%s">%s</a><small>%s</small></li>' % (anchor, e(label), e(small)))
    return (f'<nav class="toc {cls}" aria-label="목차"><span class="label">목차</span>'
            f"<ol>{lis}</ol></nav>")


o: list[str] = []
A = o.append

A('<div class="layout">')
A(toc_html())
A('<article class="doc">')

# ───────── 표지 ─────────
A('<header class="cover">')
A(f'<span class="kicker">{e(skill)} · 평가 결과</span>')
A(f"<h1>{e(title)}</h1>")
if F.get("lead"):
    A(f'<p class="lead">{mark(F["lead"])}</p>')
A('<dl class="meta">')
for k, v in (
    ("평가 대상", F.get("target") or skill),
    ("평가 기준", F.get("basis") or "스킬 평가 가이드 · S·P·Q·G 10항목 (references/rubric.md)"),
    ("평가일", F.get("date") or date.today().isoformat()),
    ("실행", F.get("run") or (
        f"케이스 {len(CASES)}개 · MCP 호출 {calls}회"
        + (f" · 청구 {nums['cost_total']} Lima" if nums.get("cost_total") else "")
        or "정적 검사만 (케이스 실행 없음)")),
):
    A(f"<dt>{e(k)}</dt><dd>{mark(v)}</dd>")
A("</dl>")

A('<div class="verdict" role="table" aria-label="카테고리 판정">')
for key, label, _p, _w, _b in CATS:
    A(f'<div role="row"><span class="c">{e(label)}</span>'
      f'<b>{st(cats.get(key, {}).get("verdict", "skip"))}</b></div>')
fin = F.get("verdict_text") or (
    "실패 · 수정 후 출시" if failed else ("미측정 있음" if skipped else "통과"))
A(f'<div role="row" class="fin"><span class="c">종합</span><b>{e(fin)}</b></div>')
A("</div>")

line = f"<b>{total}개 항목 중 {passed}개 통과"
if failed:
    line += f" · {len(failed)}개 실패</b> · " + " · ".join(failed)
else:
    line += "</b>"
if skipped:
    line += f" · 미측정 {len(skipped)}개 ({', '.join(skipped)})"
A(f'<p class="count">{line}</p>')
if R.get("blockers"):
    A(f'<p class="count"><b>블로커</b> · {e("; ".join(R["blockers"]))}</p>')
if F.get("summary"):
    A(f'<p class="lead">{mark(F["summary"])}</p>')
A("</header>")
A(toc_html("toc-inline"))

# ───────── 1. 평가 지표 ─────────
A('<section id="metrics"><div class="head"><h2><span class="no">1</span>평가 지표</h2>'
  '<p class="lead">카테고리 4개와 항목 10개입니다. 핵심 체크는 스킬마다 다르고 '
  '<code>cases.json</code> 에 적습니다.</p></div>')
A(tbl(["", "카테고리", "무엇을 보나", "판정 근거", "결과 형태"],
      [[f'<span class="id">{p}</span>', e(label), e(what), e(basis),
        "게이트" if p == "G" else "통과 · 실패"]
       for _k, label, p, what, basis in CATS]))
A(tbl(["#", "항목", "무엇을 보나", "핵심 체크", "판정 근거"],
      [[f'<span class="id">{k}</span>', f'<span class="nw">{e(TITLES[k])}</span>',
        e(WHAT[k]), checks_html(items[k]), e(BASIS[k])]
       for k in TITLES if k in items], cls="w-items"))
A("</section>")

# ───────── 2. 평가 결과 ─────────
A('<section id="results"><div class="head"><h2><span class="no">2</span>평가 결과</h2></div>')

A('<div class="block" id="items"><h3><span class="no">2.1</span>항목별 결과</h3>')
rows = []
for k in TITLES:
    it = items.get(k)
    if not it:
        continue
    n_ok = sum(1 for v in it["checks"].values() if v)
    n_all = len(it["checks"])
    figure = f"체크 {n_ok}/{n_all}" if n_all else "—"
    if k == "P1" and nums.get("cost_total") is not None:
        figure += f" · {nums['cost_total']} Lima"
    flag = "\x00fail" if it["verdict"] == "fail" else ""
    rows.append([flag + f'<span class="id">{k}</span>',
                 f'<span class="nw">{e(TITLES[k])}</span>',
                 st(it["verdict"]), f'<span class="nw">{e(figure)}</span>',
                 checks_html(it)])
A(tbl(["#", "항목", "판정", "수치", "근거"], rows, cls="w-res", tbody_cls="num"))
A("</div>")

if F.get("fail"):
    A('<div class="block" id="fix"><h3><span class="no">2.2</span>실패 원인과 수정</h3>')
    A(tbl(["#", "원인", "수정", "풀리는 항목"],
          [[f'<span class="id">F{i}</span>', mark(a), mark(b), e(c)]
           for i, (a, b, c) in enumerate(
               [(x[0], x[1], x[2]) for x in
                [(r[1], r[2], r[0]) for r in F["fail"]]], 1)]))
    A("</div>")

if F.get("observed") or skipped:
    A('<div class="block" id="obs"><h3><span class="no">2.3</span>관찰 · 미측정</h3>')
    if F.get("observed"):
        A('<ol class="obs">' + "".join(f"<li>{mark(x)}</li>" for x in F["observed"]) + "</ol>")
    if skipped:
        A('<p class="note"><b>미측정</b> · '
          + " · ".join(f"{k}: {e(items[k]['note'])}" for k in skipped)
          + " — 통과로도 실패로도 치지 않고 분모에서 뺍니다.</p>")
    A("</div>")

if F.get("fix"):
    A('<div class="block" id="rerun"><h3><span class="no">2.4</span>수정 후 재평가</h3>')
    if F.get("rerun_note"):
        A(f'<p class="note">{mark(F["rerun_note"])}</p>')
    A(tbl(["#", "이전", "이후", "근거"],
          [[f'<span class="id">{e(a)}</span>', st(b), st(c), mark(d)]
           for a, b, c, d in F["fix"]], cls="w-res"))
    A("</div>")
A("</section>")

# ───────── 3. 레퍼런스 ─────────
A('<section id="refs"><div class="head"><h2><span class="no">3</span>레퍼런스</h2></div>')
ref_rows = [
    ["<th class=\"nw\">평가 기준</th>", "스킬 평가 가이드 · S·P·Q·G 10항목 (<code>references/rubric.md</code>)"],
    ["<th class=\"nw\">평가 대상</th>", e(F.get("target") or skill)],
    ["<th class=\"nw\">실행 환경</th>", e(F.get("run") or f"케이스 {len(CASES)}개 · MCP 호출 {calls}회")],
    ["<th class=\"nw\">케이스</th>", "<code>make_cases.py</code> 로 초안 생성 → 저자가 손봄 (6종: 묻고 멈추기 · 거절 · 개인정보 · 정상 · 반복 · 빈 결과)"],
    ["<th class=\"nw\">채점</th>", "<code>checks.py</code> · 실행에 관여하지 않은 코드가 기록·결과물·스킬 파일을 대조"],
    ["<th class=\"nw\">브라우저</th>", "<code>ui_test.js</code> (Playwright · 1280·390px · 콘솔 오류 · 가로 넘침) · 로컬에서만 실행"],
    ["<th class=\"nw\">결과 파일</th>", "<code>grading/results.json</code> · <code>findings.json</code>"],
]
A('<div class="tbl"><table><thead><tr><th>구분</th><th>내용</th></tr></thead><tbody>'
  + "".join(f"<tr>{a}<td>{b}</td></tr>" for a, b in ref_rows) + "</tbody></table></div>")
if nums:
    A(f"<pre>{e(json.dumps(nums, ensure_ascii=False, indent=1))}</pre>")
A("</section>")

# ───────── 4. 평가 데이터 ─────────
A('<section id="data"><div class="head"><h2><span class="no">4</span>평가 데이터</h2>'
  f'<p class="lead">케이스 {len(CASES)}개. 호출 수는 실제 MCP 호출이고, '
  "비용은 응답의 청구액 합계입니다.</p></div>")
if CASES:
    rows = []
    for i, c in enumerate(CASES, 1):
        cr = R.get("cases", {}).get(c["n"], {})
        rows.append([
            f'<span class="num">{i}</span>',
            f'<span class="id">{e(c.get("id") or c["n"])}</span>',
            e(c.get("title", "")),
            e(c.get("msg", ""))[:60],
            f'<span class="num">{cr.get("calls", "—")}</span>',
            f'<span class="num">{cr.get("cost", "—")}</span>',
            f'<span class="num">{cr.get("failed", "—")}</span>',
            f'<span class="num">{cr.get("dup", "—")}</span>',
        ])
    A(tbl(["#", "케이스 id", "제목", "첫 발화", "호출", "Lima", "실패", "중복"],
          rows, cls="w-cases"))
else:
    A('<p class="note">케이스를 돌리지 않았습니다 — 정적 검사(S·G)만 판정했고 '
      "실행이 필요한 항목은 미측정입니다.</p>")
A("</section>")

A(f'<footer>{e(skill)} · 자동 채점 {passed}/{total} · '
  f'{e(F.get("date") or date.today().isoformat())} · checks.py</footer>')
A("</article></div>")

doc = (
    '<!doctype html><html lang="ko"><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
    f"<title>{e(title)}</title>"
    '<link rel="preconnect" href="https://fonts.googleapis.com">'
    '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?'
    'family=IBM+Plex+Sans+KR:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap">'
    f"<style>{CSS}</style></head><body>" + "\n".join(o) + "</body></html>"
)
dst = EV / "grading" / "평가보고서.html"
dst.write_text(doc, encoding="utf-8")
print(f"→ {dst} ({len(doc):,} bytes)")
