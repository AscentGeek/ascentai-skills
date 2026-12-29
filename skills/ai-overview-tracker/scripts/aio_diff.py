#!/usr/bin/env python3
"""aio_diff.py · monthly comparison against each keyword's previous valid observation (SKILL.md «Monthly check»).

Why per keyword and not "last month's file": snapshots are stored on different days per keyword and many are not
refreshed in a month. A keyword is compared only when its new snapshot is later than the previous valid one.

Freshness (this run vs the keyword's previous valid observation, same market · device · registered keyword):
    new_baseline   no previous valid observation (the registration baseline, or a keyword added later)
    refreshed      collected_at moved forward                           → compared
    same           the same collected_at                                → not compared (not_refreshed)
    regressed      an earlier collected_at than before (D17)            → not compared, counted
    no_snapshot · error                                                 → not compared, counted; never "disappeared"

Changes (aio_changes_<run>.csv · `change`):
    aio_appeared · aio_disappeared        both sides valid (aio_present / snapshot_no_aio) — "disappeared" only from snapshot_no_aio
    mention_gained · mention_lost         per brand, only where both sides are aio_present (D15: the denominator trap)
    citation_gained · citation_lost       owner, both aio_present and both with a references field (D6)
    not_refreshed                         same · regressed · no_snapshot · error (listed, never counted as absence)
    dict_changed                          the previous side cannot be recomputed with this dictionary → that comparison stops
`confidence`: observed (one change) · confirmed (the next refreshed observation keeps the new value · D14). A change that
goes back on the next refreshed observation is a new observed change with note `reverted`; the first one never becomes
confirmed. Months with no refresh are skipped when counting.

Rates are compared only on the same set (refreshed pairs, both aio_present) and only with ≥ 10 comparable pairs and
≥ 50% of the registered keywords; otherwise `insufficient_sample` and only per-keyword changes. Change events and
keywords with a change are counted apart.

Alerts (values confirmed by the owner 2026-12-29 · `alert`):
    review            an owned URL cited on a core keyword (top 20% by registered volume) lost its citation once
    act               a lost owner mention / citation confirmed (absent on two refreshed observations in a row) ·
                      owner volume-weighted mention −10%p or more on the same set with the sample filled ·
                      a new competitor mention confirmed on a keyword where the owner is mentioned
    collection_check  the same keyword not refreshed in two completed runs in a row (not counted as absence)
Differences that come only from a dictionary change are never alerts.

Imported by run_state.py (`finish`). `python3 aio_diff.py --store <folder> --run <run_id> --obs cur_obs.json` prints a dry run.
"""
import argparse, collections, json, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from aio_parse import VALID  # noqa: E402
import aio_check as AC  # noqa: E402
import domain_alias as DA  # noqa: E402
from aio_evidence import citation_evidence  # noqa: E402

MIN_PAIRS = 10           # confirmed 2026-12-29 (owner) · plan v2 6
MIN_SHARE = 0.50         # confirmed 2026-12-29 (owner)
CORE_SHARE = 0.20        # confirmed 2026-12-29 (owner) · top 20% of registered volume = core keywords
VW_DROP = -0.10          # confirmed 2026-12-29 (owner) · −10%p
CH_COLS = ["keyword", "change", "brand", "confidence", "prev_value", "cur_value", "prev_collected_at", "cur_collected_at",
           "prev_run", "freshness", "evidence_ids", "note"]


def snapshot_files(store):
    """aio_snapshot_baseline.json first, then aio_snapshot_<YYYY-MM>[ _rN].json in run order."""
    out = []
    for p in pathlib.Path(store).glob("aio_snapshot_*.json"):
        m = re.fullmatch(r"aio_snapshot_(baseline|\d{4}-\d{2})(?:_r(\d+))?\.json", p.name)
        if m:
            out.append(((0 if m.group(1) == "baseline" else 1, m.group(1), int(m.group(2) or 1)), p))
    return [p for _, p in sorted(out)]


def load_snapshots(store, exclude_run=None):
    snaps = []
    for p in snapshot_files(store):
        s = json.loads(p.read_text(encoding="utf-8"))
        if exclude_run and s.get("run_id") == exclude_run:
            continue
        snaps.append(s)
    return snaps


