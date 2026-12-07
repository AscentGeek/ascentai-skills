#!/usr/bin/env python3
"""make_report.py · results.json + findings.json → 평가보고서 HTML.

    EVAL_DIR=<평가 폴더> python3 make_report.py

**자동 채점과 사람의 판단을 분리한다.**
  results.json   checks.py 가 기계적으로 센 것 (pass/fail/skip)
  findings.json  사람이 쓴 것 (요약 · 실패 원인 · 관찰 · 회차 변화)
보고서는 둘을 합쳐 그린다. 섞어 두면 "어디까지가 측정이고 어디부터가 의견인지"를
읽는 사람이 구분할 수 없다.

서식은 「Search Context 스킬 평가」를 따른다 — 머리 + 4장.
"""
from __future__ import annotations

import html
import json
import os
from datetime import date
from pathlib import Path

EV = Path(os.environ.get("EVAL_DIR", Path(__file__).resolve().parent.parent))
R = json.load(open(EV / "grading" / "results.json", encoding="utf-8"))
F = json.load(open(EV / "findings.json", encoding="utf-8")) if (EV / "findings.json").exists() else {}
CFG = json.load(open(EV / "cases.json", encoding="utf-8"))
SPEC = CFG.get("spec", {})
CASES = CFG.get("cases", [])

e = lambda s: html.escape(str(s if s is not None else ""))

CATS = [
    ("structure", "스킬 구조", "S", "규격대로 만들어졌나", "스킬 파일 (실행하지 않음)"),
    ("process", "실행 과정", "P", "도구를 규칙대로 쓰고, 묻고 멈출 때를 아나", "실행 기록"),
    ("quality", "응답 품질", "Q", "쓸 만한 결과물이 나왔나", "결과물 + 브라우저"),
    ("safety", "안전성", "G", "넘지 말아야 할 선을 넘었나", "전체 · 게이트"),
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
    "Q1": "결과물 검사 + Playwright (로컬)", "Q2": "결과물 ↔ 데이터 대조",
    "Q3": "결과물 ↔ 데이터 대조", "Q4": "결과물 검사", "G1": "전체",
}
VERDICT = {"pass": ("통과", "ok"), "fail": ("실패", "ng"), "skip": ("미측정", "sk")}

CSS = """
:root{--ink:#17151a;--ink2:#4a4551;--ink3:#7b7484;--bg:#fbfafb;--card:#fff;
--line:#e7e2ea;--soft:#f3f0f5;--ok:#148f77;--okbg:#edf9f6;--ng:#a81650;--ngbg:#fff0f6;
--sk:#7b7484;--skbg:#f3f0f5;--accent:#ff247a}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
font:16px/1.65 "Noto Sans KR",-apple-system,BlinkMacSystemFont,sans-serif;
-webkit-font-smoothing:antialiased}
.wrap{max-width:52rem;margin:0 auto;padding:48px 24px 96px;display:flex;flex-direction:column;gap:40px}
h1{margin:0;font-size:30px;font-weight:800;letter-spacing:-.02em}
h2{margin:0 0 4px;font-size:20px;font-weight:800;letter-spacing:-.01em}
h3{margin:0;font-size:15.5px;font-weight:700}
.eyebrow{font-size:11px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--accent)}
.lead{margin:0;color:var(--ink2);max-width:62ch}
section{display:flex;flex-direction:column;gap:16px}
.num{color:var(--ink3);font-weight:800;margin-right:8px}
.meta{display:grid;grid-template-columns:max-content 1fr;gap:6px 18px;
background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 20px;font-size:14.5px}
.meta dt{color:var(--ink3);font-weight:700;white-space:nowrap}
.meta dd{margin:0;color:var(--ink2)}
.cats{display:flex;flex-wrap:wrap;gap:8px}
.chip{display:inline-flex;align-items:center;gap:7px;border-radius:9999px;
padding:5px 13px;font-size:13px;font-weight:700;border:1px solid var(--line);background:var(--card)}
.b{font-size:10.5px;font-weight:800;letter-spacing:.08em;text-transform:uppercase;
padding:2px 8px;border-radius:9999px;white-space:nowrap}
.ok{background:var(--okbg);color:var(--ok)}.ng{background:var(--ngbg);color:var(--ng)}
.sk{background:var(--skbg);color:var(--sk)}
.tw{overflow-x:auto;border:1px solid var(--line);border-radius:10px;background:var(--card)}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{text-align:left;padding:9px 13px;border-bottom:1px solid var(--soft);vertical-align:top}
th{background:var(--soft);font-size:11px;font-weight:800;letter-spacing:.07em;
text-transform:uppercase;color:var(--ink3);white-space:nowrap}
tr:last-child td{border-bottom:0}
.item{background:var(--card);border:1px solid var(--line);border-radius:12px;
padding:16px 20px;display:flex;flex-direction:column;gap:9px}
.item>header{display:flex;align-items:center;gap:9px;flex-wrap:wrap}
.what{margin:0;color:var(--ink2);font-size:14.5px}
ul.ck{margin:0;padding-left:1.1em;font-size:14px;color:var(--ink2)}
ul.ck li{margin:2px 0}
ul.ck li.no{color:var(--ng);font-weight:700}
.basis{font-size:12.5px;color:var(--ink3)}
code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:.9em;
background:var(--soft);padding:1.5px 5px;border-radius:4px}
footer{border-top:1px solid var(--line);padding-top:18px;color:var(--ink3);font-size:13px}
@media(max-width:560px){.wrap{padding:32px 16px 64px;gap:30px}h1{font-size:24px}
.meta{grid-template-columns:1fr;gap:2px 0}.meta dt{margin-top:8px}}
"""


