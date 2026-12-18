"""주간 이슈 페이지 만들기.

숫자는 전부 여기서 raw 파일로 계산한다. 사람이 쓰던 글(판정·한 줄 설명·할 일·다음 주에 볼 것)은
notes.json 에서 받는다. notes 글에는 숫자를 직접 쓰지 않고 {자리표시}로 쓴다 — 아래 context().

입력
  gt      이번 주 급상승 목록 (fetch 결과)
  notes   에이전트가 쓴 판정·글 (references/notes.md)
  state   지난 기록 (state-extract 결과, 첫 주면 없음)
  raw     trend_finder 결과가 있는 폴더 (notes.issues[].tf 또는 tf_<id>.json)
  선택    ki(keyword_info) · pf(path_finder) · ref(다른 나라 급상승)
  (시간별 관심도는 뺐다: 구글 트렌드 탐색 화면은 robots.txt 가 자동 접근을 막는다. 페이지는 급상승 시작·끝 막대를 쓴다)
출력
  page.html · data.json · state.json(새 기록)
"""
import collections
import copy
import datetime as dt
import json
import os
import re
import urllib.parse

from . import archive as archmod
from . import daily as dailymod
from . import diff as diffmod
from . import state as statemod
from .gt import load as load_gt
from .text import bucket_label, compact, slug

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEMPLATE = os.path.join(HERE, "templates", "page.html")
DEFAULTS = os.path.join(HERE, "config", "page_defaults.json")


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def rows_of(o):
    """MCP 응답 봉투가 어떤 모양이든 dict 행 목록을 찾는다."""
    if isinstance(o, list) and o and isinstance(o[0], dict):
        return o
    if isinstance(o, dict):
        for v in o.values():
            r = rows_of(v)
            if r:
                return r
    return []


def domain(u):
    """출처 사이트 이름. 앞머리의 'www.' 와 모바일 'm.' 만 뗀다 ('instagram.com' 가운데의 'm.' 은 그대로)."""
    try:
        host = urllib.parse.urlparse(u).netloc.lower()
    except ValueError:
        return u
    for pre in ("www.", "m."):
        if host.startswith(pre):
            host = host[len(pre):]
    return host


def md(iso):
    m = re.match(r"(\d+)-(\d+)-(\d+)", iso or "")
    return "%d월 %d일" % (int(m.group(2)), int(m.group(3))) if m else (iso or "")


# ---------- 이슈 ----------
def _tf_items(raw_dir, cfg):
    """이슈 기록 파일 읽기.
    tf 없음 → plan 이 정한 이름(tf_<slug(이슈 이름)>.json) · 문자열 → 그 파일 · 목록 → 여러 시드 키워드 결과를 합침
    (같은 검색어·같은 날 기록은 한 번만) · null → 이슈 기록 없이 급상승만으로 본 이슈(경고 안 함).
    돌려줌: (기록 목록 또는 None, 파일 이름 문자열)"""
    if "tf" in cfg and cfg["tf"] is None:
        return [], "-"
    names = cfg.get("tf") or ("tf_%s.json" % slug(cfg["name"]))
    names = names if isinstance(names, list) else [names]
    rows, seen, found = [], set(), []
    for name in names:
        if not name.endswith(".json"):
            name += ".json"
        path = os.path.join(raw_dir, name)
        if not os.path.exists(path):
            continue
        found.append(name)
        for r in rows_of(_load(path)):
            k = (r.get("keyword"), r.get("index_date"))
            if k not in seen:
                seen.add(k)
                rows.append(r)
    label = ", ".join(names)
    return (rows if found else None), label


def make_issue(cfg, gt_by, raw_dir, days, d, exclude_words=()):
    name = cfg["name"]
    iid = cfg.get("id") or slug(name)
    gts = cfg["gt"] if cfg.get("gt") is not None else [name]  # [] = 급상승에서 찾지 않음 (이슈 기록만 있는 이슈)
    rows, seen_ids = [], set()
    for k in gts:  # '클로드 듀엣' · '클로드듀엣' 은 같은 키라 두 번 나온다 → 한 번만
        for r in gt_by.get(compact(k), []):
            if id(r) not in seen_ids:
                seen_ids.add(id(r))
                rows.append(r)
    main = max(rows, key=lambda r: r["volume"] or 0) if rows else None
    related = []
    for r in rows:
        for q in [r["keyword"]] + r["related"]:
            if q not in related and q != name:
                related.append(q)
    tf_all, tf_file = _tf_items(raw_dir, cfg)
    pats = [p.lower() for p in (cfg.get("tf_match") or ([name] + [r["keyword"] for r in rows]))]
    # 이슈별 tf_exclude + 기록의 빼는 말(브랜드 이름이 다른 뜻으로 쓰인 기록: 보험사 이름 ↔ 같은 이름의 e스포츠 팀)
    excl = [x.lower() for x in list(cfg.get("tf_exclude") or []) + list(exclude_words or [])]
    rel = []
    for i in tf_all or []:
        text = (str(i.get("keyword", "")) + " " + str(i.get("topic") or "")).lower()
        if any(p in text for p in pats) and not any(x in text for x in excl):
            rel.append(i)
    by_day = collections.Counter(i.get("index_date") for i in rel)
    top = sorted(rel, key=lambda i: -(i.get("issue_score") or 0))
    links, seen = [], set()
    for i in top:
        for u in i.get("source_links") or []:
            dm = domain(u)
            if dm not in seen and u.startswith("http"):
                seen.add(dm)
                links.append({"url": u, "site": dm})
            if len(links) >= d["links_max"]:
                break
        if len(links) >= d["links_max"]:
            break
    check = cfg.get("check")
    if not check:
        check = []
        for q in [name] + [r["keyword"] for r in rows]:
            if compact(q) not in set(compact(c) for c in check):
                check.append(q)
        check = check[:3]
    return {
        "id": iid, "name": name, "group": cfg.get("group", "지켜봄"), "verdict": cfg.get("verdict", "지켜봄"),
        "tier": cfg.get("tier") or ("우리" if cfg.get("group") == "우리" else "함께 볼 만한"),
        "line": cfg.get("line", ""), "why": cfg.get("why", ""),
        "in_gt": bool(main),
        "google_name": cfg.get("google_name") or (main["keyword"] if main and compact(main["keyword"]) != compact(name) else ""),
        "volume": main["volume"] if main else None, "bucket": main["bucket"] if main else "",
        "growth": main["growth"] if main else None,
        "start": main["start"] if main else "", "end": main["end"] if main else "",
        "active": main["active"] if main else None,
        "merged": [r["keyword"] for r in rows], "related": related[:d["related_max"]],
        "tf_file": tf_file, "tf_loaded": tf_all is not None, "tf_total": len(tf_all or []),
        "tf_count": len(rel), "tf_days": [{"d": x, "n": by_day.get(x, 0)} for x in days],
        "tf_first": min(k for k in by_day if k) if any(by_day) else None,
        "tf_top": [{"kw": i.get("keyword"), "date": i.get("index_date"), "sum": (i.get("summary") or [])[:2]}
                   for i in top[:d["tf_top"]]],
        "tf_kws": [i.get("keyword") for i in top[:d["tf_kws"]]],
        "links": links, "check": check,
        "_tf_all": tf_all or [],
    }


