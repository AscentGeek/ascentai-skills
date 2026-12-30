#!/usr/bin/env python3
"""aio_evidence.py · the evidence table (aio_evidence.csv) and the "what to fix first" lines that point at it.

Every mention and citation the tables count gets one evidence row, so a reader can open the sentence and the source that
made the call:

    evidence_id   E001 … in keyword-table order, then brand order, mentions before citations
    keyword · collected_at · brand · party (owned · competitor)
    kind          mention · citation · body_link
    matched_alias the counted term that hit (mentions)
    context       the body unit around the hit, 80 characters each side (mentions) / the unit that links the URL
    link_type     reference (the unit's reference_indexes point at a source) · snippet_link (a link inside the unit)
                  · same_screen (the response does not tie the sentence to a source — "a source on the same screen")
    source_title · url · host

Owned URL sheet: url · n_keywords · keywords · status (observed on a first diagnosis; kept · gained · lost monthly).
Imported by aio_check.py and aio_diff.py; no command line of its own except `fix-lines` for a finished table.
"""
import csv, json, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from aio_parse import nfkc, norm, host_kind, domain_match  # noqa: E402

CTX = 80
EV_COLS = ["evidence_id", "keyword", "collected_at", "brand", "party", "kind", "matched_alias", "context", "link_type",
           "source_title", "url", "host"]
URL_COLS = ["url", "host", "n_keywords", "keywords", "status"]


def latin_short(term):
    return re.fullmatch(r"[a-z0-9]{2,3}", norm(term)) is not None


def find_in_text(text, term):
    """Position (start, end) of term in text, ignoring spaces and case after NFKC; whole word for 2–3 letter Latin terms."""
    t = nfkc(text).lower()
    n = norm(term)
    if not n:
        return None
    if latin_short(term):
        m = re.search(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])", t)
        return (m.start(), m.end()) if m else None
    # map a space-free search back to positions in the spaced text
    idx = [i for i, ch in enumerate(t) if not ch.isspace()]
    flat = "".join(t[i] for i in idx)
    p = flat.find(n)
    if p < 0:
        return None
    return idx[p], idx[p + len(n) - 1] + 1


def context(text, span):
    s, e = span
    a, b = max(0, s - CTX), min(len(text), e + CTX)
    return ("…" if a > 0 else "") + text[a:b].replace("\n", " ") + ("…" if b < len(text) else "")


def ref_by_index(o, i):
    for r in o.get("refs") or []:
        if r.get("index") == i:
            return r
    refs = o.get("refs") or []
    return refs[i] if isinstance(i, int) and 0 <= i < len(refs) else None


def mention_evidence(o, brand, party, terms):
    """First unit that carries a counted term (page order). Falls back to the whole body when the hit spans two units."""
    for u in o.get("units") or []:
        for t in terms:
            sp = find_in_text(u["text"], t)
            if sp:
                row = {"keyword": o["keyword"], "collected_at": o.get("collected_at") or "", "brand": brand, "party": party,
                       "kind": "mention", "matched_alias": t, "context": context(nfkc(u["text"]), sp)}
                if u.get("refs"):
                    r = ref_by_index(o, u["refs"][0])
                    if r:
                        d, raw, _ = host_kind(r)
                        return dict(row, link_type="reference", source_title=r.get("title", ""), url=r.get("url", ""), host=d)
                if u.get("links"):
                    l = u["links"][0]
                    d, raw, _ = host_kind(l.get("url"))
                    return dict(row, link_type="snippet_link", source_title=l.get("text", ""), url=l.get("url", ""), host=d)
                return dict(row, link_type="same_screen", source_title="", url="", host="")
    body = " ".join(u["text"] for u in o.get("units") or [])
    for t in terms:
        sp = find_in_text(body, t)
        if sp:
            return {"keyword": o["keyword"], "collected_at": o.get("collected_at") or "", "brand": brand, "party": party,
                    "kind": "mention", "matched_alias": t, "context": context(nfkc(body), sp), "link_type": "same_screen",
                    "source_title": "", "url": "", "host": ""}
    return None


