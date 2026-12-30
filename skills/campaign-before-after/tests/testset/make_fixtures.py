#!/usr/bin/env python3
"""make_fixtures.py · virtual fixed test set for lm-campaign-before-after (no real requests, no real brands).

Every brand, event and number here is invented. The responses only copy the *shape* of ListeningMind keyword_info
(ads_info, 48 months up to ref month 2026-11) and trend_finder (download file = bare array). Same input → same bytes.

    python3 make_fixtures.py            # writes fixtures/*.json, then run oracle.py for expected/

Fictional brands: 하늘사이다 (soda) · 가상세무 (tax app) · 숲속면도 (razor) · 달빛크림 (cosmetics) · 별빛라면 (ramen) · moonpeak (us).
They stay fictional on purpose: the numbers are invented, so a real brand name on them would read as real data.
"""
import json, pathlib

HERE = pathlib.Path(__file__).resolve().parent
FX = HERE / "fixtures"
REF = "2026-11"


def months(n=48, end=REF):
    y, m = int(end[:4]), int(end[5:])
    t = y * 12 + m - 1
    return [f"{(t - i) // 12}-{(t - i) % 12 + 1:02d}" for i in range(n - 1, -1, -1)]


MS = months()


def row(kw, values, nv_share=0.7, missing=(), engines=True, round_us=False, ms=None):
    mv = []
    for m in (ms or MS):
        v = values(m)
        if m in missing or v is None:
            mv.append({"month": m, "gg": 0, "nv_code": 1} if engines else {"month": m})
            continue
        v = int(v)
        if round_us:
            mv.append({"month": m, "total": v})
        elif engines:
            nv = int(round(v * nv_share))
            mv.append({"month": m, "gg": v - nv, "nv": nv, "total": v})
        else:
            mv.append({"month": m, "total": v})
    tot = sum(r.get("total", 0) for r in mv[-12:])
    return {"keyword": kw, "ads_metrics": {"competition": "LOW", "competition_index": 10, "cpc": 0.1,
                                           "volume_total": tot, "volume_avg": tot // 12}, "monthly_volume": mv}


def season(peaks, base, amp):
    """base volume with a bump in given months (MM → factor)."""
    return lambda m: base * (1 + amp * peaks.get(m[5:], 0))


def steady(base, step=0):
    return lambda m: base + step * MS.index(m)


def env(rows, keywords, gl="kr"):
    return {"result": "OK", "reason": "SUCCESS", "version": "fixture", "request_at": "2026-12-28T00:00:00.000Z",
            "request_detail": {"keywords": keywords, "gl": gl, "data_type": "ads_info"},
            "cost_detail": {"total_cost": 2}, "data": rows}


def write(name, obj):
    (FX / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main():
    FX.mkdir(exist_ok=True)
    # V01 · tax app ad in Jul–Aug 2026 · category peaks every May (filing season) → seasonal, judge by post_yoy
    tax = {"05": 9, "06": 1.5, "01": 0.5}
    write("v01_tax.json", env([
        row("가상세무", lambda m: (season(tax, 6000, 1.0)(m)) * (1.35 if m >= "2026-07" else 1.0) * (1.0 + 0.002 * MS.index(m))),
        row("가상세무 환급", lambda m: season(tax, 3000, 1.2)(m) * (1.6 if "2026-07" <= m <= "2026-09" else 1.0)),
        row("다른세무", season(tax, 20000, 1.1)),
        row("세금 환급", season(tax, 15000, 1.3)),
    ], ["가상세무", "가상세무 환급", "다른세무", "세금 환급"]))
    # V02 · soda brand hires a model; the combo first appears in 2026-03 and jumps in 2026-05 (no date in the question)
    def model(m):
        if m < "2025-12":
            return None if m < "2025-08" else 0
        return {"2025-12": 0, "2026-01": 0, "2026-02": 0, "2026-03": 40, "2026-04": 60, "2026-05": 4200,
                "2026-06": 2600, "2026-07": 1500, "2026-08": 1100, "2026-09": 900, "2026-10": 800, "2026-11": 700}[m]
    summer = {"06": 0.4, "07": 0.8, "08": 0.6}
    write("v02_soda.json", env([
        row("하늘사이다", lambda m: season(summer, 30000, 1.0)(m) * (1.4 if "2026-05" <= m <= "2026-07" else 1.0)),
        row("하늘사이다 모델", model),
        row("하늘사이다 광고", lambda m: 900 + (5000 if m == "2026-08" else 0) + (1500 if m == "2026-09" else 0)),
        row("사이다", season(summer, 120000, 0.5)),
    ], ["하늘사이다", "하늘사이다 모델", "하늘사이다 광고", "사이다"]))
    # V03 · razor campaign, no date, nothing jumps · existing product (no launch) → ask once
    write("v03_razor.json", env([
        row("숲속면도", lambda m: 20000 + 300 * (MS.index(m) % 5)),
        row("숲속면도 슬림", lambda m: None if m < "2024-02" else (0 if m < "2024-05" else 4000 + 100 * (MS.index(m) % 3))),
        row("면도기", lambda m: 90000 + 2000 * (MS.index(m) % 4)),
    ], ["숲속면도", "숲속면도 슬림", "면도기"]))
    # V05 · old base month (2024-03, a TV appearance) · issue index cannot see it
    write("v05_old.json", env([
        row("달빛크림", lambda m: 900 + (1500 if "2024-03" <= m <= "2024-05" else 0)),
        row("달빛크림 리필", lambda m: 3000 * (1.8 if "2024-03" <= m <= "2024-06" else 1.0)),
    ], ["달빛크림", "달빛크림 리필"]))
    # V06 · messy response: unreturned request, extra return, identical series (duplicate), missing month in the window,
    #        brand-new keyword (0 before) · base 2026-06
    dup = lambda m: 5000 + 50 * (MS.index(m) % 6)
    write("v06_messy.json", env([
        row("하늘 사이다", lambda m: 40000 + 100 * MS.index(m)),                      # spelling match of 하늘사이다
        row("하늘사이다 제로", lambda m: 0 if m < "2026-06" else 2500),              # new_entry
        row("하늘사이다 캔", lambda m: 2000 + 10 * MS.index(m), missing=("2026-04",)),  # missing month in pre → na
        row("하늘사이다 페트", dup),
        row("하늘 사이다 페트", dup),                                                 # extra return, same series → dup
    ], ["하늘사이다", "하늘사이다 제로", "하늘사이다 캔", "하늘사이다 페트", "하늘사이다 레몬"]))
    # V08 · one-month check (a drop in 2026-08) with Google/Naver split
    write("v08_month.json", env([
        row("달빛크림", lambda m: 30000 * (0.7 if m == "2026-08" else 1.0) * (1.2 if m[5:] == "12" else 1.0), nv_share=0.8),
        row("달빛크림 수분", lambda m: 8000 * (1.1 if m == "2026-08" else 1.0), nv_share=0.6),
        row("수분크림", lambda m: 60000 * (0.95 if m == "2026-08" else 1.0)),
    ], ["달빛크림", "달빛크림 수분", "수분크림"]))
    # V09 · US: Google rounded steps, three names with the same 48-month series, one unreturned combo
    steps = [33100, 40500, 49500, 60500, 74000, 90500, 110000, 135000, 165000]
    us = lambda m: steps[min(len(steps) - 1, 3 + (1 if m >= "2025-06" else 0) + (2 if m == "2026-04" else 0) + (1 if m in ("2026-05", "2026-06") else 0))]
    write("v09_us.json", env([
        row("moonpeak", us, engines=False, round_us=True),
        row("moon peak", us, engines=False, round_us=True),
        row("moonpeak skincare", us, engines=False, round_us=True),
        row("toner pads", lambda m: 201000 if m[5:] in ("11", "12") else 165000, engines=False, round_us=True),
    ], ["moonpeak", "moonpeak ambassador", "toner pads"], gl="us"))
    # V04 · trend_finder pages for 하늘사이다 around 2026-08 (sort date asc) · invented issues and links
    def issue(kw, day, phrases, summ, cat=None, score=10.0):
        return {"keyword": kw, "issue_score": score, "content_type": "news", "topic": kw, "category": cat, "freshness": 0.5,
                "summary": [summ], "key_phrase": phrases, "source_links": [f"https://news.example.com/{day}/{sum(map(ord, kw)) % 1000}"],
                "recorded_at": f"{day} 20:00:00", "index_date": day}
    page1 = [issue(f"여름 축제 {i}", f"2026-07-{1 + i % 28:02d}", ["여름 축제", "사이다"], "여름 축제가 열린다.") for i in range(60)]
    page1 += [
        issue("하늘사이다 광고 모델", "2026-07-30", ["하늘사이다", "광고", "모델"], "하늘사이다가 새 광고 모델을 공개했다."),
        issue("하늘사이다 콜라보", "2026-08-03", ["하늘사이다", "편의점", "콜라보"], "편의점과 하늘사이다가 콜라보 제품을 낸다."),
        issue("하늘 사이다 노래", "2026-08-05", ["하늘", "사이다", "노래"], "하늘이라는 가수의 사이다 노래가 화제다."),
        issue("하늘사이다님 브이로그", "2026-08-06", ["하늘사이다님", "브이로그"], "유튜버 하늘사이다님의 여행 브이로그."),
        issue("드라마 하늘", "2026-08-07", ["드라마", "하늘사이다", "명장면"], "드라마 속 하늘사이다 장면이 회자된다.", cat="인물 > 배우"),
    ]
    page1 += [issue(f"사이다 썰 {i}", f"2026-08-{8 + i % 20:02d}", ["사이다 썰"], "사이다 썰 모음.") for i in range(35)]
    page1.sort(key=lambda x: x["recorded_at"])
    page2 = [
        issue("하늘사이다 매출", "2026-08-28", ["하늘사이다", "매출", "여름"], "하늘사이다 여름 매출이 늘었다.", cat="기업 > 식품"),
        issue("하늘사이다 이벤트", "2026-09-10", ["하늘사이다", "경품"], "하늘사이다 경품 행사가 열린다."),
        issue("하늘사이다 리뉴얼", "2026-11-02", ["하늘사이다", "리뉴얼"], "하늘사이다가 병 디자인을 바꾼다."),
    ]
    write("v04_tf_page1.json", page1[:100])
    write("v04_tf_page2.json", page2)
    write("v04_kw.json", env([
        row("하늘사이다", lambda m: 25000 * (3.2 if m == "2026-08" else (1.6 if m == "2026-09" else 1.0))),
        row("하늘사이다 광고", lambda m: 600 * (9 if m == "2026-08" else 1)),
    ], ["하늘사이다", "하늘사이다 광고"]))
    # V11 · first call leaves the product unreturned (the request used another spelling); the retry call returns it under
    #        the spelling given with --add · event started on the 1st (2026-06-01) → the event month is in the post window
    cup = lambda m: 0 if m < "2026-06" else {"2026-06": 5200, "2026-07": 4100, "2026-08": 3600}.get(m, 3000)
    write("v11_kw.json", env([
        row("별빛라면", lambda m: 18000 * (1.5 if "2026-06" <= m <= "2026-08" else 1.0)),
        row("라면", lambda m: 300000 * (1.3 if m[5:] in ("12", "01", "02") else 1.0)),
    ], ["별빛라면", "별빛라면 매운컵", "라면"]))
    write("v11_retry.json", env([row("별빛 매운컵", cup)], ["별빛 매운컵", "별빛라면매운컵"]))
    # V14 · water brand, summer peak and a winter dip · ad from 2026-10-24 → post window 1/3 (Nov only). The past-years
    #        windows must also be Nov only (a Nov–Jan average mixes in the Dec–Jan dip — the 2nd-round comparison defect)
    water = {"07": 0.5, "08": 0.6, "09": 0.3, "12": -0.35, "01": -0.4}
    write("v14_water.json", env([
        row("바다생수", lambda m: season(water, 60000, 1.0)(m) * (0.9 if m == "2026-11" else 1.0)),
        row("생수", season(water, 80000, 0.8)),
    ], ["바다생수", "생수"]))
    # V15 · the same water brand, but last November's Google value jumped (a one-off swing): the total's year-on-year falls
    #        mostly because of Google, Naver alone barely moves → the workbook and the note must say which engine pulled it
    swing = row("구름생수", lambda m: season(water, 60000, 1.0)(m), nv_share=0.6)
    for mv in swing["monthly_volume"]:
        if mv["month"] == "2025-11":
            mv["gg"] = mv["gg"] * 6
            mv["total"] = mv["gg"] + mv["nv"]
    write("v15_swing.json", env([swing, row("생수", season(water, 80000, 0.8))], ["구름생수", "생수"]))
    print("fixtures written:", ", ".join(sorted(p.name for p in FX.glob("*.json"))))


if __name__ == "__main__":
    main()
