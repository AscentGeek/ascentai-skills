#!/usr/bin/env python3
"""domain_alias.py · the brand and domain dictionary (aio_dict.json), its versions, and the one confirmation screen.

Why a dictionary with versions: a monthly number moves when the dictionary moves — adding the owner's second domain alone
turns a body-link rate of 3.3% into 6.7% on the same screens (real case, plan D16). So every change raises `version`, is
written to the history, and aio_diff.py recomputes both sides with the same dictionary (or stops that comparison).

Rules
- A brand's **name** counts from the start (the user named it). Its **aliases** count unless they are risky (D5):
  2 characters or fewer after NFKC (e.g. "별빛" also hits 별빛마트 · 별빛카드), the same spelling in two brands, or a
  generic word (the seed and words given with --generic). Risky aliases are `held` — not counted until the user confirms
  them on the confirmation screen. 2–3 letter Latin aliases are matched as whole words only (aio_check.py).
- A domain counts as owned only when it is approved: the exact host or a dot-separated subdomain of it. A reference whose
  title carries the brand is never proof of ownership (third-party articles and place cards carry it too) (D4).
- Short names (≤ 3 characters, e.g. "KB", "삼성", "비락") count only as a word of their own (aio_evidence.find_in_text), and
  never inside a `not_brands` phrase — another company that shares the name: a group affiliate ("KB국민카드", "KB차차차")
  or a same-name company ("(주)비락"). Keywords holding such a phrase are `other_company`; keywords matching `off_topic`
  terms (toys, recipes, restaurant names a seed expansion pulled in) are `off_topic`. Both stay in the keyword table and
  are left out of every rate.
- No competitor domain at all → "top competitor citation" is withheld and non-owned hosts are `unclassified`.
- A named competitor's **official** domain (its own registrable domain, e.g. example-moon.com — never a lookalike such as
  moon-direct.kr) is counted by default with `--competitor-domain-default` and recorded as `assumed`, so an unattended run
  (schedule · API · no one to answer the screen) still reports competitor citations. It is listed on the confirmation screen
  to keep or drop (`apply --drop-competitor-domain`); `--competitor-domain` (given or approved by the user) is not marked.

    python3 domain_alias.py init --owner 별빛렌터카 --owner-alias 별빛렌트 --domain example-rent.com \
        --competitor "달빛렌터카=달빛렌트" --competitor-domain "달빛렌터카=example-moon.com" --generic 장기렌트 -o aio_dict.json
    python3 domain_alias.py screen --dict aio_dict.json --obs obs.json --keywords out/aio_keywords.csv -o out/confirm_screen.json
    python3 domain_alias.py apply --dict aio_dict.json --approve-domain example-rent.kr --confirm-alias 별빛 \
        --reason "user confirmed on the screen" --store <folder>        # → aio_dict_v2.json + dict_history_v2.csv

Every value written is an English code (owned · competitor · held · active · short · duplicate · generic · title_match …).
"""
import argparse, csv, datetime as dt, json, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from aio_parse import norm, host_kind, domain_match  # noqa: E402

SCHEMA = "aio-dict/v1"
MAX_OWNED_ALIASES = 10        # the AI Optimizer's brand/product input cap — same cap here
MIN_STEM = 5                  # a host label sharing ≥5 leading letters with an owned domain's name is an owned-domain candidate
PLATFORMS = ("blog.naver.com", "naver.com", "youtube.com", "instagram.com", "facebook.com", "namu.wiki", "wikipedia.org",
             "tistory.com", "x.com", "twitter.com", "reddit.com", "tiktok.com", "brunch.co.kr", "daum.net", "kakao.com",
             "amazon.com", "amazon.co.jp", "rakuten.co.jp", "coupang.com", "yelp.com", "quora.com", "medium.com",
             "note.com", "ameblo.jp", "linkedin.com", "pinterest.com")
SUFFIX = {"com", "net", "org", "kr", "jp", "us", "co", "or", "ne", "go", "ac", "io", "ai", "biz", "info", "app", "shop", "www", "m"}


def today():
    return dt.date.today().isoformat()


def risky(alias, other_aliases, generic):
    c = norm(alias)
    if len(c) <= 2:
        return "short"
    if c in other_aliases:
        return "duplicate"
    if c in generic:
        return "generic"
    return ""


def parse_brand_arg(s):
    if "=" in s:
        name, al = s.split("=", 1)
        return name.strip(), [x.strip() for x in re.split(r"[,;]", al) if x.strip()]
    return s.strip(), []


