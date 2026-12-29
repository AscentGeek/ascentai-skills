#!/usr/bin/env python3
"""growth.py · lm-brand-growth (브랜드 성장 전략) 의 고유 코드.

이 스킬은 여섯 질문에 답한다 — 시장 전체의 흐름인가 우리만의 변화인가(q1) · 어느 수요가 커지나(q2) ·
어느 수요가 줄어드나(q3) · 경쟁 브랜드는 누구이고 몫은 얼마인가(q4) · 경쟁사별 강점과 대응(q5) ·
방어·확장 과제와 실행 계획(q6).
새 계산은 없다 — 기존 스킬에 없는 질문에는 답하지 않는다. 형제 스킬 둘이 통째로 실려 있고(빌드가 borrowed/ 에 싣는다), 마케팅 전략 리포트가 만든
페이지에 변화 분석 리포트의 화면을 넣은 뒤 맨 위에 요약(질문마다 한 문장)을 얹는다.
형제의 숫자를 받아 다시 그리지 않는다 — 형제의 렌더러를 불러 그 리포트의 화면을 그대로 넣는다 (같은 숫자가 리포트마다 다르게 보이지 않게).
이 스킬이 직접 그리는 것은 요약뿐이다 (목적·상황별 수요의 표는 바탕 페이지의 절을 그대로 근거로 쓴다).

  digest   답 문장을 쓸 숫자를 글로 정리한다. 숫자는 전부 결과 파일에서 읽는다.
  inject   마케팅 전략 리포트가 만든 report/index.html 에 요약을 얹고, 「시장 흐름 비교」 절을 넣는다.
  check    조립한 페이지에 있어야 할 것이 다 있는지 본다.

회차 폴더(<RUN>)에서 읽는 파일

  work/analysis.json · work/strategy.json · report/index.html   마케팅 전략 리포트 (바탕 페이지)
  demand/facts.json                                             변화 분석 리포트의 계산 (ds_aggregate.py build)
  answers.json                                                  LLM 이 쓴 질문별 답 한 문장
"""
from __future__ import annotations

import argparse
import html
import importlib.util
import json
import re
import sys
from pathlib import Path

SKILL_VERSION = "__SKILL_VERSION__"
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2] / "_core" / "bundle")]     # zip 에서는 옆 파일, 리포에서는 _core
import pagekit as pk  # noqa: E402
from pagekit import esc, fmt, need, read  # noqa: E402

NS = "bg"
LANGS = ("kr", "jp", "us")
ORDER = ("q1", "q2", "q3", "q4", "q5", "q6")     # 요약의 순서 = 아래 근거의 순서 (시장 → 경쟁 → 계획)
# 탭 = 질문의 묶음. 절은 제자리에 두고 탭이 그 묶음의 절만 보여 준다 (바탕 페이지의 절에는 손대지 않는다).
# 여기 없는 절(바탕 스킬이 새로 넣은 절)은 자료 탭으로 간다.
TABS = (("sum", ("bg-ans",)), ("market", ("s2", "bg-flow")), ("comp", ("s3", "s4", "s5", "s6")),
        ("act", ("s7",)), ("ref", ("s1", "kwsec", "sq", "sa")))
TAB_OF = {sid: g for g, ids in TABS for sid in ids}
EVIDENCE = {"q1": "bg-flow", "q2": "s4", "q3": "s4", "q4": "s3", "q5": "s6", "q6": "s7"}
# 형제 스킬이 결과 파일에 쓰는 내부값(한국어) → 이 스킬의 라벨 키. 화면 글자는 라벨에서만 나온다.
BS_VERDICT = {"우위": "ahead", "경합": "even", "열위": "behind"}
UNIT = {"제품 라인": "line", "의도": "intent"}


# ───────── 자료 (digest 와 inject 가 같은 값을 쓴다) ─────────

def pc(x):
    """비율(0.153) → 퍼센트(15.3). 형제 스킬은 증감률을 비율로 적는다."""
    return None if x is None else round(x * 100, 1)


def load(run):
    run = Path(run)
    A = need(read(run / "work" / "analysis.json"),
             ("subject", "total12", "yoy", "vs3y", "brands", "top", "rank", "lead", "needs", "cep", "judge", "months"),
             "work/analysis.json (마케팅 전략 리포트 analyze.py)")
    S = need(read(run / "work" / "strategy.json"), ("plan",), "work/strategy.json (마케팅 전략 리포트의 해석·계획)")
    D = need(read(run / "demand" / "facts.json"), ("seed", "mode", "months", "sections"), "demand/facts.json (변화 분석 리포트 ds_aggregate.py build)")
    return A, S, D


