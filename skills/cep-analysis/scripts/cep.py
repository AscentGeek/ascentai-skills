#!/usr/bin/env python3
"""cep.py · lm-cep-analysis (CEP 분석) 의 고유 코드.

이 스킬은 네 질문에 답한다 — 어떤 상황에서 찾나(q1) · 어느 상황의 수요가 큰가(q2) ·
무엇을 하려고 검색하나(q3) · 고를 때 무엇을 보고 무엇을 고민하나(q4).
새 계산은 없다. 형제 스킬 셋이 통째로 실려 있고(빌드가 borrowed/ 에 싣는다), 그 스킬들의 결과를
한 페이지로 조립한 뒤 맨 위에 요약(질문마다 한 문장)을 얹는다.

  merge-info   검색 클러스터 분석이 받은 검색량 파일들을 클러스터파인더 리포트가 읽는 한 파일로 합친다 (새 호출 없음)
  query-plan   연관 검색어 중 검색량을 아직 받지 않은 것만 추린다 (keyword_info 에 보낼 목록)
  query-merge  이미 받은 검색량 + 새로 받은 검색량 → 쿼리파인더 리포트가 읽는 lm_query.json
  digest       답 문장을 쓸 숫자를 글로 정리한다. 숫자는 전부 결과 파일에서 읽는다.
  inject       검색 클러스터 분석이 만든 report.html 에 요약을 얹고, 상황별 수요 · 검색 목적 · 기준을 그려 넣는다.

작업 폴더에서 읽는 파일

  plan.json · lm_keyword_info_*.json          검색 클러스터 분석 (바탕 페이지와 같은 데이터)
  cf/lm_cluster_result.json · cf/lm_groups.json   클러스터파인더 리포트의 집계 · 분석
  qf/lm_query_result.json · qf/lm_groups.json     쿼리파인더 리포트의 집계 · 분석
  answers.json                                LLM 이 쓴 질문별 답 한 문장
"""
from __future__ import annotations

import argparse
import csv
import io
import glob
import json
import re
import sys
from collections import Counter
from pathlib import Path

SKILL_VERSION = "__SKILL_VERSION__"
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2] / "_core" / "bundle")]     # zip 에서는 옆 파일, 리포에서는 _core
import pagekit as pk  # noqa: E402
from pagekit import esc, fmt, need, read, rich, write  # noqa: E402

LANGS = ("kr", "jp", "us")
ORDER = ("q1", "q2", "q3", "q4")       # 요약의 순서 = 아래 근거의 순서 (상황 → 수요 → 목적 → 기준)
EVIDENCE = {"q1": "mapsec", "q2": "cep-sit", "q3": "cep-int", "q4": "cep-kbf"}
KW_MAX = 1000                          # keyword_info 한 번에 보내는 상한 · 쿼리파인더 리포트의 상위 1,000 과 같다
INTENTS = ("informational", "navigational", "commercial", "transactional")


# ───────── 검색량 파일 나눠 쓰기 ─────────

def rows_of(path):
    d = read(path)
    d = d.get("data", d) if isinstance(d, dict) else d
    if isinstance(d, dict):
        d = d.get("results") or []
    return [r for r in d if isinstance(r, dict) and r.get("keyword")]


def cluster_info(wd):
    """검색 클러스터 분석이 받은 검색량 (lm_keyword_info_<n>.json · 다시 받은 _<n>r 포함)."""
    files = sorted(glob.glob(str(Path(wd) / "lm_keyword_info_*.json")))
    if not files:
        sys.exit("❌ lm_keyword_info_*.json 이 없습니다 · 검색 클러스터 분석의 Step 2 를 먼저 끝내세요")
    out = {}
    for f in files:
        for r in rows_of(f):
            out.setdefault(r["keyword"], r)
    return out


def cmd_merge_info(a):
    info = cluster_info(a.dir)
    write(a.out, {"data": list(info.values())})
    print(f"✓ {a.out} · 검색량 {len(info):,}건 (새 호출 없음)")


def kw_list(path):
    d = read(path)
    d = d.get("data", d) if isinstance(d, dict) else d
    return [k for k in d if isinstance(k, str)][:KW_MAX]


