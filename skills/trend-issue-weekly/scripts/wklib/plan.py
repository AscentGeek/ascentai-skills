"""이슈별 trend_finder 시드 키워드 목록과 예상 리마.

스크립트는 MCP 를 부르지 않는다. 이 목록을 보고 실행 중인 에이전트가 시드 키워드마다 한 번씩,
한 번에 하나씩 조회해서 raw/<file> 에 원문 그대로 저장한다.

시드 키워드 고르기
  - 이슈 이름부터, 다음은 합친 검색어 순서. 띄어쓰기만 다른 것은 하나로 본다.
  - 구체적인 말만: 한 글자, 흔한 말만으로 된 말('ai 무료')은 시드 키워드로 쓰지 않는다.
  - 상한: 이슈당 max_seeds_per_issue, 전체 max_seeds_total. 넘치면 남은 것은 skipped 에 적는다.
"""
import os
import re

from .text import compact, meaningful, slug, tokens

_SKILL_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def skill_desc():
    """skill.yaml 의 이름·버전 → MCP 호출에 붙일 skill_desc. 버전을 두 곳에 적지 않는다."""
    ver = "0.0.0"
    try:
        with open(os.path.join(_SKILL_DIR, "skill.yaml"), encoding="utf-8") as f:
            m = re.search(r'^version: *"?([^"\n]+)"?', f.read(), re.M)
            ver = m.group(1).strip() if m else ver
    except OSError:
        pass
    return {"name": "lm-" + os.path.basename(_SKILL_DIR), "version": ver}


def _specific(text, rules):
    common = set(compact(w) for w in rules["common_words"])
    return any(meaningful(t, common, rules["min_hangul"], rules["min_latin"]) for t in tokens(text))


def _call(seed, gl, cfg):
    return {"keyword": seed.lower() if seed.isascii() else seed, "gl": gl, "period_days": cfg["period_days"],
            "limit": cfg["limit"], "sort": "score", "response_format": cfg.get("response_format", "json"), "is_skills": True,
            "skill_desc": skill_desc()}


def _cost(cfg, tool):
    return (cfg.get("lima_cost") or {}).get(tool, cfg["lima_per_call"])


def _ki_call(keywords, gl):
    return {"keywords": keywords, "gl": gl, "data_type": "all", "response_format": "download_url",
            "is_skills": True, "skill_desc": skill_desc()}


def _pf_call(seed, gl, cfg):
    return {"keyword": seed, "gl": gl, "limit": cfg.get("pf_limit", 300), "response_format": "download_url",
            "is_skills": True, "skill_desc": skill_desc()}


PRIORITY = ["우리 이슈", "함께 볼 만한 이슈", "지켜볼 목록", "원래 있던 수요", "앞뒤 검색", "추가 시드 키워드"]


def watch_file(term):
    return "tf_watch_%s.json" % slug(term)


