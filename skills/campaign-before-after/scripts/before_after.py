#!/usr/bin/env python3
"""before_after.py · before/after table, base-month candidates, spike months and the one-month check (SKILL.md STEP 3–4).

Reads one keyword_info response (envelope JSON, a bare array from download_url, or merged.json from merge_responses.py)
and plan.json from plan_queries.py. Writes into --outdir:

  before_after.csv   one row per keyword · pre 3 months vs post 3 months, same months last year, excess vs category
  monthly.csv        long table · every month with its window mark (pre · post · pre_ly · post_ly) and campaign mark
  candidates.csv     (no base month) months that could date the event · combo first appearance and spike months
  spikes.csv         spike months: value ÷ median of the previous 12 months ≥ 1.8 and value ≥ 3,000
  month_check.csv    one month vs the previous 3-month average and vs the same month last year (no causes)
  matching.csv       request ↔ response · unreturned · extra returns · same-series duplicates
  summary.json       header (ref month · query date · lag · base · post-window status) and the decision line
  table.xlsx         the same tables as sheets (with --xlsx)

    python3 before_after.py part_kw.json --plan plan.json --queried-at 2026-12-28 --outdir out --xlsx
    python3 before_after.py part_kw.json --plan plan.json --base 2026-05 --outdir out      # user confirmed a month

Rules (the skill's own; contract v1.6 for the rest):
  pre = B-3…B-1 · post = B…B+2, never past the ref month (post_months tells how many are in)
  lift = post average ÷ pre average − 1 · pre sum < 3,000 → low_base · pre sum 0 and post > 0 → new_entry
  post_yoy = post sum ÷ same months last year − 1 (same gate) · a missing month (no `total`) in a window → na
  excess = keyword − category (percentage points) for lift and for post_yoy
  seasonal flags: category_peak_in_pre · category_shift (|category lift| > 30%) · own_last_year_shift
  spike: value ÷ median(previous 12 months) ≥ 1.8 and value ≥ 3,000 [assumption]
Every value written is an English code; the reply translates it.
"""
import argparse, csv, json, pathlib, statistics, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from series_dedup import canon, collapse_identical, dedup_map  # noqa: E402

GATE = 3000          # pre (or last-year) 3-month sum below this → low_base  [assumption, contract T4]
SEASON_SHIFT = 0.30  # |category lift| above this → category_shift              [assumption]
SPIKE_K, SPIKE_FLOOR = 1.8, 3000  # spike month rule                               [assumption]
ENTRY_LEVEL = 1000   # a combo keyword "enters" at the first month ≥ this (else its first non-zero month) [assumption]

BA_COLS = ["keyword", "role", "requested_as", "match_status", "gl", "ref_month", "queried_at", "base_month", "base_basis",
           "pre_from", "pre_to", "post_from", "post_to",
           "pre_sum", "pre_months", "pre_missing", "post_sum", "post_months", "post_missing", "pre_avg", "post_avg",
           "lift", "lift_status", "post_yoy", "yoy_status", "excess_vs_category_pp", "excess_yoy_vs_category_pp",
           "prev_year_lift", "seasonal_flag", "judge_basis", "post_status", "first_seen", "entry_month",
           "lift_gg", "lift_status_gg", "post_yoy_gg", "lift_nv", "lift_status_nv", "post_yoy_nv",
           "dup_of", "missing_reason", "label", "table_schema"]
SCHEMA = "cba-table/v1"


def shift(m, n):
    y, mo = int(m[:4]), int(m[5:7])
    t = y * 12 + mo - 1 + n
    return f"{t // 12}-{t % 12 + 1:02d}"


def load_rows(path):
    obj = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    if isinstance(obj, list):
        return obj, {}
    if isinstance(obj, dict) and isinstance(obj.get("data"), list):
        return obj["data"], obj
    sys.exit(f"{path}: not a keyword_info response (no data array)")


def series_of(row, key="total"):
    out = {}
    for r in row.get("monthly_volume") or []:
        m = r.get("month")
        if not m:
            continue
        m = m[:7]
        out[m] = r.get(key) if key in r else None
    return out


