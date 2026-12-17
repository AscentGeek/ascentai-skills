"""급상승 목록에서 풀과 맞는 이슈 후보 고르기.

순서
  1) 합치기  — 목록 전체를 같은 이슈끼리 묶는다(union-find). 규칙은 config.merge.
  2) 맞추기  — 묶음마다 검색어·묶인 검색어를 풀 키워드와 비교해 단계(level)를 매긴다.
  3) 거르기  — 잡음 패턴은 버리고, 약한 카테고리(스포츠 등)뿐인 묶음은 한 단계 낮춘다.
  4) 판정    — level >= keep_min_level 이면 keep, 그 아래로 근거가 있으면 needs_judgement.

level
  3   급상승 검색어가 풀 키워드(또는 그 별칭)와 같다
  2   급상승 검색어가 풀 키워드를 품는다 / 묶인 검색어가 풀 키워드와 같거나 품는다
  1.5 급상승·묶인 검색어(두 단어 이상)가 풀 키워드 안에 들어 있다  ('ai 에이전트' ⊂ 'ai 에이전트 사용법')
  1   급상승 검색어의 뜻 있는 낱말이 풀 키워드 낱말과 겹친다

모든 근거는 reasons 에 문장으로 남긴다. 판정이 애매한 것은 에이전트가 decisions 로 정한다.
"""
import datetime as dt
import re

from .pool import group_rank
from .text import bucket_label, compact, meaningful, slug, tokens


# ---------- 시간 ----------
def _ts(s):
    if not s:
        return None
    try:
        t = dt.datetime.fromisoformat(s)
    except ValueError:
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=dt.timezone(dt.timedelta(hours=9)))
    return t


def _within(a, b, hours):
    ta, tb = _ts(a), _ts(b)
    if ta is None or tb is None:
        return True
    return abs((ta - tb).total_seconds()) <= hours * 3600


# ---------- 1) 합치기 ----------
class _UF:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, i):
        while self.p[i] != i:
            self.p[i] = self.p[self.p[i]]
            i = self.p[i]
        return i

    def union(self, a, b):
        a, b = self.find(a), self.find(b)
        if a != b:
            self.p[max(a, b)] = min(a, b)


def cluster(items, rules, aliases=()):
    """items → [[index...], ...]. 같은 묶음 안에서는 검색 수 큰 순."""
    m = rules["merge"]
    common = set(compact(w) for w in rules["common_words"])
    uf = _UF(len(items))
    by_c = {}
    for i, it in enumerate(items):
        by_c.setdefault(compact(it["keyword"]), []).append(i)
    if m.get("same_text", True):
        for idx in by_c.values():
            for j in idx[1:]:
                uf.union(idx[0], j)
    if m.get("keyword_in_related", True):
        # 한쪽만 가리키면 합치지 않는다: '하늘 ai' 의 묶인 검색어에 '카카오' 가 있어도
        # '카카오' 급상승은 따로 뜬 이슈다. 서로 가리킬 때만 합친다.
        rel_c = [set(compact(q) for q in it["related"]) for it in items]
        for i, it in enumerate(items):
            for q in rel_c[i]:
                for j in by_c.get(q, []):
                    if j != i and compact(it["keyword"]) in rel_c[j] \
                            and _within(it["start"], items[j]["start"], m["hours_window"]):
                        uf.union(i, j)
    if m.get("token_superset", True):
        toks = [set(compact(t) for t in tokens(it["keyword"])) for it in items]
        singles = {}
        for i, ts in enumerate(toks):
            if len(ts) == 1:
                (t,) = ts
                if meaningful(t, common, rules["min_hangul"], rules["min_latin"]):
                    singles.setdefault(t, []).append(i)
        for i, ts in enumerate(toks):
            if len(ts) < 2:
                continue
            for t in ts:
                for j in singles.get(t, []):
                    if _within(items[i]["start"], items[j]["start"], m["hours_window"]):
                        uf.union(i, j)
    for group in aliases or ():
        idx = [j for a in group for j in by_c.get(compact(a), [])]
        for j in idx[1:]:
            uf.union(idx[0], j)
    groups = {}
    for i in range(len(items)):
        groups.setdefault(uf.find(i), []).append(i)
    out = []
    for idx in groups.values():
        idx.sort(key=lambda j: (-(items[j]["volume"] or 0), j))
        out.append(idx)
    out.sort(key=lambda g: g[0])
    return out