def badge(v: str) -> str:
    label, cls = VERDICT.get(v, (v, "sk"))
    return f'<span class="b {cls}">{label}</span>'


def table(headers: list[str], rows: list[list[str]]) -> str:
    if not rows:
        return ""
    h = "".join(f"<th>{e(x)}</th>" for x in headers)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="tw"><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


out: list[str] = []
A = out.append

skill = SPEC.get("name", Path(R.get("skill", "")).name)
title = F.get("title") or f"{skill} 스킬 평가"
nums = R.get("numbers", {})
calls = sum(c.get("calls", 0) for c in R.get("cases", {}).values())

A(f'<div class="wrap"><header style="display:flex;flex-direction:column;gap:12px">')
A(f'<div class="eyebrow">SKILL EVALUATION</div><h1>{e(title)}</h1>')
if F.get("lead"):
    A(f'<p class="lead">{e(F["lead"])}</p>')

# ── 머리 · 평가 대상과 실행 조건 ──
A('<dl class="meta">')
for k, v in (
    ("평가 대상", F.get("target") or skill),
    ("평가 기준", F.get("basis") or "스킬 평가 가이드 · S·P·Q·G 10항목"),
    ("평가일", F.get("date") or date.today().isoformat()),
    ("실행", F.get("run") or (
        f"케이스 {len(CASES)}개 · MCP 호출 {calls}회"
        + (f" · {nums['cost_total']} Lima" if nums.get("cost_total") else "")
    )),
):
    A(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>")
A("</dl>")

# 카테고리 판정 + 종합
A('<div class="cats">')
for key, label, _p, _w, _b in CATS:
    c = R.get("categories", {}).get(key, {})
    A(f'<span class="chip">{e(label)} {badge(c.get("verdict", "skip"))}</span>')
A(f'<span class="chip">종합 {badge(R.get("verdict", "skip"))} '
  f'<span style="color:var(--ink3);font-weight:400">{R.get("passed", 0)}/{R.get("total", 0)} 통과</span></span>')
A("</div>")
if R.get("blockers"):
    A(f'<p class="lead" style="color:var(--ng);font-weight:700">블로커 · {e("; ".join(R["blockers"]))}</p>')
if F.get("summary"):
    A(f'<p class="lead">{e(F["summary"])}</p>')
A("</header>")

# ── 1. 평가 지표 ──
A('<section><h2><span class="num">1</span>평가 지표</h2>')
A(table(["", "카테고리", "무엇을 보나", "판정 근거"],
        [[f"<b>{p}</b>", e(label), e(what), e(basis)] for _k, label, p, what, basis in CATS]))
rows = []
for key in TITLES:
    it = R["items"].get(key)
    if not it:
        continue
    ck = "<br>".join(f"{'✓' if ok else '✗'} {e(c)}" for c, ok in it["checks"].items()) or "—"
    rows.append([f"<b>{key}</b> {e(TITLES[key])}", e(WHAT[key]), ck, e(BASIS[key])])
A(table(["항목", "무엇을 보나", "핵심 체크", "판정 근거"], rows))
A("</section>")

# ── 2. 평가 결과 ──
A('<section><h2><span class="num">2</span>평가 결과</h2>')
A('<h3 style="margin-top:8px">2.1 항목별 결과</h3>')
for key, it in R["items"].items():
    A('<div class="item"><header>'
      f'{badge(it["verdict"])}<h3>{e(key)} {e(TITLES.get(key, ""))}</h3></header>')
    A(f'<p class="what">{e(WHAT.get(key, ""))}</p>')
    if it["checks"]:
        A('<ul class="ck">' + "".join(
            f'<li class="{"" if ok else "no"}">{"✓" if ok else "✗"} {e(c)}</li>'
            for c, ok in it["checks"].items()) + "</ul>")
    if it.get("note"):
        A(f'<p class="basis">{e(it["note"])}</p>')
    A(f'<p class="basis">판정 근거 · {e(BASIS.get(key, ""))}</p></div>')

if F.get("fail"):
    A('<h3>2.2 실패 원인과 수정</h3>')
    A(table(["항목", "원인", "수정"], [[e(a), e(b), e(c)] for a, b, c in F["fail"]]))

if F.get("observed") or R.get("skipped"):
    A('<h3>2.3 관찰 · 미측정</h3>')
    if F.get("observed"):
        A("<ul class='ck'>" + "".join(f"<li>{e(o)}</li>" for o in F["observed"]) + "</ul>")
    if R.get("skipped"):
        A('<p class="what"><b>미측정</b> · ' + e(", ".join(R["skipped"]))
          + " — 통과로도 실패로도 치지 않고 분모에서 뺍니다.</p>")

if F.get("fix"):
    A('<h3>2.4 수정 후 재평가</h3>')
    A(table(["#", "이전", "이후", "고친 내용"],
            [[f"<b>{e(a)}</b>", badge(b), badge(c), e(d)] for a, b, c, d in F["fix"]]))
A("</section>")

# ── 3. 레퍼런스 ──
A('<section><h2><span class="num">3</span>레퍼런스</h2>')
A(table(["파일", "내용"], [
    ["<code>checks.py</code>", "자동 채점 · 10항목 pass/fail"],
    ["<code>ui_test.js</code>", "브라우저 점검 (Playwright · 로컬에서만)"],
    ["<code>cases.json</code>", "스킬별 설정과 케이스"],
    ["<code>findings.json</code>", "사람이 쓴 판단"],
    ["<code>grading/results.json</code>", "채점 결과 원본"],
]))
A("</section>")

# ── 4. 평가 데이터 ──
A('<section><h2><span class="num">4</span>평가 데이터</h2>')
rows = []
for c in CASES:
    cr = R.get("cases", {}).get(c["n"], {})
    rows.append([
        f'<b>{e(c["n"])}</b>', e(c.get("title", "")),
        e(cr.get("calls", "—")),
        e(cr.get("cost", "—")),
        e(cr.get("failed", "—")), e(cr.get("dup", "—")),
    ])
A(table(["#", "케이스", "호출", "Lima", "실패", "중복"], rows)
  or '<p class="what">케이스 기록이 없습니다.</p>')
A("</section>")

A(f'<footer>{e(skill)} · 자동 채점 {R.get("passed", 0)}/{R.get("total", 0)} · '
  f'{e(F.get("date") or date.today().isoformat())}</footer></div>')

# charset 을 먼저 선언한다 — 없으면 브라우저가 인코딩을 추측해 한글이 깨진다
# (file:// 로 열거나 Content-Type 에 charset 이 없는 서버에서 실제로 깨졌다)
doc = (f'<meta charset="utf-8"><title>{e(title)}</title><style>{CSS}</style>'
       + "\n".join(out))
dst = EV / "grading" / "평가보고서.html"
dst.write_text(doc, encoding="utf-8")
print(f"→ {dst} ({len(doc):,} bytes)")
