"""seg_common.py · 타겟 세그먼트 공통 · MCP 원자료 파서 · 키워드 표기 · 숫자 서식.

공용 모듈 (`_modules/segment/`) · search-ad · ad-banner 등이 borrows: [segment] 로 빌려 쓴다 · 고치면 모두 바뀐다.

MCP 응답 파일은 fetch_dl.py 가 {"data": payload} 로 감싸 저장한다. 호스트가 [{"type":"text","text":...}]
콘텐츠 블록으로 저장한 경우도 벗긴다. 원자료 파일은 바꾸지 않는다.
"""
import json
import re
from pathlib import Path


def unwrap_content_blocks(raw):
    if isinstance(raw, list) and raw:
        blocks = [b for b in raw if isinstance(b, dict) and b.get("type") == "text" and "text" in b]
        if blocks and len(blocks) == len(raw):
            try:
                return json.loads("".join(str(b.get("text") or "") for b in blocks))
            except (json.JSONDecodeError, TypeError):
                return raw
    return raw


def load_json(path):
    return unwrap_content_blocks(json.loads(Path(path).read_text(encoding="utf-8")))


def num(v, default=0):
    if isinstance(v, bool):
        return default
    if isinstance(v, (int, float)):
        return v
    if isinstance(v, str):
        try:
            f = float(v.replace(",", ""))
        except ValueError:
            return default
        return int(f) if f.is_integer() else f
    return default


def norm_kw(s):
    return re.sub(r"\s+", "", str(s or "")).lower()


def cluster_communities(raw):
    """cluster_finder 응답 → (communities {id: [kw]}, nodes [kw] 등장 순). {"data":{...}} 이든 최상위든 받는다."""
    raw = unwrap_content_blocks(raw)
    data = raw.get("data") if isinstance(raw, dict) else {}
    if not isinstance(data, dict) and isinstance(raw, dict) and ("rels" in raw or "communities" in raw):
        data = raw
    data = data if isinstance(data, dict) else {}
    comm = data.get("communities") if isinstance(data.get("communities"), dict) else {}
    comm = {str(k): [str(x) for x in v if isinstance(x, str)] for k, v in comm.items() if isinstance(v, list)}
    rels = data.get("rels") if isinstance(data.get("rels"), list) else []
    seen, nodes = set(), []
    for v in comm.values():
        for s in v:
            if s not in seen:
                seen.add(s)
                nodes.append(s)
    for e in rels:
        if isinstance(e, list):
            for s in e[:2]:
                if isinstance(s, str) and s not in seen:
                    seen.add(s)
                    nodes.append(s)
    return comm, nodes


COMP = {"LOW": "low", "MEDIUM": "medium", "HIGH": "high"}


def keep_m12(r):
    """키워드 레코드의 월별 검색량 mv → 최근 12개월 m12 (오래된 달 → 최근 달 · 구글) · mv 는 뺀다 (data.json 이 무거워진다)."""
    mv = sorted((m, v) for m, v in (r.pop("mv", None) or []) if m)
    if mv:
        r["m12"] = [round(v) for _, v in mv[-12:]]
    return r


def keyword_rows(raw):
    """keyword_info 응답 → {정규화 키워드: {k, vol, cpc, comp, ci, intent}}.

    vol = ads_metrics.gg_volume_avg (구글 · 최근 12개월 월평균 검색량 · 구글 검색광고라 구글만 쓴다 · kr 의 volume_avg 는 네이버 합산)
    cpc = ads_metrics.cpc (USD) · comp = LOW/MEDIUM/HIGH → low/medium/high · intent = {i,n,c,t} 0/1
    chg3 = ads_metrics.gg_volume_trend (구글 · 3개월 전 대비 증감 · -0.42 = -42% · 월별 값으로 확인) · mv = 구글 월별 검색량 (data.json 에는 m12 로 줄여 쓴다)
    """
    raw = unwrap_content_blocks(raw)
    rows = raw.get("data") if isinstance(raw, dict) else raw
    out = {}
    for r in rows or []:
        if not isinstance(r, dict) or not r.get("keyword"):
            continue
        am = r.get("ads_metrics") if isinstance(r.get("ads_metrics"), dict) else {}
        it = r.get("intents") if isinstance(r.get("intents"), dict) else {}
        # 구글 월평균 검색량 · gg_volume_avg (kr 만 있다) → g_volume → volume_avg (kr 외 시장은 구글만이라 같다)
        vol = am.get("gg_volume_avg")
        if vol is None:
            vol = r.get("g_volume")
        if vol is None:
            vol = am.get("volume_avg", r.get("volume_avg"))
        cpc = am.get("cpc", r.get("cpc"))
        mvs = [x for x in (r.get("monthly_volume") or []) if isinstance(x, dict)]
        # 월별 구글 값 · 엔진 분리(gg · nv 키)가 없는 응답(jp · us 실측 2026-12-30)은 total 이 곧 구글 값이다.
        #   gg 만 읽으면 jp · us 의 48개월이 전부 0 이 된다 (AGENTS.md 「월별 검색량 읽는 규칙」 4 · AR-61)
        split = any(x.get("gg") is not None or x.get("nv") is not None for x in mvs)
        trend = am.get("gg_volume_trend") if split else am.get("gg_volume_trend", am.get("volume_trend"))
        rec = {
            "k": r["keyword"],
            "vol": round(num(vol)),
            "cpc": None if cpc is None else float(num(cpc)),
            "comp": COMP.get(str(am.get("competition") or r.get("competition") or "").upper(), ""),
            "ci": am.get("competition_index"),
            "chg3": None if trend is None else round(float(num(trend)), 4),
            "intent": {x: int(num(it.get(x))) for x in ("i", "n", "c", "t")},
            "mv": [(str(x.get("month") or ""), num(x.get("gg") if split else x.get("total"))) for x in mvs],
        }
        key = norm_kw(r["keyword"])
        # 표기 변형이 여러 행으로 오면 검색량이 큰 쪽을 쓴다
        if key not in out or rec["vol"] > out[key]["vol"]:
            out[key] = rec
    return out