def chains(snaps):
    """keyword → list of (run_id, observation) for valid observations with a forward-moving collected_at."""
    ch = collections.defaultdict(list)
    for s in snaps:
        for o in s.get("observations", []):
            if o.get("state") not in VALID or not o.get("collected_at"):
                continue
            c = ch[o["keyword"]]
            if c and (o["collected_at"] <= c[-1][1]["collected_at"]):
                continue
            c.append((s["run_id"], dict(o, _dict_version=s.get("dict_version"), _run_month=(s.get("run_at") or "")[:7])))
    return ch


def first_seen_run(snaps):
    """(keyword, collected_at) → the run where that snapshot first appeared (for collection_check)."""
    seen = {}
    for s in snaps:
        for o in s.get("observations", []):
            if o.get("collected_at"):
                seen.setdefault((o["keyword"], o["collected_at"]), s["run_id"])
    return seen


def run_key(r):
    """baseline sorts before every month; reruns (_r2) after their month."""
    return "0000-00" if r == "baseline" else (r or "")


def freshness(prev, cur):
    if cur["state"] in ("no_snapshot", "error"):
        return cur["state"]
    if prev is None:
        return "new_baseline"
    if cur["collected_at"] > prev["collected_at"]:
        return "refreshed"
    if cur["collected_at"] == prev["collected_at"]:
        return "same"
    return "regressed"


def recomputable(o):
    return o.get("state") != "aio_present" or "units" in o


def tracked(rec, d):
    """Values the changes look at: aio (1/0), mention per brand, owner citation (None when unknown)."""
    v = {"aio": 1 if rec["state"] == "aio_present" else 0}
    owner = AC.owner_name(d)
    for n, p, _ in DA.brand_terms(d):
        if p != "none":
            v[f"mention:{n}"] = rec["flags"].get(f"mention:{n}") if rec["state"] == "aio_present" else None
    if owner and DA.owned_domains(d):
        v["citation"] = rec["flags"].get(f"cite:{owner}") if rec["state"] == "aio_present" else None
    return v


def owned_urls_of(o, d):
    owner = AC.owner_name(d)
    if not owner or o.get("state") != "aio_present" or not DA.owned_domains(d):
        return set()
    return {e["url"] for e in citation_evidence(o, owner, "owned", DA.owned_domains(d)) if e["kind"] == "citation"}


def months_between(a, b):
    return (int(b[:4]) * 12 + int(b[5:7])) - (int(a[:4]) * 12 + int(a[5:7]))