def cmd_query_plan(a):
    have, lst = cluster_info(a.dir), kw_list(a.list)
    miss = [k for k in lst if k not in have]
    Path(a.out).write_text(json.dumps({"keywords": miss, "gl": a.gl, "data_type": "all"}, ensure_ascii=False), encoding="utf-8")
    print(f"연관 검색어 {len(lst):,}개 · 검색량을 이미 받은 것 {len(lst) - len(miss):,}개 · keyword_info 로 보낼 것 {len(miss):,}개")
    if not miss:
        print("→ 보낼 것이 없습니다 · keyword_info 를 부르지 않고 query-merge 로 갑니다 (--new 생략)")


def cmd_query_merge(a):
    have, lst = cluster_info(a.dir), kw_list(a.list)
    for r in (rows_of(a.new) if a.new else []):
        have.setdefault(r["keyword"], r)
    rows = [have[k] for k in lst if k in have]
    if not rows:
        sys.exit("❌ 검색량이 있는 연관 검색어가 없습니다")
    write(a.out, {"data": rows})
    print(f"✓ {a.out} · {len(rows):,}건 (연관 검색어 {len(lst):,}개 중 검색량이 없는 것 {len(lst) - len(rows):,}개)")


# ───────── 자료 (digest 와 inject 가 같은 값을 쓴다) ─────────

def num(label):
    return int(re.sub(r"[^\d]", "", str(label)) or 0)


def letters(plan, cf):
    """클러스터파인더 리포트의 클러스터 글자 → 맵(검색 클러스터 분석)의 클러스터.

    두 스킬은 같은 데이터를 다른 순서로 이름 붙인다 (맵은 키워드 수, 리포트는 묶음 번호).
    화면에는 맵의 글자만 보여야 하므로, 묶음에 든 검색어가 맵의 어느 클러스터에 가장 많이 있는지로 잇는다."""
    where = dict(zip(plan["K"], plan["CL"]))
    votes = {}
    for p in list(csv.reader(io.StringIO(cf["csv"])))[1:]:      # 따옴표로 감싼 쉼표 든 검색어도 한 칸으로 읽는다
        if len(p) >= 3 and p[0] in where:
            votes.setdefault(p[2], Counter())[where[p[0]]] += 1
    out = {}
    for c, v in votes.items():
        idx = v.most_common(1)[0][0]
        if 0 <= idx < len(plan["clusters"]):
            out[c] = plan["clusters"][idx]
    return out