def citation_evidence(o, brand, party, domains):
    """One row per cited URL of the brand's approved domains: references first, then body links not already listed."""
    rows, seen = [], set()
    for r in o.get("refs") or []:
        d, raw, kind = host_kind(r)
        if kind == "site" and domain_match(raw, domains) and r.get("url") not in seen:
            seen.add(r.get("url"))
            unit = next((u for u in o.get("units") or [] if r.get("index") in (u.get("refs") or [])), None)
            rows.append({"keyword": o["keyword"], "collected_at": o.get("collected_at") or "", "brand": brand, "party": party,
                         "kind": "citation", "matched_alias": "", "context": context(nfkc(unit["text"]), (0, 0))[:2 * CTX] if unit else "",
                         "link_type": "reference", "source_title": r.get("title", ""), "url": r.get("url", ""), "host": d})
    for u in o.get("units") or []:
        for l in u.get("links") or []:
            d, raw, kind = host_kind(l.get("url"))
            if kind == "site" and domain_match(raw, domains) and l.get("url") not in seen:
                seen.add(l.get("url"))
                rows.append({"keyword": o["keyword"], "collected_at": o.get("collected_at") or "", "brand": brand, "party": party,
                             "kind": "body_link", "matched_alias": "", "context": context(nfkc(u["text"]), (0, 0))[:2 * CTX],
                             "link_type": "snippet_link", "source_title": l.get("text", ""), "url": l.get("url", ""), "host": d})
    return rows


def number(rows, start=1):
    for i, r in enumerate(rows, start):
        r["evidence_id"] = f"E{i:03d}"
    return rows


def write_csv(p, cols, rows):
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})


def owned_urls(evidence, prev_urls=None):
    """Owned URL sheet from evidence rows (citation + body_link). prev_urls = {url: [keywords]} of the previous valid run."""
    by = {}
    for e in evidence:
        if e["party"] == "owned" and e["kind"] in ("citation", "body_link"):
            x = by.setdefault(e["url"], {"url": e["url"], "host": e["host"], "keywords": set()})
            x["keywords"].add(e["keyword"])
    rows = []
    for u, x in by.items():
        st = "observed" if prev_urls is None else ("kept" if u in prev_urls else "gained")
        rows.append({"url": u, "host": x["host"], "n_keywords": len(x["keywords"]), "keywords": " | ".join(sorted(x["keywords"])),
                     "status": st})
    for u, kws in (prev_urls or {}).items():
        if u not in by:
            rows.append({"url": u, "host": host_kind(u)[0], "n_keywords": len(kws), "keywords": " | ".join(sorted(kws)),
                         "status": "lost"})
    rows.sort(key=lambda r: (r["status"] != "lost", -int(r["n_keywords"]), r["url"]))
    return rows


def fix_items(records, evidence, owner, competitors, lost_urls=(), top=2):
    """'What to fix first' — up to `top` items, each tied to evidence rows (codes; summary.py words them):
    1. an owned URL that lost its citation (monthly)  2. generic keywords (no brand name in the keyword) where only competitors
    are mentioned (highest volume first)."""
    items = []
    for u in list(lost_urls)[:top]:
        items.append({"type": "owned_url_lost", "url": u["url"], "keywords": u["keywords"], "evidence_ids": u.get("evidence_ids", "")})
    ev_by = {}
    for e in evidence:
        ev_by.setdefault((e["keyword"], e["brand"], e["kind"]), []).append(e["evidence_id"])
    cand = []
    for r in records:
        if r.get("state") != "aio_present" or r["flags"].get(f"mention:{owner}"):
            continue
        if r.get("kw_type") == "brand":   # a competitor's own name search naming only that competitor is no gap to fix
            continue
        comps = [c for c in competitors if r["flags"].get(f"mention:{c}")]
        if not comps:
            continue
        first_third = next((h for h in r.get("ref_hosts_ordered", []) if h["party"] in ("third_party", "unclassified")), None)
        ids = [i for c in comps for i in ev_by.get((r["keyword"], c, "mention"), [])]
        cand.append({"type": "competitor_only", "keyword": r["keyword"], "volume": r.get("volume") or 0, "competitors": comps,
                     "top_third_party": first_third["host"] if first_third else "",
                     "top_party": first_third["party"] if first_third else "", "evidence_ids": " ".join(ids)})
    cand.sort(key=lambda x: -(x["volume"] or 0))
    items += cand[: max(0, top - len(items))]
    return items


if __name__ == "__main__":
    print(__doc__)
