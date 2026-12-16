"""키워드 풀 읽기.

받는 모양 두 가지:
  - 예전 TSV: 제품라인 · 묶음 · 키워드 (regular-check 실행에서 쓰던 것)
  - 새 TSV:   keyword · group · category · brand · market · aliases('|' 로 구분)
state 안 pool 도 새 모양 그대로다.

묶음 이름은 config 의 group_map 으로 다섯 가지(우리 · 경쟁 · 카테고리 · 지켜봄 · 고민)로 맞춘다.
"""
import csv

GROUP_ORDER = ["우리", "경쟁", "카테고리", "지켜봄", "고민"]


def norm_group(raw, group_map):
    raw = (raw or "").strip()
    for prefix, g in group_map.items():
        if raw.startswith(prefix):
            return g
    return raw or "지켜봄"


def load_tsv(path, group_map, category="", market="kr"):
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    pool = []
    for r in rows:
        if "keyword" in r:
            kw, grp = r.get("keyword"), r.get("group")
            brand, cat = r.get("brand", ""), r.get("category") or category
            mk = r.get("market") or market
            aliases = [a.strip() for a in (r.get("aliases") or "").split("|") if a.strip()]
        else:
            kw, grp, brand = r.get("키워드"), r.get("묶음"), r.get("제품라인", "")
            cat, mk, aliases = category, market, []
        if not kw or not kw.strip():
            continue
        pool.append({"keyword": kw.strip(), "group": norm_group(grp, group_map), "group_raw": (grp or "").strip(),
                     "category": cat, "brand": brand.strip(), "market": mk, "aliases": aliases})
    return pool


def group_rank(g):
    return GROUP_ORDER.index(g) if g in GROUP_ORDER else len(GROUP_ORDER)