# ---------- 2) 맞추기 ----------
def contains_words(text_toks, word_toks):
    """낱말 경계를 지켜 품는지. 글자만 겹치는 것은 안 친다.

    - 낱말 순서 그대로 이어서 들어 있으면 품음 ('연금 개혁' ⊇ '연금', '부산 kcc 이지스' ⊇ 'kcc')
    - 한 낱말짜리 한글 세 글자 이상은 낱말 앞부분이어도 품음 ('에이닷올' ⊇ '에이닷', '클로드듀엣' ⊇ '클로드')
    - 그 밖(라틴 문자·한글 두 글자)은 낱말 안에 숨은 것을 안 친다
      ('seoul airport' ⊉ 'irp', '셀트리온' ⊉ '트리', '토스트' ⊉ '토스', '조명우' ⊉ '조명', '연예대상' ⊉ '대상')
    """
    n = len(word_toks)
    if not n or n > len(text_toks):
        return False
    for i in range(len(text_toks) - n + 1):
        if text_toks[i:i + n] == word_toks:
            return True
    if n == 1:
        w = word_toks[0]
        if len(w) >= 3 and all("\uac00" <= ch <= "\ud7a3" for ch in w):
            return any(t.startswith(w) for t in text_toks)
    return False



def _pool_index(pool, rules):
    common = set(compact(w) for w in rules["common_words"])
    out = []
    for p in pool:
        for text in [p["keyword"]] + list(p.get("aliases") or []):
            toks = [compact(t) for t in tokens(text)]
            mean = [t for t in toks if meaningful(t, common, rules["min_hangul"], rules["min_latin"])]
            specific = bool(mean) or len(toks) >= 2
            out.append({"p": p, "text": text, "c": compact(text), "toks": set(toks), "seq": toks, "mean": set(mean),
                        "specific": specific})
    return out, common


def match_texts(texts, pidx, common, rules):
    """texts: [(kind, text)] kind 는 'kw'(급상승 검색어) 또는 'rel'(묶인 검색어).
    돌려줌: (level, [근거 dict])"""
    hits = []
    for kind, text in texts:
        tc = compact(text)
        if not tc:
            continue
        ttoks = [compact(t) for t in tokens(text)]
        tmean = set(t for t in ttoks if meaningful(t, common, rules["min_hangul"], rules["min_latin"]))
        where = "급상승 검색어" if kind == "kw" else "묶인 검색어"
        for e in pidx:
            pc = e["c"]
            lvl, why = 0, ""
            what = "지켜볼 목록의 말" if e["p"].get("watch") else "풀 키워드"
            if tc == pc:
                lvl = 3 if kind == "kw" else 2
                why = "%s '%s'가 %s '%s'와 같음" % (where, text, what, e["text"])
            elif e["specific"] and len(pc) >= 2 and contains_words(ttoks, e["seq"]):
                lvl = 2
                why = "%s '%s'가 %s '%s'를 품음" % (where, text, what, e["text"])
            elif len(ttoks) >= 2 and tmean and contains_words(e["seq"], ttoks):
                lvl = 1.5
                why = "%s '%s'가 %s '%s' 안에 있음" % (where, text, what, e["text"])
            elif kind == "kw" and tmean & e["mean"]:
                lvl = 1
                why = "급상승 검색어 '%s'의 낱말 %s이(가) 풀 키워드 '%s'와 겹침" % (
                    text, ", ".join("'%s'" % t for t in sorted(tmean & e["mean"])), e["text"])
            if lvl:
                hits.append({"level": lvl, "why": why, "pool": e["p"]["keyword"], "group": e["p"]["group"],
                             "category": e["p"].get("category", ""), "brand": e["p"].get("brand", "")})
    if not hits:
        return 0, []
    hits.sort(key=lambda h: (-h["level"], group_rank(h["group"])))
    return hits[0]["level"], hits


# ---------- 3·4) 거르기 · 판정 ----------
def _is_noise(text, rules):
    n = rules["noise"]
    if compact(text) in set(compact(k) for k in n.get("keywords", [])):
        return "잡음 목록에 있음"
    for pat in n.get("patterns", []):
        if re.search(pat, text, flags=re.I):
            return "잡음 패턴 '%s'" % pat
    return ""


def _script(s):
    return "hangul" if any("\uac00" <= ch <= "\ud7a3" for ch in s) else "other"


