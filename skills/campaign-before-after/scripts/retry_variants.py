#!/usr/bin/env python3
"""retry_variants.py · ask unreturned keywords once more with other spellings (SKILL.md STEP 3.5).

keyword_info often returns nothing for one spelling of a product and returns another (`메치니코프 오곡 씨리얼` unreturned,
`메치니코프 오곡` returned with up to 910 a month). An unreturned product, combo or brand keyword is not left as «no data»
after the first call: this script plans **one** retry call with other spellings of the same thing.

Adapted from lm-search-volume-tracker 1.0.1 (scripts/retry_variants.py); messages are English codes here, and the plan is
plan.json (not request.json).

Limits (fixed):
  - one retry call per question; still unreturned after it → stays unreturned (data_gap)
  - at most 3 candidates per keyword (MAX_PER)
  - only roles brand · combo · product · brand_category · keyword (a category word or a competitor is not retried)

Candidates, in order (--add first, then the automatic ones; the original, anything already asked and duplicates are dropped):
  ① automatic — spacing at script boundaries (Hangul ↔ Latin ↔ digits)   `슬릭면도기` stays, `ab크림` → `ab 크림`
  ② automatic — the joined form of a spaced request · `-` and `_` as spaces
  ③ --add — what code cannot know: spacing at word boundaries, the same word's common spelling (씨리얼/시리얼, loanwords,
     letter case), and **the same product's shorter name with the brand** (`메치니코프 오곡` for `메치니코프 오곡 씨리얼`).
     Never another product, a broader or narrower word, or a synonym — that is keyword expansion.

    python3 retry_variants.py plan --plan plan.json --matching out/matching.csv \\
        [--add '{"메치니코프 오곡 씨리얼": ["메치니코프 오곡", "메치니코프 오곡 시리얼"]}'] [-o params_r1.json]

Writes `retry` into plan.json ({"variants": {original: [candidates]}, "batch": [...], "skipped": [...]}) and the cache key
params_r1.json. Nothing to retry → writes nothing and prints `retry: none` (exit 0).
"""
import argparse, csv, json, pathlib, re, sys, unicodedata

MAX_PER = 3
MAX_BATCH = 1000
UNIT_COST = 2
RETRY_ROLES = ("brand", "combo", "product", "brand_category", "keyword")


def kind(ch):
    if "가" <= ch <= "힣" or "ㄱ" <= ch <= "ㆎ":
        return "ko"
    if ch.isascii() and ch.isalpha():
        return "en"
    if ch.isdigit():
        return "num"
    if "぀" <= ch <= "ヿ" or "一" <= ch <= "鿿":
        return "ja"
    return "other"


def auto_variants(kw):
    out = []
    parts, cur = [], ""
    for ch in kw:
        if ch.isspace():
            if cur:
                parts.append(cur)
                cur = ""
            continue
        if cur and kind(ch) != kind(cur[-1]) and "other" not in (kind(ch), kind(cur[-1])):
            parts.append(cur)
            cur = ""
        cur += ch
    if cur:
        parts.append(cur)
    spaced = " ".join(parts)
    if spaced != kw:
        out.append(spaced)
    if re.search(r"\s", kw):
        out.append(re.sub(r"\s+", "", kw))
    if re.search(r"[-_]", kw):
        out.append(re.sub(r"\s+", " ", re.sub(r"[-_]+", " ", kw)).strip())
    return out


def norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", str(s))).strip().lower()


def unreturned_from(matching):
    with open(matching, encoding="utf-8-sig") as f:
        return [(r["requested"], r.get("role", "")) for r in csv.DictReader(f)
                if r.get("match_status") == "unreturned" and r.get("requested")]


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--plan", required=True)
    p.add_argument("--matching", required=True, help="out/matching.csv from the first before_after.py run")
    p.add_argument("--add", default="{}", help='JSON {unreturned keyword: [other spellings of the same thing]}')
    p.add_argument("-o", "--out", default=None, help="cache key file (default: params_r1.json next to plan.json)")
    a = ap.parse_args()

    add = json.loads(a.add) if a.add.lstrip().startswith("{") else json.load(open(a.add, encoding="utf-8"))
    add = {norm(k): v for k, v in add.items()}
    plan = json.loads(pathlib.Path(a.plan).read_text(encoding="utf-8"))
    if (plan.get("retry") or {}).get("batch"):
        print("retry: none · already retried once for this question (one retry call per question)")
        return 0
    unret = unreturned_from(a.matching)
    seen = {norm(k["keyword"]) for k in plan.get("keywords") or []}
    variants, batch, skipped = {}, [], []
    for kw, role in unret:
        if role not in RETRY_ROLES:
            skipped.append({"keyword": kw, "reason": f"role_{role}_not_retried"})
            continue
        cands = []
        for v in [str(x) for x in (add.get(norm(kw)) or [])] + auto_variants(kw):   # the same-thing names first
            v = norm(v)
            if v and v not in seen and v not in cands:
                cands.append(v)
        cands = cands[:MAX_PER]
        if not cands:
            skipped.append({"keyword": kw, "reason": "no_candidate"})
            continue
        if len(batch) + len(cands) > MAX_BATCH:
            skipped.append({"keyword": kw, "reason": "batch_limit"})
            continue
        variants[kw] = cands
        batch += cands
        seen |= set(cands)
    for k in add:
        if k not in {norm(u) for u, _ in unret}:
            print(f"note: --add «{k}» was returned in the first call — ignored (only unreturned keywords are retried)")
    if not batch:
        print(f"retry: none · unreturned {len(unret)}" + (f" · not retried {len(skipped)}" if skipped else ""))
        return 0
    plan["retry"] = {"round": 1, "max_per_keyword": MAX_PER, "variants": variants, "batch": batch, "skipped": skipped,
                     "estimate": {"calls": 1, "lima": UNIT_COST}}
    plan.setdefault("batches", [[k["keyword"] for k in plan.get("keywords") or []]])
    pathlib.Path(a.plan).write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    out = pathlib.Path(a.out) if a.out else pathlib.Path(a.plan).resolve().parent / "params_r1.json"
    out.write_text(json.dumps({"keywords": batch, "gl": plan.get("gl"), "data_type": plan.get("data_type", "ads_info")},
                              ensure_ascii=False, sort_keys=True), encoding="utf-8")
    print(f"retry: 1 call · unreturned {len(unret)} · retried {len(variants)} · candidates {len(batch)} · about {UNIT_COST} Lima")
    for k, vs in variants.items():
        print(f"  {k} → {' | '.join(vs)}")
    for s in skipped:
        print(f"  {s['keyword']} — not retried ({s['reason']})")
    print(f"→ {a.plan} (retry) · {out.name}")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
