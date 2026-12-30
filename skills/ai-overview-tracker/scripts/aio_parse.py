#!/usr/bin/env python3
"""aio_parse.py · turns ai_overview and serp responses into one observation format (SKILL.md STEP 2 · Monthly).

One observation per keyword:

    keyword        the registered keyword (first diagnosis: the returned keyword)
    query          the query the snapshot belongs to (original, never rewritten)
    variants       other queries merged into the same keyword (first diagnosis only, spaces removed · D3)
    gl · device    market and device (the stored snapshots are mobile)
    volume         monthly volume from the ai_overview item (None for serp)
    collected_at   when the snapshot was stored (None when there is none)
    state          aio_present · snapshot_no_aio · no_snapshot · error · not_returned (first diagnosis watch filter only)
    units          AIO body units: {"text", "emph", "links": [{"url","text"}], "refs": [reference index], "block"}
    refs           references: {"index","title","source","url","snippet"}
    refs_field     False when the AIO came without a references key (D6) — citations are then unknown, not 0

serp states (checked on real responses 2026-12-28, see references/data-contract.md):
    result not OK, or the call failed            → error
    no collected_at (the key is left out) / null → no_snapshot   (cost 0.1 all the same)
    collected_at + an ai_overview block in data  → aio_present
    collected_at + data []                       → snapshot_no_aio

    python3 aio_parse.py params-aio --seed 장기렌트 --gl kr -o params_aio.json      # limit 300 by default
    python3 aio_parse.py ai-overview part_aio.json --meta meta_aio.json [--watch watchlist.csv] -o obs.json
    python3 aio_parse.py keywords obs.json            # volume · keyword per line, to pick off_topic terms
    python3 aio_parse.py serp-record --keyword K --gl kr --envelope '<json>' [--file serp_1.json] -o rec.json

Standard library only. No MCP call.
"""
import argparse, csv, json, pathlib, re, sys, unicodedata
from urllib.parse import urlparse

STATES = ("aio_present", "snapshot_no_aio", "no_snapshot", "error", "not_returned")
VALID = ("aio_present", "snapshot_no_aio")
AIO_UNIT_COST = 2       # ai_overview · one call, any limit (measured: 30 · 100 on 2026-12-28, 300 on 2026-12-30)   [assumption]
AIO_LIMIT = 300         # first diagnosis sample · the cost does not grow with it, so the sample is wide enough to hold
                        # generic keywords too (a limit of 30 kept 9 generic of 30 in the 2026-12-30 comparison)
SERP_UNIT_COST = 0.1    # serp · one keyword (measured 2026-12-28, also when there is no snapshot)


# ───────────────────────── normalization (shared by every script)
def nfkc(s):
    return unicodedata.normalize("NFKC", str(s or ""))


def norm(s):
    """NFKC · lower case · whitespace removed — the key for alias matching and for merging space variants."""
    return re.sub(r"\s+", "", nfkc(s)).lower()


def raw_host(url):
    try:
        return (urlparse(url or "").netloc or "").lower().split("@")[-1].split(":")[0]
    except ValueError:
        return ""


def host_kind(ref_or_url):
    """(display host, raw host, kind) · kind = site · google_shopping_card · google_maps_card · unknown.

    www. and m. are merged only for display; the raw host is kept (D9). google.com/search?…prds= is a Google Shopping card (D8).
    A reference with no url is a Google Maps place card when its source is 'Google' (the place-card label), else unknown (D7)."""
    if isinstance(ref_or_url, dict):
        url, source = ref_or_url.get("url") or "", ref_or_url.get("source") or ""
    else:
        url, source = ref_or_url or "", ""
    h = raw_host(url)
    if not h:
        return ("google_maps_card", "", "google_maps_card") if source.strip().lower() == "google" else ("unknown", "", "unknown")
    if (h == "google.com" or h.endswith(".google.com")) and "prds=" in url:
        return "google_shopping_card", h, "google_shopping_card"
    d = h
    for pre in ("www.", "m."):
        if d.startswith(pre):
            d = d[len(pre):]
    return d, h, "site"


def domain_match(host, domains):
    """Exact host or a dot-separated subdomain of an approved domain (never a substring)."""
    h = (host or "").lower()
    for d in domains:
        d = d.lower().strip().removeprefix("www.")
        if d and (h == d or h.endswith("." + d)):
            return True
    return False