def compare(store, run_id, cur_obs, d, watch_rows, completed_runs, run_month=None):
    """cur_obs: this run's observations (one per registered keyword). Returns records, change rows and the result block."""
    snaps = load_snapshots(store, exclude_run=run_id)
    ch = chains(snaps)
    seen = first_seen_run(snaps)
    vol = {w["keyword"]: w.get("volume") for w in watch_rows}
    registered = len(watch_rows)
    changes, records, pairs = [], [], []
    count = collections.Counter()
    dict_recomputed = any(s.get("dict_version") not in (None, d.get("version")) for s in snaps)
    for o in cur_obs:
        o = dict(o, volume=vol.get(o["keyword"], o.get("volume")))
        hist = ch.get(o["keyword"], [])
        prev_run, prev = hist[-1] if hist else (None, None)
        fr = freshness(prev, o)
        count[fr] += 1
        rec = AC.record(o, d)
        rec["freshness"] = fr
        rec["prev_run"] = prev_run or ""
        rec["prev_collected_at"] = (prev or {}).get("collected_at") or ""
        records.append(rec)
        if fr != "refreshed":
            if fr != "new_baseline":
                changes.append({"keyword": o["keyword"], "change": "not_refreshed", "confidence": "", "freshness": fr,
                                "prev_collected_at": rec["prev_collected_at"], "cur_collected_at": o.get("collected_at") or "",
                                "prev_run": prev_run or "", "note": o.get("error") or ""})
            continue
        if not recomputable(prev):
            changes.append({"keyword": o["keyword"], "change": "dict_changed", "confidence": "", "freshness": fr,
                            "prev_collected_at": prev["collected_at"], "cur_collected_at": o["collected_at"], "prev_run": prev_run,
                            "note": "previous side has no raw body — comparison stopped"})
            continue
        prec = AC.record(dict(prev, volume=o["volume"]), d)
        older = hist[-2][1] if len(hist) >= 2 else None
        orec = AC.record(dict(older, volume=o["volume"]), d) if older is not None and recomputable(older) else None
        pv, cv = tracked(prec, d), tracked(rec, d)
        ov = tracked(orec, d) if orec else None
        pairs.append((prec, rec))
        gap = ""
        pm, cm = prev.get("_run_month") or "", (run_month or "")
        if pm and cm and months_between(pm, cm) > 1:
            gap = f"vs_previous_observation({prev_run}:{pm})"
        for key in cv:
            a, b = pv.get(key), cv.get(key)
            if key == "citation" and (not prec["refs_field"] or not rec["refs_field"]):
                continue
            if key.startswith("mention:") or key == "citation":
                if pv["aio"] != 1 or cv["aio"] != 1:
                    continue
            if a is None or b is None:
                continue
            brand = key.split(":", 1)[1] if ":" in key else (AC.owner_name(d) if key == "citation" else "")
            base = "aio" if key == "aio" else ("mention" if key.startswith("mention:") else "citation")
            code = {("aio", 1): "aio_appeared", ("aio", 0): "aio_disappeared"}.get((base, b)) if base == "aio" else \
                f"{base}_{'gained' if b else 'lost'}"
            row = {"keyword": o["keyword"], "brand": brand if base != "aio" else "", "prev_value": a, "cur_value": b,
                   "prev_collected_at": prev["collected_at"], "cur_collected_at": o["collected_at"], "prev_run": prev_run,
                   "freshness": fr, "note": " ".join(x for x in [gap, "dict_recomputed" if dict_recomputed else ""] if x)}
            o_val = ov.get(key) if ov else None
            if a != b:
                note = row["note"]
                if o_val is not None and o_val == b:
                    note = (note + " reverted").strip()
                changes.append(dict(row, change=code, confidence="observed", note=note))
            elif o_val is not None and o_val != a:
                # the previous run's change held on this refreshed observation → confirmed
                prev_code = {("aio", 1): "aio_appeared", ("aio", 0): "aio_disappeared"}.get((base, a)) if base == "aio" else \
                    f"{base}_{'gained' if a else 'lost'}"
                changes.append(dict(row, change=prev_code, confidence="confirmed", prev_value=o_val, cur_value=b,
                                    note=(row["note"] + " held_since_" + prev_run).strip()))
    # same-set rates (both aio_present)
    owner = AC.owner_name(d)
    both = [(p, c) for p, c in pairs if p["state"] == "aio_present" and c["state"] == "aio_present"]
    comparable = len(pairs)
    sample_ok = comparable >= MIN_PAIRS and registered and comparable >= MIN_SHARE * registered
    same_set = {"pairs_both_aio": len(both), "comparable": comparable, "sample": "ok" if sample_ok else "insufficient_sample"}
    if owner and both:
        def rate(side, key):
            xs = [x for x in side if x["flags"].get(key) is not None]
            return AC.r4(sum(x["flags"][key] for x in xs) / len(xs)) if xs else None
        ps, cs = [p for p, _ in both], [c for _, c in both]
        same_set["owner_mention"] = [rate(ps, f"mention:{owner}"), rate(cs, f"mention:{owner}")]
        refs_both = [(p, c) for p, c in both if p["refs_field"] and c["refs_field"]]
        if DA.owned_domains(d):
            same_set["owner_citation"] = [rate([p for p, _ in refs_both], f"cite:{owner}"), rate([c for _, c in refs_both], f"cite:{owner}")]
        same_set["owner_mention_vw"] = [AC.weighted(ps, f"mention:{owner}")["rate"], AC.weighted(cs, f"mention:{owner}")["rate"]]
        if not sample_ok:
            same_set["note"] = "rates not compared (insufficient_sample) — per-keyword changes only"
    ev_changes = [c for c in changes if c["change"] not in ("not_refreshed",)]
    result = {"registered": registered, "new_baseline": count["new_baseline"], "refreshed": count["refreshed"],
              "same": count["same"], "regressed": count["regressed"], "no_snapshot": count["no_snapshot"],
              "error": count["error"], "comparable": comparable,
              "change_events": len([c for c in ev_changes if c["change"] != "dict_changed"]),
              "changed_keywords": len({c["keyword"] for c in ev_changes if c["change"] != "dict_changed"}),
              "confirmed_events": len([c for c in ev_changes if c.get("confidence") == "confirmed"]),
              "same_set": same_set, "dict_recomputed": dict_recomputed}
    # owned URLs: previous valid observation vs this one, refreshed pairs only
    prev_urls, cur_urls = collections.defaultdict(set), collections.defaultdict(set)
    for p, c in pairs:
        po = ch[p["keyword"]][-1][1]
        co = next(x for x in cur_obs if x["keyword"] == c["keyword"])
        for u in owned_urls_of(po, d):
            prev_urls[u].add(p["keyword"])
        for u in owned_urls_of(co, d):
            cur_urls[u].add(c["keyword"])
    lost = [{"url": u, "keywords": " | ".join(sorted(k)), "n_keywords": len(k)} for u, k in prev_urls.items() if u not in cur_urls]
    result["owned_urls"] = {"prev": {u: sorted(k) for u, k in prev_urls.items()}, "lost": lost}
    result["alerts"] = alerts(records, changes, result, watch_rows, d, seen, completed_runs, run_id, lost)
    return records, changes, result