def facts(wd):
    wd = Path(wd)
    plan = need(read(wd / "plan.json"), ("K", "CL", "clusters", "keywordCount", "clusterCount"), "plan.json (scl.py plan)")
    cfr = need(read(wd / "cf" / "lm_cluster_result.json"), ("csv", "totalVolume"), "cf/lm_cluster_result.json (cluster_aggregate.py context)")
    cfg = need(read(wd / "cf" / "lm_groups.json"), ("groups",), "cf/lm_groups.json (cluster_aggregate.py groups)")
    qfr = need(read(wd / "qf" / "lm_query_result.json"), ("keywords", "totalVolume", "keywordCount"), "qf/lm_query_result.json (query_aggregate.py context)")
    qfg = need(read(wd / "qf" / "lm_groups.json"), ("groups",), "qf/lm_groups.json (query_aggregate.py groups)")
    L = letters(plan, cfr)

    def cl(c):
        m = L.get(c)
        return {"id": m["id"], "hub": m["hub"], "color": m.get("color") or "", "vol": m.get("vol") or 0, "n": m.get("n") or 0} if m else None

    def pct(v, total):
        return round(v / total * 100) if total else None      # 분모가 없으면 0% 가 아니라 값 없음

    def base(rows):
        """비중의 분모 · 묶음의 검색량을 더한 것과 같은 검색어 범위(집계기가 분석에 넘긴 목록)의 검색량 합.
        집계기의 totalVolume 은 받은 검색어 전체라 범위가 더 넓다 — 그것으로 나누면 분자와 분모가 어긋난다."""
        return sum(k.get("volume_avg") or 0 for k in rows)

    def overlap(groups, key):
        seen, dup = set(), False
        for g in groups:
            ids = {key(x) for x in g}
            dup = dup or bool(seen & ids)
            seen |= ids
        return dup

    cbase, qbase = base(cfr.get("keywords") or []), base(qfr["keywords"])

    sits = []
    for g in cfg["groups"]:
        need(g, ("name", "volumeLabel", "memberCount"), "cf/lm_groups.json 의 묶음")
        v = num(g["volumeLabel"])
        sits.append({"name": g["name"], "tag": g.get("stage") or "", "who": g.get("who") or "", "vol": v, "volLabel": g["volumeLabel"],
                     "count": g["memberCount"], "share": pct(v, cbase),
                     "clusters": [x for x in map(cl, g.get("clusterIds") or []) if x],
                     "evidence": [(e["kw"], e.get("volLabel") or "") for e in g.get("evidence") or []]})
    sits.sort(key=lambda s: -s["vol"])
    moves = []
    for f in cfg.get("flows") or []:
        chain = [x for x in (cl(p.get("cluster")) for p in f.get("pathDetail") or []) if x]
        if len(chain) >= 2:
            moves.append({"name": f.get("character") or "", "chain": chain, "text": f.get("insight") or ""})

    vol = {k["keyword"]: k.get("volume_avg") or 0 for k in qfr["keywords"]}
    purs = []
    for g in qfg["groups"]:
        need(g, ("name", "volumeLabel", "memberCount"), "qf/lm_groups.json 의 묶음")
        v = num(g["volumeLabel"])
        purs.append({"name": g["name"], "intent": g.get("stage") if g.get("stage") in INTENTS else "", "intentShare": g.get("stageShare") or "",
                     "who": g.get("who") or "", "vol": v, "volLabel": g["volumeLabel"], "count": g["memberCount"], "share": pct(v, qbase),
                     "evidence": [(e["kw"], e.get("volLabel") or "") for e in g.get("evidence") or []],
                     "kbf": [{"factor": k["factor"], "evidence": [(w, fmt(vol[w])) for w in k.get("evidence_keywords") or [] if w in vol]}
                             for k in g.get("kbf") or [] if k.get("factor")]})
    purs.sort(key=lambda p: -p["vol"])
    return {
        "seed": plan.get("seed") or qfr.get("seed") or "",
        "cluster": {"keywords": plan["keywordCount"], "clusters": plan["clusterCount"], "volume": cfr["totalVolume"]},
        "query": {"keywords": qfr["keywordCount"], "volume": qfr["totalVolume"]},
        "mapClusters": [{"id": c["id"], "hub": c["hub"], "n": c.get("n"), "vol": c.get("vol")} for c in plan["clusters"]],
        "situations": sits, "moves": moves, "purposes": purs,
        # 한 클러스터 · 한 검색어가 두 묶음에 들면 비중을 더할 수 없다 (합이 100% 를 넘는다)
        "sitOverlap": overlap([g.get("clusterIds") or [] for g in cfg["groups"]], lambda x: x),
        "purOverlap": overlap([g.get("members") or [] for g in qfg["groups"]], lambda x: x.get("kw") if isinstance(x, dict) else x),
        "hasKbf": any(k["evidence"] for p in purs for k in p["kbf"]),
    }


