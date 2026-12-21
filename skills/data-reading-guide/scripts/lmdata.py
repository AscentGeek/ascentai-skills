#!/usr/bin/env python3
"""lmdata.py · keyword_info 응답을 읽는 공용 함수 (compare.py · check_answer.py 가 쓴다).

python3 표준 라이브러리만 쓴다.

읽는 형태 세 가지:
  - 도구 응답 봉투  {"result", "request_at", "request_detail", "cost_detail", "data": [...]}
  - download_url 로 받은 파일이 data 배열만인 경우  [ {keyword, ads_metrics, monthly_volume}, ... ]
  - 키워드 → 레코드 사전  {"<키워드>": {keyword, ...}, ...}
봉투가 아니면 요청 키워드·request_at·비용을 알 수 없으므로 그렇게 표시한다(추정하지 않는다).

값이 없는 달:
  응답은 값이 없는 매체를 null 로 주기도 하고, 키 자체를 빼고 nv_code 같은 코드만 주기도 한다.
  둘 다 "응답에 없음"(None) 으로 읽는다. 0 으로 바꾸지 않는다.
"""
import json
import re
import unicodedata
from pathlib import Path

MEDIA = ("gg", "nv", "total")
MEDIA_KO = {"gg": "구글", "nv": "네이버", "total": "합계"}

# 구글 월 검색량이 오는 구간 값(사다리). 2026-12 응답 200키워드 × 48개월의 gg 값이 모두 이 안에 있었다.
GOOGLE_LADDER = [
    0, 10, 20, 30, 40, 50, 70, 90, 110, 140, 170, 210, 260, 320, 390, 480, 590, 720, 880,
    1000, 1300, 1600, 1900, 2400, 2900, 3600, 4400, 5400, 6600, 8100, 9900, 12100, 14800,
    18100, 22200, 27100, 33100, 40500, 49500, 60500, 74000, 90500, 110000, 135000, 165000,
    201000, 246000, 301000, 368000, 450000, 550000, 673000, 823000, 1000000, 1220000,
    1500000, 1830000, 2240000, 2740000, 3350000, 4090000, 5000000, 6120000, 7480000,
    9140000, 11100000, 13600000, 16600000, 20400000, 24900000, 30400000, 37200000,
    45500000, 55600000, 68000000, 83100000, 101000000,
]
_RUNG = {v: i for i, v in enumerate(GOOGLE_LADDER)}


def ladder_steps(a, b):
    """구글 값 a → b 가 사다리에서 몇 칸 움직였나. 둘 중 하나라도 사다리 밖이면 None."""
    if a is None or b is None or a not in _RUNG or b not in _RUNG:
        return None
    return _RUNG[b] - _RUNG[a]


def norm_space(k):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(k or "")).lower())


def _edit1(a, b):
    """편집 거리가 정확히 1 인가 (글자 하나 바꿈·넣음·뺌)."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    if len(a) > len(b):
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:]


def month_add(ym, n):
    y, m = int(ym[:4]), int(ym[5:7])
    t = y * 12 + (m - 1) + n
    return f"{t // 12:04d}-{t % 12 + 1:02d}"


def month_ko(ym):
    return f"{int(ym[:4])}년 {int(ym[5:7])}월"


def _num(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return v
    return None


def load_file(path):
    """파일 하나 → {"file", "meta"(봉투 메타 또는 None), "records": [...]}"""
    p = Path(path)
    d = json.loads(p.read_text(encoding="utf-8"))
    meta = None
    if isinstance(d, dict) and isinstance(d.get("data"), list):
        meta = {k: v for k, v in d.items() if k != "data"}
        recs = d["data"]
    elif isinstance(d, list):
        recs = d
    elif isinstance(d, dict) and d and all(isinstance(v, dict) and "monthly_volume" in v for v in d.values()):
        recs = list(d.values())
    else:
        raise ValueError(f"{p.name}: keyword_info 응답 모양이 아닙니다 (봉투 · data 배열 · 키워드 사전 중 하나여야 함)")
    out = []
    for r in recs:
        if not isinstance(r, dict) or "keyword" not in r:
            continue
        months = {}
        for m in r.get("monthly_volume") or []:
            ym = m.get("month")
            if not ym:
                continue
            row = {k: _num(m.get(k)) for k in MEDIA}
            row["codes"] = {k: v for k, v in m.items() if k.endswith("_code")}
            months[ym] = row
        out.append({"keyword": r["keyword"], "ads_metrics": r.get("ads_metrics") or {},
                    "months": months, "file": p.name})
    return {"file": p.name, "meta": meta, "records": out}


def load_many(paths):
    files = [load_file(p) for p in paths]
    return files


def match_requested(files):
    """요청 키워드와 돌아온 키워드를 맞춘다.

    반환: rows = [{"returned", "requested", "relation", "file"}]
      relation:
        same          요청 그대로 돌아옴
        spacing       띄어쓰기만 다른 행 (요청 "탈모샴푸 가격" → "탈모 샴푸 가격")
        spelling      글자 하나 다른 행 (요청 "래쉬가드 추천" → "래시가드 추천", "패딩 추천" → "패딩 추첨")
        unrequested   요청 목록 어디와도 맞지 않는 행
        unknown       봉투가 없어 요청 목록을 모름
      그리고 missing = [{"requested", "file", "merged_into"}] · 돌아오지 않은 요청 키워드
    """
    rows, missing = [], []
    for f in files:
        req = list((f["meta"] or {}).get("request_detail", {}).get("keywords") or []) if f["meta"] else None
        got = [r["keyword"] for r in f["records"]]
        for k in got:
            if req is None:
                rows.append({"returned": k, "requested": None, "relation": "unknown", "file": f["file"]})
            elif k in req:
                rows.append({"returned": k, "requested": k, "relation": "same", "file": f["file"]})
            else:
                sp = [q for q in req if norm_space(q) == norm_space(k)]
                if sp:
                    rows.append({"returned": k, "requested": sp[0], "relation": "spacing", "file": f["file"]})
                    continue
                sl = [q for q in req if _edit1(norm_space(q), norm_space(k))]
                if sl:
                    rows.append({"returned": k, "requested": sl[0], "relation": "spelling", "file": f["file"]})
                else:
                    rows.append({"returned": k, "requested": None, "relation": "unrequested", "file": f["file"]})
        for q in req or []:
            if q not in got:
                merged = [r["returned"] for r in rows
                          if r["file"] == f["file"] and r["requested"] == q and r["relation"] == "spacing"]
                missing.append({"requested": q, "file": f["file"], "merged_into": merged[0] if merged else None})
    return rows, missing


def latest_month(files):
    ms = [ym for f in files for r in f["records"] for ym in r["months"]]
    return max(ms) if ms else None
