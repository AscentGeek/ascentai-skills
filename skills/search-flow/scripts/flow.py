#!/usr/bin/env python3
"""flow.py · lm-search-flow (검색 흐름 확인) 의 고유 코드.

이 스킬은 「검색 경로를 알고 싶다」의 세 질문에 답한다 — 앞뒤로 무엇이 이어지나(q1) ·
과거와 지금 무엇이 달라졌나(q3) · 브랜드 없는 검색이 어느 브랜드로 이어지나(q2).
화면은 새로 만들지 않는다. 형제 스킬 셋이 통째로 실려 있고(빌드가 borrowed/ 에 싣는다),
그 스킬들이 만든 결과를 한 페이지로 조립한 뒤 맨 위에 **질문에 대한 답**을 얹는다.

  keywords   시드 뒤에 나오는 검색어 목록 (브랜드 목록을 만들 때 본다)
  brands     브랜드에 닿는 길 세기 (q2). 규칙은 lm-brand-strategy 의 경로 검증 규칙과 같다
             (경로 수가 아니라 길을 센다). 그 스킬의 계산은 analyze.py 안에 시장 분석과 묶여 있어
             따로 실행할 수 없다.
  digest     답 문장을 쓸 숫자를 글로 정리한다. 숫자는 전부 결과 파일에서 읽는다.
  inject     검색 맥락 비교가 만든 report.html 에 답 상자를 얹고, 패스파인더 리포트의 검색 여정을 넣는다.

작업 폴더에서 읽는 파일 · 있는 만큼 답한다.

  plan.json     검색 맥락 비교(시점 비교)의 결과   → q3
  plan_q1.json  검색 맥락 분석의 sc.py plan 결과   → q1
  q2.json       flow.py brands 결과              → q2
  answers.json  LLM 이 쓴 질문별 답 한 문장
"""
from __future__ import annotations

import argparse
import html
import importlib.util
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

SKILL_VERSION = "__SKILL_VERSION__"
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2] / "_core" / "bundle")]     # zip 에서는 옆 파일, 리포에서는 _core
import pagekit as pk  # noqa: E402
from pagekit import esc, fmt, need, read, rich, write  # noqa: E402,F401
LANGS = ("kr", "jp", "us")
ORDER = ("q1", "q2", "q3")      # 답 상자의 순서 = 아래 근거의 순서 (검색 여정 → 과거와의 비교)
TOP = 10          # 질문마다 읽는 행 수
HOPS = 3          # 브랜드마다 보이는 넘어가는 지점 수


# ───────── 검색어 매칭 (lm-brand-strategy 의 brand_of 규칙에 낱말 경계를 더했다) ─────────

def matcher(spec):
    """{이름: [별칭…]} 또는 {이름: {aliases, exclude, require, word_start}} → 검색어가 속한 이름 목록을 돌려주는 함수.
    별칭이 검색어에 들어 있으면 그 이름이다. exclude 가 들어 있으면 뺀다. require 가 있으면 그중 하나가 있어야 한다."""
    groups = {}
    for name, v in spec.items():
        v = {"aliases": v} if isinstance(v, list) else dict(v)
        v["aliases"] = [a.lower() for a in (v.get("aliases") or [name])]
        v["exclude"] = [x.lower() for x in v.get("exclude") or []]
        v["require"] = [x.lower() for x in v.get("require") or []]
        short = [a for a in v["aliases"] if len(a.strip()) < 2]
        if short:
            sys.exit(f"❌ brands.json · 「{name}」의 별칭 {short} 이 한 글자입니다 · 다른 검색어에 걸리니 두 글자 이상으로 쓰세요")
        groups[name] = v

    def hit(a, t):
        """별칭이 검색어에 들어 있나. 영문 · 숫자 별칭은 낱말로 떨어져 있을 때만 (「lg」가 「lgbt」에 걸리지 않게),
        두 글자 별칭은 낱말의 맨 앞일 때만 맞다고 본다 (「모슈」가 「…모슈…」 한가운데에 걸리지 않게)."""
        a = a.strip()
        if a.isascii():
            return re.search(r"(?<![a-z0-9])" + re.escape(a) + r"(?![a-z0-9])", t) is not None
        if len(a) == 2:
            return re.search(r"(^|\s)" + re.escape(a), t) is not None
        return a in t

    def of(k):
        t = " " + k.lower() + " "
        out = []
        for name, v in groups.items():
            if v.get("word_start"):
                ok = any(re.search(r"(^|\s)" + re.escape(a.strip()), t) for a in v["aliases"])
            else:
                ok = any(hit(a, t) for a in v["aliases"])
            if not ok or any(x in t for x in v["exclude"]):
                continue
            if v["require"] and not any(x in t for x in v["require"]):
                continue
            out.append(name)
        return out
    return of


