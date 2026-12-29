#!/usr/bin/env python3
"""Render the cross-country search comparison report (one page · dashboard look).

Usage (WORKDIR = {project}/tmp/reports/listeningmind-global-market-{subject}-{timestamp}/):
    python3 _shared/render/render_report.py --skill global-market \\
        --result    "$WORKDIR/gm_result.json" \\
        --narrative "$WORKDIR/gm_narrative.json" \\
        --lang kr --out "$WORKDIR/global-market-report.html"

- 화면의 숫자는 전부 gm_result.json(집계기 산출)에서 온다. 문장만 gm_narrative.json(LLM)에서 온다.
- 리포트 언어(--lang)는 분석한 국가와 독립이다. 라벨 · 폰트 · 숫자 표기가 이 값을 따른다.
- 한 페이지다. 위쪽 탭은 다른 리포트와 같은 모양이지만 누르면 그 섹션으로 내려간다.

Standard library only.
"""

import argparse
import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import components as ca                    # noqa: E402  (t() · escape_with_strong)
import global_aggregate as ga              # noqa: E402  (mavg · fmt_vol — 집계기와 같은 숫자 표기)
from inline_styles import inline_styles    # noqa: E402
from style_order import SKILL_STYLES       # noqa: E402

PKG_ROOT = HERE.parent.parent
STYLES_DIR = PKG_ROOT / "_shared" / "styles"
LABELS_DIR = PKG_ROOT / "_shared" / "labels"
TEMPLATES_DIR = PKG_ROOT / "_shared" / "templates"

SLUG = "global-market"

FONT_HREF = {
    "kr": "https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;600;700;900&display=swap",
    "jp": "https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;500;600;700;900&display=swap",
    "us": "https://fonts.googleapis.com/css2?family=Noto+Sans:wght@400;500;600;700;900&display=swap",
}
HTML_LANG = {"kr": "ko", "jp": "ja", "us": "en"}
REPORT_LANGS = ("kr", "jp", "us")
LOCALE_FONT_OVERRIDE = {
    "kr": "",
    "jp": "html { --font-family: 'Noto Sans JP', -apple-system, BlinkMacSystemFont, Sans-serif; }",
    "us": "html { --font-family: 'Noto Sans', -apple-system, BlinkMacSystemFont, Sans-serif; }",
}

COL = {"kr": "#5E6AD2", "jp": "#E0607E", "us": "#D9A036"}   # 국가 색 · 서로 먼 색 셋 (보라는 강조에만)
KW_OPEN = 3     # 표현마다 처음 보이는 키워드 수 · 나머지는 접는다 (전부 싣는다)
EXPR_OPEN = 5   # 국가마다 처음 펼쳐 보이는 표현 수 · 나머지는 「더 보기」

PAGE_SCRIPT = r"""
(function(){
  document.querySelectorAll('.gm-tp-toggle button').forEach(function(b){
    b.addEventListener('click', function(){
      var box = b.closest('.gm-tp'); box.setAttribute('data-mode', b.getAttribute('data-mode'));
      box.querySelectorAll('.gm-tp-toggle button').forEach(function(x){ x.classList.toggle('on', x === b); });
    });
  });
  document.querySelectorAll('.gm-csv-btn').forEach(function(btn){
    btn.addEventListener('click', function(){
      var rows = JSON.parse(document.getElementById(btn.getAttribute('data-src')).textContent);
      var csv = rows.map(function(r){ return r.map(function(v){ v = String(v); return /[",\n]/.test(v) ? '"' + v.replace(/"/g,'""') + '"' : v; }).join(','); }).join('\n');
      var a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob(['\ufeff' + csv], {type: 'text/csv;charset=utf-8'}));
      a.download = btn.getAttribute('data-file'); a.click();
    });
  });
  var links = [].slice.call(document.querySelectorAll('.gm-nav a'));
  if (links.length && 'IntersectionObserver' in window) {
    var io = new IntersectionObserver(function(es){
      es.forEach(function(e){ if (e.isIntersecting) links.forEach(function(a){ a.classList.toggle('active', a.getAttribute('href') === '#' + e.target.id); }); });
    }, {rootMargin: '-20% 0px -70% 0px'});
    document.querySelectorAll('.gm-sec').forEach(function(s){ io.observe(s); });
  }
})();
"""