def facts(run):
    A, S, D = load(run)
    own = A["subject"]
    if D["mode"] != "entity":
        sys.exit(f"❌ 변화 분석 리포트가 「{D['seed']}」 를 브랜드가 아니라 카테고리로 읽었습니다 (mode={D['mode']}) · "
                 "「시장 전체의 흐름인가 우리만의 변화인가」 는 브랜드 모드의 판정입니다. 브랜드 이름을 시드로 다시 돌리세요")
    ext = need(D["sections"].get("external") or {}, ("rows", "seedRow", "verdict", "baseline", "diff", "nGt"), "demand/facts.json 의 sections.external")
    inn = D["sections"].get("internal") or {}
    sr = need(ext["seedRow"], ("name", "avg", "gt", "yoy", "m"), "demand/facts.json 의 seedRow")

    def row(r):
        return {"name": r["name"], "avg": r["avg"], "gt": pc(r.get("gt")), "yoy": pc(r.get("yoy"))}

    def groups(g):
        out = [{"name": k, "v12": v["v12"], "yoy": v.get("yoy"), "lead": (v.get("lead") or [None])[0]} for k, v in g.items()]
        return sorted(out, key=lambda x: (x["yoy"] is None, -(x["yoy"] or 0)))


    return {
        "own": own, "seed": A.get("seed") or own,
        "market": {"v12": A["total12"], "yoy": A["yoy"], "vs3y": A["vs3y"], "rank": A["rank"], "lead": A["lead"]},
        "brands": [{"name": b, "v12": A["brands"][b]["v12"], "share": A["brands"][b]["share"], "sharePrev": A["brands"][b].get("share_prev"),
                    "share3y": A["brands"][b].get("share_3y"), "yoy": A["brands"][b].get("yoy")} for b in A["top"]],
        "needs": groups(A["needs"]), "situations": groups(A["cep"]),
        "judge": [{"id": j["id"], "seat": j["seat"], "verdict": BS_VERDICT.get(j["verdict"], ""), "own": j["own"], "other": j["other"], "otherV": j["other_v"]}
                  for j in A["judge"]],
        "plan": [{"kind": p.get("kind") or "", "title": re.sub(r"<[^>]+>", "", p.get("title") or "")} for p in S["plan"]],
        "flow": {"seed": D["seed"], "market": D.get("market") or "", "verdict": ext["verdict"], "base": pc(ext["baseline"]), "diff": pc(ext["diff"]),
                 "n": ext["nGt"], "own": row(sr), "rows": [row(r) for r in ext["rows"]]},
        "lines": {"unit": UNIT.get(inn.get("unit"), "line"),
                  "rows": [{**row(r), "share": pc(r.get("share"))} for r in inn.get("rows") or []]},
    }


def sg(x):
    return "–" if x is None else f"{x:+.1f}%".replace("-", "−")


def num(x):
    """자리별 판정의 값 · 큰 정수는 자릿점을 찍는다 (226371 → 226,371)."""
    return f"{x:,}" if isinstance(x, int) and not isinstance(x, bool) else x


def pct(x):
    return None if x is None else f"{x}%"


def delta(v12, yoy):
    """전년 대비 변화량(12개월 합의 차) · 작은 묶음의 큰 % 를 크기와 함께 보게 한다. 전년 값이 없으면 None."""
    if v12 is None or yoy is None or yoy <= -100:
        return None
    d = round(v12 - v12 / (1 + yoy / 100))
    return f"{d:+,}".replace("-", "−")


VERDICT_KR = {"same": "비교 브랜드와 같은 흐름", "weak": "비교 브랜드보다 약한 흐름", "strong": "비교 브랜드보다 강한 흐름",
              "hold": "비교 대상이 모자라 판정 보류"}


