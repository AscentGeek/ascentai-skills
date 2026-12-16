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
                "tf_count", "merged", "status", "check"]

_PRE = re.compile(r"<pre\b[^>]*\bid\s*=\s*[\"']state[\"'][^>]*>(.*?)</pre>", re.S | re.I)
_D = re.compile(r"const\s+D\s*=\s*(\{.*?\});\s*\n", re.S)


class StateError(Exception):
    pass


def new_state(brand="", market="kr", pool=None, max_weeks=DEFAULT_MAX_WEEKS):
    return {"version": VERSION, "brand": brand, "market": market, "pool": pool or [], "aliases": [],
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
    return base


def _issue_record(i):
    rec = {k: i.get(k) for k in ISSUE_FIELDS}
    rec["merged"] = rec["merged"] or ([i["name"]] if i.get("name") else [])
    rec["check"] = rec["check"] or []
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
