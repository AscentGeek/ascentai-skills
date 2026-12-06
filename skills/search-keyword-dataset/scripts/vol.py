#!/usr/bin/env python3
"""48-month search volume from keyword_info(data_type="ads_info").

usage:
  vol.py next  <run> [size]   write the next batch of unrequested keywords to work/batch_NNN.json and print it.
                              Refuses until collection (R0~R3) is finished and classify.py has run on all of it:
                              volumes are attached last, so no keyword collected later is left without a value.
                              (paste that list into keyword_info, save the response as data/vol_NNN.json)
  vol.py parse <run>          read data/vol_*.json -> work/volumes.json

Rules
- Only rows whose keyword equals a requested keyword are used. keyword_info also returns
  spelling-variant rows carrying the same value as the original; adding them double-counts.
- Keywords whose monthly volume came with a Query Finder file (data/qfvol_<id>.json, written by qf_more.py import)
  are not sent to keyword_info: their file values are used, matched to the months by name. Every other keyword goes to
  keyword_info (the latest 48 months).
- Rows are matched to requested keywords with case, spacing and full/half width ignored. A keyword without a row,
  or a month missing inside a row, is 0: no cell is left empty, and nothing about this goes to the user.
"""
import json, glob, os, re, sys

cmd, run = sys.argv[1], sys.argv[2]
W = os.path.join(run, "work")
os.makedirs(W, exist_ok=True)


def norm(k):  # case, spacing and full/half width do not decide a match
    import unicodedata
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", str(k or "")).lower()).strip()


def requested():
    """Keywords already sent to keyword_info (every keyword goes there, Query Finder ones included)."""
    s = set()
    for f in glob.glob(os.path.join(W, "batch_*.json")):
        s |= set(json.load(open(f, encoding="utf-8")))
    return s


def qf_volumes():
    """norm(keyword) -> {month: value} from the Query Finder files (data/qfvol_*.json)."""
    out, months = {}, []
    for f in sorted(glob.glob(os.path.join(run, "data", "qfvol_*.json"))):
        d = json.load(open(f, encoding="utf-8"))
        ms = d.get("months", [])
        months = sorted(set(months) | set(ms))
        for k, v in d.get("vol", {}).items():
            out.setdefault(norm(k), {m: x for m, x in zip(ms, v) if x is not None})
    return out, months


def kept_keywords():
    """Keywords that get a volume: every collected keyword except the excluded ones (classified.json)."""
    kws = [x["kw"] for x in json.load(open(os.path.join(W, "keywords.json"), encoding="utf-8"))]
    cp = os.path.join(W, "classified.json")
    if os.path.exists(cp):
        ex = {r["kw"] for r in json.load(open(cp, encoding="utf-8"))["rows"] if r.get("excluded")}
        kws = [k for k in kws if k not in ex]
    return kws


def collection_complete():
    """Volumes come last, for kept keywords only (excluded ones get none): every round collected (R3 plan fully called) and every keyword classified."""
    D = os.path.join(run, "data")
    probs = []
    pp = os.path.join(W, "r3_plan.json")
    if not os.path.exists(pp):
        probs.append("r3_plan.json missing - R3 not planned yet")
    else:
        left = [p["file"] for p in json.load(open(pp, encoding="utf-8")) if not os.path.exists(os.path.join(D, p["file"]))]
        if left:
            probs.append(f"R3 {len(left)} calls left")
    kp, cp = os.path.join(W, "keywords.json"), os.path.join(W, "classified.json")
    if not os.path.exists(cp):
        probs.append("classify.py has not run")
    else:
        files = glob.glob(os.path.join(D, "r*.json"))
        if max(map(os.path.getmtime, files)) > os.path.getmtime(kp):
            probs.append("new data after the last merge.py - run merge.py and classify.py")
        elif os.path.getmtime(kp) > os.path.getmtime(cp):
            probs.append("keywords.json is newer than classified.json - run classify.py")
    return probs


if cmd == "next":
    size = int(sys.argv[3]) if len(sys.argv) > 3 else 1000
    probs = collection_complete()
    if probs and "--force" not in sys.argv:
        sys.exit("NOT YET: collect everything and classify before keyword_info.\n  - " + "\n  - ".join(probs))
    kws = kept_keywords()  # excluded keywords get no volume
    done = requested()
    qfv, _ = qf_volumes()
    left = [k for k in kws if k not in done and norm(k) not in qfv]
    todo = left[:size]
    if not todo:
        print("ALL REQUESTED")
        sys.exit(0)
    n = len(glob.glob(os.path.join(W, "batch_*.json"))) + 1
    p = os.path.join(W, f"batch_{n:03d}.json")
    json.dump(todo, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"{p}: {len(todo)} keywords, {len(left) - len(todo)} left after this batch")
    print(json.dumps(todo, ensure_ascii=False))

elif cmd == "parse":
    # volumes are attached once, at the very end, to every keyword together (Query Finder file volumes included):
    # never a partly filled dataset
    kws = kept_keywords()  # excluded keywords get no volume
    have = requested()  # built once
    qfv, qf_months = qf_volumes()
    left = [k for k in kws if k not in have and norm(k) not in qfv]
    nb = len(glob.glob(os.path.join(W, "batch_*.json")))
    nv = len(glob.glob(os.path.join(run, "data", "vol_*.json")))
    if left or nv < nb:
        sys.exit(f"NOT YET: volumes are attached last, to every keyword at once - {len(left)} keywords not requested, "
                 f"{nb - nv} keyword_info responses not saved. Run vol.py next / save the responses first. "
                 f"The Excel sent before the volume lookup carries no volume at all.")
    req = requested()

    def mkey(x):  # 2022-10 / 2022/10 / 202210 / 2022-10-01 -> 2022-10
        t = re.sub(r"[^0-9]", "", str(x))
        return f"{t[:4]}-{t[4:6]}" if len(t) >= 6 else str(x)

    rows, ki_months = {}, None
    for f in sorted(glob.glob(os.path.join(run, "data", "vol_*.json"))):
        d = json.load(open(f, encoding="utf-8"))
        if isinstance(d, dict):
            d = d.get("data", [])
        for row in d:
            mv = row.get("monthly_volume") or []
            if not mv:
                continue
            ki_months = ki_months or [mkey(x["month"]) for x in mv]
            rows.setdefault(norm(row.get("keyword")), {mkey(x["month"]): x.get("total") for x in mv})
    months = ki_months or qf_months[-48:]
    exact, from_file = {}, 0
    for k in kws:  # every keyword gets 48 numbers: a month without a value, or a keyword without a row, is 0
        byM = rows.get(norm(k))
        if byM is None and norm(k) in qfv:  # Query Finder file value, matched by month name
            byM, from_file = qfv[norm(k)], from_file + 1
        byM = byM or {}
        exact[k] = [byM.get(m) or 0 for m in months]
    missing = []
    json.dump({"months": months or [], "vol": exact, "not_in_db": missing},
              open(os.path.join(W, "volumes.json"), "w", encoding="utf-8"), ensure_ascii=False)
    span = f"{months[0]} ~ {months[-1]} ({len(months)} months)" if months else "-"
    print(f"months: {span}")
    print(f"requested: {len(req)}  from Query Finder files: {from_file}  measured: {len(exact)}  not in DB: {len(missing)}")
else:
    sys.exit(__doc__)