def digest_text(F, T=None):
    """답을 쓸 자료와 숫자 장부 · digest 와 inject 가 같은 함수를 불러 번호가 어긋나지 않는다.
    T(리포트 언어의 라벨)를 주면 판정 문구가 그 언어로 채워진다 — 판정은 LLM 이 쓰지 않고 코드가 넣는다."""
    N = pk.Refs()
    m, fl = F["market"], F["flow"]

    def group(g):
        return (f"- {g['name']}: 12개월 {N(fmt(g['v12']), g['name'])} · 전년 대비 {N(sg(g['yoy']), g['name'])} · "
                f"변화량 {N(delta(g['v12'], g['yoy']), g['name'])} · 브랜드 1위 {g['lead'] or '–'}")

    def split(rows):
        """전년 값이 있는 것(전년 대비가 큰 순서)과 없는 것을 나눈다 · 없는 것을 「줄어드는 쪽」에 섞지 않는다."""
        return [g for g in rows if g["yoy"] is not None], [g for g in rows if g["yoy"] is None]

    o = [f"# 답을 쓸 자료 · 브랜드 「{F['own']}」", "",
         "두 자료는 검색어 범위가 서로 다르다. 한 문장에서 다른 자료의 합계끼리 비교하지 않는다.", ""]
    N.use("q1")
    o += [f"## q1 — 비교 브랜드와 같은 흐름인가 우리만의 변화인가 (변화 분석 리포트 · 4년 변화 = 최근 12개월 ÷ 첫 12개월)",
          f"- 분석 대상 {fl['own']['name']}: 월평균 {N(fmt(fl['own']['avg']))} · 4년 변화 {N(sg(fl['own']['gt']))} · 전년 대비 {N(sg(fl['own']['yoy']))}",
          f"- 비교 브랜드 {N(fl['n'])}개의 4년 변화 중앙값 {N(sg(fl['base']))} · 차이 {N(sg(fl['diff']).replace('%', '%p'))} · 판정 {N((T or {}).get('verdict.' + fl['verdict']) or VERDICT_KR.get(fl['verdict'], fl['verdict']))}",
          "  판정은 이 번호로만 쓴다 (q1 에 반드시 넣는다 · 리포트 언어의 판정 문구가 그 자리에 들어간다). 판정을 다른 말로 바꿔 쓰지 않는다.",
          "  (차이가 15%p 미만이면 같은 흐름으로 본다)",
          "  여기서 「시장」은 시장 전체가 아니라 위 비교 브랜드들의 중앙값이다. 답에 그렇게 밝힌다."]
    o += [f"  · {r['name']}: 월평균 {N(fmt(r['avg']), r['name'])} · 4년 변화 {N(sg(r['gt']), r['name'])} · 전년 대비 {N(sg(r['yoy']), r['name'])}" for r in fl["rows"]]
    o += [f"- 브랜드 이름이 든 검색 전체(마케팅 전략 리포트): 12개월 {N(fmt(m['v12']))} · 전년 대비 {N(sg(m['yoy']))} · 3년 전 대비 {N(sg(m['vs3y']))}", ""]
    N.use("q2", "q3")
    o += ["## q2 · q3 — 커지는 수요 · 줄어드는 수요 (전년 대비가 큰 순서 · 변화량 = 12개월 합의 전년 대비 차)",
          "전년 대비 % 만 보지 않는다. 작은 묶음은 % 가 커도 변화량이 작다 · 둘을 함께 보고 고른다."]
    for title, rows in (("검색 목적 (마케팅 전략 리포트 · 브랜드 이름이 든 검색)", F["needs"]), ("상황 (마케팅 전략 리포트)", F["situations"])):
        have, none = split(rows)
        o += [title] + [group(g) for g in have]
        if none:
            o += ["  전년 값이 없어 늘었는지 줄었는지 말할 수 없는 것 (커지는 · 줄어드는 수요로 쓰지 않는다): "
                  + " / ".join(f"{g['name']} 12개월 {N(fmt(g['v12']), g['name'])}" for g in none)]
    if F["lines"]["rows"]:
        o += [f"{F['own']} 안의 구성 (변화 분석 리포트 · {F['lines']['unit']})"]
        o += [f"- {r['name']}: 월평균 {N(fmt(r['avg']), r['name'])} · 비중 {N(pct(r['share']), r['name'])} · 4년 변화 {N(sg(r['gt']), r['name'])} · 전년 대비 {N(sg(r['yoy']), r['name'])}"
              for r in F["lines"]["rows"]]
    N.use("q4", "q5")
    o += ["", f"## q4 — 경쟁 브랜드와 비중 (마케팅 전략 리포트 · {F['own']} {N(m['rank'])}위 · 비교 상대 {m['lead']})",
          "비중 = 고른 브랜드들의 이름이 든 검색량 안에서 차지하는 몫. 시장점유율이 아니다 · 답에 「시장점유율」이라고 쓰지 않는다."]
    o += [f"- {b['name']}: 12개월 {N(fmt(b['v12']), b['name'])} · 비중 {N(pct(b['share']), b['name'])} (전년 {N(pct(b['sharePrev']), b['name'])} · 3년 전 {N(pct(b['share3y']), b['name'])}) "
          f"· 전년 대비 {N(sg(b['yoy']), b['name'])}" for b in F["brands"]]
    o += ["", "## q5 — 경쟁사별 강점과 대응",
          "자리별 판정 (마케팅 전략 리포트 · ahead = 그 자리 1위 이상 · even = 1위의 70% 이상 · behind = 그 아래)"]
    o += [f"- {j['seat']}: {F['own']} {N(num(j['own']))} 대 {j['other']} {N(num(j['otherV']))} → {j['verdict']}" for j in F["judge"]]
    N.use("q6")
    o += ["", "## q6 — 방어·확장 과제와 실행 계획 (마케팅 전략 리포트의 strategy.json)",
          "과제 이름만 쓴다. 과제 글 안의 숫자(목표 · KPI)는 계산한 값이 아니라서 답에 옮기지 않는다."]
    o += [f"- [{p['kind']}] {re.sub(r'[0-9][0-9,.%]*', '…', str(p['title']))}" for p in F["plan"]]
    o += ["", "## 답 문장 규칙",
          "- answers.json 에 q1 ~ q6 을 한 문장씩 쓴다. 리포트 언어로."] + pk.RULES + [
          "- 변화를 말할 때는 기간을 밝힌다 (q1 은 4년 변화, q2 ~ q4 는 전년 대비).",
          "- q1 은 변화 분석 리포트의 판정을 그대로 쓴다. 판정이 hold 면 판정하지 않았다고 쓴다.",
          "- q6 은 strategy.json 의 plan 에 있는 과제만 쓴다. 새 과제를 만들지 않는다."]
    return "\n".join(o) + "\n", N


def cmd_digest(a):
    text, _ = digest_text(facts(a.run))
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
        print(f"✓ {a.out}")
    else:
        print(text)


# ───────── inject · 마케팅 전략 리포트가 만든 페이지에 요약과 「시장 흐름 비교」 절을 넣는다 ─────────