def resolve_seed(paths, seed):
    """띄어쓰기·대소문자만 다른 표기면 경로 데이터의 표기로 맞춘다 (sc.py plan 과 같은 방식)."""
    if any(seed in p for p in paths):
        return seed
    norm = lambda k: re.sub(r"\s+", "", k).lower()
    alt = Counter(k for p in paths for k in p if norm(k) == norm(seed))
    if alt:
        s2 = alt.most_common(1)[0][0]
        print(f"⚠ 경로 데이터의 시드 표기는 「{s2}」입니다 · 이 표기로 셉니다 (입력 「{seed}」)")
        return s2
    sys.exit(f"❌ 「{seed}」를 지나는 경로가 없습니다.")


def top_hops(counter, n=HOPS):
    return [[a, z, c] for (a, z), c in sorted(counter.items(), key=lambda x: (-x[1], x[0]))[:n]]


# ───────── brands · Q2 논브랜드 검색에서 어느 브랜드로 이어지나 ─────────

def cmd_brands(a):
    sc = borrowed("search-context", "sc")
    paths = sc.load_paths(a.paths)
    seed = resolve_seed(paths, a.seed)
    spec = read(a.brands)
    of = matcher(spec)
    if of(seed):
        sys.exit(f"❌ 「{seed}」에 브랜드 이름이 들어 있습니다 · 이 계산은 브랜드 없는 검색어에서 출발합니다.")
    out = [p for p in paths if seed in p and p.index(seed) < len(p) - 1]   # 시드 뒤로 검색이 이어지는 경로
    routes, hits, hop = defaultdict(set), Counter(), defaultdict(Counter)
    reach = 0
    for p in out:
        st = p.index(seed)
        for j in range(st + 1, len(p)):
            bs = of(p[j])
            if bs:
                b = bs[0]
                routes[b].add(tuple(p[st:j + 1]))      # 길 · 브랜드에 처음 닿기까지의 순서
                hits[b] += 1
                hop[b][(p[j - 1], p[j])] += 1           # 넘어가는 지점 · 직전 검색어 → 브랜드 검색어
                reach += 1
                break
    rows = [{"brand": b, "routes": len(routes[b]), "paths": hits[b], "hops": top_hops(hop[b]),
             "own": b == a.own} for b in spec]
    rows.sort(key=lambda r: (-r["routes"], -r["paths"], r["brand"]))
    res = {"seed": seed, "gl": a.gl, "own": a.own, "total": len(paths), "out": len(out), "reach": reach,
           "brands": rows, "aliases": {b: (v if isinstance(v, list) else v.get("aliases") or [b]) for b, v in spec.items()}}
    write(a.out, res)
    print(f"✓ 「{seed}」 · 받은 경로 {len(paths)}개 · 시드에서 출발 {len(out)}개 · 브랜드에 닿음 {reach}개 → {a.out}")
    for r in rows:
        print(f"  {r['brand']}\t길 {r['routes']} · 경로 {r['paths']}")


# ───────── 질문별 자료 (digest 와 render 가 같은 값을 쓴다) ─────────

def chains(node, n=5):
    """경로 트리에서 두 단계 흐름(시드 다음 → 그다음)을 경로 수가 큰 순서로."""
    rows = [(c1["k"], c2["k"], c2["n"]) for c1 in node.get("c") or [] for c2 in c1.get("c") or []]
    return sorted(rows, key=lambda r: (-r[2], r[0], r[1]))[:n]