# ---------- 우리 이슈의 검색어 묶기 · 출처 ----------
def intents_of(items, intents):
    out, used = [], set()
    for it in intents:
        keys = [k.lower() for k in it["keys"]]
        hit = [i["keyword"] for i in items if any(k in i["keyword"].lower() for k in keys) and i["keyword"] not in used]
        used.update(hit)
        out.append({"name": it["name"], "n": len(hit), "ex": hit[:5]})
    rest = [i["keyword"] for i in items if i["keyword"] not in used]
    out.append({"name": "그 밖", "n": len(rest), "ex": rest[:5]})
    return out


def sites_of(items, own_domains, top_n):
    c = collections.Counter()
    for i in items:
        for dm in {domain(u) for u in i.get("source_links") or []}:
            c[dm] += 1
    own = sum(1 for i in items if any(any(o in u for o in own_domains) for u in i.get("source_links") or [])) \
        if own_domains else None
    return [{"site": s, "n": n} for s, n in c.most_common(top_n)], own


# ---------- 월 자료 ----------
def base_from_ki(ki_rows, kws, demo_kw):
    ki = {i["keyword"]: i for i in ki_rows}
    months = sorted({x["month"] for r in ki_rows for x in r.get("monthly_volume") or [] if x.get("total") is not None})
    if not months:
        return None, [], None
    bm = months[-1]
    y, m = int(bm[:4]), int(bm[5:7])
    prev_m = "%04d-%02d" % ((y, m - 1) if m > 1 else (y - 1, 12))
    last_y = "%04d-%02d" % (y - 1, m)

    def vol(kw, mo):
        for x in ki[kw]["monthly_volume"]:
            if x["month"] == mo:
                return x.get("total")
        return None

    base = []
    for kw in kws:
        if kw not in ki:
            continue
        mv = ki[kw]["monthly_volume"][-13:]
        now, prev = vol(kw, bm), vol(kw, prev_m)
        base.append({"kw": kw, "series": [{"m": x["month"], "v": x.get("total") or 0} for x in mv],
                     "now": now, "last_year": vol(kw, last_y), "prev": prev,
                     "ratio_prev": round(now / prev, 1) if now and prev else None})
    demo = None
    if demo_kw and demo_kw in ki and ki[demo_kw].get("demography"):
        dd = ki[demo_kw]["demography"]
        demo = {"kw": demo_kw,
                "ages": [{"age": lab, "pct": dd.get(k, 0)} for lab, k in
                         [("13~19", "a13_ratio"), ("20~24", "a20_ratio"), ("25~29", "a25_ratio"),
                          ("30대", "a30_ratio"), ("40대", "a40_ratio"), ("50대 이상", "a50_ratio")]],
                "gender": {"m": dd.get("m_gender_ratio", 0), "f": dd.get("f_gender_ratio", 0)}}
    return bm, base, demo


def journey_of(paths, seed):
    before, after = collections.Counter(), collections.Counter()
    for p in paths:
        for idx, k in enumerate(p):
            if k == seed:
                if idx > 0:
                    before[p[idx - 1]] += 1
                if idx + 1 < len(p):
                    after[p[idx + 1]] += 1
    return {"seed": seed, "paths": len(paths),
            "before": [{"kw": k, "n": n} for k, n in before.most_common(6)],
            "after": [{"kw": k, "n": n} for k, n in after.most_common(8)]}


def ref_of(path, picks, auto_names, ref_max):
    data = load_gt(path)
    by = {}
    for it in data["items"]:
        by.setdefault(compact(it["keyword"]), it)
    if not picks:
        picks = []
        for it in data["items"]:
            ko = auto_names.get(compact(it["keyword"]))
            if ko and len(picks) < ref_max:
                picks.append([it["keyword"], ko])
    out = []
    for kw, ko in picks:
        it = by.get(compact(kw))
        if not it:
            continue
        out.append({"kw": it["keyword"], "ko": ko, "bucket": it["bucket"], "volume": it["volume"],
                    "growth": it["growth"], "start": it["start"], "active": it["active"],
                    "related": it["related"][:5]})
    return {"total": data["count"], "geo": data["geo"], "rows": out}


