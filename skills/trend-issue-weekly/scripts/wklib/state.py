"""기록(state) v2 · 페이지 안 <pre id="state"> 에 JSON 으로 들어간다.

페이지 한 장이 기록 저장소다. 예약 실행은 매번 빈 컴퓨터에서 시작하므로
  게시된 페이지 읽기 → extract() → 이번 주 붙이기(add_week) → embed() → 같은 주소로 다시 게시
순서로 기록을 잇는다. 급상승 원본 전체는 넣지 않는다(이슈로 고른 것만).

v1(손으로 만든 첫 실물: 스크립트 안 const D = {...} 의 D.state)도 읽어서 v2 로 올린다.
"""
import html as _html
import json
import re

VERSION = 2
DEFAULT_MAX_WEEKS = 26

ISSUE_FIELDS = ["id", "name", "group", "verdict", "bucket", "volume", "growth", "start", "end", "active",
                "tf_count", "merged", "status", "check", "related", "google_name"]

_PRE = re.compile(r"<pre\b[^>]*\bid\s*=\s*[\"']state[\"'][^>]*>(.*?)</pre>", re.S | re.I)
_D = re.compile(r"const\s+D\s*=\s*(\{.*?\});\s*\n", re.S)


class StateError(Exception):
    pass


def new_state(brand="", market="kr", pool=None, max_weeks=DEFAULT_MAX_WEEKS):
    """v2 칸. exclude · field 는 뒤에 더한 칸이라 옛 기록에는 없을 수 있다(upgrade 가 채운다).

    exclude  브랜드 이름이 다른 뜻으로 쓰일 때 빼는 말 [{"word", "why"}] (보험사 이름 ↔ 같은 이름의 e스포츠 팀)
    field    고객 분야 {"name": "식음료", "gt_categories": [5]} · 구글 분류 번호로 같은 분야 이슈를 찾는다
    """
    return {"version": VERSION, "brand": brand, "market": market, "pool": pool or [], "aliases": [],
            "exclude": [], "field": {"name": "", "gt_categories": []}, "watch": [],
            "weeks": [], "last_volume_month": None, "volumes": {}, "max_weeks": max_weeks}


def upgrade(st):
    """v1 → v2. 이미 v2 면 빠진 칸만 채운다."""
    if not isinstance(st, dict):
        raise StateError("state 가 객체가 아님")
    v = st.get("version", 1)
    if v == 1:
        out = new_state()
        for w in st.get("weeks", []):
            wk = w.get("week") or [None, None]
            out["weeks"].append({"start": wk[0], "end": wk[1], "captured_at": None, "gt_total": None,
                                 "source": "google_trends",
                                 "issues": [_issue_record(i) for i in w.get("issues", [])]})
        return out
    if v != VERSION:
        raise StateError("모르는 state 버전: %r" % v)
    base = new_state()
    base.update(st)
    for p in base.get("pool") or []:
        p.setdefault("origin", "직접 넣음")
    return base


def _issue_record(i):
    rec = {k: i.get(k) for k in ISSUE_FIELDS}
    rec["merged"] = rec["merged"] or ([i["name"]] if i.get("name") else [])
    rec["check"] = rec["check"] or []
    rec["related"] = list(rec.get("related") or [])[:12]  # 다음 실행의 새 이름 후보 근거
    if rec["bucket"] is None and rec["volume"] is not None:
        from .text import bucket_label
        rec["bucket"] = bucket_label(rec["volume"])
    return rec


def extract(page_html):
    """게시된 페이지 HTML → state(v2). 없으면 StateError."""
    m = _PRE.search(page_html)
    if m and m.group(1).strip():
        raw = _html.unescape(m.group(1)).strip()
        try:
            return upgrade(json.loads(raw))
        except ValueError as e:
            raise StateError("state JSON 을 읽지 못함: %s" % e)
    m = _D.search(page_html)
    if m:
        try:
            d = json.loads(m.group(1))
        except ValueError as e:
            raise StateError("페이지 데이터(const D)를 읽지 못함: %s" % e)
        if isinstance(d.get("state"), dict):
            return upgrade(d["state"])
    raise StateError("페이지에 <pre id=\"state\"> 가 없음")


def dumps(st):
    return json.dumps(st, ensure_ascii=False, separators=(",", ":"), sort_keys=False)


def embed(page_html, st):
    """페이지 안 state 칸을 채운다. 자리표시 /*STATE*/ 또는 기존 <pre id="state">."""
    body = _html.escape(dumps(st), quote=False)
    if "/*STATE*/" in page_html:
        return page_html.replace("/*STATE*/", body, 1)
    if _PRE.search(page_html):
        return _PRE.sub(lambda m: m.group(0)[:m.group(0).index(">") + 1] + body + "</pre>", page_html, count=1)
    raise StateError("페이지에 state 자리가 없음")


def last_week(st, before_end=None):
    """비교 기준 주. before_end 와 같은 주(재실행)는 건너뛴다."""
    for w in reversed(st.get("weeks", [])):
        if before_end and w.get("end") == before_end:
            continue
        return w
    return None


