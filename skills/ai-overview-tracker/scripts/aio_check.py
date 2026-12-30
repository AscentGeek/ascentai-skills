#!/usr/bin/env python3
"""aio_check.py · per-keyword flags, rates with numerator/denominator, the domain ranking and the evidence table.

Definitions (references/metrics-schema.md has every column):
- mention      a counted term of the brand (name + active aliases, aio_dict.json) is in the AIO body — every snippet, list
               item, bold and emphasis phrase, recursively — after NFKC, ignoring spaces and case. 2–3 letter Latin terms
               match as whole words only.
- emphasis     the term is inside a bold/emphasis phrase (a heading of a product list …). Never read it as "recommended".
- citation     a references[].url host is an approved domain of the brand or a dot-separated subdomain. A title match is not a
               citation. body_link = the same test on links inside the body (snippet_links), counted apart. cite_any = either.
- card title   the brand is in a reference title (third-party articles and place cards included) — not a citation.
- An AIO without a references key (D6): its citations are unknown — left out of every citation denominator and counted
  (`no_references_field`), never written as 0.
- Rates carry numerator and denominator. First diagnosis: n / AIO returned (ai_overview returns only keywords with an AIO,
  so there is no "AIO appearance rate" here · D2). Monitoring (serp): AIO appearance = aio_present / (aio_present +
  snapshot_no_aio); mention / citation per AIO and per valid screen (a screen with no AIO counts as not shown). A zero
  denominator → not_computable.
- Volume-weighted = Σ(volume × flag) / Σ volume over the same set, only keywords with a volume (the count left out is
  written). A zero sum → not_computable. A reference on search demand, not reach.
- Registered-brand mention share = brand's mentioned keywords / sum over registered brands (one per brand × keyword).
  Not market share. Zero sum → not_computable.
- Keyword type (kw_type): `brand` when the keyword itself holds a registered brand's name or alias (held aliases included —
  "qxr 렌트" is a brand search even though the 2-letter alias is not counted as a mention), else `generic`. Empty when no
  brand is registered (category mode). Brand keywords inflate that brand's mention, so every rate is also given over the
  generic keywords alone (`*_generic`) and the summary leads with them.
- Domains: one count per keyword. www./m. merged for display (raw hosts kept). party: owned · competitor · third_party ·
  unclassified (no competitor domain approved). Sources with no domain of their own (Google Shopping card · Google Maps place
  card · unknown) are not ranked: they come after the ranked domains with an empty rank (`card_sources` in summary.json).

    python3 aio_check.py diagnose obs.json --dict aio_dict.json --outdir out --run-date 2026-12-29 [--xlsx]

Writes out/aio_keywords.csv · aio_evidence.csv · aio_owned_urls.csv · aio_domains.csv · summary.json (+ table.xlsx).
"""
import argparse, collections, csv, datetime as dt, json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import re  # noqa: E402
from aio_parse import norm, nfkc, host_kind, domain_match, VALID  # noqa: E402
from aio_evidence import (find_in_text, is_short, mention_evidence, citation_evidence, number, write_csv, owned_urls,  # noqa: E402
                          EV_COLS, URL_COLS)
import domain_alias as DA  # noqa: E402

GENERIC_MIN = 30        # first diagnosis · fewer generic keywords than this is said in the reply              [assumption]
STALE_DAYS = 90          # D1 · a snapshot older than this is stale                                   [assumption]
CARD_KINDS = ("google_shopping_card", "google_maps_card", "unknown")   # D7 · D8 · no domain of their own
STALE_SHARE = 0.30       # D1 · warn when more than 30% of the AIO snapshots are stale                [assumption]


def r4(x):
    return None if x is None else round(x, 4)


def ratio(n, d):
    return {"n": n, "d": d, "rate": r4(n / d) if d else None, "status": "ok" if d else "not_computable"}


EXCLUDED_TYPES = ("off_topic", "other_company")   # kept in the keyword table, left out of every rate and ranking


def not_brands(d):
    return [x for x in d.get("not_brands") or [] if norm(x)]


def matches(text_units, term, exclude=()):
    body = " ".join(u["text"] for u in text_units)
    return find_in_text(body, term, exclude) is not None