def plan(selected, rules, gl="kr", budget=None, settings=None, pool=None, watch=None, mode="weekly",
         yday_record=None, yday_gt=None):
    """이번 실행에서 부를 MCP 호출 목록.

    우선순위: 우리 이슈 시드 키워드 → 함께 볼 만한 이슈 시드 키워드 → 원래 있던 수요(keyword_info 1회) →
    앞뒤 검색(path_finder 1회) → 추가 시드 키워드(이슈당 상한 때문에 빠진 합친 검색어·별칭, 예: muse ai).
    한도(budget, 리마)를 넘는 것은 위 순서의 뒤에서부터 잘라 cut 에 이유와 함께 적는다.
    """
    cfg = rules["plan"]
    settings = settings or {}
    budget = cfg.get("budget", 30) if budget is None else budget
    reuse = []
    daily = mode == "daily"
    pending = [c["name"] for c in selected["candidates"] if c["status"] == "needs_judgement"]
    queue, skipped = [], []
    extras = []
    used_c = set()
    keep = [c for c in selected["candidates"] if c["status"] == "keep"]
    keep.sort(key=lambda c: c.get("tier") != "우리" and c.get("group") != "우리")
    from . import daily as dailymod

    def ckeys(x):
        return set(compact(q) for q in [x.get("name"), x.get("google_name")] + list(x.get("merged") or []) if q)
    for c in keep:
        tier = "우리 이슈" if (c.get("tier") == "우리" or c.get("group") == "우리") else "함께 볼 만한 이슈"
        if daily and yday_record is not None:
            # 가볍게 돌기: 어제도 있었고 새로 뜸·커짐이 아니면 어제 이슈 기록을 옮기고 조회하지 않는다
            prev = dailymod.find_in_record(yday_record, ckeys(c), ckeys)
            dod = dailymod.day_over_day(ckeys(c), {"items": c.get("members") or []}, yday_gt,
                                        selected.get("captured_at")) if yday_gt is not None else {"status": None}
            if prev and prev.get("tf") and dod.get("status") not in (None, dailymod.NEW, dailymod.UP):
                reuse.append({"issue": c["name"], "dod": dod.get("status"), "from": prev.get("tf_checked") or yday_record.get("date"),
                              "why": "어제와 같거나 줄어 어제 이슈 기록을 옮김 (조회 안 함)"})
                for t in [c["name"]] + list(c.get("merged") or []):
                    used_c.add(compact(t))
                continue
        picked = []
        gname = compact(c.get("google_name") or "")
        for text in list(c.get("seed_terms") or []) + [c["name"]] + list(c.get("merged") or []) + list(c.get("aliases") or []):
            k = compact(text)
            if k in used_c:
                continue
            used_c.add(k)
            if gname and k == gname:
                # 구글 묶음 이름이 아는 이름과 다를 때(이름을 바꿔 이은 묶음) 그 이름으로는 조회하지 않는다:
                # '폴스타'로 조회해 0건이 나와 이슈를 뺀 일이 있었다 (12/17).
                skipped.append({"issue": c["name"], "seed": text, "why": "구글 묶음 이름 — 이슈 이름·묶인 검색어로 조회"})
                continue
            # 이슈 이름은 풀 키워드와 똑같이 걸렸으면(level 3) 흔한 말이 섞여도 시드 키워드로 쓴다.
            is_name = k == compact(c["name"])
            if not _specific(text, rules) and not (is_name and c.get("level", 0) >= 3 and len(tokens(text)) >= 2):
                skipped.append({"issue": c["name"], "seed": text, "why": "구체적이지 않은 말"})
                continue
            n = len(picked)
            item = {"kind": "trend_finder", "priority": tier, "issue": c["name"], "issue_id": c["id"], "seed": text,
                    "file": "tf_%s%s.json" % (slug(c["name"]), ("_%d" % n) if n else ""),
                    "call": _call(text, gl, cfg), "lima": _cost(cfg, "trend_finder")}
            picked.append(text)
            if n < cfg["max_seeds_per_issue"]:
                queue.append(item)
            else:
                extras.append(dict(item, priority="추가 시드 키워드"))
    # 지켜볼 목록: 급상승에 없어도 매 실행 trend_finder 기록 수를 본다 (이번 주 이슈 시드 키워드와 같은 말이면 건너뜀)
    for w in watch or []:
        term = w["term"] if isinstance(w, dict) else w
        if daily and compact(term) not in used_c:
            # 매일: 지켜볼 말은 급상승에 줄이 있으면 select 가 이슈 후보로 올려 위에서 조회된다. 줄이 없으면 조회하지 않는다.
            skipped.append({"issue": None, "seed": term, "why": "매일 실행: 오늘 급상승에 줄이 없어 조회하지 않음 (어제 기록을 보여 줌)"})
            continue
        if compact(term) in used_c:
            skipped.append({"issue": None, "seed": term, "why": "이번 주 이슈 시드 키워드와 같아 따로 조회하지 않음"})
            continue
        used_c.add(compact(term))
        queue.append({"kind": "trend_finder", "priority": "지켜볼 목록", "issue": None, "watch": term, "seed": term,
                      "file": watch_file(term), "call": _call(term, gl, cfg), "lima": _cost(cfg, "trend_finder")})
    # 원래 있던 수요: 풀 키워드 전체 + 기준 키워드의 월 검색량·검색자 (한 번에)
    #   매일(daily)에는 받지 않는다. 새 이슈 이름이 나온 날만 그 이름들의 월 검색량을 받는다 (주간·월간 정리 때 전체).
    kws = []
    if daily:
        have = set(compact(p["keyword"]) for p in pool or [])
        for c in keep:
            known = compact(c["name"]) in have or (yday_record and dailymod.find_in_record(yday_record, ckeys(c), ckeys))
            if not known and c["name"] not in kws:
                kws.append(c["name"])
    else:
        for k in list(settings.get("base_keywords") or []) + [p["keyword"] for p in (pool or [])]:
            if k and k not in kws:
                kws.append(k)
    kws = kws[:cfg.get("ki_max", 200)]
    if kws:
        queue.append({"kind": "keyword_info", "priority": "원래 있던 수요", "issue": None, "seed": "키워드 %d개" % len(kws),
                      "file": "ki.json", "call": _ki_call(kws, gl), "lima": _cost(cfg, "keyword_info")})
    else:
        skipped.append({"issue": None, "seed": "keyword_info", "why": "풀·기준 키워드가 없음"})
    seed = settings.get("journey_seed") if not daily else None
    if daily:
        skipped.append({"issue": None, "seed": "path_finder", "why": "매일 실행에서는 받지 않음 (주간·월간 정리 때 받음)"})
    elif seed:
        queue.append({"kind": "path_finder", "priority": "앞뒤 검색", "issue": None, "seed": seed, "file": "pf.json",
                      "call": _pf_call(seed, gl, cfg), "lima": _cost(cfg, "path_finder")})
    else:
        skipped.append({"issue": None, "seed": "path_finder", "why": "앞뒤 검색 시드 키워드(journey_seed)가 정해지지 않음"})
    if daily and not kws:
        skipped.append({"issue": None, "seed": "keyword_info", "why": "매일 실행: 새 이슈 이름이 없어 월 검색량을 받지 않음"})
    queue += extras
    queue.sort(key=lambda q: PRIORITY.index(q["priority"]))
    calls, cut, spent = [], [], 0
    for q in queue:
        if spent + q["lima"] <= budget:
            calls.append(q)
            spent += q["lima"]
        else:
            cut.append({"priority": q["priority"], "kind": q["kind"], "seed": q["seed"], "issue": q["issue"],
                        "why": "한도 %d리마를 넘음" % budget})
    seeds = [q for q in calls if q["kind"] == "trend_finder"]
    return {"mode": "issues", "pending_judgement": pending, "budget": budget, "seeds": seeds,
            "others": [q for q in calls if q["kind"] != "trend_finder"], "calls_list": calls,
            "cut": cut, "skipped": skipped, "calls": len(calls), "lima_estimate": spent,
            "run_mode": mode, "reuse": reuse, "quiet_target": cfg.get("quiet_target", 10)}


