#!/usr/bin/env python3
"""make_fixtures.py · 기능 시험 픽스처를 **가상의 고정 값**으로 만든다 (외부 호출 없음 · 같은 입력이면 같은 파일).

왜: 시험 자산에 실제 요청 문장·브랜드 키워드·실제 응답이 들어가면 저장소에 고객 정보가 남는다.
그래서 픽스처는 일반 키워드(냉이·달래·봄동·호떡·장갑 …)와 식으로 만든 월별 값으로 짓는다.
실제 응답에서 관측한 **모양**(띄어쓰기 표기·미반환·추가 반환·같은 시계열 중복·엔진 열 없음·결측 달·
완전 중복 행·마지막 달 급락·1,000개 규모)은 그대로 재현한다 — 스킬이 처리해야 하는 것은 값이 아니라 모양이다.

    python3 make_fixtures.py            # fixtures/ · expected/ · cases.json 을 다시 쓴다

expected/*.csv 는 독립 계산기 oracle.py 로 만든다(스킬 코드를 쓰지 않는다).
"""
import csv, json, math, pathlib, random, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
FX, EXP = HERE / "fixtures", HERE / "expected"
REF = "2026-11"
QAT = "2026-12-23"


def shift(m, n):
    y, mo = int(m[:4]), int(m[5:7]); t = y * 12 + mo - 1 - n
    return f"{t // 12}-{t % 12 + 1:02d}"


MONTHS = [shift(REF, i) for i in range(47, -1, -1)]          # 2022-12 … 2026-11


def series(base, peak, amp=0.6, growth=0.0, gg_share=0.3, engines=True, step=10, over=None, missing=(),
           nv_only=False, rounding=None):
    """월별 값 · peak 달에 최고, growth 는 해마다(12개월 블록) 곱해지는 증감률."""
    out = []
    for i, m in enumerate(MONTHS):
        mo = int(m[5:7]); yr = i // 12
        v = base * (1 + amp * math.cos(2 * math.pi * (mo - peak) / 12)) * (1 + growth) ** yr
        v *= (over or {}).get(m, 1.0)
        tot = max(0, int(round(v / step)) * step)
        if rounding:                                     # 미국·일본 — 구글이 단계 값으로 반올림
            tot = min(rounding, key=lambda s: abs(s - tot))
        if not engines:
            out.append({"month": m, "total": tot}); continue
        if m in missing:                                 # 네이버 미제공 → total 키 없음
            out.append({"month": m, "gg": int(round(tot * gg_share / 10)) * 10, "nv_code": 1}); continue
        if nv_only:
            out.append({"month": m, "nv": tot, "total": tot}); continue
        gg = int(round(tot * gg_share / 10)) * 10
        out.append({"month": m, "gg": gg, "nv": tot - gg, "total": tot})
    return out


def ads(mv):
    tot = [r["total"] for r in mv if "total" in r]
    return {"volume_total": sum(tot[-12:]), "volume_avg": round(sum(tot[-3:]) / 3), "volume_trend": 0.0,
            "cpc": 0.5, "competition": "MEDIUM", "competition_index": 50}


def row(kw, mv, **extra):
    return dict({"keyword": kw, "ads_metrics": ads(mv), "monthly_volume": mv}, **extra)


def envelope(req, data, gl="kr", dt="ads_info", note=""):
    return {"_설명": note, "result": "OK", "reason": "SUCCESS", "source": "synthetic", "version": "synthetic",
            "request_at": "2026-12-23T00:00:00Z",
            "request_detail": {"keywords": req, "gl": gl, "data_type": dt},
            "cost_detail": {"total_cost": 2}, "data": data}


def dump(p, o):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(o, ensure_ascii=False, indent=1), encoding="utf-8")
    return p


