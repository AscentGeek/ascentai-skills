#!/usr/bin/env python3
"""Save an MCP response delivered as response_format="download_url".

usage: fetch.py <run> <out_name.json> <browser_download_url> <sha256> <item_count> --seeds "kw1|kw2|..."
Verifies sha256 and the record count before keeping the file; on a mismatch nothing is saved.
--seeds = the keywords sent in that intent_finder call, exactly (all spellings, English, abbreviations). Required for
r0_ / r1_ / r2_ / r3_ files: they are kept in work/seeds/<out_name.json> and the Query Finder suggestion shows them.
Re-downloading the same URL costs no credits, so on failure just run it again.
"""
import hashlib, json, os, sys, urllib.request

run, name, url, sha, count = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5])
seeds = [x.strip() for x in sys.argv[sys.argv.index("--seeds") + 1].split("|") if x.strip()] if "--seeds" in sys.argv else []
if name[:3] in ("r0_", "r1_", "r2_", "r3_") and not seeds:
    sys.exit(f"STOP {name}: pass --seeds \"kw1|kw2|...\" = the keywords sent in this call, exactly - not saved")
data = urllib.request.urlopen(url, timeout=120).read()
h = hashlib.sha256(data).hexdigest()
items = json.loads(data.decode("utf-8"))
n = len(items["data"] if isinstance(items, dict) and "data" in items else items)
if h != sha or n != count:
    sys.exit(f"MISMATCH {name}: sha {'ok' if h == sha else 'bad'}, items {n} vs {count} - not saved, retry the download")
os.makedirs(os.path.join(run, "data"), exist_ok=True)
open(os.path.join(run, "data", name), "wb").write(data)
if seeds:
    os.makedirs(os.path.join(run, "work", "seeds"), exist_ok=True)
    json.dump(seeds, open(os.path.join(run, "work", "seeds", name), "w", encoding="utf-8"), ensure_ascii=False)
if name.startswith("r1_"):
    tp = os.path.join(run, "curate", "taxonomy.json")
    al = json.load(open(tp, encoding="utf-8")).get("seed_aliases") or [] if os.path.exists(tp) else []
    if al and sorted(a.lower() for a in al) != sorted(x.lower() for x in seeds):
        print(f"NOTE {name}: the keywords sent differ from taxonomy seed_aliases - make seed_aliases the list sent")
if name[:3] in ("r0_", "r1_") and len(seeds) == 1:
    print(f"NOTE {name}: only one seed was sent - the broad keyword call should carry all its spellings, English and "
          f"abbreviations in one call (SKILL.md R1)")
print(f"OK {name}: {n} items{'  << 10,000 (per-call limit)' if n >= 10000 and name.startswith('r') else ''}")
