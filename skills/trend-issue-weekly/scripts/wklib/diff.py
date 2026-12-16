"""지난 기록과 이번 주 이슈 비교.

같은 이슈인지: 이름·합친 검색어(merged)·state 별칭 가운데 하나라도 띄어쓰기 무시하고 같으면 같다.

  새로 뜸  지난 기록에 없다
  계속     둘 다 있고, 이번에도 진행 중이며 검색 수 구간이 줄지 않았다
  잦아듦   둘 다 있지만, 이번에 끝났거나(진행 중 아님) 검색 수 구간이 줄었다
  사라짐   지난 기록에는 있는데 이번 목록에 없다
"""
from .text import compact

NEW, CONT, FADE, GONE = "새로 뜸", "계속", "잦아듦", "사라짐"
NO_PREV = "비교 없음"


def _keys(issue, alias_groups):
    ks = set(compact(x) for x in [issue.get("name")] + list(issue.get("merged") or []) if x)
    for g in alias_groups:
        gc = set(compact(x) for x in g)
        if ks & gc:
            ks |= gc
    return ks


def compare(prev_issues, cur_issues, aliases=()):
    """돌려줌: (cur 에 status·prev 를 붙인 새 목록, 사라진 지난 이슈 목록)"""
    alias_groups = [list(g) for g in aliases or []]
    if prev_issues is None:
        return [dict(i, status=NO_PREV, prev=None, change=None) for i in cur_issues], []
    prev_keys = [(_keys(p, alias_groups), p) for p in prev_issues]
    used = set()
    out = []
    for i in cur_issues:
        ks = _keys(i, alias_groups)
        hit = None
        for n, (pk, p) in enumerate(prev_keys):
            if n not in used and pk & ks:
                hit = n
                break
        if hit is None:
            out.append(dict(i, status=NEW, prev=None, change=None))
            continue
        used.add(hit)
        p = prev_keys[hit][1]
        pv, cv = p.get("volume"), i.get("volume")
        change = None
        if pv is not None and cv is not None:
            change = "up" if cv > pv else ("down" if cv < pv else "same")
        status = FADE if (not i.get("active") or change == "down") else CONT
        out.append(dict(i, status=status, change=change,
                        prev={"name": p.get("name"), "bucket": p.get("bucket"), "volume": pv,
                              "active": p.get("active"), "end": p.get("end")}))
    gone = [dict(p, status=GONE) for n, (_, p) in enumerate(prev_keys) if n not in used]
    return out, gone


def summary(cur, gone):
    c = {NEW: 0, CONT: 0, FADE: 0, GONE: len(gone), NO_PREV: 0}
    for i in cur:
        c[i["status"]] = c.get(i["status"], 0) + 1
    return c