# ── 봄나물 (C10 · 정기 모드 R01~R03 · X02 · M01 · E01) ─────────────────────────
def spring():
    def yearly(peaks):
        """12개월 창(12~11월) 4개마다 정점 달을 바꾸는 배율 — 계절 반복 판정 시험용."""
        o = {}
        for k, pk in enumerate(peaks):                   # k=0 → 2022-12~2023-11
            end = shift(REF, 12 * (3 - k))
            o[f"{int(end[:4])}-{pk:02d}"] = 1.9
        return o
    S = {
        "냉이": series(30000, 3, 0.9, -0.05),                                   # 매년 3월
        "달래": series(20000, 3, 0.9, -0.05, over={"2024-04": 2.6}),            # 4년 중 3번 3월
        "봄동": series(80000, 3, 0.9, 0.08, over=yearly([1, 5, 2, 3])),         # 해마다 다름(올해 3월)
        "취나물": series(25000, 4, 0.9, -0.04, over={"2026-10": 4.0}),          # 2026-10 급증 → 3개월 전년 대비 급변
        "머위": series(16000, 4, 0.9, -0.2),
        "마늘종": series(2000, 5, 0.8, 0.02),
        "완두콩": series(23000, 5, 0.9, -0.1),
        "고구마순": series(9000, 6, 0.8, -0.1),
    }
    return S


# ── 1,000개 규모 (X01 · R04) ────────────────────────────────────────────────
NOUNS = ["냉이", "달래", "봄동", "쑥", "두릅", "취나물", "머위", "미나리", "시금치", "상추", "깻잎", "부추", "배추", "무",
         "당근", "감자", "고구마", "호박", "오이", "가지", "토마토", "딸기", "참외", "수박", "포도", "사과", "배", "귤",
         "감", "밤", "대추", "호두", "땅콩", "보리", "현미", "찹쌀", "녹두", "팥", "콩", "옥수수"]
MODS = ["효능", "보관법", "손질법", "요리", "무침", "볶음", "국", "찌개", "제철", "가격", "칼로리", "고르는법", "씻는법",
        "샐러드", "장아찌", "말리기", "냉동", "레시피", "반찬", "죽", "차", "즙", "주스", "잼", "빵"]


def scale():
    rnd = random.Random(20261223)
    req = [f"{n}{m}" for n in NOUNS for m in MODS][:1000]           # 공백 없는 요청어 1,000개
    rnd.shuffle(req)
    unret = set(req[:86])                                          # 미반환 86
    spaced = req[86:92]                                            # 띄어 쓴 표기로 오는 6개
    data = []
    for i, k in enumerate(req):
        if k in unret:
            continue
        kw = k
        if k in spaced:
            kw = next(f"{n} {k[len(n):]}" for n in NOUNS if k.startswith(n))
        base = rnd.choice([300, 800, 1500, 4000, 9000, 20000])
        miss = {MONTHS[rnd.randrange(0, 30)]} if i % 37 == 0 else ()   # 일부 창 밖 결측
        data.append(row(kw, series(base, rnd.randrange(1, 13), 0.5, rnd.choice([-0.2, -0.05, 0.0, 0.05, 0.15]),
                                   missing=miss)))
    # 추가 반환 41 — 요청하지 않은 표기 변형·오타(미반환 요청어와 비슷한 것 포함)
    extra = []
    for j, k in enumerate(sorted(unret)[:30]):
        extra.append(k[:-1] + "ㅇ" if j % 2 else k + "s")
    extra += [f"{n} 추천" for n in NOUNS[:11]]
    for k in extra[:41]:
        data.append(row(k, series(rnd.choice([200, 600, 2000]), rnd.randrange(1, 13), 0.5, 0.0)))
    # 완전 중복 행 2 — 같은 행이 응답에 한 번 더
    data.append(json.loads(json.dumps(data[3])))
    data.append(json.loads(json.dumps(data[10])))
    return req, data


