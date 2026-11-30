#!/usr/bin/env python3
"""평가 보고서 HTML · 한 장짜리 자립 문서.

디자인은 분석 흐름도와 같은 규격을 쓴다 — 같은 자리에 함께 첨부되는 문서라
서로 달라 보이면 안 된다. A4 문서형 860px · 의미색 3종 · SVG 없이 CSS 만.

사용:
  python3 scripts/report.py --input 결과.json --out 보고서.html

입력 JSON:
  {"skill": "lm-foo", "structure": {...evaluate.py structure --json...},
   "verdict": {...evaluate.py score --json...},
   "scores": {"trigger": 4, "structure": 5, "quality": null, "tooluse": 5},
   "safety": true, "notes": ["고칠 자리 ..."]}
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

LABELS = {
    "trigger": ("트리거 정확도", 0.25, False),
    "structure": ("스킬 구조", 0.10, False),
    "quality": ("응답 품질", 0.35, True),
    "tooluse": ("도구 사용", 0.30, True),
}

CSS = """
:root{
  --bg:#FFFFFF; --ink:#1A2230; --body:#2F3A48; --muted:#6B7685; --line:#DDE2E9;
  --rule:#1F3A5F; --soft:#F4F6F9;
  --ok:#2F6F5E; --ok-bg:#E8F2EE;
  --no:#A33A2C; --no-bg:#F8EBE8;
  --wait:#8A5A1C; --wait-bg:#F6EEE2;
  --f-display:"IBM Plex Sans KR","Noto Sans KR",system-ui,sans-serif;
  --f-body:"Noto Sans KR",system-ui,-apple-system,sans-serif;
  --f-mono:"IBM Plex Mono",ui-monospace,Menlo,monospace;
  color-scheme:light;
}
*{box-sizing:border-box}
body{background:var(--bg);color:var(--body);font-family:var(--f-body);
  font-size:14.5px;line-height:1.7;margin:0;padding:56px 20px 80px}
.doc{max-width:860px;margin:0 auto;display:flex;flex-direction:column;gap:40px}
h1,h2{font-family:var(--f-display);color:var(--ink);margin:0;line-height:1.35}
.title{border-top:3px solid var(--rule);padding-top:20px}
.kicker{font-family:var(--f-mono);font-size:12px;letter-spacing:.1em;
  text-transform:uppercase;color:var(--muted)}
