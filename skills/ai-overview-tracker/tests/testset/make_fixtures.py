#!/usr/bin/env python3
"""make_fixtures.py · the virtual fixed test set (no real brand, no real response, example domains only).

Brands: owner 별빛렌터카 (aliases 별빛렌트 · 별빛 → held, 2 characters) · competitor 달빛렌터카 (alias 달빛렌트) · competitor QXR (alias qxr).
Domains: owner example-starlight.com (candidate starlight-rent.example) · competitor example-moon.com · third parties *.example.*.
The AIO bodies follow the shape of real ai_overview / serp responses (text_blocks · snippet · list · bold · snippet_links ·
reference_indexes · references) checked on 2026-12-28; the words are made up.

Writes fixtures/v01_aio.json (ai_overview items, first diagnosis) and fixtures/runs/<run>.json (serp responses per keyword
for the monthly scenario: baseline → 2027-01 → 2027-02 → 2027-04 → 2027-05 → 2027-06 → 2027-07) and fixtures/zero/*.json.
Expected values are written by hand in cases.json (not computed by the skill).

    python3 tests/testset/make_fixtures.py
"""
import json, pathlib

HERE = pathlib.Path(__file__).resolve().parent
FX = HERE / "fixtures"
O, C, Q = "별빛렌터카", "달빛렌터카", "QXR"
OWN, MOON = "https://www.example-starlight.com", "https://example-moon.com"

VOL = {"K1": 9000, "K2": 9000, "K3": 6000, "K4": 5000, "K5": 4000, "K6": 3000, "K7": 2000, "K8": 1500, "K9": 1000,
       "K10": 800, "K11": 500, "K12": 300}
KW = {"K1": "장기렌트 비교", "K2": "장기 렌트 비교", "K3": "전기차 렌트", "K4": "법인 렌트", "K5": "렌트 견적", "K6": "중고차 렌트",
      "K7": "신차 렌트", "K8": "렌트 후기", "K9": "렌트 보험", "K10": "렌트 가격", "K11": "단기 렌트", "K12": "렌트 서울",
      "K13": "렌트 추천"}


def ref(i, title, url, source="example", snippet="…"):
    r = {"index": i, "title": title, "snippet": snippet, "source": source}
    if url is not None:
        r["url"] = url
    return r


def block(paras, refs=None, with_refs=True):
    b = {"sequence": 1, "type": "ai_overview", "ved": {"type": 171865}, "text_blocks": paras}
    if with_refs:
        b["references"] = refs or []
    return b


def p(text, **kw):
    return dict({"type": "paragraph", "snippet": text}, **kw)


def lst(*items):
    return {"type": "list", "list": list(items)}