def build(owner, owner_aliases, domains, competitors, comp_domains, generic, not_brands=(), confirmed=(), off_topic=()):
    if not owner:
        sys.exit("missing_input: --owner is required (category mode: use --no-owner)")
    brands = [{"name": owner, "party": "owned", "aliases": owner_aliases[:MAX_OWNED_ALIASES],
               "domains": [d.lower().removeprefix("www.").strip("/") for d in domains]}]
    for name, al in competitors:
        brands.append({"name": name, "party": "competitor", "aliases": al, "domains": comp_domains.get(name, [])})
    names = [norm(b["name"]) for b in brands]
    if len(set(names)) != len(names):
        sys.exit("bad_input: the same brand name twice")
    gen = {norm(g) for g in generic if g}
    conf = {norm(c) for c in confirmed}
    seen = {}
    for b in brands:
        for t in [b["name"]] + b["aliases"]:
            seen.setdefault(norm(t), set()).add(b["name"])
    for b in brands:
        out = []
        for al in b["aliases"]:
            if norm(al) == norm(b["name"]):
                continue
            others = {k for k, owners in seen.items() if owners - {b["name"]}}
            why = risky(al, others, gen)
            out.append({"alias": al, "status": "active" if (not why or norm(al) in conf) else "held", "reason": why})
        b["aliases"] = out
    return {"schema": SCHEMA, "version": 1, "date": today(), "owner": owner, "brands": brands,
            "generic_words": sorted(gen), "not_brands": list(not_brands), "off_topic": list(off_topic),
            "history": [{"version": 1, "date": today(), "change": "created", "reason": "registration"}]}


def load(path):
    d = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    if d.get("schema") != SCHEMA:
        sys.exit(f"bad_dict: {path} is not an aio_dict.json")
    return d


def latest_dict(store):
    """aio_dict.json (v1) or the highest aio_dict_vN.json in a storage folder."""
    store = pathlib.Path(store)
    best, bv = None, -1
    for p in store.glob("aio_dict*.json"):
        m = re.fullmatch(r"aio_dict(?:_v(\d+))?\.json", p.name)
        if m:
            v = int(m.group(1) or 1)
            if v > bv:
                best, bv = p, v
    return best


def brand_terms(d):
    """[(brand, party, [counted terms])] — the name plus active aliases (held ones are left out)."""
    return [(b["name"], b["party"], [b["name"]] + [a["alias"] for a in b["aliases"] if a["status"] == "active"]) for b in d["brands"]]


def held_aliases(d):
    return [(b["name"], a["alias"], a["reason"]) for b in d["brands"] for a in b["aliases"] if a["status"] == "held"]


def owned_domains(d):
    return [x for b in d["brands"] if b["party"] == "owned" for x in b["domains"]]


def competitor_domains(d):
    return {b["name"]: b["domains"] for b in d["brands"] if b["party"] == "competitor"}


def assumed_competitor_domains(d):
    """{competitor: [official domains counted by default, not yet confirmed by the user]}"""
    return {b["name"]: list(b.get("domains_assumed") or []) for b in d["brands"] if b["party"] == "competitor" and b.get("domains_assumed")}


def stem_of(domain):
    labels = [x for x in re.split(r"[.\-]", domain.lower()) if x and x not in SUFFIX]
    return max(labels, key=len) if labels else ""


def common_prefix(a, b):
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def is_platform(host):
    return any(host == p or host.endswith("." + p) for p in PLATFORMS)


def candidates(d, observations):
    """Owned-domain candidates (D4) and competitor-domain candidates, with the keywords they appear on.
    reason: stem (a host label shares ≥5 leading letters with an owned domain's name) · title_match (the brand is in the
    reference title or source — shown for review, never approved by itself)."""
    owned = owned_domains(d)
    stems = [s for s in (stem_of(x) for x in owned) if len(s) >= MIN_STEM]
    terms = brand_terms(d)
    out = {}
    for o in observations:
        if o.get("state") != "aio_present":
            continue
        for r in o.get("refs") or []:
            disp, raw, kind = host_kind(r)
            if kind != "site" or is_platform(disp):
                continue
            title = norm(r.get("title", "") + " " + r.get("source", ""))
            for name, party, ts in terms:
                if party == "owned" and domain_match(raw, owned):
                    continue
                if party == "competitor" and domain_match(raw, d and competitor_domains(d).get(name, [])):
                    continue
                why = ""
                if party == "owned" and any(common_prefix(lab, s) >= MIN_STEM for lab in re.split(r"[.\-]", disp) for s in stems):
                    why = "stem"
                elif any(norm(t) in title for t in ts):
                    why = "title_match"
                if why:
                    k = (name, disp)
                    c = out.setdefault(k, {"brand": name, "party": party, "host": disp, "raw_hosts": set(), "reason": why,
                                           "keywords": set()})
                    c["raw_hosts"].add(raw)
                    c["keywords"].add(o["keyword"])
                    if why == "stem":
                        c["reason"] = "stem"
    rows = []
    for c in out.values():
        rows.append(dict(c, raw_hosts=sorted(c["raw_hosts"]), keywords=sorted(c["keywords"]), n_keywords=len(c["keywords"])))
    rows.sort(key=lambda r: (r["party"] != "owned", r["reason"] != "stem", -r["n_keywords"], r["host"]))
    return rows


