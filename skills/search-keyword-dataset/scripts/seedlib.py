"""Seed spellings shared by status.py, seeds_r3.py (the plan) and say.py (the tables show exactly what will be sent).

Scope vs. collection: `seed` / `seed_aliases` is the SCOPE the user asked for (마그네슘 영양제). People rarely type
the category noun, so collection may go wider: `head` holds the core word(s) people actually search with
(마그네슘 · magnesium). When `head` is set, R1 also sends the head spellings, R1 context call sends
`scope.context_seeds` (head + need / concern words), and R3 sends "<brand> <head>" instead of "<brand> <seed>".
Whether a widely collected keyword belongs to the scope is decided by classify.py (`scope`), not by the seed.
"""
import re


def head_words(T):
    """The core words used in queries (lower case). Empty when the run has no `head` (seed-only collection)."""
    return [h.lower() for h in (T.get("head") or []) if str(h).strip()]


def r1_seeds(T):
    """R1 = every spelling of the scope (seed_aliases) + every spelling of the head word (max 100)."""
    al = [a.lower() for a in (T.get("seed_aliases") or [T.get("seed", "")]) if str(a).strip()]
    return list(dict.fromkeys(al + head_words(T)))[:100]


def ctx_seeds(T):
    """R1 context call: head + need / concern words written by the model in scope.context_seeds (max 100)."""
    return list(dict.fromkeys(s.lower() for s in (T.get("scope") or {}).get("context_seeds", []) if str(s).strip()))[:100]


def model_seeds(m, md):
    """Seeds for one product line: its seed_terms, else its aliases; 1-2 character codes, bare numbers and need_maker
    lines get the brand's first two spellings in front (bmw x1, ビーエム x1)."""
    pres = [x.lower() for x in m["aliases"][:2]]
    seeds = [t.lower() for t in md.get("seed_terms", [])]
    for a in ([] if seeds else md["aliases"]):
        a = a.lower()
        if re.fullmatch(r"[a-z0-9\-]{1,2}|[0-9]+", a) or md.get("need_maker"):
            seeds += [f"{p} {a}" for p in pres]
        else:
            seeds.append(a)
    return list(dict.fromkeys(seeds))


def brand_seeds(m, T):
    """Seeds for one brand: "<brand> <category word>" for its first three spellings (キュレル 化粧水, curel 化粧水).
    With `head`, the category word is each head word (나우푸드 마그네슘, now foods magnesium); latin brand spellings
    also get the latin head words. Without `head`, it is the seed."""
    words = head_words(T) or [T.get("seed", "").lower()]
    out = []
    picks = m["aliases"][:3]
    if words != [T.get("seed", "").lower()] and not any(re.search(r"[a-z]", x.lower()) for x in picks):
        picks += [x for x in m["aliases"] if re.search(r"[a-z]", x.lower())][:1]  # one latin spelling for the latin head
    for a in picks:
        a = a.lower().replace("\\b", "")
        latin = re.search(r"[a-z]", a) is not None
        for w in words:
            if latin or not re.fullmatch(r"[a-z0-9 \-]+", w):  # hangul / kana brand: only non-latin head words
                out.append(f"{a} {w}")
    return list(dict.fromkeys(out))
