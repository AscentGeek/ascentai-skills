#!/usr/bin/env python3
"""Where is this run, and what is the next step? Run it first when resuming from a zip.

usage: status.py <run>
Reads only files in the run folder; makes no calls.
Order: R0 -> R1 -> subcategories -> R2 -> brand list confirmed -> R3 -> classify -> 48-month volumes -> excel
"""
import glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aliases import applied, reviewed
from knowledge import checked as knowledge_checked
from seedlib import r1_seeds, ctx_seeds, head_words

run = sys.argv[1]
D, W, Cu = (os.path.join(run, x) for x in ("data", "work", "curate"))
g = lambda p: sorted(glob.glob(os.path.join(D, p)))
meta = json.load(open(os.path.join(run, "run.json"), encoding="utf-8")) if os.path.exists(os.path.join(run, "run.json")) else {}
T = json.load(open(os.path.join(Cu, "taxonomy.json"), encoding="utf-8")) if os.path.exists(os.path.join(Cu, "taxonomy.json")) else None
print(f"run: {run} | input: {meta.get('input', '-')} | seed: {meta.get('seed', T.get('seed') if T else '-')} | gl: {meta.get('gl', T.get('market') if T else '-')} | lang: {meta.get('lang', '-')}")


def nxt(msg):
    print(f"\nNEXT: {msg}")
    sys.exit(0)


if "opened" not in meta.get("said", []):
    nxt("FIRST: write the fixed opening of SKILL.md (0. 最初に) as reply text, then say.py opened <run>")
print(f"R0 files: {len(g('r0_*.json'))} | R1 files: {len(g('r1_*.json'))}")
if not g("r1_*.json") and g("r0_*.json") and meta.get("seed") and not (T and head_words(T)) and \
        str(meta.get("input", "")).strip().lower() == str(meta["seed"]).strip().lower():
    nxt(f"R0 = R1 (the input is the broad keyword): copy the R0 file to data/r1_{meta['seed']}.json (its sent keywords are found through the R0 record), then go on")
if not g("r1_*.json"):
    if not meta.get("gl") or not meta.get("lang"):
        nxt("say.py setup - --need market,lang (only what the user has not said), write gl / lang in run.json")
    if "intro" not in meta.get("said", []):
        nxt("R0 (SKILL.md) + probe.py, then say.py intro <run> --input ... --options \"recommended|...\" and wait; write the chosen seed in run.json")
    al = [a for a in (T.get("seed_aliases") or []) if str(a).strip()] if T else []
    if not applied(run, "seed"):
        nxt("BEFORE R1: aliases.py suggest <run> seed, keep only names people really use for the starting keyword "
            "(abbreviations, nicknames, other languages), curate/alias_seed.json, aliases.py apply <run> seed")
    if T and not head_words(T) and T.get("input_type") in ("ingredient", "scoped"):
        nxt("BEFORE R1: the scope keyword is rarely typed as a whole - write taxonomy `head` (the core word(s) people search with, "
            "all spellings) and `scope` (taxonomy-guide 'scope'), then R1")
    al = r1_seeds(T) if T else al
    nxt(f"R1 - intent_finder with keywords = seed_aliases + head ({' | '.join(al)}), then fetch.py ... --seeds \"{'|'.join(al)}\"")
if T and ctx_seeds(T) and not g("r1_ctx_*.json"):
    cs = ctx_seeds(T)
    nxt(f"R1 context call - intent_finder with keywords = scope.context_seeds ({len(cs)}: {' | '.join(cs[:12])}{' ...' if len(cs) > 12 else ''}), "
        f"save as data/r1_ctx_<seed>.json with fetch.py ... --seeds \"{'|'.join(cs)}\"")
if g("r1_*.json") and not reviewed(run, "seed"):
    nxt("AFTER R1: aliases.py review <run> seed, put off-topic names under \"rejected\", aliases.py reject <run> seed")
if T and T.get("subcategories") and not applied(run, "sub"):
    nxt("BEFORE the subcategory stop: aliases.py suggest <run> sub, keep only names people really use (+ nicknames, "
        "other languages), curate/alias_sub.json, aliases.py apply <run> sub")
if not T or not T.get("subcategories"):
    nxt("write curate/taxonomy.json subcategories from R1 tails (taxonomy-guide)")
r2 = g("r2_*.json")
if not r2 and "subcats" not in meta.get("said", []):
    nxt("STOP NOW - run say.py subcats <run> --lang <kr|jp|us> and write only its REPLY TEXT as your reply (never build "
        "the subcategory table yourself); wait for the user; apply the answer (no second showing), then R2")
print(f"subcategories: {len(T['subcategories'])} | R2 files: {len(r2)}")
if len(r2) < len(T["subcategories"]):
    nxt(f"R2 - {len(T['subcategories']) - len(r2)} subcategories not yet called (one call each, file r2_NN_<label>.json)")