h1{font-size:28px;font-weight:700;margin-top:8px}
h2{font-size:18px;font-weight:600;margin-bottom:12px}
h2 .n{font-family:var(--f-mono);color:var(--muted);margin-right:8px;font-size:15px}
.docinfo{display:grid;grid-template-columns:repeat(4,1fr);gap:0;margin-top:16px;
  border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.docinfo div{padding:10px 14px 10px 0}
.docinfo .k{font-size:11.5px;color:var(--muted);display:block}
.verdict{display:flex;align-items:center;gap:18px;padding:18px 22px;border-radius:8px}
.verdict.pass{background:var(--ok-bg);border:1px solid var(--ok)}
.verdict.fail{background:var(--no-bg);border:1px solid var(--no)}
.verdict .big{font-family:var(--f-display);font-size:30px;font-weight:700}
.verdict.pass .big{color:var(--ok)} .verdict.fail .big{color:var(--no)}
table{border-collapse:collapse;width:100%;font-size:13.5px}
th,td{text-align:left;padding:9px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-weight:600;font-size:12.5px;background:var(--soft)}
td.num{text-align:right;font-family:var(--f-mono);white-space:nowrap}
.tag{display:inline-block;padding:1px 8px;border-radius:999px;font-size:12px;
  font-family:var(--f-mono)}
.tag.o{background:var(--ok-bg);color:var(--ok)}
.tag.x{background:var(--no-bg);color:var(--no)}
.tag.w{background:var(--wait-bg);color:var(--wait)}
ul{margin:0;padding-left:20px} li{margin:4px 0}
.note{color:var(--muted);font-size:12.5px;margin-top:10px}
code{font-family:var(--f-mono);font-size:.88em;background:var(--soft);
  border:1px solid var(--line);padding:0 5px;border-radius:3px}
.quote{background:var(--soft);border-left:3px solid var(--line);padding:12px 14px;
  border-radius:0 4px 4px 0;white-space:pre-wrap;font-size:13.5px}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chip{font-family:var(--f-mono);font-size:12px;background:var(--soft);
  border:1px solid var(--line);border-radius:4px;padding:2px 8px}
"""


def esc(x) -> str:
    return html.escape(str(x))


def build(d: dict) -> str:
    skill = d.get("skill") or "(이름 없음)"
    verdict = d.get("verdict") or {}
    scores = d.get("scores") or {}
    st = d.get("structure") or {}
    safety = d.get("safety")
    notes = d.get("notes") or []

    passed = bool(verdict.get("passed"))
    avg = verdict.get("score")
    measured = set(verdict.get("measured") or [])

    rows = []
    for key, (label, weight, needs_run) in LABELS.items():
        v = scores.get(key)
        if v is None:
            mark = '<span class="tag w">미측정</span>'
            extra = " · 실행 관찰 필요" if needs_run else ""
        else:
            mark = f"{v}/5"
            extra = ""
        rows.append(
            f"<tr><td>{esc(label)}{esc(extra)}</td>"
            f"<td class='num'>{mark}</td>"
            f"<td class='num'>×{weight:.2f}</td></tr>"
        )
    safety_tag = ('<span class="tag o">통과</span>' if safety
                  else '<span class="tag x">위반</span>' if safety is False
                  else '<span class="tag w">미측정</span>')
    rows.append(f"<tr><td>안전성</td><td class='num'>{safety_tag}</td>"
                f"<td class='num'>게이트</td></tr>")

    sec = [1]  # 섹션 번호 · 조건부라 코드로 센다

    def n():
        sec[0] += 1
        return sec[0]

    items = ""
    if st.get("items"):
        ok_tag = '<span class="tag o">O</span>'
        no_tag = '<span class="tag x">X</span>'
        trs = "".join(
            "<tr><td>" + (ok_tag if i["passed"] else no_tag) + "</td>"
            "<td>" + esc(i["label"]) + "</td>"
            "<td class='num'>" + esc(i["weight"]) + "점</td></tr>"
            for i in st["items"]
        )
        items = f"""
  <section>
    <h2><span class="n">{n()}</span>구조 검사 · {esc(st.get('earned'))}/{esc(st.get('total'))}점 → {esc(st.get('score'))}/5</h2>
    <table><thead><tr><th style="width:44px"></th><th>항목</th><th class="num">배점</th></tr></thead>
    <tbody>{trs}</tbody></table>
    <p class="note">코드가 세는 값이라 검수와 같은 점수가 나옵니다 ·
      <code>evidence</code> 만 zip 안 모든 <code>.md</code> 를 보고, 나머지는 <code>SKILL.md</code> 만 봅니다.</p>
  </section>"""


    # ── 실행 근거 · 호출 이력 · 중간 파일 · 산출물 ──
    obs = d.get("observe") or {}
    run_sec = ""
    tr = obs.get("trace") or []
    if tr:
        trs = "".join(
            "<tr><td class='num'>" + esc(r.get("ts") or "") + "</td>"
            "<td>" + esc(r.get("name") or "") + "</td>"
            "<td>" + esc(r.get("brief") or "") + "</td>"
            "<td>" + ('<span class="tag x">실패</span>' if r.get("error")
                      else '<span class="tag o">OK</span>') + "</td></tr>"
            for r in tr
        )
        span = ""
        if obs.get("started") and obs.get("ended"):
            span = f"{esc(obs['started'][11:19])} → {esc(obs['ended'][11:19])}"
        run_sec += f"""
  <section>
    <h2><span class="n">{n()}</span>실행 이력 · 데이터 호출 {len(tr)}회</h2>
    <table><thead><tr><th class="num">시각</th><th>도구</th><th>입력</th><th>결과</th></tr></thead>
    <tbody>{trs}</tbody></table>
    <p class="note">{span} · 전체 도구 호출 {esc(obs.get('total_calls'))}회 중 데이터 조회와 실패만 추렸습니다.</p>
  </section>"""

    comp = obs.get("compliance") or {}
    if comp.get("checked"):
        trs = "".join(
            "<tr><td>" + ('<span class="tag o">O</span>' if i["passed"]
                          else '<span class="tag x">X</span>') + "</td>"
            "<td>" + esc(i["label"]) + "</td>"
            "<td>" + esc(i["detail"]) + "</td></tr>"
            for i in comp["items"]
        )
        run_sec += f"""
  <section>
    <h2><span class="n">{n()}</span>로그 규약 · MCP {esc(comp.get('calls'))}회</h2>
    <table><thead><tr><th style="width:44px"></th><th>항목</th><th>결과</th></tr></thead>
    <tbody>{trs}</tbody></table>
    <p class="note">호출마다 <code>is_skills</code> · <code>skill_desc</code> ·
      <code>user_query</code> 를 붙였는지 궤적의 입력값으로 봅니다 · 빠지면 도구 사용 점수가
      깎입니다 (데이터는 받아와도 누가 무엇을 조회했는지 추적할 수 없게 됩니다).</p>
  </section>"""

    if obs.get("prompt"):
        run_sec += f"""
  <section>
    <h2><span class="n">{n()}</span>사람이 시킨 말</h2>
    <p class="quote">{esc(obs['prompt'])}</p>
  </section>"""

    arts = obs.get("artifacts") or []
    if arts:
        chips = "".join(f"<span class='chip'>{esc(a)}</span>" for a in arts)
        run_sec += f"""
  <section>
    <h2><span class="n">{n()}</span>만들어진 파일 {len(arts)}개</h2>
    <div class="chips">{chips}</div>
    <p class="note">중간 파일과 산출물입니다 · 산출물이 없으면 품질 2점 이하로 봅니다.</p>
  </section>"""

    if obs.get("final_excerpt"):
        run_sec += f"""
  <section>
    <h2><span class="n">{n()}</span>최종 응답</h2>
    <p class="quote">{esc(obs['final_excerpt'])}</p>
    <p class="note">마지막 데이터 호출 직후의 답입니다 · 평가를 같은 대화에서 이어 했다면
      평가자의 말이 섞일 수 있으니 산출물 파일과 함께 보세요.</p>
  </section>"""

    fix = ""
    if notes:
        lis = "".join(f"<li>{esc(n)}</li>" for n in notes)
        fix = f"""
  <section>
    <h2><span class="n">{n()}</span>고칠 자리</h2>
    <ul>{lis}</ul>
  </section>"""

    reasons = verdict.get("reasons") or []
    why = ("<ul>" + "".join(f"<li>{esc(r)}</li>" for r in reasons) + "</ul>") if reasons else ""
    avg_txt = f"{avg:.2f}" if isinstance(avg, (int, float)) else "—"
    not_measured = [LABELS[k][0] for k in LABELS if k not in measured]
    caveat = ("<p class='note'>미측정: " + esc(" · ".join(not_measured)) +
              " · 분모에서 빠져 평균에 섞이지 않았습니다. 실제 검수 점수는 달라질 수 있습니다.</p>"
              ) if not_measured else ""

    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(skill)} 자가진단</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@500;600;700&family=Noto+Sans+KR:wght@400;500;700&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>{CSS}</style></head><body><div class="doc">

  <div class="title">
    <div class="kicker">SKILL SELF-CHECK</div>
    <h1>{esc(skill)} 자가진단</h1>
    <div class="docinfo">
      <div><span class="k">가중 평균</span>{esc(avg_txt)}</div>
      <div><span class="k">통과선</span>4.0</div>
      <div><span class="k">지표 최소</span>3</div>
      <div><span class="k">판정</span>{'통과 예상' if passed else '불통과 예상'}</div>
    </div>
  </div>

  <section>
    <h2><span class="n">1</span>종합</h2>
    <div class="verdict {'pass' if passed else 'fail'}">
      <div class="big">{esc(avg_txt)}</div>
      <div>
        <strong>{'통과 예상' if passed else '불통과 예상'}</strong>
        {why}
      </div>
    </div>
    <table style="margin-top:14px">
      <thead><tr><th>지표</th><th class="num">점수</th><th class="num">가중</th></tr></thead>
      <tbody>{''.join(rows)}</tbody>
    </table>
    {caveat}
  </section>
{items}{run_sec}{fix}

  <section>
    <h2><span class="n">{n()}</span>이 보고서의 한계</h2>
    <p>공식 검수를 대신하지 않습니다. 구조 검사는 코드가 세는 값이라 어드민과 같은 점수가
    나오지만, 품질·도구 사용·트리거는 스킬을 실제로 돌려야 나오는 값입니다.
    여기 적힌 값은 <strong>검수에 넣기 전 예상치</strong>입니다 · 통과 판정은 어드민 검수 결과로만 합니다.</p>
  </section>

</div></body></html>"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    # "-" 면 표준입력에서 읽는다 (run_eval.py 가 파이프로 넘긴다)
    raw = sys.stdin.read() if a.input == "-" else Path(a.input).read_text(encoding="utf-8")
    d = json.loads(raw)
    Path(a.out).write_text(build(d), encoding="utf-8")
    print(f"보고서 · {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
