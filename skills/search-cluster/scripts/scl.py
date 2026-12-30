#!/usr/bin/env python3
"""scl.py · Search Cluster (현재 시점 하나 · 클러스터 맵 중심 · 페이지 안에서 클러스터 분석)

서브커맨드
  enrich-plan  cluster_finder 응답에서 keyword_info 로 조회할 키워드를 고른다 (허브 · 클러스터별 최소 수 · 연결 수 순)
  plan         그래프 + 검색량을 합쳐 클러스터(허브 · 크기 · 검색량 · 연결), 맵 데이터, SERP 근거 대상(E1…)을 만든다
  serp-trim    SERP 원본 응답을 근거 데이터로 줄인다
  brief        요약·마케팅 할 일을 쓰기 위한 입력(brief.md)을 만든다
  render       요약·할 일 JSON 을 검증하고 리포트 HTML 을 만든다 (--host claude | chatgpt)

숫자(클러스터 크기·검색량·연결 수)는 코드가 계산하고, LLM 은 요약과 마케팅 할 일만 쓴다.
맵 배치는 페이지가 연다: 2단계 배치(클러스터 안 ForceAtlas2 → 면적 고르게 펴기 → 클러스터 덩어리를 촘촘히 붙여 배치).
python3 표준 라이브러리만 쓴다.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

SKILL_VERSION = "1.0.0"
HERE = Path(__file__).resolve().parent
KW_BATCH = 1000          # keyword_info 한 번에 담을 수 있는 최대 키워드 수 · 그래프의 키워드를 모두 1,000개씩 나눠 부른다
CLUSTER_MIN = 6          # 클러스터마다 최소 조회 수 (허브 포함)
EVIDENCE_CLUSTERS = 5    # SERP 근거로 볼 상위 클러스터 허브 수 (+ 시드 = 최대 6)
BRIEF_CLUSTERS = 25
INTENT_KEYS = ("i", "n", "c", "t")
PALETTE = ["#F8CF68", "#6F91EF", "#00AD98", "#F895E8", "#C1A5FC", "#5E9995", "#FB989A", "#B5C21D", "#8BD5FF", "#DB884D",
           "#3379E0", "#BBD5A6", "#C9547E", "#65719C", "#F96E6E", "#85DDA8", "#CAA932", "#53B1E7", "#94B2FF", "#BE9081",
           "#65BA72", "#3FA6C6", "#FFB5B5", "#CFDB4D", "#89E1DC", "#9D9D9D"]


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


def write_json(path, obj, indent=1):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=indent), encoding="utf-8")


def num(v):
    if isinstance(v, bool):
        return 0
    if isinstance(v, (int, float)):
        return v
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0


def fmt(n):
    return f"{int(n):,}" if isinstance(n, (int, float)) else "–"


def letter(i):
    s = ""
    i = int(i)
    while True:
        s = chr(65 + i % 26) + s
        i = i // 26 - 1
        if i < 0:
            return s


def load_graph(path):
    """cluster_finder 응답(봉투 또는 download 파일) → (communities[list of lists], rels[(a,b)])"""
    d = load_json(path)
    if isinstance(d, dict) and d.get("result") not in (None, "OK", "SUCCESS"):
        sys.exit(f"❌ cluster_finder 실패 응답 · {d.get('result')} {d.get('reason', '')}")
    data = d.get("data") if isinstance(d, dict) and isinstance(d.get("data"), dict) else d
    comm = data.get("communities") if isinstance(data, dict) else None
    rels = data.get("rels") if isinstance(data, dict) else None
    if not isinstance(comm, dict) or not comm:
        sys.exit("❌ cluster_finder 응답에 클러스터(communities)가 없습니다 · data_type=all 로 받았는지 확인하세요.")
    def cid_key(c):
        return (0, int(c)) if str(c).isdigit() else (1, str(c))
    seen, groups = set(), []
    for cid in sorted(comm, key=cid_key):
        g = []
        for k in comm[cid] or []:
            if isinstance(k, str) and k.strip() and k not in seen:
                seen.add(k)
                g.append(k)
        if g:
            groups.append(g)
    edges, es = [], set()
    for e in rels or []:
        if isinstance(e, (list, tuple)) and len(e) >= 2 and e[0] in seen and e[1] in seen and e[0] != e[1]:
            key = tuple(sorted((e[0], e[1])))
            if key not in es:
                es.add(key)
                edges.append(key)
    return groups, edges


def load_info(path):
    """keyword_info 응답 → {keyword: {"vol": int, "it": "i|n|c|t|''"}}"""
    if not path or not Path(path).exists():
        return {}
    d = load_json(path)
    rows = d.get("data") if isinstance(d, dict) else d
    out = {}
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        r = r.get("_source") if isinstance(r.get("_source"), dict) else r
        k = r.get("keyword")
        if not k:
            continue
        am = r.get("ads_metrics") if isinstance(r.get("ads_metrics"), dict) else {}
        it = r.get("intents") if isinstance(r.get("intents"), dict) else {}
        best = max(INTENT_KEYS, key=lambda x: num(it.get(x))) if any(num(it.get(x)) for x in INTENT_KEYS) else ""
        its = "".join(x for x in INTENT_KEYS if num(it.get(x)))
        # 달을 거르지 않는다 — total 있는 달만 남기면 네이버 미수집 달(kr nv_code 1)이 빠져 12칸이 앞 달로 밀린다.
        #   값은 total → 없으면 gg + nv(구글 값만) → 둘 다 없으면 0 (AGENTS.md 「월별 검색량 읽는 규칙」 · AR-61)
        mv = [m for m in (r.get("monthly_volume") or []) if isinstance(m, dict) and m.get("month")]
        mv = sorted(mv, key=lambda m: str(m.get("month")))[-12:]
        cpc = am.get("cpc")
        comp = am.get("competition_index")
        # 키워드 상세 표: [연간 총 검색량, 3개월 전 대비 증감률, CPC(USD), 광고 경쟁도(0-100), 인텐트 글자들, 최근 12개월 검색량]
        ads = [int(round(num(am.get("volume_total")))), round(num(am.get("volume_trend")), 4),
               (round(num(cpc), 2) if cpc not in (None, "") else None), (int(num(comp)) if comp not in (None, "") else None),
               its, [int(num(m.get("total")) if m.get("total") is not None else num(m.get("gg")) + num(m.get("nv"))) for m in mv]]
        out[k] = {"vol": int(round(num(am.get("volume_avg", r.get("volume_avg"))))), "it": best, "ads": ads}
    return out


def norm(k):
    return re.sub(r"\s+", "", str(k)).lower()


def resolve_seed(seed, keys):
    if seed in keys:
        return seed
    alt = [k for k in keys if norm(k) == norm(seed)]
    if alt:
        print(f"⚠ 그래프의 시드 표기는 「{alt[0]}」입니다 · 이 표기로 분석합니다 (입력 「{seed}」)")
        return alt[0]
    return seed


# ───────── enrich-plan ─────────

def cmd_enrich_plan(a):
    groups, edges = load_graph(a.cluster)
    deg = Counter()
    for x, y in edges:
        deg[x] += 1
        deg[y] += 1
    allk = [k for g in groups for k in g]
    seed = resolve_seed(a.seed, set(allk)) if a.seed else None
    order = {k: i for i, k in enumerate(allk)}
    ranked_groups = [sorted(g, key=lambda k: (-deg[k], order[k])) for g in groups]
    pick, seen = [], set()

    def take(k):
        if k not in seen and (not a.top or len(pick) < a.top):
            seen.add(k)
            pick.append(k)
    if seed in order:
        take(seed)
    for depth in range(CLUSTER_MIN):       # 허브(0번째) 먼저, 그다음 클러스터마다 연결 많은 순으로 CLUSTER_MIN 개까지
        for g in ranked_groups:
            if depth < len(g):
                take(g[depth])
    for k in sorted(allk, key=lambda k: (-deg[k], order[k])):
        take(k)
    # 1,000개씩 나눈다. 첫 묶음은 시드 · 허브 · 클러스터 상위가 먼저 들어가 이전 버전(1회 호출)과 같은 목록이라 캐시가 맞는다
    base = Path(a.out)
    stem = base.stem
    outs = []
    for b, i in enumerate(range(0, len(pick), KW_BATCH)):
        p = base.with_name(f"{stem}_{b + 1}{base.suffix}")
        write_json(p, {"keywords": pick[i:i + KW_BATCH], "gl": a.gl, "data_type": "all"}, indent=None)
        outs.append(p)
    print(f"✓ keyword_info 파라미터 · 키워드 {len(pick):,}개 (그래프 {len(allk):,}개 중 · 클러스터 {len(groups)}개 허브 모두 포함)")
    print(f"  keyword_info 는 {len(outs)}회 호출입니다(1,000개씩 · 한 번에 하나씩 차례로).")
    for b, p in enumerate(outs):
        print(f"  {b + 1}\t{p}\t→ 응답 파일 {p.with_name(p.name.replace(stem, 'lm_keyword_info', 1))}")


# ───────── plan ─────────

def cmd_plan(a):
    groups, edges = load_graph(a.cluster)
    info = {}
    for f in [x for x in re.split(r"[,\n]", a.info or "") if x.strip()] + list(a.info_more or []):
        info.update(load_info(f.strip()))
    allk = [k for g in groups for k in g]
    seed = resolve_seed(a.seed, set(allk))
    deg = Counter()
    for x, y in edges:
        deg[x] += 1
        deg[y] += 1
    vol = {k: info[k]["vol"] for k in allk if k in info}

    # 클러스터 · 키워드 수 큰 순으로 A, B, C…
    groups = sorted(groups, key=lambda g: (-len(g), -sum(vol.get(k, 0) for k in g)))
    K, CL = [], []
    clusters = []
    for ci, g in enumerate(groups):
        mem = sorted(g, key=lambda k: (-deg[k], -vol.get(k, 0)))
        hub = mem[0]
        top = sorted([k for k in g if k in vol], key=lambda k: -vol[k])[:12]
        cnt = Counter(info[k]["it"] for k in g if k in info and info[k]["it"])
        clusters.append({"id": letter(ci), "hub": hub, "n": len(g), "vol": int(sum(vol.get(k, 0) for k in g)),
                         "known": sum(1 for k in g if k in vol), "top": top, "intent": dict(cnt), "color": PALETTE[ci % len(PALETTE)]})
        for k in mem:
            K.append(k)
            CL.append(ci)
    idx = {k: i for i, k in enumerate(K)}
    E = [[idx[x], idx[y]] for x, y in edges]
    link = defaultdict(Counter)
    for x, y in E:
        cx, cy = CL[x], CL[y]
        if cx != cy:
            link[cx][cy] += 1
            link[cy][cx] += 1
    for ci, c in enumerate(clusters):
        c["links"] = [[clusters[o]["id"], n] for o, n in link[ci].most_common(8)]
        c["intra"] = sum(1 for x, y in E if CL[x] == ci and CL[y] == ci)

    seed_ci = CL[idx[seed]] if seed in idx else None
    ev_keys = [seed] if seed in idx else []
    for c in sorted(clusters, key=lambda c: -c["vol"]):
        if len(ev_keys) >= 1 + EVIDENCE_CLUSTERS:
            break
        # 클러스터 대표: 허브(가장 많이 이어진 키워드)가 검색되는 키워드면 허브, 아니면 그 클러스터에서 검색량이 가장 큰 키워드
        rep = c["hub"] if vol.get(c["hub"], 0) > 0 else (c["top"][0] if c["top"] and vol.get(c["top"][0], 0) > 0 else None)
        if rep and rep not in ev_keys:
            ev_keys.append(rep)
    plan = {
        "seed": seed, "seedInput": a.seed, "gl": a.gl, "lang": a.lang, "date": a.date,
        "seedVolume": vol.get(seed, 0), "seedCluster": clusters[seed_ci]["id"] if seed_ci is not None else None,
        "keywordCount": len(K), "clusterCount": len(clusters), "edgeCount": len(E), "enriched": len(vol),
        "K": K, "CL": CL, "E": E, "vol": [vol.get(k) for k in K], "it": [(info.get(k) or {}).get("it", "") for k in K],
        "ads": [(info.get(k) or {}).get("ads") for k in K],
        "clusters": clusters,
        "evidence": [{"code": f"E{i+1}", "keyword": k, "volume": vol.get(k, 0),
                      "cluster": clusters[CL[idx[k]]]["id"]} for i, k in enumerate(ev_keys)],
    }
    write_json(a.out, plan, indent=None)
    print(f"✓ 「{seed}」 · 키워드 {len(K):,}개 · 클러스터 {len(clusters)}개 · 연결 {len(E):,}개 · 검색량 조회 {len(vol):,}개 → {a.out}")
    if seed not in idx:
        print(f"⚠ 시드 「{seed}」가 그래프에 없습니다 · 시드 SERP 없이 허브 SERP 만 근거로 씁니다.")
    print("SERP를 불러올 키워드 (파일 이름 serp_<코드>.json):")
    for e in plan["evidence"]:
        print(f"  {e['code']}\t{e['keyword']}\t(클러스터 {e['cluster']})")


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


def cmd_check_sent(a):
    """keyword_info 묶음을 부른 뒤 · 계획한 키워드가 응답에 모두 있는지 확인하고, 빠진 키워드만 다시 부를 파라미터를 만든다.
    키워드 배열을 LLM이 손으로 옮기다 글자가 바뀌거나 빠지는 일을 잡는다."""
    planned = load_json(a.params)["keywords"]
    got = set()
    for f in [x for x in re.split(r"[,\n]", a.resp) if x.strip()]:
        d = load_json(f.strip()); rows = d.get("data") if isinstance(d, dict) else d
        for r in rows or []:
            if isinstance(r, dict):
                r = r.get("_source") if isinstance(r.get("_source"), dict) else r
                for k in (r.get("keyword"), r.get("search_query")):
                    if k: got.add(norm(k))
    miss = [k for k in planned if norm(k) not in got]
    if not miss:
        print(f"✓ 계획한 키워드 {len(planned):,}개가 모두 응답에 있습니다 · 다시 부를 것 없음")
        return
    out = Path(a.out)
    write_json(out, {"keywords": miss, "gl": load_json(a.params).get("gl"), "data_type": "all"}, indent=None)
    print(f"⚠ 응답에 없는 키워드 {len(miss):,}개 → {out}")
    print("  키워드 배열이 바뀌어 전달됐을 수 있습니다. 이 파일 내용을 그대로 keyword_info로 한 번 더 부르고, 응답 파일을 plan --info 에 함께 넘기세요.")
    print("  예: " + ", ".join(miss[:5]))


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

INTENT_NAME = {"i": "정보", "n": "탐색(이동)", "c": "비교·검토", "t": "구매"}


def cmd_brief(a):
    plan = load_json(a.plan)
    ev = load_json(a.evidence) if a.evidence and Path(a.evidence).exists() else []
    cl = plan["clusters"]
    L = [f"# Search Cluster 입력 · 시드 「{plan['seed']}」 (시장 {plan['gl']}, 현재 시점)",
         f"키워드 {plan['keywordCount']:,}개 · 클러스터 {plan['clusterCount']}개 · 연결 {plan['edgeCount']:,}개 · 시드 월 검색량 {fmt(plan['seedVolume'])}"
         + (f" · 시드는 클러스터 {plan['seedCluster']}" if plan.get("seedCluster") else ""),
         (f"검색량은 키워드 {plan['enriched']:,}개를 조회했다(나머지 {plan['keywordCount'] - plan['enriched']:,}개는 검색량 미상). 클러스터 검색량은 조회한 키워드의 합이다." if plan['enriched'] < plan['keywordCount'] else f"검색량은 키워드 {plan['enriched']:,}개 모두 조회했다. 클러스터 검색량은 그 합이다."), "",
         f"## 클러스터 (키워드 수 큰 순 · 상위 {min(BRIEF_CLUSTERS, len(cl))}개)",
         "형식: 클러스터 · 허브 키워드 · 키워드 수 · 검색량 합 · 의도 비중 · 검색량 상위 키워드 · 많이 이어진 클러스터(연결 수)"]
    for c in cl[:BRIEF_CLUSTERS]:
        tot = sum(c["intent"].values()) or 1
        mix = ", ".join(f"{INTENT_NAME.get(k, k)} {round(v * 100 / tot)}%" for k, v in sorted(c["intent"].items(), key=lambda t: -t[1]))
        tops = "; ".join(f"{k}({fmt(plan['vol'][plan['K'].index(k)])})" for k in c["top"][:8])
        links = ", ".join(f"{o}({n})" for o, n in c["links"][:5])
        L.append(f"- {c['id']} · 허브 「{c['hub']}」 · {c['n']}개 · {fmt(c['vol'])} · {mix or '의도 미상'} · {tops} · 연결: {links or '없음'}")
    if len(cl) > BRIEF_CLUSTERS:
        rest = cl[BRIEF_CLUSTERS:]
        L.append(f"- 그 밖의 작은 클러스터 {len(rest)}개: " + ", ".join(f"{c['id']} 「{c['hub']}」({c['n']})" for c in rest[:40]))
    L.append("")
    L.append("## SERP 근거 (E) · 시드와 검색량 큰 클러스터의 대표 키워드(허브, 허브 검색량이 0이면 검색량 1위)")
    for x in ev:
        if not x.get("ok"):
            L.append(f"{x['code']} 「{x['keyword']}」 (클러스터 {x['cluster']}) · SERP 없음 ({x.get('reason')})")
            continue
        L.append(f"{x['code']} 「{x['keyword']}」 (클러스터 {x['cluster']}, 월 검색량 {fmt(x.get('volume'))}, 수집 {str(x.get('at') or '')[:10]})")
        L.append(f"  {x['code']}-AI AI 개요: " + (aio_text(x["aio"]).replace("\n", " ")[:1200] if x.get("aio") else "없음"))
        for o in x.get("top") or []:
            L.append(f"  {x['code']}-{o['position']} [{o['site']}] {o['title']} — {o['snippet']}")
    Path(a.out).write_text("\n".join(L), encoding="utf-8")
    print(f"✓ 분석 입력 → {a.out}")


# ───────── render ─────────

TAG_RX = re.compile(r"<[^>]*>")


def clean(t, n=500):
    return TAG_RX.sub("", str(t or "")).strip()[:n]


def detect_host(v):
    if v in ("claude", "chatgpt"):
        return v
    if Path("/mnt/user-data").exists():
        return "claude"
    if Path("/mnt/data").exists():
        return "chatgpt"
    sys.exit("❌ 실행 중인 LLM 도구를 알 수 없습니다. render에 --host claude 또는 --host chatgpt 를 넘기세요.")


EVRE = re.compile(r"(?<![A-Za-z0-9])E(\d+)(?:-(AI|\d+)(?:\s*[~∼–-]\s*(?:E\d+-)?(\d+))?)?(?![A-Za-z0-9])")


def humanize_ev(text, ev, T):
    """근거 번호(E1-AI · E1-1 · E6-1~3 · E2)를 「키워드」 AI 개요 · 「키워드」 검색결과 1위(사이트)로 바꾼다"""
    by = {str(x.get("code", "")).lstrip("E"): x for x in ev}
    def site(x, n):
        for t in x.get("top") or []:
            if str(t.get("position")) == str(n) and t.get("site"):
                return T["evSite"].format(s=str(t["site"]).split(",")[0].strip())
        return ""
    def rep(m):
        x = by.get(m.group(1))
        if not x:
            return m.group(0)
        k, p, q = x.get("keyword", ""), m.group(2), m.group(3)
        if p is None:
            return T["evSerp"].format(k=k)
        if p == "AI":
            return T["evAio"].format(k=k)
        if q:
            return T["evRange"].format(k=k, a=p, b=q)
        return T["evRank"].format(k=k, n=p) + site(x, p)
    return EVRE.sub(rep, text or "")


def cmd_render(a):
    plan = load_json(a.plan)
    ev = load_json(a.evidence) if a.evidence and Path(a.evidence).exists() else []
    raw = load_json(a.analysis)
    host = detect_host(a.host)
    LB = json.loads((HERE / "labels.json").read_text(encoding="utf-8"))
    lang = a.lang if a.lang in LB else "kr"
    T = dict(LB[lang]["common"])
    T.update(LB[lang]["gpt" if host == "chatgpt" else "claude"])
    if host == "chatgpt":  # 깊은 답 · SERP 조회 도구는 Claude.ai 전용 문구라 ChatGPT용 페이지에는 넣지 않는다
        T = {k: v for k, v in T.items() if not k.startswith(("deep", "tool", "serpUsed"))}
    e = html.escape
    kwset = set(plan["K"])
    cids = {c["id"] for c in plan["clusters"]}
    acts, warn = [], []
    for x in (raw.get("actions") or [])[:6]:
        kws = [k for k in (x.get("keywords") or []) if k in kwset]
        dropped = [k for k in (x.get("keywords") or []) if k not in kwset]
        if dropped:
            warn.append(f"그래프에 없는 키워드를 뺐습니다 · {', '.join(dropped)}")
        if x.get("title"):
            acts.append({"title": humanize_ev(clean(x["title"], 120), ev, T), "why": humanize_ev(clean(x.get("why"), 400), ev, T),
                         "how": humanize_ev(clean(x.get("how"), 400), ev, T), "keywords": kws[:6]})
    if not acts:
        sys.exit("❌ 마케팅 액션이 하나도 없습니다. 분석 JSON의 actions를 다시 쓰세요.")
    summary = humanize_ev(clean(raw.get("summary"), 700), ev, T)

    pre = {x["keyword"]: {"k": x["keyword"], "at": x.get("at") or "", "aio": aio_text(x.get("aio"))[:2400],
                          "top": [{k: t.get(k) for k in ("position", "site", "title", "url", "snippet")} for t in (x.get("top") or [])]}
           for x in ev if x.get("ok")}
    data = {"v": SKILL_VERSION, "seed": plan["seed"], "gl": plan["gl"], "lm": a.lm_server, "host": host, "lang": lang,
            "K": plan["K"], "CL": plan["CL"], "E": [i for p in plan["E"] for i in p], "vol": plan["vol"], "it": plan["it"], "ads": plan.get("ads") or [],
            "clusters": [{k: c[k] for k in ("id", "hub", "n", "vol", "known", "top", "links", "color", "intent")} for c in plan["clusters"]],
            "seedCluster": plan.get("seedCluster"), "enriched": plan["enriched"],
            "summary": summary, "acts": [x["title"] for x in acts], "pre": pre, "t": T}
    dj = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    css = (HERE / "page.css").read_text(encoding="utf-8")
    js = (HERE / "page.js").read_text(encoding="utf-8")
    hl = {"kr": "ko", "jp": "ja"}.get(lang, "en")
    H = [f'<!doctype html><html lang="{hl}"><head><meta charset="utf-8">',
         '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">',
         f'<title>{e(T["title"])} · {e(plan["seed"])}</title><style>{css}</style></head><body><div class="wrap">',
         # 표지 카드 · 다른 배포 스킬(search-context·pathfinder 등)과 같은 모양으로 맞춘다.
         # KPI 는 아래 칩으로 따로 두므로 메타 줄에는 수집 날짜만 넣는다 — 넣으면 같은 숫자가 두 번 나온다.
         f'<div class="dash-card"><div class="dash-cover">'
         f'<div class="dash-eyebrow">{e(T["title"])} · {e(T["market"])} {e(plan["gl"])}</div>'
         f'<div class="dash-title">{e(T["hTitle"])}</div>'
         f'<div class="dash-seed">「{e(plan["seed"])}」</div>'
         f'<div class="dash-meta">{e(T["hDate"])}: {e(plan.get("date") or "")}</div>'
         f'</div><div class="dash-purpose"><b>{e(T["hPurpose"])}</b><p>{e(T["hIntro"])}</p></div></div>',
         '<div class="banner" id="banner" hidden></div>',
         '<div class="kpis">'
         f'<div class="kpi"><small>{e(T["vol"])}</small><b class="mono">{fmt(plan["seedVolume"])}</b></div>'
         f'<div class="kpi"><small>{e(T["kws"])}</small><b class="mono">{fmt(plan["keywordCount"])}</b></div>'
         f'<div class="kpi"><small>{e(T["cls"])}</small><b class="mono">{plan["clusterCount"]}</b></div>'
         f'<div class="kpi"><small>{e(T["edges"])}</small><b class="mono">{fmt(plan["edgeCount"])}</b></div></div>',
         ]
    def head(sid, title, extra=""):
        return (f'<div class="sh"><h2>{e(title)}</h2>{extra}<button type="button" class="ctog" data-sec="{sid}" aria-expanded="true">'
                f'<span class="o">{e(T["collapse"])}</span><span class="c">{e(T["expand"])}</span></button></div><div class="sb">')
    secs = [("map", T["map"]), ("sum", T["summary"]), ("chat", T["chat"]), ("kw", T["secKw"])] + ([] if host == "chatgpt" else [("saved", T["saved"])])
    H.append(f'<nav class="secbar" aria-label="{e(T["secBar"])}"><span class="muted">{e(T["secBar"])}</span>'
             + "".join(f'<button type="button" class="sct" data-sec="{sid}" aria-pressed="true">{e(t)}</button>' for sid, t in secs)
             + f'<button type="button" class="sct all" data-all="1">{e(T["collapseAll"])}</button></nav>')
    H.append(f'<section class="box col" id="mapsec" data-sec="map">{head("map", T["map"])}<p class="muted" style="font-size:12.5px;margin:0 0 8px">{e(T["mapHint"])}</p>'
             f'<div class="find"><input type="search" id="fq" placeholder="{e(T["find"])}" aria-label="{e(T["find"])}" autocomplete="off">'
             f'<button type="button" class="btn" id="ftog">{e(T["listOpen"])}</button></div><div class="flist" id="flist" hidden></div>'
             '<div class="mapwrap"><div class="panel"><div class="phead">'
             f'<span class="tg"><label class="bs">{e(T["optBasis"])} <select id="o-basis"><option value="n" selected>{e(T["basisN"])}</option><option value="v">{e(T["basisV"])}</option></select></label><label class="only"><input type="checkbox" id="o-only"> {e(T["optOnly"])}</label><label><input type="checkbox" id="o-edge" checked> {e(T["optEdges"])}</label><label><input type="checkbox" id="o-hull" checked> {e(T["optHull"])}</label><label><input type="checkbox" id="o-fade"> {e(T["optFade"])}</label><label><input type="checkbox" id="o-lab" checked> {e(T["optLabel"])}</label><label><input type="checkbox" id="o-fit" checked> {e(T["optFit"])}</label></span>'
             f'<span class="zoom"><button type="button" data-z="in" aria-label="+">＋</button><button type="button" data-z="out" aria-label="−">−</button><button type="button" data-z="fit">{e(T["fit"])}</button></span></div>'
             f'<div class="stage" id="stage"><canvas id="cv" aria-label="{e(T["map"])}"></canvas><div class="loading" id="loading">{e(T["layingOut"])}</div></div></div>'
             f'<div class="legend" id="legend" aria-label="{e(T["legend"])}"></div></div></div></section>')
    H.append(f'<section class="box col" data-sec="sum">{head("sum", T["summary"])}<p style="margin:0">{e(summary)}</p>'
             f'<h2 style="margin-top:14px">{e(T["actions"])}</h2><div class="acts">')
    for i, x in enumerate(acts):
        chips = "".join(f'<span class="chip" data-kw="{e(k)}">{e(k)}</span>' for k in x["keywords"])
        H.append(f'<div class="act"><b class="t"><span class="no">M{i+1}</span>{e(x["title"])}</b>'
                 f'<span><span class="lab">{e(T["why"])}</span> {e(x["why"])}</span><span><span class="lab">{e(T["how"])}</span> {e(x["how"])}</span><span>{chips}</span></div>')
    H.append('</div></div></section>')
    # 중첩 f-string 에 escape 를 섞으면 python 3.11 이하에서 SyntaxError 가 난다
    # (3.12 의 PEP 701 부터 허용). 서비스 스킬은 3.9 에서도 컴파일되므로 풀어 쓴다.
    chat_aux = (f'<span class="muted hint">{e(T["chatHint"])}</span>'
                f'<button type="button" class="lnk" data-clear="1">{e(T["chatClear"])}</button>')
    H.append(f'<section class="box col chat" id="chat" data-sec="chat">{head("chat", T["chat"], chat_aux)}'
             f'<div class="selbar" id="selbar"></div><div class="thread" id="thread"></div><div class="sug" id="sug"></div>'
             f'<div class="cin"><textarea id="q" rows="2" placeholder="{e(T["chatPh"])}" aria-label="{e(T["chat"])}"></textarea><div class="cbtn"><button type="button" class="btn pri" id="send">{e(T["send"])}</button>' + ('' if host == "chatgpt" else f'<button type="button" class="btn" id="deep" title="{e(T["deepBtn"])}">{e(T["deepBtn"])}</button>') + '</div></div></div></section>')
    H.append(f'<section class="box col" id="kwsec" data-sec="kw">{head("kw", T["secKw"])}<p class="muted" style="font-size:12.5px;margin:0 0 8px">{e(T["kwHint"])}</p>'
             f'<div class="kwbar"><select id="kwc" aria-label="{e(T["colCl"])}"></select><label class="kwf"><input type="checkbox" id="kwfollow" checked> {e(T["kwFollow"])}</label>'
             f'<label class="kws">{e(T["kwSort"])} <select id="kwsort"><option value="v" selected>{e(T["colAvg"])}</option><option value="t">{e(T["colTotal"])}</option><option value="g">{e(T["colTrend"])}</option><option value="p">{e(T["colCpc"])}</option><option value="m">{e(T["colComp"])}</option></select></label>'
             f'<span class="kwi" role="group" aria-label="{e(T["colIntent"])}"><span class="muted">{e(T["colIntent"])}</span>'
             + "".join(f'<button type="button" class="ib {x} it-f" data-it="{x}" aria-pressed="false" title="{e(T["intent"].get(x, x))}">{x.upper()} <span class="itn">{e(T["intent"].get(x, x))}</span></button>' for x in "icnt")
             + '</span>'
             f'<input type="search" id="kwq" placeholder="{e(T["kwFind"])}" aria-label="{e(T["kwFind"])}" autocomplete="off"><span class="muted" id="kwn"></span></div>'
             '<div class="kwwrap"><table class="kwt" id="kwt"><thead><tr>'
             f'<th data-s="k">{e(T["colKw"])}</th><th data-s="c">{e(T["colCl"])}</th><th class="n" data-s="v">{e(T["colAvg"])}</th><th class="n" data-s="t">{e(T["colTotal"])}</th>'
             f'<th class="n" data-s="g" title="{e(T["colTrendTip"])}">{e(T["colTrend"])}</th><th class="sp">{e(T["colSpark"])}</th><th class="n" data-s="p">{e(T["colCpc"])}</th>'
             f'<th class="n" data-s="m">{e(T["colComp"])}</th><th data-s="i">{e(T["colIntent"])}</th></tr></thead><tbody></tbody></table></div>'
             f'<nav class="kwpg" id="kwpg" aria-label="{e(T["pgNav"])}"></nav></div></section>')
    H.append(f'<section class="box col" data-sec="saved"{" hidden" if host == "chatgpt" else ""}>{head("saved", T["saved"])}<div class="svl" id="savedlist"><p class="muted">…</p></div></div></section>')
    H.append('<div class="tip" id="tip" hidden></div>')
    H.append(f'<p class="muted" style="font-size:12px">{e(T["foot"])} · lm-search-cluster v{SKILL_VERSION}</p></div>')
    H.append(f'<script type="application/json" id="sc-data">{dj}</script><script>{js}</script></body></html>')
    Path(a.out).write_text("".join(H), encoding="utf-8")
    print(f"✓ 리포트 → {a.out} · 대상 도구 {host} · {len(''.join(H)) // 1024:,}KB")
    for w in warn:
        print("⚠ " + w)
    for c in re.findall(r"\b([A-Z]{1,2})\s*(?:클러스터|cluster|クラスタ)", summary + " ".join(x["why"] + x["how"] for x in acts)):
        if c not in cids:
            print(f"⚠ 없는 클러스터 {c}를 언급했습니다 · 요약·할 일을 고치세요")


def cmd_cost(a):
    """장부(_cost.jsonl)를 읽어 이 리포트의 비용을 낸다.

    **왜 스크립트가 세나** · 지시만으로는 LLM 이 합계를 틀리게 적는 일이 실제로
    있었다 — 검수 1회차에서 「도구 비용 합계 145,650」 이 사용자에게 나갔는데
    실제는 8.6 Lima 였다(약 17,000배). 사람이 더하지 않게 한다.

    장부는 mcp_cache.py store 가 호출마다 한 줄씩 적는다. 캐시 적중은 store 를
    부르지 않으므로 장부에도 없다 — 다시 산 것이 아니니 맞다.
    """
    led = Path(a.dir) / "_cost.jsonl"
    rows = []
    if led.is_file():
        for ln in led.read_text(encoding="utf-8").splitlines():
            ln = ln.strip()
            if not ln:
                continue
            try:
                rows.append(json.loads(ln))
            except json.JSONDecodeError:
                continue
    if not rows:
        # 장부가 없으면 **숫자를 지어내지 않는다.** 없다고 말하는 편이 낫다.
        print("비용을 확정하지 못했습니다 · 호출 기록(_cost.jsonl)이 없습니다.")
        print("  → 사용자에게 금액을 말하지 마세요. 실행 기록을 참고하라고 안내하세요.")
        return
    by = {}
    for r in rows:
        t = r.get("tool", "?")
        c = float(r.get("cost") or 0)
        n, s_ = by.get(t, (0, 0.0))
        by[t] = (n + 1, s_ + c)
    total = sum(v[1] for v in by.values())
    est = any(str(r.get("source", "")).startswith("unit") for r in rows)
    # 응답값이 단가와 어긋나 버린 건은 **따로 알린다** — 요율이 바뀌었을 수도 있고
    # 환경이 이상한 것일 수도 있어, 조용히 넘기면 다음 사람이 또 헤맨다.
    odd = sorted({str(r["source"]) for r in rows
                  if str(r.get("source", "")).startswith("unit (")})
    for t, (n, c) in sorted(by.items()):
        print(f"  {t:16} {n}회 · {c:5.1f} Lima")
    print(f"  {'합계':16} {len(rows)}회 · {total:5.1f} Lima  (≈ ${total/10:.2f})")
    if est:
        # 봉투에 cost_detail 이 없거나 값이 이상해 단가로 센 건이 섞였다는 뜻이다.
        print("  · 일부는 **호출당 단가로 센 값**입니다 (응답에 비용이 없거나 값이 어긋남)")
    for o in odd:
        print(f"  ⚠ {o}")
    print()
    print(f"사용자에게는 이렇게 전하세요 — 「이 리포트에 약 {total:.1f} Lima 가 들었습니다」")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("enrich-plan"); x.add_argument("--cluster", required=True); x.add_argument("--gl", required=True)
    x.add_argument("--seed", default=""); x.add_argument("--top", type=int, default=0, help="조회할 키워드 수 상한(0 = 그래프 전체)"); x.add_argument("--out", required=True)
    x = s.add_parser("check-sent"); x.add_argument("--params", required=True); x.add_argument("--resp", required=True, help="응답 파일(여러 개면 쉼표)"); x.add_argument("--out", required=True)
    x = s.add_parser("plan"); x.add_argument("--cluster", required=True); x.add_argument("--info", default="", help="keyword_info 응답 파일(여러 개면 쉼표로)")
    x.add_argument("info_more", nargs="*", help="keyword_info 응답 파일 더(--info 뒤에 이어서)")
    x.add_argument("--seed", required=True); x.add_argument("--gl", required=True); x.add_argument("--lang", default="kr")
    x.add_argument("--date", default=""); x.add_argument("--out", required=True)
    x = s.add_parser("serp-trim"); x.add_argument("--plan", required=True); x.add_argument("--serp-dir", required=True); x.add_argument("--out", required=True)
    x = s.add_parser("brief"); x.add_argument("--plan", required=True); x.add_argument("--evidence", default=""); x.add_argument("--out", required=True)
    x = s.add_parser("render"); x.add_argument("--plan", required=True); x.add_argument("--evidence", default="")
    x.add_argument("--analysis", required=True); x.add_argument("--lang", default="kr")
    x.add_argument("--host", default="auto", choices=["auto", "claude", "chatgpt"], help="이 HTML을 만드는 LLM 도구 (페이지 안 분석·질문 방식이 달라짐)")
    x.add_argument("--lm-server", default="ListeningMind", help="ListeningMind 커넥터의 표시 이름")
    x.add_argument("--out", required=True)
    x = s.add_parser("cost", help="이 리포트가 얼마였는지 장부에서 센다")
    x.add_argument("--dir", required=True, help="산출물 폴더(WORKDIR) · _cost.jsonl 이 있는 곳")
    a = p.parse_args()
    {"cost": cmd_cost, "enrich-plan": cmd_enrich_plan, "check-sent": cmd_check_sent, "plan": cmd_plan, "serp-trim": cmd_serp_trim, "brief": cmd_brief, "render": cmd_render}[a.cmd](a)


if __name__ == "__main__":
    main()