# ───────────────────────── AIO body
def walk_units(blocks, out=None, parent=None):
    """snippet unit, then each bold/emphasis phrase (emph), then nested list items — in page order (recursive).
    `block` = index of the top-level text block the unit sits in."""
    out = [] if out is None else out
    for bi, b in enumerate(blocks or []):
        top = bi if parent is None else parent
        if b.get("snippet") or b.get("snippet_links"):
            out.append({"text": b.get("snippet") or "", "emph": False, "block": top,
                        "links": [{"url": l.get("url") or "", "text": l.get("text") or ""} for l in b.get("snippet_links") or []],
                        "refs": [i for i in b.get("reference_indexes") or [] if isinstance(i, int)]})
        for e in (b.get("bold") or []) + (b.get("emphasis") or []):
            out.append({"text": e, "emph": True, "block": top, "links": [], "refs": []})
        if b.get("list"):
            walk_units(b["list"], out, top if parent is None else parent)
    return out


def aio_block(data):
    """The ai_overview block of a serp data list / an ai_overview item's data (dict) — None if absent."""
    if isinstance(data, dict):
        return data if (data.get("text_blocks") is not None or data.get("references") is not None
                        or data.get("type") in (None, "ai_overview")) else None
    for b in data or []:
        if isinstance(b, dict) and b.get("type", "ai_overview") == "ai_overview":
            return b
    return None


def body_of(block):
    refs = []
    for n, r in enumerate(block.get("references") or []):
        refs.append({"index": r.get("index", n), "title": r.get("title") or "", "source": r.get("source") or "",
                     "url": r.get("url") or "", "snippet": r.get("snippet") or ""})
    return walk_units(block.get("text_blocks")), refs, "references" in block


def observation(keyword, query, gl, collected_at, state, block=None, volume=None, variants=None, error="", tool="serp",
                device="mobile"):
    o = {"keyword": keyword, "query": query, "variants": variants or [], "gl": gl, "device": device, "volume": volume,
         "collected_at": collected_at, "state": state, "error": error, "tool": tool,
         "units": [], "refs": [], "refs_field": False}
    if block is not None and state == "aio_present":
        o["units"], o["refs"], o["refs_field"] = body_of(block)
        o["blocks"] = block.get("text_blocks") or []   # the AIO body as returned, kept whole for the full-text outputs
    return o


def serp_state(envelope, blocks):
    """State of one serp response · envelope = response body (or its meta) · blocks = data list (downloaded file or inline)."""
    if not isinstance(envelope, dict) or envelope.get("result") not in ("OK", "SUCCESS", None) or envelope.get("_call_failed"):
        return "error"
    if not envelope.get("collected_at"):
        return "no_snapshot"
    return "aio_present" if aio_block(blocks) is not None else "snapshot_no_aio"


def parse_serp(keyword, gl, envelope, blocks=None):
    if blocks is None:
        blocks = envelope.get("data") if isinstance(envelope, dict) else None
    st = serp_state(envelope, blocks)
    err = "" if st != "error" else f"{(envelope or {}).get('result', 'FAILED')} · {(envelope or {}).get('reason', '')}".strip(" ·")
    q = ((envelope or {}).get("request_detail") or {}).get("keyword") or keyword
    return observation(keyword, q, gl, (envelope or {}).get("collected_at") if st != "error" else None, st,
                       aio_block(blocks) if st == "aio_present" else None, error=err, tool="serp",
                       device=((envelope or {}).get("request_detail") or {}).get("device") or "mobile")


def load_items(path):
    """ai_overview download (bare list) or a full envelope ({data: [...]})."""
    o = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    if isinstance(o, dict):
        return o.get("data") or [], o
    return o, {}