def off_topic_hit(keyword, d):
    """The dictionary's off_topic entries: a plain term matches when it is inside the keyword (spaces and case ignored);
    're:<pattern>' is a regular expression on the keyword (NFKC, lower case)."""
    k = nfkc(keyword).lower()
    for x in d.get("off_topic") or []:
        if x.startswith("re:"):
            if re.search(x[3:], k):
                return x
        elif norm(x) and norm(x) in norm(keyword):
            return x
    return None


def keyword_type(keyword, d):
    """(kw_type, [brands named in the keyword]).
    other_company  the keyword holds a not_brands phrase — a same-name other company ("비락 우유" of the dairy (주)비락)
    off_topic      the keyword matches an off_topic entry — unrelated to the question (toys, recipes, restaurant names …)
    brand          a registered brand's name or alias is in it (held aliases count here: in a search keyword a short brand
                   name is the brand — only its left edge must be a word edge, "kb자동차보험")
    generic        none of these · '' when no brand is registered and nothing is excluded (category mode)"""
    if any(norm(x) in norm(keyword) for x in not_brands(d)):
        return "other_company", []
    if off_topic_hit(keyword, d):
        return "off_topic", []
    terms = [(b["name"], [b["name"]] + [a["alias"] for a in b["aliases"]]) for b in d["brands"] if b["party"] in ("owned", "competitor")]
    if not terms:
        return "", []
    hit = [n for n, ts in terms if any(find_in_text(keyword, t, not_brands(d), strict=False) for t in ts)]
    return ("brand" if hit else "generic"), hit


def record(o, d):
    """One keyword's flags from one observation and the dictionary."""
    rec = {k: o.get(k) for k in ("keyword", "query", "variants", "gl", "device", "volume", "collected_at", "state", "error", "tool")}
    rec["refs_field"] = bool(o.get("refs_field"))
    rec["n_refs"] = len(o.get("refs") or [])
    rec["dict_version"] = d.get("version")
    rec["kw_type"], rec["kw_brands"] = keyword_type(o.get("keyword") or "", d)
    flags = {}
    hosts = []
    if o.get("state") == "aio_present":
        units = o.get("units") or []
        rec["_body"] = " ".join(u["text"] for u in units)
        emph = [u for u in units if u["emph"]]
        titles = " ".join(r.get("title", "") for r in o.get("refs") or [])
        owned = DA.owned_domains(d)
        comp_dom = DA.competitor_domains(d)
        any_comp_dom = any(comp_dom.values())
        for name, party, terms in DA.brand_terms(d):
            if party == "none":
                continue
            nb = not_brands(d)
            flags[f"mention:{name}"] = int(any(matches(units, t, nb) for t in terms))
            flags[f"emph:{name}"] = int(any(matches(emph, t, nb) for t in terms))
            flags[f"title:{name}"] = int(any(find_in_text(titles, t, nb) for t in terms)) if rec["refs_field"] else None
            doms = owned if party == "owned" else comp_dom.get(name, [])
            if doms:
                ref_hit = any(host_kind(r)[2] == "site" and domain_match(host_kind(r)[1], doms) for r in o.get("refs") or [])
                link_hit = any(host_kind(l["url"])[2] == "site" and domain_match(host_kind(l["url"])[1], doms)
                               for u in units for l in u.get("links") or [])
                flags[f"cite:{name}"] = int(ref_hit) if rec["refs_field"] else None
                flags[f"body_link:{name}"] = int(link_hit)
                flags[f"cite_any:{name}"] = int(ref_hit or link_hit) if rec["refs_field"] else (1 if link_hit else None)
        seen = set()
        for r in o.get("refs") or []:
            disp, raw, kind = host_kind(r)
            if kind != "site":
                party = kind
            elif owned and domain_match(raw, owned):
                party = "owned"
            elif any(domain_match(raw, v) for v in comp_dom.values() if v):
                party = "competitor"
            else:
                party = "third_party" if any_comp_dom else "unclassified"
            hosts.append({"host": disp, "raw": raw, "kind": kind, "party": party})
            seen.add(disp)
    rec["flags"] = flags
    rec["ref_hosts_ordered"] = hosts
    return rec


def party_fn(d):
    """(raw host, kind) → owned · competitor · third_party · unclassified · or the card kind — the same rule as record()."""
    owned, comp = DA.owned_domains(d), DA.competitor_domains(d)
    any_comp = any(comp.values())

    def f(raw, kind):
        if kind != "site":
            return kind
        if owned and domain_match(raw, owned):
            return "owned"
        if any(domain_match(raw, v) for v in comp.values() if v):
            return "competitor"
        return "third_party" if any_comp else "unclassified"
    return f


