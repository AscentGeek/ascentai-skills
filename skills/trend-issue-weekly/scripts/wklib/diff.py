"""지난 기록과 이번 주 이슈 비교.

같은 이슈인지: 이름·합친 검색어(merged)·state 별칭 가운데 하나라도 띄어쓰기 무시하고 같으면 같다.

  새로 뜸  지난 기록에 없다
  계속     둘 다 있고, 이번에도 진행 중이며 검색 수 구간이 줄지 않았다
  잦아듦   둘 다 있지만, 이번에 끝났거나(진행 중 아님) 검색 수 구간이 줄었다
  사라짐   지난 기록에는 있는데 이번 목록에 없다
"""
from .text import compact, tokens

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
    # 1차: 이름·합친 검색어·별칭이 겹치는 것끼리
    first = {}
    for ci, i in enumerate(cur_issues):
        ks = _keys(i, alias_groups)
        for n, (pk, p) in enumerate(prev_keys):
            if n not in used and pk & ks:
                first[ci] = n
                used.add(n)
                break
    # 2차: 구글이 대표 이름을 바꾼 경우 — 이번 묶음의 묶인 검색어가 지난 이슈의 이름을 낱말로 품으면 잇는다
    #      ('폴스타' 묶음의 묶인 검색어 '뮤즈 ai' ⊇ 지난 이슈 '뮤즈'). 지난 이슈 이름은 두 글자 이상만.
    for ci, i in enumerate(cur_issues):
        if ci in first:
            continue
        rel = [[compact(t) for t in tokens(q)] for q in list(i.get("related") or []) + [i.get("google_name") or ""]]
        for n, (pk, p) in enumerate(prev_keys):
            if n in used:
                continue
            pt = [compact(t) for t in tokens(p.get("name") or "")]
            if not pt or len("".join(pt)) < 2:
                continue
            if any(len(rt) >= len(pt) and any(rt[k:k + len(pt)] == pt for k in range(len(rt) - len(pt) + 1)) for rt in rel) \
                    or set(compact(q) for q in i.get("related") or []) & pk:
                first[ci] = n
                used.add(n)
                break
    for ci, i in enumerate(cur_issues):
        hit = first.get(ci)
        if hit is None:
            out.append(dict(i, status=NEW, prev=None, change=None))
            continue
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