CSS = pk.answer_css() + """
section.band[hidden],.nav a[hidden]{display:none}
#bg-ans{--accent:var(--brand-purple-main,#aa18cc);--chip:var(--brand-purple-lightest,#fef9ff);--muted:var(--gray-600,#586882);--panel:#fff;--line:var(--gray-200,#e3e8f2)}
/* 리포트 공통 디자인의 뼈대를 입힌다 · 가운데 1024 폭, 둥근 표지 카드, 절마다 흰 카드, 번호와 제목 한 줄.
   바탕 페이지(마케팅 전략 리포트)의 파일은 고치지 않고 여기서 덮어쓴다. */
body{background:var(--gray-100,#f7f8fa);padding:24px 0 8px}
header.hero,nav.nav,section.band,footer{max-width:976px;margin-left:auto;margin-right:auto;width:calc(100% - 32px)}
header.hero{border-radius:12px 12px 0 0;padding:28px 0 24px}
header.hero .wrap,nav.nav .wrap,section.band>.wrap,footer .wrap{max-width:none;padding-left:28px;padding-right:28px}
header.hero h1{font-size:22px;margin:.3em 0 .45em}
header.hero .lede{font-size:13.5px}
.kpi b{font-size:20px}
nav.nav{background:#fff;border:1px solid var(--gray-200,#e3e8f2);border-top:0;border-radius:0 0 12px 12px;box-shadow:var(--shadow-xs)}
nav.nav .wrap{padding-left:16px;padding-right:16px}
nav.nav a{font-size:12.5px;padding:10px 8px}
section.band{background:#fff;border:1px solid var(--gray-200,#e3e8f2);border-radius:12px;box-shadow:var(--shadow-xs);margin-top:16px;padding:0;scroll-margin-top:96px}
section.band>.wrap{display:grid;grid-template-columns:auto minmax(0,1fr);column-gap:10px;align-items:center;padding-top:18px;padding-bottom:18px}
section.band>.wrap>.num{margin:0;font-size:12px;font-weight:600;letter-spacing:.02em;color:var(--gray-400,#aab4c4);text-transform:none}
section.band>.wrap>.num::before{content:none}
section.band>.wrap>.shd{align-items:center;min-width:0}
section.band>.wrap>.shd h2,section.band>.wrap>h2{font-size:18px;font-weight:700;margin:0;line-height:1.4}
section.band>.wrap>.shd .ctog{margin-top:0;min-height:30px;padding:4px 10px}
section.band>.wrap>*:not(.num):not(.shd):not(h2){grid-column:1/-1}
section.band>.wrap>.sb:not([hidden]){margin-top:16px;padding-top:18px;border-top:1px solid var(--gray-200,#e3e8f2)}
section.band .scroll,section.band .panel,section.band ol.tasks>li{box-shadow:none}
footer{padding:20px 0 24px}
nav.nav a:not(.bg-tab),nav.nav .allt{display:none}
nav.nav .wrap{gap:4px}
nav.nav a.bg-tab{font-size:14px;font-weight:600;padding:13px 16px;color:var(--gray-500,#7a8699);border-bottom:2px solid transparent;margin-bottom:-1px;text-decoration:none;cursor:pointer}
nav.nav a.bg-tab:hover{color:var(--gray-800,#1e2a3a)}
nav.nav a.bg-tab.on{color:var(--gray-900,#101828);border-bottom-color:var(--gray-900,#101828)}
section.band.bg-off{display:none}
#bg-ans>.wrap>.num{display:none}
@media print{section.band.bg-off:not([hidden]){display:block}nav.nav{display:none}}
@media (max-width:760px){header.hero .wrap,section.band>.wrap,footer .wrap{padding-left:16px;padding-right:16px}}
@media print{body{padding:0}section.band{box-shadow:none;break-inside:auto}}
.bg h3.subh{margin:26px 0 4px}
.bg h3.subh:first-child{margin-top:0}
.bg .bg-hint{font-size:12.5px;color:var(--gray-600,#5a6482);margin:0 0 10px;max-width:92ch}
.bg table.stack td:first-child{white-space:nowrap}
.bg td.up{color:var(--success-dark,#1f8a5b);font-weight:600}
.bg td.dn{color:var(--brand-coral-darker,#c0392b);font-weight:600}
.bg .bg-kws{font-size:12.5px;color:var(--gray-700,#3a4460)}
.bg .bg-kws i{font-style:normal;color:var(--gray-500,#7a849e);margin-left:4px;font-variant-numeric:tabular-nums}
svg.chart text.lab{display:none}
.bg-legend{display:flex;flex-wrap:wrap;gap:6px 16px;margin:8px 0 10px;font-size:12.5px;color:var(--gray-700,#3b4a60)}
.bg-legend span{display:inline-flex;align-items:center;gap:6px;white-space:nowrap}
.bg-legend i{width:14px;height:3px;border-radius:2px;flex:none}
"""


def section(sid, title, body, fold, opened=False):
    """바탕 페이지의 절과 같은 모양 (번호 + 제목 + 접기 버튼 + 본문) · 그 페이지의 접기 스크립트가 그대로 다룬다."""
    return pk.mark(NS, sid.replace("-", ""), (
        f'<section id="{sid}" class="band bg"><div class="wrap"><div class="num">00</div><div class="shd"><h2>{esc(title)}</h2>'
        f'<button type="button" class="ctog" aria-expanded="{"true" if opened else "false"}" aria-controls="b-{sid}">{fold}</button></div>'
        f'<div class="sb" id="b-{sid}"{"" if opened else " hidden"}>{body}</div></div></section>\n'))


def flow_html(DP):
    """변화 분석 리포트의 「시장 흐름 비교」 절과 그 아래 절(제품 라인 · 의도별 변화)을 원래 화면 그대로."""
    return emb(DP["external"], "ds") + (f'<h3 class="subh">{esc(DP["innerTitle"])}</h3>' + emb(DP["internal"], "ds") if DP["internal"] else "")