def main():
    for d in (FX, EXP):
        if d.exists():
            for p in d.rglob("*"):
                if p.is_file():
                    p.unlink()
    FX.mkdir(exist_ok=True); EXP.mkdir(exist_ok=True)
    S = spring()
    keep = ["머위", "마늘종", "달래", "취나물", "봄동", "고구마순", "냉이", "완두콩"]
    c10 = [row(k, S[k]) for k in keep]
    C = {}   # id → (fixture path, request, extra case fields)

    def add(cid, title, kws, data, gl="kr", dt="ads_info", inp=None, note="", mode="once", name=None, expected=True, **kw):
        name = name or cid.lower()
        p = dump(FX / f"{name}.json", envelope(kws, data, gl, dt, note))
        C[cid] = dict(id=cid, mode=mode, title=title, input=dict({"keywords": kws, "gl": gl}, **(inp or {})),
                      fixture=f"fixtures/{name}.json", expected=f"expected/{name}.csv" if expected else None, **kw)

    add("C00", "기본 · 3개월 전년 대비(마지막 달 제외/포함) · trend_yoy 교차확인", ["귤", "감귤"],
        [row("감귤", series(30000, 1, 0.7, 0.3)), row("귤", series(50000, 12, 0.7, 0.1))])
    add("C01", "띄어쓰기 표기 매칭 · 미반환 3개 · 창 밖 결측", ["딸기잼", "수제딸기잼", "딸기청", "딸기콩포트"],
        [row("딸기 잼", series(6000, 5, 0.4, 0.05, missing={"2023-02", "2023-03", "2023-07", "2024-01"}))])
    add("C02", "기간 지정 21개월 · 엔진 분리 · 표기 매칭 · 미반환", ["털장갑", "장갑", "니트장갑", "스마트폰장갑"],
        [row("털 장갑", series(22000, 12, 0.9, 0.0, gg_share=0.004)), row("장갑", series(40000, 12, 0.8, 0.02)),
         row("니트 장갑", series(5000, 12, 0.9, -0.05))],
        inp={"period": {"from": "2025-01", "to": "2026-09"}, "engine_split": True})
    req3 = ["호떡믹스", "붕어빵틀", "호떡누르개", "와플팬", "미니호떡", "씨앗호떡", "호떡반죽", "찹쌀호떡", "호떡만들기",
            "호떡재료", "녹차호떡", "수제호떡", "호떡 믹스", "붕어빵 틀"]
    add("C03", "14개 요청 → 7행 · 두 요청이 한 행 · 미반환 5 · xlsx = CSV", req3,
        [row(k, series(b, 12, 0.8, 0.0)) for k, b in (("호떡 믹스", 9000), ("붕어빵 틀", 3000), ("호떡누르개", 1200),
                                                        ("와플팬", 7000), ("미니호떡", 2500), ("찹쌀호떡", 4000), ("호떡재료", 1800))],
        inp={"output": "xlsx"})
    add("C04", "같은 대상 묶음 하한·상한 · 기저 부족 · 36개월 · 창 밖 결측", ["붕어빵", "잉어빵", "슈크림붕어빵", "붕어 빵"],
        [row("붕어 빵", series(30000, 12, 0.9, 0.0)), row("잉어빵", series(2500, 12, 0.9, 0.0)),
         row("슈크림 붕어빵", series(300, 12, 0.6, 0.0, missing={"2024-05"}))],
        inp={"group": {"붕어빵류": ["붕어빵", "잉어빵", "슈크림붕어빵", "붕어 빵"]}, "period": {"months": 36}})
    demo = {"m_gender_ratio": 38.4, "f_gender_ratio": 61.6, "a0_ratio": 0.0, "a13_ratio": 1.2, "a20_ratio": 6.3,
            "a25_ratio": 12.5, "a30_ratio": 27.4, "a40_ratio": 30.1, "a50_ratio": 22.5}
    add("C05", "성·연령(all) · 두 요청 → 한 행", ["고구마말랭이", "고구마 말랭이"],
        [row("고구마 말랭이", series(7000, 11, 0.6, 0.1), demography=demo)], dt="all", inp={"demography": True})
    steps = [0, 10, 20, 30, 40, 50, 70, 90, 110, 140, 170, 210, 260, 320, 390, 480, 590, 720, 880, 1000, 1300, 1600,
             1900, 2400, 2900, 3600, 4400, 5400, 6600, 8100, 9900, 12100, 14800, 18100, 22200, 27100, 33100, 40500,
             49500, 60500, 74000, 90500, 110000, 135000, 165000, 201000, 246000, 301000, 368000, 450000]
    us = lambda b, p, g: series(b, p, 0.4, g, engines=False, rounding=steps)
    same = us(6000, 9, -0.3)
    add("C06", "미국 · 엔진 열 없음 · 추가 반환 · 같은 시계열 중복 · 기저 부족", ["umbrella case", "umbrella stand", "compact umbrella", "umbrella"],
        [row("umbrella", us(110000, 6, 0.1)), row("umbrella case", us(5000, 9, -0.6)), row("umbrella stand", us(30, 6, 0.0)),
         row("folding umbrella", same), row("compact umbrella", same), row("travel umbrella", same)], gl="us")
    porr = {k: series(b, 1, 0.5, g) for k, b, g in (("호박죽", 9000, 0.0), ("단호박죽", 6000, 0.05), ("팥죽", 7000, -0.05),
                                                    ("전복죽", 5000, 0.1), ("소고기죽", 4000, 0.0))}
    porr["야채죽"] = series(400, 1, 0.5, 0.0, nv_only=True)
    req7 = ["호박죽", "단호박죽", "팥죽", "전복죽", "야채죽", "소고기죽"]
    add("C07", "동기간 3개년 · 구글 열 없는 행 · 기저 부족", req7, [row(k, porr[k]) for k in req7],
        inp={"period": {"same_period_years": 3}})
    add("C08", "기간 지정(2026-01~10) · 기준월은 머리에 · 표기 매칭", ["겨울이불", "극세사이불"],
        [row("겨울 이불", series(15000, 12, 0.8, 0.0)), row("극세사이불", series(6000, 12, 0.8, 0.0))],
        inp={"period": {"from": "2026-01", "to": "2026-10"}})
    winter = {"연탄": series(8000, 12, 0.6, -0.35), "손난로": series(20000, 1, 0.8, -0.3)}
    add("C09", "48개월 · 둘 다 감소 · 정점 월", ["손난로", "연탄"], [row(k, winter[k]) for k in ("연탄", "손난로")],
        inp={"period": {"months": 48}})
    groups = {"3월": ["냉이", "달래", "봄동"], "4월": ["참두립", "취나물", "머위"], "5월": ["마늘종", "완두콩", "고구마순"]}
    add("C10", "그룹 3개 · 미반환(참두립) · 정점 월 · 그룹 합", ["냉이", "달래", "봄동", "참두립", "취나물", "머위", "마늘종", "완두콩", "고구마순"],
        c10, inp={"groups": groups})
    tea = {"보리차": series(7000, 7, 0.3, 0.05), "옥수수차": series(150, 7, 0.3, 0.6), "결명자차": series(1200, 1, 0.3, 0.0),
           "둥굴레차": series(2500, 1, 0.3, 0.0), "생수": series(60000, 8, 0.3, -0.02)}
    req11 = ["보리차", "옥수수차", "결명자차", "둥굴레차", "현미녹차", "생수"]
    v12 = sum(r["total"] for r in tea["보리차"][-12:])
    claim = int(round(v12 / 1.0891 / 1000)) * 1000
    claims = [
        {"id": "a", "text": f"보리차 연간 검색량은 약 {claim // 10000}만 {claim % 10000 // 1000}천 건이다", "keyword": "보리차",
         "metric": "vol_12m", "value": claim, "gl": "kr", "engine": "total", "period": {"from": "2025-12", "to": "2026-11"}, "unit": "건"},
        {"id": "b", "text": "옥수수차 검색은 전년 대비 2배로 늘었다", "keyword": "옥수수차", "metric": "yoy_3m", "value": 1.0,
         "gl": "kr", "engine": "total", "period": {"from": "2026-08", "to": "2026-10"}, "unit": "%"},
        {"id": "c", "text": "생수 최근 3개월 검색량은 전년보다 20% 늘었다", "keyword": "생수", "metric": "yoy_3m", "value": 0.2,
         "gl": "kr", "engine": "total", "period": {"from": "2026-08", "to": "2026-10"}, "unit": "%"},
        {"id": "d", "text": "보리차는 온라인 판매 1위다", "keyword": "보리차", "metric": "sales_rank", "value": 1, "gl": "kr",
         "engine": "total", "period": {"from": "2025-12", "to": "2026-11"}, "unit": "위"},
        {"id": "e", "text": f"보리차 2025년 연간 검색량은 약 {claim:,}건이다(예전 장표)", "keyword": "보리차", "metric": "vol_12m",
         "value": claim, "period": {"from": "2025-01", "to": "2025-12"}, "gl": "kr", "engine": "total", "unit": "건"},
    ]
    add("C11", "검증 모드 · 맞음·기저 부족·다름·판매·기간 불일치", req11, [row(k, tea[k]) for k in req11 if k in tea],
        mode="verify", inp={"claims": claims})
    # 합성 예외
    porr_s01 = {k: [dict(m) for m in v] for k, v in porr.items()}
    porr_s01["팥죽"] = [({"month": m["month"], "gg": m["gg"], "nv_code": 1} if m["month"] == "2026-09" else m) for m in porr_s01["팥죽"]]
    add("S01", "비교 창 결측 → 계산 불가(0 합산 금지)", ["팥죽"], [row(k, porr_s01[k]) for k in req7], name="s01_missing_month_in_window",
        note="C07 에서 팥죽의 2026-09 를 nv_code:1 로 바꿈. 12개월 합·증감 모두 계산 불가여야 함")
    c00 = json.loads((FX / "c00.json").read_text(encoding="utf-8"))
    add("S02", "응답 안 완전 중복 행 합침", ["귤", "감귤"], c00["data"] + [c00["data"][1]], name="s02_duplicate_row", expected=False,
        note="C00 의 귤 행을 한 번 더 붙임. 하나로 합치고 합친 행 수를 알려야 함")
    C["S02"]["expected"] = "expected/c00.csv"
    w = {k: [dict(m) for m in v] for k, v in winter.items()}
    for m in w["손난로"]:
        if m["month"] == REF:
            m["total"] = int(m["total"] * 0.4 / 10) * 10; m["gg"] = int(m["gg"] * 0.4 / 10) * 10; m["nv"] = m["total"] - m["gg"]
    add("S03", "마지막 달 급락 의심 · 기본 지표 영향 없음", ["손난로", "연탄"], [row(k, w[k]) for k in ("연탄", "손난로")],
        name="s03_last_month_drop", note="C09 에서 손난로의 2026-11 값을 40% 로 줄임")
    prev = [row(r["keyword"], [m for m in r["monthly_volume"] if m["month"] <= "2026-10"]) for r in c10]
    dump(FX / "s04_regular_prev_ref2026-10.json", envelope(keep, prev, note="C10 에서 마지막 달(2026-11)을 뺀 것 · 정기 모드 첫 스냅샷"))
    dump(FX / "s05_regular_probe_same_ref.json", envelope(["머위"], [c10[0]], note="기준월 확인 1개(기준월 2026-11)"))
    with open(FX / "watchlist_v1.csv", "w", encoding="utf-8", newline="") as f:
        f.write("keyword,group\n" + "".join(f"{k},{g}\n" for g, ks in groups.items() for k in ks))
    req, data = scale()
    dump(FX / "x01_1000_request_keywords.json", req)
    dump(FX / "x01_1000_download.json", data)
    C["X01"] = dict(id="X01", mode="once", title="1,000개 규모 · 배열 파일 · 미반환·추가 반환·완전 중복·띄어쓰기",
                    input={"keywords_file": "fixtures/x01_1000_request_keywords.json", "gl": "kr"},
                    fixture="fixtures/x01_1000_download.json", expected="expected/x01_1000_download.csv",
                    expect_counts={"requested": 1000, "response_rows_raw": len(data), "response_rows_unique": len(data) - 2,
                                   "identical_rows_merged": 2, "unreturned": 86, "extra_returned": 41, "spacing_matches": 6})
    dump(FX / "x02_3_download.json", [r for r in c10 if r["keyword"] in ("달래", "봄동", "냉이")])
    C["X02"] = dict(id="X02", mode="once", title="배열 파일 3개 = 봉투 값", input={"keywords": ["달래", "봄동", "냉이"], "gl": "kr"},
                    fixture="fixtures/x02_3_download.json", expected=None)
    for cid in ("R01", "R02"):
        C[cid] = dict(id=cid, mode="regular", title="정기 모드", input={"watchlist": "fixtures/watchlist_v1.csv", "gl": "kr"})
    # 기대값 · 독립 계산기
    for c in C.values():
        if c.get("expected") and c["id"] != "S02":
            src = FX / pathlib.Path(c["fixture"]).name
            if c["id"] == "X01":
                tmp = FX / "_x01_env.json"; dump(tmp, {"data": data}); src = tmp
            subprocess.run([sys.executable, str(HERE / "oracle.py"), str(src), "-o", str(HERE / c["expected"])], check=True,
                           capture_output=True)
            if c["id"] == "X01":
                tmp.unlink()
    subprocess.run([sys.executable, str(HERE / "oracle.py"), str(FX / "s04_regular_prev_ref2026-10.json"), "-o",
                    str(EXP / "s04_regular_prev_ref2026-10.csv")], check=True, capture_output=True)
    # 정기 모드 지난번 대비 기대값 (독립 계산 · 기본 임계값 10% · 20%p · 기저 3,000)
    def w_(mv, end, n):
        d = {m["month"]: m for m in mv}
        vals = [d.get(shift(end, i), {}).get("total") for i in range(n)]
        return None if any(v is None for v in vals) else sum(vals)
    def y3(mv, end):
        c, p = w_(mv, shift(end, 1), 3), w_(mv, shift(end, 13), 3)
        return None if c is None or p is None or p < 3000 else round(c / p - 1, 4)
    rows = []
    for r in c10:
        mv = r["monthly_volume"]
        a, b = w_(mv, "2026-10", 12), w_(mv, REF, 12)
        ya, yb = y3(mv, "2026-10"), y3(mv, REF)
        dp_ = (b - a) / a
        dy = (yb - ya) if ya is not None and yb is not None else 0
        big = abs(dp_) >= 0.10 or abs(dy) >= 0.20
        sign = dp_ if abs(dp_) >= 0.10 else dy
        rows.append({"keyword": r["keyword"], "prev_ref_month": "2026-10", "ref_month": REF, "prev_vol_12m": a, "vol_12m": b,
                     "delta_vol_12m": b - a, "direction": ("늘어남" if sign > 0 else "줄어듦") if big else "변화 작음",
                     "prev_yoy_3m": "" if ya is None else ya, "yoy_3m": "" if yb is None else yb})
    with open(EXP / "r01_changes.csv", "w", encoding="utf-8", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
    order = ["C00", "C01", "C02", "C03", "C04", "C05", "C06", "C07", "C08", "C09", "C10", "C11", "S01", "S02", "S03",
             "R01", "R02", "X01", "X02"]
    dump(HERE / "cases.json", {"schema": "lm-search-volume-tracker/testset/v2", "created": QAT, "data_as_of": REF,
                               "note": "가상의 고정 픽스처 · make_fixtures.py 가 만든다 · 실제 요청·응답 없음",
                               "cases": [{k: v for k, v in C[i].items() if v is not None} for i in order]})
    print(f"픽스처 {len(list(FX.glob('*')))}개 · 기대값 {len(list(EXP.glob('*.csv')))}개 · 사례 {len(order)}건")


if __name__ == "__main__":
    main()