def facts(wd):
    """작업 폴더의 결과 파일을 읽어 질문별로 쓸 값만 추린다."""
    wd = Path(wd)
    F = {}
    f = wd / "plan_q1.json"
    if f.exists():
        p = need(read(f), ("seed", "paths", "next", "prev", "tree", "volumes", "seedVolume", "pathCount", "gl", "date"), "plan_q1.json (sc.py plan)")
        seed, vol = p["seed"], p["volumes"]
        out = sum(1 for q in p["paths"] if q.index(seed) < len(q) - 1)
        inn = sum(1 for q in p["paths"] if q.index(seed) > 0)
        F["q1"] = dict(seed=seed, gl=p["gl"], date=p["date"], n=p["pathCount"], out=out, inn=inn, seedVolume=p["seedVolume"], vol=vol,
                       next=[[k, c, vol.get(k)] for k, c in p["next"][:TOP]],
                       prev=[[k, c, vol.get(k)] for k, c in p["prev"][:TOP]],      # 검색량이 없으면 0 이 아니라 값 없음(–)
                       chains=chains(p["tree"]["R"]))
    f = wd / "plan.json"
    if f.exists():
        cc = borrowed("context-comparison", "cc")
        p = need(read(f), ("mode", "period", "A", "B", "changes", "similar", "diff", "gl", "date", "volumes"), "plan.json (cc.py plan)")
        if p["mode"] != "time":
            sys.exit("❌ plan.json 은 시점 비교(--mode time) 결과여야 합니다.")
        A, B = p["A"], p["B"]
        seed = B["seed"]

        def branches(side):
            rows = []
            for c in p["changes"]:
                for it in c[side]:
                    if not it.get("nm"):
                        rows.append({"path": cc.seq_of(seed, c, it["k"], side="A" if side == "a" else "B"),
                                     "k": it["k"], "vol": it.get("vol", 0), "dir": c["dir"]})
            return sorted(rows, key=lambda r: (-r["vol"], r["k"]))[:5]

        def moves(rows):
            rows = [r for r in rows if not r.get("nm") and r["na"] != r["nb"]]
            return [[r["k"], r["na"], r["nb"], r.get("vb") or r.get("va") or 0]
                    for r in sorted(rows, key=lambda r: (-abs(r["nb"] - r["na"]), r["k"]))[:8]]
        kept = [{"path": ([seed] + s["pathB"]) if s["dir"] == "after" else (list(reversed(s["pathB"])) + [seed]),
                 "va": s.get("va", 0), "vb": s.get("vb", 0)} for s in p["similar"] if s.get("kind") != "kw"][:3]
        F["q3"] = dict(seed=seed, gl=p["gl"], date=p["date"], period=p["period"], nA=A["pathCount"], nB=B["pathCount"],
                       new=branches("b"), gone=branches("a"), kept=kept, vol=p["volumes"],
                       next=moves(p["diff"]["next"]), prev=moves(p["diff"]["prev"]))
    f = wd / "q2.json"
    if f.exists():
        F["q2"] = need(read(f), ("seed", "out", "reach", "brands", "total"), "q2.json")
    return F


def arrow(seq):
    return " → ".join(seq)