def core_keywords(watch_rows):
    """Top 20% by registered volume. A keyword list has no volume: then the first 20% in the user's own list order."""
    vs = sorted([w for w in watch_rows if w.get("volume")], key=lambda w: -w["volume"])
    if not vs:
        vs = list(watch_rows)
    n = max(1, round(len(vs) * CORE_SHARE)) if vs else 0
    return {w["keyword"] for w in vs[:n]}


def alerts(records, changes, result, watch_rows, d, seen, completed_runs, run_id, lost):
    out = []
    owner = AC.owner_name(d)
    core = core_keywords(watch_rows)
    for u in lost:
        kws = set(u["keywords"].split(" | "))
        if kws & core:
            out.append({"alert": "review", "reason": "core_owned_url_citation_lost", "keyword": " | ".join(sorted(kws & core)),
                        "url": u["url"]})
    for c in changes:
        if c.get("confidence") == "confirmed" and c["change"] in ("mention_lost", "citation_lost") and (c.get("brand") == owner):
            out.append({"alert": "act", "reason": f"{c['change']}_confirmed", "keyword": c["keyword"], "url": ""})
    ss = result["same_set"]
    if ss.get("sample") == "ok" and ss.get("owner_mention_vw") and None not in ss["owner_mention_vw"] and not result["dict_recomputed"]:
        a, b = ss["owner_mention_vw"]
        if b - a <= VW_DROP + 1e-12:
            out.append({"alert": "act", "reason": "owner_mention_vw_drop", "keyword": "", "url": "", "value": round(b - a, 4)})
    by_kw = {r["keyword"]: r for r in records}
    for c in changes:
        if (c.get("confidence") == "confirmed" and c["change"] == "mention_gained" and c.get("brand") != owner
                and by_kw.get(c["keyword"], {}).get("flags", {}).get(f"mention:{owner}")):
            out.append({"alert": "act", "reason": "new_competitor_mention_confirmed", "keyword": c["keyword"], "url": "",
                        "brand": c["brand"]})
    # collection_check: not refreshed in this run and in the previous completed run as well
    prev_runs = [r for r in completed_runs if run_key(r) < run_key(run_id)]
    for r in records:
        if r["freshness"] in ("same", "regressed", "no_snapshot", "error") and prev_runs:
            last_refresh = seen.get((r["keyword"], r.get("prev_collected_at"))) if r.get("prev_collected_at") else None
            runs_since = [x for x in prev_runs if last_refresh is None or run_key(x) > run_key(last_refresh)]
            if len(runs_since) >= 1:
                out.append({"alert": "collection_check", "reason": "not_refreshed_twice", "keyword": r["keyword"], "url": ""})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--store", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--obs", required=True)
    ap.add_argument("--dict")
    a = ap.parse_args()
    import run_state as RS
    store = pathlib.Path(a.store)
    d = DA.load(a.dict or DA.latest_dict(store))
    cur = json.loads(pathlib.Path(a.obs).read_text(encoding="utf-8"))
    cur = cur.get("observations", cur) if isinstance(cur, dict) else cur
    recs, chs, res = compare(store, a.run, cur, d, RS.watch_rows(store), RS.completed_runs(store))
    print(json.dumps({k: v for k, v in res.items() if k != "owned_urls"}, ensure_ascii=False, indent=1))
    for c in chs:
        print(c["keyword"], c["change"], c.get("brand", ""), c.get("confidence", ""), c.get("note", ""))


if __name__ == "__main__":
    sys.exit(main())