def owner_name(d):
    b = next((b for b in d["brands"] if b["party"] in ("owned", "none")), None)
    return b["name"] if b and b["party"] == "owned" else None


def comp_names(d):
    return [b["name"] for b in d["brands"] if b["party"] == "competitor"]


def weighted(rows, key):
    vs = [r for r in rows if isinstance(r.get("volume"), (int, float)) and r["flags"].get(key) is not None]
    V = sum(r["volume"] for r in vs)
    miss = len([r for r in rows if r["flags"].get(key) is not None]) - len(vs)
    if not V:
        return {"rate": None, "status": "not_computable", "keywords_without_volume": miss}
    return {"rate": r4(sum(r["volume"] * r["flags"][key] for r in vs) / V), "status": "ok", "keywords_without_volume": miss}


def days_between(a, b):
    try:
        return (dt.date.fromisoformat(b[:10]) - dt.date.fromisoformat(a[:10])).days
    except (TypeError, ValueError):
        return None


def summarize(records, d, mode, run_date):
    """Rates over the keywords in scope: off_topic and other_company keywords are counted apart (`excluded`) and left out."""
    excl = [r for r in records if r.get("kw_type") in EXCLUDED_TYPES]
    all_records, records = records, [r for r in records if r.get("kw_type") not in EXCLUDED_TYPES]
    owner = owner_name(d)
    names = [n for n, p, _ in DA.brand_terms(d) if p != "none"]
    aio = [r for r in records if r["state"] == "aio_present"]
    valid = [r for r in records if r["state"] in VALID]
    with_refs = [r for r in aio if r["refs_field"]]
    dates = sorted(r["collected_at"] for r in records if r.get("collected_at") and r["state"] in VALID)
    s = {"mode": mode, "run_date": run_date, "gl": (records[0]["gl"] if records else ""), "device": "mobile",
         "dict_version": d.get("version"), "owner": owner, "brands": names,
         "registered": len(records), "aio_present": len(aio),
         "snapshot_no_aio": sum(1 for r in records if r["state"] == "snapshot_no_aio"),
         "no_snapshot": sum(1 for r in records if r["state"] == "no_snapshot"),
         "error": sum(1 for r in records if r["state"] == "error"),
         "not_returned": sum(1 for r in records if r["state"] == "not_returned"),
         "no_references_field": len(aio) - len(with_refs),
         "collected_min": dates[0] if dates else None, "collected_max": dates[-1] if dates else None}
    s["returned_all"] = len(all_records)
    s["excluded"] = {t: sum(1 for r in excl if r["kw_type"] == t) for t in EXCLUDED_TYPES}
    s["excluded_examples"] = {t: [r["keyword"] for r in excl if r["kw_type"] == t][:5] for t in EXCLUDED_TYPES}
    s["not_brands"] = not_brands(d)
    s["short_alias_hits"] = short_alias_hits(all_records, d)
    stale = [r for r in aio if (days_between(r["collected_at"], run_date) or 0) > STALE_DAYS]
    s["stale_over_90d"] = len(stale)
    s["stale_warning"] = bool(aio) and len(stale) / len(aio) > STALE_SHARE
    s["collected_this_month"] = sum(1 for r in aio if (r["collected_at"] or "")[:7] == run_date[:7])
    if mode == "monitor":
        s["aio_rate_valid"] = ratio(len(aio), len(valid))
        s["aio_rate_list"] = ratio(len(aio), len(records))   # of every registered / listed keyword (no_snapshot · error count as not shown)
    gen = [r for r in aio if r.get("kw_type") == "generic"]
    gen_refs = [r for r in gen if r["refs_field"]]
    s["kw_types"] = {"generic": len(gen), "brand": sum(1 for r in aio if r.get("kw_type") == "brand"),
                     "status": "ok" if any(r.get("kw_type") for r in aio) else "no_brand_registered"}
    per = {}
    for n in names:
        b = {"mention": ratio(sum(r["flags"][f"mention:{n}"] for r in aio), len(aio)),
             "mention_generic": ratio(sum(r["flags"][f"mention:{n}"] for r in gen), len(gen)),
             "mention_vw": weighted(aio, f"mention:{n}"),
             "emph": ratio(sum(r["flags"][f"emph:{n}"] for r in aio), len(aio)),
             "title": ratio(sum(r["flags"][f"title:{n}"] for r in with_refs), len(with_refs))}
        if mode == "monitor":
            b["mention_valid"] = ratio(b["mention"]["n"], len(valid))
        if any(f"cite:{n}" in r["flags"] for r in aio):
            b["cite"] = ratio(sum(r["flags"][f"cite:{n}"] for r in with_refs), len(with_refs))
            b["body_link"] = ratio(sum(r["flags"][f"body_link:{n}"] for r in aio), len(aio))
            b["cite_any"] = ratio(sum(r["flags"][f"cite_any:{n}"] or 0 for r in with_refs), len(with_refs))
            b["cite_vw"] = weighted(with_refs, f"cite:{n}")
            b["cite_generic"] = ratio(sum(r["flags"][f"cite:{n}"] for r in gen_refs), len(gen_refs))
            if mode == "monitor":
                b["cite_valid"] = ratio(b["cite"]["n"], len([r for r in valid if r["state"] != "aio_present" or r["refs_field"]]))
        else:
            b["cite"] = {"status": "domain_not_given" if n == owner else "domain_not_approved"}
        per[n] = b
    s["by_brand"] = per
    tot = sum(per[n]["mention"]["n"] for n in names)
    s["mention_share"] = {n: (r4(per[n]["mention"]["n"] / tot) if tot else None) for n in names}
    s["mention_share_status"] = "ok" if tot else "not_computable"
    if d.get("category_mode"):
        s["mention_share_status"] = "category_mode_list_not_confirmed"
    dom = collections.Counter()
    raw = collections.defaultdict(set)
    party = {}
    for r in aio:
        for h in {x["host"]: x for x in r["ref_hosts_ordered"]}.values():
            dom[h["host"]] += 1
            raw[h["host"]].add(h["raw"])
            party[h["host"]] = h["party"]
    allrows = [{"domain": h, "raw_hosts": sorted(x for x in raw[h] if x), "n_keywords": c, "party": party[h]}
               for h, c in sorted(dom.items(), key=lambda x: (-x[1], x[0]))]
    # only real domains are ranked; cards and unknown hosts have no site to improve and are listed apart
    s["domains"] = [x for x in allrows if x["party"] not in CARD_KINDS]
    for i, x in enumerate(s["domains"], 1):
        x["rank"] = i
    s["card_sources"] = [x for x in allrows if x["party"] in CARD_KINDS]
    gdom = collections.Counter(h["host"] for r in gen for h in {x["host"]: x for x in r["ref_hosts_ordered"]}.values()
                               if h["party"] not in CARD_KINDS)
    for x in s["domains"]:
        x["n_keywords_generic"] = gdom.get(x["domain"], 0) if s["kw_types"]["status"] == "ok" else ""
    s["competitor_domains_assumed"] = {k: v for k, v in DA.assumed_competitor_domains(d).items() if v}
    s["competitor_citation_ranking"] = "ok" if any(DA.competitor_domains(d).values()) else "withheld_no_competitor_domain"
    s["held_aliases"] = [{"brand": b, "alias": a, "reason": why} for b, a, why in DA.held_aliases(d)]
    s["credits_note"] = "sum of cost_detail.total_cost of the calls made for this answer (run_state/aio_parse print it)"
    return s