def digest_text(F):
    """답을 쓸 자료와 숫자 장부 · digest 와 inject 가 같은 함수를 불러 번호가 어긋나지 않는다."""
    N = pk.Refs()
    L = ["# 검색 흐름 확인 · 답을 쓸 자료", "",
         "경로는 연관 검색으로 이어진 검색어의 순서이고 표본이다(받은 경로 수가 전부). 한 사람이 실제로 검색한 순서가 아니다.",
         "흐름의 크기 · 사람 수 · 전환 · 이탈은 이 데이터에 없다. 「넘어간다 · 이탈한다 · 전환한다」 대신 「이어진다 · 갈린다」로 쓴다.", ""]
    if "q1" in F:
        d = F["q1"]
        N.use("q1")
        L += [f"## q1 · 「{d['seed']}」 앞뒤로 무엇이 이어지나",
              f"경로 {N(d['n'])}개 · 시드에서 출발 {N(d['out'])}개 · 시드로 도착 {N(d['inn'])}개 · 시드 월 검색량 {N(fmt(d['seedVolume']), d['seed'])}",
              "직후 검색어 (경로 수 · 월 검색량): " + " / ".join(f"{k} ({N(c, k)} · {N(fmt(v), k)})" for k, c, v in d["next"]),
              "직전 검색어 (경로 수 · 월 검색량): " + " / ".join(f"{k} ({N(c, k)} · {N(fmt(v), k)})" for k, c, v in d["prev"]),
              "이어지는 흐름 (경로 수): " + " / ".join(f"{d['seed']} → {x} → {y} ({N(n)})" for x, y, n in d["chains"]), ""]
    if "q3" in F:
        d = F["q3"]
        N.use("q3")
        L += [f"## q3 · 「{d['seed']}」 {d['period']} 전과 지금",
              "두 시점은 각각 한 번 받은 표본이고 서로 일부만 겹친다. 그래서 경로 수의 늘고 줄음은 표본이 바뀐 탓일 수 있다.",
              "경로 수를 비교하지 않는다 · 어느 갈래가 지금만 있고 어느 갈래가 예전에만 있었는지만 말한다 (번호는 그 갈래의 월 검색량).",
              "지금만 있는 갈래 (월 검색량): " + (" / ".join(f"{arrow(r['path'])} ({N(fmt(r['vol']))})" for r in d["new"]) or "없음"),
              "예전에만 있던 갈래 (월 검색량): " + (" / ".join(f"{arrow(r['path'])} ({N(fmt(r['vol']))})" for r in d["gone"]) or "없음"),
              "그대로인 흐름: " + (" / ".join(arrow(r["path"]) for r in d["kept"]) or "없음"),
              "직후 검색어 가운데 한 시점에만 보이는 것: " + (" / ".join(k for k, x, y, _ in d["next"] if not x or not y) or "없음"),
              "직전 검색어 가운데 한 시점에만 보이는 것: " + (" / ".join(k for k, x, y, _ in d["prev"] if not x or not y) or "없음"), ""]
    if "q2" in F:
        d = F["q2"]
        N.use("q2")
        L += [f"## q2 · 「{d['seed']}」에서 어느 브랜드로 이어지나",
              f"시드에서 출발하는 경로 {N(d['out'])}개 중 브랜드에 닿는 경로 {N(d['reach'])}개",
              "길 = 브랜드에 처음 닿기까지의 순서가 서로 다른 경로 수. 사람 수나 비율이 아니다. 길 수가 큰 순서로 해석한다."]
        for r in d["brands"]:
            hops = " / ".join(f"{x} → {y} ({N(n)})" for x, y, n in r["hops"])
            L.append(f"- {r['brand']}{' (자사)' if r.get('own') else ''}: 길 {N(r['routes'], r['brand'])} · 경로 {N(r['paths'], r['brand'])}" + (f" · 브랜드로 이어지는 지점: {hops}" if hops else ""))
        L.append("")
    L += ["## 답 문장 규칙", "- answers.json 에 질문마다 한 문장을 쓴다. 리포트 언어로."] + pk.RULES
    return "\n".join(L), N


def cmd_digest(a):
    F = facts(a.dir)
    if not F:
        sys.exit("❌ 결과 파일이 없습니다 · plan.json · plan_q1.json · q2.json 중 하나는 있어야 합니다.")
    text, _ = digest_text(F)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
    print(text)
    print("답을 쓸 질문: " + " ".join(k for k in ORDER if k in F))


# ───────── inject · 기존 스킬이 만든 페이지에 답을 얹는다 ─────────
#
# 본문(경로 맵 · 비교 맵 · 요약 · 할 일 · 페이지 안 분석)은 빌려 온 스킬의 페이지 그대로다. 여기서는
#   ① 표지 바로 아래에 「질문에 대한 답」 상자를,
#   ② 본문 끝에 그 스킬이 답하지 않는 질문의 절(직전 반복 검색어 · 브랜드로 가는 길 · A→B)을
# 끼워 넣는다. 색은 그 페이지의 CSS 변수를 그대로 써서 밝은·어두운 화면 모두에 맞는다.

ANCHOR_TOP = '<div class="banner" id="banner" hidden></div>'     # sc.py · cc.py 가 표지 다음에 두는 요소
EVIDENCE = "mapsec"        # 답의 근거는 빌려 온 페이지의 경로 맵이다