class Ctx:
    """렌더 한 번에 쓰는 것들 · 라벨 · 리포트 언어 · 집계 결과 · 문장."""

    def __init__(self, labels, lang, R, N):
        self.labels, self.lang, self.R, self.N = labels, lang, R, N

    def t(self, key, **kw):
        s = ca.t(self.labels, f"gm.{key}")
        return s.format(**kw) if kw else s

    def mk(self, m):
        return ca.t(self.labels, f"country.{m.upper()}")

    def mks(self, ms):
        return self.t("join.sep").join(self.mk(m) for m in ms)


def esc(s):
    return html.escape(str(s))


def num(text):
    return f'<span data-num="{esc(text)}">{esc(text)}</span>'


def mv(c, x):
    """12개월 합 → 월평균 표기."""
    v = ga.fmt_mv(x, c.lang)
    return c.t("noData") if v is None else num(v)


def vol(c, x):
    v = ga.fmt_vol(x, c.lang)
    return c.t("noData") if v is None else num(v)


def chg(r):
    return "—" if r is None else num(ga.fmt_chg(r))


def how(c, text):
    return f'<details class="gm-how"><summary>{esc(c.t("how.title"))}</summary><p>{text}</p></details>'


def card(title, body, badge=None, desc=None):
    b = f'<span class="dash-card__badge">{esc(badge)}</span>' if badge else ""
    d = f'<p class="persona-section-desc">{esc(desc)}</p>' if desc else ""
    return (f'<div class="dash-card"><div class="dash-card__head"><span class="dash-card__title">{esc(title)}</span>{b}</div>'
            f'{d}<div class="dash-card__body">{body}</div></div>')


def plain(title, body):
    return f'<div class="gm-apx"><h4>{esc(title)}</h4>{body}</div>'


def mk_head(c, m):
    return f'<div class="gm-kpi__mk"><i style="background:{COL[m]}"></i>{esc(c.mk(m))}</div>'


def note(text):
    return f'<p class="gm-mv-note">{ca.escape_with_strong(text)}</p>' if text else ""


# ─────────────────────────────────────────
# 핵심 인사이트
# ─────────────────────────────────────────

def insights_html(c):
    out = ""
    order = {t: i for i, t in enumerate(ga.INSIGHT_TAGS)}   # 카드 순서 = 섹션 순서
    for x in sorted(c.N.get("insights") or [], key=lambda x: order.get(x.get("tag"), 9)):
        tag = x.get("tag", "size")
        v, lab = (list(x.get("stat") or []) + ["", ""])[:2]
        out += (f'<div class="gm-in"><div class="gm-in__top"><a class="gm-in__tag" href="#SEC:{esc(tag)}">{esc(c.t("tag." + tag))}</a></div>'
                f'<div class="gm-in__row"><div class="gm-in__main"><h4 class="gm-in__h">{ca.escape_with_strong(x.get("title"))}</h4>'
                f'<p class="gm-in__t">{ca.escape_with_strong(x.get("text"))}</p></div>'
                f'<div class="gm-in__stat"><div class="gm-in__v">{num(str(v))}</div><div class="gm-in__l">{esc(lab)}</div></div></div></div>')
    return f'<div class="gm-ins">{out}</div>'


# ─────────────────────────────────────────
# 01 검색 규모와 추이
# ─────────────────────────────────────────