def digest_text(F):
    """답을 쓸 자료와 숫자 장부 · digest 와 inject 가 같은 함수를 불러 번호가 어긋나지 않는다."""
    N = pk.Refs()
    N.use("q1", "q2")
    share = lambda x: None if x["share"] is None else f"{x['share']}%"        # 분모가 없으면 번호도 붙지 않는다 (–)
    o = [f"# 답을 쓸 자료 · 시드 「{F['seed']}」", "",
         "묶음은 구글 연관 검색으로 이어진 검색어의 묶음이다. 「상황」 · 「검색 목적」은 그 묶음에 붙인 해석이고, 사람 수나 한 사람의 이동이 아니다.",
         f"함께 검색되는 묶음 · 검색어 {N(fmt(F['cluster']['keywords']))}개 · 클러스터 {N(F['cluster']['clusters'])}개 · 받은 검색어 전체의 월 검색량 합 {N(fmt(F['cluster']['volume']))} (비중의 분모는 이 값이 아니라 분석에 쓴 검색어의 합이다)",
         "두 자료는 검색어 범위가 달라 합계를 서로 비교하지 않는다.", "",
         "## q1 · q2 — 상황 (클러스터파인더 리포트의 묶음 · 큰 순서)",
         "비중 = 그 묶음에 든 검색어의 월 검색량 ÷ 분석에 쓴 검색어 전체의 월 검색량 (분자와 분모가 같은 검색어 범위다)."
         + (" 이 자료에서는 묶음끼리 겹친다 · 비중을 서로 더하지 않는다 (합이 100% 를 넘는다)." if F["sitOverlap"] else "")]
    for s in F["situations"]:
        o.append(f"- {s['name']} [{s['tag']}] · 월 검색량 {N(s['volLabel'], s['name'])} (분석한 검색어 전체의 {N(share(s), s['name'])}) · 검색어 {N(s['count'], s['name'])}개 · "
                 f"맵의 클러스터 {', '.join(c['id'] + ' ' + c['hub'] for c in s['clusters'])}")
        o.append(f"  대표 검색어: {', '.join(f'{k} {N(v, k)}' for k, v in s['evidence'][:6])}")
    if F["moves"]:
        o += ["", "이어진 묶음 (연관 검색으로 연결된 순서 · 사람이 옮겨 간 순서가 아니다)"]
        o += [f"- {m['name']}: {' → '.join(c['id'] + ' ' + c['hub'] for c in m['chain'])}" for m in F["moves"]]
    N.use("q3", "q4")
    o += ["", f"## q3 · q4 — 검색 목적과 기준 (쿼리파인더 리포트의 묶음 · 큰 순서 · 연관 검색어 {N(fmt(F['query']['keywords']))}개 · 받은 검색어 전체의 월 검색량 합 {N(fmt(F['query']['volume']))})"]
    for p in F["purposes"]:
        o.append(f"- {p['name']} [{p['intent']} {p['intentShare']}] · 월 검색량 {N(p['volLabel'], p['name'])} (분석한 연관 검색어 전체의 {N(share(p), p['name'])}) · 검색어 {N(p['count'], p['name'])}개")
        for k in p["kbf"]:
            o.append(f"  · {k['factor']}: {', '.join(f'{w} {N(v, w)}' for w, v in k['evidence'])}")
    if F["purOverlap"]:
        o += ["", "검색 목적 묶음끼리 검색어가 겹친다 · 비중을 서로 더하지 않는다."]
    if not F["hasKbf"]:
        o += ["", "고를 때 보는 기준의 근거 검색어가 없다 · q4 는 쓰지 않는다 (answers.json 에 q4 를 넣지 않는다 · 페이지에도 싣지 않는다)."]
    o += ["", "## 답 문장 규칙",
          f"- answers.json 에 {' · '.join(q for q in ORDER if q != 'q4' or F['hasKbf'])} 를 한 문장씩 쓴다. 리포트 언어로."] + pk.RULES + [
          "- q1 · q2 는 묶음 자료만, q3 · q4 는 연관 검색어 자료만 쓴다. 두 자료의 숫자를 한 문장에서 비교하지 않는다.",
          "- 「이동한다 · 넘어간다」처럼 사람의 움직임으로 쓰지 않는다. 「함께 검색된다 · 이어져 있다」로 쓴다.",
          "- 할 일 · 전략 제안은 쓰지 않는다. 무엇이 보이는지만 쓴다."]
    return "\n".join(o) + "\n", N


def cmd_digest(a):
    text, _ = digest_text(facts(a.dir))
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
        print(f"✓ {a.out}")
    else:
        print(text)


# ───────── inject · 검색 클러스터 분석이 만든 페이지에 요약과 세 절을 넣는다 ─────────

ANCHOR_TOP = '<div class="banner" id="banner" hidden></div>'     # scl.py 가 표지 다음에 두는 요소
BEFORE = '<section class="box col" id="kwsec"'                   # 세 절은 맵 · 페이지 안 분석 다음, 키워드 상세 앞에 둔다
SUM = "sum"                                                       # 검색 클러스터 분석의 절 하나에 요약과 마케팅 할 일이 함께 있다 · 요약만 가린다