def short_alias_hits(records, d):
    """For every counted short alias (≤ 3 characters): how many AIOs it alone made a mention in, and the words that follow
    it there ("KB 법인카드", "KB think") — the reply shows them so the user can name other companies to leave out
    (not_brands). A short alias of a group name (KB · 삼성 · 현대 · 롯데 …) is the usual source of false mentions."""
    out = []
    nb = not_brands(d)
    for name, party, terms in DA.brand_terms(d):
        if party == "none":
            continue
        longer = [t for t in terms if not is_short(t)]
        for t in terms:
            if not is_short(t):
                continue
            only, nxt = 0, collections.Counter()
            for r in records:
                body = r.get("_body") or ""
                sp = find_in_text(body, t, nb)
                if not sp:
                    continue
                if any(find_in_text(body, x, nb) for x in longer):
                    continue   # the brand is named in full there too — the short alias changes nothing
                only += 1
                nxt[nfkc(body)[max(0, sp[0] - 6):sp[1] + 14].replace("\n", " ").strip()] += 1
            if only:
                out.append({"brand": name, "alias": t, "keywords_only_by_this_alias": only,
                            "contexts": [c for c, _ in nxt.most_common(8)]})
    return out


def evidence_rows(records, observations, d):
    obs_by = {o["keyword"]: o for o in observations}
    rows = []
    owned = DA.owned_domains(d)
    cdom = DA.competitor_domains(d)
    for r in records:
        if r["state"] != "aio_present":
            continue
        o = obs_by[r["keyword"]]
        ids = []
        for name, party, terms in DA.brand_terms(d):
            if party == "none":
                continue
            if r["flags"].get(f"mention:{name}"):
                e = mention_evidence(o, name, party, terms, not_brands(d))
                if e:
                    rows.append(e)
        for name, party, terms in DA.brand_terms(d):
            doms = owned if party == "owned" else cdom.get(name, [])
            if doms:
                rows += citation_evidence(o, name, party, doms)
    number(rows)
    by_kw = collections.defaultdict(list)
    for e in rows:
        by_kw[e["keyword"]].append(e["evidence_id"])
    for r in records:
        r["evidence_ids"] = " ".join(by_kw.get(r["keyword"], []))
    return rows