def ref_month_of(rows):
    """Contract v1.6: the earliest of the rows' last months that have a value."""
    lasts = []
    for d in rows:
        ms = [m for m, v in series_of(d).items() if v is not None]
        if ms:
            lasts.append(max(ms))
    return min(lasts) if lasts else None


def win(s, start, size, ref):
    vals, miss = [], 0
    for i in range(size):
        m = shift(start, i)
        if m > ref:
            break
        v = s.get(m)
        if v is None:
            miss += 1
        else:
            vals.append(v)
    return vals, miss


def before_after(s, B, ref, gate=GATE):
    pre, pm = win(s, shift(B, -3), 3, ref)
    post, qm = win(s, B, 3, ref)
    yo, ym = win(s, shift(B, -12), len(post) + qm, ref)
    o = dict(pre_sum=sum(pre), pre_months=len(pre), pre_missing=pm, post_sum=sum(post), post_months=len(post),
             post_missing=qm, pre_avg=round(sum(pre) / len(pre), 1) if pre else "",
             post_avg=round(sum(post) / len(post), 1) if post else "")
    if pm or qm or not post or not pre:
        o.update(lift="", lift_status="na")
    elif sum(pre) == 0 and sum(post) > 0:
        o.update(lift="", lift_status="new_entry")
    elif sum(pre) < gate:
        o.update(lift="", lift_status="low_base")
    else:
        o.update(lift=round((sum(post) / len(post)) / (sum(pre) / len(pre)) - 1, 4), lift_status="ok")
    if ym or qm or not post:
        o.update(post_yoy="", yoy_status="na")
    elif sum(yo) < gate:
        o.update(post_yoy="", yoy_status="low_base")
    else:
        o.update(post_yoy=round(sum(post) / sum(yo) - 1, 4), yoy_status="ok")
    return o


def first_seen(s, ref):
    seen_zero = False
    for m in sorted(x for x in s if x <= ref):
        v = s[m]
        if not v:
            seen_zero = True
            continue
        return m if seen_zero else ""
    return ""


def entry_month(s, ref):
    fs = first_seen(s, ref)
    if not fs:
        return ""
    for m in sorted(x for x in s if fs <= x <= ref):
        if (s[m] or 0) >= ENTRY_LEVEL:
            return m
    return fs


def spikes(s, ref, k=SPIKE_K, floor=SPIKE_FLOOR):
    hits = []
    for m in sorted(x for x in s if x <= ref):
        v = s[m]
        if v is None or v < floor:
            continue
        prev = [s[p] for p in (shift(m, -i) for i in range(1, 13)) if s.get(p) is not None]
        if len(prev) < 12:
            continue
        med = statistics.median(prev)
        if med > 0 and v / med >= k:
            nxt = s.get(shift(m, 1)) if shift(m, 1) <= ref else None
            hits.append(dict(spike_month=m, value=v, median_prev12=med, ratio=round(v / med, 2),
                             next_value="" if nxt is None else nxt,
                             next_ratio="" if nxt is None else round(nxt / med, 2)))
    hits.sort(key=lambda h: (h["ratio"], h["spike_month"]), reverse=True)
    return hits


def month_check(s, M):
    v = s.get(M)
    pre = [s.get(shift(M, -i)) for i in (1, 2, 3)]
    ly = s.get(shift(M, -12))
    o = dict(month=M, value="" if v is None else v)
    o["vs_prev3"] = round(v / (sum(pre) / 3) - 1, 4) if v is not None and None not in pre and sum(pre) else ""
    o["prev3_avg"] = round(sum(pre) / 3, 1) if None not in pre else ""
    o["vs_last_year"] = round(v / ly - 1, 4) if v is not None and ly else ""
    o["last_year_value"] = "" if ly is None else ly
    return o


def months_range(lo, hi):
    out, m = [], lo
    while m <= hi:
        out.append(m)
        m = shift(m, 1)
    return out