# 색은 빌려 온 페이지(원본 스킬)의 색 변수를 그대로 쓴다 · 여기서는 섹션 모양과 이 스킬이 넣는 부품만 정한다.
# 너비는 다른 통합 스킬과 같게 1280px 로 맞춘다 (원본은 맵 둘을 나란히 놓으려고 1600px).
CSS = pk.shape_css() + """
.sf-bt{width:100%;border-collapse:collapse;font-size:13px;margin-top:10px}
.sf-bt th,.sf-bt td{padding:9px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
.sf-bt thead th{font-size:12px;font-weight:600;color:var(--muted)}
.sf-bt .n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.sf-bt ul{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:3px}
.sf-bt li{display:flex;gap:8px;align-items:baseline}
.wrap{max-width:1280px}
.pr .who{color:var(--panel)}
.sf-sub{position:relative;color:#fff;font-size:15px;font-weight:600;margin:0 0 10px}
.sf-tree{overflow-x:auto;background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:16px}
.sf-tn{display:flex;align-items:center;position:relative}
.sf-tree>.sf-tn+.sf-tn{margin-top:14px}
.sf-tn>.pk-kw{flex:none;max-width:200px;white-space:normal}
.sf-tc{display:flex;flex-direction:column;gap:8px;margin-left:16px;padding-left:16px;border-left:1px solid var(--line);position:relative}
.sf-tc::before{content:"";position:absolute;left:-16px;top:50%;width:16px;border-top:1px solid var(--line)}
.sf-tc>.sf-tn::before{content:"";position:absolute;left:-16px;top:50%;width:16px;border-top:1px solid var(--line)}
.sf-rts{display:flex;flex-direction:column;gap:10px}
.sf-rt{--t:var(--part);border:1px solid var(--line);border-left:3px solid var(--t);border-radius:8px;padding:14px 16px;background:var(--bg);min-width:0}
.sf-rt.sf-conversion{--t:var(--ok)}.sf-rt.sf-risk{--t:var(--bad)}
.sf-rt header,.sf-hub header{display:flex;align-items:baseline;flex-wrap:wrap;gap:10px;margin-bottom:10px}
.sf-type{font-size:11.5px;font-weight:700;color:var(--t);border:1px solid var(--t);border-radius:4px;padding:1px 7px}
.sf-chain{display:flex;flex-wrap:wrap;align-items:center;gap:6px}
.sf-ar{color:var(--muted);font-size:12px}
.sf-rt dl{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:12px 0 0}
.sf-rt dt,.sf-hub h4{font-size:11px;font-weight:700;color:var(--muted);letter-spacing:.04em;margin:0 0 3px}
.sf-rt dd{margin:0;font-size:13.5px;line-height:1.6}
.sf-hubs{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:10px}
.sf-hub{border:1px solid var(--line);border-radius:8px;padding:14px 16px;background:var(--bg);min-width:0}
.sf-hub header b{font-size:15px}
.sf-hub p{margin:0 0 10px;font-size:13.5px;line-height:1.6}
.sf-hub h4{margin-top:10px}
.sf-hub ul{margin:0;padding-left:18px;font-size:13px;line-height:1.7}
@media (max-width:760px){.sf-rt dl{grid-template-columns:1fr}}
"""


OVERLAP = ('id="sumsec"',)     # 요약 — 맨 위 답과 겹친다. 마케팅 할 일은 빌려 온 스킬이 답하던 것이라 그대로 보인다


def hide_overlap(page):
    """빌려 온 페이지에서 요약 절을 가린다 (예전 판이 가린 할 일 절은 다시 보이게 한다). 지우지 않는 것은 그 페이지의 스크립트와 검사가 이 절을 찾기 때문이다."""
    n = 0

    def off(m):
        nonlocal n
        tag, body = m.group(1), m.group(2)
        if not any(k in tag or k in body for k in OVERLAP):
            return m.group(0)
        n += 1
        return (tag if " hidden" in tag else tag[:-1] + " hidden>") + body + "</section>"
    page = re.sub(r"(<section class=\"box\"[^>]*>)(.*?)</section>", off, page, flags=re.S)
    page = page.replace('<section class="box" id="actsec" hidden>', '<section class="box" id="actsec">')     # 예전 판이 가린 것
    if not n:
        sys.exit("❌ 가릴 요약 절을 찾지 못했습니다 · 빌려 온 스킬의 페이지 구조가 바뀌었는지 확인하세요")
    return page, n


COVER = (  # (찾는 곳, 바꿀 글) · 표지를 이 스킬의 이름과 목적으로 바꾼다. 시장 · 비교 대상 · 수집 정보는 그대로 둔다
    (r'(<div class="dash-eyebrow">)[^<·]*', "page.eyebrow", " "),
    (r'(<div class="dash-title">)[^<]*', "page.title", ""),
    (r'(<div class="dash-purpose"><b>[^<]*</b><p>)[^<]*', "page.purpose", ""),
    (r'(<title>)[^<·]*', "page.eyebrow", " "),
)