def read_csv(p):
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def screen(d, observations, keyword_rows, top=30, list_mode=False, exclude=()):
    """The one confirmation screen: four sections, with the default used when the user does not answer."""
    cands = candidates(d, observations)
    owner = d["owner"]
    comp = [b["name"] for b in d["brands"] if b["party"] == "competitor"]
    ex = {norm(k) for k in exclude}
    rows = [r for r in keyword_rows if r.get("state") == "aio_present" and norm(r["keyword"]) not in ex
            and r.get("kw_type") not in ("off_topic", "other_company")]
    if list_mode:   # keyword list mode: the watch list is the user's list, every keyword, in its order (no volume)
        rows = [r for r in keyword_rows if norm(r["keyword"]) not in ex]

    def vol(r):
        try:
            return float(r.get("volume") or 0)
        except ValueError:
            return 0.0

    def flag(r, col):
        return r.get(col) == "1"
    picked, why = [], {}
    for r in sorted(rows, key=lambda r: -vol(r)):
        reasons = []
        if flag(r, f"mention:{owner}"):
            reasons.append("owner_mentioned")
        if not flag(r, f"mention:{owner}") and any(flag(r, f"mention:{c}") for c in comp):
            reasons.append("competitor_only")
        reasons.append("in_user_list" if list_mode else "volume_rank")
        why[r["keyword"]] = reasons
    # order: competitor-only and owner-mentioned first within volume order is not wanted — keep volume order, top N
    order = rows if list_mode else sorted(rows, key=lambda r: -vol(r))
    for r in order[:top if not list_mode else 50]:
        picked.append({"keyword": r["keyword"], "volume": r.get("volume"), "variants": r.get("variants", ""),
                       "reasons": why[r["keyword"]]})
    return {
        "schema": "aio-confirm/v1", "owner": owner,
        "owned_domain_candidates": [c for c in cands if c["party"] == "owned"],
        "held_aliases": [{"brand": b, "alias": a, "reason": r} for b, a, r in held_aliases(d)],
        "not_brands": list(d.get("not_brands") or []), "off_topic": list(d.get("off_topic") or []),
        "excluded_keywords": {t: [r["keyword"] for r in keyword_rows if r.get("kw_type") == t]
                              for t in ("off_topic", "other_company")},
        "watch_candidates": picked, "watch_candidates_total": len(rows),
        "watch_source": "user_list" if list_mode else ("seed_new_keywords" if ex else "seed_top_by_volume"),
        "competitor_domain_candidates": [c for c in cands if c["party"] == "competitor"],
        "competitor_domains_given": {k: g for k, v in competitor_domains(d).items()
                                     if (g := [x for x in v if x not in assumed_competitor_domains(d).get(k, [])])},
        "competitor_domains_assumed": assumed_competitor_domains(d),
        "defaults": {"unconfirmed_aliases_and_domains": "not_counted",
                     "watch_list": "the_user_list" if list_mode else (f"list_only_seed_keywords_not_added" if ex else f"top_{top}_by_volume")},
    }


def cmd_init(a):
    comps = [parse_brand_arg(x) for x in a.competitor]
    cdom = {}
    assumed = {}
    for x in a.competitor_domain:
        n, ds = parse_brand_arg(x)
        cdom.setdefault(n, []).extend(y.lower().removeprefix("www.") for y in ds)
    for x in a.competitor_domain_default:
        n, ds = parse_brand_arg(x)
        for y in (y.lower().removeprefix("www.") for y in ds):
            if y not in cdom.get(n, []):
                cdom.setdefault(n, []).append(y)
                assumed.setdefault(n, []).append(y)
    unknown = [n for n in cdom if n not in {parse_brand_arg(c)[0] for c in a.competitor}]
    if unknown:
        sys.exit(f"bad_input: a competitor domain for a brand not given with --competitor: {', '.join(unknown)}")
    owner = a.owner
    if a.no_owner:
        owner = "(none)"
    d = build(owner, a.owner_alias, a.domain, comps, cdom, a.generic, a.not_brand, a.confirm, a.off_topic)
    if a.no_owner:
        d["brands"][0]["party"] = "none"
        d["category_mode"] = True
    for b in d["brands"]:
        if assumed.get(b["name"]):
            b["domains_assumed"] = assumed[b["name"]]
    pathlib.Path(a.out).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    held = held_aliases(d)
    print(f"dict v1 · brands {len(d['brands'])} · owned domains {len(owned_domains(d))} · held aliases {len(held)} → {a.out}")
    for b, al, r in held:
        print(f"  held: {b} «{al}» ({r}) — not counted until confirmed")
    if not any(competitor_domains(d).values()):
        print("  no competitor domain → competitor citation ranking withheld (unclassified)")
    for n, ds in assumed_competitor_domains(d).items():
        print(f"  assumed: {n} official domain {', '.join(ds)} — counted by default, listed on the confirmation screen")


