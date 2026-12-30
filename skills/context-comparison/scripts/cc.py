#!/usr/bin/env python3
"""cc.py · Context Comparison (두 경로 맵을 나란히 놓고 차이를 읽는다)

두 가지 비교 모드
  time     같은 시드의 과거(3m·6m·9m·12m) 경로 vs 현재 경로      A = 과거, B = 현재
  keyword  시드 키워드 경로 vs 다른 키워드 경로 (둘 다 현재 시점)   A = 시드, B = 비교 키워드
차이는 언제나 B − A 로 계산한다 (time 모드에서는 "과거 → 현재" 변화).

서브커맨드
  kwparams   두 경로 파일의 키워드를 합쳐 keyword_info 파라미터를 만든다
  plan       두 쪽 경로 트리 · 유사점/차이점 후보(월 검색량) · SERP 대상(E1…)을 만든다
  serp-trim  SERP 원본 응답을 근거 데이터로 줄인다
  brief      LLM 입력(brief.md)을 만든다 · 차이점 3~5개와 마케팅 할 일을 쓰는 데 쓴다
  render     LLM 분석 JSON을 검증하고 비교 리포트 HTML을 만든다

숫자(경로 수 · 비중 · 차이)는 코드가 계산하고, LLM은 해석(요약 · 차이점 · 할 일)만 쓴다.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

SKILL_VERSION = "__SKILL_VERSION__"

# 마케팅과 무관한 검색 의도 · 경로 맵에는 그대로 그리지만 결론(유사점·차이점 · 중요도 · 순서), SERP 대상, 할 일에서는 뺀다.
#   소비자가 아니라 투자자·구직자가 찾는 검색이라 브랜드 마케터가 움직일 수 있는 수요가 아니다.
NONMKT = [("invest", ["주가", "주식", "배당", "시가총액", "시총", "주주", "실적발표", "실적 발표", "stock price", "stock split", "stock forecast", "stocks", "share price", "dividend", "earnings", "investor", "nyse", "nasdaq", "株価", "株式", "配当", "決算", "時価総額"]),
          ("job", ["채용", "연봉", "면접", "인턴", "공채", "jobs", "careers", "career", "salary", "hiring", "採用", "年収", "求人", "面接"])]
NM_LABEL = {"kr": {"invest": "투자 관심", "job": "채용·연봉", "tag": "마케팅 무관", "custom": "직접 지정"},
            "jp": {"invest": "投資関心", "job": "採用・年収", "tag": "マーケティング対象外", "custom": "手動指定"},
            "us": {"invest": "investor interest", "job": "jobs / salary", "tag": "not a marketing signal", "custom": "set by hand"}}


def nonmkt_reason(k, extra=(), keep=()):
    """마케팅 무관 검색이면 이유 코드(invest · job · custom), 아니면 None."""
    if k in keep:
        return None
    if k in extra:
        return "custom"
    low = k.lower()
    for code, pats in NONMKT:
        # 영문 패턴은 단어 단위로만 맞춘다 · 부분 문자열로 맞추면 「stockx」(스니커즈 거래 사이트)가 투자 관심으로 빠진다(실측 · 미국 31건)
        if any((re.search(r"\b" + re.escape(p) + r"\b", low) if p.isascii() else p in low) for p in pats):
            return code
    return None


# 섹션 접기·펼치기 라벨 · [접기, 펼치기, 모두 펼치기, 모두 접기]
FOLD = {"kr": ["접기", "펼치기", "모두 펼치기", "모두 접기"],
        "jp": ["折りたたむ", "開く", "すべて開く", "すべて折りたたむ"],
        "us": ["Collapse", "Expand", "Expand all", "Collapse all"]}
MAP_DEPTH = 3             # 비교 맵은 두 개라 한 단계 얕게 (시드 앞뒤 3단계)
MAP_KEEP = (3, 3, 3)      # 단계마다 상위 3개, 나머지는 「+N개 더」
SHOW_DEFAULT = 300
SERP_MAX = 10             # 리포트를 만들 때 미리 보는 SERP 수 (E1…) · 바뀐 경로 위의 키워드만
CHANGE_MAX = 8            # 경로 변화(C1…) 최대 개수
# 경로 비중(표본 경로 수의 비율)으로는 거르거나 순서를 정하지 않는다 · 있으면 후보, 중요도는 월 검색량
PERIODS = {"3m": 3, "6m": 6, "9m": 9, "12m": 12}


# ───────── 읽기 도우미 ─────────

def unwrap(p):
    if isinstance(p, list) and p and all(isinstance(b, dict) and b.get("type") == "text" and "text" in b for b in p):
        try:
            return json.loads("".join(str(b.get("text") or "") for b in p))
        except json.JSONDecodeError:
            return p
    return p


def load_json(path):
    return unwrap(json.loads(Path(path).read_text(encoding="utf-8")))


def write_json(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def load_paths(path):
    d = load_json(path)
    if isinstance(d, dict):
        if isinstance(d.get("data"), list):
            d = d["data"]
        elif isinstance(d.get("result"), dict):
            d = d["result"].get("paths") or []
        else:
            sys.exit(f"❌ path_finder 응답에 경로가 없습니다 · {path} · {d.get('result')} {d.get('reason', '')}")
    seen, out = set(), []
    for p in d or []:
        if isinstance(p, list):
            q = [k.strip() for k in p if isinstance(k, str) and k.strip()]
            key = " > ".join(q)
            if len(q) >= 2 and key not in seen:
                seen.add(key)
                out.append(q)
    return out


def load_volumes(path):
    if not path or not Path(path).exists():
        return {}
    d = load_json(path)
    rows = d.get("data") if isinstance(d, dict) else d
    vol = {}
    for r in rows or []:
        if isinstance(r, dict) and r.get("keyword"):
            v = (r.get("ads_metrics") or {}).get("volume_avg", r.get("volume_avg", 0))
            try:
                vol[r["keyword"]] = int(round(float(v or 0)))
            except (TypeError, ValueError):
                vol[r["keyword"]] = 0
    return vol


def month_value(m):
    """월 한 칸 · total → 없으면 gg + nv(네이버 미수집 달 = 구글 값만) → 둘 다 없으면 None (데이터 없음).
    jp · us 는 total 만 오므로 total 을 먼저 본다 (AGENTS.md 「월별 검색량 읽는 규칙」 · AR-61)"""
    if m.get("total") is not None:
        return int(m["total"])
    if m.get("gg") is None and m.get("nv") is None:
        return None
    return int((m.get("gg") or 0) + (m.get("nv") or 0))


def load_monthly(path):
    """keyword_info(ads_info)의 월별 검색량 · {키워드: [(YYYY-MM, 검색량 또는 None), …]} · 없으면 빈 dict"""
    if not path or not Path(path).exists():
        return {}
    d = load_json(path)
    rows = d.get("data") if isinstance(d, dict) else d
    out = {}
    for r in rows or []:
        if isinstance(r, dict) and r.get("keyword") and r.get("monthly_volume"):
            out[r["keyword"]] = sorted(((m["month"], month_value(m)) for m in r["monthly_volume"] if m.get("month")), key=lambda x: x[0])
    return out


def past_volumes(monthly, months_ago):
    """N개월 전 시점의 월 검색량 · 그 시점까지 3개월 평균 (volume_avg 와 같은 방식)"""
    out = {}
    for k, ser in monthly.items():
        if len(ser) < months_ago + 3:
            continue
        win = ser[len(ser) - months_ago - 3: len(ser) - months_ago]
        if any(v is None for _, v in win):  # 데이터 없는 달이 창에 걸리면 그 시점 값을 내지 않는다
            continue
        out[k] = int(round(sum(v for _, v in win) / 3))
    return out


def grade(x, mx):
    if mx <= 0:
        return "low"
    return "high" if x >= mx * 0.5 else ("mid" if x >= mx * 0.2 else "low")


def fmt(n):
    return f"{int(n):,}" if isinstance(n, (int, float)) else "–"


def pct(x):
    return f"{x * 100:.1f}%"


def pp(x):
    return f"{x * 100:+.1f}%p"


# ───────── kwparams ─────────

def cmd_kwparams(a):
    # 두 쪽 경로에 자주 나오는 키워드부터 · keyword_info 한 번(최대 1000개)에 담는다
    cnt = Counter()
    for f in (a.paths_a, a.paths_b):
        for p in load_paths(f):
            for k in set(p):
                cnt[k] += 1
    for s in (a.seed_a, a.seed_b):
        if s:
            cnt[s] += 10 ** 6
    # 순서를 고정한다 (횟수 내림차순 → 키워드). set 순회 순서는 실행마다 달라, 같은 키워드 묶음이 다른 순서로 나가면
    # 캐시 키가 달라져 같은 데이터를 다시 산다(실측 · 같은 414개가 2번 과금). A/B 를 바꿔도 같은 순서가 된다.
    kws = sorted(cnt, key=lambda k: (-cnt[k], k))
    # ads_info = 현재 검색량 + 월별 검색량(48개월) · 시점 비교에서 과거 시점의 검색량을 계산하는 데 쓴다
    write_json(a.out, {"keywords": kws[:1000], "gl": a.gl, "data_type": "ads_info"})
    more = f" (전체 {len(kws)}개 중 자주 나오는 순)" if len(kws) > 1000 else ""
    print(f"✓ keyword_info 파라미터 · 키워드 {min(len(kws), 1000)}개{more} → {a.out}")


# ───────── plan ─────────

def build_trie(seqs):
    root = {"c": []}

    def grow(node, items, d):
        if d >= MAP_DEPTH:
            return
        groups = {}
        for q in items:
            if len(q) > d:
                groups.setdefault(q[d], []).append(q)
        for kw, its in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            ch = {"k": kw, "n": len(its)}
            node["c"].append(ch)
            if d + 1 < MAP_DEPTH:
                ch["c"] = []
                grow(ch, its, d + 1)
                if not ch["c"]:
                    del ch["c"]
    grow(root, seqs, 0)
    return root


def resolve_seed(paths, seed, tag):
    through = [p for p in paths if seed in p]
    if through:
        return seed, through
    norm = lambda k: re.sub(r"\s+", "", k).lower()
    alt = Counter(k for p in paths for k in p if norm(k) == norm(seed))
    if alt:
        s2 = alt.most_common(1)[0][0]
        print(f"⚠ {tag} · 경로 데이터의 시드 표기는 「{s2}」입니다 · 이 표기로 분석합니다 (입력 「{seed}」)")
        return s2, [p for p in paths if s2 in p]
    sys.exit(f"❌ {tag} · 「{seed}」를 지나는 경로가 없습니다.")


def side_stats(paths, seed, show, vol, label, time_point):
    seed, all_through = resolve_seed(paths, seed, label)
    through = all_through[:max(1, min(show, len(all_through)))]
    n = len(through)
    left = [list(reversed(p[: p.index(seed)])) for p in through]
    right = [p[p.index(seed) + 1:] for p in through]
    nxt = Counter(r[0] for r in right if r)
    prv = Counter(l[0] for l in left if l)
    kwc = Counter()
    for p in through:
        for k in set(p):
            if k != seed:
                kwc[k] += 1
    return {
        "label": label, "seed": seed, "timePoint": time_point,
        "pathCount": n, "total": len(all_through), "keywordCount": len(kwc) + 1,
        "seedVolume": vol.get(seed, 0),
        "avgBefore": round(sum(len(l) for l in left) / n, 2), "avgAfter": round(sum(len(r) for r in right) / n, 2),
        "next": {k: c for k, c in nxt.items()}, "prev": {k: c for k, c in prv.items()},
        "kw": dict(kwc), "paths": through,
        "tree": {"L": build_trie(left), "R": build_trie(right)},
    }


def dist_diff(a, b, na, nb, top=15, seed_a="", seed_b="", volA=None, volB=None, svA=0, svB=0, nm=None):
    """분기(다음·앞 1단계) 비교 · B − A · 시드 이름을 뺀 형태로 같은 분기를 맞춘다.
    검색량이 있으면 분기마다 추정 흐름(경로 비중 × 그 쪽 시드 월 검색량, 분기 키워드 월 검색량이 상한)을 붙이고
    흐름 차이가 큰 순서로 고른다 · 마케팅 무관 분기(주가·채용 등)는 맨 뒤로."""
    volA, volB, nm = volA or {}, volB or {}, nm or (lambda k: None)

    def fl(k, sh, vol, sv):
        if not k or not sv:
            return 0
        f = sh * sv
        return int(round(min(f, vol[k]) if k in vol else f))
    ga, gb, name = Counter(), Counter(), {}
    for k, c in a.items():
        ga[nz(k, seed_a)] += c
        name.setdefault(nz(k, seed_a), [None, None])[0] = k
    for k, c in b.items():
        gb[nz(k, seed_b)] += c
        name.setdefault(nz(k, seed_b), [None, None])[1] = k
    rows = []
    for key in set(ga) | set(gb):
        sa, sb = ga[key] / na, gb[key] / nb
        ka, kb = name[key]
        fa, fb = fl(ka, sa, volA, svA), fl(kb, sb, volB, svB)
        rows.append({"k": ka or kb, "kb": kb if (ka and kb and ka != kb) else None, "a": round(sa, 4), "b": round(sb, 4),
                     "na": ga[key], "nb": gb[key], "d": round(sb - sa, 4),
                     "fa": fa, "fb": fb, "df": fb - fa, "nm": nm(ka or "") or nm(kb or "")})
    if volA or volB:   # 월 검색량 순 (두 쪽 갈래 키워드 중 큰 값)
        for r in rows:
            r["va"], r["vb"] = (volA.get(r["k"], 0) if r["na"] else 0), (volB.get(r.get("kb") or r["k"], 0) if r["nb"] else 0)
        rows.sort(key=lambda r: (bool(r["nm"]), -max(r["va"], r["vb"]), r["k"]))
    return rows[:top]


def status(mode, sa, sb):
    if mode == "time":
        if sa == 0:
            return "new"
        if sb == 0:
            return "gone"
        return "same"
    if sa > 0 and sb > 0:
        return "both"
    return "onlyA" if sa > 0 else "onlyB"


def _subtree_kws(node):
    out = []
    for c in node.get("c") or []:
        out.append(c["k"])
        out += _subtree_kws(c)
    return out


def nz(k, seed):
    """경로가 같은지 볼 때 쓰는 키워드 형태 · 시드 이름을 ◆로 바꾼다.
    키워드 비교에서 「나이키 신발」과 「아디다스 신발」을 같은 자리(◆ 신발)로 본다. 시점 비교에서는 시드가 같아 영향이 없다."""
    return re.sub(r"\s+", " ", k.replace(seed, "◆")).strip() if seed else k


def similar_paths(A, B, volA=None, volB=None, nm=None, top=10):
    """유사점 · 두 쪽이 같은 경로(시드 이름을 뺀 같은 순서)로 가는 갈래를 시드 앞뒤 모든 깊이에서 찾아,
    두 쪽 갈래 키워드 월 검색량 중 작은 값 순으로 고른다 · 마케팅 무관 갈래는 뺀다."""
    na, nb = A["pathCount"], B["pathCount"]
    sa_, sb_ = A["seed"], B["seed"]
    volA, volB, nm = volA or {}, volB or {}, nm or (lambda k: None)
    sva, svb = A.get("seedVolume") or 0, B.get("seedVolume") or 0

    def fl(k, cnt, n, vol, sv):
        f = cnt / n * sv
        return int(round(min(f, vol[k]) if k in vol else f))
    out = []

    def walk(tA, tB, pA, pB, d):
        cA = {nz(c["k"], sa_): c for c in tA.get("c") or []}
        cB = {nz(c["k"], sb_): c for c in tB.get("c") or []}
        for key in cA:
            if key not in cB:
                continue
            a_, b_ = cA[key], cB[key]
            qa, qb = pA + [a_["k"]], pB + [b_["k"]]
            if not (nm(a_["k"]) or nm(b_["k"])):
                fa, fb = fl(a_["k"], a_["n"], na, volA, sva), fl(b_["k"], b_["n"], nb, volB, svb)
                va, vb = volA.get(a_["k"], 0), volB.get(b_["k"], 0)
                out.append({"dir": d, "k": a_["k"], "kb": b_["k"], "pathA": qa, "pathB": qb,
                            "sa": round(a_["n"] / na, 4), "sb": round(b_["n"] / nb, 4), "fa": fa, "fb": fb,
                            "va": va, "vb": vb, "common": min(va, vb) if (va or vb) else 0, "df": fb - fa})
            walk(a_, b_, qa, qb, d)
    walk(A["tree"]["R"], B["tree"]["R"], [], [], "after")
    walk(A["tree"]["L"], B["tree"]["L"], [], [], "before")
    has_vol = sva or svb
    # 유사점 순서 · 두 쪽 갈래 키워드 월 검색량 중 작은 값(둘 다 큰 수요) 순
    out.sort(key=lambda x: (-x["common"], -(x["sa"] + x["sb"])) if has_vol else (-min(x["sa"], x["sb"]),))
    # 표본 경로 1~2개짜리 우연한 겹침은 유사점이 아니다 · 두 쪽 모두 경로 비중 SIM_MIN 이상만

    # 같은 순서의 경로가 적으면, 두 쪽 경로에 모두 나오는 키워드(위치는 달라도)를 유사점 후보로 더한다
    def best_sub(S, k):
        cnt, best = {}, {}
        for p in S["paths"]:
            if S["seed"] not in p or k not in p:
                continue
            si, ki = p.index(S["seed"]), p.index(k)
            q = p[si + 1:ki + 1] if ki > si else list(reversed(p[ki:si]))
            key = " > ".join(q)
            cnt[key] = cnt.get(key, 0) + 1
            best[key] = (q, "after" if ki > si else "before")
        if not cnt:
            return None
        key = max(cnt, key=lambda x: (cnt[x], -len(x)))
        return best[key]
    have = {x["k"] for x in out} | {x["kb"] for x in out}
    for k in set(A["kw"]) & set(B["kw"]):
        if k in (sa_, sb_) or k in have or nm(k):
            continue
        sa, sb = A["kw"][k] / na, B["kw"][k] / nb
        ba, bb = best_sub(A, k), best_sub(B, k)
        if not ba or not bb:
            continue
        va, vb = volA.get(k, 0), volB.get(k, 0)
        out.append({"dir": ba[1], "dirB": bb[1], "k": k, "kb": k, "pathA": ba[0], "pathB": bb[0], "kind": "kw",
                    "sa": round(sa, 4), "sb": round(sb, 4), "fa": 0, "fb": 0, "va": va, "vb": vb,
                    "common": min(va, vb) if (va or vb) else 0, "df": 0})
    out.sort(key=lambda x: -x["common"])
    seen, res = set(), []
    for x in out:
        if x["k"] in seen:
            continue
        seen.add(x["k"])
        res.append(x)
    return res[:top]


def path_changes(A, B, volA=None, volB=None, nm=None):
    """두 쪽 경로 트리를 시드부터 같이 내려가며, 같은 경로(시드 앞뒤 같은 순서)가 갈라지는 지점을 찾는다.
    갈라지는 지점마다 A에만 있는 갈래(a) · B에만 있는 갈래(b) · 그대로 남은 옆 갈래(kept)와
    각 갈래가 이어지는 다음 검색(next) · 다른 쪽에 이미 있던 키워드로 다시 합류하는지(merge)를 담는다.
    키워드 비교에서는 시드 이름을 뺀 형태(nz)로 같은 자리를 맞춘다."""
    na, nb = A["pathCount"], B["pathCount"]
    sa_, sb_ = A["seed"], B["seed"]
    seeds = {sa_, sb_}
    kwA = {nz(k, sa_) for k in set(A["kw"]) - seeds}
    kwB = {nz(k, sb_) for k in set(B["kw"]) - seeds}
    out = []

    volA, volB = volA or {}, volB or {}
    nm = nm or (lambda k: None)
    seedVA, seedVB = A.get("seedVolume") or 0, B.get("seedVolume") or 0

    def item(c, n, other, seed, side):
        side_vol, seed_v = (volA, seedVA) if side == "A" else (volB, seedVB)
        return {"k": c["k"], "share": round(c["n"] / n, 4),
                "vol": side_vol.get(c["k"], 0),
                # 추정 흐름 = 경로 비중 × 시드 월 검색량, 단 그 갈래 키워드의 월 검색량을 넘을 수 없으므로 거기서 자른다
                "flow": int(round(min(c["n"] / n * seed_v, side_vol[c["k"]]) if c["k"] in side_vol else c["n"] / n * seed_v)),
                "nm": nm(c["k"]),
                "next": [[x["k"], round(x["n"] / n, 4)] for x in (c.get("c") or [])[:3]],
                "merge": [k for k in dict.fromkeys(_subtree_kws(c)) if nz(k, seed) in other][:4]}

    def flow_of(k, cnt, n, side):
        side_vol, seed_v = (volA, seedVA) if side == "A" else (volB, seedVB)
        f = cnt / n * seed_v
        return int(round(min(f, side_vol[k]) if k in side_vol else f))

    # 두 쪽 모두 있는 갈래도 검색량 차이가 크면 차이다 (예: 둘 다 「신발」로 가지만 한쪽 흐름이 훨씬 큼)

    def shared_of(cA, cB):
        out_ = []
        for k in cA:
            if k in cB:
                a_, b_ = cA[k], cB[k]
                fa_, fb_ = flow_of(a_["k"], a_["n"], na, "A"), flow_of(b_["k"], b_["n"], nb, "B")
                out_.append({"k": a_["k"], "kb": b_["k"], "sa": round(a_["n"] / na, 4), "sb": round(b_["n"] / nb, 4),
                             "fa": fa_, "fb": fb_, "df": fb_ - fa_, "nm": nm(a_["k"]) or nm(b_["k"])})
        out_.sort(key=lambda x: -abs(x["df"]))
        return out_

    def walk(tA, tB, pA, pB, side):
        cA = {nz(c["k"], sa_): c for c in tA.get("c") or []}
        cB = {nz(c["k"], sb_): c for c in tB.get("c") or []}
        # 한쪽에만 있는 갈래 · 있으면 후보(경로 비중으로 거르지 않음) · 갈래 키워드 월 검색량 큰 순
        oa = sorted((c for c in tA.get("c") or [] if nz(c["k"], sa_) not in cB), key=lambda c: (bool(nm(c["k"])), -volA.get(c["k"], 0)))
        ob = sorted((c for c in tB.get("c") or [] if nz(c["k"], sb_) not in cA), key=lambda c: (bool(nm(c["k"])), -volB.get(c["k"], 0)))
        sh = []   # 공통 갈래는 유사점(similar_paths)에서 다룬다
        if oa or ob:
            kept = [[cA[k]["k"], round(cA[k]["n"] / na, 4), round(cB[k]["n"] / nb, 4), cB[k]["k"]] for k in cA if k in cB][:4]
            w = sum(c["n"] / na for c in oa) + sum(c["n"] / nb for c in ob)
            ia = [item(c, na, kwB, sa_, "A") for c in oa[:5]]
            ib = [item(c, nb, kwA, sb_, "B") for c in ob[:5]]
            # 마케팅 무관 갈래(주가·채용 등)는 크기 합에서 뺀다 · 맵과 목록에는 표시만 한다
            # 크기 = 한쪽에만 있는 갈래 키워드의 월 검색량 합 (마케팅 무관 제외)
            fa, fb = sum(i["vol"] for i in ia if not i["nm"]), sum(i["vol"] for i in ib if not i["nm"])
            gap = 0
            out.append({"dir": "after" if side == "R" else "before", "prefix": pA, "prefixB": pB,
                        "a": ia, "b": ib, "kept": kept, "shared": sh, "w": round(w, 4),
                        "flowA": fa, "flowB": fb, "gap": gap, "impact": fa + fb + gap})
        for k in cA:
            if k in cB:
                walk(cA[k], cB[k], pA + [cA[k]["k"]], pB + [cB[k]["k"]], side)

    walk(A["tree"]["R"], B["tree"]["R"], [], [], "R")
    walk(A["tree"]["L"], B["tree"]["L"], [], [], "L")
    # 중요도 · 검색량이 있으면 한쪽에만 있는 갈래 키워드의 월 검색량 합, 없으면 경로 비중 합으로 정렬
    has_vol = seedVA or seedVB
    out.sort(key=lambda c: -(c["impact"] if has_vol else c["w"]))
    out = out[:CHANGE_MAX]
    mx = max([c["impact"] for c in out] or [0])
    for c in out:
        c["grade"] = grade(c["impact"], mx) if has_vol else grade(c["w"], max(x["w"] for x in out))
    for i, c in enumerate(out):
        c["id"] = f"C{i+1}"
    return out


def seq_of(seed, ch, k, nxt=None, side="A"):
    """경로 변화 한 갈래를 검색 순서대로 펼친다 (앞 검색이면 거꾸로)"""
    pre = ch["prefix"] if side == "A" else ch.get("prefixB", ch["prefix"])
    if ch["dir"] == "after":
        return [seed] + pre + [k] + ([nxt] if nxt else [])
    return ([nxt] if nxt else []) + [k] + list(reversed(pre)) + [seed]


def cmd_plan(a):
    vol = load_volumes(a.nodes)
    monthly = load_monthly(a.nodes)
    mode = a.mode
    if mode == "time":
        if a.period not in PERIODS:
            sys.exit("❌ time 모드에는 --period 3m · 6m · 9m · 12m 중 하나가 필요합니다.")
        volA = past_volumes(monthly, PERIODS[a.period]) if monthly else {}
        if not volA:
            print("⚠ 월별 검색량이 없어 과거 쪽도 현재 검색량을 씁니다 (keyword_info 를 data_type ads_info 로 부르세요)")
            volA = vol
        A = side_stats(load_paths(a.paths_a), a.seed, a.show, volA, a.period, a.period)
        B = side_stats(load_paths(a.paths_b), a.seed, a.show, vol, "curr", "curr")
    else:
        if not a.seed_b:
            sys.exit("❌ keyword 모드에는 --seed-b(비교 키워드)가 필요합니다.")
        volA = vol
        A = side_stats(load_paths(a.paths_a), a.seed, a.show, vol, "A", "curr")
        B = side_stats(load_paths(a.paths_b), a.seed_b, a.show, vol, "B", "curr")
    na, nb = A["pathCount"], B["pathCount"]
    seeds = {A["seed"], B["seed"]}

    # 키워드별 「그 키워드를 지나는 경로 비중」 · 두 쪽
    share = {}
    for k in set(A["kw"]) | set(B["kw"]) | seeds:
        share[k] = [round(A["kw"].get(k, na if k == A["seed"] else 0) / na, 4),
                    round(B["kw"].get(k, nb if k == B["seed"] else 0) / nb, 4)]
    kwrows = []
    for k, (sa, sb) in share.items():
        if k in seeds:
            continue
        kwrows.append({"k": k, "a": sa, "b": sb, "d": round(sb - sa, 4), "s": status(mode, sa, sb), "v": vol.get(k, 0)})
    kwrows.sort(key=lambda r: (-r["v"], r["k"]))   # 월 검색량 순

    setA, setB = set(A["kw"]) - seeds, set(B["kw"]) - seeds
    union = setA | setB
    common = sorted(setA & setB, key=lambda k: -vol.get(k, 0))
    extra = {k.strip() for k in (a.exclude or "").split(",") if k.strip()}
    keep = {k.strip() for k in (a.keep or "").split(",") if k.strip()}
    nmf = lambda k: nonmkt_reason(k, extra, keep)
    dv = dict(volA=volA, volB=vol, svA=A.get("seedVolume") or 0, svB=B.get("seedVolume") or 0, nm=nmf)
    diff = {
        "next": dist_diff(A["next"], B["next"], na, nb, seed_a=A["seed"], seed_b=B["seed"], **dv),
        "prev": dist_diff(A["prev"], B["prev"], na, nb, seed_a=A["seed"], seed_b=B["seed"], **dv),
        "kw": kwrows[:30],
        "overlap": {"common": len(setA & setB), "onlyA": len(setA - setB), "onlyB": len(setB - setA),
                    "jaccard": round(len(setA & setB) / len(union), 3) if union else 0,
                    "topCommon": [[k, share[k][0], share[k][1]] for k in common[:12]]},
        "depth": {"a": [A["avgBefore"], A["avgAfter"]], "b": [B["avgBefore"], B["avgAfter"]]},
    }
    if mode == "keyword":
        # 한쪽 경로에 다른 쪽 시드가 직접 나오는가 (두 키워드를 오가며 비교하는 검색)
        diff["cross"] = {"bInA": round(A["kw"].get(B["seed"], 0) / na, 4), "aInB": round(B["kw"].get(A["seed"], 0) / nb, 4)}

    changes = path_changes(A, B, volA, vol, nmf)
    nonmkt = {k: r for k in share if (r := nmf(k))}

    # SERP 대상 · 바뀐 경로 위의 키워드 (시드 제외) · 월 검색량이 큰 순서
    #   time    → 현재에만 있는 갈래(새 경로)의 키워드와 그다음 검색
    #   keyword → B에만 · A에만 있는 갈래의 키워드를 번갈아
    ev, owner = [], {}

    def add(k, cid):
        if k and k not in seeds and k not in owner and not nmf(k) and len(ev) < SERP_MAX:
            ev.append(k)
            owner[k] = cid
    # 1순위 · 갈래 키워드 자체 (월 검색량 큰 순) → 2순위 · 그 갈래가 이어지는 다음 검색
    items = sorted(((it, c["id"]) for c in changes for it in (c["b"] if mode == "time" else c["b"] + c["a"])),
                   key=lambda x: -x[0].get("vol", 0))
    for it, cid in items:
        add(it["k"], cid)
    for it, cid in items:
        if it["next"]:
            add(it["next"][0][0], cid)
    if mode == "time" and len(ev) < 3:
        for c in changes:      # 새 갈래가 거의 없으면 사라진 갈래도 본다
            for it in c["a"][:1]:
                add(it["k"], c["id"])

    def pub(S):
        return {k: S[k] for k in ("label", "seed", "timePoint", "pathCount", "total", "keywordCount", "seedVolume", "avgBefore", "avgAfter", "paths", "tree")} | {
            "next": sorted(([k, c] for k, c in S["next"].items()), key=lambda x: (-x[1], x[0]))[:15],
            "prev": sorted(([k, c] for k, c in S["prev"].items()), key=lambda x: (-x[1], x[0]))[:10]}

    plan = {"mode": mode, "period": a.period if mode == "time" else None, "gl": a.gl, "lang": a.lang, "date": a.date,
            "A": pub(A), "B": pub(B), "share": share, "diff": diff, "changes": changes,
            "volumes": {k: vol.get(k, 0) for k in share},
            "nonMkt": nonmkt,
            "similar": similar_paths(A, B, volA, vol, nmf),
            "seedSeries": {"A": monthly.get(A["seed"], [])[-13:], "B": monthly.get(B["seed"], [])[-13:]},
            "evidence": [{"code": f"E{i+1}", "keyword": k, "volume": vol.get(k, 0), "change": owner[k],
                          "share": share.get(k, [0, 0])} for i, k in enumerate(ev)]}
    write_json(a.out, plan)
    la = f"{a.period} 전" if mode == "time" else f"A 「{A['seed']}」"
    lb = "현재" if mode == "time" else f"B 「{B['seed']}」"
    print(f"✓ {la} 경로 {na}개 · {lb} 경로 {nb}개 · 공통 키워드 {diff['overlap']['common']}개 (Jaccard {diff['overlap']['jaccard']}) → {a.out}")
    print(f"경로 변화 {len(changes)}개 (C1…)")
    print("SERP를 불러올 키워드 · 바뀐 경로 위 (파일 이름 serp_<코드>.json):")
    for e in plan["evidence"]:
        print(f"  {e['code']}\t{e['keyword']}\t({e['change']})")


# ───────── serp-trim ─────────

def _trim_list(lst):
    return [{"snippet": str(i.get("snippet") or ""), "list": _trim_list(i["list"]) if i.get("list") else None}
            for i in (lst or [])[:12] if isinstance(i, dict)]


def trim_serp(pl):
    if isinstance(pl, list):
        pl = {"result": "OK", "data": pl}
    if not isinstance(pl, dict):
        return {"ok": False, "reason": "응답 형식을 읽지 못함"}
    if pl.get("result") not in (None, "OK", "SUCCESS"):
        return {"ok": False, "reason": str(pl.get("reason") or pl.get("result"))}
    data = pl.get("data") if isinstance(pl.get("data"), list) else []
    ab = next((b for b in data if isinstance(b, dict) and b.get("type") == "ai_overview"), None)
    aio = None
    if ab:
        aio = []
        for b in (ab.get("text_blocks") or [])[:20]:
            if b.get("type") == "list" and b.get("list"):
                aio.append({"type": "list", "list": _trim_list(b["list"])})
            elif b.get("snippet"):
                aio.append({"type": "p", "text": str(b["snippet"])})
    org = sorted([b for b in data if isinstance(b, dict) and b.get("type") == "organic_results"],
                 key=lambda b: b.get("position") or 99)[:3]
    top = [{"position": b.get("position"), "site": str(b.get("site_name") or ""), "title": str(b.get("title") or ""),
            "url": str(b.get("url") or ""), "snippet": str(b.get("snippet") or "")} for b in org]
    return {"ok": True, "at": pl.get("collected_at"), "aio": aio, "top": top}


def aio_text(blocks):
    out = []

    def walk(lst, d):
        for i in lst or []:
            out.append("  " * d + "- " + i["snippet"])
            walk(i.get("list"), d + 1)
    for b in blocks or []:
        if b["type"] == "list":
            walk(b["list"], 0)
        else:
            out.append(b["text"])
    return "\n".join(out)


def cmd_serp_trim(a):
    plan = load_json(a.plan)
    ev = []
    for e in plan["evidence"]:
        f = Path(a.serp_dir) / f"serp_{e['code']}.json"
        if not f.exists():
            ev.append({**e, "ok": False, "reason": "SERP 파일 없음"})
            continue
        try:
            ev.append({**e, **trim_serp(load_json(f))})
        except (OSError, json.JSONDecodeError) as err:
            ev.append({**e, "ok": False, "reason": f"읽기 실패 · {err}"})
    write_json(a.out, ev)
    print(f"✓ SERP 근거 {sum(1 for x in ev if x.get('ok'))}/{len(ev)}개 → {a.out}")


# ───────── brief ─────────

def side_names(plan):
    if plan["mode"] == "time":
        return f"과거({plan['period']} 전)", "현재"
    return f"A「{plan['A']['seed']}」", f"B「{plan['B']['seed']}」"


def branch_rank(plan):
    """차이점 후보 · 한쪽에만 있는 갈래를 그 키워드의 월 검색량 순으로 · 마케팅 무관 갈래는 뺀다."""
    A, B = plan["A"], plan["B"]
    rows, seen = [], set()
    for c in plan.get("changes") or []:
        for kind, its in (("a", c["a"]), ("b", c["b"])):
            for it in its:
                key = (c["dir"], it["k"])
                if it.get("nm") or key in seen:
                    continue
                seen.add(key)
                S = A if kind == "a" else B
                lab = " → ".join(seq_of(S["seed"], c, it["k"], side="A" if kind == "a" else "B"))
                rows.append({"cid": c["id"], "dir": c["dir"], "kind": kind, "k": it["k"], "label": lab,
                             "vol": it.get("vol", 0), "share": it["share"]})
    rows.sort(key=lambda r: (-r["vol"], -r["share"]))
    return rows


def cmd_brief(a):
    plan = load_json(a.plan)
    ev = load_json(a.evidence) if a.evidence and Path(a.evidence).exists() else []
    vol, d, A, B = plan["volumes"], plan["diff"], plan["A"], plan["B"]
    nA, nB = side_names(plan)
    L = []
    if plan["mode"] == "time":
        L.append(f"# Context Comparison 입력 · 시점 비교 · 시드 「{A['seed']}」 (시장 {plan['gl']}) · {plan['period']} 전 → 현재")
    else:
        L.append(f"# Context Comparison 입력 · 키워드 비교 · 기준 A「{A['seed']}」 vs 비교 대상 B「{B['seed']}」 (시장 {plan['gl']}, 현재 시점)")
        L.append(f"기준은 「{A['seed']}」다. 차이점은 기준 쪽에서 읽고(「{A['seed']}」에만 있는 경로 = 기준이 가진 경로, 「{B['seed']}」에만 있는 경로 = 비교 대상에게 가는 경로), "
                 f"마케팅 할 일은 모두 「{A['seed']}」 마케터가 할 일로 쓴다.")
    L.append("**판단 기준 · 경로의 월 검색량.** 유사점·차이점을 고르고 순서를 정하고, 요약과 할 일의 우선순위를 정하는 근거는 그 경로의 갈래 키워드 「월 검색량」뿐이다. "
             "경로 비중(표본 경로 중 몇 %가 지나는지)·경로 수·추정치는 쓰지도 말고 판단 근거로 삼지도 마라. 경로는 '있다/없다'로만 읽는다.")
    L.append("**유사점 3개 · 차이점 3개로 쓴다.** 먼저 「유사점 후보」(두 키워드가 같은 갈래로 가는 경로, 두 쪽 월 검색량 중 작은 값 순)에서 3개(similarities, branches 에 그 갈래 키워드), "
             "다음으로 「차이점 후보」(한쪽에만 있는 갈래, 월 검색량 순)에서 3개(differences)를 고른다. 유사점은 '두 쪽 고객이 똑같이 하는 검색'이라 경쟁이 붙는 자리이고, 차이점은 한쪽만 가진 자리다. "
             "한쪽에만 있다는 이유로 작은 갈래(예: 월 수백 건)를 앞에 두지 않는다. 할 일은 두 쪽 모두에서 나온다.")
    if plan.get("nonMkt"):
        L.append("**마케팅 무관 검색은 결론에서 뺀다.** 주가·주식·배당(투자 관심)이나 채용·연봉처럼 소비자가 아닌 투자자·구직자가 찾는 검색은 "
                 "경로 맵에는 그대로 보이지만 유사점·차이점 후보 · 중요도 · SERP · 할 일에서 제외했다. 요약에서 한 줄로 '마케팅 대상이 아니라 뺐다'고만 밝히고, "
                 "차이점 제목·할 일에는 쓰지 않는다. 이번에 뺀 키워드: " + ", ".join(f"{k}({NM_LABEL['kr'].get(r, r)})" for k, r in plan["nonMkt"].items()))

    L.append("")
    for nm, S in ((nA, A), (nB, B)):
        L.append(f"## {nm} · 시드 「{S['seed']}」 · 경로 {S['pathCount']}개 · 키워드 {S['keywordCount']}개 · 월 검색량(현재) {fmt(S['seedVolume'])}")
        L.append(f"평균 단계 수 · 시드 앞 {S['avgBefore']} · 시드 뒤 {S['avgAfter']}")
        L.append("바로 다음 검색 (" + ("현재 " if plan["mode"] == "time" else "") + "월 검색량): " + "; ".join(f"{k} ({fmt(vol.get(k, 0))})" for k in sorted((k for k, _ in S["next"]), key=lambda k: -vol.get(k, 0))[:12]))
        if S["prev"]:
            L.append("바로 앞 검색 (" + ("현재 " if plan["mode"] == "time" else "") + "월 검색량): " + "; ".join(f"{k} ({fmt(vol.get(k, 0))})" for k in sorted((k for k, _ in S["prev"]), key=lambda k: -vol.get(k, 0))[:8]))
        ranked = sorted(S["paths"], key=lambda p: -sum(vol.get(k, 0) for k in p))[:20]
        L.append("대표 경로 (검색량 합 상위 20):")
        L += ["  " + " → ".join(p) for p in ranked]
        L.append("")
    L.append("## 검색량으로 본 크기 (keyword_info · 시점 비교의 과거 쪽은 그 시점 3개월 평균)")
    L.append(f"- 시드 월 검색량: {nA} 「{A['seed']}」 {fmt(A['seedVolume'])} · {nB} 「{B['seed']}」 {fmt(B['seedVolume'])}")
    ser = (plan.get("seedSeries") or {}).get("B") or []
    if ser:
        L.append("- 「" + B["seed"] + "」 최근 월별 검색량: " + ", ".join(f"{m} {fmt(v)}" for m, v in ser))
    L.append("- 크기는 갈래 키워드의 월 검색량으로만 말한다.")
    L.append("- 중요도(높음·중간·낮음) = 경로 변화마다 한쪽에만 있는 갈래 키워드의 월 검색량 합을 가장 큰 변화와 비교한 것.")
    L.append("")
    L.append("## 경로 변화 (C1… · 코드 계산 · 중요도 순) · 차이점은 이 단위로 쓴다")
    L.append("같은 경로(시드 앞뒤로 같은 순서)가 갈라지는 지점마다, 한쪽에만 있는 갈래와 그 갈래가 이어지는 다음 검색, 다른 쪽에 있던 키워드로 다시 합류하는지를 보여 준다.")
    for c in plan.get("changes") or []:
        where = "시드 뒤" if c["dir"] == "after" else "시드 앞"
        anchor = seq_of(A["seed"] if A["seed"] == B["seed"] else f"{A['seed']}/{B['seed']}", c, "…")
        gname = {"high": "높음", "mid": "중간", "low": "낮음"}.get(c.get("grade"), "-")
        L.append(f"### {c['id']} · 중요도 {gname} · {where} · 갈라지는 지점: {' → '.join(anchor)} · 한쪽에만 있는 갈래 월 검색량 합 {nA} {fmt(c.get('flowA', 0))} · {nB} {fmt(c.get('flowB', 0))}")
        for tag, items, S in ((nA + "에만", c["a"], A), (nB + "에만", c["b"], B)):
            for it in items:
                p = " → ".join(seq_of(S["seed"], c, it["k"], side="A" if S is A else "B"))
                lab = "이어서" if c["dir"] == "after" else "그 전에"
                mg = f" · 다른 쪽에도 있는 키워드로 합류: {', '.join(it['merge'])}" if it["merge"] else ""
                nmr = it.get("nm")
                if nmr:
                    L.append(f"- {tag}: {p} — **마케팅 무관({NM_LABEL['kr'].get(nmr, nmr)}) · 크기 합·중요도·SERP·할 일에서 제외** (월 검색량 {fmt(it.get('vol', 0))})")
                    continue
                L.append(f"- {tag}: {p} (「{it['k']}」 월 검색량 {fmt(it.get('vol', 0))})" + (f" · {lab}: {', '.join(k for k, _ in it['next'])}" if it["next"] else "") + mg)
        if c["kept"]:
            L.append("- 그대로인 옆 갈래 (두 쪽 모두): " + "; ".join(f"{k}{'' if k == kb else ' / ' + kb} (월 {fmt(vol.get(k, 0))})" for k, x, y, kb in c["kept"]))
    L.append("")
    sm = plan.get("similar") or []
    if sm:
        L.append("## 유사점 후보 · 두 키워드가 같은 갈래로 가는 경로 (두 쪽 갈래 키워드 월 검색량 중 작은 값 순)")
        for i, m in enumerate(sm, 1):
            def seq(path, d, seed):
                q = path if d == "after" else list(reversed(path))
                return " → ".join(([seed] + q) if d == "after" else (q + [seed]))
            if m.get("kind") == "kw":
                lab = (f"「{m['k']}」 두 쪽 경로에 모두 나옴 — {nA}: {seq(m['pathA'], m['dir'], plan['A']['seed'])} / "
                       f"{nB}: {seq(m['pathB'], m.get('dirB', m['dir']), plan['B']['seed'])}")
            else:
                pa_ = m["pathA"] if m["dir"] == "after" else list(reversed(m["pathA"]))
                lab = " → ".join(pa_) + ("" if m["k"] == m["kb"] else f" / {m['kb']}")
                lab = (f"{plan['A']['seed']} → " + lab) if m["dir"] == "after" else (lab + f" → {plan['A']['seed']}")
            kb_ = "" if m["k"] == m["kb"] else f" / 「{m['kb']}」 {fmt(m.get('vb', 0))}"
            L.append(f"{i}. {lab} — 월 검색량 「{m['k']}」 {fmt(m.get('va', 0))}{kb_}")
        L.append("")
    rk = branch_rank(plan)
    if rk:
        L.append("## 차이점 후보 · 한쪽에만 있는 갈래 (월 검색량 순 · 차이점은 이 순서를 따른다)")
        for i, r in enumerate(rk[:15], 1):
            kind = {"a": f"{nA}에만", "b": f"{nB}에만"}[r["kind"]]
            L.append(f"{i}. [{r['cid']} · {'시드 뒤' if r['dir'] == 'after' else '시드 앞'} · {kind}] {r['label']} — 「{r['k']}」 월 검색량 {fmt(r['vol'])}")
        L.append("")
    L.append("## 참고 수치 (코드 계산 · B − A)")
    def brow(r):
        nmx = " · 마케팅 무관(제외)" if r.get("nm") else ""
        if vol:
            vk = " / ".join(fmt(vol.get(x, 0)) for x in (r["k"], r.get("kb")) if x)
            side = "두 쪽" if r["a"] and r["b"] else (nA + "에만" if r["a"] else nB + "에만")
            return f"- {r['k']}{' / ' + r['kb'] if r.get('kb') else ''}: 월 검색량 {vk} · {side}{nmx}"
        return f"- {r['k']}{' / ' + r['kb'] if r.get('kb') else ''}: {'두 쪽' if r['a'] and r['b'] else (nA + '에만' if r['a'] else nB + '에만')}{nmx}"
    L.append("### 바로 다음 검색 (월 검색량 순)")
    L += [brow(r) for r in d["next"][:12]]
    if d["prev"]:
        L.append("### 바로 앞 검색 (월 검색량 순)")
        L += [brow(r) for r in d["prev"][:8]]
    lab = {"new": "새로 생김", "gone": "사라짐", "up": "증가", "down": "감소", "same": "비슷", "both": "공통", "onlyA": "A에만", "onlyB": "B에만"}
    L.append("### 경로에 나오는 키워드 (월 검색량 순)")
    L += [f"- {r['k']}: 월 검색량 {fmt(r['v'])} · {lab[r['s']]}" for r in d["kw"][:20]]
    o = d["overlap"]
    L.append(f"### 겹침 · 공통 키워드 {o['common']}개 · {nA}에만 {o['onlyA']}개 · {nB}에만 {o['onlyB']}개 · Jaccard {o['jaccard']}")
    if o["topCommon"]:
        L.append("공통 키워드 (월 검색량 순): " + "; ".join(f"{k} ({fmt(vol.get(k, 0))})" for k, x, y in o["topCommon"]))
    if d.get("cross"):
        L.append(f"A 경로에 「{B['seed']}」가 나옴: {'예' if d['cross']['bInA'] else '아니오'} · B 경로에 「{A['seed']}」가 나옴: {'예' if d['cross']['aInB'] else '아니오'}")
    L.append("")
    L.append("## SERP 근거 · 바뀐 경로 위 키워드의 AI 개요와 검색 결과 1~3위 · 저장된 현재 스냅샷" + (" (과거 시점의 SERP가 아님)" if plan["mode"] == "time" else ""))
    L.append("마케팅 할 일의 evidence 에는 아래 키워드와 source(\"aio\" 또는 \"1\"·\"2\"·\"3\")를 그대로 쓴다.")
    for x in ev:
        if not x.get("ok"):
            L.append(f"### 「{x['keyword']}」 · SERP 없음 ({x.get('reason')}) · 근거로 쓰지 말 것")
            continue
        sa, sb = x.get("share") or [0, 0]
        L.append(f"### 「{x['keyword']}」 ({x.get('change')} 경로 위 · 월 검색량 {fmt(x.get('volume'))}, SERP 수집 {str(x.get('at') or '')[:10]})")
        L.append("- AI 개요 (source \"aio\"): " + (aio_text(x["aio"]).replace("\n", " ")[:1500] if x.get("aio") else "없음 (AI 개요가 나오지 않음)"))
        for t in x.get("top") or []:
            L.append(f"- 검색 결과 {t['position']}위 (source \"{t['position']}\") [{t['site']}] {t['title']} — {t['snippet']}")
    Path(a.out).write_text("\n".join(L), encoding="utf-8")
    print(f"✓ 분석 입력 → {a.out}")


# ───────── render ─────────

TAG_RX = re.compile(r"<[^>]*>")


def clean(t, n=500):
    return TAG_RX.sub("", str(t or "")).strip()[:n]


LABELS = {
    "kr": {"title": "Context Comparison", "hTitle": "검색 맥락 비교", "hPurpose": "배경과 목적",
           "hIntroTime": "같은 키워드를 지나는 검색 경로를 과거와 현재로 나눠 두 경로 맵을 만들고, 비슷한 점 3개와 달라진 점 3개로 정리해 바로 실행할 마케팅 할 일을 제안합니다.",
           "hIntroKw": "두 키워드를 지나는 검색 경로로 두 경로 맵을 만들고, 두 키워드의 검색 맥락이 어떻게 비슷하고 다른지 3개씩 정리해 바로 실행할 마케팅 할 일을 제안합니다.",
           "modeTime": "시점 비교", "modeKw": "키워드 비교", "base": "기준", "cmp": "비교 대상", "hDate": "수집", "market": "시장", "vol": "월 검색량", "paths": "경로", "kws": "키워드",
           "now": "현재", "ago": "{n}개월 전", "summary": "요약", "diffs": "다른 점", "sims": "비슷한 점", "simT": "두 키워드가 함께 가는 갈래 (유사점)", "difT": "한쪽에만 있는 갈래 (차이점)", "commonL": "함께 가진 크기", "actions": "마케팅 관점에서 할 일", "why": "근거", "how": "실행", "basis": "수치",
           "map": "경로 맵 비교", "mapHintTime": "왼쪽이 과거, 오른쪽이 현재입니다. 각 맵은 시드를 가운데 두고 왼쪽은 그 전에, 오른쪽은 그 뒤에 검색한 것입니다. 검은색은 두 시점 모두에 있는 경로, 초록색은 과거에만, 빨간색은 현재에만 있는 경로입니다. 키워드를 누르면 두 맵에서 그 키워드를 지나는 경로가 함께 강조됩니다.",
           "mapHintKw": "왼쪽이 기준 키워드, 오른쪽이 비교 대상 키워드의 경로 맵입니다. 각 맵은 시드를 가운데 두고 왼쪽은 그 전에, 오른쪽은 그 뒤에 검색한 것입니다. 검은색은 두 키워드 모두에 있는 경로(키워드 이름을 빼고 시드 앞뒤 순서가 같은 경로), 파란색은 기준에만, 주황색은 비교 대상에만 있는 경로입니다. 키워드를 누르면 두 맵에서 함께 강조됩니다.",
           "stack": "위아래", "side": "나란히", "fit": "맞춤", "more": "개 더", "less": "− 접기", "find": "키워드 검색 (예: 조끼패딩) · Enter로 바로 찾기", "absent": "이 쪽 경로에는 없음",
           "lgBothT": "두 시점 모두", "lgBothK": "두 키워드 모두", "lgOnly": "{s}에만", "past": "과거",
           "evs": "SERP 근거", "volS": "월", "branchL": "갈래 (경로)", "viewL": "맵 보기", "findGo": "찾기", "findN": "{n}개", "expAll": "모두 펼치기", "colAll": "모두 접기", "expAllBoth": "두 맵 모두 펼치기", "colAllBoth": "두 맵 모두 접기", "viewBoth": "나란히", "viewOnly": "{s}만 크게", "expand": "크게", "shrink": "나란히", "presY": "있음", "presN": "없음", "bothKw": "두 쪽 경로에 모두 나옴 (자리는 다름)", "kindL": "구분", "after": "시드 뒤", "before2": "시드 앞", "shareL": "경로 비중", "basisNote": "결론과 순서는 경로의 월 검색량(갈래 키워드의 월 검색량)으로 정했습니다. 경로가 표본에서 몇 번 나왔는지(경로 비중)는 판단에 쓰지 않습니다.", "aioL": "AI 개요", "rankL": "{n}위", "raw": "원문", "then": "이어서", "before": "그 전에", "merge": "다시 합류:", "imp": "검색량으로 본 유사점과 차이점", "impHint": "왼쪽은 두 키워드가 함께 가는 갈래(유사점)를 두 쪽 갈래 키워드의 월 검색량 중 작은 값이 큰 순으로, 오른쪽은 한쪽에만 있는 갈래(차이점)를 그 키워드의 월 검색량 순으로 보여 줍니다. 경로 비중(표본 경로 수)은 쓰지 않습니다. 마케팅 무관 검색(주가·채용 등)은 뺐습니다. 시점 비교의 과거 쪽 검색량은 그 시점 3개월 평균입니다.", "gHigh": "중요도 높음", "gMid": "중요도 중간", "gLow": "중요도 낮음", "flow": "월 검색량", "pm": "/월", "volL": "월 검색량", "colC": "경로 변화", "colImp": "중요도", "trend": "월별 검색량",
           "tbl": "바로 앞뒤 검색 비교 (월 검색량)", "tblNext": "바로 다음 검색", "tblPrev": "바로 앞 검색", "tblK": "키워드", "tblD": "차이",
           "overlap": "공통 키워드 {c}개 · {a}에만 {x}개 · {b}에만 {y}개",
           "foot": "경로는 리스닝마인드 패스파인더 표본이며 크기는 월 검색량으로 봅니다. SERP는 저장된 Google 현재 스냅샷입니다. 해석은 위 데이터만 근거로 작성했습니다."},
    "us": {"title": "Context Comparison", "hTitle": "Search Context Comparison", "hPurpose": "Background and purpose",
           "hIntroTime": "Builds two path maps for the same keyword — a past time point and now — sums up 3 similarities and 3 changes, and proposes marketing actions you can run right away.",
           "hIntroKw": "Builds path maps for two keywords, sums up 3 similarities and 3 differences in their search contexts, and proposes marketing actions you can run right away.",
           "modeTime": "Time comparison", "modeKw": "Keyword comparison", "base": "Base", "cmp": "Compared", "hDate": "Collected", "market": "Market", "vol": "Monthly volume", "paths": "paths", "kws": "keywords",
           "now": "Now", "ago": "{n} months ago", "summary": "Summary", "diffs": "Differences", "sims": "Similarities", "simT": "Branches both keywords take (similarities)", "difT": "Branches only one side takes (differences)", "commonL": "Shared size", "actions": "Marketing to-dos", "why": "Why", "how": "How", "basis": "Numbers",
           "map": "Path maps side by side", "mapHintTime": "Left is the past, right is now. In each map the seed sits in the middle: searches before it on the left, after it on the right. Black paths exist at both time points, green only in the past, red only now. Click a keyword to highlight its paths in both maps.",
           "mapHintKw": "Left is the base keyword, right is the compared keyword. In each map the seed sits in the middle: searches before it on the left, after it on the right. Black paths exist for both keywords (same steps around the seed, ignoring the keyword name), blue only for the base, orange only for the compared keyword. Click a keyword to highlight it in both maps.",
           "stack": "Stacked", "side": "Side by side", "fit": "Fit", "more": " more", "less": "− collapse", "find": "Search a keyword · Enter to jump", "absent": "Not on this side's paths",
           "lgBothT": "At both time points", "lgBothK": "For both keywords", "lgOnly": "Only {s}", "past": "past",
           "evs": "SERP evidence", "volS": "mo", "branchL": "Branch (path)", "viewL": "Map view", "findGo": "Find", "findN": "{n} found", "expAll": "Expand all", "colAll": "Collapse all", "expAllBoth": "Expand both maps", "colAllBoth": "Collapse both maps", "viewBoth": "Side by side", "viewOnly": "{s} only (large)", "expand": "Enlarge", "shrink": "Side by side", "presY": "yes", "presN": "no", "bothKw": "appears on both sides (at different steps)", "kindL": "Type", "after": "after the seed", "before2": "before the seed", "shareL": "path share", "basisNote": "Conclusions and their order are based on each path's monthly search volume (the branch keyword's volume). How often a path appears in the sample (path share) is not used.", "aioL": "AI Overview", "rankL": "#{n}", "raw": "Excerpt", "then": "then", "before": "before that", "merge": "rejoins:", "imp": "Similarities and differences by search volume", "impHint": "Left: branches both keywords take (similarities), ordered by the smaller of the two branch keywords' monthly volumes. Right: branches only one side takes (differences), ordered by that keyword's monthly volume. Path share (sampled path counts) is not used. Non-marketing searches (stock price, jobs…) are excluded. In time mode the past side uses the 3-month average at that time.", "gHigh": "High", "gMid": "Medium", "gLow": "Low", "flow": "Monthly volume", "pm": "/mo", "volL": "Monthly volume", "colC": "Path change", "colImp": "Importance", "trend": "Monthly volume",
           "tbl": "Searches right before and after (monthly volume)", "tblNext": "Searched right after", "tblPrev": "Searched right before", "tblK": "Keyword", "tblD": "Diff",
           "overlap": "{c} shared keywords · {x} only in {a} · {y} only in {b}",
           "foot": "Paths are a ListeningMind PathFinder sample. Shares are relative to each side's path count; SERPs are stored current Google snapshots. Interpretation from the data above only."},
    "jp": {"title": "Context Comparison", "hTitle": "検索コンテキスト比較", "hPurpose": "背景と目的",
           "hIntroTime": "同じキーワードを通る検索経路を過去と現在に分けて2つの経路マップを作り、共通点3つと変化3つにまとめて、すぐ実行できるマーケティング施策を提案します。",
           "hIntroKw": "2つのキーワードを通る検索経路で経路マップを作り、検索コンテキストの共通点と違いを3つずつまとめて、すぐ実行できるマーケティング施策を提案します。",
           "modeTime": "時点比較", "modeKw": "キーワード比較", "base": "基準", "cmp": "比較対象", "hDate": "収集", "market": "市場", "vol": "月間検索数", "paths": "経路", "kws": "キーワード",
           "now": "現在", "ago": "{n}か月前", "summary": "要約", "diffs": "違い", "sims": "共通点", "simT": "両方が進む分岐（共通点）", "difT": "片側だけの分岐（違い）", "commonL": "共通の大きさ", "actions": "マーケティング観点のやること", "why": "根拠", "how": "実行", "basis": "数値",
           "map": "経路マップ比較", "mapHintTime": "左が過去、右が現在です。各マップはシードを中央に、左はその前、右はその後の検索です。黒は両時点にある経路、緑は過去のみ、赤は現在のみの経路です。キーワードを押すと両方のマップで強調されます。",
           "mapHintKw": "左が基準キーワード、右が比較対象キーワードの経路マップです。黒は両方にある経路、青は基準のみ、オレンジは比較対象のみの経路です。キーワードを押すと両方のマップで強調されます。",
           "stack": "上下", "side": "左右", "fit": "全体", "more": "件", "less": "− 折りたたむ", "find": "キーワード検索 · Enterで移動", "absent": "こちらの経路にはありません",
           "lgBothT": "両時点にある", "lgBothK": "両キーワードにある", "lgOnly": "{s}のみ", "past": "過去",
           "evs": "SERP根拠", "volS": "月", "branchL": "分岐（経路）", "viewL": "マップ表示", "findGo": "検索", "findN": "{n}件", "expAll": "すべて展開", "colAll": "すべて折りたたむ", "expAllBoth": "両方のマップを展開", "colAllBoth": "両方のマップを折りたたむ", "viewBoth": "左右に並べる", "viewOnly": "{s}だけ拡大", "expand": "拡大", "shrink": "並べる", "presY": "あり", "presN": "なし", "bothKw": "両側の経路に登場（位置は異なる）", "kindL": "区分", "after": "シードの後", "before2": "シードの前", "shareL": "経路比率", "basisNote": "結論と順序は経路の月間検索数（分岐キーワードの月間検索数）で決めています。サンプル内の出現頻度（経路比率）は判断に使いません。", "aioL": "AIによる概要", "rankL": "{n}位", "raw": "原文", "then": "続いて", "before": "その前に", "merge": "再合流:", "imp": "検索数で見た共通点と違い", "impHint": "左は両方が進む分岐（共通点）を両側の分岐キーワード月間検索数の小さい方が大きい順に、右は片側だけの分岐（違い）をそのキーワードの月間検索数順に示します。経路比率（サンプル経路数）は使いません。マーケティング対象外の検索（株価・採用など）は除外しています。時点比較の過去側は当時の3か月平均です。", "gHigh": "重要度 高", "gMid": "重要度 中", "gLow": "重要度 低", "flow": "月間検索数", "pm": "/月", "volL": "月間検索数", "colC": "経路変化", "colImp": "重要度", "trend": "月別検索数",
           "tbl": "直前・直後の検索の比較（月間検索数）", "tblNext": "直後の検索", "tblPrev": "直前の検索", "tblK": "キーワード", "tblD": "差",
           "overlap": "共通キーワード{c}件 · {a}のみ{x}件 · {b}のみ{y}件",
           "foot": "経路はListeningMind PathFinderのサンプルです。比率は各側の経路数に対する割合、SERPは保存された現在のGoogleスナップショットです。解釈は上記データのみを根拠にしています。"},
}

JS_T = {
    "kr": {"noRuntime": "이 화면(파일 미리보기)에서는 페이지가 Claude를 직접 부를 수 없어, 「경로 분석」과 질문은 분석 요청을 복사해 드립니다. Claude 대화창에 붙여 넣으면 분석합니다. 페이지 안에서 바로 답을 받으려면 Claude.ai 페이지로 게시해 여세요.",
           "noSample": "Claude 연결이 필요합니다. 페이지에서 Claude 사용을 허용한 뒤 다시 보내 주세요.",
           "rate": "요청이 많아 잠시 멈췄습니다. 조금 뒤 다시 보내 주세요.", "failed": "답을 만들지 못했습니다. 다시 보내 주세요.",
           "permBtn": "권한 설정 열기", "permMenu": "아티팩트 상단의 권한(Permissions) 메뉴에서 Claude 사용을 허용해 주세요.",
           "langName": "한국어", "chat": "경로·마케팅 질문", "chatHint": "두 맵의 경로 데이터와 차이를 근거로 답합니다", "send": "보내기",
           "chatPh": "예: 현재 새로 생긴 흐름을 잡으려면 어떤 콘텐츠가 필요해? (Enter로 보내기)",
           "chatEmpty": "맵이나 표에서 키워드를 고르거나, 아래에 경로와 마케팅 실행에 대해 질문하세요. 답은 이 페이지의 두 경로 데이터와 차이를 근거로 합니다.",
           "selNone": "키워드를 고르면 두 쪽의 경로와 월 검색량이 질문에 함께 들어갑니다.", "unsel": "선택 해제", "selected": "선택한 키워드",
           "sgBig": "가장 큰 차이는 뭐야?", "sgNewTime": "최근에 새로 생긴 흐름은?", "sgNewKw": "두 키워드를 찾는 사람은 어떻게 달라?",
           "sgAct": "이 차이로 이번 달에 할 마케팅 3가지는?", "sgK1": "「{k}」는 두 쪽에서 어떻게 달라?", "sgK2": "「{k}」 앞뒤 검색을 비교해줘", "sgK3": "「{k}」로 할 수 있는 마케팅은?",
           "chatPrompt": "너는 검색 경로 분석가이자 마케터다. 아래는 리스닝마인드 패스파인더에서 뽑은 두 경로 묶음과 코드가 계산한 차이다. 이 데이터만 근거로 사용자의 질문에 짧고 분명하게 답해라.\n\n[데이터]\n{ctx}\n\n[앞선 대화]\n{hist}\n\n[질문]\n{q}\n\n규칙: 데이터에 없는 사실을 지어내지 마라. 크기와 중요도는 데이터에 있는 월 검색량으로만 말하고, 경로 비중·경로 수는 쓰지 마라. 키워드는 「」로 감싸 원문 그대로 써라. 마케팅 실행을 물으면 콘텐츠·SERP 노출·상품 페이지·광고 키워드처럼 구체적으로 써라. SERP 근거는 「키워드」 AI 개요, 「키워드」 검색 결과 N위(사이트명)처럼 말로 써라. 3~6문장이나 짧은 줄 목록으로 답하고 마크다운 제목·표·굵게는 쓰지 마라. 답변 언어: {lang}."},
    "us": {"noRuntime": "In this view (file preview) the page cannot call Claude, so path analysis and questions copy an analysis request for you to paste into your Claude chat. Publish the report as a Claude.ai page to get answers inside the page.",
           "noSample": "Claude access is needed. Allow Claude on this page and send again.",
           "rate": "Too many requests. Try again shortly.", "failed": "Could not create an answer. Send again.",
           "permBtn": "Open permissions", "permMenu": "Allow Claude in the artifact's Permissions menu.",
           "langName": "English", "chat": "Ask about paths and marketing", "chatHint": "Answers use both maps' path data and the computed differences", "send": "Send",
           "chatPh": "e.g. What content would catch the newly appeared flow? (Enter to send)",
           "chatEmpty": "Pick a keyword on a map or in the table, or ask about the paths and marketing below. Answers use this page's two path sets and their differences.",
           "selNone": "Pick a keyword and its paths and monthly volume on both sides go into the question.", "unsel": "Clear", "selected": "Selected keyword",
           "sgBig": "What is the biggest difference?", "sgNewTime": "Which flows appeared recently?", "sgNewKw": "How do the people searching the two keywords differ?",
           "sgAct": "Three marketing moves for this month from these differences?", "sgK1": "How does “{k}” differ between the two?", "sgK2": "Compare the searches before and after “{k}”", "sgK3": "What marketing can I do with “{k}”?",
           "chatPrompt": "You are a search-path analyst and marketer. Below are two ListeningMind PathFinder path sets and the differences computed by code. Answer the user's question briefly and clearly using only this data.\n\n[Data]\n{ctx}\n\n[Previous turns]\n{hist}\n\n[Question]\n{q}\n\nRules: do not invent facts. Speak of size and importance only with the monthly search volumes in the data; do not use path shares or path counts. Wrap keywords in 「」 exactly as written. For marketing questions be concrete (content, SERP visibility, product pages, ad keywords). Cite SERP evidence in words, like “keyword” AI overview or “keyword” organic result #N (site). Answer in 3-6 sentences or a short line list, no markdown headings, tables or bold. Answer language: {lang}."},
    "jp": {"noRuntime": "この画面（ファイルのプレビュー）ではページからClaudeを直接呼べないため、経路分析と質問は分析リクエストをコピーします。Claudeの会話欄に貼り付けてください。ページ内で回答を得るにはClaude.aiのページとして公開して開いてください。",
           "noSample": "Claudeの接続が必要です。ページでClaudeの利用を許可してから再度送信してください。",
           "rate": "リクエストが多いため一時停止しました。", "failed": "回答を作成できませんでした。",
           "permBtn": "権限設定を開く", "permMenu": "アーティファクトの権限メニューでClaudeを許可してください。",
           "langName": "日本語", "chat": "経路・マーケティングの質問", "chatHint": "2つのマップの経路データと差分を根拠に答えます", "send": "送信",
           "chatPh": "例：新しく出てきた流れを取るにはどんなコンテンツが必要？（Enterで送信）",
           "chatEmpty": "マップや表でキーワードを選ぶか、下に経路とマーケティング施策について質問してください。回答はこのページの2つの経路データと差分に基づきます。",
           "selNone": "キーワードを選ぶと、両側の経路と月間検索数が質問に含まれます。", "unsel": "選択解除", "selected": "選択したキーワード",
           "sgBig": "一番大きな違いは？", "sgNewTime": "最近新しく出てきた流れは？", "sgNewKw": "2つのキーワードを検索する人はどう違う？",
           "sgAct": "この違いから今月やるべき施策を3つ", "sgK1": "「{k}」は両側でどう違う？", "sgK2": "「{k}」の前後の検索を比較して", "sgK3": "「{k}」でできるマーケティングは？",
           "chatPrompt": "あなたは検索経路のアナリスト兼マーケターです。以下はListeningMind PathFinderの2つの経路セットとコードで計算した差分です。このデータだけを根拠に、質問に短く明確に答えてください。\n\n[データ]\n{ctx}\n\n[これまでの会話]\n{hist}\n\n[質問]\n{q}\n\nルール：データにない事実を作らない。大きさと重要度はデータの月間検索数だけで語り、経路比率・経路数は使わない。キーワードは「」で原文のまま囲む。施策の質問にはコンテンツ・SERP露出・商品ページ・広告キーワードのように具体的に答える。SERPの根拠は「キーワード」AIによる概要、「キーワード」検索結果N位（サイト名）のように言葉で書く。3〜6文か短い箇条で答え、見出し・表・太字は使わない。回答言語：{lang}。"},
}

GPT_T = {
    "kr": {"chatHint": "질문하면 이 페이지의 두 경로 데이터와 차이를 담은 요청문이 복사됩니다", "send": "요청문 만들기",
           "chatPh": "예: 현재 새로 생긴 흐름을 잡으려면 어떤 콘텐츠가 필요해? (Enter로 요청문 만들기)",
           "chatEmpty": "맵이나 표에서 키워드를 고르거나, 아래에 질문을 입력하세요. 두 경로 데이터와 차이를 담은 요청문이 복사되니 ChatGPT 대화창에 붙여 넣으면 답을 받을 수 있습니다.",
           "gptCopied": "요청문을 복사했습니다. ChatGPT 대화창에 붙여 넣어 보내세요.", "gptCopyFail": "자동 복사가 막혔습니다. 아래 요청문을 선택해 복사한 뒤 ChatGPT 대화창에 붙여 넣으세요.", "gptCopy": "다시 복사",
           "foot": "경로는 리스닝마인드 패스파인더 표본이며 크기는 월 검색량으로 봅니다. SERP는 저장된 Google 현재 스냅샷입니다. 요약·차이·할 일은 위 데이터만 근거로 ChatGPT가 작성했습니다."},
    "us": {"chatHint": "Asking copies a request with this page's two path sets and differences", "send": "Build request",
           "chatPh": "e.g. What content would catch the newly appeared flow? (Enter to build the request)",
           "chatEmpty": "Pick a keyword on a map or in the table, or type a question below. A request with both path sets and their differences is copied; paste it into your ChatGPT chat.",
           "gptCopied": "Request copied. Paste it into your ChatGPT chat and send it.", "gptCopyFail": "Automatic copy was blocked. Select the request below, copy it and paste it into your ChatGPT chat.", "gptCopy": "Copy again",
           "foot": "Paths are a ListeningMind PathFinder sample. Shares are relative to each side's path count; SERPs are stored current Google snapshots. Summary, differences and to-dos were written by ChatGPT from the data above only."},
    "jp": {"chatHint": "質問すると、このページの2つの経路データと差分を含むリクエストがコピーされます", "send": "リクエスト作成",
           "chatPh": "例：新しく出てきた流れを取るにはどんなコンテンツが必要？（Enterでリクエスト作成）",
           "chatEmpty": "マップや表でキーワードを選ぶか、下に質問を入力してください。経路データと差分を含むリクエストがコピーされるので、ChatGPTの会話欄に貼り付けてください。",
           "gptCopied": "リクエストをコピーしました。ChatGPTの会話欄に貼り付けて送信してください。", "gptCopyFail": "自動コピーがブロックされました。下のリクエストを選択してコピーし、ChatGPTの会話欄に貼り付けてください。", "gptCopy": "もう一度コピー",
           "foot": "経路はListeningMind PathFinderのサンプルです。比率は各側の経路数に対する割合、SERPは保存された現在のGoogleスナップショットです。要約・違い・やることは上記データのみを根拠にChatGPTが作成しました。"},
}

# 공용 스타일 · lm-search-context 와 같은 토큰과 모양 (헤더 카드 · 채팅 · 칩)
CSS_BASE = """
:root{--bg:#F7F8FA;--panel:#FFFFFF;--fg:#1E2A3A;--muted:#586882;--line:#E3E8F2;--chip:#F7F8FA;--accent:#7F18FF;--hl:#FF247A;--ok:#2e8b57;--part:#8A6600;--bad:#C43D2F;--notice:#7F18FF;--notice-bg:#FEF9FF;--cover-a:rgb(10,5,16);--cover-b:rgb(26,8,48);--cover-c:rgb(13,21,40);--glow-1:rgba(127,24,255,.33);--glow-2:rgba(24,140,255,.18);--radius:12px;--shadow-xs:0 1px 2px rgba(30,42,58,.04);
--sans:"Noto Sans KR","Pretendard","Noto Sans JP",system-ui,-apple-system,"Segoe UI",sans-serif;--mono:ui-monospace,"SF Mono",Menlo,monospace;color-scheme:light}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#14171c;--panel:#1c2027;--fg:#e6e9ee;--muted:#9aa3b2;--line:#2c323c;--chip:#262b34;--accent:#7f9cff;--hl:#ff8a6b;--ok:#5cc28a;--part:#e0a84b;--bad:#ff8a7c;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#14171c;--panel:#1c2027;--fg:#e6e9ee;--muted:#9aa3b2;--line:#2c323c;--chip:#262b34;--accent:#7f9cff;--hl:#ff8a6b;--ok:#5cc28a;--part:#e0a84b;--bad:#ff8a7c;color-scheme:dark}
/* 헤더 카드 · 공용 리포트(_core/styles/report-shell.css)와 같은 모양 */
.dash-card{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);box-shadow:var(--shadow-xs);overflow:hidden}
.dash-cover{background:linear-gradient(135deg,var(--cover-a) 0%,var(--cover-b) 50%,var(--cover-c) 100%);padding:22px 28px;position:relative;overflow:hidden}
.dash-cover::before{content:"";position:absolute;top:-50px;right:-30px;width:200px;height:200px;background:radial-gradient(circle,var(--glow-1) 0%,transparent 70%);pointer-events:none}
.dash-cover::after{content:"";position:absolute;bottom:-30px;left:35%;width:160px;height:160px;background:radial-gradient(circle,var(--glow-2) 0%,transparent 70%);pointer-events:none}
.dash-eyebrow{font-size:11px;font-weight:600;color:rgba(255,255,255,.4);letter-spacing:.06em;text-transform:uppercase;margin-bottom:6px;position:relative}
.dash-title{font-size:20px;font-weight:700;color:#fff;line-height:1.35;margin:0 0 8px;position:relative}
.dash-seed{font-size:13px;color:rgba(255,255,255,.55);position:relative}
.dash-meta{font-size:11px;color:rgba(255,255,255,.35);margin-top:12px;position:relative}
.dash-purpose{padding:20px 24px;background:var(--bg);border-top:1px solid var(--line)}
.dash-purpose b{display:block;font-size:11px;font-weight:700;color:var(--fg);letter-spacing:.08em;margin-bottom:4px}
.dash-purpose p{font-size:14px;line-height:1.7;margin:0}

:root{box-sizing:border-box;padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.6 var(--sans)}
/* 스크롤바 · 공용 렌더러(_core/styles/design-tokens.css 의 Global Scrollbar)와 같은 모양.
   이 스킬은 standalone 이라 그 파일을 안 받으므로 여기 옮겨 적는다. 안 넣으면 스킬 페이지
   미리보기(iframe) 에 이 리포트만 스크롤바가 드러나 다른 7종과 달라 보인다. */
*{scrollbar-width:thin;scrollbar-color:transparent transparent}
.is-scrolling{scrollbar-color:var(--line) transparent}
::-webkit-scrollbar{width:5px;height:5px}
::-webkit-scrollbar-track{background:transparent}
::-webkit-scrollbar-thumb{background:transparent;border-radius:4px}
.is-scrolling::-webkit-scrollbar-thumb{background:var(--line)}
.wrap{max-width:1280px;margin:0 auto;padding:24px 18px 48px;display:flex;flex-direction:column;gap:14px}
h1{font-size:22px;margin:0}h2{font-size:15px;margin:0 0 10px}h3{font-size:13px;margin:0 0 6px}
.muted{color:var(--muted)}.mono{font-family:var(--mono);font-variant-numeric:tabular-nums}
.box{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:16px 18px}
.kpis{display:flex;flex-wrap:wrap;gap:8px}.kpi{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:6px 12px}
.kpi small{display:block;color:var(--muted);font-size:11.5px}.kpi b{font-size:15px}
.acts{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(380px,100%),1fr));gap:10px;margin-top:10px}
.act{border:1px solid var(--line);border-radius:8px;padding:12px;background:var(--bg);display:flex;flex-direction:column;gap:6px;font-size:13px;min-width:0;overflow-wrap:anywhere}
.act b.t{font-size:14px}.act .lab{font:600 11px var(--sans);color:var(--muted)}
.chip{display:inline-block;border:1px solid var(--accent);color:var(--accent);background:var(--panel);border-radius:12px;padding:0 8px;font-size:12px;margin:2px 4px 0 0;cursor:pointer}
.chip:hover{background:var(--accent);color:var(--panel)}
.no{font:600 11px var(--mono);color:var(--panel);background:var(--accent);border-radius:4px;padding:0 5px;margin-right:6px}
.mapgrid{display:grid;grid-template-columns:1fr;gap:12px;align-items:start}
.find{display:flex;gap:6px;align-items:center;margin:0 0 8px;flex-wrap:wrap}.find .fcount{font-size:12px}.fi .tg2{font-style:normal;margin-left:4px}
.pm .nd.found circle{r:9;stroke:var(--hl);stroke-width:3}.pm .nd.found text{font-weight:800}
.find input{flex:1;min-width:180px;font:13px var(--sans);background:var(--bg);color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:6px 10px}
.btn{border:1px solid var(--line);background:var(--panel);color:var(--fg);border-radius:6px;font:600 12.5px var(--sans);padding:5px 10px;cursor:pointer}
.btn:hover{border-color:var(--accent)}.btn.pri{background:var(--accent);border-color:var(--accent);color:var(--panel)}.btn:disabled{opacity:.5;cursor:default}
.flist{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:4px;max-height:170px;overflow:auto;margin:0 0 8px}
.flist[hidden]{display:none}
.fi{display:flex;justify-content:space-between;gap:6px;text-align:left;border:1px solid var(--line);background:var(--bg);color:var(--fg);border-radius:6px;padding:3px 8px;font:12.5px var(--sans);cursor:pointer;min-width:0}
.fi:hover{border-color:var(--accent)}.fi .k{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.fi .v{font:500 11px var(--mono);opacity:.7}
.panel{border:1px solid var(--line);border-radius:8px;background:var(--bg);display:flex;flex-direction:column}
.phead{display:flex;justify-content:space-between;align-items:center;padding:6px 10px;border-bottom:1px solid var(--line);font-size:13px;gap:8px}
.zoom{display:inline-flex;gap:4px}.zoom button{border:1px solid var(--line);background:var(--panel);color:var(--fg);border-radius:6px;font:600 13px var(--sans);min-width:30px;height:28px;padding:0 8px;cursor:pointer}
.stage{height:420px;cursor:grab;touch-action:none;user-select:none}.stage.grabbing{cursor:grabbing}.stage svg{width:100%;height:100%;display:block}
.pm text{font:12px var(--sans);fill:var(--fg)}
.pm .lk{fill:none;stroke:var(--accent);stroke-opacity:.4}
.pm .nd{cursor:pointer}.pm .nd circle{fill:var(--panel);stroke:var(--accent);stroke-width:1.5}
.pm .nd.more text{fill:var(--accent);font-weight:700;text-decoration:underline}.pm .nd.more circle{fill:var(--accent)}
.pm .nd.focus circle{fill:var(--accent)}.pm .nd.focus text{font-weight:700;font-size:13px}
.pm .nd:hover text{fill:var(--hl)}
.pm.hov .lk{stroke-opacity:.1}.pm.hov .nd{opacity:.3}.pm.hov .lk.hv{stroke:var(--hl);stroke-opacity:.9}.pm.hov .nd.hv{opacity:1}.pm.hov .nd.hv text{fill:var(--hl);font-weight:700}
.pop{position:fixed;z-index:50;background:var(--panel);color:var(--fg);border:1px solid var(--line);border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,.18);padding:10px 12px;font-size:13px;max-width:320px;max-height:min(60vh,420px);overflow:auto;display:flex;flex-direction:column;gap:6px}
.pop[hidden]{display:none}.pop .px{position:absolute;top:4px;right:6px;border:0;background:transparent;color:var(--muted);font-size:16px;line-height:1;cursor:pointer;padding:2px 4px}.pop .px:hover{color:var(--fg)}.pop{padding-right:26px}
.seg2{display:inline-flex;background:var(--chip);border-radius:8px;padding:2px;gap:2px;margin-left:8px;vertical-align:middle}
.seg2 button{border:0;background:transparent;color:var(--muted);font:600 12px var(--sans);padding:3px 9px;border-radius:6px;cursor:pointer}
.seg2 button[aria-pressed="true"]{background:var(--panel);color:var(--fg);box-shadow:0 1px 2px rgba(0,0,0,.12)}
.zoom #poptog{font-size:12px}.zoom #poptog[aria-pressed="false"]{color:var(--muted);text-decoration:line-through}.pop .ph{font-weight:700}.pop .pm2{color:var(--muted);font-size:12px}
.pop .hk{display:flex;justify-content:space-between;gap:8px;border:1px solid var(--line);background:var(--bg);color:var(--fg);border-radius:6px;padding:3px 8px;font:12.5px var(--sans);cursor:pointer;text-align:left}
.pop .hk:hover{border-color:var(--accent)}.pop .hk span:last-child{font:500 11px var(--mono);opacity:.7}
.pop .pb{display:flex;gap:6px;flex-wrap:wrap}
.ho{display:flex;flex-direction:column;gap:6px}.ho textarea{width:100%;box-sizing:border-box;min-height:120px;font:12px/1.45 var(--mono);color:var(--fg);background:var(--bg);border:1px solid var(--line);border-radius:6px;padding:8px;resize:vertical}.ho .hb{display:flex;gap:6px;align-items:center;flex-wrap:wrap}
.pop .crumb span.cur{background:transparent;color:var(--fg);border:1.5px solid var(--fg);font-weight:700}
.pm .lk.sel{stroke:var(--hl);stroke-opacity:1}.pm.hov .lk.sel{stroke-opacity:1;stroke-width:4px}
.pm.selmode .lk{stroke-opacity:.07}.pm.selmode .nd{opacity:.22}.pm.selmode .lk.sel{stroke-opacity:1}.pm.selmode .nd.sel,.pm.selmode .nd.focus{opacity:1}.pm.selmode .nd:not(.sel):hover text{fill:var(--fg)}.pm .nd.sel circle{stroke:var(--hl);stroke-width:3;fill:var(--hl)}.pm .nd.sel text{fill:var(--hl);font-weight:700}
.pm .nd.saved circle{stroke-width:3}
.side{display:flex;flex-direction:column;gap:10px}
.chat{padding:12px 14px;display:flex;flex-direction:column;gap:10px}.chat-h{display:flex;flex-wrap:wrap;gap:4px 12px;align-items:baseline}.chat-h h2{margin:0}
.selbar{display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center;padding:8px 10px;border:1px solid var(--line);border-radius:8px;background:var(--bg);font-size:13px}
.selbar .lab,.anah .lab{font:600 11px var(--sans);color:var(--muted)}.selbar .bb{display:flex;gap:6px;margin-left:auto}
.thread{display:flex;flex-direction:column;gap:10px;max-height:min(70vh,640px);overflow:auto;padding:2px}
.thread .empty{color:var(--muted);font-size:13px;padding:10px 0}
.mu{align-self:flex-end;max-width:80%;background:var(--accent);color:var(--panel);border-radius:12px 12px 2px 12px;padding:7px 12px;font-size:13px;display:flex;flex-direction:column;gap:4px}
.mu .crumb span{background:rgba(255,255,255,.18);color:inherit;border-color:transparent}.mu .crumb span.cur{background:var(--panel);color:var(--accent)}.mu .crumb span.seed{color:inherit;background:transparent;border-color:rgba(255,255,255,.55)}.mu .crumb i{color:inherit;opacity:.7}
.ma{align-self:flex-start;max-width:92%;background:var(--bg);border:1px solid var(--line);border-radius:12px 12px 12px 2px;padding:9px 12px;font-size:13px}
.ma .tx{white-space:pre-wrap;line-height:1.65}.ma .chip{margin:0 2px}
.ma.ana{max-width:100%;width:100%;border-left:4px solid var(--accent)}.anah{display:flex;flex-wrap:wrap;gap:4px 8px;align-items:center;margin-bottom:4px}
.sug{display:flex;flex-wrap:wrap;gap:6px}.sgb{border:1px dashed var(--line);background:var(--panel);color:var(--fg);border-radius:14px;padding:3px 10px;font:12.5px var(--sans);cursor:pointer}.sgb:hover{border-color:var(--accent)}
.cin{display:flex;gap:8px;align-items:flex-end}.cin textarea{flex:1;min-height:42px;max-height:160px;resize:vertical;font:13px var(--sans);background:var(--bg);color:var(--fg);border:1px solid var(--line);border-radius:8px;padding:8px 10px}
.crumb{display:flex;flex-wrap:wrap;gap:3px 4px;align-items:center;font-size:12.5px}
.crumb span{background:var(--chip);border-radius:4px;padding:1px 6px;border:1px solid transparent}.crumb span.seed{background:transparent;border-color:var(--line);color:var(--muted)}.crumb span.cur{background:var(--accent);color:var(--panel);font-weight:700}
.crumb i{color:var(--muted);font-style:normal}
.note{font-size:12.5px;padding:8px 10px;border-radius:6px;background:var(--chip)}
.note.err{color:var(--bad)}
.res .purpose{font-size:15px;font-weight:700;margin:6px 0}
.steps{display:flex;flex-direction:column;gap:6px;margin-top:8px}
.ins{margin-top:10px;padding:10px 12px;border-radius:8px;background:var(--chip);border-left:3px solid var(--hl)}.ins h3{margin:0 0 4px}.ins ul{margin:0;padding-left:18px;font-size:13px}.ins li{margin:0 0 4px}
.evd{margin-top:12px;border-top:1px dashed var(--line);padding-top:8px}
.st{border-left:3px solid var(--accent);padding:2px 0 2px 10px;font-size:13px}
.st b{font-size:13px}.st .r{font:600 11px var(--sans);color:var(--accent);margin-left:6px}.st .s{color:var(--muted);font-size:12.5px}
.tag{font:600 11px var(--sans);border-radius:4px;padding:1px 6px;background:var(--chip)}
.t-met{color:var(--ok)}.t-part{color:var(--part)}.t-not{color:var(--bad)}
.sk{height:10px;border-radius:4px;background:linear-gradient(90deg,var(--chip),var(--line),var(--chip));background-size:200% 100%;animation:skm 1.2s linear infinite;margin:6px 0}
@keyframes skm{from{background-position:200% 0}to{background-position:-200% 0}}
details summary{cursor:pointer;font-weight:600;font-size:13px}
.ev{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:12px;margin:8px 0 12px}@media (max-width:820px){.ev{grid-template-columns:1fr}}
.aio{background:var(--chip);border-radius:6px;padding:8px 10px;font-size:12.5px}.aio p{margin:0 0 6px}.aio ul{margin:0 0 6px;padding-left:18px}
.org div{font-size:12.5px;margin-bottom:6px}.org small{color:var(--muted)}a{color:var(--accent)}
.svl{display:flex;flex-direction:column;gap:10px}
.svc{border:1px solid var(--line);border-radius:10px;background:var(--panel);overflow:hidden;transition:border-color .15s,box-shadow .15s}
.svc[open]{border-color:var(--accent);box-shadow:0 4px 16px rgba(0,0,0,.08)}
.svc>summary{list-style:none;display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:4px 12px;align-items:center;padding:10px 14px;cursor:pointer}
.svc>summary::-webkit-details-marker{display:none}
.svc[open]>summary{background:var(--chip);border-bottom:1px solid var(--line)}
.svc .num{font:700 12px var(--mono);color:var(--panel);background:var(--accent);border-radius:6px;padding:2px 7px;align-self:start;margin-top:2px}
.svc .hd{display:flex;flex-direction:column;gap:3px;min-width:0}.svc .hd b{font-size:14px;line-height:1.4}
.svc .hd .crumb{font-size:12px}.svc .meta{display:flex;gap:8px;align-items:center;color:var(--muted);font-size:11.5px}
.svc .tg{font:600 12px var(--sans);color:var(--accent);white-space:nowrap}.svc .tg::after{content:" ▾"}.svc[open] .tg::after{content:" ▴"}
.svc .tg .c{display:none}.svc[open] .tg .o{display:none}.svc[open] .tg .c{display:inline}
.svc .bd{padding:4px 14px 14px;border-left:4px solid var(--accent);margin:12px 14px 14px;background:var(--bg);border-radius:0 8px 8px 0}
.svc .bd .purpose{display:none}
.svc .acts2{display:flex;gap:6px;justify-content:flex-end;padding:0 14px 12px}
.notice{border:1px solid var(--line);border-left:4px solid var(--notice);background:var(--notice-bg);border-radius:8px;padding:12px 14px;margin:0}
.notice>strong{display:block;margin-bottom:4px}
.banner{border:1px solid var(--part);color:var(--fg);background:var(--panel);border-radius:8px;padding:10px 12px;font-size:13px}
.banner[hidden]{display:none}
"""

CSS_CC = """
.pr.nm{opacity:.62}
.psh{display:flex;gap:8px;align-items:center;width:100%}.psr,.psl .psr{display:flex;flex-wrap:wrap;gap:4px 8px;align-items:center;width:100%;padding:4px 0;border-top:1px dashed var(--line)}.psr .bb{margin-left:auto;display:flex;gap:6px}.psl{width:100%}
.mapsel{flex-direction:column;align-items:stretch;margin-top:10px;position:sticky;bottom:8px;z-index:5;box-shadow:0 4px 14px rgba(0,0,0,.08);background:var(--panel)}
.imph{font-size:13.5px;margin:16px 0 6px}
.sdgrid{display:grid;grid-template-columns:1fr 1fr;gap:18px}@media(max-width:820px){.sdgrid{grid-template-columns:1fr}}
.dif.sim{border-left-color:var(--cb)}
.ctb .shr{font-size:10.5px;color:#8a909c;margin-top:2px}
.ctb tr.nmr{opacity:.6}
.nmtag{display:inline-block;font-size:11px;padding:1px 7px;border-radius:10px;background:#eef0f3;color:#5b6270;border:1px dashed #b8bec8;white-space:nowrap}
.nmc{opacity:.7}
.secbar{display:flex;gap:6px;justify-content:flex-end;margin:0 0 8px}
.secbar .btn{font-size:12px;padding:4px 10px}
.sec-h{cursor:pointer;user-select:none;position:relative;padding-right:28px}
.sec-h:focus-visible{outline:2px solid #6b8afd;outline-offset:3px;border-radius:4px}
.sec-h::after{content:"▾";position:absolute;right:4px;top:50%;transform:translateY(-50%);font-size:15px;line-height:1;opacity:.6;font-weight:400}
section.box.folded .sec-h::after{content:"▸"}
section.box.folded .sec-body{display:none}
section.box.folded > .sec-h, section.box.folded > .sec-h h2{margin-bottom:0}
section.box.folded .chat-h{margin-bottom:0}

.modechip{display:inline-block;font:600 11px var(--sans);color:#fff;background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.25);border-radius:10px;padding:1px 8px;margin-left:6px;vertical-align:middle}
.vs{display:flex;flex-wrap:wrap;gap:10px;margin-top:4px;position:relative}
.vs .sd{background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.18);border-radius:8px;padding:6px 12px;color:#fff;font-size:13px}
.vs .sd small{display:block;color:rgba(255,255,255,.55);font-size:11px}.vs .arrow{color:rgba(255,255,255,.5);align-self:center;font-size:18px}
.diffs{display:flex;flex-direction:column;gap:8px;margin-top:10px}
.dif{display:grid;grid-template-columns:auto minmax(0,1fr);gap:4px 10px;border:1px solid var(--line);border-left:4px solid var(--hl);border-radius:8px;padding:10px 12px;background:var(--bg);font-size:13px}
.dif .no{background:var(--hl);align-self:start;margin-top:2px}.dif b.t{font-size:14px}.dif .bd{display:flex;flex-direction:column;gap:4px}
.chip .sh{font:500 11px var(--mono);opacity:.75;margin-left:4px}
.lgd{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:12px;color:var(--muted);margin:0 0 8px}.lgd span{display:inline-flex;align-items:center;gap:6px}
.lgd i{width:18px;height:3px;border-radius:2px;display:inline-block}.lgd i.cb{background:var(--cb)}.lgd i.ca{background:var(--ca)}.lgd i.cx{background:var(--cx)}
:root{--cb:#111111;--ca:#1E9E4F;--cx:#E0352B}
body.mode-keyword{--ca:#1D63ED;--cx:#F08A00}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]) body.mode-keyword{--ca:#6EA0FF;--cx:#FFB347}}:root[data-theme="dark"] body.mode-keyword{--ca:#6EA0FF;--cx:#FFB347}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--cb:#e6e9ee;--ca:#4cc77c;--cx:#ff6b5e}}:root[data-theme="dark"]{--cb:#e6e9ee;--ca:#4cc77c;--cx:#ff6b5e}
.pm .lk{stroke:var(--muted);stroke-opacity:.35}
.pm .lk.cb,.pm.hov .lk.hv.cb{stroke:var(--cb)}.pm .lk.ca,.pm.hov .lk.hv.ca{stroke:var(--ca)}.pm .lk.cx,.pm.hov .lk.hv.cx{stroke:var(--cx)}
.pm .lk.cb,.pm .lk.ca,.pm .lk.cx{stroke-opacity:.6}.pm.hov .lk{stroke-opacity:.08}.pm.hov .lk.hv{stroke-opacity:1}
.pm .nd.cb circle,.pm .nd.focus circle{stroke:var(--cb)}.pm .nd.ca circle{stroke:var(--ca)}.pm .nd.cx circle{stroke:var(--cx)}.pm .nd.focus circle{fill:var(--cb)}
.pm .nd.cb text,.pm .nd.cb:hover text,.pm.hov .nd.hv.cb text,.pm .nd.focus text{fill:var(--cb)}
.pm .nd.ca text,.pm .nd.ca:hover text,.pm.hov .nd.hv.ca text{fill:var(--ca)}
.pm .nd.cx text,.pm .nd.cx:hover text,.pm.hov .nd.hv.cx text{fill:var(--cx)}
.pm .nd:hover text{font-weight:700}
.pm .nd.more text,.pm .nd.more:hover text{fill:var(--muted)}.pm .nd.more circle{fill:var(--muted);stroke:var(--muted)}.pm.hov .nd.focus text,.pm .nd.focus:hover text{fill:var(--cb)}
.wrap{max-width:1600px}.maps{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px}.maps.solo{grid-template-columns:minmax(0,1fr)}.maps.solo-A #map-B,.maps.solo-B #map-A{display:none}.maps.solo .stage{min-height:520px}
.vsw{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:0 0 8px}.vsw .lab{font:600 11px var(--sans);color:var(--muted);margin-right:2px}.vsw .btn{font-size:12px;padding:4px 10px}.vsw .sep{width:1px;height:18px;background:var(--line);margin:0 4px}.vsw .btn.on{border-color:var(--accent);color:var(--accent);font-weight:700}
.zoom .solo,.zoom [data-z="all"],.zoom [data-z="none"]{font-size:12px;padding:0 8px}.zoom button{white-space:nowrap}.zoom{flex-wrap:wrap;justify-content:flex-end}.phead{flex-wrap:wrap;row-gap:6px}.mapbox .pm text{font-size:14px}
.mapbox .phead .lb{font-weight:700}.mapbox .phead .mt{color:var(--muted);font-size:12px;margin-left:6px}
.mapbox .abs{font-size:12px;color:var(--bad);margin-left:8px}.mapbox .abs[hidden]{display:none}
.mapbox .stage{height:360px}
.tbls{display:grid;grid-template-columns:1fr 1fr;gap:14px}@media (max-width:900px){.tbls{grid-template-columns:1fr}}
.ctb{width:100%;border-collapse:collapse;font-size:12.5px}.ctb th{text-align:left;font:600 11px var(--sans);color:var(--muted);padding:4px 6px;border-bottom:1px solid var(--line)}
.ctb td{padding:4px 6px;border-bottom:1px solid var(--line);vertical-align:middle}.ctb tr[data-kw]{cursor:pointer}.ctb tr[data-kw]:hover td{background:var(--chip)}
.ctb tr.on td{background:var(--chip);font-weight:700}
.bar{position:relative;height:8px;border-radius:4px;background:var(--chip);min-width:60px}.bar>i{position:absolute;left:0;top:0;bottom:0;border-radius:4px;background:var(--accent)}
.bar>i{background:var(--ca)}.bar.b>i{background:var(--cx)}.ctb .v{font:500 11px var(--mono);color:var(--muted)}
.dd{font:600 11.5px var(--mono)}.dd.p{color:var(--ok)}.dd.m{color:var(--bad)}body.mode-keyword .dd.p{color:var(--cx)}body.mode-keyword .dd.m{color:var(--ca)}
.tg2{font:600 10.5px var(--sans);border-radius:4px;padding:0 5px;margin-left:4px;background:var(--chip);color:var(--muted)}
.tg2.cb{color:var(--cb)}.tg2.ca{color:var(--ca)}.tg2.cx{color:var(--cx)}
.pcmp{display:flex;flex-direction:column;gap:4px;margin:4px 0;padding:6px 8px;border-radius:6px;background:var(--panel);border:1px solid var(--line)}
.pr{display:flex;flex-wrap:wrap;align-items:center;gap:2px 8px;font-size:12.5px}.pr .who{font:600 10.5px var(--sans);border-radius:4px;padding:0 6px;color:#fff;white-space:nowrap}
.pr.cb .who{background:var(--cb)}.pr .crumb span.cb{font-weight:700;border-color:var(--cb)}
.pr.ca .who{background:var(--ca)}.pr.cx .who{background:var(--cx)}.pr .crumb span{cursor:pointer;color:var(--cb)}.pr .crumb span.ca{color:var(--ca);font-weight:700;border-color:var(--ca);background:transparent}
.pr .crumb span.cx{color:var(--cx);font-weight:700;border-color:var(--cx);background:transparent}.pr .sv{font:600 11.5px var(--mono)}.pr .nx,.pr .mg{color:var(--muted);font-size:12px}
.gb{font:700 10.5px var(--sans);border-radius:4px;padding:1px 6px;margin-right:6px;vertical-align:2px}.gb.high{background:var(--fg);color:var(--panel)}.gb.mid{background:var(--chip);color:var(--fg);border:1px solid var(--fg)}.gb.low{background:var(--chip);color:var(--muted)}
.pr .fl{font:500 11px var(--mono);color:var(--muted)}.vline{font-size:12.5px}.basis{font-size:12px;margin:8px 0 0}
.svs{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px}.sv2{border:1px solid var(--line);border-top:3px solid var(--ca);border-radius:8px;padding:10px 12px;background:var(--bg);display:flex;flex-direction:column;gap:2px}.sv2.cx{border-top-color:var(--cx)}
.sv2 b{font:700 20px var(--mono)}.sv2 small{color:var(--muted);font-size:12px}.spk{width:100%;height:46px;margin-top:6px}.spk polyline{fill:none;stroke:var(--fg);stroke-width:1.5}.spk .mk{stroke:var(--ca);stroke-width:2;stroke-dasharray:3 2}
.spl{display:flex;justify-content:space-between;font:500 10.5px var(--mono);color:var(--muted)}
.ctb.imp td{vertical-align:top}.ctb .lnk{cursor:pointer;text-decoration:underline dotted}.ctb.imp .v{font:500 11px var(--mono);color:var(--muted)}
.evs{display:flex;flex-direction:column;gap:5px;border-top:1px dashed var(--line);padding-top:6px;margin-top:2px;min-width:0}
.evi{font-size:12.5px;line-height:1.5;min-width:0;overflow-wrap:anywhere}.evi .src{font:600 10.5px var(--sans);border-radius:4px;padding:1px 6px;margin-right:4px;background:var(--chip);color:var(--fg);white-space:nowrap}.evi .src.aio{background:var(--accent);color:var(--panel)}
.evi .kw{font-weight:700;margin-right:4px}.evi details{margin-top:2px}.evi details summary{font-size:11.5px;font-weight:600;color:var(--muted)}.evi .aiox{background:var(--chip);border-radius:6px;padding:6px 8px;font-size:12px;white-space:pre-wrap;margin-top:4px}
.evi small{color:var(--muted)}
.ovl{font-size:12.5px;color:var(--muted);margin:8px 0 0}
.sh2{display:grid;grid-template-columns:auto minmax(60px,1fr) auto;gap:2px 8px;font-size:12px;align-items:center;margin:4px 0}
.ctb .cell{display:flex;align-items:center;gap:6px}.ctb .cell .bar{flex:1}
"""

JS = r"""
/* 섹션 접기·펼치기 · 각 섹션 제목을 누르면 내용이 접히고 펼쳐진다 */
(function(){
  var bar=document.getElementById('secbar');if(!bar)return;
  var L;try{L=JSON.parse(bar.getAttribute('data-l'))}catch(_){L=['Collapse','Expand','Expand all','Collapse all']}
  var secs=[];
  function set(s,open){s.classList.toggle('folded',!open);var h=s._h;if(h){h.setAttribute('aria-expanded',open?'true':'false');h.title=open?L[0]:L[1]}}
  document.querySelectorAll('section.box').forEach(function(s,i){
    var h=null;for(var c=s.firstElementChild;c;c=c.nextElementSibling){if(c.tagName==='H2'||c.classList.contains('chat-h')){h=c;break}}
    if(!h)return;
    var b=document.createElement('div');b.className='sec-body';b.id='secb'+i;
    while(h.nextSibling)b.appendChild(h.nextSibling);s.appendChild(b);
    var t=h.tagName==='H2'?h:h.querySelector('h2')||h;
    h.classList.add('sec-h');h.setAttribute('role','button');h.tabIndex=0;h.setAttribute('aria-controls',b.id);
    s._h=h;secs.push(s);set(s,true);
    function tg(ev){if(ev.target.closest('a,button,input,textarea'))return;set(s,s.classList.contains('folded'))}
    h.addEventListener('click',tg);
    h.addEventListener('keydown',function(ev){if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();tg(ev)}});
  });
  window.ccOpen=function(s){if(s&&s.classList.contains('folded'))set(s,true)};
  document.getElementById('secOpen').addEventListener('click',function(){secs.forEach(function(s){set(s,true)})});
  document.getElementById('secClose').addEventListener('click',function(){secs.forEach(function(s){set(s,false)})});
  /* 접힌 섹션 안의 요소로 이동할 때(링크·검색 결과 등) 자동으로 펼침 */
  document.addEventListener('focusin',function(ev){var s=ev.target.closest&&ev.target.closest('section.box.folded');if(s&&!ev.target.classList.contains('sec-h'))set(s,true)});
})();

(function(){
var D=JSON.parse(document.getElementById('cc-data').textContent),T=D.t,DEPTH=D.depth,KEEP=D.keep,GPT=D.host==='chatgpt',TIME=D.mode==='time';
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function hid(s){var h=0x811c9dc5,h2=0x811c9dc5;for(var i=0;i<s.length;i++){var c=s.charCodeAt(i);h^=c;h=Math.imul(h,16777619)>>>0;h2^=c+7;h2=Math.imul(h2,16777619)>>>0}return h.toString(16)+h2.toString(16)}
function pc(x){return (x*100).toFixed(1)+'%'}
function dpp(x){return (x>=0?'+':'')+(x*100).toFixed(1)+'%p'}
var SEEDS=[D.sides.A.seed,D.sides.B.seed];
function stOf(k){var s=D.share[k];if(!s||SEEDS.indexOf(k)>=0)return 'cb';return s[0]>0&&s[1]>0?'cb':(s[0]>0?'ca':'cx')}
function stName(c){return {cb:T.lgBoth,ca:T.lgA,cx:T.lgB}[c]||''}
function trie(seqs){var root={c:[]};(function grow(node,items,d){if(d>=DEPTH)return;var g={},order=[];
  items.forEach(function(q){if(q.length>d){var k=q[d];if(!g[k]){g[k]=[];order.push(k)}g[k].push(q)}});
  order.sort(function(a,b){return ((D.vol||{})[b]||0)-((D.vol||{})[a]||0)||g[b].length-g[a].length||(a<b?-1:a>b?1:0)});
  order.forEach(function(k){var ch={k:k,n:g[k].length};node.c.push(ch);if(d+1<DEPTH){ch.c=[];grow(ch,g[k],d+1);if(!ch.c.length)delete ch.c}})})(root,seqs,0);return root}
var TREES={};['A','B'].forEach(function(sd){var S=D.sides[sd];TREES[sd]={L:trie(S.paths.map(function(p){return p.slice(0,p.indexOf(S.seed)).reverse()})),R:trie(S.paths.map(function(p){return p.slice(p.indexOf(S.seed)+1)}))}});
// 같은 경로(시드 앞뒤 같은 순서)가 다른 쪽에도 있는가
function nz(k,seed){return String(k).split(seed).join('\u25c6').replace(/\s+/g,' ').trim()}
function inTree(sd,id,from){var me=D.sides[from].seed,ot=D.sides[sd].seed,parts=id.split('>'),n=TREES[sd][parts.shift()];
  for(var i=0;i<parts.length&&n;i++){var q=nz(parts[i],me);n=(n.c||[]).filter(function(c){return nz(c.k,ot)===q})[0]}return !!n}
var SELK=null,maps={},pop=document.getElementById('pop'),hideT=null,popFor=null;
var banner=document.getElementById('banner');
var cap={};function use(n){if(GPT||!(window.claude&&window.claude.use))return Promise.resolve(null);return cap[n]||(cap[n]=window.claude.use(n).catch(function(){return null}))}
if(!GPT&&!(window.claude&&window.claude.use)){banner.hidden=false;banner.textContent=T.noRuntime}

// ---------- 경로 맵 (두 개 · 같은 코드를 쪽마다 하나씩) ----------
function MapView(side){
  var S=D.sides[side],SEED=S.seed,box=document.getElementById('map-'+side),svg=box.querySelector('svg.pm'),g=svg.querySelector('.vp'),abs=box.querySelector('.abs');
  var kwset={};S.paths.forEach(function(p){p.forEach(function(k){kwset[k]=1})});
  var tree=TREES[side],OTHER=side==='A'?'B':'A',ONLY=side==='A'?'ca':'cx';
  function pst(id){return inTree(OTHER,id,side)?'cb':ONLY}
  var exp={},z={k:1,x:0,y:0},RH=24,DX=125,PAD=14,LM=100,dr=null,moved=false;
  function vis(node,id,d){var cs=node.c||[],o={n:node,id:id,d:d,kids:[]};if(d>=DEPTH||!cs.length)return o;
    var keep=KEEP[Math.min(d,KEEP.length-1)],k=exp[id]?cs.length:Math.min(cs.length,keep);
    for(var i=0;i<k;i++)o.kids.push(vis(cs[i],id+'>'+cs[i].k,d+1));
    if(cs.length>k){var n=0;cs.slice(k).forEach(function(c){n+=((D.vol||{})[c.k]||0)});o.kids.push({act:'more',parent:id,cnt:cs.length-k,n:n,d:d+1,kids:[]})}
    else if(exp[id]&&cs.length>keep)o.kids.push({act:'less',parent:id,n:0,d:d+1,kids:[]});return o}
  function lay(t,row){if(!t.kids.length){t.y=row.v++}else{t.kids.forEach(function(c){lay(c,row)});t.y=(t.kids[0].y+t.kids[t.kids.length-1].y)/2}}
  function render(){var L=vis(tree.L,'L',0),R=vis(tree.R,'R',0),rl={v:0},rr={v:0};lay(L,rl);lay(R,rr);
    var rows=Math.max(rl.v,rr.v,1),H=rows*RH+PAD*2,cx=DEPTH*DX+LM,cy=H/2,oL=(rows-rl.v)*RH/2,oR=(rows-rr.v)*RH/2,VMAX=Math.max(1,Math.max.apply(null,Object.keys(kwset).filter(function(k){return k!==SEED}).map(function(k){return (D.vol||{})[k]||0}))),links=[],nodes=[];
    function P(t,sg,off){return t.d===0?[cx,cy]:[cx+sg*t.d*DX,PAD+off+t.y*RH+RH/2]}
    function walk(t,sg,off){var p0=P(t,sg,off);t.kids.forEach(function(c){var p1=P(c,sg,off),w=c.act==='less'?1:1+6*Math.sqrt(Math.min(1,(c.act?c.n:((D.vol||{})[c.n.k]||0))/VMAX)),mx=(p0[0]+p1[0])/2;
      var pc0=c.act?'':' '+pst(c.id);
      links.push('<path class="lk'+pc0+'"'+(c.act?'':' data-id="'+esc(c.id)+'"')+' d="M'+p0[0]+','+p0[1].toFixed(1)+'C'+mx+','+p0[1].toFixed(1)+' '+mx+','+p1[1].toFixed(1)+' '+p1[0]+','+p1[1].toFixed(1)+'" stroke-width="'+w.toFixed(1)+'"/>');
      var lab=c.act==='more'?'+'+c.cnt+T.more:c.act==='less'?T.less:c.n.k,sh=lab.length>12?lab.slice(0,11)+'…':lab,anc=sg>0?'start':'end',tx=p1[0]+(sg>0?8:-8);
      var at=c.act?' class="nd more" data-act="'+c.act+'" data-parent="'+esc(c.parent)+'"':' class="nd'+pc0+'" data-id="'+esc(c.id)+'" data-k="'+esc(c.n.k)+'"';
      nodes.push('<g'+at+' data-x="'+p1[0]+'" data-y="'+p1[1].toFixed(1)+'"><title>'+esc(lab)+(c.act?'':' · '+T.volL+' '+Number((D.vol||{})[c.n.k]||0).toLocaleString())+'</title><circle cx="'+p1[0]+'" cy="'+p1[1].toFixed(1)+'" r="4"/><text x="'+tx+'" y="'+(p1[1]+4).toFixed(1)+'" text-anchor="'+anc+'">'+esc(sh)+'</text></g>');
      walk(c,sg,off)})}
    walk(L,-1,oL);walk(R,1,oR);
    nodes.push('<g class="nd focus" data-id="ROOT" data-k="'+esc(SEED)+'" data-x="'+cx+'" data-y="'+cy+'"><circle cx="'+cx+'" cy="'+cy+'" r="7"/><text x="'+cx+'" y="'+(cy-12)+'" text-anchor="middle">'+esc(SEED)+'</text></g>');
    svg.setAttribute('viewBox','0 0 '+(cx*2)+' '+H);g.innerHTML=links.join('')+nodes.join('');
    try{var bb=g.getBBox(),m=14;if(bb.width>0)svg.setAttribute('viewBox',(bb.x-m)+' '+(bb.y-m)+' '+(bb.width+2*m)+' '+(bb.height+2*m))}catch(_){}
    hl(SELK)}
  function fitHeight(){var stg=svg.parentNode,b=svg.viewBox.baseVal;if(!b||!b.width)return;var w=stg.clientWidth||800,h=w*b.height/b.width;
    // 펼친 갈래가 있으면 글자가 읽히는 크기를 지키도록 높이 제한을 풀고(페이지가 스크롤), 아니면 화면의 75%까지
    var cap=Object.keys(exp).length?8000:innerHeight*0.75;
    stg.style.height=Math.round(Math.max(300,Math.min(h,cap)))+'px'}
  function apply(){g.setAttribute('transform','translate('+z.x+','+z.y+') scale('+z.k+')')}
  function pt(e){var p=svg.createSVGPoint();p.x=e.clientX;p.y=e.clientY;return p.matrixTransform(svg.getScreenCTM().inverse())}
  function zoomAt(px,py,f){var nk=Math.min(8,Math.max(0.3,z.k*f));z.x=px-(px-z.x)*nk/z.k;z.y=py-(py-z.y)*nk/z.k;z.k=nk;apply()}
  function reset(){z={k:1,x:0,y:0};apply()}
  // 키워드를 지나는 노드 · 그 조상과 자손까지 강조
  function hl(k){svg.querySelectorAll('.hv').forEach(function(x){x.classList.remove('hv')});
    if(!k){svg.classList.remove('hov');abs.hidden=true;return}
    var ids=[].map.call(svg.querySelectorAll('.nd[data-id]'),function(n){return n.getAttribute('data-id')}),hit={},any=false;
    ids.forEach(function(id){var parts=id.split('>');if(parts[parts.length-1]===k||(id==='ROOT'&&k===SEED)){any=true;
      var a=parts[0];hit[a]=1;for(var i=1;i<parts.length;i++){a+='>'+parts[i];hit[a]=1}
      ids.forEach(function(o){if(o.indexOf(id+'>')===0||id==='ROOT')hit[o]=1})}});hit.ROOT=1;
    if(!any){svg.classList.remove('hov')}else{svg.classList.add('hov');svg.querySelectorAll('[data-id]').forEach(function(x){if(hit[x.getAttribute('data-id')])x.classList.add('hv')})}
    abs.hidden=any;abs.textContent=kwset[k]?T.outside:T.absent}
  // 처음 나오는(가장 얕은) 자리까지 펼친다
  function reveal(k){var best=null;['R','L'].forEach(function(h){(function w(n,id,d,anc){(n.c||[]).forEach(function(c,i){var a2=anc.concat([[id,i,d]]);
      if(c.k===k&&(!best||d<best.d))best={anc:a2,d:d};w(c,id+'>'+c.k,d+1,a2)})})(tree[h],h,0,[])});
    if(best)best.anc.forEach(function(a){if(a[1]>=KEEP[Math.min(a[2],KEEP.length-1)])exp[a[0]]=1});return !!best}
  svg.addEventListener('wheel',function(e){e.preventDefault();var p=pt(e);zoomAt(p.x,p.y,Math.exp(-e.deltaY*0.0015))},{passive:false});
  svg.addEventListener('pointerdown',function(e){if(e.button!==0)return;moved=false;dr={p:pt(e),cx:e.clientX,cy:e.clientY,x:z.x,y:z.y,m:false}});
  svg.addEventListener('pointermove',function(e){if(!dr)return;if(!dr.m&&Math.abs(e.clientX-dr.cx)+Math.abs(e.clientY-dr.cy)<8)return;
    if(!dr.m){dr.m=true;try{svg.setPointerCapture(e.pointerId)}catch(_){}svg.parentNode.classList.add('grabbing')}var p=pt(e);z.x=dr.x+(p.x-dr.p.x);z.y=dr.y+(p.y-dr.p.y);apply()});
  function end(){if(dr){moved=dr.m;svg.parentNode.classList.remove('grabbing')}dr=null}
  svg.addEventListener('pointerup',end);svg.addEventListener('pointercancel',end);
  svg.addEventListener('click',function(e){if(moved){moved=false;return}var t=e.target.closest('.nd');if(!t){if(SELK)select(null);return}
    var act=t.getAttribute('data-act');if(act){var par=t.getAttribute('data-parent');if(act==='more')exp[par]=1;else delete exp[par];render();fitHeight();return}
    select(t.getAttribute('data-k'))});
  svg.addEventListener('mouseover',function(e){if(dr&&dr.m)return;var t=e.target.closest('.nd[data-k]');if(!t)return;var k=t.getAttribute('data-k');hlAll(k);showPop(k,t)});
  svg.addEventListener('mouseout',function(e){var t=e.target.closest('.nd');if(!t||(e.relatedTarget&&t.contains(e.relatedTarget)))return;laterHide()});
  // 전체 펼치기 · 전체 접기 · 맵 깊이(DEPTH)까지 모든 갈래를 펼치거나, 처음처럼 상위 몇 개만 남긴다
  function expandAll(on){Object.keys(exp).forEach(function(k){delete exp[k]});
    if(on)['L','R'].forEach(function(sd){(function w(node,id,d){var cs=node.c||[];if(d>=DEPTH||!cs.length)return;
      if(cs.length>KEEP[Math.min(d,KEEP.length-1)])exp[id]=1;cs.forEach(function(c){w(c,id+'>'+c.k,d+1)})})(tree[sd],sd,0)});
    render();fitHeight();reset()}
  box.querySelector('.zoom').addEventListener('click',function(e){var b=e.target.closest('[data-z]');if(!b)return;var c=b.getAttribute('data-z'),vb=svg.viewBox.baseVal;
    if(c==='all'||c==='none'){expandAll(c==='all');return}
    if(c==='fit')reset();else zoomAt(vb.x+vb.width/2,vb.y+vb.height/2,c==='in'?1.35:1/1.35)});
  render();fitHeight();reset();
  // 찾은 키워드로 확대해 가운데에 둔다 (가장 얕은 자리)
  function focus(k){var best=null;svg.querySelectorAll('.nd[data-k]').forEach(function(n){if(n.getAttribute('data-k')!==k)return;var d=(n.getAttribute('data-id')||'').split('>').length;if(!best||d<best.d)best={n:n,d:d}});
    if(!best){reset();return false}var x=+best.n.getAttribute('data-x'),y=+best.n.getAttribute('data-y'),vb=svg.viewBox.baseVal,kk=Math.max(1.6,Math.min(3,vb.width/700));
    z={k:kk,x:vb.x+vb.width/2-x*kk,y:vb.y+vb.height/2-y*kk};apply();best.n.classList.add('found');setTimeout(function(){best.n.classList.remove('found')},1600);return true}
  return {render:render,hl:hl,reveal:reveal,fitHeight:fitHeight,reset:reset,expandAll:expandAll,focus:focus,has:function(k){return !!kwset[k]},paths:S.paths,seed:SEED}}
maps.A=MapView('A');maps.B=MapView('B');
// ---------- 한쪽 맵만 크게 보기 · 나란히 / A만 / B만 ----------
var VIEW='',mapsEl=document.getElementById('maps'),vsw=document.getElementById('vsw');
function setView(v){VIEW=v||'';mapsEl.classList.toggle('solo',!!VIEW);mapsEl.classList.toggle('solo-A',VIEW==='A');mapsEl.classList.toggle('solo-B',VIEW==='B');
  if(vsw)vsw.querySelectorAll('[data-view]').forEach(function(b){var on=b.getAttribute('data-view')===VIEW;b.classList.toggle('on',on);b.setAttribute('aria-pressed',on?'true':'false')});
  ['A','B'].forEach(function(sd){var bt=document.querySelector('#map-'+sd+' [data-solo]');if(bt)bt.textContent=VIEW===sd?T.shrink:T.expand;
    if(!VIEW||VIEW===sd){maps[sd].render();maps[sd].fitHeight();maps[sd].reset()}});
  var m=document.getElementById('mapsec');if(m&&VIEW)m.scrollIntoView({behavior:'smooth',block:'start'})}
if(vsw)vsw.addEventListener('click',function(e){var b=e.target.closest('[data-view]');if(b){setView(b.getAttribute('data-view'));return}
  var a=e.target.closest('[data-all]');if(a){var on=a.getAttribute('data-all')==='1';['A','B'].forEach(function(sd){maps[sd].expandAll(on)})}});
mapsEl.addEventListener('click',function(e){var b=e.target.closest('[data-solo]');if(!b)return;e.stopPropagation();var sd=b.getAttribute('data-solo');setView(VIEW===sd?'':sd)});
function hlAll(k){maps.A.hl(k);maps.B.hl(k)}

// ---------- 호버 카드 · 월 검색량과 두 쪽 경로에 있는지 ----------
function shareHtml(k){var s=D.share[k]||[0,0],c=stOf(k),v=(D.vol||{})[k];
  return '<div class="vline">'+esc(T.volL)+' <b class="mono">'+(v!=null?Number(v).toLocaleString():'–')+'</b></div><div class="sh2"><span>'+esc(D.sides.A.name)+'</span><b>'+esc(s[0]>0?T.presY:T.presN)+'</b><span>'+esc(D.sides.B.name)+'</span><b>'+esc(s[1]>0?T.presY:T.presN)+'</b></div>'+(c?'<div><span class="tg2 '+c+'">'+esc(stName(c))+'</span></div>':'')}
function place(el){var r=el.getBoundingClientRect(),w=pop.offsetWidth,h=pop.offsetHeight,x=r.right+10,y=r.top-8;
  if(x+w>innerWidth-8)x=Math.max(8,r.left-w-10);if(y+h>innerHeight-8)y=Math.max(8,innerHeight-h-8);pop.style.left=x+'px';pop.style.top=y+'px'}
function showPop(k,el){clearTimeout(hideT);if(popFor===k&&!pop.hidden)return;popFor=k;
  pop.innerHTML='<button class="px" data-px="1" aria-label="close">×</button><div class="ph">'+esc(k)+'</div>'+shareHtml(k)
    +'<div class="pb"><button class="btn pri" data-pa="ask" data-k="'+esc(k)+'">'+esc(T.askThis)+'</button><button class="btn" data-pa="sel" data-k="'+esc(k)+'">'+esc(T.selectOnly)+'</button></div>';
  pop.hidden=false;place(el)}
function laterHide(){clearTimeout(hideT);hideT=setTimeout(function(){pop.hidden=true;popFor=null;hlAll(SELK)},260)}
pop.addEventListener('mouseenter',function(){clearTimeout(hideT)});pop.addEventListener('mouseleave',laterHide);
pop.addEventListener('click',function(e){var b=e.target.closest('[data-pa]');pop.hidden=true;popFor=null;if(!b){hlAll(SELK);return}
  var k=b.getAttribute('data-k');select(k);if(b.getAttribute('data-pa')==='ask')ask(T.sgK1.replace('{k}',k))});
document.addEventListener('keydown',function(e){if(e.key==='Escape'&&!pop.hidden){pop.hidden=true;popFor=null;hlAll(SELK)}});

// ---------- 선택 ----------
function select(k){SELK=k||null;['A','B'].forEach(function(s){if(SELK)maps[s].reveal(SELK);maps[s].render()});
  document.querySelectorAll('.ctb tr[data-kw]').forEach(function(r){r.classList.toggle('on',r.getAttribute('data-kw')===SELK)});drawBar();drawSug()}
document.addEventListener('click',function(e){var c=e.target.closest('[data-kw]');if(!c||e.target.closest('svg'))return;var k=c.getAttribute('data-kw');
  var row=c.closest('.pr'),cr=c.closest('.crumb');PREF=null;
  if(row&&cr){var seq=[].map.call(cr.querySelectorAll('[data-kw]'),function(x){return x.getAttribute('data-kw')}),seed=row.classList.contains('cx')?D.sides.B.seed:D.sides.A.seed,ki=seq.indexOf(k),si=seq.indexOf(seed);
    if(ki>=0&&si>=0)PREF={k:k,seed:seed,seq:ki>si?seq.slice(si,ki+1):seq.slice(ki,si+1)}}
  select(k);if(c.classList.contains('chip')){var m=document.getElementById('mapsec');if(m&&window.ccOpen)window.ccOpen(m);if(m)m.scrollIntoView({behavior:'smooth',block:'start'})}});

// 키워드 찾기 · 두 쪽 합친 목록을 월 검색량 큰 순으로
var fq=document.getElementById('fq'),flist=document.getElementById('flist');
var ALLK=Object.keys(D.share).sort(function(a,b){return ((D.vol||{})[b]||0)-((D.vol||{})[a]||0)});
function norm(t){return String(t).toLowerCase().replace(/\s+/g,'')}
var FHIT=[],fcount=document.getElementById('fcount');
function drawFind(){var q=norm(fq.value.trim());if(!q){flist.hidden=true;fcount.textContent='';FHIT=[];return}
  FHIT=ALLK.filter(function(k){return norm(k).indexOf(q)>=0});fcount.textContent=T.findN.replace('{n}',FHIT.length);flist.hidden=!FHIT.length;
  flist.innerHTML=FHIT.slice(0,40).map(function(k){var c=stOf(k);return '<button class="fi" data-find="'+esc(k)+'"><span class="k">'+esc(k)+'</span><span class="v">'+Number((D.vol||{})[k]||0).toLocaleString()+' <i class="tg2 '+c+'">'+esc(stName(c))+'</i></span></button>'}).join('')}
// 찾은 키워드를 골라 두 맵에서 펼치고 · 강조하고 · 확대해 가운데에 둔다
function findGo(k){if(!k)return;flist.hidden=true;fq.value=k;var m=document.getElementById('mapsec');if(m&&window.ccOpen)window.ccOpen(m);
  select(k);['A','B'].forEach(function(sd){if(maps[sd].has(k)){maps[sd].fitHeight();maps[sd].focus(k)}else maps[sd].reset()});
  if(m)m.scrollIntoView({behavior:'smooth',block:'start'})}
fq.addEventListener('input',drawFind);
fq.addEventListener('keydown',function(e){if(e.key==='Enter'&&!e.isComposing){e.preventDefault();drawFind();if(FHIT.length)findGo(FHIT[0])}else if(e.key==='Escape'){flist.hidden=true}});
document.getElementById('fgo').addEventListener('click',function(){drawFind();if(FHIT.length)findGo(FHIT[0])});
flist.addEventListener('click',function(e){var b=e.target.closest('[data-find]');if(b)findGo(b.getAttribute('data-find'))});

// ---------- 질문 채팅 ----------
var MSG=[],bar=document.getElementById('selbar'),thread=document.getElementById('thread'),sugEl=document.getElementById('sug'),qEl=document.getElementById('q'),asking=false;
function linkKw(t){return esc(t).replace(/「([^」]{1,60})」/g,function(m,k){return D.share[k]?'<span class="chip" data-kw2="'+k+'">'+k+'</span>':m})}
var msel=document.getElementById('mapsel');
// ---------- 경로 · 선택한 키워드까지 각 쪽에서 가장 많이 지나는 경로 ----------
// PREF · 차이점·유사점 카드의 경로 행에서 키워드를 눌렀으면 그 행의 경로(시드 이름을 뺀 같은 순서)를 먼저 쓴다
var PREF=null;
function pathFor(sd,k){var S=D.sides[sd],seed=S.seed,best={},cnt={};if(k===seed)return null;
  S.paths.forEach(function(p){var si=p.indexOf(seed),ki=p.indexOf(k);if(si<0||ki<0)return;var q=ki>si?p.slice(si,ki+1):p.slice(ki,si+1),key=q.join(' > ');cnt[key]=(cnt[key]||0)+1;best[key]=q});
  var ks=Object.keys(cnt);if(!ks.length)return null;
  if(PREF&&PREF.k===k){var want=PREF.seq.map(function(x){return nz(x,PREF.seed)}).join(' > '),hit=ks.filter(function(key){return best[key].map(function(x){return nz(x,seed)}).join(' > ')===want})[0];
    if(hit)return {sd:sd,path:best[hit],n:cnt[hit],total:S.paths.length}}
  ks.sort(function(a,b){return cnt[b]-cnt[a]||a.length-b.length});return {sd:sd,path:best[ks[0]],n:cnt[ks[0]],total:S.paths.length}}
function crumb(p,k){return '<span class="crumb">'+p.map(function(x){return '<span class="'+(x===k?'cur':'')+'" data-kw2="'+esc(x)+'">'+esc(x)+'</span>'}).join('<i>›</i>')+'</span>'}
function pkey(sd,p){return sd+'|'+p.join(' > ')}
var SAVED={};
function sideRows(){return ['A','B'].map(function(sd){var c=pathFor(sd,SELK),nm=D.sides[sd].name;
  if(!c)return '<div class="psr"><span class="tg2 '+(sd==='A'?'ca':'cx')+'">'+esc(nm)+'</span><span class="muted">'+esc(T.noPath)+'</span></div>';
  var sv=SAVED[pkey(sd,c.path)];
  return '<div class="psr"><span class="tg2 '+(sd==='A'?'ca':'cx')+'">'+esc(nm)+'</span>'+crumb(c.path,SELK)
    +'<span class="bb"><button class="btn pri" data-go="'+sd+'"'+(busyAna()?' disabled':'')+'>'+esc((sv?T.reanalyze+' · ':'')+T.anaSide.replace('{s}',nm))+'</button>'+(sv?'<button class="btn" data-sv="'+sd+'">'+esc(T.viewSaved)+'</button>':'')+'</span></div>'}).join('')}
function drawBar(){
  if(msel)msel.innerHTML=SELK&&SEEDS.indexOf(SELK)<0?'<div class="psh"><span class="lab">'+esc(T.selected)+'</span><b>'+esc(SELK)+'</b><button class="btn" data-unsel2="1" style="margin-left:auto">'+esc(T.unsel)+'</button></div>'+sideRows():'<span class="muted">'+esc(T.anaPick)+'</span>';
  if(!SELK){bar.innerHTML='<span class="muted">'+esc(T.selNone)+'</span>';return}
  bar.innerHTML='<span class="lab">'+esc(T.selected)+'</span><b>'+esc(SELK)+'</b><div style="min-width:220px;flex:1">'+shareHtml(SELK)+'</div><span class="bb"><button class="btn" data-a="unsel">'+esc(T.unsel)+'</button></span><div class="psl">'+(SEEDS.indexOf(SELK)<0?sideRows():'')+'</div>'}
function busyAna(){return MSG.some(function(m){return m.role==='ana'&&m.busy})}
function goSide(sd,showSaved){var c=pathFor(sd,SELK);if(!c)return;var ch=document.getElementById('chat');if(ch&&window.ccOpen)window.ccOpen(ch);
  if(showSaved){var r=SAVED[pkey(sd,c.path)];if(r)push({role:'ana',sd:sd,path:c.path,res:r.r,at:r.at,saved:true})}else if(!busyAna())analyze(sd,c.path);
  if(ch)ch.scrollIntoView({behavior:'smooth',block:'start'})}
function onPathBtn(e){var g=e.target.closest('[data-go]'),v=e.target.closest('[data-sv]');if(g){goSide(g.getAttribute('data-go'));return true}if(v){goSide(v.getAttribute('data-sv'),true);return true}return false}
if(msel)msel.addEventListener('click',function(e){if(onPathBtn(e))return;if(e.target.closest('[data-unsel2]'))select(null)});
function drawSug(){var s=SELK&&SEEDS.indexOf(SELK)<0?[T.sgK1,T.sgK2,T.sgK3].map(function(x){return x.replace('{k}',SELK)}):[T.sgBig,TIME?T.sgNewTime:T.sgNewKw,T.sgAct];
  sugEl.__s=s;sugEl.innerHTML=s.map(function(x,i){return '<button class="sgb" data-sg="'+i+'">'+esc(x)+'</button>'}).join('')}
function push(m){MSG.push(m);drawThread();return m}
function hoHtml(m,i){var ok=m.off?(m.copied?(m.role==='ana'?T.offCopiedP:T.offCopied):T.offCopyFail):(m.copied?T.gptCopied:T.gptCopyFail);return '<div class="ho"><div class="note">'+esc(ok)+'</div><textarea readonly data-ho="'+i+'">'+esc(m.handoff)+'</textarea><div class="hb"><button class="btn" data-a="recopy" data-i="'+i+'">'+esc(m.off?T.offCopy:T.gptCopy)+'</button></div></div>'}
function drawThread(){if(!MSG.length){thread.innerHTML='<div class="empty">'+esc(T.chatEmpty)+'</div>';return}
  thread.innerHTML=MSG.map(function(m,i){if(m.role==='u')return '<div class="mu">'+(m.path?crumb(m.path):(m.k?'<span class="crumb"><span class="cur">'+esc(m.k)+'</span></span>':''))+'<span>'+esc(m.text)+'</span></div>';
    if(m.role==='ana'){var hd='<div class="anah"><span class="lab">'+esc(m.saved?T.savedAna:T.anaTitle)+' · '+esc((D.sides[m.sd]||{}).name||'')+'</span>'+crumb(m.path||[])+'</div>';
      if(m.handoff)return '<div class="ma ana">'+hd+hoHtml(m,i)+'</div>';
      var hb='<div class="ma ana">'+hd;if(m.err)hb+='<div class="note err">'+esc(m.err)+(m.perm?' <button class="btn" data-a="perm">'+esc(T.permBtn)+'</button>':'')+'</div>';
      else if(m.busy)hb+='<div class="note">'+esc(m.stage||'')+'</div><div class="sk" style="width:70%"></div><div class="sk"></div>';else if(m.res)hb+=resHtml(m.res,m.at);return hb+'</div>'}
    var h='<div class="ma">';if(m.handoff)h+=hoHtml(m,i);else{if(m.text)h+='<div class="tx">'+linkKw(m.text)+'</div>';if(m.busy&&!m.text)h+='<div class="sk"></div><div class="sk" style="width:70%"></div>';
    if(m.err)h+='<div class="note err">'+esc(m.err)+(m.perm?' <button class="btn" data-a="perm">'+esc(T.permBtn)+'</button>':'')+'</div>'}return h+'</div>'}).join('');thread.scrollTop=thread.scrollHeight}
function copyText(t,ta){function fb(){try{if(ta){ta.focus();ta.select()}return document.execCommand('copy')}catch(_){return false}}
  if(navigator.clipboard&&navigator.clipboard.writeText)return navigator.clipboard.writeText(t).then(function(){return true},function(){return fb()});return Promise.resolve(fb())}
function handoff(m){push(m);copyText(m.handoff).then(function(ok){m.copied=!!ok;drawThread()})}
function vv(k){var v=(D.vol||{})[k];return v!=null?Number(v).toLocaleString():'-'}
function byVol(a){return a.slice().sort(function(x,y){return ((D.vol||{})[y[0]]||0)-((D.vol||{})[x[0]]||0)})}
function sideLines(s){var S=D.sides[s],L=[];L.push('['+S.name+'] 시드 「'+S.seed+'」 · 월 검색량 '+vv(S.seed));
  L.push('  바로 다음 검색(월 검색량): '+byVol(S.next).slice(0,12).map(function(x){return x[0]+'('+vv(x[0])+')'}).join(', '));
  if(S.prev.length)L.push('  바로 앞 검색(월 검색량): '+byVol(S.prev).slice(0,8).map(function(x){return x[0]+'('+vv(x[0])+')'}).join(', '));return L}
function chatContext(){var A=D.sides.A,B=D.sides.B,L=[];
  L.push(TIME?'시점 비교 · 시드 「'+A.seed+'」 · A='+A.name+' · B='+B.name+' · 차이=B−A(현재−과거)':'키워드 비교 · 기준 A=「'+A.seed+'」 · 비교 대상 B=「'+B.seed+'」 · 마케팅 답은 기준(「'+A.seed+'」) 관점으로 · 차이=B−A');
  if(D.nonMkt&&Object.keys(D.nonMkt).length)L.push('마케팅 무관으로 뺀 키워드(투자·채용 등 · 크기·중요도·할 일에서 제외, 맵에는 표시): '+Object.keys(D.nonMkt).join(', '));
  L.push('판단 기준: 크기·중요도·우선순위는 그 경로의 갈래 키워드 월 검색량으로만 말한다. 경로 비중·경로 수·추정치는 쓰지 않는다. 경로는 있다/없다로만 읽는다');
  L.push('시드 월 검색량 '+A.name+' '+(D.seedVol||[])[0]+' / '+B.name+' '+(D.seedVol||[])[1]);
  L=L.concat(sideLines('A'),sideLines('B'));
  L.push('두 쪽 키워드(월 검색량 순): '+D.diff.kw.slice(0,20).map(function(r){return r.k+'('+vv(r.k)+', '+(r.a&&r.b?'두 쪽':(r.a?A.name+'에만':B.name+'에만'))+')'}).join(', '));
  var o=D.diff.overlap;L.push('겹침: 공통 '+o.common+' · A에만 '+o.onlyA+' · B에만 '+o.onlyB+' · Jaccard '+o.jaccard);
  if(D.diff.cross)L.push('A 경로에 「'+B.seed+'」 '+(D.diff.cross.bInA?'나옴':'없음')+' · B 경로에 「'+A.seed+'」 '+(D.diff.cross.aInB?'나옴':'없음'));
  (D.changes||[]).forEach(function(c){var f=function(sd,it){var pre=sd==='A'?c.prefix:c.prefixB,p=c.dir==='after'?[D.sides[sd].seed].concat(pre,[it[0]]):[it[0]].concat(pre.slice().reverse(),[D.sides[sd].seed]);return '['+D.sides[sd].name+'에만] '+p.join(' → ')+(it[4]!=null?' · 「'+it[0]+'」 월 검색량 '+it[4]:'')+(it[2].length?(c.dir==='after'?' · 이어서 ':' · 그 전에 ')+it[2].join(', '):'')};
    L.push('경로 변화 '+c.id+(c.grade?' (중요도 '+{high:'높음',mid:'중간',low:'낮음'}[c.grade]+')':'')+': '+c.a.map(function(it){return f('A',it)}).concat(c.b.map(function(it){return f('B',it)})).join(' | '))});
  if(D.summary)L.push('리포트 요약: '+D.summary);if(D.sims&&D.sims.length)L.push('리포트의 유사점: '+D.sims.join(' / '));if(D.difs.length)L.push('리포트의 차이점: '+D.difs.join(' / '));if(D.acts.length)L.push('리포트의 할 일: '+D.acts.join(' / '));
  Object.keys(D.pre).forEach(function(k){var x=D.pre[k];L.push('SERP 「'+k+'」 (수집 '+(x.at||'').slice(0,10)+') AI 개요: '+(x.aio?x.aio.replace(/\n/g,' ').slice(0,350):'없음')+' | '+(x.top||[]).map(function(t){return t.position+'위 '+t.site+' '+t.title}).join(' / '))});
  if(SELK){var s=D.share[SELK]||[0,0];L.push('선택한 키워드 「'+SELK+'」 · 월 검색량 '+vv(SELK)+' · '+A.name+' '+(s[0]?'있음':'없음')+' · '+B.name+' '+(s[1]?'있음':'없음'));
    ['A','B'].forEach(function(sd){var ps=D.sides[sd].paths.filter(function(p){return p.indexOf(SELK)>=0});L.push('['+D.sides[sd].name+'] 「'+SELK+'」를 지나는 경로 일부:');ps.slice(0,20).forEach(function(p){L.push('- '+p.join(' → '))})})}
  else ['A','B'].forEach(function(sd){L.push('['+D.sides[sd].name+'] 대표 경로:');D.sides[sd].paths.slice(0,15).forEach(function(p){L.push('- '+p.join(' → '))})});
  return L.join('\n')}
function fill(q,hist){return T.chatPrompt.replace('{ctx}',function(){return chatContext()}).replace('{hist}',function(){return hist||'-'}).replace('{q}',function(){return q}).replace('{lang}',function(){return T.langName})}
function ask(text){var q=String(text||'').trim();if(!q||asking)return;qEl.value='';
  var OFF=!GPT&&!(window.claude&&window.claude.use);   // 파일 미리보기 · 페이지가 Claude를 부를 수 없음 → 요청문 복사
  if(GPT||OFF){var h0=MSG.filter(function(x){return x.role==='u'}).slice(-5).map(function(x){return 'Q: '+x.text}).join('\n');push({role:'u',text:q,k:SELK});handoff({role:'a',handoff:fill(q,h0),off:OFF});return}
  asking=true;push({role:'u',text:q,k:SELK});var m=push({role:'a',text:'',busy:true});
  use('sample').then(function(sample){if(!sample){m.busy=false;m.err=T.noSample;m.perm=true;asking=false;drawThread();return}
    var hist=MSG.filter(function(x){return (x.role==='u'||x.role==='a'&&x.text)&&x!==m}).slice(-7,-1).map(function(x){return (x.role==='u'?'Q: ':'A: ')+x.text}).join('\n');
    return sample(fill(q,hist),{onText:function(o){m.text=o.text;var el=thread.lastElementChild;if(el)el.innerHTML='<div class="tx">'+linkKw(o.text)+'</div>';thread.scrollTop=thread.scrollHeight}}).then(function(r){
      m.text=(r&&r.text)||m.text;m.busy=false;asking=false;drawThread();saveChat()})})
  .catch(function(e){m.busy=false;asking=false;m.err={not_granted:T.noSample,rate_limited:T.rate}[e&&e.code]||T.failed;m.perm=e&&e.code==='not_granted';drawThread()})}
var CKEY='data/users/me/chat/'+hid(D.key);
function saveChat(){var keep=MSG.filter(function(m){return !m.busy&&!m.err&&!m.handoff&&(m.role==='u'||m.text||m.role==='ana'&&m.res)}).slice(-40).map(function(m){return m.role==='ana'?{role:'ana',sd:m.sd,path:m.path,key:pkey(m.sd,m.path),at:m.at||0,saved:!!m.saved}:{role:m.role,text:m.text,k:m.k||null,path:m.path||null}});
  use('db').then(function(db){if(db)return db.doc(CKEY).set({key:D.key,items:keep,at:Date.now()})}).catch(function(){})}
function loadChat(){use('db').then(function(db){if(!db)return;return db.doc(CKEY).get().then(function(sn){var d=sn&&sn.exists&&sn.data();if(d&&d.items&&d.items.length&&!MSG.length){MSG=d.items.map(function(x){if(x.role==='ana'){var sv=SAVED[x.key];return {role:'ana',sd:x.sd,path:x.path,res:sv?sv.r:null,at:x.at,saved:x.saved}}return x}).filter(function(x){return x.role!=='ana'||x.res});drawThread()}})}).catch(function(){})}
document.getElementById('chat').addEventListener('click',function(e){var a=e.target.closest('[data-a]'),sg=e.target.closest('[data-sg]'),kw=e.target.closest('[data-kw2]');
  if(onPathBtn(e))return;
  if(kw){select(kw.getAttribute('data-kw2'));return}
  if(sg){ask(sugEl.__s[+sg.getAttribute('data-sg')]);return}
  if(!a)return;var w=a.getAttribute('data-a');
  if(w==='unsel')select(null);
  else if(w==='recopy'){var mm=MSG[+a.getAttribute('data-i')],ta=thread.querySelector('textarea[data-ho="'+a.getAttribute('data-i')+'"]');if(mm)copyText(mm.handoff,ta).then(function(ok){mm.copied=!!ok;drawThread()})}
  else if(w==='perm')use('permissions').then(function(pm){if(pm&&pm.manage)return pm.manage()}).catch(function(){alert(T.permMenu)})});

// ---------- 경로 분석 (키워드마다 SERP → Claude) ----------
var MCPMSG=T.mcp||{};
function serpOne(k,db,mcp){var key='serp/'+hid(k);if(D.pre&&D.pre[k])return Promise.resolve(D.pre[k]);
  return (db?db.doc(key).get().then(function(sn){var d=sn&&sn.exists&&sn.data();return d&&d.k===k?d:null}).catch(function(){return null}):Promise.resolve(null)).then(function(hit){
    if(hit)return hit;if(!mcp)return {k:k,err:T.noMcp};
    return mcp.callTool(D.lm,'serp',{gl:D.gl,keyword:k,num:10}).then(function(r){var pl=r&&r.payload;if(typeof pl==='string'){try{pl=JSON.parse(pl)}catch(_){}}
      if(!pl||typeof pl!=='object')return {k:k,err:T.badSerp};if(pl.result&&pl.result!=='OK')return {k:k,err:pl.reason||T.badSerp};
      var data=pl.data||[],ab=data.filter(function(b){return b.type==='ai_overview'})[0],aio='';
      if(ab){(ab.text_blocks||[]).forEach(function(b){if(b.type==='list'){(function w(l,d){(l||[]).forEach(function(i){aio+='  '.repeat(d)+'- '+(i.snippet||'')+'\n';w(i.list,d+1)})})(b.list,0)}else if(b.snippet)aio+=b.snippet+'\n'})}
      var top=data.filter(function(b){return b.type==='organic_results'}).sort(function(a,b){return (a.position||99)-(b.position||99)}).slice(0,3).map(function(b){return {position:b.position,site:b.site_name||'',title:b.title||'',url:b.url||'',snippet:b.snippet||''}});
      var v={k:k,at:pl.collected_at||'',aio:aio.slice(0,2400),top:top};if(db)db.doc(key).set(v).catch(function(){});return v},
      function(err){var c=err&&err.code;return {k:k,err:MCPMSG[c]||(err&&err.message)||T.badSerp,code:c}})})}
function pctx(sd,p){var o=sd==='A'?'B':'A',S=D.sides[sd],O=D.sides[o],k=p[0]===S.seed?p[p.length-1]:p[0],L=[];
  L.push('비교: '+D.sides.A.name+'(기준) vs '+D.sides.B.name+' · 이 경로는 '+S.name+' 쪽');
  L.push('월 검색량: '+p.map(function(x){return x+' '+(D.vol[x]!=null?Number(D.vol[x]).toLocaleString():'-')}).join(' · '));
  var oc=pathFor(o,k);L.push(oc?'다른 쪽('+O.name+')에서 「'+k+'」까지 가장 많이 지나는 경로: '+oc.path.join(' → '):'다른 쪽('+O.name+') 경로에는 「'+k+'」가 없음');
  return L.join('\n')}
function promptFor(sd,p,ev,tpl){return tpl.replace('{side}',function(){return D.sides[sd].name+' 쪽'}).replace('{path}',function(){return p.join(' → ')}).replace('{ctx}',function(){return pctx(sd,p)})
  .replace('{ev}',function(){return ev}).replace('{base}',function(){return D.sides.A.name}).replace('{lang}',function(){return T.langName})}
function preEv(p){var L=[];p.forEach(function(k){var x=D.pre&&D.pre[k];if(x)L.push('「'+k+'」 (수집 '+(x.at||'').slice(0,10)+') AI 개요: '+(x.aio?x.aio.replace(/\n/g,' ').slice(0,900):'없음')+' | '+(x.top||[]).map(function(t){return t.position+'위 '+t.site+' '+t.title}).join(' / '))});
  return L.length?'[미리 받은 SERP]\n'+L.join('\n'):''}
function analyze(sd,p){var OFF=!GPT&&!(window.claude&&window.claude.use);
  if(GPT||OFF){push({role:'u',text:T.anaSide.replace('{s}',D.sides[sd].name),path:p});var hm={role:'ana',sd:sd,path:p.slice(),handoff:promptFor(sd,p,preEv(p),D.hprompt),off:OFF};push(hm);copyText(hm.handoff).then(function(ok){hm.copied=!!ok;drawThread()});return}
  push({role:'u',text:T.anaSide.replace('{s}',D.sides[sd].name),path:p});var c=push({role:'ana',sd:sd,path:p.slice(),busy:true,stage:T.stSerp});var drawSel=function(){drawThread();drawBar()};drawSel();
  Promise.all([use('db'),use('mcp'),use('sample')]).then(function(r){var db=r[0],mcp=r[1],sample=r[2];
    if(!sample){c.busy=false;c.err=T.noSample;c.perm=true;drawSel();return}
    var ks=p.filter(function(k,i){return p.indexOf(k)===i});
    if(!mcp&&ks.some(function(k){return !(D.pre&&D.pre[k])})){c.busy=false;c.err=T.noMcp;c.perm=true;drawSel();return}
    var out=[],i=0;function next(){if(i>=ks.length)return Promise.resolve();var k=ks[i++];c.stage=T.stSerp+' ('+i+'/'+ks.length+') '+k;drawSel();return serpOne(k,db,mcp).then(function(v){out.push(v);return next()})}
    return next().then(function(){var bad=out.filter(function(x){return x.code==='server_not_connected'||x.code==='needs_reauth'||x.code==='not_in_manifest'||x.code==='blocked_by_policy'})[0];
      if(bad){c.busy=false;c.err=bad.err;c.perm=bad.code==='not_in_manifest';drawSel();return}
      if(!out.some(function(x){return !x.err})){c.busy=false;c.err=out[0]&&out[0].err||T.badSerp;drawSel();return}
      c.stage=T.stLlm;drawSel();
      var ev=out.map(function(x,j){var code='E'+(j+1);if(x.err)return code+' 「'+x.k+'」 SERP 없음';return code+' 「'+x.k+'」 (수집 '+(x.at||'').slice(0,10)+')\n'+code+'-AI AI 개요: '+(x.aio?x.aio.replace(/\n/g,' ').slice(0,1400):'없음')+'\n'+(x.top||[]).map(function(o){return code+'-'+o.position+' ['+o.site+'] '+o.title+' — '+(o.snippet||'')}).join('\n')}).join('\n\n');
      return sample.json(promptFor(sd,p,ev,D.prompt)).then(function(res){if(!res||!res.purpose)throw {code:'invalid'};
        var clean={purpose:String(res.purpose).slice(0,300),story:String(res.story||'').slice(0,900),
          reading:(res.reading||[]).filter(function(x){return p.indexOf(x.keyword)>=0}).slice(0,10).map(function(x){return {keyword:x.keyword,role:String(x.role||'').slice(0,20),meaning:String(x.meaning||'').slice(0,400),serp:String(x.serp||'').slice(0,400)}}),
          verdict:{met:String((res.verdict||{}).met||''),why:String((res.verdict||{}).why||'').slice(0,500)},
          insights:(res.insights||[]).slice(0,3).map(function(a){return String(a).slice(0,400)}),
          actions:(res.actions||[]).slice(0,3).map(function(a){return String(a).slice(0,300)}),ev:out};
        var key=pkey(sd,p),at=Date.now();SAVED[key]={r:clean,at:at};c.res=clean;c.at=at;c.busy=false;drawSel();saveChat();
        if(db)db.doc('pathAna/'+hid(key)).set({key:key,sd:sd,path:p,r:clean,savedAt:at}).then(loadList).catch(function(){})})})
  }).catch(function(e){c.busy=false;c.err={not_granted:T.noSample,rate_limited:T.rate}[e&&e.code]||T.failed;c.perm=e&&e.code==='not_granted';drawSel()})}
function resHtml(r,at){var vc={'충족':'met','met':'met','充足':'met','부분 충족':'part','partly met':'part','一部充足':'part'}[r.verdict&&r.verdict.met]||'not';
  var h='<div class="res"><p class="purpose">'+esc(r.purpose)+'</p><div style="font-size:13px">'+esc(r.story)+'</div>';
  if(r.insights&&r.insights.length)h+='<div class="ins"><h3>'+esc(T.insights)+'</h3><ul>'+r.insights.map(function(a){return '<li>'+esc(a)+'</li>'}).join('')+'</ul></div>';
  if(r.actions&&r.actions.length)h+='<h3 style="margin-top:10px">'+esc(T.actL)+'</h3><ul style="margin:0;padding-left:18px;font-size:13px">'+r.actions.map(function(a){return '<li>'+esc(a)+'</li>'}).join('')+'</ul>';
  if(r.verdict&&r.verdict.met)h+='<p style="font-size:13px;margin:10px 0 0"><span class="tag t-'+vc+'">'+esc(r.verdict.met)+'</span> '+esc(r.verdict.why)+'</p>';
  if((r.reading&&r.reading.length)||r.ev){h+='<details class="evd"><summary>'+esc(T.basis)+'</summary>';
    if(r.reading&&r.reading.length)h+='<div class="steps">'+r.reading.map(function(x){return '<div class="st"><b>'+esc(x.keyword)+'</b><span class="r">'+esc(x.role)+'</span><div>'+esc(x.meaning)+'</div><div class="s">'+esc(x.serp)+'</div></div>'}).join('')+'</div>';
    if(r.ev)h+='<details style="margin-top:8px"><summary>'+esc(T.evidence2)+'</summary>'+r.ev.map(evHtml).join('')+'</details>';
    h+='</details>'}
  if(at)h+='<div class="muted" style="font-size:11.5px;margin-top:8px">'+esc(T.savedAt)+' '+new Date(at).toLocaleString()+'</div>';
  return h+'</div>'}
function evHtml(x){var h='<div style="margin-top:8px"><b style="font-size:12.5px">'+esc(x.k)+'</b> <span class="muted" style="font-size:11.5px">'+esc((x.at||'').slice(0,10))+'</span>';
  if(x.err)return h+' <span class="muted">'+esc(x.err)+'</span></div>';
  h+='<div class="aio">'+(x.aio?esc(x.aio).replace(/\n/g,'<br>'):esc(T.noaio))+'</div><div class="org">'+(x.top||[]).map(function(o){var u=/^https?:/.test(o.url||'')?o.url:'';return '<div><small>'+o.position+' · '+esc(o.site)+'</small> '+(u?'<a href="'+esc(u)+'" target="_blank" rel="noopener">'+esc(o.title)+'</a>':esc(o.title))+'</div>'}).join('')+'</div></div>';return h}
// ---------- 저장된 경로 분석 ----------
var svl=document.getElementById('savedlist');
function loadList(){if(!svl)return;use('db').then(function(db){if(!db){svl.innerHTML='<p class="muted">'+esc(T.noRuntime)+'</p>';return}
  return db.collection('pathAna').orderBy('savedAt','desc').limit(200).get().then(function(q){var rows=[];q.docs.forEach(function(sn){var d=sn.data();if(d&&d.key&&d.r){SAVED[d.key]={r:d.r,at:d.savedAt};rows.push(d)}});
    drawBar();if(!rows.length){svl.innerHTML='<p class="muted">'+esc(T.noSaved)+'</p>';return}
    svl.innerHTML=rows.map(function(d,i){var nm=(D.sides[d.sd]||{}).name||'';return '<details class="svc"><summary><span class="num">'+(i+1)+'</span><span class="hd"><b>'+esc(d.r.purpose)+'</b><span><span class="tg2 '+(d.sd==='A'?'ca':'cx')+'">'+esc(nm)+'</span></span>'+crumb(d.path)+'</span>'
      +'<span class="meta"><span>'+new Date(d.savedAt).toLocaleDateString()+'</span><span class="tg"><span class="o">'+esc(T.detail)+'</span><span class="c">'+esc(T.close)+'</span></span></span></summary>'
      +'<div class="bd">'+resHtml(d.r,d.savedAt)+'</div><div class="acts2"><button class="btn" data-open="'+esc(d.key)+'">'+esc(T.showMap)+'</button><button class="btn" data-del="'+esc(d.key)+'">'+esc(T.del)+'</button></div></details>'}).join('');
    svl.querySelectorAll('details.svc').forEach(function(dt){dt.addEventListener('toggle',function(){if(dt.open)svl.querySelectorAll('details.svc[open]').forEach(function(o){if(o!==dt)o.open=false})})})})})
  .catch(function(){svl.innerHTML='<p class="muted">'+esc(T.noSaved)+'</p>'})}
if(svl)svl.addEventListener('click',function(e){var o=e.target.closest('[data-open]'),dl=e.target.closest('[data-del]');
  if(o){var key=o.getAttribute('data-open'),sd=key.split('|')[0],p=key.slice(2).split(' > '),S=D.sides[sd],k=p[0]===S.seed?p[p.length-1]:p[0];select(k);var m=document.getElementById('mapsec');if(m&&window.ccOpen)window.ccOpen(m);if(m)m.scrollIntoView({behavior:'smooth',block:'start'})}
  if(dl&&window.confirm(T.delAsk)){var key2=dl.getAttribute('data-del');use('db').then(function(db){if(db)return db.doc('pathAna/'+hid(key2)).delete()}).then(function(){delete SAVED[key2];loadList();drawBar()}).catch(function(){})}});
document.getElementById('send').addEventListener('click',function(){ask(qEl.value)});
qEl.addEventListener('keydown',function(e){if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();ask(qEl.value)}});
drawBar();drawSug();drawThread();if(!GPT){loadChat();loadList()}
})();
"""


# ───────── 경로 분석 (lm-search-context 에서 옮겨 옴) ─────────
# 한 경로(시드 → … → 키워드, 또는 키워드 → … → 시드)를 키워드마다 SERP(AI 개요 + 1~3위) 근거로 읽어
# 최종 검색 목적 · 단계별 읽기 · 판정 · 인사이트 · 할 일을 JSON 으로 받는다.
PATH_PROMPT = """너는 검색 행동 분석가이자 마케터다. 한 사람이 Google에서 아래 순서대로 이어서 검색했다(리스닝마인드 패스파인더 경로 · {side}). 각 키워드에 저장된 Google SERP 스냅샷의 AI 개요와 검색 결과 1~3위를 붙였다.

경로: {path}
{ctx}
{ev}

할 일:
1. 마지막 키워드와 뒤로 갈수록 붙는 조건(브랜드, 상품, 성별, 가격, 행동 등)을 근거로, 경로 전체가 향하는 최종 검색 목적을 한 문장으로 정해라.
2. 그 목적에 비추어 각 검색을 다시 읽어라. 뒤 키워드를 알고 나면 앞 검색이 실제로 무엇을 찾던 것인지 분명해진다. 각 검색의 역할과, 그 SERP가 무엇을 보탰고 무엇이 모자라 다음 검색이 필요했는지 써라.
3. SERP를 모두 합쳐 최종 목적이 해결됐는지 판정해라.
4. 이 경로에서 읽을 수 있는 인사이트를 1~3개 적어라. 단계 요약을 반복하지 말고, 경로 전체를 보아야 드러나는 것을 써라: 소비자가 무엇을 기준으로 비교·결정하는지, 어떤 브랜드·상품이 기준점이나 대안 역할을 하는지, SERP가 어디서 사람을 다른 곳으로 보내는지, 검색 목적과 SERP 사이의 빈틈 등. 각 인사이트에 근거를 붙여라.
5. 이 경로를 근거로 기준 쪽({base}) 마케터가 할 일을 1~3개 적어라(콘텐츠, SERP 노출, 상품 페이지, 광고 키워드 등 구체적으로).

원칙: 위 SERP와 키워드만 근거로 삼고 없는 사실을 지어내지 마라. SERP 수집일은 실제 검색 시점과 다를 수 있다. 근거는 E1, E2-AI, E3-1 같은 번호로 쓰지 말고 「키워드」 AI 개요, 「키워드」 검색 결과 2위(사이트명)처럼 읽는 사람이 바로 알 수 있는 말로 써라. 근거가 약하면 추정이라고 밝혀라. 크기는 월 검색량으로만 말하고 추정치를 만들지 마라. 답변 언어: {lang}. 키워드는 원문 그대로 둔다.

JSON 하나만 출력해라. 다른 글이나 코드 블록 표시는 쓰지 마라.
{"purpose":"최종 검색 목적 한 문장","story":"경로를 하나의 과정으로 읽은 해석 2~3문장","reading":[{"keyword":"경로의 키워드 그대로","role":"역할, 6자 안팎","meaning":"다시 읽은 이 검색의 의미 1문장","serp":"이 SERP가 보탠 것과 모자랐던 것 1문장 (근거는 「키워드」 AI 개요, 「키워드」 검색 결과 N위(사이트명)처럼)"}],"verdict":{"met":"충족, 부분 충족, 미충족 중 하나","why":"1~2문장"},"insights":["경로 전체에서 읽히는 인사이트 1문장 (근거: 「키워드」 AI 개요 또는 검색 결과 N위(사이트명))"],"actions":["마케터가 할 일"]}"""
PATH_MET = {"kr": None, "us": ("충족, 부분 충족, 미충족 중 하나", "one of: met, partly met, not met"),
            "jp": ("충족, 부분 충족, 미충족 중 하나", "充足、一部充足、未充足のいずれか")}


def handoff_prompt(base, gl, lm):
    """페이지가 Claude 를 부를 수 없을 때(파일 미리보기 · ChatGPT) 복사할 경로 분석 요청문.
    SERP 는 받는 쪽 대화의 ListeningMind 커넥터 serp 도구로 직접 조회하게 한다."""
    p = base.replace("각 키워드에 저장된 Google SERP 스냅샷의 AI 개요와 검색 결과 1~3위를 붙였다.",
                     f"각 키워드의 Google SERP는 {lm} 커넥터의 serp 도구로 직접 조회해라(gl={gl}, num=10). 아래 [미리 받은 SERP]에 있는 키워드는 다시 조회하지 말고 그것을 써라. 커넥터를 쓸 수 없으면 SERP를 지어내지 말고 연결이 필요하다고만 답해라.")
    i = p.index("\n\nJSON 하나만 출력해라")
    return p[:i] + "\n\n결과는 이 순서로 짧게 써라: 최종 검색 목적(한 문장) → 경로 해석(2~3문장) → 단계별 읽기(키워드마다 역할·의미·SERP 근거 한 줄) → 판정(충족·부분 충족·미충족 중 하나와 이유) → 인사이트(1~3개, 근거 출처) → 마케터가 할 일(1~3개). 마크다운 제목과 표는 쓰지 마라."


# ───────── render ─────────

def detect_host(v):
    if v in ("claude", "chatgpt"):
        return v
    if Path("/mnt/user-data").exists():
        return "claude"
    if Path("/mnt/data").exists():
        return "chatgpt"
    sys.exit("❌ 실행 중인 LLM 도구를 알 수 없습니다. render에 --host claude 또는 --host chatgpt 를 넘기세요.")


EXTRA_T = {
    "kr": {"askThis": "이 키워드 질문", "selectOnly": "선택", "outside": "이 쪽에서는 맵 범위(시드 앞뒤 3단계) 밖에 있음",
           "offCopied": "이 화면(파일 미리보기)에서는 페이지가 Claude를 직접 부를 수 없어서, 경로 데이터를 담은 분석 요청을 복사했습니다. Claude 대화창에 붙여 넣으면 바로 분석합니다. 페이지 안에서 답을 받으려면 리포트를 Claude.ai 페이지로 게시해 여세요.",
           "offCopyFail": "이 화면(파일 미리보기)에서는 페이지가 Claude를 직접 부를 수 없습니다. 아래 분석 요청을 선택·복사해 Claude 대화창에 붙여 넣으세요. 페이지 안에서 답을 받으려면 리포트를 Claude.ai 페이지로 게시해 여세요.",
           "offCopy": "다시 복사",
           "anaSide": "{s} 경로 분석", "anaTitle": "경로 분석", "savedAna": "저장된 분석", "reanalyze": "다시 분석", "viewSaved": "저장된 분석 보기",
           "anaPick": "맵이나 표에서 키워드를 누르면 시드부터 그 키워드까지의 경로를 고르고, 키워드마다 SERP를 근거로 그 경로의 검색 목적을 분석합니다.",
           "passing": "이 경로를 지나는 표본 경로", "noPath": "이 쪽 경로에는 없음",
           "insights": "이 경로에서 보이는 인사이트", "basis": "근거 보기 · 단계별 SERP 분석", "evidence2": "SERP 원문 (AI 개요 · 1~3위)", "savedAt": "저장", "noaio": "AI 개요 없음",
           "stSerp": "SERP 불러오는 중", "stLlm": "Claude가 검색 목적을 분석하는 중", "noMcp": "ListeningMind 커넥터 연결이 필요합니다. claude.ai 설정의 커넥터에서 ListeningMind를 연결한 뒤 다시 눌러 주세요.",
           "badSerp": "SERP를 불러오지 못했습니다.", "saved": "저장된 경로 분석", "noSaved": "아직 저장된 분석이 없습니다.", "detail": "분석 내용 보기", "close": "접기",
           "showMap": "맵에서 보기", "del": "삭제", "delAsk": "이 분석을 지울까요?", "actL": "마케팅 관점에서 할 일",
           "offCopiedP": "이 화면(파일 미리보기)에서는 페이지가 Claude를 직접 부를 수 없어서, 이 경로의 분석 요청을 복사했습니다. Claude 대화창에 붙여 넣으면 ListeningMind 커넥터로 SERP를 조회해 분석합니다. 페이지 안에서 분석·저장하려면 리포트를 Claude.ai 페이지로 게시해 여세요.",
           "mcp": {"server_not_connected": "ListeningMind 커넥터가 연결돼 있지 않습니다. claude.ai 설정의 커넥터에서 연결해 주세요.", "needs_reauth": "ListeningMind 연결이 만료됐습니다. claude.ai 설정의 커넥터에서 다시 연결해 주세요.",
                   "not_in_manifest": "이 페이지에서 ListeningMind 사용이 허용되지 않았습니다.", "blocked_by_policy": "조직 정책으로 ListeningMind를 쓸 수 없습니다.",
                   "server_unavailable": "ListeningMind 서버가 잠시 응답하지 않습니다.", "selection_required": "ListeningMind 커넥터를 골라 주세요."}},
    "us": {"askThis": "Ask about this", "selectOnly": "Select", "outside": "On this side, but beyond the map's 3 steps from the seed",
           "offCopied": "In this view (file preview) the page cannot call Claude, so an analysis request with the path data was copied. Paste it into your Claude chat. To get answers inside the page, publish the report as a Claude.ai page.",
           "offCopyFail": "In this view (file preview) the page cannot call Claude. Select and copy the request below and paste it into your Claude chat. To get answers inside the page, publish the report as a Claude.ai page.",
           "offCopy": "Copy again",
           "anaSide": "Analyze the {s} path", "anaTitle": "Path analysis", "savedAna": "Saved analysis", "reanalyze": "Analyze again", "viewSaved": "View saved analysis",
           "anaPick": "Click a keyword on a map or in a table to pick the path from the seed to it, then analyze that path's search purpose on SERP evidence for each keyword.",
           "passing": "Sampled paths through it", "noPath": "Not on this side",
           "insights": "Insights from this path", "basis": "Show evidence · step-by-step SERP analysis", "evidence2": "Raw SERPs (AI Overview · top 3)", "savedAt": "Saved", "noaio": "No AI Overview",
           "stSerp": "Loading SERPs", "stLlm": "Claude is analyzing the search purpose", "noMcp": "The ListeningMind connector is needed. Connect it in claude.ai Settings → Connectors and click again.",
           "badSerp": "Could not load the SERP.", "saved": "Saved path analyses", "noSaved": "No saved analyses yet.", "detail": "Show analysis", "close": "Collapse",
           "showMap": "Show on map", "del": "Delete", "delAsk": "Delete this analysis?", "actL": "Marketing to-dos",
           "offCopiedP": "In this view (file preview) the page cannot call Claude, so an analysis request for this path was copied. Paste it into your Claude chat; Claude looks up the SERPs through the ListeningMind connector. To analyze and save inside the page, publish the report as a Claude.ai page.",
           "mcp": {"server_not_connected": "ListeningMind is not connected. Connect it in claude.ai Settings → Connectors.", "needs_reauth": "ListeningMind connection expired. Reconnect it in Settings → Connectors.",
                   "not_in_manifest": "This page is not allowed to use ListeningMind.", "blocked_by_policy": "Your organization blocks ListeningMind here.",
                   "server_unavailable": "ListeningMind is temporarily unavailable.", "selection_required": "Choose which ListeningMind connector to use."}},
    "jp": {"askThis": "このキーワードを質問", "selectOnly": "選択", "outside": "こちらではマップ範囲（シード前後3段階）の外にあります",
           "offCopied": "この画面（ファイルのプレビュー）ではページからClaudeを直接呼べないため、経路データを含む分析リクエストをコピーしました。Claudeの会話欄に貼り付けてください。ページ内で回答を得るにはレポートをClaude.aiのページとして公開して開いてください。",
           "offCopyFail": "この画面（ファイルのプレビュー）ではページからClaudeを直接呼べません。下の分析リクエストを選択・コピーしてClaudeの会話欄に貼り付けてください。ページ内で回答を得るにはレポートをClaude.aiのページとして公開して開いてください。",
           "offCopy": "再コピー",
           "anaSide": "{s}の経路を分析", "anaTitle": "経路分析", "savedAna": "保存した分析", "reanalyze": "再分析", "viewSaved": "保存した分析を見る",
           "anaPick": "マップや表でキーワードを押すと、シードからそのキーワードまでの経路を選び、キーワードごとのSERPを根拠にその経路の検索目的を分析します。",
           "passing": "この経路を通るサンプル経路", "noPath": "こちらの経路にはありません",
           "insights": "この経路から見えるインサイト", "basis": "根拠を見る・段階別SERP分析", "evidence2": "SERP原文（AIによる概要・1〜3位）", "savedAt": "保存", "noaio": "AIによる概要なし",
           "stSerp": "SERPを読み込み中", "stLlm": "Claudeが検索目的を分析中", "noMcp": "ListeningMindコネクタの接続が必要です。claude.aiの設定→コネクタで接続してから再度押してください。",
           "badSerp": "SERPを読み込めませんでした。", "saved": "保存した経路分析", "noSaved": "保存した分析はまだありません。", "detail": "分析を見る", "close": "閉じる",
           "showMap": "マップで見る", "del": "削除", "delAsk": "この分析を削除しますか？", "actL": "マーケティング観点でやること",
           "offCopiedP": "この画面（ファイルのプレビュー）ではページからClaudeを直接呼べないため、この経路の分析リクエストをコピーしました。Claudeの会話欄に貼り付けると、ListeningMindコネクタでSERPを取得して分析します。ページ内で分析・保存するにはClaude.aiのページとして公開して開いてください。",
           "mcp": {"server_not_connected": "ListeningMindが接続されていません。claude.aiの設定→コネクタで接続してください。", "needs_reauth": "ListeningMindの接続が期限切れです。設定→コネクタで再接続してください。",
                   "not_in_manifest": "このページではListeningMindの利用が許可されていません。", "blocked_by_policy": "組織のポリシーでListeningMindを使えません。",
                   "server_unavailable": "ListeningMindサーバーが一時的に応答しません。", "selection_required": "ListeningMindコネクタを選んでください。"}},
}


def cmd_render(a):
    plan = load_json(a.plan)
    ev = load_json(a.evidence) if a.evidence and Path(a.evidence).exists() else []
    raw = load_json(a.analysis)
    host = detect_host(a.host)
    lang = a.lang if a.lang in LABELS else "kr"
    T = dict(LABELS[lang])
    G = GPT_T[lang] if host == "chatgpt" else {}
    if "foot" in G:
        T["foot"] = G["foot"]
    e = html.escape
    mode, A, B, share = plan["mode"], plan["A"], plan["B"], plan["share"]
    if mode == "time":
        nA, nB = T["ago"].replace("{n}", str(PERIODS[plan["period"]])), T["now"]
    else:
        nA, nB = A["seed"], B["seed"]
    lgBoth = T["lgBothT"] if mode == "time" else T["lgBothK"]
    lgA = T["lgOnly"].replace("{s}", T["past"] if mode == "time" else f"「{A['seed']}」({T['base']})")
    lgB = T["lgOnly"].replace("{s}", T["now"] if mode == "time" else f"「{B['seed']}」")
    kwset = set(share)
    warn = []

    def kws_of(x):
        ks = [k for k in (x.get("keywords") or []) if k in kwset]
        bad = [k for k in (x.get("keywords") or []) if k not in kwset]
        if bad:
            warn.append(f"경로에 없는 키워드를 뺐습니다 · {', '.join(bad)}")
        return ks[:5]

    chg = {c["id"]: c for c in plan.get("changes") or []}
    difs = []
    simil = plan.get("similar") or []

    def sim_match(k):
        return [x for x in simil if k in (x["k"], x["kb"])]
    sims = []
    for x in (raw.get("similarities") or [])[:3]:
        if not x.get("title"):
            continue
        br = [k for k in (x.get("branches") or []) if sim_match(k)]
        if not br:
            warn.append(f"공통 경로(plan.similar)에 없는 갈래라 유사점에서 뺐습니다 · {x.get('title')}")
            continue
        sims.append({"title": clean(x["title"], 140), "detail": clean(x.get("detail"), 600), "keywords": kws_of(x), "branches": br,
                     "flow": sum(m.get("common", 0) for k in br for m in sim_match(k)[:1])})
    sims.sort(key=lambda x: -x["flow"])
    for x in (raw.get("differences") or [])[:3]:
        if not x.get("title"):
            continue
        cid = [c for c in ([x["change"]] if isinstance(x.get("change"), str) else (x.get("change") or [])) if c in chg][:2]
        if not cid:
            warn.append(f"경로 변화(C1…)를 가리키지 않는 차이점이라 뺐습니다 · {x.get('title')} ({x.get('change')})")
            continue
        br = [k for k in (x.get("branches") or []) if any(k == it["k"] for c in cid for it in chg[c]["a"] + chg[c]["b"])
              or any(k in (sx["k"], sx["kb"]) for c in cid for sx in chg[c].get("shared") or [])]
        difs.append({"title": clean(x["title"], 140), "detail": clean(x.get("detail"), 600), "keywords": kws_of(x), "change": cid, "branches": br})
    serp = {x["keyword"]: x for x in ev if x.get("ok")}

    def evid(x):
        out = []
        for it in (x.get("evidence") or [])[:4]:
            k, src = it.get("keyword"), str(it.get("source") or "").lower().replace("top", "").strip()
            sv = serp.get(k)
            if not sv:
                warn.append(f"SERP를 받지 않은 키워드라 근거에서 뺐습니다 · 「{k}」 ({x.get('title')})")
                continue
            if src in ("aio", "ai", "ai_overview"):
                if not sv.get("aio"):
                    warn.append(f"AI 개요가 없는 SERP라 근거에서 뺐습니다 · 「{k}」")
                    continue
                out.append({"k": k, "src": "aio", "point": clean(it.get("point"), 300), "at": str(sv.get("at") or "")[:10],
                            "text": aio_text(sv["aio"])[:900]})
            elif src in ("1", "2", "3"):
                t = next((t for t in sv.get("top") or [] if str(t.get("position")) == src), None)
                if not t:
                    warn.append(f"검색 결과 {src}위가 없어 근거에서 뺐습니다 · 「{k}」")
                    continue
                out.append({"k": k, "src": src, "point": clean(it.get("point"), 300), "at": str(sv.get("at") or "")[:10],
                            "site": t.get("site") or "", "title": t.get("title") or "", "url": t.get("url") or ""})
            else:
                warn.append(f"source는 aio · 1 · 2 · 3 중 하나여야 합니다 · 「{k}」 {it.get('source')}")
        return out

    acts = [{"title": clean(x["title"], 120), "why": clean(x.get("why"), 400), "how": clean(x.get("how"), 400), "keywords": kws_of(x), "ev": evid(x)}
            for x in (raw.get("actions") or [])[:5] if x.get("title")]
    if serp:
        noev = [x["title"] for x in acts if not x["ev"]]
        if noev:
            for w in warn:
                print(f"  ⚠ {w}")
            sys.exit("❌ SERP 근거(AI 개요 · 검색 결과 1~3위)가 없는 할 일이 있습니다 · " + " / ".join(noev) + " · analysis.json의 evidence를 채우세요.")
    # 차이점의 중요도 · 그 차이점이 가리키는 갈래(없으면 그 변화의 모든 갈래)의 월 검색량 합을 가장 큰 차이점과 비교
    for x in difs:
        its = [it for c in x["change"] for it in chg[c]["a"] + chg[c]["b"] if (not x["branches"] or it["k"] in x["branches"]) and not it.get("nm")]
        x["flow"] = sum(it.get("vol", 0) for it in its)   # 크기 = 가리키는 한쪽 갈래 키워드의 월 검색량 합
    difs.sort(key=lambda x: -x["flow"])   # 결론 순서 = 월 검색량 순
    mxf = max([x["flow"] for x in difs] or [0])
    for x in difs:
        x["grade"] = grade(x["flow"], mxf)
    if len(difs) < min(3, len(chg)) or not difs:
        for w in warn:
            print(f"  ⚠ {w}")
        sys.exit("❌ 경로 변화(C1…)에 연결된 차이점이 3개보다 적습니다. 분석 JSON의 differences를 3개로, 각각 change를 붙여 다시 쓰세요.")
    if simil and len(sims) < min(3, len(simil)):
        for w in warn:
            print(f"  ⚠ {w}")
        sys.exit("❌ plan.similar 에 연결된 유사점이 3개보다 적습니다. 분석 JSON의 similarities를 3개로, 각각 branches(공통 갈래 키워드)를 붙여 다시 쓰세요.")
    if not acts:
        sys.exit("❌ 마케팅 액션이 하나도 없습니다. 분석 JSON의 actions를 다시 쓰세요.")
    summary = clean(raw.get("summary"), 700)

    jt = dict(JS_T[lang])
    jt.update(EXTRA_T[lang])
    jt.update({k: T[k] for k in ("more", "less", "absent", "volL", "shareL", "presY", "presN", "expand", "shrink", "findN")})
    jt.update({"lgBoth": lgBoth, "lgA": lgA, "lgB": lgB})
    for k in ("chatHint", "chatEmpty", "chatPh", "send", "gptCopied", "gptCopyFail", "gptCopy"):
        if k in G:
            jt[k] = G[k]
    if host == "chatgpt":
        for k in ("noRuntime", "noSample", "permMenu", "permBtn", "noMcp", "stLlm", "mcp", "offCopied", "offCopyFail", "offCopiedP"):
            jt.pop(k, None)

    def side(S, name):
        return {"name": name, "seed": S["seed"], "paths": S["paths"], "next": S["next"], "prev": S["prev"]}
    key = f"{mode}|{plan['gl']}|{A['seed']}|{B['seed'] if mode == 'keyword' else plan['period']}"
    data = {"mode": mode, "key": key, "gl": plan["gl"], "host": host, "depth": MAP_DEPTH, "keep": list(MAP_KEEP), "t": jt,
            "sides": {"A": side(A, nA), "B": side(B, nB)}, "share": share, "nonMkt": plan.get("nonMkt") or {}, "seedVol": [A.get("seedVolume", 0), B.get("seedVolume", 0)],
            "diff": {k: plan["diff"][k] for k in ("next", "prev", "kw", "overlap") } | ({"cross": plan["diff"]["cross"]} if plan["diff"].get("cross") else {}),
            "summary": summary, "sims": [x["title"] for x in sims], "difs": [x["title"] for x in difs], "changes": [{"id": c["id"], "dir": c["dir"], "prefix": c["prefix"], "prefixB": c.get("prefixB", c["prefix"]),
                                                    "grade": c.get("grade"), "a": [[i["k"], i["share"], [n[0] for n in i["next"]], i.get("flow", 0), i.get("vol", 0)] for i in c["a"]],
                                                    "b": [[i["k"], i["share"], [n[0] for n in i["next"]], i.get("flow", 0), i.get("vol", 0)] for i in c["b"]]} for c in chg.values()], "acts": [x["title"] for x in acts],
            "pre": {x["keyword"]: {"k": x["keyword"], "at": x.get("at") or "", "aio": aio_text(x.get("aio"))[:2400],
                                   "top": [{k: t.get(k) for k in ("position", "site", "title", "url", "snippet")} for t in (x.get("top") or [])]}
                    for x in ev if x.get("ok")},
            "lm": a.lm_server, "vol": plan.get("volumes") or {}}
    pp = PATH_PROMPT.replace(*PATH_MET[lang]) if PATH_MET.get(lang) else PATH_PROMPT
    data["prompt"] = pp
    data["hprompt"] = handoff_prompt(pp, plan["gl"], a.lm_server)
    dj = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")

    vols = plan.get("volumes") or {}

    def chip(k):
        # 칩에는 키워드 자체의 월 검색량을 붙인다 · 경로 비중은 호버 카드에서 본다
        v = vols.get(k)
        return f'<span class="chip" data-kw="{e(k)}">{e(k)}<span class="sh">{e(T["volS"])} {fmt(v) if v is not None else "–"}</span></span>'

    def stc(k):
        s = share.get(k, [0, 0])
        return "cb" if s[0] > 0 and s[1] > 0 else ("ca" if s[0] > 0 else "cx")

    def table(rows, title):
        if not rows:
            return ""
        NL = NM_LABEL.get(lang, NM_LABEL["us"])
        tr = []
        for r in rows[:12]:
            c = "cb" if r["na"] and r["nb"] else ("ca" if r["na"] else "cx")
            name = {"cb": lgBoth, "ca": lgA, "cx": lgB}[c]
            lab = r["k"] + (f' / {r["kb"]}' if r.get("kb") else "")
            va = vols.get(r["k"]) if r["na"] else None
            vb = vols.get(r.get("kb") or r["k"]) if r["nb"] else None
            nmt = f'<span class="nmtag">{e(NL["tag"])}</span>' if r.get("nm") else ""
            tr.append(f'<tr data-kw="{e(r["k"])}"{" class=nmr" if r.get("nm") else ""}><td>{e(lab)}' + (f'<span class="tg2 {c}">{e(name)}</span>' if name else "") + nmt
                      + f'</td><td class="v">{fmt(va) if va is not None else "–"}</td><td class="v">{fmt(vb) if vb is not None else "–"}</td></tr>')
        return (f'<div><h3>{e(title)}</h3><table class="ctb"><thead><tr><th>{e(T["tblK"])}</th><th>{e(nA)} · {e(T["volL"])}</th><th>{e(nB)} · {e(T["volL"])}</th>'
                f'</tr></thead><tbody>{"".join(tr)}</tbody></table></div>')

    def mapbox(sid, S, name):
        sub = f'「{S["seed"]}」 · ' if mode == "time" else ""
        return (f'<div class="panel mapbox" id="map-{sid}"><div class="phead"><span><span class="lb">{e(name)}</span>'
                f'<span class="mt">{e(sub)}{e(T["paths"])} {S["pathCount"]} · {e(T["vol"])} {fmt(S["seedVolume"])}</span><span class="abs" hidden></span></span>'
                f'<span class="zoom"><button type="button" data-z="all">{e(T["expAll"])}</button><button type="button" data-z="none">{e(T["colAll"])}</button>'
                f'<button type="button" data-z="in" aria-label="+">＋</button><button type="button" data-z="out" aria-label="−">−</button>'
                f'<button type="button" data-z="fit">{e(T["fit"])}</button><button type="button" class="solo" data-solo="{sid}" title="{e(T["viewOnly"].format(s=name))}">{e(T["expand"])}</button></span></div>'
                f'<div class="stage"><svg class="pm" preserveAspectRatio="xMidYMid meet" role="img" aria-label="{e(name)}"><g class="vp"></g></svg></div></div>')

    def pathrow(S, c, it, cls, name):
        p = seq_of(S["seed"], c, it["k"], side="A" if S is A else "B")
        head = len(p) - 1 if c["dir"] == "after" else 0
        cells = []
        for j, k in enumerate(p):
            cl = cls if j == head else ("seed" if k == S["seed"] else "")
            cells.append(f'<span class="{cl}" data-kw="{e(k)}">{e(k)}</span>')
        nx = ", ".join(k for k, _ in it["next"])
        mg = f' · <span class="mg">{e(T["merge"])} {e(", ".join(it["merge"]))}</span>' if it["merge"] else ""
        if it.get("nm"):
            NL = NM_LABEL.get(lang, NM_LABEL["us"])
            return (f'<div class="pr {cls} nm"><span class="who">{e(name)}</span><span class="crumb">{"<i>›</i>".join(cells)}</span>'
                    f'<span class="nmtag">{e(NL["tag"])} · {e(NL.get(it["nm"], it["nm"]))}</span>'
                    f'<span class="fl">{e(T["volL"])} {fmt(it.get("vol", 0))}</span></div>')
        return (f'<div class="pr {cls}"><span class="who">{e(name)}</span><span class="crumb">{"<i>›</i>".join(cells)}</span>'
                + f'<span class="sv">{e(T["volL"])} {fmt(it.get("vol", 0))}</span>' + (f'<span class="nx">{e(T["then"] if c["dir"] == "after" else T["before"])} {e(nx)}</span>' if nx else "") + f'{mg}</div>')

    def simrow(m):
        if m.get("kind") == "kw":   # 같은 키워드가 두 쪽 경로에 모두 나옴 (자리는 다를 수 있음) · 쪽마다 한 줄
            rows = []
            for sd, S, path, d, cls, nm in (("A", A, m["pathA"], m["dir"], "ca", nA), ("B", B, m["pathB"], m.get("dirB", m["dir"]), "cx", nB)):
                p = ([S["seed"]] + path) if d == "after" else (list(reversed(path)) + [S["seed"]])
                cells = [f'<span class="{cls if k == m["k"] else ("seed" if k == S["seed"] else "")}" data-kw="{e(k)}">{e(k)}</span>' for k in p]
                rows.append(f'<div class="pr {cls}"><span class="who">{e(nm)}</span><span class="crumb">{"<i>›</i>".join(cells)}</span>'
                            + f'<span class="sv">{e(T["volL"])} {fmt(m.get("va" if sd == "A" else "vb", 0))}</span>'
                            + '</div>')
            return "".join(rows)
        p = m["pathA"] if m["dir"] == "after" else list(reversed(m["pathA"]))
        p = ([A["seed"]] + p) if m["dir"] == "after" else (p + [A["seed"]])
        head = len(p) - 1 if m["dir"] == "after" else 0
        cells = [f'<span class="{"cb" if j == head else ("seed" if k == A["seed"] else "")}" data-kw="{e(k)}">{e(k)}{(" / " + e(m["kb"])) if j == head and m["kb"] != m["k"] else ""}</span>'
                 for j, k in enumerate(p)]
        return (f'<div class="pr cb"><span class="who">{e(lgBoth)}</span><span class="crumb">{"<i>›</i>".join(cells)}</span>'
                f'<span class="sv">{e(T["volL"])} {e(nA)} {fmt(m.get("va", 0))} · {e(nB)} {fmt(m.get("vb", 0))}</span></div>')

    def sharedrow(c, sx):
        p = seq_of(A["seed"], c, sx["k"], side="A")
        head = len(p) - 1 if c["dir"] == "after" else 0
        cells = [f'<span class="{"cb" if j == head else ("seed" if k == A["seed"] else "")}" data-kw="{e(k)}">{e(k)}</span>' for j, k in enumerate(p)]
        if sx["kb"] != sx["k"]:
            cells[head] = cells[head][:-7] + f' / {e(sx["kb"])}</span>'
        return (f'<div class="pr cb"><span class="who">{e(lgBoth)}</span><span class="crumb">{"<i>›</i>".join(cells)}</span>'
                f'<span class="sv">{e(T["volL"])} {e(nA)} {fmt(vols.get(sx["k"], 0))} · {e(nB)} {fmt(vols.get(sx["kb"], 0))}</span>'
                '</div>')

    def pathcmp(c, only=()):
        def pick(its):   # 월 검색량 큰 갈래부터
            its = sorted(its, key=lambda it: (bool(it.get("nm")), -it.get("vol", 0), -it["share"]))
            return [it for it in its if it["k"] in only] if only else its[:2]
        rows = [pathrow(A, c, it, "ca", lgA) for it in pick(c["a"])] + [pathrow(B, c, it, "cx", lgB) for it in pick(c["b"])]
        shs = [sx for sx in c.get("shared") or [] if (sx["k"] in only or sx["kb"] in only)] if only else (c.get("shared") or [])[:1]
        rows += [sharedrow(c, sx) for sx in shs]
        return f'<div class="pcmp" data-c="{e(c["id"])}">{"".join(rows)}</div>'

    def evhtml(items):
        if not items:
            return ""
        rows = []
        for v in items:
            if v["src"] == "aio":
                rows.append(f'<div class="evi"><span class="src aio">{e(T["aioL"])}</span><span class="kw">「{e(v["k"])}」</span>{e(v["point"])}'
                            f'<details><summary>{e(T["raw"])} · {e(v["at"])}</summary><div class="aiox">{e(v["text"])}</div></details></div>')
            else:
                ttl = (f'<a href="{e(v["url"])}" target="_blank" rel="noopener">{e(v["title"])}</a>'
                       if re.match(r"^https?://[^/\s]+\.[^/\s]+", v["url"]) else e(v["title"]))   # 실제 URL이 없으면 링크를 걸지 않는다
                rows.append(f'<div class="evi"><span class="src">{e(T["rankL"].replace("{n}", v["src"]))} · {e(v["site"])}</span><span class="kw">「{e(v["k"])}」</span>'
                            f'{ttl} — {e(v["point"])} <small>{e(v["at"])}</small></div>')
        return f'<div class="evs"><span class="lab">{e(T["evs"])}</span>{"".join(rows)}</div>'

    has_vol = bool(A.get("seedVolume") or B.get("seedVolume"))

    def badge(g):
        return f'<span class="gb {g}">{e({"high": T["gHigh"], "mid": T["gMid"], "low": T["gLow"]}[g])}</span>' if has_vol else ""

    def spark(ser):
        if len(ser) < 2:
            return ""
        vs = [v for _, v in ser]
        mx = max(vs) or 1
        W, Hh = 260, 46
        pts = " ".join(f"{i * W / (len(vs) - 1):.1f},{Hh - v / mx * (Hh - 6) - 3:.1f}" for i, v in enumerate(vs))
        mark = ""
        if mode == "time":
            j = len(vs) - 1 - PERIODS[plan["period"]]
            if 0 <= j < len(vs):
                x = j * W / (len(vs) - 1)
                mark = f'<line x1="{x:.1f}" y1="0" x2="{x:.1f}" y2="{Hh}" class="mk"/>'
        return (f'<svg class="spk" viewBox="0 0 {W} {Hh}" preserveAspectRatio="none">{mark}<polyline points="{pts}"/></svg>'
                f'<div class="spl"><span>{e(ser[0][0])}</span><span>{e(ser[-1][0])}</span></div>')

    def impsec():
        if not has_vol:
            return ""
        cards = []
        for sid, S, nm in (("A", A, nA), ("B", B, nB)):
            cards.append(f'<div class="sv2 {"ca" if sid == "A" else "cx"}"><small>{e(nm)} · 「{e(S["seed"])}」</small><b>{fmt(S["seedVolume"])}</b>'
                         f'<span class="muted">{e(T["volL"])}</span></div>')

        def lab_of(path, kb, k, d, m=None):
            if m and m.get("kind") == "kw":
                return f'「{k}」 · {T["bothKw"]}'
            p = path if d == "after" else list(reversed(path))
            t = " → ".join(p) + ("" if k == kb else f" / {kb}")
            return (f'{A["seed"]} → ' + t) if d == "after" else (t + f' → {A["seed"]}')
        srows = []
        for i, m in enumerate((plan.get("similar") or [])[:8], 1):
            srows.append(f'<tr data-kw="{e(m["k"])}"><td class="v">{i}</td><td><span class="lnk" data-kw="{e(m["k"])}">{e(lab_of(m["pathA"], m["kb"], m["k"], m["dir"], m))}</span></td>'
                         f'<td class="v">{fmt(m.get("va", 0))}</td><td class="v">{fmt(m.get("vb", 0))}</td></tr>')
        drows = []
        kname, kcls = {"a": lgA, "b": lgB}, {"a": "ca", "b": "cx"}
        for i, r in enumerate(branch_rank(plan)[:8], 1):
            drows.append(f'<tr data-kw="{e(r["k"])}"><td class="v">{i}</td><td><span class="lnk" data-kw="{e(r["k"])}">{e(r["label"])}</span> '
                         f'<span class="tg2 {kcls[r["kind"]]}">{e(kname[r["kind"]])}</span></td><td class="v">{fmt(r["vol"])}</td></tr>')
        simtbl = (f'<div><h3 class="imph">{e(T["simT"])}</h3><table class="ctb imp"><thead><tr><th>#</th><th>{e(T["branchL"])}</th>'
                  f'<th>{e(nA)}</th><th>{e(nB)}</th></tr></thead><tbody>{"".join(srows) or "<tr><td colspan=4>–</td></tr>"}</tbody></table></div>')
        diftbl = (f'<div><h3 class="imph">{e(T["difT"])}</h3><table class="ctb imp"><thead><tr><th>#</th><th>{e(T["branchL"])}</th>'
                  f'<th>{e(T["volL"])}</th></tr></thead><tbody>{"".join(drows) or "<tr><td colspan=3>–</td></tr>"}</tbody></table></div>')
        nmk = list(plan.get("nonMkt") or {})
        NL = NM_LABEL.get(lang, NM_LABEL["us"])
        note = (f'<p class="muted" style="font-size:12px;margin:8px 0 0">{e(NL["tag"])}: {e(", ".join(nmk[:6]))}{" …" if len(nmk) > 6 else ""}</p>' if nmk else "")
        return (f'<section class="box"><h2>{e(T["imp"])}</h2><p class="muted" style="font-size:12.5px;margin:0 0 10px">{e(T["impHint"])}</p>'
                f'<div class="svs">{"".join(cards)}</div><div class="sdgrid">{simtbl}{diftbl}</div>{note}</section>')

    nA_map = nA if mode == "time" else f'{nA} · {T["base"]}'
    modeName = T["modeTime"] if mode == "time" else f'{T["modeKw"]} · {T["base"]} {A["seed"]}'
    intro = T["hIntroTime"] if mode == "time" else T["hIntroKw"]
    o = plan["diff"]["overlap"]
    legend = [("cb", lgBoth), ("ca", lgA), ("cx", lgB)]
    H = [f'<!doctype html><html lang="{ {"kr": "ko", "jp": "ja"}.get(lang, "en") }"><head><meta charset="utf-8">',
         '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">',
         f'<title>{e(T["title"])} · {e(A["seed"])}{" vs " + e(B["seed"]) if mode == "keyword" else ""}</title><style>{CSS_BASE}{CSS_CC}</style></head><body class="mode-{mode}"><div class="wrap">',
         f'<div class="dash-card"><div class="dash-cover">'
         f'<div class="dash-eyebrow">{e(T["title"])} · {e(T["market"])} {e(plan["gl"])}</div>'
         f'<div class="dash-title">{e(T["hTitle"])}<span class="modechip">{e(modeName)}</span></div>'
         f'<div class="vs"><div class="sd"><small>{"A" if mode == "time" else "A · " + e(T["base"])}</small>{e(nA)}{"" if mode == "keyword" else " · 「" + e(A["seed"]) + "」"}</div><span class="arrow">→</span>'
         f'<div class="sd"><small>{"B" if mode == "time" else "B · " + e(T["cmp"])}</small>{e(nB)}{"" if mode == "keyword" else " · 「" + e(B["seed"]) + "」"}</div></div>'
         f'<div class="dash-meta">{e(T["hDate"])}: {e(plan.get("date") or "")} · {e(T["paths"])} {A["pathCount"]} / {B["pathCount"]} · '
         f'{e(T["kws"])} {A["keywordCount"]} / {B["keywordCount"]}</div>'
         f'</div><div class="dash-purpose"><b>{e(T["hPurpose"])}</b><p>{e(intro)}</p></div></div>',
         '<div class="banner" id="banner" hidden></div>',
         f'<div class="secbar" id="secbar" data-l="{e(json.dumps(FOLD.get(lang, FOLD["us"]), ensure_ascii=False))}">'
         f'<button type="button" class="btn" id="secOpen">{e(FOLD.get(lang, FOLD["us"])[2])}</button>'
         f'<button type="button" class="btn" id="secClose">{e(FOLD.get(lang, FOLD["us"])[3])}</button></div>',
         f'<section class="box" id="sumsec"><h2>{e(T["summary"])}</h2><p style="margin:0">{e(summary)}</p><p class="muted basis">{e(T["basisNote"])}</p></section>',
         impsec()]
    if sims:
        H.append(f'<section class="box" id="simsec"><h2>{e(T["sims"])}</h2><div class="diffs">')
        for i, x in enumerate(sims):
            rows = "".join(simrow(m) for k in x["branches"] for m in sim_match(k)[:1])
            H.append(f'<div class="dif sim"><span class="no">S{i+1}</span><div class="bd"><b class="t">{e(x["title"])}</b>'
                     f'<div class="pcmp">{rows}</div><span>{e(x["detail"])}</span>'
                     f'<span>{"".join(chip(k) for k in x["keywords"])}</span></div></div>')
        H.append('</div></section>')
    H.append(f'<section class="box" id="difsec"><h2>{e(T["diffs"])}</h2><div class="diffs">')
    for i, x in enumerate(difs):
        gr = x["grade"]
        H.append(f'<div class="dif"><span class="no">D{i+1}</span><div class="bd"><b class="t">{badge(gr)}{e(x["title"])}</b>'
                 f'{"".join(pathcmp(chg[c], x["branches"]) for c in x["change"])}<span>{e(x["detail"])}</span>'
                 f'<span>{"".join(chip(k) for k in x["keywords"])}</span></div></div>')
    H.append(f'</div></section><section class="box" id="actsec"><h2>{e(T["actions"])}</h2><div class="acts">')
    for i, x in enumerate(acts):
        H.append(f'<div class="act"><b class="t"><span class="no">M{i+1}</span>{e(x["title"])}</b>'
                 f'<span><span class="lab">{e(T["why"])}</span> {e(x["why"])}</span><span><span class="lab">{e(T["how"])}</span> {e(x["how"])}</span>'
                 f'<span>{"".join(chip(k) for k in x["keywords"])}</span>{evhtml(x["ev"])}</div>')
    H.append('</div></section>')
    # 경로 맵 비교는 페이지 맨 위(헤더 바로 아래)에 둔다
    H.insert(H.index('<div class="banner" id="banner" hidden></div>') + 2, f'<section class="box" id="mapsec"><h2>{e(T["map"])}</h2><p class="muted" style="font-size:12.5px;margin:0 0 8px">{e(T["mapHintTime"] if mode == "time" else T["mapHintKw"])}</p>'
             f'<div class="lgd">{"".join(f"<span><i class={chr(34)}{c}{chr(34)}></i>{e(n)}</span>" for c, n in legend)}</div>'
             f'<div class="find"><input type="search" id="fq" placeholder="{e(T["find"])}" aria-label="{e(T["find"])}" autocomplete="off">'
             f'<button type="button" class="btn" id="fgo">{e(T["findGo"])}</button><span class="muted fcount" id="fcount"></span>'
             f'</div>'
             f'<div class="flist" id="flist" hidden></div>'
             f'<div class="vsw" id="vsw" role="group" aria-label="{e(T["viewL"])}"><span class="lab">{e(T["viewL"])}</span>'
             f'<button type="button" class="btn on" data-view="" aria-pressed="true">{e(T["viewBoth"])}</button>'
             f'<button type="button" class="btn" data-view="A" aria-pressed="false">{e(T["viewOnly"].format(s=nA))}</button>'
             f'<button type="button" class="btn" data-view="B" aria-pressed="false">{e(T["viewOnly"].format(s=nB))}</button>'
             f'<span class="sep"></span><button type="button" class="btn" data-all="1">{e(T["expAllBoth"])}</button>'
             f'<button type="button" class="btn" data-all="0">{e(T["colAllBoth"])}</button></div>'
             f'<div class="maps" id="maps">{mapbox("A", A, nA_map)}{mapbox("B", B, nB)}</div>'
             f'<div class="selbar mapsel" id="mapsel"></div></section>')
    H.append(f'<section class="box"><h2>{e(T["tbl"])}</h2><div class="tbls">{table(plan["diff"]["next"], T["tblNext"])}{table(plan["diff"]["prev"], T["tblPrev"])}</div>'
             f'<p class="ovl">{e(T["overlap"].format(c=o["common"], a=nA, x=o["onlyA"], b=nB, y=o["onlyB"]))} · Jaccard {o["jaccard"]}</p></section>')
    H.append(f'<section class="box chat" id="chat"><div class="chat-h"><h2>{e(jt["chat"])}</h2><span class="muted" style="font-size:12px">{e(jt["chatHint"])}</span></div>'
             f'<div class="selbar" id="selbar"></div><div class="thread" id="thread"></div><div class="sug" id="sug"></div>'
             f'<div class="cin"><textarea id="q" rows="2" placeholder="{e(jt["chatPh"])}" aria-label="{e(jt["chat"])}"></textarea><button type="button" class="btn pri" id="send">{e(jt["send"])}</button></div></section>')
    if host == "claude":
        H.append(f'<section class="box" id="savedsec"><h2>{e(jt["saved"])}</h2><div class="svl" id="savedlist"><p class="muted">…</p></div></section>')
    H.append('<div class="pop" id="pop" hidden></div>')
    H.append(f'<p class="muted" style="font-size:12px">{e(T["foot"])} · lm-context-comparison v{SKILL_VERSION}</p></div>')
    H.append(f'<script type="application/json" id="cc-data">{dj}</script><script>{JS}</script></body></html>')
    Path(a.out).write_text("".join(H), encoding="utf-8")
    print(f"✓ 리포트 → {a.out} · 모드 {mode} · 대상 도구 {host} · 차이점 {len(difs)}개 · 할 일 {len(acts)}개")
    for w in warn:
        print(f"  ⚠ {w}")


def main():
    p = argparse.ArgumentParser(description="Context Comparison")
    s = p.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("kwparams")
    x.add_argument("--paths-a", required=True); x.add_argument("--paths-b", required=True)
    x.add_argument("--seed-a"); x.add_argument("--seed-b"); x.add_argument("--gl", required=True); x.add_argument("--out", required=True)
    x = s.add_parser("plan")
    x.add_argument("--mode", required=True, choices=["time", "keyword"])
    x.add_argument("--paths-a", required=True, help="time: 과거 시점 경로 · keyword: 시드 경로")
    x.add_argument("--paths-b", required=True, help="time: 현재 경로 · keyword: 비교 키워드 경로")
    x.add_argument("--seed", required=True); x.add_argument("--seed-b", help="keyword 모드의 비교 키워드")
    x.add_argument("--period", choices=list(PERIODS), help="time 모드의 과거 시점")
    x.add_argument("--nodes"); x.add_argument("--gl", required=True); x.add_argument("--lang", default="kr"); x.add_argument("--date", default="")
    x.add_argument("--show", type=int, default=SHOW_DEFAULT); x.add_argument("--out", required=True)
    x.add_argument("--exclude", help="마케팅 무관으로 뺄 키워드 (쉼표로 구분) · 기본 규칙(주가·채용 등)에 더한다")
    x.add_argument("--keep", help="기본 규칙에 걸려도 마케팅 대상으로 남길 키워드 (쉼표로 구분)")
    x = s.add_parser("serp-trim"); x.add_argument("--plan", required=True); x.add_argument("--serp-dir", required=True); x.add_argument("--out", required=True)
    x = s.add_parser("brief"); x.add_argument("--plan", required=True); x.add_argument("--evidence"); x.add_argument("--out", required=True)
    x = s.add_parser("render"); x.add_argument("--plan", required=True); x.add_argument("--evidence"); x.add_argument("--analysis", required=True)
    x.add_argument("--lang", default="kr", choices=["kr", "us", "jp"]); x.add_argument("--out", required=True)
    x.add_argument("--host", default="auto", choices=["auto", "claude", "chatgpt"])
    x.add_argument("--lm-server", default="ListeningMind", help="ListeningMind 커넥터의 표시 이름 (이 대화의 도구 목록에 보이는 이름) · 페이지 안 경로 분석이 serp 를 부를 때 쓴다")
    a = p.parse_args()
    {"kwparams": cmd_kwparams, "plan": cmd_plan, "serp-trim": cmd_serp_trim, "brief": cmd_brief, "render": cmd_render}[a.cmd](a)


if __name__ == "__main__":
    main()