def read_watch(path):
    """watchlist.csv → [(keyword, variants list, volume or None, group)]."""
    rows = []
    with open(path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            k = (r.get("keyword") or "").strip()
            if not k:
                continue
            v = (r.get("volume") or "").replace(",", "").strip()
            rows.append({"keyword": k, "variants": [x for x in (r.get("variants") or "").split("|") if x.strip()],
                         "volume": int(float(v)) if v else None, "group": (r.get("group") or "").strip()})
    return rows


def parse_ai_overview(items, gl, watch=None):
    """ai_overview items → observations. Space variants are merged on norm(keyword); the latest collected_at stands for the
    group and the others are kept in `variants` with their dates (D3). With a watch list only its keywords are kept and a
    watched keyword that did not come back is `not_returned` (ai_overview returns only keywords that show an AIO · D2)."""
    groups = {}
    for it in items:
        k = norm(it.get("keyword"))
        groups.setdefault(k, []).append(it)
    obs = []
    for k, its in groups.items():
        its = sorted(its, key=lambda x: x.get("collected_at") or "", reverse=True)
        top = its[0]
        blk = aio_block(top.get("data"))
        o = observation(top.get("keyword"), top.get("keyword"), gl, top.get("collected_at"),
                        "aio_present" if blk is not None else "snapshot_no_aio", blk, volume=top.get("volume"),
                        variants=[{"query": x.get("keyword"), "collected_at": x.get("collected_at"), "volume": x.get("volume")}
                                  for x in its[1:]], tool="ai_overview")
        obs.append(o)
    merged = len(items) - len(obs)
    if watch:
        by = {norm(o["keyword"]): o for o in obs}
        kept = []
        for w in watch:
            o = by.get(norm(w["keyword"]))
            if o:
                o = dict(o, keyword=w["keyword"])
                kept.append(o)
            else:
                kept.append(observation(w["keyword"], w["keyword"], gl, None, "not_returned", volume=w.get("volume"),
                                        tool="ai_overview"))
        obs = kept
    return obs, merged


# ───────────────────────── commands
def cmd_params_aio(a):
    seeds = [s.strip().lower() if re.fullmatch(r"[\x00-\x7f]+", s.strip()) else s.strip() for s in a.seed if s.strip()]
    if not seeds:
        sys.exit("missing_input: give --seed (ask the user once, then stop)")
    p = {"keywords": seeds, "gl": a.gl, "limit": a.limit, "volume_threshold": 10}
    pathlib.Path(a.out).write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"estimate: ai_overview 1 call · limit {a.limit} · {AIO_UNIT_COST} credits (any limit) · keyword_info skipped (volume is in the response)")
    print(f"params → {a.out}")


LIST_CAP = 50   # same cap as the watch list (run_state.MAX_KEYWORDS)


def split_list_text(text):
    """A keyword list written in a sentence or pasted: one per line, or separated by , ; · 、 | tab."""
    parts = re.split(r"[\n\r\t,;·、|，]+", text or "")
    return [p.strip().strip("\"'“”‘’").strip() for p in parts if p.strip().strip("\"'“”‘’").strip()]


def read_list_file(path):
    """CSV/TSV/TXT/XLSX → keywords. A column named keyword / 키워드 / キーワード is used when present, else the first column."""
    p = pathlib.Path(path)
    if p.suffix.lower() in (".xlsx", ".xlsm"):
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
        from xlsx_lite import read_xlsx
        rows = [[str(c or "").strip() for c in r] for r in read_xlsx(str(p))]
    elif p.suffix.lower() in (".csv", ".tsv"):
        with open(p, encoding="utf-8-sig") as f:
            rows = [[c.strip() for c in r] for r in csv.reader(f, delimiter="\t" if p.suffix.lower() == ".tsv" else ",")]
    else:
        return split_list_text(p.read_text(encoding="utf-8-sig"))
    rows = [r for r in rows if any(r)]
    if not rows:
        return []
    head = [h.lower() for h in rows[0]]
    col = next((i for i, h in enumerate(head) if h in ("keyword", "keywords", "키워드", "검색어", "キーワード", "query")), None)
    body = rows[1:] if col is not None else rows
    col = col or 0
    return [r[col] for r in body if len(r) > col and r[col]]


def cmd_list_input(a):
    """Keyword list mode, step 1: the user's list → list.csv (spaces-only duplicates dropped, order kept, cap 50)."""
    raw = []
    for t in a.text:
        raw += split_list_text(t)
    for f in a.file:
        raw += read_list_file(f)
    out, seen, dup = [], set(), 0
    for k in raw:
        k = k.lower() if re.fullmatch(r"[\x00-\x7f]+", k) else k
        if norm(k) in seen:
            dup += 1
            continue
        seen.add(norm(k))
        out.append(k)
    if not out:
        sys.exit("empty_list: no keyword found in the list — ask once for the keywords and stop")
    kept, over = out[:LIST_CAP], out[LIST_CAP:]
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["keyword"])
        w.writerows([[k] for k in kept])
    print(f"list: {len(kept)} keywords (duplicates dropped {dup}) → {a.out}")
    if over:
        ov = pathlib.Path(a.out).with_name("list_over_cap.csv")
        with open(ov, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["keyword"])
            w.writerows([[k] for k in over])
        print(f"over_cap: {len(over)} keywords after the first {LIST_CAP} are not checked now → {ov} "
              f"(say so in the reply; they can be a second list)")
    print(f"estimate: serp {len(kept)} × {SERP_UNIT_COST} = {len(kept) * SERP_UNIT_COST:.1f} credits · no ai_overview call · "
          f"this run is the first diagnosis and the baseline · then each month {len(kept) * SERP_UNIT_COST:.1f}")
    return 0