# ---------- notes 글: 자리표시 채우기 ----------
_PH = re.compile(r"\{([^{}]+)\}")


def context(data):
    c = {"gt_total": data["gt_total"], "pool_size": data["pool_size"], "kept": data["kept"],
         "week.start": md(data["week"][0]), "week.end": md(data["week"][1])}
    for i in data["issues"]:
        for k in ("name", "bucket", "growth", "tf_count", "tf_total", "verdict", "group", "status"):
            c["issue.%s.%s" % (i["id"], k)] = i.get(k)
        c["issue.%s.start" % i["id"]] = md(i["start"])
    our = data.get("our")
    if our:
        c.update({"our.name": our["name"], "our.bucket": our["bucket"], "our.growth": our["growth"],
                  "our.start": md(our["start"]), "our.tf_total": data.get("our_tf_total"),
                  "our.tf_count": our["tf_count"], "own_link_items": data.get("own_link_items")})
    for r in data.get("intents") or []:
        c["intent.%s" % r["name"]] = r["n"]
    verdicts = collections.defaultdict(list)
    for i in data["issues"]:
        verdicts[i["verdict"]].append(i["name"])
    for v, names in verdicts.items():
        c["count.verdict.%s" % v] = len(names)
        c["names.verdict.%s" % v] = ", ".join(names)
    c["count.rivals"] = sum(1 for i in data["issues"] if i["group"] != "우리")
    for k, v in (data.get("diff_summary") or {}).items():
        c["count.status.%s" % k] = v
    return c


def fill(text, ctx, warnings, where):
    if not text:
        return text

    def rep(m):
        k = m.group(1).strip()
        if k in ctx and ctx[k] is not None:
            v = ctx[k]
            return "{:,}".format(v) if isinstance(v, int) and not isinstance(v, bool) else str(v)
        warnings.append("%s: 모르는 자리표시 {%s}" % (where, k))
        return m.group(0)

    bare = _PH.sub("", text)
    # 영문자에 붙은 숫자(example4u.kr · gpt5 같은 이름)는 숫자 근거가 아니라 이름이라 넘어간다.
    if re.search(r"(?<![A-Za-z.\-])\d+(?![A-Za-z])", bare):
        warnings.append("%s: 숫자를 직접 씀 → 자리표시로 바꾸기: %s" % (where, text[:60]))
    return _PH.sub(rep, text)


def auto_lead(data):
    our = data.get("our")
    parts = []
    if our and our["in_gt"]:
        parts.append('"%s"가 %s부터 급상승에 올라 %s까지 갔어요.' % (our["name"], md(our["start"]), our["bucket"]))
    elif our and our.get("tf_count"):
        parts.append('"%s"는 이번 주 급상승 목록에는 없고, 이슈 기록에 %d건이 남았어요.' % (our["name"], our["tf_count"]))
    elif our:
        parts.append('"%s"는 이번 주 급상승 목록에 없어요.' % our["name"])
    else:
        parts.append("이번 주에는 우리 브랜드 이슈가 없어요.")
    rivals = [i for i in data["issues"] if i["group"] != "우리"]
    if rivals:
        parts.append("같은 주에 풀과 겹친 다른 이슈는 %s예요." % ", ".join(i["name"] for i in rivals[:4]))
    if not data["issues"]:
        parts = ["이번 주에는 키워드 풀과 이어지는 이슈가 없어요. 조용한 주예요."]
    return " ".join(parts)


# ---------- 키워드 풀 칸 ----------
def pool_view(pool, issues, st):
    """풀을 묶음별로, 이번 주 이슈에 걸린 키워드와 만든 방법(origin)을 붙여 화면용으로."""
    from .pool import GROUP_ORDER, ORIGINS
    from .text import tokens
    texts = []
    for i in issues:
        for q in [i["name"]] + list(i.get("merged") or []) + list(i.get("related") or []):
            texts.append((i["name"], compact(q), None))
        for q in i.get("tf_kws") or []:
            texts.append((i["name"], None, set(compact(t) for t in tokens(q))))
    groups = collections.OrderedDict((g, []) for g in GROUP_ORDER)
    hits = 0
    for p in pool:
        kc = compact(p["keyword"])
        ktoks = set(compact(t) for t in tokens(p["keyword"]))
        by = []
        if len(kc) >= 2:
            for name, tc, ttoks in texts:
                ok = (kc in tc) if tc is not None else (ktoks and ktoks <= ttoks)
                if ok and name not in by:
                    by.append(name)
        hits += bool(by)
        groups.setdefault(p["group"], []).append({"kw": p["keyword"], "origin": p.get("origin") or "직접 넣음",
                                                  "hit": by[:3], "added": p.get("added"), "why": p.get("why", "")})
    origin_counts = collections.Counter(p.get("origin") or "직접 넣음" for p in pool)
    return {"groups": [{"group": g, "items": v} for g, v in groups.items() if v],
            "size": len(pool), "hits": hits,
            "origins": [{"origin": o, "n": origin_counts.get(o, 0)} for o in ORIGINS if origin_counts.get(o)],
            "exclude": (st or {}).get("exclude") or [], "field": (st or {}).get("field") or {}}


def _mdate(path):
    try:
        return dt.date.fromtimestamp(os.path.getmtime(path)).isoformat()
    except OSError:
        return ""


# 지난 판에서 옮겨 붙일 수 있는 칸. 시간별 곡선은 옮기지 않는다 — 못 받은 실행에서는 묵은 곡선 대신
# 급상승 목록으로 그리는 "언제 떠서 언제 식었나" 막대(timeline)를 보여 준다.
CARRY_KEYS = {"base": ["base", "base_month", "demo"], "journey": ["journey"], "ref": ["ref"]}