# ───────── AIO bodies, by version (v = base · alt = changed in a later month)
def aio(k, v="base"):
    if k == "K1":
        if v == "base":
            return block([p(f"장기렌트를 비교할 때는 {O}와 {C}의 월 납입금과 보증금을 함께 보세요.", reference_indexes=[0, 1]),
                          lst({"snippet": "계약 기간: 보통 36~60개월입니다.", "reference_indexes": [2]})],
                         [ref(0, "Starlight Rent long-term", OWN + "/longterm", "Starlight"), ref(1, "Moon long-term", MOON + "/lt", "Moon"),
                          ref(2, "장기렌트 고르는 법", "https://blog.example.net/a1", "blog")])
        # alt: owner mention and citation gone
        return block([p(f"장기렌트는 {C} 같은 대형사의 월 납입금과 보증금을 비교하세요.", reference_indexes=[0])],
                     [ref(0, "Moon long-term", MOON + "/lt", "Moon"), ref(1, "장기렌트 고르는 법", "https://blog.example.net/a1", "blog")])
    if k == "K2":   # space variant of K1, older snapshot → merged into K1 on the first diagnosis
        return block([p(f"{C} 장기렌트 비교 안내입니다.")], [ref(0, "Moon", MOON + "/lt", "Moon")])
    if k == "K3":
        if v == "base":
            return block([p(f"전기차 렌트는 {C}의 충전 혜택이 자주 언급됩니다.", reference_indexes=[0])],
                         [ref(0, "전기차 렌트 후기", "https://m.blog.example.net/ev", "blog"), ref(1, "EV 렌트 리뷰", "https://review.example.org/ev", "review")])
        return block([p(f"전기차 렌트는 {O}와 {C}가 충전 혜택을 줍니다.", reference_indexes=[0])],
                     [ref(0, "전기차 렌트 후기", "https://m.blog.example.net/ev", "blog"), ref(1, "EV 렌트 리뷰", "https://review.example.org/ev", "review")])
    if k == "K4":
        return block([p("법인 렌트는 비용 처리가 쉽습니다.", bold=[f"{O} 법인 플랜"],
                        snippet_links=[{"text": "법인 플랜", "url": OWN + "/corp"}])],
                     [ref(0, "Starlight business", "https://starlight-rent.example/biz", "starlight-rent"), ref(1, "Moon biz", MOON + "/biz", "Moon")])
    if k == "K5":
        return block([p("렌트 견적은 차종과 기간에 따라 달라집니다.", reference_indexes=[0])],
                     [ref(0, "견적 계산기", "https://example-starlight.com/quote", "Starlight"),
                      ref(1, "쇼핑", "https://www.google.com/search?q=rent&prds=pid:1", "Google")])
    if k == "K6":
        return block([p(f"중고차 렌트는 {C}가 많이 찾는 편이고 qxrental 할인 행사도 있습니다.")],
                     [ref(0, "중고차 렌트 리뷰", "https://review.example.org/used", "review")])
    if k == "K7":
        return block([p("신차 렌트는 ＱＸＲ 신차 프로모션과 별빛 프로모션이 소개됩니다.")],
                     [ref(0, "신차 소식", "https://news.example.com/new", "news")])
    if k == "K8":
        return block([lst({"snippet": "별빛렌트 이용 후기는 대체로 친절하다는 평이 많습니다."})],
                     [ref(0, f"{O} 후기 모음", "https://blog.example.net/review", "blog")])
    if k == "K9":
        return block([p("렌트 보험은 자차 보험 포함 여부를 확인하세요.")], [ref(0, "렌트 보험", "https://insurance.example.com/a", "ins")])
    if k == "K10":
        return block([p(f"렌트 가격은 {O}와 {C}의 공식 가격표를 보세요.", reference_indexes=[0, 1])],
                     [ref(0, "Moon price", MOON + "/price", "Moon"), ref(1, "Starlight price", "https://example-starlight.com/price", "Starlight")])
    if k == "K11":   # no references key (D6)
        return block([p(f"단기 렌트는 {O} 앱에서 바로 예약합니다.", snippet_links=[{"text": "앱", "url": OWN + "/short"}])], with_refs=False)
    if k == "K12":   # place card (empty url, source Google) and a Google redirect link (no host)
        return block([p(f"서울 렌트 지점은 {C} 강남점이 가깝습니다.")],
                     [ref(0, f"{C} 강남점", None, "Google", "서울 강남구 · 평점 4.5"), ref(1, "서울 렌트 영상", "/goto?url=CAESabc", "Instagram")])
    if k == "K13":
        return block([p(f"렌트 추천 목록에는 {O}가 자주 오릅니다.", reference_indexes=[0])],
                     [ref(0, "렌트 추천", "https://blog.example.net/best", "blog")])
    raise KeyError(k)


DATE = {"K1": "2026-12-20T01:00:00.000Z", "K2": "2026-11-02T01:00:00.000Z", "K3": "2026-12-18T01:00:00.000Z",
        "K4": "2026-12-15T01:00:00.000Z", "K5": "2026-12-12T01:00:00.000Z", "K6": "2026-12-10T01:00:00.000Z",
        "K7": "2026-12-08T01:00:00.000Z", "K8": "2026-12-06T01:00:00.000Z", "K9": "2026-12-04T01:00:00.000Z",
        "K10": "2026-12-02T01:00:00.000Z", "K11": "2026-11-30T01:00:00.000Z", "K12": "2026-08-20T01:00:00.000Z",
        "K13": "2026-12-20T05:00:00.000Z"}


def first_items():
    items = []
    for k in ["K1", "K3", "K4", "K5", "K6", "K7", "K8", "K9", "K10", "K11", "K12", "K2"]:
        items.append({"keyword": KW[k], "feature_type": "aio", "volume": VOL[k], "collected_at": DATE[k], "data": aio(k)})
    items.sort(key=lambda x: -x["volume"])
    return items


def serp(k, state, date=None, v="base"):
    env = {"result": "OK", "reason": "SUCCESS", "version": "1.0.41", "request_at": "2027-01-05T00:00:00.000Z",
           "request_detail": {"keyword": KW[k], "gl": "kr", "num": 20, "device": "mobile", "features": ["ai_overview"]},
           "cost_detail": {"total_cost": 0.1}}
    if state == "error":
        return {"result": "FAILED", "reason": "Internal Server Error"}
    if state != "no_snapshot":
        env["collected_at"] = date
    env["data"] = [aio(k, v)] if state == "aio_present" else []
    return env


