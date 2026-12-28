#!/usr/bin/env python3
"""검증 모드 — 문서 속 수치 주장을 표와 대조한다 (SKILL.md «검증 모드»).

claims.json은 Claude가 문서에서 뽑고 사람이 확인한 목록이다. 주장마다 조건 네 가지를 고정한다(v0.2.0):
  [{"id": "a", "text": "보리차 연간 검색량은 약 9만 건", "keyword": "보리차", "metric": "vol_12m", "value": 80000,
    "period": {"from": "2025-12", "to": "2026-11"}, "gl": "kr", "engine": "total", "unit": "건"}, …]
  또는 {"claims": [...]}
  - period  주장이 말하는 관측 기간(달 구간). 표 지표의 창과 다르면 «확인 불가»(기간 불일치) + 지금 값(latest_value)
  - gl      kr·jp·us. 표의 시장과 다르면 «확인 불가»
  - engine  total(합계)·gg(구글)·nv(네이버). 엔진 열이 없는 지표·시장이면 «확인 불가»
  - unit    검색량 «건» · 비율 «%» · 정점 «월». 지표와 단위가 어긋나면 «확인 불가»
  네 가지 중 하나라도 비면 «확인 불가»(주장 조건 누락) — 추측해 채우지 않는다.

판정 규칙:
  - 표에서 그 키워드 후보가 둘 이상(표기 변형 여러 행 등)이면 «확인 불가»(후보 여러 개) — 첫 후보를 고르지 않는다
  - 값이 빈칸(결측 월이 든 창·기저 부족·미반환)이면 «확인 불가» + 사유. 결측이 든 창은 합도 빈칸이다(부분합으로 판정하지 않음)
  - 검색량류: |실측 − 주장| ÷ 주장 ≤ ±10%(--tol) 이면 맞음 [가정].
      0 대 0은 맞음, 주장 0 대 실측 양수는 다름 + 절대 차이(무한대 비율을 내지 않는다)
  - 비율류(전년 대비): 방향 + 고정 5%p [가정]. 상대 오차와 섞지 않는다.
      주장이 증가(>0)·감소(<0)면 실측 방향이 같고 |실측 − 주장| ≤ 5%p일 때 맞음.
      주장이 보합(0 또는 "보합")이면 |실측| ≤ 5%p일 때 맞음.
  - 표에 없는 지표(판매 순위·매출·점유 등)는 검색 데이터로 판정하지 않는다 → 확인 불가.

    python3 verify_claims.py claims.json --table out/table.csv -o verdicts.csv [--tol 0.10]
"""
import argparse, csv, json, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from series_dedup import canon  # noqa: E402
from trend_yoy import shift  # noqa: E402

RATE_TOL = 0.05   # [가정] 비율 주장 허용 차이 — 고정 5%p(--tol과 무관)
VOLUME = {"vol_12m": "최근 12개월 합", "sum_6m": "최근 6개월 합", "sum_3m": "최근 3개월 합",
          "sum_3m_ex_last": "마지막 달 제외 3개월 합",
          "avg_12m": "최근 12개월 월 평균", "avg_6m": "최근 6개월 월 평균", "avg_3m": "최근 3개월 월 평균",
          "avg_3m_ex_last": "마지막 달 제외 3개월 월 평균",
          "custom_sum": "지정 기간 합", "custom_avg": "지정 기간 월 평균", "api_volume_total": "응답 12개월 합"}
RATE = {"yoy_3m": "3개월 전년 대비(마지막 달 제외)", "yoy_3m_incl_last": "3개월 전년 대비(마지막 달 포함)",
        "yoy_6m": "6개월 전년 대비(마지막 달 제외)", "yoy_12m": "12개월 전년 대비(마지막 달 제외)",
        "custom_yoy": "지정 기간 전년 대비"}
TEXT = {"peak_month_12m": "최근 12개월 정점 월"}
UNIT = {**{m: "건" for m in VOLUME}, **{m: "%" for m in RATE}, **{m: "월" for m in TEXT}}
# 엔진별 열이 있는 지표 → 열 이름
ENGINE_COL = {("vol_12m", "gg"): "vol_12m_gg", ("vol_12m", "nv"): "vol_12m_nv",
              ("avg_12m", "gg"): "avg_12m_gg", ("avg_12m", "nv"): "avg_12m_nv",
              ("sum_6m", "gg"): "sum_6m_gg", ("sum_6m", "nv"): "sum_6m_nv",
              ("sum_3m", "gg"): "sum_3m_gg", ("sum_3m", "nv"): "sum_3m_nv",
              ("yoy_3m", "gg"): "yoy_3m_gg", ("yoy_3m", "nv"): "yoy_3m_nv",
              ("custom_sum", "gg"): "custom_sum_gg", ("custom_sum", "nv"): "custom_sum_nv"}