if len(r2) >= len(T["subcategories"]) and not reviewed(run, "sub"):
    nxt("AFTER R2: aliases.py review <run> sub, put off-topic names under \"rejected\", aliases.py reject <run> sub")
if not applied(run, "brand"):
    nxt("BEFORE the brand stop: aliases.py suggest <run> brand, keep only names people really use (+ nicknames, "
        "other languages), curate/alias_brand.json, aliases.py apply <run> brand")
conf = meta.get("brands_confirmed", False)
print(f"brand list confirmed by user: {conf} | makers {len(T.get('makers', []))}")
if not conf:
    nxt("STOP NOW - run say.py brands <run> --lang <kr|jp|us> and write only its REPLY TEXT as your reply. Never build "
        "the brand / product line table yourself (no script of your own, no summary). Wait for the user; apply the answer "
        "(import files first), say.py brands again only if files changed the list, else set \"brands_confirmed\": true")
plan_p = os.path.join(W, "r3_plan.json")
if not os.path.exists(plan_p):
    nxt("merge.py + classify.py, then seeds_r3.py <run> to plan R3")
plan = json.load(open(plan_p, encoding="utf-8"))
done3 = {os.path.basename(f) for f in g("r3_*.json")}
left3 = [p for p in plan if p["file"] not in done3]
print(f"R3: {len(plan) - len(left3)}/{len(plan)} calls done")
capped = []
for p_ in plan:
    f = os.path.join(D, p_["file"])
    if os.path.exists(f) and len(json.load(open(f, encoding="utf-8"))) >= 10000 and len(p_["models"]) > 1:
        stem = p_["file"][:5]  # r3_NN
        if not glob.glob(os.path.join(D, stem + "[a-z]_*.json")):
            capped.append(p_["file"])
if capped:
    nxt(f"R3 - {capped[0]} returned 10,000 (per-call limit): split its models in halves (r3_NNa_*, r3_NNb_*), down to one model per call")
if left3:
    nxt(f"R3 - call intent_finder with work/r3_plan.json entry '{left3[0]['file']}' ({len(left3)} left)")
if not reviewed(run, "brand"):
    nxt("AFTER R3: aliases.py review <run> brand, put off-topic names under \"rejected\", aliases.py reject <run> brand")
if not knowledge_checked(run):
    nxt("AFTER R3: knowledge.py check <run> (drops brands / lines that no keyword holds), then classify.py")
kp, cp = os.path.join(W, "keywords.json"), os.path.join(W, "classified.json")
newest = max((os.path.getmtime(f) for f in g("r*.json")), default=0)
if not os.path.exists(cp) or not os.path.exists(kp) or newest > os.path.getmtime(kp) or os.path.getmtime(kp) > os.path.getmtime(cp):
    nxt("merge.py + classify.py (fix taxonomy with the leftover-words list)")
print("collection R0~R3 complete")
if "collected" not in meta.get("said", []):
    nxt("checks (SKILL.md 分類の検査), then say.py collected <run> (stops only for new Query Finder lines)")
kw = json.load(open(os.path.join(W, "keywords.json"), encoding="utf-8")) if os.path.exists(os.path.join(W, "keywords.json")) else []
req = set()
for f in glob.glob(os.path.join(W, "batch_*.json")):
    req |= set(json.load(open(f, encoding="utf-8")))
import re as _re, unicodedata as _ud
_n = lambda k: _re.sub(r"\s+", " ", _ud.normalize("NFKC", str(k or "")).lower()).strip()
qf = set()  # keywords whose monthly volume came with a Query Finder file: not sent to keyword_info
for f in glob.glob(os.path.join(run, "data", "qfvol_*.json")):
    qf |= {_n(k) for k in json.load(open(f, encoding="utf-8")).get("vol", {})}
names = [x["kw"] for x in kw] if kw and isinstance(kw[0], dict) else list(kw)
if names and os.path.exists(cp):  # excluded keywords get no volume
    _ex = {r["kw"] for r in json.load(open(cp, encoding="utf-8"))["rows"] if r.get("excluded")}
    names = [k for k in names if k not in _ex]
left = len([k for k in names if k not in req and _n(k) not in qf])
said = meta.get("said", [])
print(f"keywords: {len(kw)} | requested from keyword_info: {len(req)} | left: {left}")
if left and "vol_ask" not in said:
    nxt("classify.py -> build_xlsx.py (no volume yet - do NOT run vol.py parse now) -> recalc.py -> fix_outline.py "
        "--run <run> --lang <kr|jp|us>: present that file with the text it prints, then go on to vol.py next")
if left:
    nxt(f"48-month volume - vol.py next <run> 1000 ({left} keywords left, about {-(-left // 1000)} calls; no stops until the Excel)")
nxt("vol.py parse -> classify.py -> build_xlsx.py -> recalc.py -> fix_outline.py --run <run> --lang <kr|jp|us>: "
    "present that file with the text it prints - nothing else")