def cmd_ai_overview(a):
    items, env = load_items(a.file)
    meta = json.loads(pathlib.Path(a.meta).read_text(encoding="utf-8")) if a.meta else {}
    watch = read_watch(a.watch) if a.watch else None
    gl = a.gl or (meta.get("request_detail") or {}).get("gl") or (env.get("request_detail") or {}).get("gl") or ""
    obs, merged = parse_ai_overview(items, gl, watch)
    summary = meta.get("summary") or env.get("summary") or {}
    out = {"schema": "aio-obs/v1", "tool": "ai_overview", "gl": gl, "returned": len(items), "merged_space_variants": merged,
           "aio_count": summary.get("aio_count"), "total_keywords": summary.get("total_keywords"),
           "credits": (meta.get("cost_detail") or env.get("cost_detail") or {}).get("total_cost"), "observations": obs}
    pathlib.Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    n = sum(1 for o in obs if o["state"] == "aio_present")
    print(f"observations {len(obs)} · aio_present {n} · merged space variants {merged} · not_returned "
          f"{sum(1 for o in obs if o['state'] == 'not_returned')} → {a.out}")
    if not items:
        print("empty_data: ai_overview returned no AI Overview for this seed — say so; make no table and no estimate")
        return 4
    return 0


def cmd_keywords(a):
    """Every returned keyword, one per line (volume · keyword) — read it once to pick the off_topic terms (STEP 2b)."""
    obs = json.loads(pathlib.Path(a.obs).read_text(encoding="utf-8"))["observations"]
    for o in obs:
        if o.get("state") == "aio_present":
            print(f"{o.get('volume') if o.get('volume') is not None else '-'}\t{o['keyword']}")
    print(f"keywords: {sum(1 for o in obs if o.get('state') == 'aio_present')} with an AI Overview")


def cmd_serp_record(a):
    env = json.loads(a.envelope) if a.envelope else {}
    if a.envelope_file:
        env = json.loads(pathlib.Path(a.envelope_file).read_text(encoding="utf-8"))
    blocks = None
    if a.file:
        blocks, inner = load_items(a.file)
        if inner and not env:
            env = inner
    o = parse_serp(a.keyword, a.gl, env, blocks)
    pathlib.Path(a.out).write_text(json.dumps(o, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{a.keyword}: {o['state']} · collected_at {o['collected_at']} → {a.out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("params-aio")
    s.add_argument("--seed", action="append", required=True)
    s.add_argument("--gl", default="kr", choices=["kr", "jp", "us"])
    s.add_argument("--limit", type=int, default=AIO_LIMIT)
    s.add_argument("-o", "--out", required=True)
    s = sub.add_parser("list-input")
    s.add_argument("--text", action="append", default=[], help="keywords written in the message or pasted")
    s.add_argument("--file", action="append", default=[], help="CSV · TSV · TXT · XLSX")
    s.add_argument("-o", "--out", default="list.csv")
    s = sub.add_parser("ai-overview")
    s.add_argument("file")
    s.add_argument("--meta")
    s.add_argument("--watch")
    s.add_argument("--gl")
    s.add_argument("-o", "--out", required=True)
    s = sub.add_parser("keywords")
    s.add_argument("obs")
    s = sub.add_parser("serp-record")
    s.add_argument("--keyword", required=True)
    s.add_argument("--gl", required=True)
    s.add_argument("--envelope")
    s.add_argument("--envelope-file")
    s.add_argument("--file")
    s.add_argument("-o", "--out", required=True)
    a = ap.parse_args()
    return {"params-aio": cmd_params_aio, "list-input": cmd_list_input, "ai-overview": cmd_ai_overview,
            "serp-record": cmd_serp_record, "keywords": cmd_keywords}[a.cmd](a) or 0


if __name__ == "__main__":
    sys.exit(main())
