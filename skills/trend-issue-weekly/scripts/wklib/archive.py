"""급상승 목록 쌓기 · 다시 읽기.

구글 트렌드 급상승 화면은 '지금부터 7일'만 보여 주고 지난주를 다시 볼 수 없다. 읽을 때마다 하루 한 파일로 쌓으면
다시 볼 수 있다. 클라우드 실행은 VM 이 사라지므로 파일은 게시되는 아티팩트에 딸린 자료 파일로 올린다.

    data/gt/<나라>/<YYYY-MM-DD>.csv      (같은 날 재실행은 덮어씀)

열: keyword · start · end · active · bucket · volume · growth · related(' | ') · category_ids(' ') · captured_at
state 에는 쌓인 파일 목록(날짜 · 나라 · 줄 수 · 경로)만 둔다.

쓰는 곳
  - 7일 창에서 밀려난 줄 구분: 지난 파일에 있던 줄이 이번 목록에 없을 때, 시작 시각이 이번 창 시작보다 앞이면
    "창에서 밀려남"(끝났다는 뜻 아님), 아니면 "목록에서 빠짐"
  - 이슈의 최고 구간: 쌓인 파일 전체에서 가장 큰 구간
  - 지난 기간 다시 뽑기(period): 그 기간에 시작한 줄을 모아 한 목록으로 (월간 정리의 재료)
"""
import csv
import datetime as dt
import io
import os
import re

from .text import bucket_label, compact

COLUMNS = ["keyword", "start", "end", "active", "bucket", "volume", "growth", "related", "category_ids", "captured_at"]
_NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})\.csv$")
WINDOW_PUSHED = "창에서 밀려남"
LIST_DROPPED = "목록에서 빠짐"


def rel_path(geo, date):
    return "data/gt/%s/%s.csv" % (geo.lower(), date)


def to_csv(gt):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(COLUMNS)
    for it in gt["items"]:
        w.writerow([it["keyword"], it.get("start") or "", it.get("end") or "", "1" if it.get("active") else "0",
                    it.get("bucket") or bucket_label(it.get("volume")), "" if it.get("volume") is None else it["volume"],
                    "" if it.get("growth") is None else it["growth"], " | ".join(it.get("related") or []),
                    " ".join(str(c) for c in it.get("category_ids") or []), gt.get("captured_at", "")])
    return buf.getvalue()


def write_day(gt, root, geo=None, date=None):
    """정규화된 급상승 목록(gt.load 결과) → root/data/gt/<나라>/<날짜>.csv. 돌려줌: (상대 경로, 줄 수)"""
    geo = (geo or gt.get("geo") or "").lower()
    if not re.fullmatch(r"[a-z]{2}", geo):
        raise ValueError("나라를 모름 (geo=%r) · --geo 로 정하기" % geo)
    date = date or (gt.get("captured_at") or "")[:10]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date or ""):
        raise ValueError("받은 날짜를 모름: captured_at=%r" % gt.get("captured_at"))
    rel = rel_path(geo, date)
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(to_csv(gt))
    return rel, len(gt["items"])


def read_day(path):
    """CSV → gt.load 와 같은 모양 {captured_at, geo, count, items}"""
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    items = []
    cap = ""
    for r in rows:
        vol = int(r["volume"]) if (r.get("volume") or "").isdigit() else None
        gr = r.get("growth") or ""
        items.append({"keyword": r["keyword"], "start": r.get("start") or "", "end": r.get("end") or "",
                      "active": r.get("active") == "1", "volume": vol, "bucket": r.get("bucket") or bucket_label(vol),
                      "growth": int(gr) if gr.lstrip("-").isdigit() else None,
                      "related": [x for x in (r.get("related") or "").split(" | ") if x],
                      "category_ids": [int(x) for x in (r.get("category_ids") or "").split() if x.isdigit()]})
        cap = cap or r.get("captured_at") or ""
    geo = os.path.basename(os.path.dirname(path)).upper()
    return {"captured_at": cap, "geo": geo, "count": len(items), "items": items, "has_growth": True,
            "date": os.path.basename(path)[:10]}


def scan(root, geo=None):
    """root/data/gt/<나라>/*.csv → [{date, geo, rows, path}] 날짜순."""
    base = os.path.join(root, "data", "gt")
    out = []
    if not os.path.isdir(base):
        return out
    for g in sorted(os.listdir(base)):
        if geo and g.lower() != geo.lower():
            continue
        d = os.path.join(base, g)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            m = _NAME.match(f)
            if not m:
                continue
            with open(os.path.join(d, f), encoding="utf-8") as fh:
                n = max(0, sum(1 for _ in fh) - 1)
            out.append({"date": m.group(1), "geo": g.lower(), "rows": n, "path": rel_path(g, m.group(1))})
    return out


def merge_index(old, new):
    """state.archive 목록 합치기 (같은 날짜·나라는 새 것으로)."""
    by = {(e["geo"], e["date"]): e for e in old or []}
    for e in new or []:
        by[(e["geo"], e["date"])] = dict(e)
    return sorted(by.values(), key=lambda e: (e["geo"], e["date"]))