def retitle(page, T):
    for pat, key, tail in COVER:
        page, n = re.subn(pat, lambda m: m.group(1) + esc(T[key]) + tail, page, count=1)
        if n != 1:
            sys.exit(f"❌ 표지에서 바꿀 자리를 찾지 못했습니다 ({key}) · 빌려 온 스킬의 페이지 구조가 바뀌었는지 확인하세요")
    # 「시점 비교」 칩과 A · B 상자는 이 스킬에서 군더더기다 (항상 같은 키워드의 과거와 현재) → 키워드 한 줄만 남긴다 (비교 시점은 경로 맵 비교 절이 밝힌다)
    page = re.sub(r'<!--sf:sub-->.*?<!--/sf:sub-->', '', page, flags=re.S)
    m = re.search(r'<div class="vs"[^>]*><div class="sd"><small>[^<]*</small>([^<]*)</div>', page)
    if not m or " · " not in m.group(1):
        sys.exit("❌ 표지에서 비교 대상을 찾지 못했습니다 · 빌려 온 스킬의 페이지 구조가 바뀌었는지 확인하세요")
    seed = html.unescape(m.group(1)).split(" · ", 1)[1]      # 페이지의 글은 이미 변환돼 있다 · 풀고 한 번만 다시 변환한다
    sub = f'<!--sf:sub--><div class="sf-sub">{esc(seed)}</div><!--/sf:sub-->'
    page = re.sub(r'<div class="vs"(?: style="display:none")?>', lambda _: sub + '<div class="vs" style="display:none">', page, count=1)
    page = re.sub(r'<span class="modechip"(?: style="display:none")?>', '<span class="modechip" style="display:none">', page, count=1)
    return page


def borrowed(skill, mod):
    return pk.borrowed(HERE, skill, mod)


def kw_chip(n, cls=""):
    return pk.kw_chip(n["kw"], n.get("volLabel"), cls)


def tree_html(node, root=False):
    kids = "".join(tree_html(c) for c in node.get("children") or [])
    return (f'<div class="sf-tn">{kw_chip(node, " pk-root" if root else "")}'
            + (f'<div class="sf-tc">{kids}</div>' if kids else "") + "</div>")


def journey_block(paths_json, meta_json, T):
    """패스파인더 리포트가 계산한 주요 경로 · 갈림 지점 · 흐름도를 이 페이지의 색과 글꼴로 그린다.

    그 리포트의 화면을 잘라 붙이면 디자인이 둘로 갈린다. 계산과 분석 글은 그대로 받고 그리기만 여기서 한다.
    그 리포트의 「액션」은 싣지 않는다 — 이 스킬은 흐름이 무엇인지까지만 답한다."""
    P = need(paths_json, ("paths", "hubs"), "lm_paths.json (path_aggregate.py paths)")
    flow = "".join(tree_html(r, True) for r in (meta_json.get("flowTree") or []))
    routes = []
    for i, r in enumerate(P["paths"], 1):
        t = r.get("flowType") if r.get("flowType") in ("conversion", "comparison", "risk") else "comparison"
        chain = '<span class="sf-ar">→</span>'.join(kw_chip(n) for n in r["nodes"])
        routes.append(
            f'<article class="sf-rt sf-{t}"><header><span class="pk-num">{i:02d}</span><span class="sf-type">{esc(T["j.type." + t])}</span>'
            f'<span class="pk-meta">{esc(T["j.sum"])} <b>{esc(r.get("volumeLabel") or "")}</b> · {esc(T["j.steps"].format(n=r.get("hops") or len(r["nodes"])))}</span></header>'
            f'<div class="sf-chain">{chain}</div>'
            f'<dl><div><dt>{esc(T["j.intent"])}</dt><dd>{rich(r.get("intent") or "")}</dd></div>'
            f'<div><dt>{esc(T["j.merge"])}</dt><dd>{rich(r.get("leakOrMerge") or "")}</dd></div></dl></article>')
    hubs = []
    for h in P["hubs"]:
        dil = "".join(f"<li>{rich(x)}</li>" for x in h.get("dilemmas") or [])
        down = "".join(kw_chip(n) for n in h.get("downstream") or [])
        hubs.append(
            f'<article class="sf-hub"><header><b>{esc(h["keyword"])}</b><span class="pk-meta">{esc(T["vol"])} <b>{esc(h.get("volumeLabel") or "")}</b> · '
            f'{esc(T["j.branches"].format(n=h.get("outDegree") or 0))}</span></header><p>{rich(h.get("meaning") or "")}</p>'
            + (f'<h4>{esc(T["j.dilemmas"])}</h4><ul>{dil}</ul>' if dil else "")
            + (f'<h4>{esc(T["j.down"])}</h4><div class="pk-chips">{down}</div>' if down else "") + "</article>")
    return (f'<!--sf:journey--><section class="box sf" id="sf-journey"><h2>{esc(T["journey"])}</h2>'
            + (f'<h3 class="pk-h">{esc(T["j.flow"])}</h3><p class="pk-hint">{esc(T["j.flowHint"])}</p><div class="sf-tree">{flow}</div>' if flow else "")
            + f'<h3 class="pk-h">{esc(T["j.routes"])}</h3><div class="sf-rts">{"".join(routes)}</div>'
            + (f'<h3 class="pk-h">{esc(T["j.hubs"])}</h3><div class="sf-hubs">{"".join(hubs)}</div>' if hubs else "")
            + '</section><!--/sf:journey-->')