# notes 에 없으면 지난 기록(state.settings)에서 가져오는 페이지 설정. 다음 실행의 plan 도 이 값을 쓴다
# (기준 키워드 → keyword_info, journey_seed → path_finder).
SETTINGS_KEYS = ["base_keywords", "demo_keyword", "journey_seed", "tile_base_keyword", "intents", "intents_scope",
                 "own_domains", "topics"]


def _today():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date().isoformat()


def timeline_of(issues, gt_by, week, cap):
    """급상승 목록의 시작·끝 시각과 검색 수 구간으로 '언제 떠서 언제 식었나' 막대. 항상 이번 실행 자료."""
    out = []
    for i in issues:
        if not i.get("in_gt"):
            continue
        rows, seen = [], set()
        for kw in i.get("merged") or []:
            for r in gt_by.get(compact(kw), []):
                if id(r) in seen:
                    continue
                seen.add(id(r))
                rows.append({"kw": r["keyword"], "start": r["start"], "end": r["end"], "active": r["active"],
                             "bucket": r["bucket"], "volume": r["volume"]})
        if rows:
            out.append({"name": i["name"], "tier": i["tier"], "group": i["group"], "rows": rows})
    return {"from": week[0] + "T00:00", "to": (cap or week[1])[:16], "issues": out}


# ---------- 지켜볼 목록 · 이번 실행이 본 자료 ----------
def watch_rows(st, gt, raw_dir, issues):
    """지켜볼 목록의 말마다 이번 실행 상태 한 줄: 급상승에 있나(구간·시작·진행), trend_finder 기록 수."""
    from .plan import watch_file
    from .select import contains_words
    from .text import tokens
    out = []
    for w in statemod.active_watch(st):
        term = w["term"]
        tc, tt = compact(term), [compact(t) for t in tokens(term)]
        best, via = None, ""
        for it in gt["items"]:  # 검색어로 뜬 줄이 먼저, 없으면 다른 줄의 묶인 검색어로 들어 있는 것
            kt = [compact(t) for t in tokens(it["keyword"])]
            own = compact(it["keyword"]) == tc or contains_words(kt, tt)
            rel = tc in set(compact(q) for q in it["related"])
            rank = 2 if own else (1 if rel else 0)
            if rank and (best is None or (rank, it["volume"] or 0) > (best[0], best[1]["volume"] or 0)):
                best = (rank, it)
        if best:
            via = "검색어" if best[0] == 2 else "묶인 검색어"
            best = best[1]
        files = [watch_file(term)] + [i["tf_file"] for i in issues if compact(i["name"]) == tc]
        recs, src = None, None
        for f in files:
            for name in f.split(", "):
                path = os.path.join(raw_dir, name)
                if name and os.path.exists(path):
                    rows = rows_of(_load(path))
                    recs = sum(1 for r in rows if tc in compact(str(r.get("keyword", "")) + str(r.get("topic") or "")))
                    src = name
                    break
            if src:
                break
        out.append({"term": term, "added": w.get("added", ""), "why": w.get("why", ""),
                    "gt": {"kw": best["keyword"], "bucket": best["bucket"], "start": best["start"], "active": best["active"],
                           "via": via}
                    if best else None,
                    "tf_count": recs, "tf_file": src})
    return out


def seen_of(gt, selected, plan_res, raw_dir, cap):
    """이번 실행이 본 자료 (실행 VM 이 사라져도 나중에 확인할 수 있게 페이지에 남긴다). 크기 상한을 둔다."""
    seen = {"captured": gt["captured_at"], "gt_total": gt["count"], "geo": gt.get("geo", "")}
    if selected:
        seen["candidates"] = [{"name": c["name"], "status": c["status"], "group": c["group"], "bucket": c["bucket"],
                               "why": (c.get("reasons") or [""])[0][:120]} for c in selected["candidates"]][:cap["candidates"]]
        seen["dropped"] = [{"name": x["keyword"], "why": x["why"][:80]} for x in selected.get("dropped") or []][:cap["dropped"]]
        seen["dropped_total"] = len(selected.get("dropped") or [])
        seen["unmatched"] = [{"kw": x["keyword"], "bucket": x["bucket"], "start": x["start"], "active": x["active"],
                              "cats": x["category_ids"]} for x in selected.get("unmatched_top") or []][:cap["unmatched"]]
    if plan_res:
        rows = []
        for q in plan_res.get("calls_list") or plan_res.get("seeds") or []:
            path = os.path.join(raw_dir, q["file"])
            n = None
            if os.path.exists(path):
                o = _load(path)
                n = len(rows_of(o)) or (len(o) if isinstance(o, list) else len(o.get("data") or []) if isinstance(o, dict) else 0)
            rows.append({"kind": q.get("kind", "trend_finder"), "priority": q.get("priority", ""), "seed": q["seed"],
                         "file": q["file"], "records": n})
        seen["calls"] = rows
        seen["cut"] = [{"kind": c["kind"], "seed": c["seed"], "why": c["why"]} for c in plan_res.get("cut") or []]
        seen["budget"] = plan_res.get("budget")
        seen["lima_estimate"] = plan_res.get("lima_estimate")
    return seen