STATUS_COL = {"yoy_3m": "status", "yoy_3m_incl_last": "status_incl_last", "sum_3m": "status_incl_last",
              "avg_3m": "status_incl_last", "sum_3m_ex_last": "status", "avg_3m_ex_last": "status",
              "yoy_3m_gg": "status_gg", "yoy_3m_nv": "status_nv", "custom_yoy": "custom_status"}
COLS = ["id", "text", "keyword", "matched_keyword", "metric", "metric_name", "gl", "engine", "unit",
        "claim_period", "period", "claimed", "observed", "diff", "verdict", "reason", "latest_value",
        "ref_month", "queried_at", "label"]


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def metric_window(m, r):
    """지표의 관측 창 (from, to). 기준월 기준. 지정 기간 지표는 그 행의 custom_from~to."""
    ref = r.get("ref_month", "")
    if not ref:
        return None
    if m.startswith("custom_"):
        return (r.get("custom_from", ""), r.get("custom_to", "")) if r.get("custom_from") else None
    return {"vol_12m": (shift(ref, 11), ref), "avg_12m": (shift(ref, 11), ref), "api_volume_total": (shift(ref, 11), ref),
            "peak_month_12m": (shift(ref, 11), ref),
            "sum_6m": (shift(ref, 5), ref), "avg_6m": (shift(ref, 5), ref),
            "sum_3m": (shift(ref, 2), ref), "avg_3m": (shift(ref, 2), ref), "yoy_3m_incl_last": (shift(ref, 2), ref),
            "sum_3m_ex_last": (shift(ref, 3), shift(ref, 1)), "avg_3m_ex_last": (shift(ref, 3), shift(ref, 1)),
            "yoy_3m": (shift(ref, 3), shift(ref, 1)), "yoy_6m": (shift(ref, 6), shift(ref, 1)),
            "yoy_12m": (shift(ref, 12), shift(ref, 1))}.get(m)


def claim_period(c):
    p = c.get("period")
    if isinstance(p, dict) and p.get("from") and p.get("to"):
        return (str(p["from"]), str(p["to"]))
    if isinstance(p, str) and "~" in p:
        a, b = p.split("~", 1)
        return (a.strip(), b.strip())
    return None


def direction(x):
    return "증가" if x > 0 else "감소" if x < 0 else "보합"


