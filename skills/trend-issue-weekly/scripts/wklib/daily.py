"""매일 브리핑 · 이슈를 세 칸으로 나누고 어제 대비를 붙인다.

칸
  직접      우리 브랜드·제품과 직접 이어지는 이슈 (묶음 '우리')
  카테고리  고객사가 관심 가질 카테고리에서 뜬 것 (묶음 '카테고리' · '같은 분야')
  살펴볼    직접 관련은 없지만 살펴볼 만한 것 (경쟁 · 지켜봄 · 고민 · 새 이름 후보 등)

어제 대비 (쌓인 급상승 파일 중 오늘보다 앞선 가장 최근 날짜 = '어제')
  새로 뜸   어제 목록에 이 이슈의 줄이 없었다
  이어짐    어제도 있었고 검색 수 구간이 같다
  커짐      검색 수 구간이 커졌다
  식음      구간이 줄었거나, 어제는 진행 중이던 급상승이 오늘은 모두 끝났다
  7일 범위에서 밀려남  어제의 큰 줄이 오늘 목록에서 빠졌는데 그 줄의 시작이 오늘 7일 범위보다 앞이다(끝났다는 뜻은 아님)
  어제 기록이 없으면 status=None, 글은 '비교할 어제 기록 없음'
"""
from . import archive as archmod
from .text import compact

DIRECT, CATEGORY, LOOK = "직접", "카테고리", "살펴볼"
NEW, CONT, UP, DOWN, PUSHED = "새로 뜸", "이어짐", "커짐", "식음", "7일 범위에서 밀려남"
NO_YESTERDAY = "비교할 어제 기록 없음"


def tier_of(issue):
    g = issue.get("group")
    if g == "우리":
        return DIRECT
    if g in ("카테고리", "같은 분야"):
        return CATEGORY
    return LOOK


def yesterday_of(days, today):
    ds = sorted(d for d in days if d < today)
    return ds[-1] if ds else None


def _rows(gt_items, keys):
    return [it for it in gt_items if compact(it["keyword"]) in keys]


def day_over_day(keys, today_gt, yday_gt, captured_at):
    """돌려줌: {"status", "label", "prev_bucket", "prev_volume", "note"}"""
    if yday_gt is None:
        return {"status": None, "label": NO_YESTERDAY}
    t = _rows(today_gt["items"], keys)
    y = _rows(yday_gt["items"], keys)
    if not y:
        return {"status": NEW, "label": NEW}
    ymax = max(y, key=lambda r: r.get("volume") or 0)
    base = {"prev_bucket": ymax.get("bucket"), "prev_volume": ymax.get("volume")}
    ws = archmod.window_start(captured_at)
    t_ids = set((compact(r["keyword"]), r.get("start")) for r in t)
    ymax_gone = (compact(ymax["keyword"]), ymax.get("start")) not in t_ids
    ymax_pushed = ymax_gone and ws and archmod._ts(ymax.get("start")) and archmod._ts(ymax["start"]) < ws
    if not t:
        if ymax_pushed:
            return dict(base, status=PUSHED, label=PUSHED,
                        note="어제의 '%s' 줄(%s 시작)이 오늘 7일 범위 밖으로 나감" % (ymax["keyword"], (ymax.get("start") or "")[5:16].replace("T", " ")))
        return dict(base, status=DOWN, label=DOWN, note="오늘 급상승 목록에 줄이 없음")
    tmax = max(t, key=lambda r: r.get("volume") or 0)
    tv, yv = tmax.get("volume") or 0, ymax.get("volume") or 0
    if tv > yv:
        return dict(base, status=UP, label=UP)
    if tv < yv:
        if ymax_pushed:
            return dict(base, status=PUSHED, label=PUSHED,
                        note="어제의 큰 줄('%s', %s 시작, %s)이 7일 범위 밖으로 나가 오늘 값이 작게 보임" % (
                            ymax["keyword"], (ymax.get("start") or "")[5:16].replace("T", " "), ymax.get("bucket")))
        return dict(base, status=DOWN, label=DOWN)
    if not any(r.get("active") for r in t) and any(r.get("active") for r in y):
        return dict(base, status=DOWN, label=DOWN, note="어제는 진행 중이던 급상승이 오늘은 끝남")
    return dict(base, status=CONT, label=CONT)


def gone_since_yesterday(yday_record, today_issues, keys_of, days, gt, captured_at):
    """어제 브리핑에 있었는데 오늘 없는 이슈와 그 까닭."""
    if not yday_record:
        return []
    today_keys = set()
    for i in today_issues:
        today_keys |= keys_of(i)
    out = []
    for p in yday_record.get("issues") or []:
        ks = keys_of(p)
        if ks & today_keys:
            continue
        h = archmod.history_for(ks, days, gt, captured_at) if days else None
        why = "오늘 목록에 없음"
        if h and h["gone"]:
            why = PUSHED if all(g["why"] == archmod.WINDOW_PUSHED for g in h["gone"]) else "목록에서 빠짐"
        out.append({"name": p.get("name"), "tier": p.get("tier"), "bucket": p.get("bucket"), "why": why})
    return out


def headline(brand, issues, feed=()):
    """오늘 한 줄: 우리 브랜드·제품에 직접 걸린 이슈가 있는지부터."""
    direct = [i for i in issues if i["tier_daily"] == DIRECT]
    cat = [i for i in issues if i["tier_daily"] == CATEGORY] + list(feed or [])
    look = [i for i in issues if i["tier_daily"] == LOOK]
    who = brand or "우리 브랜드"
    if direct:
        names = ", ".join('"%s"' % i["name"] for i in direct[:3])
        first = "오늘 %s·제품과 직접 걸린 이슈가 %d건 있어요: %s." % (who, len(direct), names)
    else:
        first = "오늘은 %s·제품과 직접 걸린 이슈가 없어요." % who
    rest = []
    if cat:
        rest.append("카테고리 이슈 %d건" % len(cat))
    if look:
        rest.append("살펴볼 만한 것 %d건" % len(look))
    return first + ((" " + ", ".join(rest) + "이 있어요.") if rest else " 카테고리에서도 눈에 띄는 이슈가 없는 조용한 날이에요.")


