"""키워드 풀 읽기.

받는 모양 세 가지:
  - 예전 TSV: 제품라인 · 묶음 · 키워드 (regular-check 실행에서 쓰던 것)
  - 새 TSV:   keyword · group · category · brand · market · aliases('|' 로 구분) · origin
  - 묶음 JSON: {"우리": [...], "경쟁": [...], "카테고리": [...]} (사람이 적은 초안)
state 안 pool 도 새 모양 그대로다.

묶음 이름은 config 의 group_map 으로 다섯 가지(우리 · 경쟁 · 카테고리 · 지켜봄 · 고민)로 맞춘다.

origin (이 키워드가 어떻게 풀에 들어왔나) — 페이지의 "키워드 풀" 칸에 그대로 보인다
  연관 검색어에서   시드 키워드의 연관 검색어(intent_finder 등)에서 골라 넣음
  직접 넣음         사람이 적어 넣음 (기본값)
  이슈에서 추가됨   주간 판정으로 남긴 새 이름을 풀에 더함 (build 가 notes.pool_add 로 넣는다)
"""
import csv

GROUP_ORDER = ["우리", "경쟁", "카테고리", "지켜봄", "고민"]
ORIGIN_RELATED = "연관 검색어에서"
ORIGIN_MANUAL = "직접 넣음"
ORIGIN_ISSUE = "이슈에서 추가됨"
ORIGINS = [ORIGIN_RELATED, ORIGIN_MANUAL, ORIGIN_ISSUE]


def norm_group(raw, group_map):
    raw = (raw or "").strip()
    for prefix, g in group_map.items():
        if raw.startswith(prefix):
            return g
    return raw or "지켜봄"


def entry(keyword, group, category="", brand="", market="kr", aliases=None, origin=ORIGIN_MANUAL, group_raw=None):
    return {"keyword": keyword.strip(), "group": group, "group_raw": group_raw if group_raw is not None else group,
            "category": category, "brand": brand.strip(), "market": market, "aliases": list(aliases or []),
            "origin": origin or ORIGIN_MANUAL}


def load_tsv(path, group_map, category="", market="kr", origin=ORIGIN_MANUAL):
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    pool = []
    for r in rows:
        if "keyword" in r:
            kw, grp = r.get("keyword"), r.get("group")
            brand, cat = r.get("brand", ""), r.get("category") or category
            mk = r.get("market") or market
            aliases = [a.strip() for a in (r.get("aliases") or "").split("|") if a.strip()]
            org = (r.get("origin") or "").strip() or origin
        else:
            kw, grp, brand = r.get("키워드"), r.get("묶음"), r.get("제품라인", "")
            cat, mk, aliases, org = category, market, [], origin
        if not kw or not kw.strip():
            continue
        pool.append(entry(kw, norm_group(grp, group_map), cat, brand or "", mk, aliases, org, (grp or "").strip()))
    return pool


def load_groups(groups, group_map, brand="", category="", market="kr", origin=ORIGIN_MANUAL):
    """{"우리": [...], "경쟁": [...]} → 풀. 같은 말이 두 번 나오면 앞의 것만."""
    pool, seen = [], set()
    for g, kws in groups.items():
        for kw in kws:
            k = kw.strip().lower()
            if not k or k in seen:
                continue
            seen.add(k)
            pool.append(entry(kw, norm_group(g, group_map), category, brand, market, [], origin, g))
    return pool


def group_rank(g):
    return GROUP_ORDER.index(g) if g in GROUP_ORDER else len(GROUP_ORDER)