def size_card(c):
    R = c.R
    B, CP = R["blocks"], R["compare"]
    exc, order, tiers, rel = CP["excluded"], CP["order"], CP["tiers"], CP["relative_to_top"]
    cols = ""
    for m in R["markets"]:
        z, sp = B[m]["size"], B[m]["spellings"]
        pos = ""
        if m in order and len(order) > 1:
            peers = [x for x in next(t for t in tiers if m in t) if x != m]
            pos = (c.t("size.posTop") if m == order[0]
                   else c.t("size.posOf", top=esc(c.mk(order[0])), pct=num(str(rel[m]))))
            if peers:
                pos += " · " + c.t("size.posTie", names=esc(c.mks(peers)))
        shown = [r for r in sp["rows"] if ga.mavg(r["last12"]) > 0]
        rows = ""
        for r in shown:
            names = " · ".join(esc(x) for x in r["spellings"])
            rows += f'<li title="{names}"><span class="gm-sz-n">{names}</span><span class="gm-sz-v">{mv(c, r["last12"])}</span></li>'
        if sp["no_data"]:
            rows += f'<li class="gm-muted">{esc(c.t("size.noData", list=", ".join(sp["no_data"])))}</li>'
        tag = f'<div class="gm-kpi__x">{esc(c.t("size.excludedTag"))}</div>' if m in exc else ""
        cols += (f'<div class="gm-kpi{" gm-kpi--x" if m in exc else ""}">{mk_head(c, m)}'
                 f'<div class="gm-kpi__val">{mv(c, z["last12"])}</div><div class="gm-kpi__sub">{esc(c.t("size.sub"))}</div>'
                 f'<div class="gm-kpi__g gm-{z["growth"]}">{esc(c.t("growth." + z["growth"]))} {chg(z["ratio"])} '
                 f'<span class="gm-muted">{esc(c.t("yoy"))}</span></div>'
                 + (f'<div class="gm-kpi__pos">{pos}</div>' if pos else "") + tag +
                 f'<div class="gm-sz-h">{esc(c.t("size.spellings", n=len(shown)))}</div><ul class="gm-sz">{rows}</ul></div>')
    body = f'<div class="gm-hero">{cols}</div>'
    if len(order) <= 1:
        body += f'<p class="gm-rank gm-muted">{esc(c.t("size.single"))}</p>'
    for m, why in exc.items():
        body += f'<p class="gm-muted">{esc(c.t("size.excluded", country=c.mk(m), why=why))}</p>'
    return card(c.t("size.title"), body + how(c, esc(c.t("size.how"))), desc=c.t("size.desc"))


def axis_label(c, v):
    return ga.fmt_vol(int(round(v)), c.lang) or "0"


