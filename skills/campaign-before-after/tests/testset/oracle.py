#!/usr/bin/env python3
"""캠페인 전후 비교 기대값 계산기 (독립 구현 · 스킬 스크립트를 쓰지 않는다).

정의 (계약 lm-data-contract v1.6을 따르고, 전후 비교 규칙은 이 스킬이 정함)
- 기준월 B: 캠페인·이슈가 시작된 달. 기준일이 달 중간이면 그 달은 '걸친 달'로 표시하고 후 구간에 넣음
- 전 구간: B-3 ~ B-1 (3개월), 후 구간: B ~ B+2 (3개월, 데이터 기준월을 넘지 않음)
- lift = 후 평균 ÷ 전 평균 − 1. 전 평균 < 1,000/월(전 3개월 합 < 3,000)이면 lift 대신 '기저 부족'
- 계절 보정: post_yoy = 후 구간 합 ÷ 1년 전 같은 달 합 − 1 (같은 게이트)
- 초과 변화(카테고리 대비) = 브랜드 lift − 카테고리 lift (%p). 카테고리 일반어가 있을 때만
- 새로 등장: 전 구간 합이 0이거나 결측이고 후 구간에 값이 생긴 조합어 → '새로 등장', lift 없음
- 결측(total 없음)과 0은 다름. 창에 결측이 있으면 그 지표는 계산 불가
- 초과 변화(전년 기준) = 브랜드 post_yoy − 카테고리 post_yoy (%p). 카테고리가 계절성이 클 때(예: 신고철이 있는 세금 환급) 이 값을 우선
- first_seen: 값이 0이거나 결측인 달이 이어지다 처음 0보다 커진 달(조합어 등장 시점 추정)
- 한 달 점검(--month M): M 값 ÷ 직전 3개월 평균 − 1, M 값 ÷ 1년 전 같은 달 − 1 (감소·급등 원인 질문용)
- 급변 달 탐지(기준월이 없을 때): 각 달 값 ÷ 직전 12개월 중앙값 ≥ 1.8 이고 값 ≥ 3,000 인 달을 큰 순서로
사용: python3 oracle_campaign.py <keyword_info.json> --base 2026-08 [--category 사이다] -o out.csv
      python3 oracle_campaign.py <keyword_info.json> --detect -o out.csv
"""
import json, csv, argparse, statistics

def shift(m, n):
    y, mo = int(m[:4]), int(m[5:7]); t = y*12 + mo-1 + n
    return f"{t//12}-{t%12+1:02d}"

def win(mv, start, size, ref):
    vals, miss = [], 0
    for i in range(size):
        m = shift(start, i)
        if m > ref: break
        r = mv.get(m)
        if r is None or "total" not in r: miss += 1
        else: vals.append(r["total"])
    return vals, miss

def before_after(mv, B, ref, gate=3000):
    pre, pm = win(mv, shift(B, -3), 3, ref)
    post, qm = win(mv, B, 3, ref)
    yo, ym = win(mv, shift(B, -12), len(post) + qm, ref)
    out = dict(pre_sum=sum(pre), pre_months=len(pre), pre_missing=pm, post_sum=sum(post), post_months=len(post), post_missing=qm,
               pre_avg=round(sum(pre)/len(pre), 1) if pre else "", post_avg=round(sum(post)/len(post), 1) if post else "")
    if pm or qm: out.update(lift="", lift_status="na")
    elif sum(pre) == 0 and sum(post) > 0: out.update(lift="", lift_status="new")
    elif sum(pre) < gate: out.update(lift="", lift_status="gate")
    else: out.update(lift=round((sum(post)/len(post))/(sum(pre)/len(pre)) - 1, 4), lift_status="ok")
    if ym or qm or not post: out.update(post_yoy="", yoy_status="na")
    elif sum(yo) < gate: out.update(post_yoy="", yoy_status="gate")
    else: out.update(post_yoy=round(sum(post)/sum(yo) - 1, 4), yoy_status="ok")
    return out

def first_seen(mv, ref):
    seen_zero, prev = False, None
    for m in sorted(x for x in mv if x <= ref):
        v = mv[m].get("total")
        if not v: seen_zero = True; continue
        return m if seen_zero else ""
    return ""

def month_check(mv, M):
    r = mv.get(M, {}); v = r.get("total")
    pre = [mv.get(shift(M, -i), {}).get("total") for i in (1, 2, 3)]
    ly = mv.get(shift(M, -12), {}).get("total")
    out = dict(month=M, value=v if v is not None else "")
    out["vs_prev3"] = round(v/(sum(pre)/3) - 1, 4) if v is not None and None not in pre and sum(pre) else ""
    out["prev3_avg"] = round(sum(pre)/3, 1) if None not in pre else ""
    out["vs_last_year"] = round(v/ly - 1, 4) if v is not None and ly else ""
    out["last_year_value"] = ly if ly is not None else ""
    return out

def detect(mv, ref, k=1.8, floor=3000):
    months = sorted(m for m in mv if m <= ref)
    hits = []
    for m in months:
        r = mv[m]
        if "total" not in r or r["total"] < floor: continue
        prev = [mv[p]["total"] for p in (shift(m, -i) for i in range(1, 13)) if p in mv and "total" in mv[p]]
        if len(prev) < 12: continue
        med = statistics.median(prev)
        if med > 0 and r["total"]/med >= k: hits.append((round(r["total"]/med, 2), m, r["total"], med))
    return sorted(hits, reverse=True)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("path"); ap.add_argument("--base"); ap.add_argument("--category")
    ap.add_argument("--detect", action="store_true"); ap.add_argument("--month"); ap.add_argument("-o", "--out", required=True)
    a = ap.parse_args()
    o = json.load(open(a.path, encoding="utf-8")); rows = o["data"]
    ref = max(r["month"] for d in rows for r in d["monthly_volume"] if "total" in r)
    series = {d["keyword"]: {r["month"]: r for r in d["monthly_volume"]} for d in rows}
    out = []
    if a.month:
        for kw, mv in series.items(): out.append(dict(keyword=kw, ref_month=ref, **month_check(mv, a.month)))
    elif a.detect:
        for kw, mv in series.items():
            for ratio, m, v, med in detect(mv, ref)[:5]:
                out.append(dict(keyword=kw, ref_month=ref, spike_month=m, value=v, median_prev12=med, ratio=ratio))
    else:
        cat = before_after(series[a.category], a.base, ref) if a.category and a.category in series else None
        for kw, mv in series.items():
            r = before_after(mv, a.base, ref)
            exc = round((r["lift"] - cat["lift"]) * 100, 1) if cat and r["lift_status"] == "ok" and cat["lift_status"] == "ok" and kw != a.category else ""
            exy = round((r["post_yoy"] - cat["post_yoy"]) * 100, 1) if cat and r["yoy_status"] == "ok" and cat["yoy_status"] == "ok" and kw != a.category else ""
            out.append(dict(keyword=kw, ref_month=ref, base_month=a.base, **r, excess_vs_category_pp=exc, excess_yoy_vs_category_pp=exy, first_seen=first_seen(mv, ref)))
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        if out:
            w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
    print(f"{a.path} → {a.out} · 기준월 {ref} · {len(out)}행")

if __name__ == "__main__": main()
