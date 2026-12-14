#!/usr/bin/env python3
"""path_summary.py · path_finder 원본 → 이전 경로 / 이후 경로 / 함께 찾아보는 제품

숫자는 사람 수가 아니라 path_finder 가 준 대표 검색 경로의 개수다.

사용:
  python3 path_summary.py --raw "{WORKDIR}/lm_path.json" --seed "<대표 검색어>" \
      --brands "로보락,드리미,삼성,lg" --out "{WORKDIR}/lm_path_summary.json"
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from mcp_cache import unwrap_content_blocks  # type: ignore
except Exception:  # pragma: no cover
    def unwrap_content_blocks(x):
        return x

SKIP = ("영어로", "뜻")  # 구매와 무관한 경로


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--seed", required=True)
    ap.add_argument("--brands", default="", help="함께 찾아보는 제품으로 셀 브랜드·제품 이름(쉼표)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    raw = unwrap_content_blocks(json.loads(Path(a.raw).read_text(encoding="utf-8")))
    if isinstance(raw, dict):
        raw = raw.get("data", raw)
    paths = [p for p in raw if isinstance(p, list) and not any(s in " ".join(p) for s in SKIP)]
    seed = a.seed

    prev1, prev_chain, nxt1, nxt2 = (collections.Counter() for _ in range(4))
    n_in = n_out = 0
    for p in paths:
        if seed not in p:
            continue
        i = p.index(seed)
        if i > 0:
            n_in += 1
            prev1[p[i - 1]] += 1
            prev_chain[" → ".join(p[max(0, i - 3):i])] += 1
        if i < len(p) - 1:
            n_out += 1
            nxt1[p[i + 1]] += 1
            if i < len(p) - 2:
                nxt2[(p[i + 1], p[i + 2])] += 1

    after = []
    for k, c in nxt1.most_common(6):
        sub = [(b, n) for (f, b), n in nxt2.most_common() if f == k][:4]
        after.append({"k": k, "n": c, "next": [{"k": b, "n": n} for b, n in sub]})

    prods = collections.Counter()
    for br in [b.strip() for b in a.brands.split(",") if b.strip()]:
        prods[br] = sum(1 for p in paths if any(br.lower() in s.lower() for s in p if s != seed))

    out = {"seed": seed, "paths": len(paths), "in": n_in, "out": n_out,
           "prev": [{"k": k, "n": n} for k, n in prev1.most_common(6)],
           "prev_chain": [{"k": k, "n": n} for k, n in prev_chain.most_common(6)],
           "after": after,
           "products": [{"k": k, "n": n} for k, n in prods.most_common() if n]}
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"'{seed}' 경로 {len(paths)}개 · 들어오는 {n_in} · 나가는 {n_out}")
    print("이전 경로:", ", ".join(f"{x['k']} {x['n']}" for x in out["prev"]) or "없음")
    print("이전 경로(이어진 것):", " | ".join(f"{x['k']} ({x['n']})" for x in out["prev_chain"][:3]) or "없음")
    for x in after:
        print(f"이후 경로: {x['k']} {x['n']} → " + ", ".join(f"{y['k']} {y['n']}" for y in x["next"]))
    print("함께 찾아보는 제품:", ", ".join(f"{x['k']} {x['n']}" for x in out["products"]) or "없음")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