def keyword_rows(records, d, extra_cols=()):
    owner = owner_name(d)
    names = [n for n, p, _ in DA.brand_terms(d) if p != "none"]
    out = []
    for r in records:
        f = r["flags"]
        tops = []
        for h in r["ref_hosts_ordered"]:
            if h["host"] not in tops:
                tops.append(h["host"])
        notes = []
        if r.get("variants"):
            notes.append("merged_space_variants")
        if r["state"] == "not_returned":
            notes.append("not_returned")
        if r["state"] == "aio_present" and not r["refs_field"]:
            notes.append("no_references_field")
        if r.get("freshness") in ("same", "regressed", "no_snapshot", "error"):
            notes.append("not_refreshed")
        row = {"keyword": r["keyword"],
               "variants": " | ".join(f"{v['query']} ({(v.get('collected_at') or '')[:10]})" for v in r.get("variants") or []),
               "query": r.get("query"), "volume": r.get("volume") if r.get("volume") is not None else "",
               "collected_at": r.get("collected_at") or "", "state": r["state"], "freshness": r.get("freshness", ""),
               "kw_type": r.get("kw_type", ""),
               "top_domains": " | ".join(tops[:3]), "evidence_ids": r.get("evidence_ids", ""), "note": " ".join(notes),
               "dict_version": r.get("dict_version")}
        for n in names:
            row[f"mention:{n}"] = "" if f.get(f"mention:{n}") is None else f[f"mention:{n}"]
            row[f"emph:{n}"] = "" if f.get(f"emph:{n}") is None else f[f"emph:{n}"]
            row[f"title:{n}"] = "" if f.get(f"title:{n}") is None else f[f"title:{n}"]
            for k in ("cite", "body_link", "cite_any"):
                if f"{k}:{n}" in f:
                    row[f"{k}:{n}"] = "" if f[f"{k}:{n}"] is None else f[f"{k}:{n}"]
        for c in extra_cols:
            row[c] = r.get(c, "")
        out.append(row)
    return out


def kw_cols(d, extra=()):
    names = [n for n, p, _ in DA.brand_terms(d) if p != "none"]
    cols = ["keyword", "variants", "query", "volume", "collected_at", "state", "freshness", "kw_type"]
    has_dom = set(DA.owned_domains(d) and [owner_name(d)] or []) | {k for k, v in DA.competitor_domains(d).items() if v}
    for n in names:
        cols += [f"mention:{n}", f"emph:{n}", f"title:{n}"]
        if n in has_dom:
            cols += [f"cite:{n}", f"body_link:{n}", f"cite_any:{n}"]
    return cols + ["top_domains", "evidence_ids", "note", "dict_version"] + list(extra)


DOM_COLS = ["rank", "domain", "raw_hosts", "n_keywords", "n_keywords_generic", "party"]


def domain_rows(summary):
    """Ranked domains first, then the card sources (no rank) — written apart so a card never tops the ranking (D8)."""
    return [{"rank": x.get("rank", ""), "domain": x["domain"], "raw_hosts": " | ".join(x["raw_hosts"]), "n_keywords": x["n_keywords"],
             "n_keywords_generic": x.get("n_keywords_generic", ""), "party": x["party"]}
            for x in summary["domains"] + summary.get("card_sources", [])]


