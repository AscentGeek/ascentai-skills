"""주간 이슈 페이지 만들기.

숫자는 전부 여기서 raw 파일로 계산한다. 사람이 쓰던 글(판정·한 줄 설명·할 일·다음 주에 볼 것)은
notes.json 에서 받는다. notes 글에는 숫자를 직접 쓰지 않고 {자리표시}로 쓴다 — 아래 context().

입력
  gt      이번 주 급상승 목록 (fetch 결과)
  notes   에이전트가 쓴 판정·글 (references/notes.md)
  state   지난 기록 (state-extract 결과, 첫 주면 없음)
  raw     trend_finder 결과가 있는 폴더 (notes.issues[].tf 또는 tf_<id>.json)
  선택    ki(keyword_info) · pf(path_finder) · hourly(시간별 관심도) · ref(다른 나라 급상승)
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
    try:
        return urllib.parse.urlparse(u).netloc.replace("www.", "").replace("m.", "", 1)
    except ValueError:
        return u


def md(iso):
    m = re.match(r"(\d+)-(\d+)-(\d+)", iso or "")
    return "%d월 %d일" % (int(m.group(2)), int(m.group(3))) if m else (iso or "")


# ---------- 이슈 ----------
def _tf_items(raw_dir, cfg):
    # plan 이 정한 파일 이름(tf_<slug(이슈 이름)>.json)을 기본으로 찾는다. notes 의 tf 가 있으면 그것.
    name = cfg.get("tf") or ("tf_%s.json" % slug(cfg["name"]))
    if not name.endswith(".json"):
        name += ".json"
    path = os.path.join(raw_dir, name)
    if not os.path.exists(path):
        return None, name
    return rows_of(_load(path)), name


def make_issue(cfg, gt_by, raw_dir, days, d):
    name = cfg["name"]
    iid = cfg.get("id") or slug(name)
    gts = cfg.get("gt") or [name]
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
    excl = [x.lower() for x in cfg.get("tf_exclude") or []]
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
        "line": cfg.get("line", ""), "why": cfg.get("why", ""),
        "in_gt": bool(main),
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
    elif our:
        parts.append('"%s"는 이번 주 급상승 목록에 없어요.' % our["name"])
    rivals = [i for i in data["issues"] if i["group"] != "우리"]
    if rivals:
        parts.append("같은 주에 풀과 겹친 다른 이슈는 %s예요." % ", ".join(i["name"] for i in rivals[:4]))
    if not data["issues"]:
        parts.append("이번 주에는 풀과 겹친 급상승 이슈가 없어요.")
    return " ".join(parts)


# ---------- 전체 ----------
def build(gt_path, notes, prev_state=None, raw_dir=".", pool=None, ki_path=None, pf_path=None, hourly_path=None,
          ref_paths=None, defaults=None, template_path=None, source="google_trends"):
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
    if pool is None:
        pool = (prev or {}).get("pool") or []

    issues = [make_issue(cfg, gt_by, raw_dir, days, d) for cfg in notes.get("issues", [])]
    for i in issues:
        if not i["in_gt"] and source == "google_trends":
            warnings.append("이슈 '%s': 급상승 목록에서 못 찾음 (notes.issues[].gt 확인)" % i["name"])
        if not i["tf_loaded"]:
            warnings.append("이슈 '%s': trend_finder 파일 %s 없음" % (i["name"], i["tf_file"]))

    # 지난주 대비
    pw = statemod.last_week(prev, before_end=week[1]) if prev else None
    aliases = list((prev or {}).get("aliases") or []) + [list(a) for a in notes.get("aliases", [])]
    compared, gone = diffmod.compare(pw["issues"] if pw else None, issues, aliases)
    for i, c in zip(issues, compared):
        i["status"], i["prev"], i["change"] = c["status"], c["prev"], c["change"]
    dsum = diffmod.summary(compared, gone) if pw else None

    our = next((i for i in issues if i["group"] == "우리"), None)
    data = {
        "brand": notes.get("brand") or (prev or {}).get("brand") or "", "market": notes.get("market", "kr"),
        "week": week, "captured": cap, "gt_total": gt["count"], "has_growth": gt.get("has_growth", True),
        "source": source, "pool_size": len(pool), "kept": len(issues), "issues": issues, "our": None,
        "compare": {"first": pw is None, "prev_week": [pw["start"], pw["end"]] if pw else None,
                    "summary": dsum, "gone": [{"name": g.get("name"), "bucket": g.get("bucket"),
                                               "verdict": g.get("verdict"), "group": g.get("group")} for g in gone]},
        "diff_summary": dsum,
    }
    if our:
        items = our["_tf_all"] if notes.get("intents_scope", d["intents_scope"]) == "all" else \
            [i for i in our["_tf_all"] if i["keyword"] in set(our["tf_kws"])]
        data["our"] = {k: our[k] for k in ("id", "name", "bucket", "growth", "start", "in_gt", "tf_count")}
        if our["tf_loaded"]:
            data["intents"] = intents_of(items, notes.get("intents") or d["intents"])
            data["our_tf_total"] = len(items)
            data["top_sites"], data["own_link_items"] = sites_of(items, notes.get("own_domains") or [], d["sites_max"])
            data["own_domains"] = notes.get("own_domains") or []
    if hourly_path:
        data["hourly"] = _load(hourly_path)
    vol_month, vols = (prev or {}).get("last_volume_month"), (prev or {}).get("volumes") or {}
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
    elif vols:
        kws = notes.get("base_keywords") or sorted(vols, key=lambda k: -vols[k])[:d["base_max"]]
        data.update({"base_month": vol_month, "base": [{"kw": k, "now": vols[k], "series": None} for k in kws if k in vols],
                     "demo": None})
    if pf_path and notes.get("journey_seed"):
        data["journey"] = journey_of(_load(pf_path), notes["journey_seed"])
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

    # 글
    ctx = context(data)
    for i in issues:
        i["line"] = fill(i["line"], ctx, warnings, "issues[%s].line" % i["name"])
        i["why"] = fill(i["why"], ctx, warnings, "issues[%s].why" % i["name"])
    data["lead"] = fill(notes.get("lead"), ctx, warnings, "lead") or auto_lead(data)
    data["todos"] = [{"t": fill(t["t"], ctx, warnings, "todos.t"), "b": fill(t.get("b", ""), ctx, warnings, "todos.b")}
                     for t in notes.get("todos", [])]
    data["next"] = [fill(n, ctx, warnings, "next") for n in notes.get("next", [])]
    data["tile_base_kw"] = notes.get("tile_base_keyword")
    for i in issues:
        i.pop("_tf_all", None)

    # 새 기록
    st = prev or statemod.new_state()
    st["brand"] = data["brand"]
    st["market"] = data["market"]
    st["pool"] = [{k: p.get(k) for k in ("keyword", "group", "category", "brand", "market", "aliases")} for p in pool]
    statemod.merge_aliases(st, [i["merged"] for i in issues if len(i["merged"]) > 1] + notes.get("aliases", []))
    st["last_volume_month"], st["volumes"] = vol_month, vols
    statemod.add_week(st, {"start": week[0], "end": week[1], "captured_at": cap, "gt_total": gt["count"],
                           "source": source, "issues": issues})
    st["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    data["weeks_kept"] = len(st["weeks"])
    data["history"] = [{"start": w["start"], "end": w["end"], "n": len(w["issues"]),
                        "names": [x["name"] for x in w["issues"]]} for w in st["weeks"]]
    data["warnings"] = warnings

    with open(template_path or TEMPLATE, encoding="utf-8") as f:
        tpl = f.read()
    title = "%s 주간 이슈" % data["brand"] if data["brand"] else "주간 이슈"
    page = tpl.replace("<title>주간 이슈</title>", "<title>%s</title>" % _esc(title), 1)
    page = page.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"), 1)
    page = statemod.embed(page, st)
    return page, data, st, warnings


def _esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