def brands_block(d, T):
    """q2 의 근거 · 브랜드마다 닿는 길 수와 넘어가는 지점. flow.py brands 가 센 값을 그대로 표로 보인다."""
    rows = []
    for r in d["brands"]:
        if not r["routes"]:
            continue
        hops = "".join(f'<li>{esc(a)} → {esc(z)} <span class="pk-meta">{esc(T["b.hop1" if c == 1 else "b.hopN"].format(n=c))}</span></li>' for a, z, c in r["hops"])
        rows.append(f'<tr><th>{esc(r["brand"])}</th><td class="n">{r["routes"]}</td><td class="n">{r["paths"]}</td><td><ul>{hops}</ul></td></tr>')
    none = [r["brand"] for r in d["brands"] if not r["routes"]]
    return ('<!--sf:brands--><section class="box sf" id="sf-brands">'
            f'<h2>{esc(T["brands"])}</h2><p class="pk-hint">{esc(T["b.hint"].format(out=d["out"], reach=d["reach"]))}</p>'
            f'<table class="sf-bt"><thead><tr><th>{esc(T["b.brand"])}</th><th class="n">{esc(T["b.routes"])}</th>'
            f'<th class="n">{esc(T["b.paths"])}</th><th>{esc(T["b.hops"])}</th></tr></thead><tbody>{"".join(rows)}</tbody></table>'
            + (f'<p class="pk-hint">{esc(T["b.none"])} {esc(" · ".join(none))}</p>' if none else "")
            + '</section><!--/sf:brands-->')