CSS = pk.shape_css() + """
section.box [hidden]{display:none}
.sct[hidden]{display:none}
.cep-list{display:flex;flex-direction:column;gap:10px}
.cep-card{border:1px solid var(--line);border-radius:8px;padding:14px 16px;background:var(--bg);min-width:0}
.cep-card header{display:flex;align-items:baseline;flex-wrap:wrap;gap:10px;margin-bottom:8px}
.cep-card header b{font-size:15px}
.cep-tag{font-size:11.5px;font-weight:700;color:var(--accent);border:1px solid var(--accent);border-radius:4px;padding:1px 7px;white-space:nowrap}
.cep-bar{height:6px;border-radius:3px;background:var(--chip);overflow:hidden;margin:0 0 12px}
.cep-bar i{display:block;height:100%;border-radius:3px;background:var(--accent)}
.cep-card p{margin:0 0 12px;font-size:13.5px;line-height:1.6}
.cep-card h4{font-size:11px;font-weight:700;color:var(--muted);letter-spacing:.04em;margin:10px 0 5px}
.cep-cl{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--line);border-radius:7px;padding:4px 10px;font-size:12.5px;font-weight:600;background:var(--panel);white-space:nowrap}
.cep-cl i{width:9px;height:9px;border-radius:50%;flex:none}
.cep-cl em{font:600 11px var(--mono,ui-monospace,monospace);color:var(--muted);font-style:normal}
.cep-ar{color:var(--muted);font-size:12px}
.cep-moves{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:10px}
.cep-moves .cep-card p{margin:10px 0 0}
.cep-kbf{display:grid;grid-template-columns:minmax(180px,260px) 1fr;gap:0;border:1px solid var(--line);border-radius:8px;overflow:hidden;background:var(--bg)}
.cep-kbf>div{padding:11px 14px;border-top:1px solid var(--line);min-width:0}
.cep-kbf>div:nth-child(-n+2){border-top:0}
.cep-kbf .f{font-size:13.5px;font-weight:600;line-height:1.5}
@media (max-width:760px){.cep-kbf{grid-template-columns:1fr}.cep-kbf>div:nth-child(2){border-top:1px solid var(--line)}.cep-kbf .f{padding-bottom:2px}.cep-kbf .f+div{border-top:0;padding-top:2px}}
"""


def chips(pairs):
    return '<div class="pk-chips">' + "".join(pk.kw_chip(k, v) for k, v in pairs) + "</div>"


def cl_chip(c):
    return f'<span class="cep-cl"><i style="background:{esc(c["color"])}"></i><em>{esc(c["id"])}</em>{esc(c["hub"])}</span>'


def meta(T, x):
    return (f'<span class="pk-meta">{esc(T["vol"])} <b>{esc(x["volLabel"])}</b> · {esc(T["share"].format(n=x["share"]) if x["share"] is not None else "–")} · '
            f'{esc(T["kwCount"].format(n=fmt(x["count"])))}</span>')


def bar(x, top):
    return f'<div class="cep-bar"><i style="width:{max(2, round(x["vol"] / top * 100)) if top else 0}%"></i></div>'


def section(sid, title, body, fold):
    """바탕 페이지의 절과 같은 모양 (제목 줄 + 접기 버튼 + 본문) · 그 페이지의 접기 스크립트가 그대로 다룬다."""
    return pk.mark("cep", sid.replace("-", ""), (
        f'<section class="box col cep" id="{sid}" data-sec="{sid}"><div class="sh"><h2>{esc(title)}</h2>'
        f'<button type="button" class="ctog" data-sec="{sid}" aria-expanded="true">{fold}</button></div><div class="sb">{body}</div></section>'))


def situations_html(F, T):
    top = max((s["vol"] for s in F["situations"]), default=0)
    cards = "".join(
        f'<article class="cep-card"><header><span class="pk-num">{i:02d}</span><b>{esc(s["name"])}</b>'
        + (f'<span class="cep-tag">{esc(s["tag"])}</span>' if s["tag"] else "") + meta(T, s) + f'</header>{bar(s, top)}<p>{rich(s["who"])}</p>'
        + (f'<h4>{esc(T["sit.clusters"])}</h4><div class="pk-chips">{"".join(cl_chip(c) for c in s["clusters"])}</div>' if s["clusters"] else "")
        + (f'<h4>{esc(T["sit.keywords"])}</h4>{chips(s["evidence"])}' if s["evidence"] else "") + "</article>"
        for i, s in enumerate(F["situations"], 1))
    moves = "".join(
        f'<article class="cep-card"><header><b>{esc(m["name"])}</b></header><div class="pk-chips">'
        + '<span class="cep-ar">→</span>'.join(cl_chip(c) for c in m["chain"]) + f'</div><p>{rich(m["text"])}</p></article>' for m in F["moves"])
    return (f'<p class="pk-hint">{esc(T["sit.hint"])}{" " + esc(T["overlap"]) if F["sitOverlap"] else ""}</p><div class="cep-list">{cards}</div>'
            + (f'<h3 class="pk-h">{esc(T["sit.moves"])}</h3><p class="pk-hint">{esc(T["sit.movesHint"])}</p><div class="cep-moves">{moves}</div>' if moves else ""))


