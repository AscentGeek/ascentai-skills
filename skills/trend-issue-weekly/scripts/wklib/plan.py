"""이슈별 trend_finder 씨앗 목록과 예상 리마.

스크립트는 MCP 를 부르지 않는다. 이 목록을 보고 실행 중인 에이전트가 씨앗마다 한 번씩,
한 번에 하나씩 조회해서 raw/<file> 에 원문 그대로 저장한다.

씨앗 고르기
  - 이슈 이름부터, 다음은 합친 검색어 순서. 띄어쓰기만 다른 것은 하나로 본다.
  - 구체적인 말만: 한 글자, 흔한 말만으로 된 말('ai 무료')은 씨앗으로 쓰지 않는다.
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


def plan(selected, rules, gl="kr"):
    cfg = rules["plan"]
    pending = [c["name"] for c in selected["candidates"] if c["status"] == "needs_judgement"]
    seeds, skipped = [], []
    for c in selected["candidates"]:
        if c["status"] != "keep":
            continue
        picked, seen = [], set()
        for text in [c["name"]] + list(c.get("merged") or []):
            k = compact(text)
            if k in seen:
                continue
            seen.add(k)
            # 이슈 이름은 풀 키워드와 똑같이 걸렸으면(level 3) 흔한 말이 섞여도 씨앗으로 쓴다.
            is_name = k == compact(c["name"])
            if not _specific(text, rules) and not (is_name and c.get("level", 0) >= 3 and len(tokens(text)) >= 2):
                skipped.append({"issue": c["name"], "seed": text, "why": "구체적이지 않은 말"})
                continue
            if len(picked) >= cfg["max_seeds_per_issue"]:
                skipped.append({"issue": c["name"], "seed": text, "why": "이슈당 상한"})
                continue
            if len(seeds) >= cfg["max_seeds_total"]:
                skipped.append({"issue": c["name"], "seed": text, "why": "전체 상한"})
                continue
            picked.append(text)
            n = len(picked) - 1
            fname = "tf_%s%s.json" % (slug(c["name"]), ("_%d" % n) if n else "")
            seeds.append({"issue": c["name"], "issue_id": c["id"], "seed": text, "file": fname,
                          "call": _call(text, gl, cfg)})
    return {"mode": "issues", "pending_judgement": pending, "seeds": seeds, "skipped": skipped,
            "calls": len(seeds), "lima_estimate": len(seeds) * cfg["lima_per_call"]}


def plan_fallback(pool, rules, gl="kr"):
    """구글 트렌드가 막힌 주: 풀의 브랜드·제품·경쟁사 이름을 씨앗으로 trend_finder 부터 시작한다."""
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