def write_csv(path, cols, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("response", help="keyword_info response (envelope, bare array or merged.json)")
    ap.add_argument("--plan", required=True)
    ap.add_argument("--base", help="override the base month (e.g. the month the user confirmed)")
    ap.add_argument("--base-basis", default=None, help="input · user_confirmed · combo_entry · spike · recent_rise (default: input if --base)")
    ap.add_argument("--month", help="one-month check month (default: plan month)")
    ap.add_argument("--queried-at", default="")
    ap.add_argument("--outdir", default="out")
    ap.add_argument("--xlsx", action="store_true")
    a = ap.parse_args()

    plan = json.loads(pathlib.Path(a.plan).read_text(encoding="utf-8"))
    rows, env = load_rows(a.response)
    rows = [r for r in rows if isinstance(r, dict) and isinstance(r.get("keyword"), str)]
    rows, n_merged, _ = collapse_identical(rows)
    gl = plan.get("gl") or (env.get("request_detail") or {}).get("gl") or ""
    out = pathlib.Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    ref = ref_month_of(rows)
    if not ref:
        summary = {"decision": "empty_data", "note": "no keyword returned a monthly value — no table is made"}
        (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
        print("decision: empty_data · nothing returned with monthly values — stop and say so (do not fill in numbers)")
        return 4

    # ── matching (request ↔ response, by canonical form) ──────────────────────────
    req = plan.get("keywords") or []
    by_canon = {}
    for r in rows:
        by_canon.setdefault(canon(r["keyword"]), []).append(r["keyword"])
    role_of, requested_as, match = {}, {}, []
    for it in req:
        hits = by_canon.get(canon(it["keyword"]), [])
        if hits:
            for h in hits:
                role_of.setdefault(h, it["role"])
                requested_as.setdefault(h, []).append(it["keyword"])
            match.append(dict(requested=it["keyword"], role=it["role"], response_keyword=" | ".join(hits),
                              match_status="returned" if hits[0] == it["keyword"] else "spelling_match"))
        else:
            match.append(dict(requested=it["keyword"], role=it["role"], response_keyword="", match_status="unreturned"))
    for r in rows:
        if r["keyword"] not in role_of:
            role_of[r["keyword"]] = "extra_return"
            match.append(dict(requested="", role="extra_return", response_keyword=r["keyword"], match_status="extra_return"))
    dmap = dedup_map(rows)
    for m in match:
        k = (m["response_keyword"] or "").split(" | ")[0]
        if k and dmap.get(k, {}).get("rep") not in (None, k):
            m["dup_of"] = dmap[k]["rep"]

    # ── base month ─────────────────────────────────────────────────────────────────
    S = {r["keyword"]: series_of(r) for r in rows}
    SG = {r["keyword"]: series_of(r, "gg") for r in rows}
    SN = {r["keyword"]: series_of(r, "nv") for r in rows}
    order = sorted(rows, key=lambda r: ([it["role"] for it in req].index(role_of[r["keyword"]])
                                        if role_of[r["keyword"]] in [it["role"] for it in req] else 99))
    mode = plan.get("mode")
    base = a.base or plan.get("base_month")
    basis = a.base_basis or ("input" if a.base else ("input" if plan.get("base_month") else ""))
    cand_rows = []
    if mode == "no_base" or not base:
        for r in rows:
            kw, role = r["keyword"], role_of[r["keyword"]]
            if role not in ("combo", "product", "brand", "keyword", "brand_category"):
                continue
            dating = role in ("combo", "keyword") or (role == "product" and plan.get("launch"))
            em = entry_month(S[kw], ref) if dating else ""
            if em and em < shift(ref, -23):
                em = ""   # first appeared over two years ago — it dates something else, not this event
            if em:
                post3, _ = win(S[kw], em, 3, ref)
                cand_rows.append(dict(keyword=kw, role=role, candidate_month=em, basis="combo_entry",
                                      first_seen=first_seen(S[kw], ref), value=S[kw].get(em), strength=sum(post3)))
            for h in spikes(S[kw], ref):
                if h["spike_month"] >= shift(ref, -23):
                    cand_rows.append(dict(keyword=kw, role=role, candidate_month=h["spike_month"], basis="spike",
                                          first_seen="", value=h["value"], strength=h["ratio"]))
        write_csv(out / "candidates.csv", ["keyword", "role", "candidate_month", "basis", "first_seen", "value", "strength"], cand_rows)
        entries = [c for c in cand_rows if c["basis"] == "combo_entry"]
        if not base and entries:
            best = max(entries, key=lambda c: (c["strength"], c["candidate_month"]))
            base, basis = best["candidate_month"], "combo_entry"
    if mode == "spike" and not base:
        # Spike check: centre the before/after table on the month asked about, else the strongest spike of the last
        # 12 months, else the recent month that rose most against its previous 3 months. The table is always made.
        subj = [r["keyword"] for r in order if role_of[r["keyword"]] in ("brand", "keyword", "combo", "product")] or \
               [r["keyword"] for r in order]
        if plan.get("month") and plan["month"] <= ref:
            base, basis = plan["month"], "input"
        else:
            hits = [(h["ratio"], h["spike_month"]) for kw in subj for h in spikes(S[kw], ref) if h["spike_month"] >= shift(ref, -11)]
            if hits:
                base, basis = max(hits)[1], "spike"
            else:
                rises = []
                for kw in subj[:1]:
                    for m in months_range(shift(ref, -11), ref):
                        mc = month_check(S[kw], m)
                        if mc["vs_prev3"] != "":
                            rises.append((mc["vs_prev3"], m))
                if rises:
                    base, basis = max(rises)[1], "recent_rise"
    if mode == "no_base" and not base:
        decision = "ask_user"
    elif mode == "spike":
        decision = "spike_check"
    else:
        decision = "proceed"

    # ── before / after ─────────────────────────────────────────────────────────────
    ba_rows = []
    cat_kw = next((r["keyword"] for r in order if role_of[r["keyword"]] == "category"), None)
    if base:
        cat = before_after(S[cat_kw], base, ref) if cat_kw else None
        cat_peak = ""
        if cat_kw:
            w12 = {m: S[cat_kw].get(m) for m in months_range(shift(base, -9), min(shift(base, 2), ref))}
            vals = {m: v for m, v in w12.items() if v is not None}
            if vals:
                cat_peak = max(vals, key=lambda m: (vals[m], m))
        for r in order:
            kw = r["keyword"]
            role = role_of[kw]
            o = before_after(S[kw], base, ref)
            py = before_after(S[kw], shift(base, -12), ref)
            o["prev_year_lift"] = py["lift"] if py["lift_status"] == "ok" else ""
            flags = []
            if cat and kw != cat_kw:
                if cat_peak and shift(base, -3) <= cat_peak <= shift(base, -1):
                    flags.append("category_peak_in_pre")
                if cat["lift_status"] == "ok" and abs(cat["lift"]) > SEASON_SHIFT:
                    flags.append("category_shift")
            if o["prev_year_lift"] != "" and abs(o["prev_year_lift"]) > SEASON_SHIFT:
                flags.append("own_last_year_shift")
            o["seasonal_flag"] = ";".join(flags)
            o["judge_basis"] = "post_yoy" if flags and o["yoy_status"] == "ok" else ("lift" if o["lift_status"] == "ok" else
                                                                                     ("post_yoy" if o["yoy_status"] == "ok" else "absolute"))
            ok = cat and kw != cat_kw
            o["excess_vs_category_pp"] = round((o["lift"] - cat["lift"]) * 100, 1) if ok and o["lift_status"] == "ok" and cat["lift_status"] == "ok" else ""
            o["excess_yoy_vs_category_pp"] = round((o["post_yoy"] - cat["post_yoy"]) * 100, 1) if ok and o["yoy_status"] == "ok" and cat["yoy_status"] == "ok" else ""
            if gl == "kr":
                for suf, ser in (("gg", SG[kw]), ("nv", SN[kw])):
                    e = before_after(ser, base, ref)
                    o[f"lift_{suf}"], o[f"lift_status_{suf}"], o[f"post_yoy_{suf}"] = e["lift"], e["lift_status"], e["post_yoy"]
            miss = [m for m in months_range(shift(base, -12), min(shift(base, 2), ref)) if S[kw].get(m) is None and m in S[kw]]
            o["missing_reason"] = ";".join(f"{m}:no_total" for m in miss)
            o["post_status"] = "complete" if o["post_months"] == 3 else f"provisional_{o['post_months']}of3"
            o.update(keyword=kw, role=role, requested_as=" | ".join(requested_as.get(kw, [])),
                     match_status="extra_return" if role == "extra_return" else ("returned" if kw in requested_as.get(kw, []) else "spelling_match"), gl=gl, ref_month=ref,
                     queried_at=a.queried_at, base_month=base, base_basis=basis,
                     pre_from=shift(base, -3), pre_to=shift(base, -1), post_from=base, post_to=min(shift(base, 2), ref),
                     first_seen=first_seen(S[kw], ref), entry_month=entry_month(S[kw], ref) if role in ("combo", "product", "keyword") else "",
                     dup_of=dmap.get(kw, {}).get("rep") if dmap.get(kw, {}).get("rep") != kw else "",
                     label="actual_data", table_schema=SCHEMA)
            ba_rows.append(o)
        for m in match:
            if m["match_status"] == "unreturned":
                ba_rows.append(dict(keyword=m["requested"], role=m["role"], requested_as=m["requested"], match_status="unreturned",
                                    gl=gl, ref_month=ref, queried_at=a.queried_at, base_month=base, base_basis=basis,
                                    lift_status="na", yoy_status="na", missing_reason="unreturned", label="data_gap",
                                    table_schema=SCHEMA))
    write_csv(out / "before_after.csv", BA_COLS, ba_rows)

    # ── monthly (long) ─────────────────────────────────────────────────────────────
    end = plan.get("campaign_end")
    lo = shift(ref, -35)
    mon_rows = []
    for r in order:
        kw = r["keyword"]
        for m in months_range(lo, ref):
            if m not in S[kw]:
                continue
            wmark = ""
            if base:
                if shift(base, -3) <= m <= shift(base, -1):
                    wmark = "pre"
                elif base <= m <= shift(base, 2):
                    wmark = "post"
                elif shift(base, -15) <= m <= shift(base, -13):
                    wmark = "pre_ly"
                elif shift(base, -12) <= m <= shift(base, -10):
                    wmark = "post_ly"
            camp = "in_campaign" if base and end and base <= m <= end else ""
            v = S[kw].get(m)
            mon_rows.append(dict(keyword=kw, role=role_of[kw], month=m, total="" if v is None else v,
                                 gg="" if SG[kw].get(m) is None else SG[kw][m], nv="" if SN[kw].get(m) is None else SN[kw][m],
                                 missing_reason="no_total" if v is None else "", window=wmark, campaign=camp,
                                 base_month=base or "", ref_month=ref, label="actual_data" if v is not None else "data_gap"))
    write_csv(out / "monthly.csv", ["keyword", "role", "month", "total", "gg", "nv", "missing_reason", "window", "campaign",
                                    "base_month", "ref_month", "label"], mon_rows)

    # ── spikes · month check ───────────────────────────────────────────────────────
    sp_rows = []
    for r in order:
        kw = r["keyword"]
        for h in spikes(S[kw], ref)[:5]:
            nr = h["next_ratio"]
            pattern = "" if nr == "" else ("one_month_spike" if nr < SPIKE_K else "sustained")
            sp_rows.append(dict(keyword=kw, role=role_of[kw], ref_month=ref, **h, pattern=pattern,
                                recent_12m="yes" if h["spike_month"] >= shift(ref, -11) else "no", label="actual_data"))
    write_csv(out / "spikes.csv", ["keyword", "role", "ref_month", "spike_month", "value", "median_prev12", "ratio", "next_value",
                                   "next_ratio", "pattern", "recent_12m", "label"], sp_rows)
    M = a.month or plan.get("month") or (base if mode == "spike" else None)
    mc_rows = []
    if M:
        for r in order:
            kw = r["keyword"]
            o = dict(keyword=kw, role=role_of[kw], ref_month=ref, **month_check(S[kw], M), label="actual_data")
            if gl == "kr":
                for suf, ser in (("gg", SG[kw]), ("nv", SN[kw])):
                    e = month_check(ser, M)
                    o[f"value_{suf}"], o[f"vs_prev3_{suf}"], o[f"vs_last_year_{suf}"] = e["value"], e["vs_prev3"], e["vs_last_year"]
            if M > ref:
                o["label"] = "data_gap"
            mc_rows.append(o)
    write_csv(out / "month_check.csv", ["keyword", "role", "ref_month", "month", "value", "vs_prev3", "prev3_avg", "vs_last_year",
                                        "last_year_value", "value_gg", "vs_prev3_gg", "vs_last_year_gg", "value_nv", "vs_prev3_nv",
                                        "vs_last_year_nv", "label"], mc_rows)
    write_csv(out / "matching.csv", ["requested", "role", "response_keyword", "match_status", "dup_of"], match)

    # ── summary ────────────────────────────────────────────────────────────────────
    q = a.queried_at
    lag = ""
    if q:
        lag = (int(q[:4]) * 12 + int(q[5:7])) - (int(ref[:4]) * 12 + int(ref[5:7]))
    post_status = ""
    if base:
        n = len([m for m in months_range(base, shift(base, 2)) if m <= ref])
        post_status = "complete" if n == 3 else (f"provisional_{n}of3" if n else "not_started")
    cnt = {}
    for m in match:
        cnt[m["match_status"]] = cnt.get(m["match_status"], 0) + 1
    cost = env.get("cost_detail") if env else None
    summary = {
        "schema": SCHEMA, "ref_month": ref, "queried_at": q, "lag_months": lag, "gl": gl, "mode": mode,
        "base_month": base or "", "base_basis": basis, "base_straddle": plan.get("base_straddle", False),
        "campaign_end": end or "", "post_status": post_status, "decision": decision,
        "category_reference": cat_kw or "", "match_counts": cnt, "collapsed_identical_rows": n_merged,
        "candidates": cand_rows, "month_check": M or "", "cost_detail": cost,
        "header": f"ref_month {ref} / queried_at {q} / lag {lag} month(s) · source ListeningMind keyword_info [actual_data]",
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")

    if a.xlsx:
        from xlsx_lite import write_xlsx

        def sheet(cols, rs):
            return [cols] + [[r.get(c, "") for c in cols] for r in rs]
        sheets = [("before_after", sheet(BA_COLS, ba_rows))]
        mcols = ["keyword", "role", "month", "total", "gg", "nv", "missing_reason", "window", "campaign"]
        sheets.append(("monthly", sheet(mcols, mon_rows)))
        if sp_rows:
            sheets.append(("spikes", sheet(["keyword", "role", "spike_month", "value", "median_prev12", "ratio", "next_value",
                                            "pattern", "recent_12m"], sp_rows)))
        if mc_rows:
            sheets.append(("month_check", sheet(["keyword", "role", "month", "value", "vs_prev3", "prev3_avg", "vs_last_year",
                                                 "last_year_value", "value_nv", "vs_prev3_nv", "vs_last_year_nv"], mc_rows)))
        if cand_rows:
            sheets.append(("candidates", sheet(["keyword", "role", "candidate_month", "basis", "first_seen", "value", "strength"], cand_rows)))
        sheets.append(("matching", sheet(["requested", "role", "response_keyword", "match_status", "dup_of"], match)))
        info = [["key", "value"]] + [[k, json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v]
                                     for k, v in summary.items() if k not in ("candidates",)]
        sheets.append(("info", info))
        write_xlsx(out / "table.xlsx", sheets)

    print(summary["header"])
    print(f"match: " + " · ".join(f"{k} {v}" for k, v in sorted(cnt.items())))
    if base:
        print(f"base_month {base} ({basis}) · pre {shift(base, -3)}~{shift(base, -1)} · post {base}~{min(shift(base, 2), ref)} · {post_status}")
    if cand_rows:
        for c in sorted(cand_rows, key=lambda c: c["candidate_month"]):
            print(f"  candidate {c['candidate_month']} · {c['basis']} · {c['keyword']} · value {c['value']}")
    print(f"decision: {decision}" + (" — no combo keyword dates the event; ask the user for the start month once (data is kept, no new call)"
                                     if decision == "ask_user" else ""))
    print(f"→ {out}/before_after.csv · monthly.csv · spikes.csv · month_check.csv · matching.csv · summary.json" + (" · table.xlsx" if a.xlsx else ""))
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