def cmd_screen(a):
    d = load(a.dict)
    obs = json.loads(pathlib.Path(a.obs).read_text(encoding="utf-8"))["observations"]
    excl = [r["keyword"] for r in read_csv(a.exclude)] if a.exclude else []
    s = screen(d, obs, read_csv(a.keywords), a.top, a.list_mode, excl)
    pathlib.Path(a.out).write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"confirm screen → {a.out} · owned-domain candidates {len(s['owned_domain_candidates'])} · held aliases "
          f"{len(s['held_aliases'])} · watch candidates {len(s['watch_candidates'])}/{s['watch_candidates_total']} · "
          f"competitor-domain candidates {len(s['competitor_domain_candidates'])}")
    print("ask: one message with all four sections; no answer or a partial answer → defaults (unconfirmed not counted, top by volume)")


def cmd_apply(a):
    d = load(a.dict)
    changes = []
    owner_b = next(b for b in d["brands"] if b["party"] in ("owned", "none"))
    for x in a.approve_domain:
        x = x.lower().removeprefix("www.")
        if x not in owner_b["domains"]:
            owner_b["domains"].append(x)
            changes.append(f"owned_domain_added:{x}")
    for x in a.approve_competitor_domain:
        n, ds = parse_brand_arg(x)
        b = next((b for b in d["brands"] if b["name"] == n), None)
        if not b:
            sys.exit(f"bad_input: no brand «{n}»")
        for y in ds:
            y = y.lower().removeprefix("www.")
            if y not in b["domains"]:
                b["domains"].append(y)
                changes.append(f"competitor_domain_added:{n}:{y}")
    for x in a.approve_competitor_domain:   # approving an assumed official domain confirms it
        n, ds = parse_brand_arg(x)
        b = next((b for b in d["brands"] if b["name"] == n), None)
        for y in ds:
            y = y.lower().removeprefix("www.")
            if y in (b.get("domains_assumed") or []):
                b["domains_assumed"].remove(y)
                changes.append(f"competitor_domain_confirmed:{n}:{y}")
    for x in a.drop_competitor_domain:
        n, ds = parse_brand_arg(x)
        b = next((b for b in d["brands"] if b["name"] == n), None)
        if not b:
            sys.exit(f"bad_input: no brand «{n}»")
        for y in ds:
            y = y.lower().removeprefix("www.")
            if y in b["domains"]:
                b["domains"].remove(y)
                if y in (b.get("domains_assumed") or []):
                    b["domains_assumed"].remove(y)
                changes.append(f"competitor_domain_removed:{n}:{y}")
    for x in a.add_not_brand:
        if x not in d.setdefault("not_brands", []):
            d["not_brands"].append(x)
            changes.append(f"not_brand_added:{x}")
    for x in a.add_off_topic:
        if x not in d.setdefault("off_topic", []):
            d["off_topic"].append(x)
            changes.append(f"off_topic_added:{x}")
    for al in a.confirm_alias:
        for b in d["brands"]:
            for e in b["aliases"]:
                if norm(e["alias"]) == norm(al) and e["status"] != "active":
                    e["status"] = "active"
                    changes.append(f"alias_confirmed:{b['name']}:{e['alias']}")
    for al in a.drop_alias:
        for b in d["brands"]:
            n0 = len(b["aliases"])
            b["aliases"] = [e for e in b["aliases"] if norm(e["alias"]) != norm(al)]
            if len(b["aliases"]) != n0:
                changes.append(f"alias_removed:{b['name']}:{al}")
    for x in a.add_alias:
        n, als = parse_brand_arg(x)
        b = next((b for b in d["brands"] if b["name"] == n), None)
        if not b:
            sys.exit(f"bad_input: no brand «{n}»")
        others = {norm(t) for bb in d["brands"] if bb is not b for t in [bb["name"]] + [e["alias"] for e in bb["aliases"]]}
        for al in als:
            why = risky(al, others, set(d.get("generic_words", [])))
            st = "active" if (not why or norm(al) in {norm(c) for c in a.confirm_alias}) else "held"
            b["aliases"].append({"alias": al, "status": st, "reason": why})
            changes.append(f"alias_added:{n}:{al}:{st}")
    for x in a.add_competitor:
        n, als = parse_brand_arg(x)
        d["brands"].append({"name": n, "party": "competitor", "aliases": [{"alias": y, "status": "active", "reason": ""} for y in als],
                            "domains": []})
        changes.append(f"competitor_added:{n}")
    if not changes:
        print("no_change: the dictionary is the same — version kept")
        return 0
    d["version"] += 1
    d["date"] = a.date or today()
    d["history"].append({"version": d["version"], "date": d["date"], "change": "; ".join(changes), "reason": a.reason or ""})
    store = pathlib.Path(a.store) if a.store else pathlib.Path(a.dict).parent
    out = pathlib.Path(a.out) if a.out else store / f"aio_dict_v{d['version']}.json"
    out.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    hist = store / f"dict_history_v{d['version']}.csv"
    with open(hist, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["version", "date", "change", "reason"])
        for h in d["history"]:
            w.writerow([h["version"], h["date"], h["change"], h["reason"]])
    print(f"dict v{d['version']} · {len(changes)} change(s) → {out}")
    print(f"upload: {out} {hist}")
    print("note: the next monthly comparison recomputes the previous side with this dictionary (dict_recomputed); "
          "differences caused by the dictionary are not alerts")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init")
    s.add_argument("--owner")
    s.add_argument("--no-owner", action="store_true", help="category mode: no owner brand")
    s.add_argument("--owner-alias", action="append", default=[])
    s.add_argument("--domain", action="append", default=[])
    s.add_argument("--competitor", action="append", default=[], help='"NAME=alias1,alias2"')
    s.add_argument("--competitor-domain", action="append", default=[], help='"NAME=domain1,domain2" (given or approved by the user)')
    s.add_argument("--competitor-domain-default", action="append", default=[],
                   help='"NAME=official-domain" — the competitor\'s own official domain, counted by default and marked assumed')
    s.add_argument("--generic", action="append", default=[], help="generic words (the seed, category words)")
    s.add_argument("--not-brand", action="append", default=[],
                   help="a phrase that is another company (a group affiliate «KB국민카드», a same-name company «(주)비락») — "
                        "a hit inside it is not a mention, a keyword holding it is other_company")
    s.add_argument("--off-topic", action="append", default=[],
                   help="a term (or 're:<regex>') marking keywords unrelated to the question — left out of every rate")
    s.add_argument("--confirm", action="append", default=[], help="aliases the user already confirmed")
    s.add_argument("-o", "--out", required=True)
    s = sub.add_parser("screen")
    s.add_argument("--dict", required=True)
    s.add_argument("--obs", required=True)
    s.add_argument("--keywords", required=True)
    s.add_argument("--top", type=int, default=30)
    s.add_argument("--list-mode", action="store_true", help="keyword list mode: the watch section is the user's list itself")
    s.add_argument("--exclude", help="list.csv — keywords already in the user's list (seed + list: the seed only proposes new ones)")
    s.add_argument("-o", "--out", required=True)
    s = sub.add_parser("apply")
    s.add_argument("--dict", required=True)
    s.add_argument("--approve-domain", action="append", default=[])
    s.add_argument("--approve-competitor-domain", action="append", default=[])
    s.add_argument("--drop-competitor-domain", action="append", default=[], help='"NAME=domain" — stop counting it')
    s.add_argument("--add-not-brand", action="append", default=[])
    s.add_argument("--add-off-topic", action="append", default=[])
    s.add_argument("--confirm-alias", action="append", default=[])
    s.add_argument("--drop-alias", action="append", default=[])
    s.add_argument("--add-alias", action="append", default=[], help='"BRAND=alias1,alias2"')
    s.add_argument("--add-competitor", action="append", default=[], help='"NAME=alias1,alias2"')
    s.add_argument("--reason")
    s.add_argument("--date")
    s.add_argument("--store")
    s.add_argument("-o", "--out")
    a = ap.parse_args()
    if a.cmd == "init" and not a.owner and not a.no_owner:
        sys.exit("missing_input: --owner (or --no-owner for category mode)")
    return {"init": cmd_init, "screen": cmd_screen, "apply": cmd_apply}[a.cmd](a) or 0


if __name__ == "__main__":
    sys.exit(main())