def wanted(index, geo, before_date, days=35):
    """다음 실행이 아티팩트에서 읽어 올 지난 파일 경로 (최근 days 일, 오늘 것 제외)."""
    out = []
    try:
        lim = (dt.date.fromisoformat(before_date) - dt.timedelta(days=days)).isoformat()
    except ValueError:
        lim = ""
    for e in index or []:
        if e["geo"] == geo.lower() and lim <= e["date"] < before_date:
            out.append(e["path"])
    return out


def load_days(root, geo):
    """root 아래 그 나라 파일 전부 → {날짜: gt}"""
    out = {}
    for e in scan(root, geo):
        out[e["date"]] = read_day(os.path.join(root, e["path"]))
    return out


def _ts(s):
    try:
        t = dt.datetime.fromisoformat(s)
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone(dt.timedelta(hours=9)))


def window_start(captured_at, hours=168):
    t = _ts(captured_at)
    return (t - dt.timedelta(hours=hours)) if t else None


def history_for(keys, days, current, captured_at):
    """이슈 하나(검색어 비교 키 묶음)의 쌓인 자료 요약.

    peak:  쌓인 파일 전체(+ 이번 목록)에서 가장 큰 구간의 줄
    gone:  지난 파일에 있었는데 이번 목록에 없는 줄 — 창에서 밀려남 / 목록에서 빠짐
    """
    keys = set(k for k in keys if k)
    cur_ids = set((compact(it["keyword"]), it.get("start")) for it in current["items"])
    ws = window_start(captured_at)
    seen = {}
    for date in sorted(days):
        for it in days[date]["items"]:
            if compact(it["keyword"]) not in keys:
                continue
            k = (compact(it["keyword"]), it.get("start"))
            prev = seen.get(k)
            if prev is None or (it.get("volume") or 0) >= (prev["volume"] or 0):
                seen[k] = dict(it, seen=date)
            else:
                seen[k]["seen"] = date  # 마지막으로 본 날
    for it in current["items"]:
        if compact(it["keyword"]) in keys:
            k = (compact(it["keyword"]), it.get("start"))
            if k not in seen or (it.get("volume") or 0) >= (seen[k]["volume"] or 0):
                seen[k] = dict(it, seen=(captured_at or "")[:10])
    if not seen:
        return None
    peak = max(seen.values(), key=lambda r: (r.get("volume") or 0))
    gone = []
    for k, r in seen.items():
        if k in cur_ids:
            continue
        st = _ts(r.get("start"))
        why = WINDOW_PUSHED if (ws and st and st < ws) else LIST_DROPPED
        gone.append({"kw": r["keyword"], "start": r.get("start"), "end": r.get("end"), "bucket": r.get("bucket"),
                     "volume": r.get("volume"), "last_seen": r["seen"], "why": why})
    gone.sort(key=lambda g: -(g["volume"] or 0))
    return {"peak": {"kw": peak["keyword"], "bucket": peak.get("bucket"), "volume": peak.get("volume"),
                     "start": peak.get("start"), "seen": peak["seen"], "in_current": (compact(peak["keyword"]), peak.get("start")) in cur_ids},
            "gone": gone[:8], "files": len(days)}


def period(days, start, end):
    """쌓인 파일에서 [start, end] 기간에 시작한 줄을 모아 한 목록으로. 같은 줄(검색어·시작)은 가장 큰 구간과
    마지막으로 본 끝 시각으로 합친다. 돌려줌: gt.load 와 같은 모양 (select·build 에 그대로 넣을 수 있다)."""
    rows = {}
    files = []
    for date in sorted(days):
        files.append(date)
        for it in days[date]["items"]:
            s = (it.get("start") or "")[:10]
            if not (start <= s <= end):
                continue
            k = (compact(it["keyword"]), it.get("start"))
            r = rows.get(k)
            if r is None:
                rows[k] = dict(it, first_seen=date, last_seen=date)
            else:
                if (it.get("volume") or 0) > (r.get("volume") or 0):
                    r.update({"volume": it["volume"], "bucket": it["bucket"], "growth": it.get("growth")})
                r.update({"end": it.get("end") or r.get("end"), "active": it.get("active"), "last_seen": date})
                for q in it.get("related") or []:
                    if q not in r["related"]:
                        r["related"].append(q)
    items = sorted(rows.values(), key=lambda r: (-(r.get("volume") or 0), r.get("start") or ""))
    gaps = coverage_gaps(files, start, end)
    geo = next((d.get("geo") for d in days.values()), "")
    return {"source": "쌓인 급상승 파일 %s ~ %s 에서 다시 뽑음" % (start, end), "geo": geo,
            "captured_at": "%sT23:59+09:00" % end, "period": [start, end], "files": files,
            "count": len(items), "items": items, "uncovered": gaps}


def coverage_gaps(files, start, end, window_days=7):
    """파일 하나는 받은 날부터 7일 앞까지를 덮는다. [start, end] 가운데 어느 파일도 안 덮는 날 목록."""
    try:
        d0, d1 = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    except ValueError:
        return []
    cover = set()
    for f in files:
        try:
            fd = dt.date.fromisoformat(f)
        except ValueError:
            continue
        for k in range(window_days + 1):
            cover.add((fd - dt.timedelta(days=k)).isoformat())
    out, d = [], d0
    while d <= d1:
        if d.isoformat() not in cover:
            out.append(d.isoformat())
        d += dt.timedelta(days=1)
    return out