# ---------- 전체 ----------
def build(gt_path, notes, prev_state=None, raw_dir=".", pool=None, ki_path=None, pf_path=None,
          ref_paths=None, defaults=None, template_path=None, source="google_trends", carry=None,
          ki_asof=None, pf_asof=None, selected=None, plan_res=None, watch_add=None, archive_dir=None,
          mode="weekly", yday_record=None, watch_remove=None, topics=None):
    """topics: 관심 주제어(TOPICS). 주면 기록(settings)의 값을 바꾸고, 안 주면 기록의 값을 이어 쓴다.
    carry: 지난 판 페이지의 화면 데이터(state.extract_page_data). 이번에 새로 받지 않은 칸
    (원래 있던 수요 · 앞뒤 검색 · 다른 나라)을 그 기준일 그대로 이어 붙이고 '새로 받지 않음'으로 표시한다."""
    d = _load(DEFAULTS)
    d.update(defaults or {})
    warnings = []
    gt = load_gt(gt_path) if gt_path else {"captured_at": notes.get("captured_at", ""), "count": 0, "items": [],
                                           "geo": notes.get("market", "kr").upper(), "has_growth": False}
    gt_by = collections.defaultdict(list)
    for it in gt["items"]:
        gt_by[compact(it["keyword"])].append(it)

    cap = gt["captured_at"] or notes.get("captured_at", "")
    if notes.get("week"):
        week = list(notes["week"])
    else:
        end = dt.date.fromisoformat(cap[:10])
        week = [(end - dt.timedelta(days=7)).isoformat(), end.isoformat()]
    wend = dt.date.fromisoformat(week[1])
    days = [(wend - dt.timedelta(days=6 - n)).isoformat() for n in range(7)]

    prev = statemod.upgrade(copy.deepcopy(prev_state)) if prev_state else None
    st = prev or statemod.new_state()
    if pool is None:
        pool = st.get("pool") or []
    st["pool"] = [dict(p, origin=p.get("origin") or "직접 넣음") for p in pool]
    notes = dict(notes)
    if topics:
        notes["topics"] = topics
    if notes.get("topics"):
        notes["topics"] = dailymod.topics_of(notes["topics"])
    saved = st.get("settings") or {}
    for k in SETTINGS_KEYS:
        if notes.get(k) in (None, [], "", {}) and saved.get(k):
            notes[k] = saved[k]
    st["settings"] = {k: notes[k] for k in SETTINGS_KEYS if notes.get(k) not in (None, [], "", {})}
    prev_month = st.get("last_volume_month")
    st.setdefault("watch", [])
    warnings += statemod.merge_watch(st, list(notes.get("watch_add") or []) + list(watch_add or []),
                                     list(notes.get("watch_remove") or []) + list(watch_remove or []),
                                     today=_today(), cap=d.get("watch_max", 10))
    statemod.merge_exclude(st, notes.get("exclude"))
    if notes.get("field"):
        st["field"] = {"name": notes["field"].get("name", ""),
                       "gt_categories": [int(c) for c in notes["field"].get("gt_categories") or []]}
    added = statemod.add_pool_terms(st, notes.get("pool_add"), week[1])
    pool = st["pool"]
    ex_words = [x["word"] for x in st.get("exclude") or []]

    issues = [make_issue(cfg, gt_by, raw_dir, days, d, ex_words) for cfg in notes.get("issues", [])]
    for i in issues:
        if not i["in_gt"] and source == "google_trends" and cfg_has_gt(notes, i["name"]):
            warnings.append("이슈 '%s': 급상승 목록에서 못 찾음 (notes.issues[].gt 확인)" % i["name"])
        if not i["tf_loaded"]:
            warnings.append("이슈 '%s': trend_finder 파일 %s 없음" % (i["name"], i["tf_file"]))

    # 지난주 대비
    pw = statemod.last_week(prev, before_end=week[1]) if prev else None
    aliases = list(st.get("aliases") or []) + [list(a) for a in notes.get("aliases", [])]
    compared, gone = diffmod.compare(pw["issues"] if pw else None, issues, aliases)
    for i, c in zip(issues, compared):
        i["status"], i["prev"], i["change"] = c["status"], c["prev"], c["change"]
    # 쌓인 급상승 파일: 이슈의 최고 구간과, 이번 목록에 없는 지난 줄이 끝난 것인지 7일 창에서 밀려난 것인지
    days = {}
    if archive_dir:
        today = (cap or "")[:10]
        days = {d: v for d, v in archmod.load_days(archive_dir, gt.get("geo") or data_geo(notes)).items() if d < today}

    def _keys(x):
        ks = set(compact(q) for q in [x.get("name"), x.get("google_name")] + list(x.get("merged") or []) if q)
        for g in aliases:
            if ks & set(compact(y) for y in g):
                ks |= set(compact(y) for y in g)
        return ks
    if days:
        for i in issues:
            i["history"] = archmod.history_for(_keys(i), days, gt, cap)
            h = i["history"]
            pushed = [g for g in (h or {}).get("gone") or [] if g["why"] == archmod.WINDOW_PUSHED]
            prevv = (i.get("prev") or {}).get("volume")
            # 잦아듦 오판 고침: 구간이 준 까닭이 지난 큰 줄이 7일 창에서 밀려난 것뿐이면, 아직 진행 중인 이슈는 '계속'
            if i.get("status") == diffmod.FADE and i.get("change") == "down" and i.get("active") and prevv and \
                    any((g["volume"] or 0) >= prevv for g in pushed):
                g0 = max(pushed, key=lambda g: g["volume"] or 0)
                i["status"], i["change"] = diffmod.CONT, "window"
                i["status_note"] = "지난주 큰 줄('%s', %s 시작, %s)이 7일 창에서 밀려나 이번 목록 값이 작게 보임 · 쌓인 자료의 최고 구간 %s" % (
                    g0["kw"], (g0["start"] or "")[5:16].replace("T", " "), g0["bucket"], h["peak"]["bucket"])
        for g in gone:
            h = archmod.history_for(_keys(g), days, gt, cap)
            if h and any(x["why"] == archmod.WINDOW_PUSHED for x in h["gone"]) and \
                    not any(x["why"] == archmod.LIST_DROPPED for x in h["gone"]):
                g["gone_why"] = "7일 창에서 밀려남 (끝났다는 뜻은 아님)"
        compared = issues
    dsum = diffmod.summary(compared, gone) if pw else None
    # 매일 브리핑: 세 칸(직접 · 카테고리 · 살펴볼)과 어제 대비
    today = (cap or "")[:10]
    yday = dailymod.yesterday_of(days, today) if days else None
    for i in issues:
        i["tier_daily"] = dailymod.tier_of(i)
        # 어제 브리핑 기록에 있던 같은 이슈(id · 이름 · 구글 묶음 이름 · 합친 검색어 · 별칭)는 대표 줄이 바뀌어도 '새로 뜸'이 아니다
        yp = dailymod.find_yday_issue(yday_record, i.get("id"), _keys(i), _keys) if yday_record and \
            (yday_record.get("date") in (None, yday)) else None
        i["dod"] = dailymod.day_over_day(_keys(i), gt, days.get(yday) if yday else None, cap,
                                         yday_issue=yp, yday_keys=_keys(yp) if yp else None) if gt["items"] else \
            {"status": None, "label": dailymod.NO_YESTERDAY}
    gone_daily = dailymod.gone_since_yesterday(yday_record, issues, _keys, days, gt, cap)
    # 카테고리 칸: 고객 분야 분류의 그날 급상승 (조회 없이 급상승 목록 값만). 이슈로 있는 말은 그쪽에만 둔다.
    feed, feed_dropped, feed_cands = [], [], []
    if mode == "daily" and gt["items"]:
        with open(os.path.join(HERE, "config", "select_rules.json"), encoding="utf-8") as f:
            rules = json.load(f)
        taken = set()
        for i in issues:
            taken |= _keys(i)
        drops = {}
        for x in notes.get("category_drop") or []:
            if isinstance(x, str):
                drops[compact(x)] = ""
            else:
                drops[compact(x.get("name", ""))] = x.get("why", "")
        near = {}
        for x in notes.get("category_near") or []:
            if isinstance(x, str):
                near[compact(x)] = ""
            else:
                near[compact(x.get("name", ""))] = x.get("why", "")
        field_cats = [int(c) for c in (st.get("field") or {}).get("gt_categories") or []]
        feed, feed_dropped, feed_cands = dailymod.category_feed(
            gt, rules, field_cats, ex_words, taken, drops, days.get(yday) if yday else None, cap,
            cap=int(notes.get("category_feed_max") or d.get("category_feed_max", 5)),
            topics=notes.get("topics") or [], near=near, cand_cap=int(d.get("category_cand_max", 20)))
    # 가볍게 돌기: 오늘 이슈 기록을 받지 않은 이슈는 어제 브리핑에 같은 이슈의 기록이 있으면 '어제 확인'으로 옮긴다
    for i in issues:
        if i.get("tf_loaded"):
            continue
        p = dailymod.find_in_record(yday_record, _keys(i), _keys)
        if p and p.get("tf"):
            for k in dailymod.TF_KEYS:
                if k in p["tf"]:
                    i[k] = p["tf"][k]
            i["tf_loaded"], i["tf_reused"] = True, True
            i["tf_checked"] = p.get("tf_checked") or (yday_record or {}).get("date")
            warnings[:] = [x for x in warnings if not (("'%s'" % i["name"]) in x and "trend_finder 파일" in x)]

    our = next((i for i in issues if i["group"] == "우리" and (i["tf_loaded"] or i["in_gt"])), None) or \
        next((i for i in issues if i["group"] == "우리"), None)
    data = {
        "brand": notes.get("brand") or st.get("brand") or "", "market": notes.get("market", "kr"),
        "week": week, "captured": cap, "gt_total": gt["count"], "has_growth": gt.get("has_growth", True),
        "source": source, "pool_size": len(pool), "kept": len(issues), "issues": issues, "our": None,
        "quiet": not issues, "our_missing": not any(i["tier"] == "우리" for i in issues),
        "compare": {"first": pw is None, "prev_week": [pw["start"], pw["end"]] if pw else None,
                    "summary": dsum, "gone": [{"name": g.get("name"), "bucket": g.get("bucket"),
                                               "verdict": g.get("verdict"), "group": g.get("group"),
                                               "why": g.get("gone_why", "")} for g in gone]},
        "diff_summary": dsum, "asof": {}, "footnote": notes.get("footnote", ""),
        "quiet_note": notes.get("quiet_note", ""),
        "mode": mode, "date": today, "yesterday": yday, "gone_daily": gone_daily,
        "category_feed": feed, "category_feed_dropped": feed_dropped, "category_candidates": feed_cands,
        "topics": list(notes.get("topics") or []), "category_near_count": sum(1 for r in feed if r.get("near")),
        "field": dict(st.get("field") or {}),
    }
    if our:
        items = our["_tf_all"] if notes.get("intents_scope", d["intents_scope"]) == "all" else \
            [i for i in our["_tf_all"] if i["keyword"] in set(our["tf_kws"])]
        if ex_words:
            items = [i for i in items if not any(w.lower() in (str(i.get("keyword", "")) + " " +
                                                              str(i.get("topic") or "")).lower() for w in ex_words)]
        data["our"] = {k: our[k] for k in ("id", "name", "bucket", "growth", "start", "in_gt", "tf_count")}
        data["our_tf_total"] = len(items)
        if our["tf_loaded"] and len(items) < d.get("intents_min", 5):
            data["intents_skipped"] = len(items)  # 몇 건 안 되는 기록을 막대로 그리지 않는다
        elif our["tf_loaded"] and items:
            data["intents"] = intents_of(items, notes.get("intents") or d["intents"])
            data["our_tf_total"] = len(items)
            data["top_sites"], data["own_link_items"] = sites_of(items, notes.get("own_domains") or [], d["sites_max"])
            data["own_domains"] = notes.get("own_domains") or []
    vol_month, vols = st.get("last_volume_month"), st.get("volumes") or {}
    if ki_path:
        ki_rows = rows_of(_load(ki_path))
        kws = notes.get("base_keywords")
        if not kws:
            pool_kw = [p["keyword"] for p in pool if p["group"] in ("우리", "카테고리")]
            m, v = statemod.volumes_from_ki(ki_rows, pool_kw)
            kws = sorted(v, key=lambda k: -v[k])[:d["base_max"]]
        bm, base, demo = base_from_ki(ki_rows, kws, notes.get("demo_keyword"))
        data.update({"base_month": bm, "base": base, "demo": demo})
        vol_month, vols = statemod.volumes_from_ki(ki_rows, [p["keyword"] for p in pool])
        # 월 자료라 값이 그대로여도 '확인한 날'은 이번 실행이다. 자료의 기준 달(month)은 따로 보인다.
        data["asof"]["base"] = {"date": ki_asof or _today(), "fresh": True, "month": bm}
        if vol_month and (not prev_month or vol_month > prev_month):
            data["new_volume_month"] = {"from": prev_month, "to": vol_month}  # 월간 정리의 방아쇠
    if pf_path and notes.get("journey_seed"):
        data["journey"] = journey_of(rows_of(_load(pf_path)) or _load(pf_path), notes["journey_seed"])
        data["asof"]["journey"] = {"date": pf_asof or _today(), "fresh": True}
    if ref_paths:
        auto = {}
        for i in issues:
            for q in [i["name"]] + i["merged"]:
                auto.setdefault(compact(q), i["name"])
        for g in aliases:
            names = [x for x in g if compact(x) in auto]
            for x in g:
                if names:
                    auto.setdefault(compact(x), auto[compact(names[0])])
        data["ref"] = {g: ref_of(p, (notes.get("ref") or {}).get(g), auto, d["ref_max"]) for g, p in ref_paths.items()}
        caps = [load_gt(p)["captured_at"][:10] for p in ref_paths.values()]
        data["asof"]["ref"] = {"date": min(c for c in caps if c) if any(caps) else "", "fresh": True}
    # 이번에 새로 받지 않은 칸: 지난 판에서 기준일 그대로 이어 붙인다
    for sec, keys in CARRY_KEYS.items():
        if sec in data["asof"] or not carry or not carry.get(keys[0]):
            continue
        for k in keys:
            if k in carry:
                data[k] = carry[k]
        old = (carry.get("asof") or {}).get(sec) or {}
        data["asof"][sec] = dict(old, date=old.get("date") or (carry.get("captured") or "")[:10], fresh=False)
    data["watch"] = watch_rows(st, gt, raw_dir, issues)
    data["watch_removed"] = [{"term": w["term"], "added": w.get("added", ""), "removed": w["removed"]}
                             for w in st.get("watch") or [] if w.get("removed")]
    for w in data["watch"]:  # 오늘 조회하지 않은 지켜볼 말은 어제 브리핑의 기록 수를 '어제 확인'으로
        if w.get("tf_count") is None and yday_record:
            prev = next((x for x in yday_record.get("watch") or [] if compact(x.get("term", "")) == compact(w["term"])), None)
            if prev and prev.get("tf_count") is not None:
                w["tf_count"], w["tf_checked"] = prev["tf_count"], prev.get("tf_checked") or yday_record.get("date")
    data["seen"] = seen_of(gt, selected, plan_res, raw_dir, d.get("seen_cap") or
                           {"candidates": 40, "dropped": 60, "unmatched": 40}) if (selected or plan_res) else None
    if gt["items"]:
        data["timeline"] = timeline_of(issues, gt_by, week, cap)
        data["asof"]["timeline"] = {"date": cap[:10], "fresh": True}
    if "base" not in data and vols:
        kws = notes.get("base_keywords") or sorted(vols, key=lambda k: -vols[k])[:d["base_max"]]
        data.update({"base_month": vol_month, "base": [{"kw": k, "now": vols[k], "series": None} for k in kws if k in vols],
                     "demo": None})
        data["asof"]["base"] = {"date": "", "fresh": False}
    for sec, a in data["asof"].items():  # 기준일이 이번 주 시작보다 앞이면 새로 받았어도 지난 자료로 표시
        if a.get("date") and a["date"] < week[0]:
            a["fresh"] = False

    # 글
    ctx = context(data)
    for i in issues:
        i["line"] = fill(i["line"], ctx, warnings, "issues[%s].line" % i["name"])
        i["why"] = fill(i["why"], ctx, warnings, "issues[%s].why" % i["name"])
    data["lead"] = fill(notes.get("lead"), ctx, warnings, "lead") or auto_lead(data)
    data["headline"] = dailymod.headline(data["brand"], issues, feed)
    data["lead_note"] = fill(notes.get("lead"), ctx, warnings, "lead") if notes.get("lead") else ""
    data["quiet_note"] = fill(data["quiet_note"], ctx, warnings, "quiet_note")
    data["todos"] = [{"t": fill(t["t"], ctx, warnings, "todos.t"), "b": fill(t.get("b", ""), ctx, warnings, "todos.b")}
                     for t in notes.get("todos", [])]
    data["next"] = [fill(n, ctx, warnings, "next") for n in notes.get("next", [])]
    data["tile_base_kw"] = notes.get("tile_base_keyword")
    for i in issues:
        i.pop("_tf_all", None)

    # 새 기록
    st["brand"] = data["brand"]
    st["market"] = data["market"]
    st["pool"] = [{k: p.get(k) for k in ("keyword", "group", "category", "brand", "market", "aliases", "origin",
                                         "added", "why") if p.get(k) not in (None, "")} for p in pool]
    for p in st["pool"]:
        p.setdefault("aliases", [])
    statemod.merge_aliases(st, [i["merged"] for i in issues if len(i["merged"]) > 1] + notes.get("aliases", []))
    st["last_volume_month"], st["volumes"] = vol_month, vols
    statemod.add_week(st, {"start": week[0], "end": week[1], "captured_at": cap, "gt_total": gt["count"],
                           "source": source, "issues": issues})
    if archive_dir:
        st["archive"] = archmod.merge_index(st.get("archive"), archmod.scan(archive_dir))
    today_files = set(e["path"] for e in archmod.scan(archive_dir) if e["date"] == (cap or "")[:10]) if archive_dir else set()
    data["archive"] = [dict(e, new=e["path"] in today_files) for e in st.get("archive") or []]
    st["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    data["pool_view"] = pool_view(pool, issues, st)
    data["pool_added"] = added
    data["weeks_kept"] = len(st["weeks"])
    data["history"] = [{"start": w["start"], "end": w["end"], "n": len(w["issues"]),
                        "names": [x["name"] for x in w["issues"]]} for w in st["weeks"]]
    data["warnings"] = warnings
    if mode == "daily" and archive_dir:
        rec = dailymod.record_of(data, plan_res)
        rel = "data/daily/%s.json" % data["date"]
        path = os.path.join(archive_dir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False, indent=1)
        data["daily_file"] = rel
        idx = {e["date"]: e for e in st.get("daily") or []}
        ddir = os.path.dirname(path)
        for f in sorted(os.listdir(ddir)):   # 쌓인 자료 폴더에 있는 지난 매일 기록도 목록에 (기록에 빠졌어도)
            if f.endswith(".json") and f[:10] not in idx and f[:10] != data["date"]:
                try:
                    old = _load(os.path.join(ddir, f))
                except ValueError:
                    continue
                idx[f[:10]] = {"date": f[:10], "path": "data/daily/" + f, "issues": len(old.get("issues") or []),
                               "direct": sum(1 for x in old.get("issues") or [] if x.get("tier") == dailymod.DIRECT),
                               "lima": old.get("lima")}
        idx[data["date"]] = {"date": data["date"], "path": rel, "issues": len(issues),
                             "direct": sum(1 for i in issues if i["tier_daily"] == dailymod.DIRECT), "lima": rec["lima"]}
        st["daily"] = [idx[k] for k in sorted(idx)]
    data["daily_index"] = list(st.get("daily") or [])

    with open(template_path or TEMPLATE, encoding="utf-8") as f:
        tpl = f.read()
    kind = "오늘의 이슈" if mode == "daily" else "주간 이슈"
    title = "%s %s" % (data["brand"], kind) if data["brand"] else kind
    page = tpl.replace("<title>주간 이슈</title>", "<title>%s</title>" % _esc(title), 1)
    page = page.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"), 1)
    page = statemod.embed(page, st)
    return page, data, st, warnings


def data_geo(notes):
    return (notes.get("market") or "kr").upper()


def cfg_has_gt(notes, name):
    """급상승에서 찾으라고 적은 이슈인지. gt 를 비워 둔 이슈(이슈 기록만 있는 이슈)는 경고하지 않는다."""
    for c in notes.get("issues", []):
        if c.get("name") == name:
            return c.get("gt") is None or bool(c.get("gt"))
    return True


def _esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---------- 주간·월간 정리 (매일 기록만으로) ----------
def build_period(root, kind, end, brand="", prev_state=None, notes=None, ki_path=None, pf_path=None,
                 ki_asof=None, pf_asof=None, template_path=None):
    """매일 기록(data/daily)을 모아 주간·월간 정리 페이지. 새 조회 없이 기본을 만들고, 월 자료는 넣으면 붙인다."""
    from . import period as periodmod
    notes = dict(notes or {})
    st = statemod.upgrade(copy.deepcopy(prev_state)) if prev_state else statemod.new_state(brand=brand)
    saved = st.get("settings") or {}
    for k in SETTINGS_KEYS:
        if notes.get(k) in (None, [], "", {}) and saved.get(k):
            notes[k] = saved[k]
    start, end, days = periodmod.period_range(kind, end)
    records = periodmod.load_records(root, start, end)
    summ = periodmod.summarize(records, kind, start, end, days, brand or st.get("brand", ""))
    summ["removed_watch"] = [w for w in st.get("watch") or [] if w.get("removed") and start <= w["removed"] <= end]
    data = {"mode": "period", "brand": brand or st.get("brand") or "", "market": notes.get("market") or st.get("market") or "kr",
            "period": summ, "asof": {}, "footnote": notes.get("footnote", "")}
    if ki_path:
        ki_rows = rows_of(_load(ki_path))
        kws = notes.get("base_keywords") or [p["keyword"] for p in st.get("pool") or [] if p.get("group") in ("우리", "카테고리")][:4]
        bm, base, demo = base_from_ki(ki_rows, kws, notes.get("demo_keyword"))
        data.update({"base_month": bm, "base": base, "demo": demo})
        data["asof"]["base"] = {"date": ki_asof or _today(), "fresh": True, "month": bm}
    if pf_path and notes.get("journey_seed"):
        data["journey"] = journey_of(rows_of(_load(pf_path)) or _load(pf_path), notes["journey_seed"])
        data["asof"]["journey"] = {"date": pf_asof or _today(), "fresh": True}
    with open(template_path or TEMPLATE, encoding="utf-8") as f:
        tpl = f.read()
    title = "%s %s 이슈 정리" % (data["brand"], summ["label"]) if data["brand"] else "%s 이슈 정리" % summ["label"]
    page = tpl.replace("<title>주간 이슈</title>", "<title>%s</title>" % _esc(title), 1)
    page = page.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"), 1)
    page = statemod.embed(page, st)   # 기록은 바꾸지 않고 그대로 싣는다
    return page, data