def judge(c, rows, tol):
    m = c.get("metric", "")
    eng = str(c.get("engine") or "").strip().lower()
    base = {"id": c.get("id", ""), "text": c.get("text", ""), "keyword": c.get("keyword", ""), "metric": m,
            "claimed": c.get("value", ""), "gl": c.get("gl", ""), "engine": eng, "unit": c.get("unit", ""),
            "claim_period": "~".join(claim_period(c) or ())}
    name = VOLUME.get(m) or RATE.get(m) or TEXT.get(m)

    def unk(reason, **kw):
        return {**base, **kw, "verdict": "확인 불가", "reason": reason, "label": "[데이터 공백]"}
    if not name:
        return unk("검색 데이터로 판정하지 않는 지표(판매·매출·순위·점유 등)", metric_name=m)
    base["metric_name"] = name
    lack = [k for k, ok in (("기간", claim_period(c)), ("시장", c.get("gl")), ("엔진", eng), ("단위", c.get("unit"))) if not ok]
    if lack:
        return unk(f"주장 조건 누락({'·'.join(lack)}) — 문서에서 확인해 claims.json에 적을 것")
    if eng not in ("total", "gg", "nv"):
        return unk(f"엔진 값 '{eng}'을 모름 — total·gg·nv 중 하나")
    if c.get("unit") != UNIT[m] and not (UNIT[m] == "%" and c.get("unit") in ("%p", "배")):
        return unk(f"단위 불일치 — 주장 {c.get('unit')} · 지표 {UNIT[m]}")
    k = canon(c.get("keyword", ""))
    cand = [r for r in rows if r.get("canonical") == k or k in [canon(x) for x in (r.get("requested_as") or "").split("|") if x]]
    live = [r for r in cand if r.get("match_status") != "미반환"]
    if len(live) > 1:   # 같은 시계열 중복(dup_of)은 대표 행이 후보에 있으면 뺀다
        names = {r["keyword"] for r in live}
        live = [r for r in live if not (r.get("dup_of") and r["dup_of"] in names)]
    if not live:
        return unk("미반환 — 응답에 없는 키워드" if cand else "표에 없는 키워드 — 조회 목록에 넣을 것")
    if len(live) > 1:
        return unk(f"후보 여러 개({' · '.join(r['keyword'] for r in live)}) — 어느 행인지 정해 키워드를 그 표기로 적을 것")
    r = live[0]
    ref = r.get("ref_month", "")
    base.update(matched_keyword=r["keyword"], ref_month=ref, queried_at=r.get("queried_at", ""))
    if r.get("gl") and str(c.get("gl")).lower() != r.get("gl"):
        return unk(f"시장 불일치 — 주장 {c.get('gl')} · 표 {r.get('gl')}")
    col = m if eng == "total" else ENGINE_COL.get((m, eng))
    if not col:
        return unk(f"이 지표는 엔진별 값이 없음({m}·{eng}) — total로 적거나 다른 지표")
    if eng != "total" and r.get("gl") and r.get("gl") != "kr":
        return unk("엔진 분리는 한국만 — 이 시장은 구글 총량뿐")
    win = metric_window(m, r)
    base["period"] = "~".join(win) if win else ""
    obs = r.get(col, "")
    base["latest_value"] = obs
    cp = claim_period(c)
    if win and cp != tuple(win):
        return unk(f"기간 불일치 — 주장 {cp[0]}~{cp[1]} · 표 지표 {win[0]}~{win[1]}(기준월 {ref}). "
                   "주장 기간으로 다시 조회하거나(--from/--to → custom_*) latest_value로 갱신")
    if obs in ("", None):
        st = r.get(STATUS_COL.get(col, STATUS_COL.get(m, "status")), "")
        why = {"gate": "기저 부족 — 전년 3개월 합이 3,000 미만이라 증감을 내지 않음",
               "na": "비교 창에 결측 월 — 계산 불가(부분합으로 판정하지 않음)"}.get(st)
        if not why and str(st).startswith("미반영"):
            why = f"지정 기간에 아직 집계되지 않은 달 — {st}"
        return unk(why or (r.get("missing_reason") or "값 없음 — 창에 결측 월"))
    if m in TEXT:
        ok = str(obs) == str(c.get("value"))
        return {**base, "observed": obs, "verdict": "맞음" if ok else "다름", "reason": f"실측 {obs}", "label": "[실제 데이터]"}
    o, v = num(obs), num(c.get("value"))
    if v is None and m in RATE and str(c.get("value")).strip() == "보합":
        v = 0.0
    if v is None or o is None:
        return unk("주장에 숫자가 없음")
    if m in VOLUME:
        if v == 0:
            ok = o == 0
            return {**base, "observed": fmt(o), "diff": fmt(o - v), "verdict": "맞음" if ok else "다름",
                    "reason": "주장 0건 · 실측 0건" if ok else f"주장 0건 · 실측 {o:,.0f}건 (절대 차이 {o - v:+,.0f}건)",
                    "label": "[실제 데이터]"}
        err = (o - v) / v
        ok = abs(round(err, 6)) <= tol
        return {**base, "observed": fmt(o), "diff": round(err, 4), "verdict": "맞음" if ok else "다름",
                "reason": f"실측 {o:,.0f}건 · 주장 대비 {err:+.1%} (허용 ±{tol:.0%})", "label": "[실제 데이터]"}
    gap = o - v
    dc, do = direction(v), direction(o)
    within = round(abs(gap), 6) <= RATE_TOL
    ok = within if dc == "보합" else (within and dc == do)
    why = f"실측 {o:+.1%}({do}) · 주장 {v:+.1%}({dc}) · 차이 {gap * 100:+.2f}%p (허용 방향 같음 + 5%p)"
    if dc == "보합":
        why = f"실측 {o:+.1%} · 주장 보합 · 허용 ±5%p"
    return {**base, "observed": o, "diff": round(gap, 4), "verdict": "맞음" if ok else "다름", "reason": why,
            "label": "[실제 데이터]"}


def fmt(x):
    return int(x) if x == int(x) else x


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("claims")
    ap.add_argument("--table", required=True)
    ap.add_argument("--tol", type=float, default=0.10, help="검색량류 허용 상대 오차 (비율류는 고정 5%%p)")
    ap.add_argument("-o", "--out", default="verdicts.csv")
    a = ap.parse_args()
    cl = json.load(open(a.claims, encoding="utf-8"))
    cl = cl.get("claims", cl) if isinstance(cl, dict) else cl
    with open(a.table, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    out = [judge(c, rows, a.tol) for c in cl]
    with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore"); w.writeheader()
        for r in out:
            w.writerow({c: r.get(c, "") for c in COLS})
    for r in out:
        print(f"  [{r['id']}] {r['verdict']} — {r.get('text', '')} · {r['reason']} {r['label']}")
    print(f"→ {a.out}")


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    main()