def run(observations, d, outdir, mode, run_date, xlsx=False, extra_sheets=()):
    out = pathlib.Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    records = [record(o, d) for o in observations]
    ev = evidence_rows(records, observations, d)
    s = summarize(records, d, mode, run_date)
    s["evidence_rows"] = len(ev)
    rows = keyword_rows(records, d)
    write_csv(out / "aio_keywords.csv", kw_cols(d), rows)
    write_csv(out / "aio_evidence.csv", EV_COLS, ev)
    urls = owned_urls(ev)
    write_csv(out / "aio_owned_urls.csv", URL_COLS, urls)
    write_csv(out / "aio_domains.csv", DOM_COLS, domain_rows(s))
    return records, ev, s, rows, urls


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("diagnose")
    s.add_argument("obs")
    s.add_argument("--dict", required=True)
    s.add_argument("--outdir", default="out")
    s.add_argument("--run-date", default=dt.date.today().isoformat())
    s.add_argument("--xlsx", action="store_true")
    s.add_argument("--lang", choices=["ko", "en", "ja"], default="ko", help="language of the full-text page labels")
    a = ap.parse_args()
    ob = json.loads(pathlib.Path(a.obs).read_text(encoding="utf-8"))
    d = DA.load(a.dict)
    obs = ob["observations"]
    if not any(o["state"] == "aio_present" for o in obs):
        print("empty_data: no AI Overview came back — say so and stop; make no table and no estimate of numbers")
        return 4
    records, ev, summ, rows, urls = run(obs, d, a.outdir, "diagnose", a.run_date)
    summ["returned"] = ob.get("returned")
    summ["merged_space_variants"] = ob.get("merged_space_variants")
    summ["credits"] = ob.get("credits")
    from aio_evidence import fix_items
    summ["fix_items"] = fix_items(records, ev, summ["owner"], comp_names(d))
    out = pathlib.Path(a.outdir)
    (out / "summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1), encoding="utf-8")
    import aio_fulltext as FT
    import summary as SM
    ftp, ft, refs = FT.write_all(out, obs, party_fn(d), lang=a.lang, scope=SM.scope_line(summ, a.lang))
    if a.xlsx:
        import trend
        fl, _, _ = SM.first_lines(summ, a.lang)
        trend.write_first_xlsx(out / "table.xlsx", summ, rows, kw_cols(d), ev, urls, domain_rows(summ), lines=fl,
                               extra=FT.xlsx_sheets(ft, refs), lang=a.lang)
    o = summ["owner"]
    m = summ["by_brand"].get(o, {}).get("mention", {}) if o else {}
    print(f"decision: proceed · AIO {summ['aio_present']} (returned {summ.get('returned')}, merged {summ.get('merged_space_variants')}) · "
          f"owner mention {m.get('n')}/{m.get('d')} · evidence rows {len(ev)} · dates {(summ['collected_min'] or '')[:10]}~{(summ['collected_max'] or '')[:10]}")
    ex = summ["excluded"]
    if any(ex.values()):
        print(f"excluded: off_topic {ex['off_topic']} · other_company {ex['other_company']} — kept in the keyword table, left out of every rate")
    for h in summ["short_alias_hits"]:
        print(f"short_alias: {h['brand']} «{h['alias']}» alone made {h['keywords_only_by_this_alias']} mention(s) · followed by: "
              + " | ".join(h["contexts"][:6]) + " — other companies among them → domain_alias.py apply --add-not-brand, then rerun")
    kt = summ["kw_types"]
    if kt["status"] == "ok":
        print(f"keyword types: generic {kt['generic']} · brand {kt['brand']} (generic rates lead the summary)")
        if kt["generic"] < GENERIC_MIN:
            print(f"generic_short: only {kt['generic']} generic keywords (< {GENERIC_MIN}) — say so in the reply; a wider seed set "
                  f"(more category seeds, same 2 credits) gives more")
    if summ["stale_warning"]:
        print(f"stale_warning: {summ['stale_over_90d']}/{summ['aio_present']} snapshots older than {STALE_DAYS} days")
    print(f"→ {out}/summary.json · aio_keywords.csv · aio_evidence.csv · aio_owned_urls.csv · aio_domains.csv · "
          f"aio_fulltext.csv · aio_references.csv · aio_fulltext.html (whole AI Overview text and references)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