def _member(it):
    return {"keyword": it["keyword"], "volume": it["volume"], "bucket": it["bucket"], "growth": it["growth"],
            "start": it["start"], "end": it["end"], "active": it["active"], "related": it["related"],
            "category_ids": it["category_ids"]}


FIELD_GROUP = "같은 분야"


def tier_of(group):
    """페이지의 두 층: 우리 이슈 / 함께 볼 만한 이슈(경쟁·카테고리·같은 분야 등)."""
    return "우리" if group == "우리" else "함께 볼 만한"


def _anchor(members, related, known, common, rules, own_rows=frozenset()):
    """구글이 묶음의 대표 검색어를 바꾸는 일이 있다 (12/17: '뮤즈' 묶음의 대표가 '폴스타'로 바뀜, 묶인 검색어에는
    '뮤즈ai'·'메타뮤즈' 그대로). 대표 이름이 아는 이름(지난 이슈·별칭·우리/경쟁 풀 키워드·지켜볼 말)이 아니고
    합친 검색어나 묶인 검색어가 아는 이름과 겹치면, 그 아는 이름으로 이슈를 잇는다.
    own_rows: 이번 목록에서 따로 묶음을 가진 검색어. 이은 이름이나 겹친 말이 따로 줄이 있으면 그 줄이 그 이슈라서
    잇지 않는다 (같은 이름의 이슈가 둘 생기는 것을 막는다).
    돌려줌: None 또는 {"name", "kind", "via"(겹친 말), "prior"(지난 이슈 dict 또는 None)}"""
    main_c = compact(members[0]["keyword"])
    if main_c in known:
        return None
    mine = set(compact(it["keyword"]) for it in members)

    def ok(k, via):
        return not ((compact(k["name"]) in own_rows and compact(k["name"]) not in mine) or
                    (compact(via) in own_rows and compact(via) not in mine))
    for it in members[1:]:
        k = known.get(compact(it["keyword"]))
        if k and ok(k, it["keyword"]):
            return dict(k, via=it["keyword"])
    # 묶인 검색어로 잇는 것은 지난 이슈·별칭뿐이다. 풀·지켜볼 말까지 쓰면 '롯데온'(묶인 검색어 '풀무원')이
    # 경쟁사 이름으로 바뀌는 식의 오류가 난다.
    for q in related:
        k = known.get(compact(q))
        if k and k["kind"] in ("prior", "alias") and ok(k, q):
            return dict(k, via=q)
    # 낱말로 품는 경우: '뮤즈 ai' ⊇ 지난 이슈 이름 '뮤즈'. 뜻 있는 이름만 (한 글자·흔한 말 제외)
    best = None
    for q in related:
        qt = [compact(t) for t in tokens(q)]
        for kc, k in known.items():
            if k["kind"] not in ("prior", "alias") or not k.get("toks"):
                continue
            if not all(meaningful(t, common, rules["min_hangul"], rules["min_latin"]) for t in k["toks"]):
                continue
            if contains_words(qt, k["toks"]) and ok(k, q) and (best is None or k["rank"] < best["rank"]):
                best = dict(k, via=q)
    return best


