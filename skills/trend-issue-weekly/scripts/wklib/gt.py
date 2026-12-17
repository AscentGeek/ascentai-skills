"""구글 트렌드 '급상승' 목록 받기와 읽기.

받기: https://trends.google.com/trending?geo=KR&hours=168 페이지 한 번 요청.
목록 전체가 HTML 안 AF_initDataCallback(key ds:0) 블록에 들어 있다. 브라우저가 필요 없다.
(regular-check-runs/gt-reader/gt_trending.py 를 옮겨 온 것. 열 순서는 2026-12-16 확인.)

읽기: 두 가지 파일 모양을 같은 항목 모양으로 맞춘다.
  - fetch 가 쓴 파일 (volume · growth_pct · active · category_ids 가 있음)
  - 화면 내보내기 CSV 를 옮긴 파일 (bucket '5만+' · ongoing · end=None, 평소 대비·카테고리 없음)
"""
import datetime as dt
import json
import os
import urllib.error
import urllib.parse
import urllib.request

from .text import bucket_label, bucket_to_volume

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
LANG = {"KR": "ko-KR,ko;q=0.9", "JP": "ja-JP,ja;q=0.9", "US": "en-US,en;q=0.9"}
TZ = {"KR": 9.0, "JP": 9.0, "US": -5.0}


class FetchError(Exception):
    def __init__(self, code, reason):
        super().__init__(reason)
        self.code = code
        self.reason = reason


def _request(geo, hours, category, timeout=40):
    q = {"geo": geo, "hours": str(hours)}
    if category:
        q["category"] = str(category)
    url = "https://trends.google.com/trending?" + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, headers={"Accept-Language": LANG.get(geo, "en-US,en;q=0.9"),
                                               "User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return url, r.status, r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        raise FetchError(2, "HTTP %s %s" % (e.code, e.reason))
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise FetchError(2, "NETWORK %s" % (getattr(e, "reason", None) or e))


def parse_page(html):
    """페이지 HTML → 행 목록. 블록이 없으면 None."""
    key = "AF_initDataCallback({key: 'ds:0'"
    i = html.find(key)
    if i < 0:
        return None
    blk = html[i:html.find("</script>", i)]
    a = blk.find("data:") + 5
    b = blk.rfind(", sideChannel")
    data = json.loads(blk[a:b])
    lists = [x for x in data if isinstance(x, list)]
    return max(lists, key=len) if lists else []


def _iso(ts, tz):
    if not ts:
        return ""
    return dt.datetime.fromtimestamp(ts[0], tz).isoformat(timespec="minutes")


def rows_to_items(rows, tz):
    out = []
    for r in rows:
        out.append({
            "keyword": r[0], "geo": r[2], "start": _iso(r[3], tz), "end": _iso(r[4], tz),
            "active": not r[4], "volume": r[6], "bucket": "%d+" % r[6] if r[6] is not None else "",
            "growth_pct": r[8], "related": r[9] or [], "category_ids": r[10] or [],
            "news_count": len(r[11] or []),
        })
    return out


def fetch(geo="KR", hours=168, category=0, out_dir=".", now=None):
    """한 번 요청해서 파일로 쓴다. 실패하면 FetchError(code, 한 줄 사유)."""
    geo = geo.upper()
    url, status, html = _request(geo, hours, category)
    try:
        rows = parse_page(html)
    except (ValueError, IndexError) as e:
        raise FetchError(4, "PARSE_ERROR status=%s %s" % (status, e))
    if rows is None:
        raise FetchError(3, "NO_DATA status=%s size=%d (목록 블록이 페이지에 없음)" % (status, len(html)))
    if not rows:
        raise FetchError(3, "EMPTY status=%s (목록이 0건)" % status)
    tz = dt.timezone(dt.timedelta(hours=TZ.get(geo, 0.0)))
    now = now or dt.datetime.now(tz)
    items = rows_to_items(rows, tz)
    os.makedirs(out_dir, exist_ok=True)
    stem = "gt_%s_%dh_%s%s" % (geo.lower(), hours, ("c%d_" % category) if category else "",
                               now.strftime("%Y%m%d-%H%M"))
    path = os.path.join(out_dir, stem + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"source": url, "geo": geo, "hours": hours, "captured_at": now.isoformat(timespec="minutes"),
                   "count": len(items), "items": items}, f, ensure_ascii=False, indent=1)
    return path, len(items)


def normalize_item(it):
    vol = it.get("volume")
    if vol is None:
        vol = bucket_to_volume(it.get("bucket"))
    end = it.get("end") or ""
    if "active" in it:
        active = bool(it["active"])
    elif "ongoing" in it:
        active = bool(it["ongoing"])
    else:
        active = not end
    return {
        "keyword": it["keyword"],
        "volume": vol,
        "bucket": bucket_label(vol),
        "growth": it.get("growth_pct"),
        "start": it.get("start") or "",
        "end": end,
        "active": active,
        "related": list(it.get("related") or []),
        "category_ids": list(it.get("category_ids") or []),
    }


def _geo_from_name(path):
    import re
    m = re.search(r"gt_(?:all_)?([a-z]{2})_", os.path.basename(path))
    return m.group(1) if m else ""


def load(path):
    """어느 모양이든 {captured_at, geo, count, items:[정규화된 항목]} 로."""
    with open(path, encoding="utf-8") as f:
        o = json.load(f)
    items = [normalize_item(x) for x in o.get("items", [])]
    return {
        "source": o.get("source", ""),
        # 파일 맨 위에 나라가 없으면(초기 gt_trending 출력) 첫 줄의 나라, 그것도 없으면 파일 이름(gt_jp_…)
        "geo": (o.get("geo") or next((x.get("geo") for x in o.get("items", []) if x.get("geo")), "")
                or _geo_from_name(path)).upper(),
        "captured_at": o.get("captured_at", ""),
        "count": o.get("count", len(items)),
        "items": items,
        "has_growth": any(x["growth"] is not None for x in items),
    }