def add_week(st, week):
    """같은 끝 날짜의 주가 있으면 바꿔 끼운다(같은 주 재실행). 상한을 넘으면 오래된 주부터 버린다."""
    week = dict(week)
    week["issues"] = [_issue_record(i) for i in week.get("issues", [])]
    weeks = [w for w in st.get("weeks", []) if w.get("end") != week.get("end")]
    weeks.append(week)
    weeks.sort(key=lambda w: w.get("end") or "")
    cap = int(st.get("max_weeks") or DEFAULT_MAX_WEEKS)
    st["weeks"] = weeks[-cap:]
    return st


def merge_aliases(st, groups):
    """합친 이슈 이름 묶음을 state 에 쌓는다. 다음 주 select 가 같은 이슈로 합친다."""
    have = [list(g) for g in st.get("aliases", [])]
    for g in groups or []:
        g = [x for x in g if x]
        if len(g) < 2:
            continue
        hit = [h for h in have if set(h) & set(g)]
        if hit:
            for h in hit:
                for x in g:
                    if x not in h:
                        h.append(x)
        else:
            have.append(list(g))
    st["aliases"] = have
    return st


def volumes_from_ki(rows, pool_keywords):
    """keyword_info 결과 → (마지막 달, {풀 키워드: 그 달 합계}). 합계가 있는 마지막 달을 쓴다."""
    months = set()
    by = {}
    for r in rows:
        by[r.get("keyword")] = r
        for x in r.get("monthly_volume") or []:
            if x.get("total") is not None:
                months.add(x["month"])
    if not months:
        return None, {}
    last = max(months)
    vols = {}
    for kw in pool_keywords:
        r = by.get(kw)
        if not r:
            continue
        for x in r.get("monthly_volume") or []:
            if x.get("month") == last and x.get("total") is not None:
                vols[kw] = x["total"]
    return last, vols


def merge_exclude(st, items):
    """빼는 말을 쌓는다. items: ["말"] 또는 [{"word", "why"}]."""
    have = {x["word"]: x for x in st.get("exclude") or []}
    for it in items or []:
        if isinstance(it, str):
            it = {"word": it, "why": ""}
        w = (it.get("word") or "").strip()
        if w and w not in have:
            have[w] = {"word": w, "why": it.get("why", "")}
        elif w and it.get("why") and not have[w].get("why"):
            have[w]["why"] = it["why"]
    st["exclude"] = list(have.values())
    return st


def add_pool_terms(st, terms, week_end):
    """판정으로 남긴 새 이름을 풀에 더한다 (origin '이슈에서 추가됨'). 이미 있으면 그대로 둔다.
    terms: [{"keyword", "group", "why"}]. 돌려줌: 새로 더한 키워드 목록."""
    from .text import compact
    have = set(compact(p["keyword"]) for p in st.get("pool") or [])
    added = []
    for t in terms or []:
        if isinstance(t, str):
            t = {"keyword": t}
        kw = (t.get("keyword") or "").strip()
        if not kw or compact(kw) in have:
            continue
        have.add(compact(kw))
        st.setdefault("pool", []).append({
            "keyword": kw, "group": t.get("group") or "지켜봄", "category": t.get("category", ""),
            "brand": st.get("brand", ""), "market": st.get("market", "kr"), "aliases": [],
            "origin": "이슈에서 추가됨", "added": week_end, "why": t.get("why", "")})
        added.append(kw)
    return added


_DPAGE = re.compile(r"const\s+D\s*=\s*(\{.*?\});\s*\n", re.S)


def extract_page_data(page_html):
    """게시된 페이지의 화면 데이터(const D). 이번 주에 새로 받지 않은 칸을 이어 붙일 때 쓴다. 없으면 None."""
    m = _DPAGE.search(page_html or "")
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except ValueError:
        return None


def active_watch(st):
    return [w for w in st.get("watch") or [] if not w.get("removed")]


def merge_watch(st, add=None, remove=None, today="", cap=10):
    """지켜볼 목록(watch). 풀과 따로 둔다: 사용자가 넣은 이슈·키워드와 넣은 날.
    뺀 키워드는 지우지 않고 '뺀 날'(removed)만 남긴다 (월간 정리에서 다시 볼 수 있게). 다시 넣으면 removed 를 지운다.
    상한은 지켜보는 중인 말만 센다. 상한을 넘는 추가는 받지 않고 경고를 돌려준다."""
    from .text import compact
    watch = [dict(w) for w in st.get("watch") or []]
    warnings = []
    rm = set(compact(x) for x in remove or [] if x)
    for w in watch:
        if compact(w["term"]) in rm and not w.get("removed"):
            w["removed"] = today or "removed"
    for a in add or []:
        if isinstance(a, str):
            a = {"term": a}
        term = (a.get("term") or "").strip()
        if not term or compact(term) in rm:
            continue
        old = next((w for w in watch if compact(w["term"]) == compact(term)), None)
        active = [w for w in watch if not w.get("removed")]
        if old and not old.get("removed"):
            continue
        if len(active) >= cap:
            warnings.append("지켜볼 목록이 상한(%d개)이라 '%s'를 넣지 않음 · 먼저 하나를 빼기(WATCH_REMOVE)" % (cap, term))
            continue
        if old:
            old.pop("removed", None)
            old["readded"] = today
            continue
        watch.append({"term": term, "added": today, "why": a.get("why", "")})
    st["watch"] = watch
    return warnings