def select(gt, pool, rules, aliases=(), decisions=None, prior=None, exclude=(), field=None, watch=()):
    """prior: 지난 기록 마지막 주의 이슈 목록. 거기 있던 이슈는 판정을 다시 묻지 않고 남긴다.
    exclude: 빼는 말(브랜드 이름이 다른 뜻으로 쓰일 때). 검색어·묶인 검색어에 들어 있으면 버린다.
    field: {"name", "gt_categories"} 고객 분야. 풀과 안 겹쳐도 구글 분류가 같으면 약한 후보(판정 대기).
    watch: 지켜볼 목록의 말. 풀처럼 맞춰 보고, 급상승에 줄이 있으면 같은 실행에서 이슈 후보가 된다."""
    items = gt["items"]
    ex_words = [(w if isinstance(w, str) else w.get("word", "")) for w in exclude or []]
    ex_words = [(w, compact(w)) for w in ex_words if compact(w)]
    field = field or {}
    field_cats = set(int(c) for c in field.get("gt_categories") or [])
    fcfg = rules.get("field", {})
    field_cands = []
    prior_c = {}
    for pi in prior or []:
        for q in [pi.get("name")] + list(pi.get("merged") or []):
            if q:
                prior_c[compact(q)] = pi
    decisions = decisions or {}
    aliases = [list(a) for a in (aliases or [])] + [list(a) for a in decisions.get("aliases", [])]
    groups = cluster(items, rules, aliases)
    watch_terms = [(w["term"] if isinstance(w, dict) else w) for w in watch or []]
    watch_terms = [w for w in watch_terms if w and w.strip()]
    pool_plus = list(pool) + [{"keyword": w, "group": "지켜봄", "aliases": [], "watch": True, "origin": "지켜볼 목록"}
                              for w in watch_terms]
    pidx, common = _pool_index(pool_plus, rules)
    # 아는 이름: 지난 이슈(이름·합친 검색어) > 별칭 > 지켜볼 말 > 우리·경쟁 풀 키워드
    known = {}

    def _know(text, name, kind, rank, prior_issue=None):
        c = compact(text)
        if c and (c not in known or known[c]["rank"] > rank):
            known[c] = {"name": name, "kind": kind, "rank": rank, "prior": prior_issue,
                        "toks": [compact(t) for t in tokens(name)]}
    for pi in prior or []:
        for q in [pi.get("name")] + list(pi.get("merged") or []):
            if q:
                _know(q, pi.get("name"), "prior", 0, pi)
    for g in aliases:
        canon = next((known[compact(x)]["name"] for x in g if compact(x) in known), g[0])
        for x in g:
            _know(x, canon, "alias", 1, next((known[compact(y)]["prior"] for y in g if compact(y) in known), None))
    for w in watch_terms:
        _know(w, w, "watch", 2)
    for p in pool:
        if p.get("group") in ("우리", "경쟁"):
            _know(p["keyword"], p["keyword"], "pool", 3)
    keep_min = rules.get("keep_min_level", 2)
    weak_cats = set(rules["noise"].get("weak_categories", []))
    force_keep = set(compact(x) for x in decisions.get("keep", []))
    force_drop = set(compact(x) for x in decisions.get("drop", []))
    group_over = {compact(k): v for k, v in (decisions.get("group") or {}).items()}

    own_rows = frozenset(compact(items[j]["keyword"]) for g in groups for j in g)
    cands, noise, start_index = [], [], {}
    unmatched = []  # 풀과 안 겹친 묶음 (새 이름 후보 · 실행 자료 칸에서 다시 본다)
    for g in groups:
        members = [items[j] for j in g]
        main = members[0]
        for it in members:
            start_index.setdefault(it["start"], []).append(main["keyword"])
        texts = [("kw", it["keyword"]) for it in members]
        texts += [("rel", q) for it in members for q in it["related"]]
        level, hits = match_texts(texts, pidx, common, rules)
        names_c = set(compact(it["keyword"]) for it in members)
        forced = bool(names_c & force_keep)
        cats = set(c for it in members for c in it["category_ids"])
        if ex_words and not forced:
            blob = " ".join(compact(t) for _, t in texts)
            hit = next((w for w, wc in ex_words if wc in blob), None)
            if hit:
                if level:
                    noise.append({"keyword": main["keyword"], "why": "빼는 말 '%s'" % hit, "level": level})
                continue
        field_hit = False
        if not level and not forced:
            unmatched.append(members)
            if not (field_cats and cats & field_cats) or (main["volume"] or 0) < fcfg.get("min_volume", 0) \
                    or _is_noise(main["keyword"], rules):
                continue
            field_hit = True
            hits = [{"level": 0.5, "group": FIELD_GROUP, "category": field.get("name", ""), "brand": "", "pool": "",
                     "why": "풀과 겹치지 않지만 구글 분류가 고객 분야(%s)와 같음" % (field.get("name") or
                                                                    ",".join(map(str, sorted(cats & field_cats))))}]
            level = 0.5
        reasons = []
        seen = set()
        for h in hits:
            if h["why"] not in seen:
                seen.add(h["why"])
                reasons.append(h["why"])
        status = "keep" if level >= keep_min else "needs_judgement"
        nz = _is_noise(main["keyword"], rules) if level < 3 else ""
        if nz and not forced:
            noise.append({"keyword": main["keyword"], "why": nz, "level": level})
            continue
        if cats and cats <= weak_cats and level < 3 and not forced and not field_hit:
            if status == "keep":
                status = "needs_judgement"
                reasons.append("카테고리가 스포츠·엔터테인먼트·정치뿐이라 한 단계 낮춤")
            else:
                noise.append({"keyword": main["keyword"], "why": "약한 카테고리뿐이고 근거도 약함", "level": level})
                continue
        related = []
        for it in members:
            for q in [it["keyword"]] + it["related"]:
                if q not in related and q != main["keyword"]:
                    related.append(q)
        anchor = _anchor(members, related, known, common, rules, own_rows)
        if anchor:
            names_c = names_c | {compact(anchor["name"])}
            if compact(anchor["name"]) in force_drop:
                noise.append({"keyword": main["keyword"], "why": "에이전트 판정으로 뺌 (decisions.drop, '%s')" % anchor["name"],
                              "level": level})
                continue
            if compact(anchor["name"]) in force_keep:
                forced = True
        was = next((prior_c[n] for n in names_c if n in prior_c), None) or (anchor or {}).get("prior")
        if was and status == "needs_judgement" and not forced and not (names_c & force_drop):
            status = "keep"
            reasons.append("지난 기록에서 이슈로 남긴 것 (%s · %s)" % (was.get("group") or "-", was.get("verdict") or "-"))
            if compact(main["keyword"]) not in group_over and was.get("group"):
                group_over[compact(main["keyword"])] = was["group"]
        if anchor and anchor.get("prior") and anchor["prior"].get("group") and compact(main["keyword"]) not in group_over:
            group_over[compact(main["keyword"])] = anchor["prior"]["group"]
        if forced:
            status = "keep"
            reasons.append("에이전트 판정으로 남김 (decisions.keep)")
        if names_c & force_drop:
            noise.append({"keyword": main["keyword"], "why": "에이전트 판정으로 뺌 (decisions.drop)", "level": level})
            continue
        top = hits[0] if hits else {"group": "지켜봄", "category": "", "brand": "", "pool": ""}
        group = group_over.get(compact(main["keyword"]), group_over.get(compact((anchor or {}).get("name", "")), top["group"]))
        name, extra = main["keyword"], {}
        if anchor:
            name = anchor["name"]
            extra = {"google_name": main["keyword"],
                     "seed_terms": [t for t in [anchor["via"], anchor["name"]] if t and compact(t) != compact(main["keyword"])]}
            reasons.append("구글 묶음 이름은 '%s' — %s '%s'가 %s '%s'와 겹쳐 그 이름으로 이음" % (
                main["keyword"], "합친·묶인 검색어", anchor["via"],
                {"prior": "지난 이슈", "alias": "별칭", "watch": "지켜볼 말", "pool": "풀 키워드"}[anchor["kind"]], anchor["name"]))
        (field_cands if field_hit and status != "keep" else cands).append(dict({
            "id": slug(name), "name": name, "status": status, "level": level,
            "group": group, "tier": tier_of(group), "category": top.get("category", ""), "brand": top.get("brand", ""),
            "matched_pool": sorted(set(h["pool"] for h in hits if h["level"] == level and h["pool"])),
            "reasons": reasons[:8],
            "merged": [it["keyword"] for it in members],
            "volume": main["volume"], "bucket": bucket_label(main["volume"]), "growth": main["growth"],
            "start": main["start"], "end": main["end"], "active": main["active"],
            "category_ids": sorted(cats), "related": related,
            "members": [_member(it) for it in members],
        }, **extra))
    # 새 이름 후보: 이슈로 잡힌 묶음(이번 주 후보 + 지난 기록)의 묶인 검색어에 있던 말이 따로 급상승 줄로
    # 올라오면 판정 대기로 올린다 (예: '뮤즈' 묶음의 '네이버 버드' 가 다음 날 따로 뜸). 풀에 없는 경쟁 이름을 잡는 길.
    rel_src = {}
    for c in cands + field_cands:
        for q in c["related"]:
            rel_src.setdefault(compact(q), c["name"])
    for pi in prior or []:
        for q in list(pi.get("related") or []):
            rel_src.setdefault(compact(q), pi.get("name"))
    have = set(compact(x) for c in cands + field_cands for x in c["merged"])
    nm = rules.get("new_names", {})
    new_cands = []
    for members in unmatched:
        main = members[0]
        kc = compact(main["keyword"])
        src = rel_src.get(kc)
        if not src or kc in have or (main["volume"] or 0) < nm.get("min_volume", 200):
            continue
        if not any(meaningful(t, common, rules["min_hangul"], rules["min_latin"]) for t in tokens(main["keyword"])):
            continue
        if _is_noise(main["keyword"], rules) or (compact(main["keyword"]) in force_drop):
            continue
        related = []
        for it in members:
            for q in [it["keyword"]] + it["related"]:
                if q not in related and q != main["keyword"]:
                    related.append(q)
        status = "keep" if (set(compact(it["keyword"]) for it in members) & force_keep) else "needs_judgement"
        group = group_over.get(kc, "지켜봄")
        new_cands.append({
            "id": slug(main["keyword"]), "name": main["keyword"], "status": status, "level": 0.5,
            "group": group, "tier": tier_of(group), "category": "", "brand": "", "matched_pool": [],
            "reasons": ["새 이름 후보: 이슈 '%s'의 묶인 검색어에 있던 말이 따로 급상승에 오름 (풀에 없음)" % src],
            "merged": [it["keyword"] for it in members], "volume": main["volume"], "bucket": bucket_label(main["volume"]),
            "growth": main["growth"], "start": main["start"], "end": main["end"], "active": main["active"],
            "category_ids": sorted(set(c for it in members for c in it["category_ids"])), "related": related,
            "members": [_member(it) for it in members], "new_name": True})
    new_cands.sort(key=lambda c: -(c["volume"] or 0))
    cands += new_cands[:nm.get("max", 8)]
    # 같은 분야 후보는 검색 수 큰 순으로 상한까지만 (나머지는 dropped 에 이유와 함께)
    field_cands.sort(key=lambda c: -(c["volume"] or 0))
    cap = fcfg.get("max", 12)
    cands += field_cands[:cap]
    for c in field_cands[cap:]:
        noise.append({"keyword": c["name"], "why": "같은 분야 후보 상한(%d) 밖" % cap, "level": 0.5})
    if decisions.get("drop_pending"):  # 에이전트가 볼 것을 다 보고 남은 판정 대기를 닫는다
        for c in [c for c in cands if c["status"] == "needs_judgement"]:
            cands.remove(c)
            noise.append({"keyword": c["name"], "why": "판정 대기로 남아 뺌 (decisions.drop_pending)", "level": c["level"]})
    # 같은 시각에 시작한 다른 검색어 → 합칠지 에이전트가 본다 (뮤즈 / muse)
    # 시작 시각만 같으면 우연이 많다(10분 단위). 글자 체계가 다를 때(한글↔라틴, 번역·음역 후보)
    # 그리고 둘 다 카테고리가 있으면 하나 이상 겹칠 때만 제안한다.
    cand_names = set(c["name"] for c in cands)
    by_name = {it["keyword"]: it for it in items}
    for c in cands:
        sugg = []
        for it in c["members"]:
            for other in start_index.get(it["start"], []):
                if other in cand_names or other in c["merged"] or other in sugg:
                    continue
                o = by_name.get(other) or {}
                if _script(other) == _script(it["keyword"]):
                    continue
                if it["category_ids"] and o.get("category_ids") and not set(it["category_ids"]) & set(o["category_ids"]):
                    continue
                sugg.append(other)
        c["possible_same"] = [{"keyword": s, "why": "시작 시각이 같음 (%s)" % c["start"]} for s in sugg[:5]]
        if c["possible_same"]:
            c["reasons"].append("같은 시각에 시작한 검색어가 있음: " + ", ".join(s["keyword"] for s in c["possible_same"]))
    cands.sort(key=lambda c: (c["status"] != "keep", -c["level"], group_rank(c["group"]), -(c["volume"] or 0)))
    return {
        "captured_at": gt["captured_at"], "geo": gt["geo"], "gt_total": gt["count"],
        "has_growth": gt.get("has_growth", True), "pool_size": len(pool),
        "rules_version": rules.get("version", 1), "aliases": aliases,
        "field": field, "exclude": [w for w, _ in ex_words],
        "counts": {"keep": sum(c["status"] == "keep" for c in cands),
                   "needs_judgement": sum(c["status"] == "needs_judgement" for c in cands),
                   "dropped": len(noise)},
        "candidates": cands, "dropped": noise,
        "unmatched_top": [{"keyword": m[0]["keyword"], "bucket": m[0]["bucket"], "volume": m[0]["volume"],
                           "start": m[0]["start"], "active": m[0]["active"],
                           "category_ids": sorted(set(c for it in m for c in it["category_ids"]))}
                          for m in sorted(unmatched, key=lambda m: -(m[0]["volume"] or 0))
                          if set(c for it in m for c in it["category_ids"]) & (field_cats | set(rules.get("seen", {}).get("extra_categories", [18])))
                          ][:rules.get("seen", {}).get("unmatched_max", 40)],
    }