def load_keyword_rows(paths):
    out = {}
    for p in paths:
        for k, v in keyword_rows(load_json(p)).items():
            if k not in out or v["vol"] > out[k]["vol"]:
                out[k] = v
    return out


# ─────────────── 서식 ───────────────

def fmt(n):
    return f"{round(n):,}"


def assign_bundles(keywords, groups):
    """키워드를 묶음에 배정한다 (search-ad · ad-banner 공용 · 「나눠도 되나」 판정은 스킬마다 다르다).

    groups = [{name, words}] (LLM 이 정함) · 키워드는 words 중 하나가 들어간 **첫** 묶음으로 간다 (좁은 묶음을 앞에)
    · 어느 단어도 없으면 검색량 합이 가장 큰 묶음으로 → 묶음 순서대로 키워드 목록의 목록."""
    nz = lambda x: re.sub(r"\s+", "", str(x))  # noqa: E731
    words = [[nz(w) for w in (g.get("words") or []) if nz(w)] for g in groups]
    who, rest = {}, []
    for r in keywords:
        i = next((i for i, ws in enumerate(words) if any(w in nz(r["k"]) for w in ws)), None)
        (rest.append(r) if i is None else who.setdefault(i, []).append(r))
    big = max(range(len(groups)), key=lambda i: sum(r["vol"] for r in who.get(i, []))) if groups else 0
    who.setdefault(big, []).extend(rest)
    return [who.get(i, []) for i in range(len(groups))]


SPLIT_VOL = 10     # 인텐트 그룹 나누기 · 묶음마다 이 월 검색량 이상
SPLIT_MIN = 3      # · 다른 브랜드가 아닌 키워드가 이 개수 이상이어야 나눈다 (search-ad · ad-banner 같은 기준)


def split_ok_count(keywords):
    """나눔 판정에 세는 키워드 수 · 월 검색량 SPLIT_VOL 이상 · 다른 브랜드 아님."""
    return sum(1 for r in keywords if r["vol"] >= SPLIT_VOL and not r.get("brand"))


# ── Step 6 뒤 · 모든 스킬이 같게 쓰는 것 (키워드 범위 · 인텐트 그룹 이름 · 핵심 소구점) ──

POINT_MAX = 60   # 핵심 소구점 한 줄 · 공백 포함 글자 수


def group_keywords(seg, gid=None):
    """이 세그먼트(나뉘었으면 그 인텐트 그룹)에서 쓸 수 있는 키워드 레코드 · 고른 세그먼트 키워드만 (더 찾아본 것 포함)."""
    return [r for r in seg.get("keywords") or [] if gid is None or r.get("g") == gid]


def group_name(seg, gid=None):
    """인텐트 그룹 이름 · 세그먼트의 short (Step 4) · 나뉘었으면 묶음 이름만 (세그먼트 이름은 페이지 위에 따로 보인다)."""
    g = next((g for g in seg.get("groups") or [] if g.get("gid") == gid), None) if gid else None
    if g:
        return str(g["name"]).strip()
    return str(seg.get("short") or "").strip() or str(seg.get("name") or "").strip()


def check_point(text):
    """핵심 소구점 검사 · 비지 않은 한 줄 · POINT_MAX 자 이내 → 오류 문장 또는 None."""
    t = str(text or "").strip()
    if not t:
        return "point (핵심 소구점) 가 비었다"
    if "\n" in t or len(t) > POINT_MAX:
        return f"point (핵심 소구점) 는 한 줄 · {POINT_MAX}자 이내 (지금 {len(t)}자)"
    return None

