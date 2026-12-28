#!/usr/bin/env python3
"""기능시험 기대값 계산기 (독립 구현 · lm-skills 코드를 쓰지 않음).

스킬이 낸 숫자를 이 값과 대조한다. 규칙은 lm-data-contract v1.6을 따른다.
- 기준월 = 응답 monthly_volume 최신 월
- 결측 = total 키가 없는 달(nv_code:1). 0으로 합산하지 않음
- sum_3m = 기준월로 끝나는 3개월 합, prev = 1년 전 같은 3개월 합
- yoy_3m_incl_last = sum_3m/prev - 1 (마지막 달 포함)
- yoy_3m = 기준월-1로 끝나는 3개월 기준 (마지막 달 제외, 비교 지표 기본값)
- 게이트: 비교 대상 전년 3개월 합 < 3000 이면 증감 없음(gate)
- 창에 결측이 있으면 계산 불가(na), 그 창의 합도 빈칸(부분합 금지)
- 엔진 열(gg·nv)이 응답에 없으면(미국·일본) 빈칸. 0이 아님
사용: python3 oracle.py <response.json> -o expected.csv
"""
import json, csv, sys, argparse

def shift(m, n):
    y, mo = int(m[:4]), int(m[5:7]); t = y*12 + mo-1 - n
    return f"{t//12}-{t%12+1:02d}"

def win_sum(mv, end, size, key="total"):
    s, miss = 0, 0
    for i in range(size):
        r = mv.get(shift(end, i))
        if r is None or key not in r: miss += 1
        else: s += r[key]
    return s, miss

def yoy(mv, end, gate=3000):
    cur, m1 = win_sum(mv, end, 3); prev, m2 = win_sum(mv, shift(end, 12), 3)
    # 창에 결측이 있으면 그 창의 합도 빈칸 — 부분합을 내지 않는다(v0.2.0)
    if m1 or m2: return None, ("" if m1 else cur), ("" if m2 else prev), "na"
    if prev < gate: return None, cur, prev, "gate"
    return round(cur/prev - 1, 4), cur, prev, "ok"

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("path"); ap.add_argument("-o", "--out", required=True)
    a = ap.parse_args()
    o = json.load(open(a.path, encoding="utf-8")); rows = o["data"]
    ref = max(r["month"] for d in rows for r in d["monthly_volume"])
    out = []
    for d in rows:
        mv = {r["month"]: r for r in d["monthly_volume"]}
        v12, m12 = win_sum(mv, ref, 12)
        has_gg = any("gg" in r for r in d["monthly_volume"]); has_nv = any("nv" in r for r in d["monthly_volume"])
        g12, gm = win_sum(mv, ref, 12, "gg"); n12, nm = win_sum(mv, ref, 12, "nv")
        y_inc, s3, p3, st_inc = yoy(mv, ref)
        y_ex, s3x, p3x, st_ex = yoy(mv, shift(ref, 1))
        tot = {m: r["total"] for m, r in mv.items() if "total" in r and m > shift(ref, 12)}
        peak = max(tot, key=tot.get) if tot else ""
        miss_all = sum(1 for r in d["monthly_volume"] if "total" not in r)
        out.append(dict(keyword=d["keyword"], ref_month=ref, vol_12m=v12 if not m12 else "",
            vol_12m_missing_months=m12, vol_12m_gg=(g12 if not gm else "") if has_gg else "", vol_12m_nv=(n12 if not nm else "") if has_nv else "",
            sum_3m=s3, sum_3m_prev_year=p3, yoy_3m_incl_last=y_inc if y_inc is not None else "", status_incl_last=st_inc,
            sum_3m_ex_last=s3x, sum_3m_ex_last_prev_year=p3x, yoy_3m=y_ex if y_ex is not None else "", status=st_ex,
            peak_month_12m=peak, missing_months_total=miss_all,
            api_volume_total=d["ads_metrics"].get("volume_total")))
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
    print(f"{a.path} → {a.out} · 기준월 {ref} · {len(out)}행")

if __name__ == "__main__": main()