# ---------- 매일 기록 파일 data/daily/<날짜>.json ----------
TF_KEYS = ("tf_count", "tf_total", "tf_top", "tf_kws", "links", "tf_days")


def record_of(data, plan_res=None):
    """그날 브리핑의 기록. 주간·월간·질문 답변이 이 파일만 읽어도 되게 한다."""
    issues = []
    for i in data["issues"]:
        issues.append({
            "id": i.get("id"), "name": i["name"], "tier": i.get("tier_daily"), "group": i.get("group"),
            "verdict": i.get("verdict"), "line": i.get("line", ""), "why": i.get("why", ""),
            "bucket": i.get("bucket"), "volume": i.get("volume"), "growth": i.get("growth"),
            "start": i.get("start"), "end": i.get("end"), "active": i.get("active"), "in_gt": i.get("in_gt"),
            "merged": i.get("merged") or [], "related": (i.get("related") or [])[:12], "google_name": i.get("google_name", ""),
            "dod": i.get("dod"),
            "tf": ({k: i.get(k) for k in TF_KEYS} if i.get("tf_loaded") else None),
            "tf_checked": i.get("tf_checked") or (data.get("date") if i.get("tf_loaded") and not i.get("tf_reused") else None),
        })
    calls = []
    if plan_res:
        calls = [{"kind": q.get("kind", "trend_finder"), "priority": q.get("priority"), "seed": q.get("seed"),
                  "lima": q.get("lima")} for q in plan_res.get("calls_list") or []]
    return {"version": 1, "date": data.get("date"), "captured_at": data.get("captured"), "brand": data.get("brand"),
            "market": data.get("market"), "yesterday": data.get("yesterday"), "gt_total": data.get("gt_total"),
            "headline": data.get("headline"), "issues": issues,
            "watch": [{"term": w["term"], "gt": w.get("gt"), "tf_count": w.get("tf_count"),
                       "tf_checked": w.get("tf_checked") or (data.get("date") if w.get("tf_count") is not None else None)}
                      for w in data.get("watch") or []],
            "gone": data.get("gone_daily") or [], "calls": calls,
            "category_feed": [dict(r, tier=CATEGORY, feed=True) for r in data.get("category_feed") or []],
            "lima": (plan_res or {}).get("lima_estimate"), "reused": (plan_res or {}).get("reuse") or []}


def find_in_record(record, keys, keys_of):
    for p in (record or {}).get("issues") or []:
        if keys_of(p) & keys:
            return p
    return None


# ---------- 카테고리 칸: 고객 분야(구글 분류)의 그날 급상승 (조회 없음) ----------
def category_feed(gt, rules, field_cats, exclude_words, taken_keys, drops, yday_gt, captured_at, cap=5):
    """풀 키워드에 걸리지 않아도, 그날 고객 분야 분류에서 큰 급상승을 검색 수 구간 큰 순으로.
    trend_finder 를 부르지 않는다 — 급상승 목록 값(검색어 · 구간 · 시작·끝 · 묶인 검색어)과 어제 대비만.
    taken_keys: 이미 직접 관련·살펴볼 만한 것·카테고리 이슈로 있는 말 (그쪽에만 둔다)
    drops: 에이전트 판정으로 뺄 이름 {compact 이름: 이유}
    돌려줌: (보여 줄 줄, 뺀 줄[{name, why}])"""
    import re
    from . import select as selmod
    if not field_cats:
        return [], []
    items = gt["items"]
    groups = selmod.cluster(items, rules)
    rows, dropped = [], []
    for g in groups:
        members = [items[j] for j in g]
        cats = set(c for it in members for c in it["category_ids"])
        if not cats & set(field_cats):
            continue
        main = members[0]
        keys = set(compact(it["keyword"]) for it in members)
        name = main["keyword"]
        if keys & taken_keys:
            continue
        related = []
        for it in members:
            for q in [it["keyword"]] + it["related"]:
                if q not in related and q != name:
                    related.append(q)
        why = ""
        hit = next((d for k, d in drops.items() if k in keys), None)
        if hit is not None:
            why = "에이전트 판정으로 뺌" + (": " + hit if hit else "")
        else:
            blob = " ".join(compact(t) for t in [name] + related)
            ex = next((w for w in exclude_words if compact(w) and compact(w) in blob), None)
            if ex:
                why = "빼는 말 '%s'" % ex
            else:
                for pat in rules["noise"].get("patterns", []):
                    if re.search(pat, name, flags=re.I):
                        why = "잡음 패턴 '%s'" % pat
                        break
        row = {"name": name, "merged": [it["keyword"] for it in members], "bucket": main["bucket"], "volume": main["volume"],
               "growth": main.get("growth"), "start": main["start"], "end": main["end"], "active": main["active"],
               "related": related[:6], "category_ids": sorted(cats)}
        if why:
            dropped.append({"name": name, "bucket": main["bucket"], "why": why})
            continue
        row["dod"] = day_over_day(keys, gt, yday_gt, captured_at)
        rows.append(row)
    rows.sort(key=lambda r: (-(r["volume"] or 0), not r["active"], r["start"] or ""))
    over = rows[cap:]
    for r in over:
        dropped.append({"name": r["name"], "bucket": r["bucket"], "why": "카테고리 칸 상한(%d건) 밖" % cap})
    return rows[:cap], dropped