# ───────── 형제 스킬의 원래 화면을 그대로 넣는다 ─────────
# 숫자만 받아 표로 다시 그리지 않는다. 형제의 렌더러가 그린 카드를 받아 넣고, CSS 도 그 스킬 것을 쓴다.
# 두 페이지의 CSS 가 서로 건드리지 않게 · 바탕 페이지의 CSS 는 @layer 에 넣고(겹치면 진다), 형제의 CSS 는 넣은 조각 안에서만 듣게 한다(@scope).

def sibling(skill, mod):
    """borrowed/<skill> 의 렌더러를 불러온다. 형제마다 같은 이름의 파일(style_order 등)이 있어, 부르기 전에 앞서 읽은 것을 잊는다."""
    d = HERE.parent / "borrowed" / skill / "_shared" / "render"
    if not (d / f"{mod}.py").exists():
        sys.exit(f"❌ {d / (mod + '.py')} 이 없습니다 · 이 명령은 빌드한 스킬(zip) 안에서 돌립니다")
    for k in ("style_order", "inline_styles", "components", "ds_common", "ds_charts"):
        sys.modules.pop(k, None)
    spec = importlib.util.spec_from_file_location(f"bg_{skill.replace('-', '_')}_{mod}", d / f"{mod}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _hoist(css):
    """@scope 안에 둘 수 없는 규칙(@keyframes · @font-face · @import)을 밖으로 뺀다."""
    out, keep, i = [], [], 0
    for m in re.finditer(r"@(?:-webkit-)?(?:keyframes|font-face|import|charset)\b", css):
        if m.start() < i:
            continue
        j = css.find("{", m.start())
        semi = css.find(";", m.start())
        if semi != -1 and (j == -1 or semi < j):               # @import …; 처럼 중괄호 없는 것
            end = semi + 1
        else:
            depth, end = 0, j
            while end < len(css):
                depth += (css[end] == "{") - (css[end] == "}")
                end += 1
                if depth == 0:
                    break
        keep.append(css[i:m.start()])
        out.append(css[m.start():end])
        i = end
    keep.append(css[i:])
    return "".join(out), "".join(keep)


EMB_RESET = ("table,thead,tbody,tfoot,tr,th,td,caption,h1,h2,h3,h4,h5,h6,p,ul,ol,li,dl,dt,dd,button,details,summary,dialog,"
             "section,nav,header,footer,small,b,i,a,span,div,label,select,input")


def scope_css(css, key, also=()):
    """형제의 CSS 한 벌 → 그 형제의 조각(.bg-emb-<key>) 안에서만 듣는 CSS. 형제마다 따로 가둔다 (형제끼리도 같은 클래스 이름을 다르게 쓴다).
    also = 형제의 스크립트가 조각 밖(body 바로 아래)에 두는 요소 (누르면 뜨는 창 · 말풍선). 거기서도 같은 모양이어야 한다.
    @scope 안의 규칙은 뿌리 자신에게는 듣지 않는다. 그래서 그 요소는 body 를 뿌리로 하고 다른 자식은 전부 뺀 범위로 한 번 더 건다."""
    root = f".bg-emb-{key}"
    top, body = _hoist(css)
    sel = re.compile(r"(?<![\w\-.#])(?:html|body)(?![\w\-])")
    inner = sel.sub(":scope", body.replace(":root", ":scope"))
    out = [", ".join(f":where({r}) :where({EMB_RESET})" for r in (root,) + tuple(also)) + "{all:revert}", top,
           f"@scope ({root}){{{inner}\n"
           ":scope{display:block;background:none;min-height:0;min-width:0;padding:0;margin:0;overflow:visible}"
           ":scope .dash-card{margin:0 0 20px;border:0;box-shadow:none;border-radius:0;background:none}:scope .dash-card:last-of-type{margin-bottom:0}"
           ":scope .dash-card__head{padding:0 0 12px}:scope .dash-card__body{padding:16px 0 0}:scope .dash-card>.dash-card__body:first-child{padding-top:0}"
           ":scope [hidden]{display:none!important}"
           "}"]
    for r in also:
        moved = sel.sub(":scope:not(*)", body.replace(":root", r))        # 변수는 그 요소에, body 에 건 값은 버린다
        out.append(f"@scope (body) to (body > :not({r})){{{moved}}}")
    return "\n".join(out)


def layer_base(page):
    """바탕 페이지의 <style> 을 @layer 에 넣는다 · 넣은 조각 안에서 바탕의 td · h3 · button 규칙이 형제의 화면을 흩뜨리지 않게."""
    return re.sub(r"<style>(?!@layer bgbase\{)(.*?)</style>", lambda m: "<style>@layer bgbase{" + m.group(1) + "}</style>", page, flags=re.S)


def emb(html_, key):
    return f'<div class="bg-emb bg-emb-{key} view-mode-dash">{html_}</div>'


def demand_parts(run, lang):
    """변화 분석 리포트의 두 절 · CSS · 스크립트. 해석 문장(narrative.json)은 쓰지 않는다."""
    D = {**read(Path(run) / "demand" / "facts.json"), "lang": lang}
    ds = sibling("search-demand-report", "ds_render")
    ds.setup(D)
    inner = D["sections"].get("internal") or {}
    data, js = ds.tail(D)
    css = ds.styles(lang) + "\n" + re.sub(r"</?style[^>]*>", "\n", ds.asset_css())
    return {"external": ds.sec_external(), "internal": ds.sec_internal() if inner.get("rows") else "", "innerTitle": ds.sec_title("internal"),
            "css": css, "tail": data + js}


def text_of(fragment):
    """페이지 안 질문하기에 넘길 글 · 꼬리표를 뗀 본문."""
    t = re.sub(r"<(script|style|svg)\b.*?</\1>", " ", fragment, flags=re.S)
    return re.sub(r"[ \t]+", " ", re.sub(r"\s*\n\s*", "\n", html.unescape(re.sub(r"<[^>]+>", "\n", t)))).strip()


QA_MARK = "\n\n[[lm-brand-growth]]\n"


def cmd_inject(a):
    T = read(HERE.parent / "labels" / f"brand-growth.{a.lang}.json")
    F = facts(a.run)
    ans = read(a.answers)
    miss = [q for q in ORDER if not str(ans.get(q) or "").strip()]
    if miss:
        sys.exit(f"❌ 답 문장이 없습니다: {', '.join(miss)} · answers.json 에 질문마다 한 문장을 쓰세요")
    refs = digest_text(F, T)[1]
    vid = next((i for i, (t, _, _) in refs.items.items() if t == (T.get("verdict." + F["flow"]["verdict"]) or VERDICT_KR.get(F["flow"]["verdict"]))), None)
    if vid and "{" + vid + "}" not in str(ans.get("q1") or ""):
        sys.exit(f"❌ q1 에 판정 번호 {{{vid}}} 가 없습니다 · 판정은 자료의 번호로만 씁니다 (다른 말로 바꿔 쓰지 않습니다)")
    ans = pk.fill_answers(ORDER, ans, refs)                      # 번호를 숫자로 · 숫자는 코드가 채운다
    if ans is None:
        sys.exit("❌ 페이지를 고치지 않았습니다 · 위 답 문장을 자료(digest)의 번호로 고친 뒤 다시 돌리세요")
    path = Path(a.page) if a.page else Path(a.run) / "report" / "index.html"
    page = pk.unmark(path.read_text(encoding="utf-8"), NS)                    # 다시 돌려도 한 번만 들어가게

    def at(sid):
        return f'<section id="{sid}" class="band"'
    anchors = [at("s0"), at("s3"), at("s4"), at("s7"), "</head>", '<a href="#s0"', '<a href="#s3">', '<a href="#s4">', '<a href="#s7">']
    for x in anchors:
        if page.count(x) != 1:
            sys.exit(f"❌ 페이지에서 끼워 넣을 자리를 찾지 못했습니다 ({x}) · 빌려 온 스킬의 페이지 구조가 바뀌었는지 확인하세요")
    m = re.search(r'<button type="button" class="ctog"[^>]*>(.*?)</button>', page, flags=re.S)
    if not m:
        sys.exit("❌ 접기 버튼을 찾지 못했습니다 · 빌려 온 스킬의 페이지 구조가 바뀌었는지 확인하세요")
    fold = m.group(1)

    # ① 기존 요약을 가린다 (지우지 않는 것은 그 페이지의 접기 스크립트가 이 절을 찾기 때문이다)
    hidden = 0
    for pat in (r'(<section id="s0" class="band")( hidden)?', r'(<a href="#s0")( hidden)?'):
        page, n = re.subn(pat, r"\1 hidden", page, count=1)
        hidden += n
    if hidden != 2:
        sys.exit("❌ 가릴 요약 절을 찾지 못했습니다 · 빌려 온 스킬의 페이지 구조가 바뀌었는지 확인하세요")

    DP = demand_parts(a.run, a.lang)

    # ② 넣는 절 · 형제 스킬의 화면. 자리 = 그 절이 근거가 되는 질문의 순서
    parts = [("s3", "bg-flow", T["flow"], flow_html(DP))]
    added = []
    for before, sid, title, body in parts:
        sec = section(sid, title, body, fold)
        page = page.replace(at(before), sec + at(before))
        page = page.replace(f'<a href="#{before}">', pk.mark(NS, "nav" + sid.replace("-", ""), f'<a href="#{sid}">00 {esc(title)}</a>') + f'<a href="#{before}">')
        added.append(sec)

    # ③ 맨 위 요약
    rows = [(T[q + ".title"], ans[q], EVIDENCE[q]) for q in ORDER]
    top = section("bg-ans", T["summary"], pk.answer_list(rows, T["evidence"]) + f'<p class="pk-basis">{esc(" ".join(T["limits"]))}</p>', fold, opened=True)
    page = page.replace(at("s0"), top + at("s0"))
    page = page.replace('<a href="#s0"', pk.mark(NS, "navbgans", f'<a href="#bg-ans">00 {esc(T["summary"])}</a>') + '<a href="#s0"')

    # ④ 탭 · 절들을 질문의 묶음 다섯으로 보여 준다. 번호는 탭 안에서 01 부터 (요약은 번호 없음)
    tabs = "".join(f'<a class="bg-tab{" on" if g == "sum" else ""}" href="#" role="tab" data-g="{g}">{esc(T["tab." + g])}</a>' for g, _ in TABS)
    page = page.replace('<a href="#s0"', pk.mark(NS, "tabs", tabs) + '<a href="#s0"')
    page = page.replace("</body>", pk.mark(NS, "tabjs", DP["tail"] + "<script>" + TAB_JS.replace("__MAP", json.dumps(TAB_OF)) + "</script>") + "</body>")
    num, cnt = {}, {}
    for mm in re.finditer(r'<section id="([^"]+)" class="band[^"]*"( hidden)?><div class="wrap"><div class="num">(\d\d)</div>', page):
        if not mm.group(2):
            g = TAB_OF.get(mm.group(1), "ref")
            cnt[g] = cnt.get(g, 0) + 1
            num[mm.group(1)] = "00" if g == "sum" else f"{cnt[g]:02d}"
    page = re.sub(r'(<section id="([^"]+)" class="band[^"]*"><div class="wrap"><div class="num">)\d\d(</div>)',
                  lambda mm: mm.group(1) + num.get(mm.group(2), "00") + mm.group(3), page)
    page = re.sub(r'(<a href="#([^"]+)">)\d\d ', lambda mm: mm.group(1) + (num[mm.group(2)] + " " if mm.group(2) in num else mm.group(0)[len(mm.group(1)):]), page)

    # ⑤ 페이지 안 질문하기에 넘기는 글 · 지금 화면에 보이는 절만, 화면의 탭 이름과 번호 그대로.
    #    (바탕 페이지가 만든 글에는 가린 옛 요약이 들어 있고 번호가 탭으로 나누기 전의 것이다)
    qa = re.search(r'(<script type="application/json" id="qactx">)(.*?)(</script>)', page, flags=re.S)
    if qa:
        ctx = json.loads(qa.group(2))
        body = page[page.index('<section id="bg-ans"'):page.index('id="kwsec"')]
        secs = re.split(r'(?=<section id="[^"]+" class="band)', body)
        out = []
        for x in secs:
            mm = re.match(r'<section id="([^"]+)" class="band[^"]*"( hidden)?>', x)
            if not mm or mm.group(2):
                continue
            g = TAB_OF.get(mm.group(1), "ref")
            out.append(f"[{T['tab.' + g]}]\n" + text_of(x))
        ctx["text"] = "\n\n".join(out)
        page = page[:qa.start(2)] + json.dumps(ctx, ensure_ascii=False).replace("</", "<\\/") + page[qa.end(2):]

    # ⑥ 표지 · 모양
    page, n = re.subn(r'(<header class="hero band"><div class="wrap"><div class="k">)[^·<]*', lambda mm: mm.group(1) + esc(T["page.eyebrow"]) + " ", page, count=1)
    if n != 1:
        sys.exit("❌ 표지에서 바꿀 자리를 찾지 못했습니다 · 빌려 온 스킬의 페이지 구조가 바뀌었는지 확인하세요")
    page = layer_base(page)
    page = page.replace("</head>", pk.mark(NS, "css", f'<style id="bg-css">{CSS}</style><style id="bg-emb-css">{scope_css(DP["css"], "ds", also=(".ds-tipbox", ".ds-sm"))}</style>') + "</head>")
    path.write_text(page, encoding="utf-8")
    print(f"✓ {path} · 요약 {len(ORDER)}개 · 넣은 절 {len(parts)}개 ({', '.join('「' + p[2] + '」' for p in parts)}) · 가린 절 1개 (기존 요약)"
          + ("" if qa else " · ⚠ 질문하기 영역을 찾지 못해 새 절의 내용을 넘기지 못했습니다"))


# 탭을 누르면 그 묶음의 절만 보이고 펼쳐진다 (자료 탭은 접힌 채). 페이지 안 링크(근거 보기 등)는 대상 절의 탭으로 먼저 옮긴다.
# 바탕 페이지의 접기 스크립트보다 먼저 돌도록 capture 단계에서 듣는다. 스크립트가 못 돌면 절이 전부 보인다.
TAB_JS = """(function(){var M=__MAP,S=[].slice.call(document.querySelectorAll('section.band')),T=[].slice.call(document.querySelectorAll('.bg-tab'));
function gOf(id){return M[id]||'ref'}
function show(g){S.forEach(function(x){var on=gOf(x.id)===g;x.classList.toggle('bg-off',!on);
if(on&&g!=='ref'&&!x.hidden){var b=x.querySelector('.ctog');if(b&&b.getAttribute('aria-expanded')!=='true')b.click()}});
T.forEach(function(t){var on=t.getAttribute('data-g')===g;t.classList.toggle('on',on);t.setAttribute('aria-selected',on?'true':'false')});
window.dispatchEvent(new Event('resize'))}
function go(id){var el=document.getElementById(id),sec=el&&el.closest('section.band');if(sec)show(gOf(sec.id))}
document.addEventListener('click',function(e){var a=e.target.closest('a');if(!a)return;
if(a.classList.contains('bg-tab')){e.preventDefault();show(a.getAttribute('data-g'));window.scrollTo(0,0);return}
var h=a.getAttribute('href')||'';if(h.charAt(0)==='#'&&h.length>1)go(h.slice(1))},true);
var k0=window.kwOpen;if(k0)window.kwOpen=function(id){go(id);return k0(id)};
[].forEach.call(document.querySelectorAll('svg.chart[data-line]'),function(v){var n=v.nextElementSibling;if(n&&n.classList.contains('bg-legend'))return;
try{var d=JSON.parse(v.getAttribute('data-line')),L=document.createElement('div');L.className='bg-legend';
(d.n||[]).forEach(function(nm,j){var sp=document.createElement('span'),i=document.createElement('i');i.style.background=(d.c||[])[j]||'#888';sp.appendChild(i);sp.appendChild(document.createTextNode(nm));L.appendChild(sp)});
if(L.childNodes.length>1)v.parentNode.insertBefore(L,v.nextSibling)}catch(e){}});
show('sum');if(location.hash.length>1){go(location.hash.slice(1));var t=document.getElementById(location.hash.slice(1));if(t)t.scrollIntoView()}
})();"""


# ───────── check · 조립한 페이지 검사 (바탕 스킬에 페이지 검사가 없다) ─────────

def cmd_check(a):
    path = Path(a.page) if a.page else Path(a.run) / "report" / "index.html"
    page = path.read_text(encoding="utf-8")
    bad = []

    def want(cond, msg):
        print(("✓ " if cond else "✗ ") + msg)
        if not cond:
            bad.append(msg)
    ids = re.findall(r'<section id="([^"]+)" class="band[^"]*"( hidden)?>', page)
    vis = [i for i, h in ids if not h]
    for sid in ("bg-ans", "bg-flow", "s3", "s4", "s6", "s7"):
        want(sid in vis, f"절이 있고 보인다 · {sid}")
    want(("s0", " hidden") in ids, "기존 요약(s0)이 가려져 있다")
    want(all(page.count(f'id="{i}"') == 1 for i, _ in ids), "절의 id 가 겹치지 않는다")
    box = re.findall(r'<ul class="pk-ans">.*?</ul>', page, flags=re.S)
    want(len(box) == 1 and box[0].count("<li>") == len(ORDER), f"요약에 답이 {len(ORDER)}개 있다")
    want(bool(box) and set(re.findall(r'href="#([^"]+)"', box[0])) <= set(vis), "요약의 근거 링크가 모두 보이는 절을 가리킨다")
    nums = re.findall(r'<section id="[^"]+" class="band[^"]*"><div class="wrap"><div class="num">(\d\d)</div>', page)
    per = {}
    for sid, n in re.findall(r'<section id="([^"]+)" class="band[^"]*"><div class="wrap"><div class="num">(\d\d)</div>', page):
        per.setdefault(TAB_OF.get(sid, "ref"), []).append(n)
    want(bool(nums) and all(v == (["00"] if g == "sum" else [f"{i:02d}" for i in range(1, len(v) + 1)]) for g, v in per.items()),
         "절 번호가 탭 안에서 01 부터 빠짐없이 이어진다")
    want(len(re.findall(r'class="bg-tab[^"]*"', page)) == len(TABS) and page.count("<!--bg:tabjs-->") == 1, f"탭이 {len(TABS)}개 있고 탭 스크립트가 한 번만 들어갔다")
    want(all(TAB_OF.get(EVIDENCE[q]) not in (None, "sum", "ref") for q in ORDER), "요약의 근거 절이 모두 시장 · 경쟁 · 실행 탭에 있다")
    nav = dict(re.findall(r'<a href="#([^"]+)">(\d\d) ', page))
    secn = dict(re.findall(r'<section id="([^"]+)" class="band[^"]*"><div class="wrap"><div class="num">(\d\d)</div>', page))
    want(all(secn.get(k) == v for k, v in nav.items()), "목차의 번호가 절의 번호와 같다")
    ctl = re.findall(r'aria-controls="([^"]+)"', page)
    want(all(page.count(f'id="{c}"') == 1 for c in ctl), "접기 버튼마다 본문이 하나씩 있다")
    want("__SKILL_" not in page, "플레이스홀더가 남지 않았다")
    want(page.count("<!--bg:css-->") == 1, "모양(CSS)이 한 번만 들어갔다")
    want(page.count('<style id="bg-emb-css">') == 1 and page.count('class="bg-emb ') >= 1 and "<style>@layer bgbase{" in page,
         "형제 스킬의 화면 조각과 그 CSS 가 들어갔고, 바탕 CSS 와 갈라져 있다")
    want(len(set(re.findall(r'<script type="application/json" id="([^"]+)"', page))) == len(re.findall(r'<script type="application/json" id="([^"]+)"', page)),
         "데이터 스크립트의 id 가 겹치지 않는다")
    print(f"\n{'✓ 통과' if not bad else '✗ ' + str(len(bad)) + '건'} · {path}")
    if bad:
        sys.exit(1)


# ───────── main ─────────

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = ap.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("digest", help="답을 쓸 자료를 글로 정리")
    x.add_argument("--run", required=True); x.add_argument("--out")
    x = s.add_parser("inject", help="마케팅 전략 리포트가 만든 페이지에 요약과 「시장 흐름 비교」 절을 넣는다")
    x.add_argument("--run", required=True); x.add_argument("--answers", required=True)
    x.add_argument("--page", help="기본값 <RUN>/report/index.html (그 자리에서 고친다)")
    x.add_argument("--lang", default="kr", choices=LANGS)
    x = s.add_parser("check", help="조립한 페이지 검사")
    x.add_argument("--run"); x.add_argument("--page")
    a = ap.parse_args()
    {"digest": cmd_digest, "inject": cmd_inject, "check": cmd_check}[a.cmd](a)


if __name__ == "__main__":
    main()