def plan_fallback(pool, rules, gl="kr"):
    """구글 트렌드가 막힌 주: 풀의 브랜드·제품·경쟁사 이름을 시드 키워드로 trend_finder 부터 시작한다."""
    cfg = rules["plan"]
    groups = cfg["fallback_groups"]
    seeds, skipped, seen = [], [], set()
    names = []
    for p in pool:
        if p["group"] not in groups:
            continue
        toks = tokens(p["keyword"])
        # 이름 하나로 된 말(브랜드·제품명)만. '하늘 ai 실험실' 같은 하위 페이지 말은 뺀다.
        if len(toks) > 2 or not _specific(p["keyword"], rules):
            continue
        names.append(p)
    names.sort(key=lambda p: groups.index(p["group"]))  # 같은 묶음 안에서는 풀에 적힌 순서
    for p in names:
        k = compact(p["keyword"])
        if k in seen:
            continue
        seen.add(k)
        if len(seeds) >= cfg["fallback_max"]:
            skipped.append({"issue": None, "seed": p["keyword"], "why": "전체 상한"})
            continue
        seeds.append({"issue": None, "issue_id": slug(p["keyword"]), "seed": p["keyword"], "group": p["group"],
                      "file": "tf_%s.json" % slug(p["keyword"]), "call": _call(p["keyword"], gl, cfg)})
    return {"mode": "fallback", "pending_judgement": [], "seeds": seeds, "skipped": skipped,
            "calls": len(seeds), "lima_estimate": len(seeds) * cfg["lima_per_call"]}