def purposes_html(F, T):
    top = max((p["vol"] for p in F["purposes"]), default=0)
    cards = "".join(
        f'<article class="cep-card"><header><span class="pk-num">{i:02d}</span><b>{esc(p["name"])}</b>'
        + (f'<span class="cep-tag">{esc(T["customerAnalysis.stage." + p["intent"]])} {esc(p["intentShare"])}</span>' if p["intent"] else "")
        + meta(T, p) + f'</header>{bar(p, top)}<p>{rich(p["who"])}</p>'
        + (f'<h4>{esc(T["sit.keywords"])}</h4>{chips(p["evidence"])}' if p["evidence"] else "") + "</article>"
        for i, p in enumerate(F["purposes"], 1))
    return f'<p class="pk-hint">{esc(T["int.hint"])}</p><div class="cep-list">{cards}</div>'


def kbf_html(F, T):
    out = [f'<p class="pk-hint">{esc(T["kbf.hint"])}</p>']
    for p in F["purposes"]:
        rows = [k for k in p["kbf"] if k["evidence"]]
        if rows:
            out.append(f'<h3 class="pk-h">{esc(p["name"])}</h3><div class="cep-kbf">'
                       + "".join(f'<div class="f">{esc(k["factor"])}</div><div>{chips(k["evidence"])}</div>' for k in rows) + "</div>")
    return "".join(out) if len(out) > 1 else ""


COVER = (  # (찾는 곳, 바꿀 글) · 표지를 이 스킬의 이름과 목적으로 바꾼다. 시드 · 시장 · 수집일은 그대로 둔다
    (r'(<div class="dash-eyebrow">)[^<·]*', "page.eyebrow", " "),
    (r'(<div class="dash-title">)[^<]*', "page.title", ""),
    (r'(<div class="dash-purpose"><b>[^<]*</b><p>)[^<]*', "page.purpose", ""),
    (r'(<title>)[^<·]*', "page.eyebrow", " "),
    (r'(<section class="box col" id="mapsec" data-sec="map"><div class="sh"><h2>)[^<]*', "map", ""),
    (r'(<button type="button" class="sct" data-sec="map"[^>]*>)[^<]*', "map", ""),
)