def trends_card(c):
    R = c.R
    B, months = R["blocks"], R["months"]
    out = []
    for m in R["markets"]:
        vals = [B[m]["size"]["monthly"][mo] for mo in months]
        mx = max(vals) or 1
        w, h = 300, 110
        n = max(len(vals) - 1, 1)
        pts = [(i * w / n, h - v / mx * (h - 10) - 4) for i, v in enumerate(vals)]
        line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        area = f"0,{h} " + line + f" {w},{h}"
        grid = "".join(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="0" y2="{h}" stroke="#f3f4f6"/>' for x in (w * k / 4 for k in range(1, 4)))
        pk = max(range(len(vals)), key=lambda i: vals[i])
        cut = w * (len(vals) - 12) / n
        out.append(f'<div class="gm-trend"><div class="gm-trend__head"><b style="color:{COL[m]}">{esc(c.mk(m))}</b>'
                   f'<span class="gm-muted">{esc(c.t("trend.peak"))} {esc(months[pk])} · {vol(c, vals[pk])}</span></div>'
                   f'<div class="gm-trend__plot"><div class="gm-yaxis"><span>{esc(axis_label(c, mx))}</span><span>{esc(axis_label(c, mx / 2))}</span><span>0</span></div>'
                   f'<svg viewBox="0 0 {w} {h}" preserveAspectRatio="none">{grid}<line x1="0" x2="{w}" y1="{h / 2:.1f}" y2="{h / 2:.1f}" stroke="#f3f4f6"/>'
                   f'<polygon points="{area}" fill="{COL[m]}" opacity=".08"/><polyline points="{line}" fill="none" stroke="{COL[m]}" stroke-width="2"/>'
                   f'<line x1="{cut:.1f}" x2="{cut:.1f}" y1="0" y2="{h}" stroke="#9ca3af" stroke-dasharray="3 3"/></svg></div>'
                   f'<div class="gm-trend__axis" style="margin-left:44px"><span>{esc(months[0])}</span><span>{esc(c.t("trend.last12"))} ┊</span><span>{esc(months[-1])}</span></div></div>')
    mk = R["markets"]
    rows = "".join(f"<tr><td>{esc(mo)}</td>" + "".join(f"<td>{vol(c, B[m]['size']['monthly'][mo])}</td>" for m in mk) + "</tr>"
                   for mo in reversed(months))
    table = (f'<details class="gm-details"><summary>{esc(c.t("trend.table", n=len(months)))}</summary>'
             f'<table class="gm-tbl"><tr><th>{esc(c.t("col.month"))}</th>' + "".join(f"<th>{esc(c.mk(m))}</th>" for m in mk)
             + f'</tr>{rows}</table></details>')
    body = ('<div class="gm-trends">' + "".join(out) + f'</div><p class="gm-muted" style="margin-top:10px">{esc(c.t("trend.note"))}</p>' + table)
    return card(c.t("trend.title"), body, desc=c.t("trend.desc"))


TOPIC_OPEN = 6         # 주제 표에서 먼저 보이는 주제 수 · 나머지는 접는다


def keywords_csv(c):
    """주제별 전체 키워드 CSV 버튼 · 주제 표가 있으면 그 카드에, 없으면 부록에 싣는다.

    주제 → 국가 → 검색량 순으로 한 줄에 (주제, 키워드) 하나. 두 주제에 든 키워드는 두 줄이 된다.
    어느 주제에도 안 든 키워드는 맨 뒤에 「주제 없음」으로 모은다."""
    R = c.R
    info = {m: {r["keyword"]: r["series"] for r in R["blocks"][m]["csv_rows"]} for m in R["markets"]}
    rows = [[c.t("topic.col"), c.t("col.country"), c.t("col.keyword"), c.t("col.monthly"), c.t("csv.yoy")]]
    seen = {m: set() for m in R["markets"]}

    def line(topic, m, kw):
        sr = info[m][kw]
        last, prev = sum(sr[-12:]), sum(sr[-24:-12])
        return [topic, c.mk(m), kw, ga.mavg(last), round((last / prev - 1) * 100, 1) if prev else ""]

    for t in (R.get("themes") or {}).get("candidates", []):
        for m in R["markets"]:
            kws = [kw for kw, _ in t["by_market"][m]["keywords"] if kw in info[m]]
            seen[m].update(kws)
            rows += [line(t["name"], m, kw) for kw in sorted(kws, key=lambda k: -sum(info[m][k][-12:]))]
    for m in R["markets"]:
        rest = [kw for kw in info[m] if kw not in seen[m]]
        rows += [line(c.t("csv.noTopic"), m, kw) for kw in sorted(rest, key=lambda k: -sum(info[m][k][-12:]))]
    return csv_button(rows, "global-market-keywords.csv", "gm-csv-data",
                      c.t("kw.csv", n=format(len(rows) - 1, ",")))


def topic_card(c):
    """국가별 검색 주제 · 전체 검색어를 주제로 나눈 표. 주제마다 국가별 대표 검색어만 보인다 (순위·비중 없음)."""
    R = c.R
    T = R["themes"]
    mk = R["markets"]
    cand = {x["name"]: x for x in T["candidates"]}
    grid = f'grid-template-columns:minmax(110px,.55fr) repeat({len(mk)},minmax(0,1fr))'
    head = (f'<div class="gm-tc-h" style="{grid}"><span>{esc(c.t("topic.col"))}</span>'
            + "".join(f'<span>{mk_head(c, m)}</span>' for m in mk) + '</div>')
    rows = []
    for name in T["rows"]:
        cells = ""
        for m in mk:
            ks = cand[name]["by_market"][m]["keywords"][:ga.TOPIC_KW]
            cells += ('<ul class="gm-mv">' + "".join(
                f'<li><span class="gm-mv-k">{esc(k)}</span><span class="gm-mv-v"><b>{mv(c, v)}</b></span></li>' for k, v in ks) + '</ul>'
                if ks else '<span class="gm-tc-none">—</span>')
        rows.append(f'<div class="gm-tc-r" style="{grid}"><span class="gm-tc-n">{esc(name)}</span>{cells}</div>')
    rest = rows[TOPIC_OPEN:]
    rows = "".join(rows[:TOPIC_OPEN]) + (
        f'<details class="gm-tc-more"><summary>{esc(c.t("topic.more", n=len(rest)))}</summary>{"".join(rest)}</details>' if rest else "")
    body = (f'<div class="gm-tc-dl">{keywords_csv(c)}</div><div class="gm-tc">{head}{rows}</div>'
            + how(c, esc(c.t("topic.how", kw=ga.TOPIC_KW, cover=round(ga.TOPIC_COVER_MIN * 100)))))
    return card(c.t("topic.title"), body, desc=c.t("topic.desc"))


def theme_card(c):
    """주제별 국가 비교 · 주제마다 결론 한 줄 + 국가별 내세운 말(다른 국가 몫과 함께) + 키워드(검색량 순) + 설명."""
    R = c.R
    notes = c.N.get("theme_notes") or {}
    cards = []
    row = lambda kv: f'<li><span class="gm-mv-k">{esc(kv[0])}</span><span class="gm-mv-v"><b>{mv(c, kv[1])}</b></span></li>'
    for i, th in enumerate(R["themes"]["selected"], 1):
        n = notes.get(th["name"]) if isinstance(notes.get(th["name"]), dict) else {}
        cols = ""
        for m in R["markets"]:
            d = th["by_market"][m]
            kws = d["keywords"]
            more = ""
            if len(kws) > KW_OPEN:
                more = (f'<details class="gm-ex-kmore"><summary>{esc(c.t("expr.kwMore", n=len(kws) - KW_OPEN))}</summary>'
                        f'<ul class="gm-mv">{"".join(row(kv) for kv in kws[KW_OPEN:])}</ul></details>')
            leads = ""
            for l in d.get("leads", []):
                if not l["pass"]:
                    continue
                oth = " · ".join(f'{esc(c.mk(o))} {num(ga.pct(v))}' for o, v in l["other_share"].items())
                leads += (f'<div class="gm-th-lead"><b>{esc(l["words"][0])}</b>'
                          + (f'<span class="gm-th-gl">{esc(l["gloss"])}</span>' if l["gloss"] else "")
                          + '<span class="gm-th-ls">'
                          + esc(c.t("theme.leadOwn", country=c.mk(m), theme=th["name"], pct="\x00")).replace("\x00", num(ga.pct(l["share"])))
                          + f' · {esc(c.t("theme.leadOther"))} {oth}</span></div>')
            cols += (f'<div class="gm-th-col"><div class="gm-th-colh">{mk_head(c, m)}'
                     f'<span class="gm-th-sum">{esc(c.t("theme.total", n=len(kws)))} <b>{mv(c, d["last12"])}</b></span></div>'
                     f'{leads}<ul class="gm-mv">{"".join(row(kv) for kv in kws[:KW_OPEN])}</ul>{more}</div>')
        cards.append(f'<div class="gm-th"><div class="gm-th-top"><span class="gm-th-no">{i}</span>'
                     f'<h4 class="gm-th-title">{ca.escape_with_strong(n.get("title") or th["name"])}</h4>'
                     f'<span class="gm-th-name">{esc(th["name"])}</span></div>'
                     f'<div class="gm-th-cols" style="grid-template-columns:repeat({len(R["markets"])},minmax(0,1fr))">{cols}</div>'
                     + (f'<p class="gm-th-text">{ca.escape_with_strong(n.get("text"))}</p>' if n.get("text") else "") + '</div>')
    out = "".join(cards)
    body = out + how(c, esc(c.t("theme.how", min=ga.MOVE_MIN, n=ga.THEME_SHOW, kw=KW_OPEN, ratio=ga.LEAD_RATIO, floor=round(ga.LEAD_MIN_SHARE * 100))))
    return card(c.t("theme.title"), body, desc=c.t("theme.desc"))


# ─────────────────────────────────────────
# 03 특징 표현과 단어
# ─────────────────────────────────────────

def expr_card(c):
    R = c.R
    notes = c.N.get("expr_note") or {}
    cols = ""
    for m in R["markets"]:
        sel = R["unique_expr"][m]["selected"]
        top_v = sel[0]["last12"] if sel else 0
        li, more = "", ""
        for i, x in enumerate(sel):
            kws = x["keywords"]
            row_kw = lambda kv: f'<span class="gm-ex-k"><span>{esc(kv[0])}</span><span>{mv(c, kv[1])}</span></span>'
            kl = "".join(row_kw(kv) for kv in kws[:KW_OPEN])
            if len(kws) > KW_OPEN:
                kl += (f'<details class="gm-ex-kmore"><summary>{esc(c.t("expr.kwMore", n=len(kws) - KW_OPEN))}</summary>'
                       + "".join(row_kw(kv) for kv in kws[KW_OPEN:]) + '</details>')
            w = max(3, round(x["last12"] / top_v * 100)) if top_v else 0
            row = (f'<li><span class="gm-br-n"><b>{esc(x["expr"])}</b>'
                   + (f'<span class="gm-ex-g">{esc(x["gloss"])}</span>' if x["gloss"] and x["gloss"] != x["expr"] else "")
                   + f'</span><span class="gm-br-v">{mv(c, x["last12"])}</span>'
                   f'<span class="gm-ex-bar"><i style="width:{w}%;background:{COL[m]}"></i></span>'
                   f'<div class="gm-ex-kw"><span class="gm-ex-kh">{esc(c.t("expr.kwHead", n=len(kws)))}</span>{kl}</div></li>')
            if i < EXPR_OPEN:
                li += row
            else:
                more += row
        if not sel:
            li = f'<li class="gm-muted">{esc(c.t("expr.none"))}</li>'
        cols += (f'<div class="gm-mv-col"><div class="gm-ex-top">{mk_head(c, m)}{note(notes.get(m) if sel else None)}'
                 + (f'<span class="gm-ex-unit">{esc(c.t("col.monthly"))}</span>' if sel else "")
                 + f'</div><ul class="gm-ex">{li}</ul>'
                 + (f'<details class="gm-ex-more"><summary>{esc(c.t("expr.more", n=len(sel) - EXPR_OPEN))}</summary><ul class="gm-ex">{more}</ul></details>' if more else "")
                 + '</div>')
    top = f'<p class="gm-fl-note">{ca.escape_with_strong(notes["top"])}</p>' if notes.get("top") else ""
    body = top + f'<div class="gm-exrows">{cols}</div>' + how(c, esc(c.t("expr.how", ratio=ga.EXPR_RATIO, min=ga.MOVE_MIN, open=EXPR_OPEN, kw=KW_OPEN, few=ga.EXPR_MIN)))
    return card(c.t("expr.title"), body, desc=c.t("expr.desc"))


def words_card(c):
    R = c.R
    cols, any_u = "", False
    for m in R["markets"]:
        W = R["blocks"][m]["words"]
        head = (f'<p class="gm-sub" style="color:{COL[m]}">{esc(c.mk(m))} '
                f'<span class="gm-muted" style="font-weight:400">· {c.t("words.count", n=num(format(W["words"], ",")), top=len(W["top"]))}</span></p>')
        if not W["top"]:
            cols += f'<div class="gm-contrib">{head}<p class="gm-muted">{esc(c.t("words.none"))}</p></div>'
            continue
        uq = {x["expr"].lower() for x in (R.get("unique_expr") or {}).get(m, {}).get("selected", [])}
        lists = ""
        for mode, rows_, key in (("vol", W["top"], "last12"), ("cnt", W["by_count"], "count")):
            mx = max(r[key] for r in rows_) or 1
            li = ""
            for r in rows_:
                u = r["word"] in uq
                any_u |= u
                val = ga.fmt_vol(ga.mavg(r[key]), c.lang) if key == "last12" else format(r[key], ",")
                li += (f'<li><i style="width:{r[key] / mx * 100:.1f}%;background:{COL[m]}"></i>'
                       f'<span class="gm-tp-w">{esc(r["word"])}{("<em>" + esc(c.t("words.mark")) + "</em>") if u else ""}</span>'
                       f'<span class="gm-tp-v">{num(val)}</span></li>')
            lists += f'<ul class="gm-tp-list gm-tp-{mode}">{li}</ul>'
        cols += f'<div class="gm-contrib">{head}{lists}</div>'
    body = ('<div class="gm-tp" data-mode="vol"><div class="gm-tp-toggle">'
            f'<button type="button" data-mode="vol" class="on">{esc(c.t("words.byVolume"))}</button>'
            f'<button type="button" data-mode="cnt">{esc(c.t("words.byCount"))}</button></div>'
            f'<div class="gm-grid">{cols}</div></div>'
            + how(c, esc(c.t("words.how", min=ga.MOVE_MIN)) + ((" " + esc(c.t("words.howMark"))) if any_u else "")))
    return card(c.t("words.title"), body, desc=c.t("words.desc"))


# ─────────────────────────────────────────
# 키워드 상세 · 부록
# ─────────────────────────────────────────

def csv_button(rows, fname, did, label):
    data = json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")
    return (f'<button type="button" class="gm-csv-btn" data-file="{esc(fname)}" data-src="{did}">{esc(label)}</button>'
            f'<script type="application/json" id="{did}">{data}</script>')


def cleaning_block(c):
    rows = ""
    for m in c.R["markets"]:
        b = c.R["blocks"][m]
        k = b["counts"]
        ex = ", ".join(esc(x) for x in b["unrelated_examples"])
        line = c.t("clean.line", related=num(format(k["related_list"], ",")), deduped=num(format(k["deduped"], ",")),
                   unrelated=num(format(k["unrelated"], ",")), vol=mv(c, k["unrelated_last12"]))
        rows += (f'<tr><td style="white-space:nowrap">{esc(c.mk(m))}</td><td style="text-align:left">{line}'
                 + (f'<div class="gm-def">{esc(c.t("clean.examples"))} · {ex}</div>' if ex else "") + '</td></tr>')
    return (f'<table class="gm-tbl"><tr><th style="white-space:nowrap">{esc(c.t("col.country"))}</th><th style="text-align:left">{esc(c.t("clean.col"))}</th></tr>{rows}</table>'
            f'<p class="gm-muted" style="margin-top:10px">{esc(c.t("clean.note"))}</p>')


def expr_csv_block(c):
    R = c.R
    U = R.get("unique_expr") or {}
    mk = R["markets"]
    rows = [["market", "expression", "gloss", "passed", "keywords", "last12_sum", "share"] + [f"other_share_{m}" for m in mk]]
    for m in mk:
        for x in U.get(m, {}).get("candidates", []):
            rows.append([m, x["expr"], x["gloss"], "yes" if x["pass"] else "no", x["count"], x["last12"], x["share"]]
                        + [x["other_share"].get(o, "") for o in mk])
    if len(rows) == 1:
        return ""
    return csv_button(rows, "global-market-expressions.csv", "gm-expr-data", c.t("exprCsv.btn", n=len(rows) - 1))


def method_block(c):
    R = c.R
    p = R["period"]
    items = [c.t("method.data", date=R.get("date", "")),
             c.t("method.period", a=p["last12"][0], b=p["last12"][1], c=p["prev12"][0], d=p["prev12"][1], n=len(R["months"])),
             c.t("method.engine"), c.t("method.target"), c.t("method.unit"), c.t("method.size"), c.t("method.related"),
             c.t("method.clean"), c.t("method.rule"), c.t("method.excluded"), c.t("method.countries")]
    return ('<ul class="gm-list">' + "".join(f"<li>{esc(x)}</li>" for x in items) + "</ul>"
            f'<p class="gm-source">Source: ListeningMind (Google search volume) · {esc(R["months"][0])}~{esc(R["months"][-1])}</p>')


# ─────────────────────────────────────────
# 조립
# ─────────────────────────────────────────

def render(args):
    lang = args.lang
    R = json.loads(Path(args.result).read_text(encoding="utf-8"))
    N = json.loads(Path(args.narrative).read_text(encoding="utf-8")) if args.narrative else {}
    if "unique_expr" not in R or "themes" not in R:
        raise SystemExit("❌ gm_result.json has not been through `global_aggregate.py enrich` yet")
    labels = json.loads((LABELS_DIR / f"{SLUG}.{lang}.json").read_text(encoding="utf-8"))
    c = Ctx(labels, lang, R, N)

    names = c.mks(R["markets"])
    total_kw = sum(R["blocks"][m]["counts"]["kept"] for m in R["markets"])
    p = R["period"]
    meta = c.t("cover.meta", date=R.get("date", ""), a=p["last12"][0], b=p["last12"][1],
               countries=len(R["markets"]), keywords=format(total_kw, ","))
    cover = ('<div class="dash-cover-block"><div class="dash-card"><div class="dash-cover-gradient">'
             f'<div class="dash-cover-eyebrow">{esc(c.t("report.title"))} · {esc(names)}</div>'
             f'<div class="dash-cover-title">{esc(c.t("report.title"))}</div>'
             f'<div class="dash-cover-category">{esc(R["subject"])}</div>'
             f'<div class="dash-cover-meta">{esc(meta)}</div></div>'
             f'<div class="mr-summary-box mr-summary-box--dash"><div class="mr-summary-box__title">{esc(ca.t(labels, "report.purpose.title"))}</div>'
             f'<p class="mr-summary-text">{esc(c.t("purpose.body", subject=R["subject"], countries=names))}</p>'
             + (f'<p class="mr-summary-text mr-overview">{ca.escape_with_strong(N.get("overview"))}</p>' if N.get("overview") else "")
             + '</div></div></div>')

    # 순서 · 규모 → 주제별 비교(성립할 때만) → 특징 표현과 단어 → 부록
    secs = [("size", c.t("sec.size"), c.t("sec.sizeSub"), size_card(c) + trends_card(c))]
    if ga.has_theme_section(R):
        secs.append(("theme", c.t("sec.theme"), c.t("sec.themeSub"),
                     (topic_card(c) if ga.has_topic_table(R) else "") + (theme_card(c) if R["themes"]["selected"] else "")))
    secs.append(("expr", c.t("sec.expr"), c.t("sec.exprSub"), (expr_card(c) if ga.has_expr_section(R) else "") + words_card(c)))
    ecsv = expr_csv_block(c)
    secs.append(("apx", c.t("sec.apx"), c.t("sec.apxSub"),
                 plain(c.t("clean.title"), cleaning_block(c))
                 + ("" if ga.has_topic_table(R) else plain(c.t("kw.title"), keywords_csv(c)))
                 + (plain(c.t("exprCsv.title"), ecsv) if ecsv else "") + plain(c.t("method.title"), method_block(c))))

    nav = ('<nav class="dash-tabs gm-nav" aria-label="sections"><div class="dash-tabs__inner">'
           + "".join(f'<a class="dash-tab{" active" if k == 0 else ""}" href="#s{k + 1}">{esc(t)}</a>' for k, (_, t, _, _) in enumerate(secs))
           + '</div></nav>')
    ins = c.N.get("insights") or []
    body = (card(ca.t(labels, "customerAnalysis.dash.actionsInsightsTitle"), insights_html(c), badge=str(len(ins))) if ins else "")
    body += "".join(
        f'<section class="gm-sec{" gm-sec--apx" if key == "apx" else ""}" id="s{k + 1}"><div class="gm-sec__head">'
        f'<span class="gm-sec__num">{k + 1:02d}</span><span class="gm-sec__title">{esc(t)}</span>'
        f'<span class="gm-sec__sub">{esc(sub)}</span></div>{b}</section>'
        for k, (key, t, sub, b) in enumerate(secs))
    anchor = {key: f"#s{k + 1}" for k, (key, _, _, _) in enumerate(secs)}
    body = re.sub(r'href="#SEC:([a-z]+)"', lambda mt: f'href="{anchor.get(mt.group(1), "#s1")}"', body)

    css = inline_styles(STYLES_DIR, SLUG, SKILL_STYLES)
    if LOCALE_FONT_OVERRIDE.get(lang):
        css += "\n\n/* === locale font override === */\n" + LOCALE_FONT_OVERRIDE[lang]
    blocks = {
        "{{LANG}}": HTML_LANG[lang], "{{FONT_HREF}}": FONT_HREF[lang],
        "{{REPORT_TITLE}}": esc(c.t("report.title")), "{{SUBJECT}}": esc(R["subject"]),
        "{{INLINED_CSS}}": css, "{{COVER}}": cover, "{{NAV}}": nav, "{{BODY}}": body, "{{INLINE_SCRIPT}}": PAGE_SCRIPT,
    }
    template = (TEMPLATES_DIR / f"{SLUG}.html").read_text(encoding="utf-8")
    pattern = re.compile("|".join(re.escape(k) for k in blocks))
    return pattern.sub(lambda mt: blocks[mt.group(0)], template)


def main():
    ap = argparse.ArgumentParser(description="Render the cross-country search comparison report.")
    ap.add_argument("--skill", required=True, choices=[SLUG])
    ap.add_argument("--result", required=True, help="gm_result.json (after `global_aggregate.py enrich`)")
    ap.add_argument("--narrative", help="gm_narrative.json (after `global_aggregate.py check`)")
    ap.add_argument("--lang", required=True, choices=list(REPORT_LANGS), help="report language")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    Path(args.out).write_text(render(args), encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
