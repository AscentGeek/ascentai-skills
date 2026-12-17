"""주간·월간 정리 · 매일 기록(data/daily/<날짜>.json)만 모아 만든다. 새 조회 없이 기본을 만들고,
월 자료(keyword_info · path_finder)는 이때 넣을 수 있다.

기간
  week   끝 날짜(end)를 포함한 7일 (end-6 ~ end)
  month  끝 날짜가 속한 달의 1일 ~ end
기록이 없는 날은 채워 넣지 않는다. 화면에는 항상 "기록 N일치 (기간 M일 중)"를 적는다.
"""
import datetime as dt
import json
import os

from .text import bucket_label, compact

TIER_ORDER = ["직접", "카테고리", "살펴볼"]


def period_range(kind, end):
    e = dt.date.fromisoformat(end)
    if kind == "week":
        s = e - dt.timedelta(days=6)
    elif kind == "month":
        s = e.replace(day=1)
    else:
        raise ValueError("기간은 week 또는 month: %r" % kind)
    days = [(s + dt.timedelta(days=k)).isoformat() for k in range((e - s).days + 1)]
    return s.isoformat(), e.isoformat(), days


def load_records(root, start, end):
    d = os.path.join(root, "data", "daily")
    out = {}
    if not os.path.isdir(d):
        return out
    for f in sorted(os.listdir(d)):
        if f.endswith(".json") and start <= f[:10] <= end:
            with open(os.path.join(d, f), encoding="utf-8") as fh:
                out[f[:10]] = json.load(fh)
    return out


def _keys(x):
    return set(compact(q) for q in [x.get("name"), x.get("google_name")] + list(x.get("merged") or []) if q)


def aggregate(records, days):
    """매일 기록 → 기간 이슈 목록 (같은 이슈는 이름·합친 검색어가 겹치면 하나로)."""
    groups = []   # [{"keys": set, "rows": [(date, issue)]}]
    for date in sorted(records):
        # 이슈 + 카테고리 칸(조회 없이 보여 준 고객 분야 급상승)
        for i in list(records[date].get("issues") or []) + list(records[date].get("category_feed") or []):
            ks = _keys(i)
            g = next((g for g in groups if g["keys"] & ks), None)
            if g is None:
                g = {"keys": set(), "rows": []}
                groups.append(g)
            g["keys"] |= ks
            g["rows"].append((date, i))
    out = []
    for g in groups:
        rows = g["rows"]
        last = rows[-1][1]
        dates = sorted(set(d for d, _ in rows))
        # 최고 구간에 처음 닿은 날
        peak_d, peak = max(rows, key=lambda r: (r[1].get("volume") or 0, -dt.date.fromisoformat(r[0]).toordinal()))
        tiers = [i.get("tier") for _, i in rows if i.get("tier")]
        # 관심 주제어에 가까운 줄 (카테고리 칸 기록의 near) — 마지막으로 가깝다고 본 날의 이유
        nears = [i for _, i in rows if i.get("near")]
        tier = min(tiers, key=lambda t: TIER_ORDER.index(t) if t in TIER_ORDER else 9) if tiers else "살펴볼"
        out.append({
            "name": last.get("name"), "tier": tier, "group": last.get("group"), "verdict": last.get("verdict"),
            "line": last.get("line", ""), "first": dates[0], "last": dates[-1], "days": len(dates), "dates": dates,
            "peak_bucket": peak.get("bucket") or bucket_label(peak.get("volume")), "peak_volume": peak.get("volume"),
            "peak_date": peak_d, "last_dod": (last.get("dod") or {}).get("label"),
            "statuses": [{"d": d, "dod": (i.get("dod") or {}).get("label"), "bucket": i.get("bucket")} for d, i in rows],
            "near": bool(nears), "near_why": (nears[-1].get("near_why") or "") if nears else "",
            "near_days": len(set(d for d, i in rows if i.get("near"))),
            "tf_count": max(((i.get("tf") or {}).get("tf_count") or 0) for _, i in rows),
        })
    out.sort(key=lambda x: (TIER_ORDER.index(x["tier"]) if x["tier"] in TIER_ORDER else 9, not x["near"], -(x["peak_volume"] or 0), -x["days"]))
    return out


def watch_flow(records, days):
    terms = []
    for d in sorted(records):
        for w in records[d].get("watch") or []:
            if w["term"] not in terms:
                terms.append(w["term"])
    flow = []
    for t in terms:
        cells = []
        for d in days:
            rec = records.get(d)
            if rec is None:
                cells.append({"d": d, "state": "기록 없음"})
                continue
            w = next((x for x in rec.get("watch") or [] if x["term"] == t), None)
            if w is None:
                cells.append({"d": d, "state": "목록에 없음"})
            else:
                gt = w.get("gt") or {}
                cells.append({"d": d, "state": "급상승" if gt and gt.get("via") != "묶인 검색어" else ("묶인 검색어" if gt else "급상승 없음"),
                              "bucket": gt.get("bucket"), "tf_count": w.get("tf_count")})
        flow.append({"term": t, "cells": cells})
    return flow


def summarize(records, kind, start, end, days, brand=""):
    issues = aggregate(records, days)
    direct = [i for i in issues if i["tier"] == "직접"]
    cat = [i for i in issues if i["tier"] == "카테고리"]
    look = [i for i in issues if i["tier"] == "살펴볼"]
    have = sorted(records)
    label = "주간" if kind == "week" else "월간"
    who = brand or "우리 브랜드"
    if direct:
        longest = max(direct, key=lambda i: (i["days"], i["peak_volume"] or 0))
        head = "%s 동안 %s·제품과 직접 걸린 이슈가 %d건 있었어요. 가장 오래 이어진 것은 \"%s\"(%d일)예요." % (
            "이번 주" if kind == "week" else "이번 달", who, len(direct), longest["name"], longest["days"])
    else:
        head = "%s 동안 %s·제품과 직접 걸린 이슈는 없었어요." % ("이번 주" if kind == "week" else "이번 달", who)
    if cat:
        top = max(cat, key=lambda i: i["peak_volume"] or 0)
        head += " 카테고리에서 가장 컸던 것은 \"%s\"(최고 %s)예요." % (top["name"], top["peak_bucket"])
    lima = sum((records[d].get("lima") or 0) for d in have)
    return {"kind": kind, "label": label, "from": start, "to": end, "range_days": days, "record_days": have,
            "missing_days": [d for d in days if d not in records], "issues": issues,
            "counts": {"직접": len(direct), "카테고리": len(cat), "살펴볼": len(look)},
            "watch_flow": watch_flow(records, days), "headline": head, "lima_total": lima,
            "removed_watch": []}