def cmd_inject(a):
    T = read(HERE.parent / "labels" / f"search-flow.{a.lang}.json")
    F = facts(a.dir)
    ans = read(a.answers)
    todo = [q for q in ORDER if q in F and (not a.questions or q in a.questions)]
    if not todo:
        sys.exit("❌ 답할 질문의 자료가 없습니다 · flow.py digest 로 무엇이 있는지 확인하세요")
    miss = [q for q in todo if not str(ans.get(q) or "").strip()]
    if miss:
        sys.exit(f"❌ 답 문장이 없습니다: {', '.join(miss)} · answers.json 에 질문마다 한 문장을 쓰세요")
    ans = pk.fill_answers(todo, ans, digest_text(F)[1])      # 번호를 숫자로 · 숫자는 코드가 채운다
    if ans is None:
        sys.exit("❌ 페이지를 고치지 않았습니다 · 위 답 문장을 자료(digest)의 번호로 고친 뒤 다시 돌리세요")
    page = Path(a.page).read_text(encoding="utf-8")
    page = pk.unmark(page, "sf")      # 다시 돌려도 한 번만 들어가게
    for anchor in (ANCHOR_TOP, "</head>"):
        if page.count(anchor) != 1:
            sys.exit(f"❌ 페이지에서 끼워 넣을 자리를 찾지 못했습니다 ({anchor}) · 빌려 온 스킬의 페이지 구조가 바뀌었는지 확인하세요")
    name = lambda q: T[q + ".title"]
    where = {"q1": "sf-journey" if a.journey else EVIDENCE, "q2": "sf-brands", "q3": EVIDENCE}
    rows = [(name(q), ans[q], where[q]) for q in todo]
    top = pk.mark("sf", "ans", f'<section class="box sf" id="sf-ans"><h2>{esc(T["summary"])}</h2>{pk.answer_list(rows, T["evidence"])}'
                  f'<p class="pk-basis">{esc(T["limits"][0])} {esc(T["limits"][1])}</p></section>')
    page, off = hide_overlap(page)
    journey = ""
    if a.journey:
        journey = journey_block(read(a.journey), read(a.journey_meta) if a.journey_meta else {}, T)
        at = page.rfind("<section", 0, page.index('id="mapsec"'))          # 맵 절 바로 앞 · 지금의 흐름을 과거와의 비교보다 먼저 보인다
        if at < 0:
            sys.exit("❌ 맵 절 다음 자리를 찾지 못했습니다 · 빌려 온 스킬의 페이지 구조가 바뀌었는지 확인하세요")
        page = page[:at] + journey + page[at:]
    if "q2" in todo:                                                         # 답이 가리키는 표 · 맵 절 바로 앞
        at = page.rfind("<section", 0, page.index('id="mapsec"'))
        page = page[:at] + brands_block(F["q2"], T) + page[at:]
    page = retitle(page, T)
    page = re.sub(r"lm-context-comparison v[\w.]+", f"lm-search-flow v{SKILL_VERSION}", page)      # 꼬리말 · 이 페이지를 만든 스킬
    page = page.replace("</head>", f'<!--sf:css--><style id="sf-css">{CSS}</style><!--/sf:css--></head>')
    page = page.replace(ANCHOR_TOP, top + ANCHOR_TOP)
    Path(a.page).write_text(page, encoding="utf-8")
    print(f"✓ {a.page} · 답 {len(todo)}개 ({' '.join(todo)}) · 가린 절 {off}개 (요약){' · 검색 여정 넣음' if journey else ''}")


def cmd_keywords(a):
    """브랜드 목록을 만들 때 볼 검색어 · 시드 뒤에 나오는 검색어를 경로 수가 큰 순서로."""
    sc = borrowed("search-context", "sc")
    paths = sc.load_paths(a.paths)
    seed = resolve_seed(paths, a.seed)
    c = Counter(k for p in paths if seed in p for k in set(p[p.index(seed) + 1:]))
    for k, n in c.most_common():
        print(f"{n}\t{k}")


# ───────── main ─────────

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = ap.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("keywords", help="시드 뒤에 나오는 검색어 목록 (브랜드 목록을 만들 때 본다)")
    x.add_argument("--paths", required=True); x.add_argument("--seed", required=True)
    x = s.add_parser("brands", help="Q2 · 브랜드 없는 시드에서 어느 브랜드로 이어지나")
    x.add_argument("--paths", required=True); x.add_argument("--seed", required=True); x.add_argument("--gl", required=True)
    x.add_argument("--brands", required=True, help='{"브랜드": ["별칭", …]} JSON 파일')
    x.add_argument("--own", help="자사 브랜드 이름(brands 파일의 키)"); x.add_argument("--out", required=True)
    x = s.add_parser("digest", help="답을 쓸 자료를 글로 정리")
    x.add_argument("--dir", required=True); x.add_argument("--out")
    x = s.add_parser("inject", help="빌려 온 스킬이 만든 페이지에 답을 얹는다")
    x.add_argument("--page", required=True, help="빌려 온 스킬이 만든 report.html (그 자리에서 고친다)")
    x.add_argument("--dir", required=True); x.add_argument("--answers", required=True)
    x.add_argument("--journey", help="패스파인더 리포트의 lm_paths.json · 주면 「검색 여정」(주요 경로 · 갈림 지점)을 맵 앞에 넣는다")
    x.add_argument("--journey-meta", help="패스파인더 리포트의 lm_path_result.json · 흐름도를 그린다")
    x.add_argument("--questions", nargs="*", help="답할 질문 코드 (기본은 자료가 있는 것 전부)")
    x.add_argument("--lang", default="kr", choices=LANGS)
    a = ap.parse_args()
    {"keywords": cmd_keywords, "brands": cmd_brands, "digest": cmd_digest, "inject": cmd_inject}[a.cmd](a)


if __name__ == "__main__":
    main()