def d(m, day):
    return f"{m}-{day:02d}T01:00:00.000Z"


WATCH = ["K1", "K3", "K4", "K5", "K6", "K7", "K8", "K9", "K10", "K11", "K12", "K13"]


def runs():
    R = {}
    base = {k: serp(k, "aio_present", DATE[k]) for k in WATCH if k != "K13"}
    base["K13"] = serp("K13", "snapshot_no_aio", DATE["K13"])
    R["baseline"] = base
    jan = dict(base)
    jan.update({"K1": serp("K1", "aio_present", d("2027-01", 3), "alt"), "K3": serp("K3", "aio_present", d("2027-01", 3), "alt"),
                "K5": serp("K5", "aio_present", d("2027-01", 3)), "K6": serp("K6", "aio_present", "2026-11-01T01:00:00.000Z"),
                "K7": serp("K7", "no_snapshot"), "K8": serp("K8", "error"), "K9": serp("K9", "snapshot_no_aio", d("2027-01", 3)),
                "K10": serp("K10", "aio_present", d("2027-01", 3)), "K11": serp("K11", "aio_present", d("2027-01", 3)),
                "K12": serp("K12", "aio_present", d("2027-01", 3)), "K13": serp("K13", "aio_present", d("2027-01", 3))})
    R["2027-01"] = jan
    feb = dict(jan)
    feb.update({"K1": serp("K1", "aio_present", d("2027-02", 2), "alt"), "K3": serp("K3", "aio_present", d("2027-02", 2)),
                "K4": serp("K4", "aio_present", d("2027-02", 2)), "K5": serp("K5", "aio_present", d("2027-02", 2)),
                "K8": serp("K8", "aio_present", d("2027-02", 2)), "K9": serp("K9", "snapshot_no_aio", d("2027-02", 2)),
                "K10": serp("K10", "aio_present", d("2027-02", 2)), "K11": serp("K11", "aio_present", d("2027-02", 2)),
                "K12": serp("K12", "aio_present", d("2027-02", 2)), "K13": serp("K13", "aio_present", d("2027-02", 2))})
    R["2027-02"] = feb
    apr = dict(feb)
    apr["K5"] = serp("K5", "aio_present", d("2027-04", 2))
    R["2027-04"] = apr
    R["2027-05"] = dict(apr)                       # nothing refreshed → no_new_snapshot
    jun = dict(apr)
    jun["K4"] = serp("K4", "aio_present", d("2027-06", 2))   # same body; dictionary v2 approves starlight-rent.example
    jun["K10"] = serp("K10", "aio_present", d("2027-06", 2))
    R["2027-06"] = jun
    R["2027-07"] = {k: serp(k, "error") for k in WATCH}      # every call fails → failed
    return R


def zero():
    """Denominator zero: three keywords, every screen without an AIO, no volume."""
    return {"baseline": {k: serp(k, "snapshot_no_aio", DATE[k]) for k in ("K9", "K11", "K12")}}


def list_mode():
    """Keyword list mode (no ai_overview): six listed keywords with every serp state — 3 with an AI Overview, 1 screen without,
    1 with no stored screen, 1 failing call."""
    return {"baseline": {"K1": serp("K1", "aio_present", DATE["K1"]), "K3": serp("K3", "aio_present", DATE["K3"]),
                         "K9": serp("K9", "snapshot_no_aio", DATE["K9"]), "K7": serp("K7", "no_snapshot"), "K8": serp("K8", "error"),
                         "K10": serp("K10", "aio_present", DATE["K10"])}}


def main():
    FX.mkdir(parents=True, exist_ok=True)
    (FX / "runs").mkdir(exist_ok=True)
    (FX / "zero").mkdir(exist_ok=True)
    (FX / "v01_aio.json").write_text(json.dumps(first_items(), ensure_ascii=False, indent=1), encoding="utf-8")
    for r, by in runs().items():
        (FX / "runs" / f"{r}.json").write_text(json.dumps({KW[k]: v for k, v in by.items()}, ensure_ascii=False, indent=1), encoding="utf-8")
    for r, by in zero().items():
        (FX / "zero" / f"{r}.json").write_text(json.dumps({KW[k]: v for k, v in by.items()}, ensure_ascii=False, indent=1), encoding="utf-8")
    (FX / "list").mkdir(exist_ok=True)
    for r, by in list_mode().items():
        (FX / "list" / f"{r}.json").write_text(json.dumps({KW[k]: v for k, v in by.items()}, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(FX / "watch_extra.txt", "w", encoding="utf-8") as f:
        f.write(KW["K13"] + "\n")
    print(f"fixtures → {FX}")


if __name__ == "__main__":
    main()