def cmd_inject(a):
    T = read(HERE.parent / "labels" / f"cep-analysis.{a.lang}.json")
    F = facts(a.dir)
    ans = read(a.answers)
    todo = [q for q in ORDER if q != "q4" or F["hasKbf"]]        # 기준의 근거 검색어가 없으면 q4 는 묻지도 싣지도 않는다
    if not F["hasKbf"] and str(ans.get("q4") or "").strip():
        sys.exit("❌ q4 의 근거(기준이 드러난 검색어)가 자료에 없습니다 · answers.json 에서 q4 를 빼세요")
    miss = [q for q in todo if not str(ans.get(q) or "").strip()]
    if miss:
        sys.exit(f"❌ 답 문장이 없습니다: {', '.join(miss)} · answers.json 에 질문마다 한 문장을 쓰세요")
    ans = pk.fill_answers(todo, ans, digest_text(F)[1])                     # 번호를 숫자로 · 숫자는 코드가 채운다
    if ans is None:
        sys.exit("❌ 페이지를 고치지 않았습니다 · 위 답 문장을 자료(digest)의 번호로 고친 뒤 다시 돌리세요")
    page = pk.unmark(Path(a.page).read_text(encoding="utf-8"), "cep")       # 다시 돌려도 한 번만 들어가게
    for anchor in (ANCHOR_TOP, "</head>", BEFORE):
        if page.count(anchor) != 1:
            sys.exit(f"❌ 페이지에서 끼워 넣을 자리를 찾지 못했습니다 ({anchor}) · 빌려 온 스킬의 페이지 구조가 바뀌었는지 확인하세요")
    m = re.search(r'<button type="button" class="ctog"[^>]*>(.*?)</button>', page, flags=re.S)
    if not m:
        sys.exit("❌ 접기 버튼을 찾지 못했습니다 · 빌려 온 스킬의 페이지 구조가 바뀌었는지 확인하세요")
    fold = m.group(1)

    # ① 기존 요약은 가리고(맨 위 요약과 겹친다) 마케팅 할 일은 남긴다 · 그 절의 제목을 할 일의 제목으로 바꾼다.
    #    지우지 않는 것은 그 페이지의 스크립트와 검사가 이 절을 찾기 때문이다. 할 일이 없는 페이지면 절을 통째로 가린다.
    sec_re = rf'<section class="box col" data-sec="{SUM}"(?: hidden)?>.*?</section>'
    btn_re = rf'<button type="button" class="sct" data-sec="{SUM}"[^>]*>[^<]*</button>'
    ms, mb = re.search(sec_re, page, flags=re.S), re.search(btn_re, page)
    if not ms or not mb:
        sys.exit("❌ 기존 요약 절을 찾지 못했습니다 · 빌려 온 스킬의 페이지 구조가 바뀌었는지 확인하세요")
    sec, sbtn = ms.group(0), mb.group(0)
    page = page.replace(sec, "").replace(sbtn, "")
    acts = re.search(r'<h2 style="margin-top:14px"(?: hidden)?>([^<]*)</h2><div class="acts">', sec)
    if acts:
        title = acts.group(1)
        sec = re.sub(rf'^<section class="box col" data-sec="{SUM}"(?: hidden)?>', f'<section class="box col" data-sec="{SUM}">', sec)
        if 'class="cep-old"' not in sec:        # 기존 제목과 요약 글은 가린 묶음에 넣어 둔다 (그 스킬의 페이지 검사가 이 제목을 찾는다)
            head = re.search(r'<div class="sh">(<h2>[^<]*</h2>)', sec)
            body = re.search(r'<div class="sb">(<p style="margin:0">.*?</p>)', sec, flags=re.S)
            if not head or not body:
                sys.exit("❌ 기존 요약 절의 모양이 다릅니다 · 빌려 온 스킬의 페이지 구조가 바뀌었는지 확인하세요")
            sec = sec.replace(body.group(1), f'<div class="cep-old" hidden>{head.group(1)}{body.group(1)}</div>', 1)
        sec = re.sub(r'(<div class="sh">)<h2[^>]*>[^<]*</h2>', lambda mm: mm.group(1) + f'<h2 class="cep-t">{title}</h2>', sec, count=1)
        sec = re.sub(r'<h2 style="margin-top:14px"(?: hidden)?>', '<h2 style="margin-top:14px" hidden>', sec, count=1)
        sbtn = re.sub(r"( hidden)?( aria-pressed=\"[a-z]+\")?>[^<]*</button>$", lambda mm: (mm.group(2) or "") + ">" + title + "</button>", sbtn)
    else:
        sec = re.sub(rf'^<section class="box col" data-sec="{SUM}"(?: hidden)?>', f'<section class="box col" data-sec="{SUM}" hidden>', sec)
        sbtn = re.sub(rf'^(<button type="button" class="sct" data-sec="{SUM}")(?: hidden)?', r"\1 hidden", sbtn)

    # ② 세 절 · 클러스터파인더 리포트와 쿼리파인더 리포트의 계산 · 분석 글을 이 페이지의 모양으로 그린다
    parts = [("cep-sit", T["sit"], situations_html(F, T)), ("cep-int", T["int"], purposes_html(F, T)), ("cep-kbf", T["kbf"], kbf_html(F, T))]
    parts = [p for p in parts if p[2]]
    page = page.replace(BEFORE, "".join(section(s, t, b, fold) for s, t, b in parts) + sec + BEFORE)      # 할 일은 근거 절들 다음에

    # ③ 맨 위 요약
    rows = [(T[q + ".title"], ans[q], EVIDENCE[q] if EVIDENCE[q] in ("mapsec", *[p[0] for p in parts]) else "mapsec") for q in todo]
    top = section("cep-ans", T["summary"], pk.answer_list(rows, T["evidence"]) + f'<p class="pk-basis">{esc(" ".join(T["limits"]))}</p>', fold)
    page = page.replace(ANCHOR_TOP, top + ANCHOR_TOP)

    # ④ 섹션 막대에 새 절의 단추를 넣는다
    def btn(sid, title):
        return f'<button type="button" class="sct" data-sec="{sid}" aria-pressed="true">{esc(title)}</button>'
    for at, items in (('<button type="button" class="sct" data-sec="map"', [("cep-ans", T["summary"])]),
                      ('<button type="button" class="sct" data-sec="kw"', [(s, t) for s, t, _ in parts])):
        if page.count(at) != 1:
            sys.exit(f"❌ 섹션 막대에서 자리를 찾지 못했습니다 ({at}) · 빌려 온 스킬의 페이지 구조가 바뀌었는지 확인하세요")
        page = page.replace(at, pk.mark("cep", "nav" + items[0][0].replace("-", ""), "".join(btn(s, t) for s, t in items)) + (sbtn if "kw" in at else "") + at)

    # ⑤ 표지 · 색
    for pat, key, tail in COVER:
        page, n = re.subn(pat, lambda mm: mm.group(1) + esc(T[key]) + tail, page, count=1)
        if n != 1:
            sys.exit(f"❌ 표지에서 바꿀 자리를 찾지 못했습니다 ({key}) · 빌려 온 스킬의 페이지 구조가 바뀌었는지 확인하세요")
    page = re.sub(r"lm-search-cluster v[\w.]+", f"lm-cep-analysis v{SKILL_VERSION}", page)      # 꼬리말 · 이 페이지를 만든 스킬
    page = page.replace("</head>", pk.mark("cep", "css", f'<style id="cep-css">{CSS}</style>') + "</head>")
    Path(a.page).write_text(page, encoding="utf-8")
    print(f"✓ {a.page} · 요약 {len(todo)}개 · 넣은 절 {len(parts)}개 ({' · '.join(t for _, t, _ in parts)}) · {'가린 것 · 기존 요약 (마케팅 할 일은 보임)' if acts else '가린 절 1개 (요약 · 할 일 없음)'}")


