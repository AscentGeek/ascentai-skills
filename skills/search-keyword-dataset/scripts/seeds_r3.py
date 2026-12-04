#!/usr/bin/env python3
"""Plan R3 (one intent_finder call per entry) from the confirmed taxonomy - fixed rule, no picking.

usage: seeds_r3.py <run> [solo=15] [batch=8]
reads  <run>/curate/taxonomy.json, <run>/work/classified.json (for sizes)
writes <run>/work/r3_plan.json  [{"file": "r3_01_<label>.json", "seeds": [...]}, ...]

- Seeds are model (product line) spellings, never the maker alone (a maker pulls other categories).
- Every brand is also collected as "<brand> <category keyword>" (キュレル 化粧水, curel 化粧水, トヨタ suv), with or
  without models: the category keyword (the run's seed) keeps other categories out. Brand entries are listed under
  "brands" (and in "models", the list of names the entry covers).
- 1-2 character codes and bare numbers (x1, rx, 2008) are prefixed with the maker's first two aliases (bmw x1, ビーエム x1);
  longer codes (glc, cx-5, lbx) are distinctive and go alone.
- The `solo` models with the most keywords in R1~R2 get one call each (they can reach the 10,000 cap);
  the rest are grouped `batch` models per call.
- Models with "seed": false are labels only and are skipped.
- "seed_terms" overrides the aliases when the bare name also means another category
  (クラウン is also a sedan -> ["クラウン suv", "クラウン クロスオーバー", ...]).
- If a response comes back with 10,000 rows it reached the per-call limit. Keep it, then split that entry's models
  in halves (r3_NNa, r3_NNb, ...) and call again, down to one model per call. A single model that still
  returns 10,000 is kept as is - qf_more.py suggests a Query Finder download for it.
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from seedlib import model_seeds, brand_seeds
from collections import Counter

run = sys.argv[1]
SOLO = int(sys.argv[2]) if len(sys.argv) > 2 else 15
B = int(sys.argv[3]) if len(sys.argv) > 3 else 8
T = json.load(open(os.path.join(run, "curate", "taxonomy.json"), encoding="utf-8"))
cp = os.path.join(run, "work", "classified.json")
size = Counter(r["model"] for r in json.load(open(cp, encoding="utf-8"))["rows"] if r["model"]) if os.path.exists(cp) else Counter()

bsize = Counter(r["maker"] for r in json.load(open(cp, encoding="utf-8"))["rows"] if r["maker"]) if os.path.exists(cp) else Counter()
brand_names = set()
models = []
for m in T["makers"]:
    if not m.get("confirmed", True):
        continue
    for md in m.get("models", []):
        if md.get("seed") is False:
            continue
        models.append((md["name"], model_seeds(m, md), size.get(md["name"], 0)))
    seeds = brand_seeds(m, T)
    models.append((m["name"], seeds, bsize.get(m["name"], 0)))
    brand_names.add(m["name"])

models.sort(key=lambda x: -x[2])
plan, n = [], 0
for name, seeds, _ in models[:SOLO]:
    n += 1
    plan.append({"file": f"r3_{n:02d}_{re.sub(r'[^0-9A-Za-zぁ-んァ-ヶー一-龥가-힣]', '', name)}.json", "models": [name],
                 "brands": [name] if name in brand_names else [], "seeds": seeds[:100]})
rest = models[SOLO:]
for i in range(0, len(rest), B):
    n += 1
    chunk = rest[i:i + B]
    seeds = [s for _, ss, _ in chunk for s in ss][:100]
    plan.append({"file": f"r3_{n:02d}_batch.json", "models": [c[0] for c in chunk],
                 "brands": [c[0] for c in chunk if c[0] in brand_names], "seeds": seeds})
json.dump(plan, open(os.path.join(run, "work", "r3_plan.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"models {len(models) - len(brand_names)} + brands {len(brand_names)} | intent_finder calls {len(plan)} "
      f"(solo {min(SOLO, len(models))}, batches of {B})")