def add_monthly(res, rules, gl, budget, settings, pool):
    """구글 트렌드가 막힌 주(plan_fallback)에도 원래 있던 수요·앞뒤 검색을 한도 안에서 붙인다."""
    cfg = rules["plan"]
    budget = cfg.get("budget", 30) if budget is None else budget
    calls, cut, spent = [], [], 0
    for q in res["seeds"]:
        q.setdefault("priority", "우리 이슈" if q.get("group") == "우리" else "함께 볼 만한 이슈")
        q.setdefault("kind", "trend_finder")
        q.setdefault("lima", _cost(cfg, "trend_finder"))
    extra = []
    kws = []
    for k in list(settings.get("base_keywords") or []) + [p["keyword"] for p in (pool or [])]:
        if k and k not in kws:
            kws.append(k)
    if kws:
        extra.append({"kind": "keyword_info", "priority": "원래 있던 수요", "issue": None, "seed": "키워드 %d개" % len(kws[:cfg.get("ki_max", 200)]),
                      "file": "ki.json", "call": _ki_call(kws[:cfg.get("ki_max", 200)], gl), "lima": _cost(cfg, "keyword_info")})
    if settings.get("journey_seed"):
        extra.append({"kind": "path_finder", "priority": "앞뒤 검색", "issue": None, "seed": settings["journey_seed"],
                      "file": "pf.json", "call": _pf_call(settings["journey_seed"], gl, cfg), "lima": _cost(cfg, "path_finder")})
    queue = sorted(res["seeds"] + extra, key=lambda q: PRIORITY.index(q["priority"]))
    for q in queue:
        if spent + q["lima"] <= budget:
            calls.append(q)
            spent += q["lima"]
        else:
            cut.append({"priority": q["priority"], "kind": q["kind"], "seed": q["seed"], "issue": q.get("issue"),
                        "why": "한도 %d리마를 넘음" % budget})
    res.update({"budget": budget, "seeds": [q for q in calls if q["kind"] == "trend_finder"],
                "others": [q for q in calls if q["kind"] != "trend_finder"], "calls_list": calls, "cut": cut,
                "calls": len(calls), "lima_estimate": spent})
    return res


def settings_from(state=None, page_data=None):
    """다음 실행이 쓸 설정: 기록(state.settings)이 먼저, 없으면 지난 판 화면 데이터(기준 키워드·앞뒤 검색 시드 키워드)."""
    s = dict((state or {}).get("settings") or {})
    d = page_data or {}
    if not s.get("base_keywords") and d.get("base"):
        s["base_keywords"] = [b["kw"] for b in d["base"] if b.get("kw")]
    if not s.get("journey_seed") and (d.get("journey") or {}).get("seed"):
        s["journey_seed"] = d["journey"]["seed"]
    if not s.get("demo_keyword") and (d.get("demo") or {}).get("kw"):
        s["demo_keyword"] = d["demo"]["kw"]
    return s