def cmd_check(a):
    """조립한 페이지 검사 · 넣은 절이 한 번씩 있는지, 답에 번호가 남지 않았는지, 꼬리말이 이 스킬인지."""
    page = Path(a.page).read_text(encoding="utf-8")
    F = facts(a.dir)
    want = ["cep-ans", "cep-sit", "cep-int"] + (["cep-kbf"] if F["hasKbf"] else [])
    answers = 4 if F["hasKbf"] else 3
    bad = []
    for sid in want:
        n = len(re.findall(rf'<section[^>]*data-sec="{sid}"', page))
        if n != 1:
            bad.append(f"절 {sid} 이 {n}번 있습니다 (1번이어야 합니다)")
        if not re.search(rf'<button type="button" class="sct" data-sec="{sid}"', page):
            bad.append(f"섹션 막대에 {sid} 단추가 없습니다")
    top = re.search(r'<section[^>]*data-sec="cep-ans".*?</section>', page, flags=re.S)
    if top:
        n = len(re.findall(r"<li", top.group(0)))
        if n != answers:
            bad.append(f"요약의 답이 {n}개입니다 ({answers}개여야 합니다)")
        if re.search(r"\{n\d+\}", top.group(0)):
            bad.append("요약에 채워지지 않은 번호({n…})가 남았습니다")
    if not F["hasKbf"] and re.search(r'<section[^>]*data-sec="cep-kbf"', page):
        bad.append("기준의 근거가 없는데 기준 절이 있습니다")
    if "lm-search-cluster v" in page:
        bad.append("꼬리말이 lm-search-cluster 로 남았습니다")
    if bad:
        sys.exit("❌ " + "\n❌ ".join(bad))
    print(f"✓ 통과 · 넣은 절 {len(want)}개 · 답 {answers}개")


# ───────── main ─────────

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = ap.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("merge-info", help="검색 클러스터 분석의 검색량 파일들 → 클러스터파인더 리포트가 읽는 한 파일")
    x.add_argument("--dir", required=True); x.add_argument("--out", required=True)
    x = s.add_parser("query-plan", help="연관 검색어 중 검색량을 아직 받지 않은 것 → keyword_info 파라미터 파일")
    x.add_argument("--dir", required=True); x.add_argument("--list", required=True); x.add_argument("--gl", required=True, choices=LANGS)
    x.add_argument("--out", required=True)
    x = s.add_parser("query-merge", help="이미 받은 검색량 + 새로 받은 검색량 → lm_query.json")
    x.add_argument("--dir", required=True); x.add_argument("--list", required=True); x.add_argument("--new"); x.add_argument("--out", required=True)
    x = s.add_parser("digest", help="답을 쓸 자료를 글로 정리")
    x.add_argument("--dir", required=True); x.add_argument("--out")
    x = s.add_parser("inject", help="검색 클러스터 분석이 만든 페이지에 요약과 세 절을 넣는다")
    x.add_argument("--page", required=True, help="검색 클러스터 분석이 만든 report.html (그 자리에서 고친다)")
    x.add_argument("--dir", required=True); x.add_argument("--answers", required=True)
    x.add_argument("--lang", default="kr", choices=LANGS)
    x = s.add_parser("check", help="조립한 페이지 검사")
    x.add_argument("--page", required=True); x.add_argument("--dir", required=True)
    a = ap.parse_args()
    {"check": cmd_check, "merge-info": cmd_merge_info, "query-plan": cmd_query_plan, "query-merge": cmd_query_merge,
     "digest": cmd_digest, "inject": cmd_inject}[a.cmd](a)


if __name__ == "__main__":
    main()
