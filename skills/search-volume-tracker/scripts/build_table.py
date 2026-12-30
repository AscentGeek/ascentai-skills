#!/usr/bin/env python3
"""표 조립 — 병합한 keyword_info 응답을 키워드당 한 행 표로 만든다 (SKILL.md STEP 4~6).

계산은 공유 사본을 쓴다: 기준월·지연은 check_refmonth.py, 창 합계·결측 처리는 trend_yoy.py(shift·window·acc),
완전 중복 행 합침·같은 시계열 중복·canonical은 series_dedup.py. 여기서 새로 하는 일은
요청↔응답 매칭, 표 열 조립, 그룹 하한·상한, 월별 표, 동기간 비교, 파일 쓰기다.

    python3 build_table.py merged.json --request request.json --queried-at 2026-12-23 --outdir out [--xlsx]

산출물(outdir):
  table.csv        키워드당 한 행 (열 목록은 SKILL.md «산출물»)
  monthly.csv      월별 값 세로형 (기간 지정 반영) — 앞 여섯 열은 공통 열
                   keyword, engine, ref_month, queried_at, value, missing_reason, month, gl, group, label
                   engine: total(합계)·gg(구글)·nv(네이버). 기준월 이후 요청 달은 value 빈칸 + «미반영»
  matching.csv     요청↔응답 매칭 · requested, response_keyword, match_status, possible_match, similar_to
  groups.csv       그룹·표기 변형 묶음 하한·상한
  same_period.csv  연도별 같은 달 구간 합 (--same-period-years [--same-months 01-08])
  deck.csv         장표용 표 — 입력 행 순서 · 반환 여부 · 조회 표기 · 비교 월을 적은 열 이름 (몇 열만 · 1.1.0)
  summary.json     표 머리(기준월/조회일/지연)·매칭 수·알림 · 지난번과 같은 기준월인지(--previous)
  table.xlsx       (--xlsx) 한국어 엑셀 — 요약(답·핵심 숫자·기간별 비교·시사점·기준·결측 안내·월별 추이 차트) · 장표용(= deck.csv)
                   · 월별 · 전체 지표 · 월별_엔진 · 매칭 · [그룹] · [동기간] · 정보 · 열 설명(한국어 이름 ↔ CSV 영문 코드)
                   CSV 는 기계용 영문 열 이름 그대로다 (1.1.1)

    --notes notes.json  {"answer": [3~5줄], "implications": [2~5줄]} — LLM 이 질문에 맞춰 쓴 «요약» 시트 문장.
                   없으면 표의 숫자로 만든 자동 문장을 쓴다

    --previous <지난번 table.csv · summary.json · snapshot_*.csv>
                   지난번 결과의 기준월과 비교해 같으면 «새 데이터 없음»을 맨 먼저 알린다(summary.new_data=false)
"""
import argparse, csv, difflib, json, pathlib, re, subprocess, sys
from datetime import date

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from series_dedup import canon, collapse_identical, dedup_map  # noqa: E402  (공유 사본 · 계약 T5)
from trend_yoy import acc, shift, window  # noqa: E402  (공유 사본 · 계약 T3·T6)

GATE = 3000                 # 계약 T4 — 전년 3개월 합 < 3,000이면 증감 생략
YEAR_GATE = GATE * 4        # 12개월 창 기저(12,000) — «연도별»·«해석»의 해마다 증감률에도 같은 게이트(1.1.3)
SIM = 0.8                   # [가정] possible_match 글자 유사도 하한 (difflib, 공백 제거 후)
TABLE_SCHEMA = "svt-table/v2"   # 표 규격 판 — 예약 지시문 틀의 snapshot 열과 같은 규격(앞 CORE_COLS)
# snapshot 규격(정기 모드·예약 지시문 공통). table.csv는 이 열로 시작하고 나머지를 덧붙인다.
CORE_COLS = [
    "keyword", "group", "requested_as", "match_status", "canonical", "gl", "ref_month", "queried_at",
    "vol_12m", "vol_12m_gg", "vol_12m_nv", "avg_12m", "sum_3m", "avg_3m", "yoy_3m", "status",
    "peak_month_12m", "missing_reason", "label", "table_schema",
]
TABLE_COLS = CORE_COLS + [
    "lag_months", "rep_keyword", "dup_of",
    "vol_12m_missing_months", "valid_months_12m", "avg_12m_gg", "avg_12m_nv",
    "sum_6m", "sum_6m_gg", "sum_6m_nv", "avg_6m",
    "sum_3m_gg", "sum_3m_nv", "sum_3m_prev_year", "yoy_3m_incl_last", "status_incl_last",
    "sum_3m_ex_last", "avg_3m_ex_last", "sum_3m_ex_last_prev_year",
    "yoy_3m_gg", "status_gg", "yoy_3m_nv", "status_nv",
    "yoy_6m", "yoy_12m",
    "peak_month_48m", "season_peak_month", "season_peak_by_year", "season_repeat", "season_pattern", "valid_months_48m",
    "last_month_flag", "missing_months_total", "api_volume_total",
    "group_low", "group_high", "possible_match", "similar_to", "period_note", "retry_query",
    "input_row",   # 1.1.0 — 요청 목록에서 몇 번째 줄인지(1부터). 추가 반환은 빈칸. 표는 이 순서로 놓는다
    # 1.1.2 — 고객 질문 근거 컬럼(compare/엑셀_컬럼_근거.md): 네이버 비중 · 연도별 12개월 합 · 순위 · 광고 지표
    "nv_share_12m", "vol_12m_prev1", "vol_12m_prev2", "vol_12m_prev3", "rank_vol_12m", "rank_yoy_12m",
    "ads_competition", "ads_competition_index", "ads_cpc_usd",
]
CUSTOM_COLS = ["custom_from", "custom_to", "custom_months", "custom_sum", "custom_avg", "custom_sum_gg", "custom_sum_nv",
               "custom_sum_prev_year", "custom_yoy", "custom_status"]
MONTHLY_COLS = ["keyword", "engine", "ref_month", "queried_at", "value", "missing_reason",   # 공통 열(방향 문서 순서)
                "month", "gl", "group", "label"]
ENGINE_NAME = {"total": "합계", "gg": "구글", "nv": "네이버"}
# 장표용 표의 «반환 여부» — match_status 를 사람이 읽는 말로 (1.1.0)
RETURNED = {"요청 일치": "반환", "표기 매칭": "반환(띄어쓰기 다름)", "재조회 매칭": "재조회로 찾음",
            "재조회 매칭(다른 표기)": "재조회로 찾음(다른 표기 · 같은 대상인지 확인)",
            "미반환": "미반환(0건이 아님)", "추가 반환": "추가 반환(요청하지 않음)"}
DEMO = [("f_gender_ratio", "demo_female_pct"), ("m_gender_ratio", "demo_male_pct"),
        ("a0_ratio", "demo_age0_12_pct"), ("a13_ratio", "demo_age13_19_pct"), ("a20_ratio", "demo_age20_24_pct"),
        ("a25_ratio", "demo_age25_29_pct"), ("a30_ratio", "demo_age30s_pct"), ("a40_ratio", "demo_age40s_pct"),
        ("a50_ratio", "demo_age50plus_pct")]


def load(path):
    o = json.load(open(path, encoding="utf-8"))
    if isinstance(o, list):
        return {"data": o}
    return o


def refmonth(path, queried_at):
    """공유 사본 check_refmonth.py로 기준월·지연·마지막 달 의심 수를 받는다."""
    r = subprocess.run([sys.executable, str(HERE / "check_refmonth.py"), str(path), "--queried-at", queried_at, "--json"],
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        sys.exit(f"check_refmonth 실패: {r.stderr.strip() or r.stdout.strip()}")
    return json.loads(r.stdout)


def ratio(cur, prev, miss, gate):
    if miss:
        return "", "na"
    if prev < gate:
        return "", "gate"
    return round(cur / prev - 1, 4), "ok"


def acc_key(s, months, key):
    """엔진별 (합계, 결측월수) — 그 엔진 값이 없는 달은 결측."""
    tot = miss = 0
    for m in months:
        r = s.get(m)
        if r is None or key not in r:
            miss += 1
        else:
            tot += r[key]
    return tot, miss


def months_between(lo, hi):
    """lo~hi 달 목록(양 끝 포함). lo > hi면 빈 목록."""
    out, m = [], lo
    while m <= hi and len(out) < 600:
        out.append(m); m = shift(m, -1)
    return out


def avg(total, n):
    return round(total / n, 1) if total != "" and n else ""


def miss_months(s, months):
    out = []
    for m in months:
        r = s.get(m)
        if r is None:
            out.append(f"{m} 월 없음")
        elif "total" not in r:
            eng = "네이버" if r.get("nv_code") else ""
            eng = eng or ("구글" if r.get("gg_code") else "검색량")
            out.append(f"{m} {eng} 미제공")
    return out


def last_flag(s, ref):
    """마지막 달 미완결 의심 (계약 T2). 두 규칙 중 하나라도 걸리면 표시한다.
    ① 공유 규칙(trend_yoy.py · check_refmonth.py와 같음): 이번 달이 떨어졌고 전월 대비 낙폭이 전년 같은 구간보다 30%p 이상 나쁨
    ② 이 스킬 추가 규칙 [가정]: 마지막 달의 전년 동월 대비 배율이 전달의 전년 동월 대비 배율의 70% 미만
       — 전년에 같은 달 급등이 있던 키워드는 ①로 안 잡힌다(올해도 올랐으니). 배율로 보면 잡힌다(S03)."""
    def v(m):
        r = s.get(m)
        return r["total"] if r and "total" in r and r["total"] else None
    c, p = v(ref), v(shift(ref, 1)); cl, pl = v(shift(ref, 12)), v(shift(ref, 13))
    if None in (c, p, cl, pl):
        return "", False
    a, b = c / p - 1, cl / pl - 1
    shared = a < 0 and (a - b) < -0.30
    if shared:
        return "이상의심: 전월 대비 하락이 전년 같은 구간보다 30%p 이상 큼", True
    if (c / cl) / (p / pl) < 0.70:
        return "이상의심: 마지막 달 전년 동월 대비가 전달보다 30% 이상 낮음", False
    return "", False


def season(s, ref):
    """48개월 계절 피크 [가정]. 기준월로 끝나는 12개월 창 네 개(올해·1년 전·2년 전·3년 전)마다 정점 달을 보고,
    같은 달(MM)이 몇 해 정점이었는지 센다. 결측 달이 있는 창은 정점을 정하지 않는다(«결측»). 창 안 동률은 이른 달."""
    peaks = []
    for k in (3, 2, 1, 0):
        w = window(shift(ref, 12 * k), 12)
        vals = [(m, s[m]["total"]) for m in w if m in s and "total" in s[m]]
        if len(vals) < 12 or max(v for _, v in vals) <= 0:
            peaks.append(""); continue
        best = max(v for _, v in vals)
        peaks.append(next(m for m, v in vals if v == best))
    valid = [p for p in peaks if p]
    out = {"season_peak_by_year": "|".join(p or "결측" for p in peaks)}
    if not valid:
        return {**out, "season_peak_month": "", "season_repeat": "", "season_pattern": "판단 불가(유효 연도 0)"}
    cnt = {}
    for p in valid:
        cnt[p[5:7]] = cnt.get(p[5:7], 0) + 1
    last = {p[5:7]: i for i, p in enumerate(valid)}
    mm = max(cnt, key=lambda x: (cnt[x], last[x]))
    c, n = cnt[mm], len(valid)
    if n < 3:
        pat = f"판단 불가(유효 연도 {n})"
    elif c == n:
        pat = "매년 반복"
    elif c >= 2 and c >= n - 1:
        pat = "대체로 반복"
    else:
        pat = "반복 없음"
    return {**out, "season_peak_month": mm, "season_repeat": f"{c}/{n}", "season_pattern": pat}


def row_metrics(d, ref, gate, custom=None):
    s = {r["month"]: r for r in d["monthly_volume"] if isinstance(r, dict) and r.get("month") <= ref}
    w12 = window(ref, 12)
    v12, m12 = acc(s, w12)
    has_gg = any("gg" in r for r in d["monthly_volume"]); has_nv = any("nv" in r for r in d["monthly_volume"])
    eng = [k for k, h in (("gg", has_gg), ("nv", has_nv)) if h]

    def eng_sum(months, key):
        if key not in eng:
            return ""
        v, mi = acc_key(s, months, key)
        return v if not mi else ""

    out = {"vol_12m": v12 if not m12 else "", "vol_12m_missing_months": m12, "valid_months_12m": 12 - m12,
           "vol_12m_gg": eng_sum(w12, "gg"), "vol_12m_nv": eng_sum(w12, "nv")}
    out["avg_12m"] = avg(out["vol_12m"], 12)
    out["avg_12m_gg"] = avg(out["vol_12m_gg"], 12); out["avg_12m_nv"] = avg(out["vol_12m_nv"], 12)
    w6 = window(ref, 6)
    v6, m6 = acc(s, w6)
    out.update(sum_6m=v6 if not m6 else "", sum_6m_gg=eng_sum(w6, "gg"), sum_6m_nv=eng_sum(w6, "nv"))
    out["avg_6m"] = avg(out["sum_6m"], 6)
    used = set(w12)
    # 3개월 창 — 결측이 하나라도 있으면 합도 빈칸(부분합을 내지 않는다). 전년 창도 같다.
    for end, sfx in ((ref, "_incl"), (shift(ref, 1), "_ex")):
        cw = window(end, 3); pw = [shift(m, 12) for m in cw]
        c, mc = acc(s, cw); p, mp = acc(s, pw)
        y, st = ratio(c, p, mc + mp, gate)
        used |= set(cw) | set(pw)
        c, p = (c if not mc else ""), (p if not mp else "")
        if sfx == "_incl":
            out.update(sum_3m=c, sum_3m_prev_year=p, yoy_3m_incl_last=y, status_incl_last=st,
                       avg_3m=avg(c, 3), sum_3m_gg=eng_sum(cw, "gg"), sum_3m_nv=eng_sum(cw, "nv"))
        else:
            out.update(sum_3m_ex_last=c, sum_3m_ex_last_prev_year=p, yoy_3m=y, status=st, avg_3m_ex_last=avg(c, 3))
            for k in ("gg", "nv"):   # 엔진별 전년 대비 — 합계와 같은 창(마지막 달 제외)·같은 게이트
                if k in eng:
                    ec, emc = acc_key(s, cw, k); ep, emp = acc_key(s, pw, k)
                    out[f"yoy_3m_{k}"], out[f"status_{k}"] = ratio(ec, ep, emc + emp, gate)
                else:
                    out[f"yoy_3m_{k}"], out[f"status_{k}"] = "", ""
    for W in (6, 12):   # 표의 sum_6m·vol_12m 과 같은 창(기준월까지) · 게이트는 창 길이에 비례 [가정]
        # 1.0.0 까지는 마지막 달 제외 창(R−W ~ R−1)이었다. 표에 보이는 12개월 합과 창이 달라 다른 숫자가 나왔다(AR-62).
        cw = window(ref, W); pw = [shift(m, 12) for m in cw]
        c, mc = acc(s, cw); p, mp = acc(s, pw)
        out[f"yoy_{W}m"], out[f"_status_{W}m"] = ratio(c, p, mc + mp, gate * W // 3)   # 상태는 장표용 표의 빈칸 사유로만
        used |= set(cw) | set(pw)
    tot = [(m, s[m]["total"]) for m in w12 if m in s and "total" in s[m]]
    best = max((v for _, v in tot), default=None)
    out["peak_month_12m"] = next((m for m, v in tot if v == best), "") if tot else ""
    w48 = window(ref, 48)
    t48 = [(m, s[m]["total"]) for m in w48 if m in s and "total" in s[m]]
    b48 = max((v for _, v in t48), default=None)
    out["peak_month_48m"] = "|".join(m for m, v in t48 if v == b48) if t48 and b48 else ""
    out["valid_months_48m"] = len(t48)
    out.update(season(s, ref))
    out["last_month_flag"], out["_shared_flag"] = last_flag(s, ref)
    out["missing_months_total"] = sum(1 for r in d["monthly_volume"] if "total" not in r)
    if custom:
        cw = custom["months"]; pw = [shift(m, 12) for m in cw]; n = len(cw)
        beyond = [m for m in cw if m > ref]
        c, mc = acc(s, cw); p, mp = acc(s, pw)
        y, st = ratio(c, p, mc + mp, gate * n // 3 if n else gate)
        if beyond:
            st = f"미반영({beyond[0]}~{beyond[-1]} {len(beyond)}개월은 기준월 {ref} 이후)"
        cs = c if not mc else ""
        out.update(custom_from=cw[0] if cw else "", custom_to=cw[-1] if cw else "", custom_months=n,
                   custom_sum=cs, custom_avg=avg(cs, n), custom_sum_gg=eng_sum(cw, "gg"), custom_sum_nv=eng_sum(cw, "nv"),
                   custom_sum_prev_year=p if not mp else "", custom_yoy=y, custom_status=st)
        used |= {m for m in cw if m <= ref} | set(pw)
    mm = miss_months(s, sorted(used))
    out["missing_reason"] = (", ".join(mm) + "(nv_code:1 등) — 0으로 합산하지 않음 · 그 달이 든 합·평균·증감은 빈칸") if mm else ""
    out["api_volume_total"] = (d.get("ads_metrics") or {}).get("volume_total", "")
    demo = d.get("demography") or {}
    for k, col in DEMO:
        if demo.get(k) is not None:
            out[col] = demo[k]
    return out, s


def best_similar(word, pool):
    cw = canon(word)
    if len(cw) < 2:
        return ""
    scored = [(difflib.SequenceMatcher(None, cw, canon(p)).ratio(), p) for p in pool if len(canon(p)) >= 2]
    scored = [x for x in scored if x[0] >= SIM]
    if not scored:
        return ""
    scored.sort(key=lambda x: (-x[0], x[1]))
    return "|".join(p for _, p in scored[:3])


# ── 엑셀 한국어 열 이름 (1.1.1) — CSV 는 기계용 영문 코드 그대로, 엑셀은 한국어 이름. 코드 ↔ 이름 ↔ 뜻은 «열 설명» 시트
COL_KO = {
    "keyword": ("키워드", "응답 키워드(미반환이면 요청 키워드)"),
    "group": ("그룹", "사용자가 준 그룹"),
    "requested_as": ("요청 키워드", "이 행에 붙은 요청 키워드(여럿이면 |)"),
    "match_status": ("매칭 상태", "요청 일치 · 표기 매칭 · 재조회 매칭 · 추가 반환 · 미반환"),
    "canonical": ("비교용 표기", "공백 제거·소문자 표기 — 같은 키워드 판정용"),
    "gl": ("시장", "kr · jp · us"),
    "ref_month": ("기준월", "모든 행이 가진 마지막 달"),
    "queried_at": ("조회일", "조회한 날"),
    "vol_12m": ("12개월 합", "기준월까지 12개월 검색량 합 — 결측 달이 있으면 빈칸"),
    "vol_12m_gg": ("12개월 합(구글)", "구글만 — 엔진 열이 없는 시장은 빈칸"),
    "vol_12m_nv": ("12개월 합(네이버)", "네이버만 — 한국만"),
    "avg_12m": ("월평균(12개월)", "12개월 합 ÷ 12"),
    "sum_3m": ("최근 3개월 합", "기준월까지 3개월 합"),
    "avg_3m": ("최근 3개월 월평균", "최근 3개월 합 ÷ 3"),
    "yoy_3m": ("전년 대비 3개월(마지막 달 제외)", "기준월 전달까지 3개월 ÷ 전년 같은 3개월 − 1 (비율)"),
    "status": ("전년 대비 상태", "정상 · 기저 부족(전년 3개월 합 3,000 미만) · 계산 불가(결측)"),
    "peak_month_12m": ("정점 월(12개월)", "12개월 중 검색량이 가장 많은 달"),
    "missing_reason": ("결측 사유", "빈칸인 이유 — 0이 아니라 데이터 없음"),
    "label": ("라벨", "[실제 데이터] · [추정] · [가정] · [데이터 공백]"),
    "table_schema": ("표 규격", "정기 모드 스냅샷과 같은 열 규격 이름"),
    "lag_months": ("지연(개월)", "조회일과 기준월 사이 개월 수"),
    "rep_keyword": ("대표 키워드", "같은 시계열 중복의 대표"),
    "dup_of": ("중복 대상", "같은 검색의 중복이면 대표 키워드 — 합계에서 한 번만"),
    "vol_12m_missing_months": ("12개월 중 결측 달 수", "12개월 창에서 값이 없는 달 수"),
    "valid_months_12m": ("12개월 중 값 있는 달 수", ""),
    "avg_12m_gg": ("월평균(12개월·구글)", ""),
    "avg_12m_nv": ("월평균(12개월·네이버)", ""),
    "sum_6m": ("최근 6개월 합", "기준월까지 6개월"),
    "sum_6m_gg": ("최근 6개월 합(구글)", ""),
    "sum_6m_nv": ("최근 6개월 합(네이버)", ""),
    "avg_6m": ("최근 6개월 월평균", ""),
    "sum_3m_gg": ("최근 3개월 합(구글)", ""),
    "sum_3m_nv": ("최근 3개월 합(네이버)", ""),
    "sum_3m_prev_year": ("전년 같은 3개월 합(기준월 포함 창)", "최근 3개월 합과 같은 달의 1년 전"),
    "yoy_3m_incl_last": ("전년 대비 3개월(마지막 달 포함·참고)", "비율"),
    "status_incl_last": ("전년 대비 상태(마지막 달 포함)", ""),
    "sum_3m_ex_last": ("3개월 합(마지막 달 제외)", "기준월 전달까지 3개월"),
    "avg_3m_ex_last": ("3개월 월평균(마지막 달 제외)", ""),
    "sum_3m_ex_last_prev_year": ("전년 같은 3개월 합(마지막 달 제외)", "전년 대비 3개월의 분모"),
    "yoy_3m_gg": ("전년 대비 3개월(구글)", "비율"),
    "status_gg": ("전년 대비 상태(구글)", ""),
    "yoy_3m_nv": ("전년 대비 3개월(네이버)", "비율"),
    "status_nv": ("전년 대비 상태(네이버)", ""),
    "yoy_6m": ("전년 대비 6개월", "최근 6개월 합 ÷ 전년 같은 6개월 − 1 (비율)"),
    "yoy_12m": ("전년 대비 12개월", "12개월 합 ÷ 전년 같은 12개월 − 1 (비율)"),
    "peak_month_48m": ("정점 월(48개월)", "48개월 최댓값 달(동률은 모두)"),
    "season_peak_month": ("계절 정점 월", "4개 연도 창에서 가장 자주 정점인 달"),
    "season_peak_by_year": ("연도별 정점 월", "기준월로 끝나는 12개월 창 4개의 정점 달"),
    "season_repeat": ("정점 반복 횟수", "같은 달이 정점인 연도 수 / 값 있는 연도 수"),
    "season_pattern": ("계절 판단", "매년 반복 · 대체로 반복 · 반복 없음 · 판단 불가 [가정]"),
    "valid_months_48m": ("48개월 중 값 있는 달 수", ""),
    "last_month_flag": ("마지막 달 미완결 의심", "기준월 값이 덜 집계됐을 수 있음"),
    "missing_months_total": ("결측 달 수(48개월)", ""),
    "api_volume_total": ("응답 12개월 총량(참고)", "응답의 ads_metrics.volume_total"),
    "group_low": ("그룹 합 하한", "같은 대상 그룹이면 최댓값 [추정]"),
    "group_high": ("그룹 합 상한", "같은 대상 그룹이면 합 [추정]"),
    "possible_match": ("미반환 후보", "추가 반환 행이 어느 미반환 요청의 다른 표기일 수 있는지 — 사람이 확인"),
    "similar_to": ("비슷한 요청", "추가 반환 행과 비슷한 반환 요청"),
    "period_note": ("관측 기간", "지표마다 계산한 달"),
    "retry_query": ("조회 표기", "재조회에서 찾은 표기 · 미반환이면 시도한 표기"),
    "input_row": ("입력 행", "요청 목록의 몇 번째 줄"),
    "nv_share_12m": ("네이버 비중(12개월)", "12개월 네이버 합 ÷ (구글 + 네이버) — 엔진 값이 없거나 결측이면 빈칸 (비율)"),
    "vol_12m_prev1": ("전년 12개월 합", "12개월 합 창의 1년 전 12개월"),
    "vol_12m_prev2": ("2년 전 12개월 합", ""), "vol_12m_prev3": ("3년 전 12개월 합", ""),
    "rank_vol_12m": ("순위(12개월 합)", "요청한 키워드 중 12개월 합이 큰 순(같은 검색 중복·추가 반환 제외)"),
    "rank_yoy_12m": ("순위(전년 대비 12개월)", "전년 대비 12개월이 큰 순"),
    "ads_competition": ("구글 광고 경쟁도", "keyword_info ads_metrics.competition"),
    "ads_competition_index": ("경쟁 지수(0~100)", ""), "ads_cpc_usd": ("CPC(USD)", "구글 광고 기준"),
    "custom_from": ("지정 기간 시작", ""), "custom_to": ("지정 기간 끝", ""), "custom_months": ("지정 기간 개월 수", ""),
    "custom_sum": ("지정 기간 합", ""), "custom_avg": ("지정 기간 월평균", ""),
    "custom_sum_gg": ("지정 기간 합(구글)", ""), "custom_sum_nv": ("지정 기간 합(네이버)", ""),
    "custom_sum_prev_year": ("전년 같은 기간 합", ""), "custom_yoy": ("전년 대비(지정 기간)", "비율"),
    "custom_status": ("지정 기간 상태", ""),
    "demo_female_pct": ("여성 비중(%)", ""), "demo_male_pct": ("남성 비중(%)", ""),
    "demo_age0_12_pct": ("0~12세(%)", ""), "demo_age13_19_pct": ("13~19세(%)", ""), "demo_age20_24_pct": ("20~24세(%)", ""),
    "demo_age25_29_pct": ("25~29세(%)", ""), "demo_age30s_pct": ("30대(%)", ""), "demo_age40s_pct": ("40대(%)", ""),
    "demo_age50plus_pct": ("50세 이상(%)", ""),
    # 월별_엔진(monthly.csv)
    "engine": ("엔진", "합계 · 구글 · 네이버"), "value": ("검색량", "빈칸 = 데이터 없음(0이 아님)"), "month": ("달", ""),
    # 매칭(matching.csv)
    "requested": ("요청 키워드", ""), "response_keyword": ("응답 키워드", ""),
    # 그룹(groups.csv)
    "group_type": ("그룹 종류", "same = 같은 대상의 다른 이름 · distinct = 서로 다른 검색"), "members": ("구성 키워드", ""),
    "n_rows": ("행 수", ""), "vol_12m_low": ("12개월 합 하한", ""), "vol_12m_high": ("12개월 합 상한", ""),
    "basis": ("계산 방식", ""), "excluded_missing": ("결측으로 뺀 키워드", ""), "unreturned": ("미반환 키워드", ""),
    # 동기간(same_period.csv)
    "months": ("달 구간", ""), "yoy_last_year": ("전년 대비(동기간)", "비율"),
}
VALUE_KO = {"status": {"ok": "정상", "gate": "기저 부족", "na": "계산 불가"},
            "engine": {"total": "합계", "gg": "구글", "nv": "네이버"}}
VALUE_KO["status_incl_last"] = VALUE_KO["status_gg"] = VALUE_KO["status_nv"] = VALUE_KO["status"]
VALUE_KO["custom_status"] = VALUE_KO["status"]   # 1.1.3 — 지정 기간 상태도 한국어(«미반영(…)»은 그대로)


def cstat(r):
    """지정 기간 증감 칸 — 값이 있으면 %, 없으면 사유(기저 부족 · 계산 불가 · 미반영)."""
    v = r.get("custom_yoy", "")
    if v not in ("", None):
        return f"{v:+.1%}"
    st = r.get("custom_status") or ""
    return VALUE_KO["status"].get(st, st) if st != "ok" else ""


def ko(col):
    if col in COL_KO:
        return COL_KO[col][0]
    if col.startswith("sum_") and col[4:].isdigit():
        return f"{col[4:]}년 합"
    if col.startswith("status_") and col[7:].isdigit():
        return f"{col[7:]}년 상태"
    return col


def ko_grid(cols, rows):
    """엑셀용 — 머리줄은 한국어 이름, 상태·엔진 값은 한국어로. 숫자·빈칸은 그대로(빈칸은 0으로 채우지 않는다)."""
    out = [[ko(c) for c in cols]]
    for r in rows:
        out.append([(VALUE_KO.get(c) or (VALUE_KO["status"] if c.startswith("status") else {})).get(r.get(c, ""), r.get(c, ""))
                    for c in cols])
    return out


def fmt_n(v):
    return f"{v:,}" if isinstance(v, (int, float)) and v != "" else str(v)


def auto_lines(table, ref, requested, unreturned, retry_found, top, windows_short):
    """«질문에 대한 답»·«시사점» 기본 문장 — 표의 숫자만 쓰고 원인은 말하지 않는다. --notes 가 있으면 그것을 쓴다."""
    w12, c3 = windows_short["w12"], windows_short["c3"]
    ans = []
    line = f"요청 {len(requested)}개 중 {len(requested) - len(unreturned)}개의 검색량을 찾았다"
    if retry_found:
        line += f"(다른 표기로 다시 조회해 찾은 {len(retry_found)}개 포함)"
    if unreturned:
        line += f". 미반환 {len(unreturned)}개({', '.join(unreturned[:5])}{' 등' if len(unreturned) > 5 else ''})는 0건이 아니라 응답에 없는 것이다"
    ans.append(line + ".")
    if top:
        t = top[0]
        line = f"최근 12개월({w12}) 검색량이 가장 많은 키워드는 «{t['keyword']}» {fmt_n(t['vol_12m'])}건(월평균 {fmt_n(t['avg_12m'])})"
        if len(top) > 1:
            line += f", 다음은 «{top[1]['keyword']}» {fmt_n(top[1]['vol_12m'])}건"
        ans.append(line + ".")
    live = [r for r in table if r.get("match_status") not in ("미반환", "추가 반환") and not r.get("dup_of")]
    up = sorted([r for r in live if r.get("yoy_3m") not in ("", None) and r["yoy_3m"] > 0], key=lambda r: -r["yoy_3m"])
    down = sorted([r for r in live if r.get("yoy_3m") not in ("", None) and r["yoy_3m"] < 0], key=lambda r: r["yoy_3m"])
    gate = [r for r in live if r.get("status") == "gate"]
    if up or down:
        parts = []
        if up:
            parts.append("늘어난 키워드 " + ", ".join(f"«{r['keyword']}» {r['yoy_3m']:+.1%}" for r in up[:3]))
        if down:
            parts.append("줄어든 키워드 " + ", ".join(f"«{r['keyword']}» {r['yoy_3m']:+.1%}" for r in down[:3]))
        ans.append(f"최근 3개월({c3}, 마지막 달 제외)을 전년 같은 달과 비교하면 " + " · ".join(parts)
                   + (f". 검색량이 작아 비교하지 않은 키워드 {len(gate)}개" if gate else "") + ".")
    elif gate:
        ans.append(f"최근 3개월 전년 대비는 {len(gate)}개 모두 검색량이 작아(전년 3개월 합 3,000 미만) 비율로 비교하지 않았다.")
    y12 = sorted([r for r in live if r.get("yoy_12m") not in ("", None)], key=lambda r: -r["yoy_12m"])
    if y12:
        line = f"12개월 합을 전년 12개월과 비교하면 «{y12[0]['keyword']}» {y12[0]['yoy_12m']:+.1%}"
        if len(y12) > 1:
            line += f", «{y12[-1]['keyword']}» {y12[-1]['yoy_12m']:+.1%}"
        ans.append(line + ".")
    # 피크·계절은 «2. 해석»에서 쓴다(1.1.2)
    imp = []
    rep = [r for r in live if r.get("season_pattern") == "매년 반복" and r.get("season_peak_month")]
    if rep:
        imp.append("매년 같은 달에 정점인 키워드: " + ", ".join(f"«{r['keyword']}» {int(r['season_peak_month'])}월" for r in rep[:5])
                   + " — 콘텐츠·광고 시작 월을 이 달 앞에 두는 근거로 쓸 수 있다.")
    if up:
        imp.append("전년보다 늘어난 키워드(" + ", ".join(f"«{r['keyword']}»" for r in up[:3]) + ") — 같은 기간 수요가 커졌다. 우선순위 후보.")
    if down:
        imp.append("전년보다 줄어든 키워드(" + ", ".join(f"«{r['keyword']}»" for r in down[:3]) + ") — 같은 기간 수요가 작아졌다. 집행량을 다시 볼 대상.")
    if gate:
        imp.append(f"검색량이 작은 {len(gate)}개는 증감률이 크게 흔들리므로 비율 대신 건수로 비교한다.")
    if unreturned:
        imp.append(f"미반환 {len(unreturned)}개는 장표에 0이 아니라 «데이터 없음»으로 적는다.")
    return ans[:5], imp[:4] + ["원인(뉴스·경쟁사·캠페인 등)은 이 데이터로 판단하지 않는다."]


def summary_sheet(table, series, ref, months, summary, requested, unreturned, gl, notes, custom):
    """엑셀 첫 시트 «요약» — 질문에 대한 답 · 핵심 숫자 · 기간별 비교 · 시사점 · 데이터 기준 · 결측 안내 · 월별 추이 차트."""
    w12 = short_win(shift(ref, 11), ref); p12 = short_win(shift(ref, 23), shift(ref, 12))
    c3 = short_win(shift(ref, 3), shift(ref, 1)); p3 = short_win(shift(ref, 15), shift(ref, 13))
    # 요약은 질문에 답하는 시트 — 요청한 키워드만(추가 반환·같은 검색 중복은 «전체 지표»·«매칭» 시트에 있다)
    live = [r for r in table if r.get("match_status") not in ("미반환", "추가 반환") and not r.get("dup_of")]
    top = sorted([r for r in live if r.get("vol_12m") not in ("", None)], key=lambda r: -r["vol_12m"])[:10]
    found = (summary.get("retry") or {}).get("found") or []
    ans, imp = auto_lines(table, ref, requested, unreturned, found, top, {"w12": w12, "c3": c3})
    by_notes = bool(notes)
    if notes:
        ans = [str(x) for x in (notes.get("answer") or ans)][:5]
        imp = [str(x) for x in (notes.get("implications") or imp)][:5]
        if not any("원인" in x for x in imp):
            imp.append("원인(뉴스·경쟁사·캠페인 등)은 이 데이터로 판단하지 않는다.")
    eng = summary.get("engines", "").startswith("구글·네이버")
    interp = interp_lines(live, series, ref, eng)
    rows = [["검색량 요약"],
            [f"{summary['header']} · 출처 ListeningMind keyword_info [실제 데이터] · 시장 {gl}"],
            [""],
            ["1. 질문에 대한 답" + ("" if by_notes else " (표의 숫자로 쓴 자동 문장)")]]
    rows += [["· " + x] for x in ans]
    rows += [[""], ["2. 해석 — 추이 · 피크 · 구글/네이버 (숫자는 스크립트 계산 · 원인은 말하지 않는다)"]]
    rows += [["· " + x] for x in interp]
    rows += [[""], ["3. 핵심 숫자 (12개월 합이 큰 순 · 최대 10개)"]]
    rows.append(["순위", "키워드", f"12개월 합 ({w12})", "월평균"] + (["구글 12개월", "네이버 12개월", "네이버 비중"] if eng else [])
                + ["정점 월 (12개월)", "계절 반복 (4년)", "비고"])
    for r in top:
        rows.append([r.get("rank_vol_12m", ""), r["keyword"], r["vol_12m"], r["avg_12m"]]
                    + ([r.get("vol_12m_gg", ""), r.get("vol_12m_nv", ""), pctv(r.get("nv_share_12m", ""))] if eng else [])
                    + [r.get("peak_month_12m", ""), season_text(r), r.get("label", "")])
    gap = [r for r in live if r.get("vol_12m") in ("", None)]
    for r in gap[:10]:
        rows.append(["", r["keyword"], "", "", *([""] * (3 if eng else 0)), "", season_text(r), "계산 불가 — " + (r.get("missing_reason") or "결측")])
    rows += [[""], ["4. 기간별 비교 — 전년 대비 증감률"]]
    head = ["키워드", f"최근 12개월 ({w12})", f"전년 12개월 ({p12})", "12개월 증감",
            f"최근 3개월 ({c3})", f"전년 같은 3개월 ({p3})", "3개월 증감 (마지막 달 제외)"]
    if custom:
        cf, ct = custom["months"][0], custom["months"][-1]
        head += [f"지정 기간 ({short_win(cf, ct)})", "전년 같은 기간", "지정 기간 증감"]
    rows.append(head)
    for r in top:
        s = series[r["keyword"]]
        pv, pm = acc(s, [shift(m, 12) for m in window(ref, 12)])
        row = [r["keyword"], r["vol_12m"], pv if not pm else "", pct(r.get("yoy_12m", ""), r.get("_status_12m")),
               r.get("sum_3m_ex_last", ""), r.get("sum_3m_ex_last_prev_year", ""), pct(r.get("yoy_3m", ""), r.get("status"))]
        if custom:
            row += [r.get("custom_sum", ""), r.get("custom_sum_prev_year", ""), cstat(r)]
        rows.append(row)
    ycols, yrows, ywins = year_rows(top, series, ref)
    if yrows:
        rows += [[""], ["5. 연도별 12개월 합 (4개년 · 결측 달이 든 해는 빈칸)"]]
        rows.append(["키워드"] + ycols[2:])
        for yr in yrows:
            rows.append([yr["키워드"]] + [yr.get(c, "") for c in ycols[2:]])
    rows += [[""], ["6. 시사점" + ("" if by_notes else " (숫자 기준 자동 문장 · 원인은 말하지 않는다)")]]
    rows += [["· " + x] for x in imp]
    rows += [[""], ["7. 데이터 기준"],
             [f"· 기준월 {ref} — 모든 키워드가 값을 가진 마지막 달. 조회일 {summary['queried_at']}, 지연 {summary['lag_months']}개월. 검색량은 월 단위다."],
             [f"· 출처 ListeningMind keyword_info · 시장 {gl} · " + ("구글·네이버 분리" if eng else "엔진 분리 없음(구글 값)")],
             [f"· 12개월 합·12개월 증감은 표에 적은 {w12}(기준월 포함)를 전년 {p12}와 비교했다."],
             [f"· 3개월 증감은 마지막 달 {ref}을 뺀 {c3}를 전년 {p3}와 비교했다 — 마지막 달은 덜 집계됐을 수 있어서다."],
             ["· 전년 3개월 합이 3,000 미만이면 «기저 부족»으로 증감을 내지 않는다(12개월은 12,000)."]]
    rows += [[""], ["8. 결측 안내 — 빈칸은 0이 아니라 «데이터 없음»이다"]]
    miss = []
    if unreturned:
        miss.append(f"· 미반환 {len(unreturned)}개: {', '.join(unreturned[:10])}{' 등' if len(unreturned) > 10 else ''} — 요청했지만 응답에 없음. 0건으로 적지 않았다.")
    mm = [r for r in live if r.get("missing_reason")]
    if mm:
        miss.append(f"· 결측 달이 있는 키워드 {len(mm)}개: " + "; ".join(f"{r['keyword']} {r['missing_reason'].split(' — ')[0]}" for r in mm[:5])
                    + " — 그 달이 든 합·평균·증감은 빈칸(부분합을 내지 않음).")
    if summary.get("unreflected_months"):
        u = summary["unreflected_months"]
        miss.append(f"· 요청 기간 중 {u[0]}~{u[-1]}은 아직 집계 전(기준월 {ref} 이후) — «미반영».")
    if not eng:
        miss.append("· 이 시장은 구글·네이버 분리 값이 없다 — 엔진 열은 빈칸(0이 아님).")
    if not miss:
        miss.append("· 미반환·결측 달 없음.")
    rows += [[x] for x in miss]
    # 9. 월별 추이 — 차트 자료(48개월 · 상위 5개). 값이 없는 달은 빈칸으로 두어 차트에서 끊긴 점이 된다
    cm = window(ref, 48)

    def rank(r):   # 차트에 올릴 키워드 고르기용 — 결측 달이 있는 키워드도 끊긴 선으로 보이게 있는 달만 더해 순위만 매긴다(표에는 쓰지 않음)
        sr = series[r["keyword"]]
        return sum(sr[m]["total"] for m in cm if m in sr and "total" in sr[m])
    ck = sorted(live, key=lambda r: -rank(r))[:5]
    opts = {"widths": [22, 22, 20, 18, 18, 18, 22, 22, 20, 30], "freeze": False}
    wide_ = max(len(r) for r in rows)
    if ck and cm:
        rows += [[""], ["9. 월별 추이 (합계 · 48개월 · 상위 5개 · 빈칸 = 데이터 없음)"]]
        hr = len(rows) + 1
        rows.append(["달"] + [r["keyword"] for r in ck])
        for m in cm:
            vals = []
            for r in ck:
                x = series[r["keyword"]].get(m)
                vals.append(x["total"] if x and "total" in x else "")
            rows.append([m] + vals)
        opts["charts"] = [{"title": f"월별 검색량 추이 ({short_win(cm[0], cm[-1])})", "cats": (0, hr + 1, hr + len(cm)),
                           "series": [((i, hr), i) for i in range(1, len(ck) + 1)],
                           "cache": {"cats": cm, "series": [(r["keyword"], [rows[hr + k][i + 1] for k in range(len(cm))])
                                                            for i, r in enumerate(ck)]},
                           "anchor": (wide_ + 1, 2, wide_ + 12, 26)}]
    opts["bold_rows"] = [i for i, r in enumerate(rows, 1)
                         if r and (r[0] == "검색량 요약" or r[0] in ("키워드", "달") or re.match(r"^\d\. ", str(r[0])))]
    return rows, opts


def previous_ref(path):
    """지난번 결과 파일의 기준월 — table.csv·snapshot_*.csv(ref_month 열) 또는 summary.json(ref_month)."""
    p = pathlib.Path(path)
    if not p.is_file():
        sys.exit(f"--previous 파일이 없다: {p}")
    if p.suffix == ".json":
        return (json.loads(p.read_text(encoding="utf-8")) or {}).get("ref_month") or ""
    with open(p, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("ref_month"):
                return r["ref_month"]
    return ""


def short_win(lo, hi):
    """2026-08, 2026-10 → 2026-08~10 (같은 해면 뒤 연도를 줄인다)."""
    return f"{lo}~{hi[5:]}" if lo[:4] == hi[:4] else f"{lo}~{hi}"


def pct(v, st):
    if v == "" or v is None:
        return {"gate": "기저 부족", "na": "계산 불가"}.get(st, "")
    return f"{v:+.1%}"


def season_text(r):
    """계절 반복 표시 — 4개 연도 창의 정점 달이 같은지(매년 반복 · 대체로 반복 · 반복 없음 · 판단 불가)."""
    p, sm, rp = r.get("season_pattern", ""), r.get("season_peak_month", ""), r.get("season_repeat", "")
    if not p:
        return ""
    if p in ("매년 반복", "대체로 반복") and sm:
        return f"{p} · {int(sm)}월 ({rp})"
    return p + (f" ({rp})" if rp else "")


def deck_rows(table, ref, groups_on, engines_on, custom):
    """장표용 표 — 고객 질문 근거 컬럼 세트(1.1.2 · compare/엑셀_컬럼_근거.md): 순위 · 12개월 합 · 월평균 · 구글/네이버 · 네이버 비중 ·
    전년 12개월 · 전년 대비(12·3개월) · 정점 월 · 계절 반복. 열 이름에 실제 기간을 적는다. 결측은 빈칸."""
    w12 = short_win(shift(ref, 11), ref); p12 = short_win(shift(ref, 23), shift(ref, 12))
    c3, p3 = short_win(shift(ref, 3), shift(ref, 1)), short_win(shift(ref, 15), shift(ref, 13))
    spec = [("행", lambda r: r.get("input_row", "")), ("키워드", None), ("반환 여부", None), ("조회 표기", None)]
    if groups_on:
        spec.append(("그룹", lambda r: r.get("group", "")))
    spec += [("순위 (12개월 합)", lambda r: r.get("rank_vol_12m", "")),
             (f"12개월 합 ({w12})", lambda r: r.get("vol_12m", "")), ("월평균 (12개월)", lambda r: r.get("avg_12m", ""))]
    if engines_on:
        spec += [(f"구글 12개월 ({w12})", lambda r: r.get("vol_12m_gg", "")), (f"네이버 12개월 ({w12})", lambda r: r.get("vol_12m_nv", "")),
                 ("네이버 비중 (12개월)", lambda r: pctv(r.get("nv_share_12m", "")))]
    spec += [(f"전년 12개월 합 ({p12})", lambda r: r.get("vol_12m_prev1", "")),
             (f"전년 대비 12개월 ({w12} vs {p12})", lambda r: pct(r.get("yoy_12m", ""), r.get("_status_12m"))),
             (f"3개월 합 ({c3})", lambda r: r.get("sum_3m_ex_last", "")), (f"전년 같은 3개월 ({p3})", lambda r: r.get("sum_3m_ex_last_prev_year", "")),
             (f"전년 대비 3개월 ({c3} vs {p3} · 마지막 달 {ref} 제외)", lambda r: pct(r.get("yoy_3m", ""), r.get("status"))),
             ("정점 월 (12개월)", lambda r: r.get("peak_month_12m", "")), ("계절 반복 (4년 정점 월)", season_text)]
    if custom:
        cf, ct = custom["months"][0], custom["months"][-1]
        spec += [(f"지정 기간 합 ({short_win(cf, ct)})", lambda r: r.get("custom_sum", "")),
                 (f"전년 같은 기간 ({short_win(shift(cf, 12), shift(ct, 12))})", lambda r: r.get("custom_sum_prev_year", "")),
                 (f"전년 대비 지정 기간 ({short_win(cf, ct)})", cstat)]
    spec.append(("비고", None))
    cols = [c for c, _ in spec]
    out = []
    for r in table:
        st = r["match_status"]
        kw = r["requested_as"].split("|")[0] if r.get("requested_as") and st != "추가 반환" else r["keyword"]
        seen = r.get("retry_query") if st != "미반환" else ""
        if not seen and st not in ("미반환", "추가 반환") and r["keyword"] != kw:
            seen = r["keyword"]
        row = {"키워드": kw, "반환 여부": RETURNED.get(st, st),
               "조회 표기": seen or ("" if st != "미반환" else "시도: " + r["retry_query"].replace("|", ", ") if r.get("retry_query") else "")}
        for c, f in spec:
            if f is not None:
                row[c] = "" if st == "미반환" and c != "행" else f(r)
        note = r.get("label", "")
        if r.get("missing_reason") and st != "미반환":
            note += " · " + r["missing_reason"]
        row["비고"] = note
        out.append(row)
    return cols, out


def pctv(v):
    """비중(0~1) → 글자 % (빈칸은 빈칸)."""
    return "" if v in ("", None) else f"{v:.1%}"


def year_rows(table, series, ref):
    """«연도별» 시트 — 기준월로 끝나는 12개월 창 4개(4개년)의 합과 해마다 전년 대비. 창에 결측 달이 있으면 그 해는 빈칸."""
    wins = [(shift(ref, 12 * k + 11), shift(ref, 12 * k)) for k in (3, 2, 1, 0)]
    cols = ["키워드", "그룹"] + [f"12개월 합 ({short_win(lo, hi)})" for lo, hi in wins] + \
           [f"전년 대비 ({short_win(*wins[i])} vs 그 전 12개월)" for i in (1, 2, 3)] + ["4년 흐름", "비고"]
    rows = []
    for r in table:
        if r.get("match_status") == "미반환" or r.get("dup_of"):
            continue
        s = series[r["keyword"]]
        sums = []
        for lo, hi in wins:
            v, m = acc(s, window(hi, 12))
            sums.append(v if not m else None)
        yoys = [(round(sums[i] / sums[i - 1] - 1, 4) if sums[i] is not None and sums[i - 1] else None) for i in (1, 2, 3)]
        small = [sums[i - 1] is not None and sums[i - 1] < YEAR_GATE for i in (1, 2, 3)]   # 1.1.3 — 기저 부족 해는 % 대신 사유
        known = [y for y in yoys if y is not None]
        if len(known) < 3:
            trend = "판단 불가(결측 연도)" if any(x is None for x in sums) else ""
        elif all(y > 0 for y in known):
            trend = "3년 연속 증가"
        elif all(y < 0 for y in known):
            trend = "3년 연속 감소"
        else:
            trend = "등락"
        row = {"키워드": r["keyword"], "그룹": r.get("group", ""), "4년 흐름": trend,
               "비고": "결측 달이 든 해는 빈칸(0이 아님)" if any(x is None for x in sums) else ""}
        for (c, v) in zip(cols[2:6], sums):
            row[c] = "" if v is None else v
        for (c, v, sm) in zip(cols[6:9], yoys, small):
            row[c] = "기저 부족" if sm and v is not None else ("" if v is None else f"{v:+.1%}")
        rows.append(row)
    return cols, rows, wins


def ads_rows(table, raw_ads):
    """«광고 지표» 시트(--ads) — keyword_info ads_metrics 의 구글 광고 경쟁도·CPC·상단 입찰가. 없는 값은 빈칸."""
    cols = ["키워드", "구글 광고 경쟁도", "경쟁 지수 (0~100)", "CPC (USD)", "상단 입찰 하한 (USD)", "상단 입찰 상한 (USD)", "출처"]
    rows = []
    for r in table:
        if r.get("match_status") == "미반환":
            continue
        a = raw_ads.get(r["keyword"]) or {}
        lo, hi = a.get("low_bid_micros"), a.get("high_bid_micros")
        rows.append({"키워드": r["keyword"], "구글 광고 경쟁도": a.get("competition", ""), "경쟁 지수 (0~100)": a.get("competition_index", ""),
                     "CPC (USD)": a.get("cpc", ""), "상단 입찰 하한 (USD)": round(lo / 1e6, 2) if lo else "",
                     "상단 입찰 상한 (USD)": round(hi / 1e6, 2) if hi else "",
                     "출처": "ListeningMind keyword_info ads_metrics (Google Ads 기준) [실제 데이터]"})
    return cols, rows


def interp_lines(live, series, ref, eng):
    """«해석» 3~5줄 — 추이(4개년) · 피크(계절 반복) · 구글/네이버 차이. 숫자는 모두 여기서 계산한다(LLM 이 쓰지 않는다).
    원인은 말하지 않는다. 결측 달이 든 창은 쓰지 않는다."""
    out = []
    top = sorted([r for r in live if r.get("vol_12m") not in ("", None)], key=lambda r: -r["vol_12m"])
    # 추이 — 4개년 12개월 합
    for r in top[:2]:
        s = series[r["keyword"]]
        sums = []
        for k in (3, 2, 1, 0):
            v, m = acc(s, window(shift(ref, 12 * k), 12))
            sums.append(None if m else v)
        if all(x is not None for x in sums) and all(sums[:3]):
            ys = [sums[i] / sums[i - 1] - 1 for i in (1, 2, 3)]
            trend = "3년 연속 증가" if all(y > 0 for y in ys) else "3년 연속 감소" if all(y < 0 for y in ys) else "등락"
            # 1.1.3 — 전년 12개월 합이 기저(12,000) 미만이면 증감률을 말하지 않는다(작은 기저의 큰 %를 과장하지 않음)
            last = f"최근 1년 {ys[-1]:+.1%}" if sums[2] >= YEAR_GATE else "검색량이 작아 증감률은 쓰지 않음"
            out.append(f"추이: «{r['keyword']}» 12개월 합은 4년 동안 " + " → ".join(fmt_n(x) for x in sums)
                       + f"건({trend}, {last}).")
    y12 = [r for r in live if r.get("yoy_12m") not in ("", None)]
    if len(y12) >= 2:
        up = sum(1 for r in y12 if r["yoy_12m"] > 0)
        out.append(f"추이: 12개월 합을 전년과 비교할 수 있는 {len(y12)}개 중 {up}개가 늘고 {len(y12) - up}개가 줄었다.")
    # 피크 — 계절 반복
    rep = [r for r in top if r.get("season_pattern") in ("매년 반복", "대체로 반복") and r.get("season_peak_month")]
    norep = [r for r in top if r.get("season_pattern") == "반복 없음"]
    if rep:
        out.append("피크: " + ", ".join(f"«{r['keyword']}» {int(r['season_peak_month'])}월({r['season_pattern']} {r['season_repeat']})" for r in rep[:4])
                   + " — 4개 연도 중 같은 달에 정점이 온 횟수다."
                   + (f" 같은 달 정점이 그보다 적은(«반복 없음») 키워드 {len(norep)}개." if norep else ""))
    elif top and top[0].get("peak_month_12m"):
        out.append(f"피크: 최근 12개월 정점은 «{top[0]['keyword']}» {top[0]['peak_month_12m']} — 4년 동안 같은 달이 반복되지는 않았다.")
    # 구글/네이버 차이
    if eng:
        sh = [r for r in top if r.get("nv_share_12m") not in ("", None)]
        if sh:
            hi_, lo_ = max(sh, key=lambda r: r["nv_share_12m"]), min(sh, key=lambda r: r["nv_share_12m"])
            line = f"구글/네이버: 12개월 합 중 네이버 비중은 «{hi_['keyword']}» {hi_['nv_share_12m']:.0%}"
            if lo_ is not hi_:
                line += f"부터 «{lo_['keyword']}» {lo_['nv_share_12m']:.0%}까지"
            out.append(line + ".")
        diff = [r for r in top if isinstance(r.get("yoy_3m_gg"), float) and isinstance(r.get("yoy_3m_nv"), float)
                and abs(r["yoy_3m_gg"] - r["yoy_3m_nv"]) >= 0.10]
        if diff:
            r = max(diff, key=lambda r: abs(r["yoy_3m_gg"] - r["yoy_3m_nv"]))
            out.append(f"구글/네이버: «{r['keyword']}» 최근 3개월 전년 대비가 네이버 {r['yoy_3m_nv']:+.1%} · 구글 {r['yoy_3m_gg']:+.1%}로 "
                       + ("방향이 엇갈린다." if (r['yoy_3m_nv'] > 0) != (r['yoy_3m_gg'] > 0) else f"{abs(r['yoy_3m_gg'] - r['yoy_3m_nv']) * 100:.0f}%p 차이 난다."))
    else:
        out.append("구글/네이버: 이 시장은 엔진 분리 값이 없다(구글 값).")
    return out[:5]


def write_csv(path, cols, rows):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("merged")
    ap.add_argument("--request", help="request.json (요청 목록·그룹·기간)")
    ap.add_argument("--queried-at", default=date.today().isoformat())
    ap.add_argument("--from", dest="pfrom"); ap.add_argument("--to", dest="pto"); ap.add_argument("--months", type=int)
    ap.add_argument("--same-period-years", type=int)
    ap.add_argument("--same-months", help="동기간 달 구간 MM-MM (예: 01-08 = 해마다 1~8월). 없으면 1월~기준월 달")
    ap.add_argument("--gate", type=int, default=GATE)
    ap.add_argument("--outdir", default="out")
    ap.add_argument("--xlsx", action="store_true")
    ap.add_argument("--ads", action="store_true", help="CPC·경쟁도를 물었을 때 — 엑셀에 «광고 지표» 시트를 넣는다")
    ap.add_argument("--notes", help="«요약» 시트의 질문에 대한 답·시사점 JSON {answer: [...], implications: [...]}")
    ap.add_argument("--previous", help="지난번 결과(table.csv · summary.json · snapshot_*.csv) — 기준월이 같으면 «새 데이터 없음»")
    a = ap.parse_args()

    obj = load(a.merged)
    req = json.load(open(a.request, encoding="utf-8")) if a.request else {}
    requested = req.get("keywords") or (obj.get("request_detail") or {}).get("keywords") or []
    groups = req.get("groups") or {}
    kinds = req.get("group_kinds") or {}
    period = dict(req.get("period") or {})
    for k, v in (("from", a.pfrom), ("to", a.pto), ("months", a.months), ("same_period_years", a.same_period_years),
                 ("same_months", a.same_months)):
        if v:
            period[k] = v
    gl = (obj.get("request_detail") or {}).get("gl") or req.get("gl") or ""
    out = pathlib.Path(a.outdir); out.mkdir(parents=True, exist_ok=True)

    raw = obj["data"]
    raw_series = {d.get("keyword"): d.get("monthly_volume") or [] for d in raw if isinstance(d, dict)}
    rows, merged_n, conflicts = collapse_identical(raw)
    rows = [d for d in rows if d.get("monthly_volume")]
    if not rows:
        sys.exit("monthly_volume이 있는 행이 없다 — data_type ads_info 또는 all로 조회했는지 확인할 것")
    # 기준월 = 모든 행이 가진 달(계약 v1.6) — 공유 사본으로 확인
    tmp = out / "_rows_for_refmonth.json"
    tmp.write_text(json.dumps({"data": rows}, ensure_ascii=False), encoding="utf-8")
    rm = refmonth(tmp, a.queried_at)
    tmp.unlink()
    ref, lag = rm["data_ref_month"], rm["lag_months"]
    # 기간 창 — 월별 표와 custom_* 합·평균·전년 대비에 같이 쓴다. 기준월 이후 달은 자르지 않고 «미반영»으로 남긴다
    custom = None
    if period.get("from") or period.get("to"):
        lo = period.get("from") or shift(ref, 11); hi = period.get("to") or ref
        months = months_between(lo, hi)
        if not months:
            sys.exit(f"기간이 비었다: {lo} > {hi}")
        custom = {"months": months}
    else:
        months = window(ref, int(period.get("months") or 12))
    unreflected = [m for m in months if m > ref]

    # ── 요청↔응답 매칭 (공백 제거 canonical)
    by_canon = {}
    for k in requested:
        by_canon.setdefault(canon(k), []).append(k)
    resp_kw = [d["keyword"] for d in rows]
    match = {}
    for kw in resp_kw:
        reqs = by_canon.get(canon(kw), [])
        if not reqs:
            match[kw] = ("추가 반환", [])
        elif kw in reqs:
            match[kw] = ("요청 일치", reqs)
        else:
            match[kw] = ("표기 매칭", reqs)
    # ── 재조회(retry_variants.py · AR-62): 1차 미반환 키워드를 다른 표기로 다시 물은 결과.
    #    공백만 다른 표기는 위 canonical 매칭으로 이미 원래 키워드에 붙는다 → 상태만 «재조회 매칭»으로 바꾸고 조회 표기를 적는다.
    #    canonical 이 다른 표기(같은 말의 흔한 표기)는 후보 순서로 처음 돌아온 한 표기만 붙이고, 나머지는 «추가 반환»으로 둔다.
    retry_vars = (req.get("retry") or {}).get("variants") or {}
    retry_query = {}
    for o, vs in retry_vars.items():
        if o not in requested:
            continue
        same = [kw for kw in resp_kw if canon(kw) == canon(o)]
        if same:
            for kw in same:
                q = next((v for v in vs if canon(v) == canon(kw)), kw)
                match[kw] = ("재조회 매칭", match[kw][1]); retry_query[kw] = q
            continue
        for v in vs:
            got = [kw for kw in resp_kw if canon(kw) == canon(v) and match[kw][0] == "추가 반환"]
            if got:
                for kw in got:
                    match[kw] = ("재조회 매칭(다른 표기)", [o]); retry_query[kw] = v
                break
    hit_req = {r for st, rs in match.values() for r in rs}
    pos = {}
    for i, k in enumerate(requested, 1):
        pos.setdefault(k, i)
    unreturned = [k for k in requested if k not in hit_req]
    returned_req = [k for k in requested if k in hit_req]
    retried_unreturned = [k for k in unreturned if k in retry_vars]

    # ── 같은 시계열 중복 (공유 사본) — 대표는 요청한 키워드를 우선
    dm = dedup_map(rows)
    bundles = {}
    for kw, v in dm.items():
        bundles.setdefault(v["rep"], []).append(kw)
    rep_of = {}
    for rep, members in bundles.items():
        if len(members) < 2:
            rep_of[members[0]] = members[0]; continue
        req_first = [m for m in resp_kw if m in members and match[m][0] != "추가 반환"]
        new_rep = req_first[0] if req_first else rep
        for m in members:
            rep_of[m] = new_rep

    windows = {   # 비교 지표마다 실제 계산 창 — 답의 열 머리에 그대로 적는다(AR-62)
        "yoy_3m": f"{shift(ref, 3)}~{shift(ref, 1)} vs {shift(ref, 15)}~{shift(ref, 13)} (마지막 달 제외)",
        "yoy_3m_incl_last": f"{shift(ref, 2)}~{ref} vs {shift(ref, 14)}~{shift(ref, 12)}",
        "yoy_6m": f"{shift(ref, 5)}~{ref} vs {shift(ref, 17)}~{shift(ref, 12)}",
        "yoy_12m": f"{shift(ref, 11)}~{ref} vs {shift(ref, 23)}~{shift(ref, 12)}",
    }
    period_note = (f"12개월 {shift(ref, 11)}~{ref} · 6개월 {shift(ref, 5)}~{ref} · 3개월 {shift(ref, 2)}~{ref}"
                   f" · 전년 대비 기본(마지막 달 제외) {windows['yoy_3m'].split(' (')[0]}"
                   f" · 12개월 전년 대비 {windows['yoy_12m']}"
                   f" · 계절 {shift(ref, 47)}~{ref}"
                   + (f" · 지정 기간 {custom['months'][0]}~{custom['months'][-1]}" if custom else ""))
    table, series = [], {}
    for d in rows:
        kw = d["keyword"]
        m, s = row_metrics(d, ref, a.gate, custom)
        series[kw] = s
        st, reqs = match[kw]
        grp = next((groups[r] for r in reqs if r in groups), "")
        r = {"keyword": kw, "group": grp, "gl": gl, "table_schema": TABLE_SCHEMA, "period_note": period_note,
             "ref_month": ref, "queried_at": a.queried_at, "lag_months": lag,
             "match_status": st, "requested_as": "|".join(reqs), "canonical": canon(kw),
             "rep_keyword": rep_of.get(kw, kw), "dup_of": "" if rep_of.get(kw, kw) == kw else rep_of[kw],
             "retry_query": retry_query.get(kw, ""), **m}
        if st == "추가 반환":
            r["possible_match"] = best_similar(kw, unreturned)
            r["similar_to"] = best_similar(kw, returned_req)
        if r["dup_of"]:
            r["label"] = "[추정] 같은 검색 중복 — 합계에서 한 번만"
        elif r["status"] == "na" or r["vol_12m"] == "":
            r["label"] = "[데이터 공백] 결측 월 — 계산 불가"
        elif r["status"] == "gate":
            r["label"] = "[실제 데이터] 증감 생략(기저 부족)"
        else:
            r["label"] = "[실제 데이터]"
        if st.startswith("재조회 매칭"):
            r["label"] += f" · 재조회 «{retry_query[kw]}»로 찾음" + (" — 다른 표기, 같은 대상인지 확인" if "다른 표기" in st else "")
        r["input_row"] = min((pos[q] for q in reqs if q in pos), default="")
        table.append(r)
    for k in unreturned:
        tried = retry_vars.get(k) or []
        table.append({"keyword": k, "group": groups.get(k, ""), "gl": gl, "table_schema": TABLE_SCHEMA,
                      "period_note": period_note, "ref_month": ref, "queried_at": a.queried_at,
                      "lag_months": lag, "match_status": "미반환", "requested_as": k, "canonical": canon(k),
                      "retry_query": "|".join(tried),
                      "missing_reason": "미반환 — 요청했지만 응답에 없음(0건이 아님)"
                                        + (f" · 재조회 {len(tried)}개 표기에도 없음" if tried else ""),
                      "label": "[데이터 공백] 미반환", "input_row": pos[k]})
    # 표는 입력 행 순서로 놓는다(1.1.0) — 사용자가 준 목록 순서 그대로 읽고 붙일 수 있게. 추가 반환은 뒤에 응답 순서로
    table.sort(key=lambda r: (r["input_row"] == "", r["input_row"] if r["input_row"] != "" else 0))
    # ── 1.1.2 고객 질문 근거 컬럼 — 네이버 비중 · 연도별 12개월 합 · 순위 · 광고 지표(응답 ads_metrics 그대로)
    raw_ads = {d["keyword"]: (d.get("ads_metrics") or {}) for d in rows}
    for r in table:
        if r["match_status"] == "미반환":
            continue
        g, n = r.get("vol_12m_gg", ""), r.get("vol_12m_nv", "")
        r["nv_share_12m"] = round(n / (g + n), 4) if isinstance(g, int) and isinstance(n, int) and g + n > 0 else ""
        s_ = series[r["keyword"]]
        for k in (1, 2, 3):
            v, m = acc(s_, window(shift(ref, 12 * k), 12))
            r[f"vol_12m_prev{k}"] = v if not m else ""
        a_ = raw_ads.get(r["keyword"]) or {}
        r["ads_competition"], r["ads_competition_index"], r["ads_cpc_usd"] = (
            a_.get("competition", ""), a_.get("competition_index", ""), a_.get("cpc", ""))
    ranked = [r for r in table if r["match_status"] not in ("미반환", "추가 반환") and not r.get("dup_of")]
    for key, col in (("vol_12m", "rank_vol_12m"), ("yoy_12m", "rank_yoy_12m")):
        vals = sorted({r[key] for r in ranked if r.get(key) not in ("", None)}, reverse=True)
        for r in ranked:
            if r.get(key) not in ("", None):
                r[col] = 1 + sum(1 for r2 in ranked if r2.get(key) not in ("", None) and r2[key] > r[key])

    # ── 그룹 하한·상한 (계약 T5): 사용자 그룹 + 자동 표기 변형 묶음(같은 canonical, 다른 시계열)
    def summarize(name, gtype, members):
        live = [r for r in members if r.get("match_status") != "미반환" and not
                (r.get("dup_of") and any(x["keyword"] == r["dup_of"] for x in members))]
        vals = [r["vol_12m"] for r in live if r.get("vol_12m") != ""]
        gap = [r["keyword"] for r in live if r.get("vol_12m") == ""]
        miss = [r["keyword"] for r in members if r.get("match_status") == "미반환"]
        if not vals:
            low = high = ""
        elif gtype == "same" or gtype == "표기 변형(자동)":
            low, high = max(vals), sum(vals)
        else:
            low = high = sum(vals)
        basis = ("같은 대상의 다른 이름 — 하한=최댓값 · 상한=합 [추정]" if gtype in ("same", "표기 변형(자동)")
                 else "서로 다른 검색 — 합")
        return {"group": name, "group_type": gtype, "members": "|".join(r["keyword"] for r in live),
                "n_rows": len(live), "vol_12m_low": low, "vol_12m_high": high, "basis": basis,
                "excluded_missing": "|".join(gap), "unreturned": "|".join(miss),
                "label": "[실제 데이터] 합계" if gtype not in ("same", "표기 변형(자동)") else "[추정] 범위"}
    gsum = []
    for g in dict.fromkeys(r["group"] for r in table if r["group"]):
        mem = [r for r in table if r["group"] == g]
        gs = summarize(g, kinds.get(g, "distinct"), mem); gsum.append(gs)
        for r in mem:
            r["group_low"], r["group_high"] = gs["vol_12m_low"], gs["vol_12m_high"]
    by_c = {}
    for r in table:
        if r["match_status"] != "미반환" and not r.get("dup_of"):
            by_c.setdefault(r["canonical"], []).append(r)
    for c, mem in by_c.items():
        if len(mem) > 1:
            gs = summarize(f"표기 변형:{mem[0]['keyword']}", "표기 변형(자동)", mem); gsum.append(gs)
            for r in mem:
                if not r["group"]:
                    r["group_low"], r["group_high"] = gs["vol_12m_low"], gs["vol_12m_high"]

    # ── 월별 표 (기간 지정) — 세로형: 키워드 × 엔진 × 달. 앞 여섯 열은 공통 열
    monthly = []
    for r in table:
        base = {"keyword": r["keyword"], "ref_month": ref, "queried_at": a.queried_at, "gl": gl, "group": r["group"]}
        if r["match_status"] == "미반환":
            monthly.append({**base, "engine": "total", "value": "", "month": "",
                            "missing_reason": "미반환 — 요청했지만 응답에 없음(0건이 아님)", "label": "[데이터 공백]"})
            continue
        s = series[r["keyword"]]
        mv = [x for x in (raw_series.get(r["keyword"]) or [])]
        engines = ["total"] + [k for k in ("gg", "nv") if any(k in x for x in mv)]
        for m in months:
            x = s.get(m)
            for k in engines:
                if m > ref:
                    v, why = "", f"미반영 — 기준월 {ref} 이후(아직 집계되지 않음)"
                elif x and k in x:
                    v, why = x[k], ""
                elif x is None:
                    v, why = "", "값 없음 — 응답에 그 달이 없음"
                elif k == "nv" or (k == "total" and x.get("nv_code")):
                    v, why = "", "네이버 미제공(nv_code:1) — 0이 아니라 결측"
                elif k == "gg" or (k == "total" and x.get("gg_code")):
                    v, why = "", "구글 미제공 — 0이 아니라 결측"
                else:
                    v, why = "", "값 없음"
                monthly.append({**base, "engine": k, "value": v, "missing_reason": why, "month": m,
                                "label": "[실제 데이터]" if v != "" else "[데이터 공백]"})

    # ── 동기간 비교 (연도별 같은 달 구간) — 기본 1월~기준월 달, --same-months MM-MM이면 그 구간
    same = []
    Y = int(period.get("same_period_years") or 0)
    if Y:
        ry, rmm = int(ref[:4]), int(ref[5:7])
        sm = str(period.get("same_months") or f"01-{rmm:02d}").replace("~", "-")
        m_lo, m_hi = (int(x) for x in sm.split("-"))
        years = list(range(ry - Y + 1, ry + 1))
        for r in table:
            if r["match_status"] == "미반환":
                continue
            s = series[r["keyword"]]
            row = {"keyword": r["keyword"], "group": r["group"], "months": f"{m_lo:02d}~{m_hi:02d}"}
            sums = {}
            for y in years:
                ms = [f"{y}-{mo:02d}" for mo in range(m_lo, m_hi + 1)]
                later = [m for m in ms if m > ref]
                v, miss = acc(s, ms)
                sums[y] = v if not miss else None
                row[f"sum_{y}"] = v if not miss else ""
                row[f"status_{y}"] = ("ok" if not miss else
                                      f"미반영({later[0]}~{later[-1]}은 기준월 {ref} 이후)" if later else
                                      f"계산 불가(결측 {miss}개월)")
            a_, b_ = sums.get(years[-1]), sums.get(years[-2]) if len(years) > 1 else None
            n_ = m_hi - m_lo + 1
            row["yoy_last_year"] = (round(a_ / b_ - 1, 4) if a_ is not None and b_ is not None and b_ >= a.gate * n_ // 3 else "")
            same.append(row)

    # ── 파일
    demo_cols = [c for _, c in DEMO if any(c in r for r in table)]
    cols = TABLE_COLS + (CUSTOM_COLS if custom else []) + demo_cols
    write_csv(out / "table.csv", cols, table)
    mcols = MONTHLY_COLS
    write_csv(out / "monthly.csv", mcols, monthly)
    matching = []
    for k in requested:
        resp = [kw for kw in resp_kw if k in match[kw][1]]
        if not resp:
            matching.append({"requested": k, "response_keyword": "", "match_status": "미반환",
                             "retry_query": "|".join(retry_vars.get(k) or [])})
        for kw in resp:
            st = match[kw][0] if match[kw][0].startswith("재조회") else ("요청 일치" if kw == k else "표기 매칭")
            matching.append({"requested": k, "response_keyword": kw, "match_status": st,
                             "retry_query": retry_query.get(kw, "")})
    for r in table:
        if r["match_status"] == "추가 반환":
            matching.append({"requested": "", "response_keyword": r["keyword"], "match_status": "추가 반환",
                             "possible_match": r.get("possible_match", ""), "similar_to": r.get("similar_to", "")})
    MATCH_COLS = ["requested", "response_keyword", "match_status", "retry_query", "possible_match", "similar_to"]
    write_csv(out / "matching.csv", MATCH_COLS, matching)
    gcols = ["group", "group_type", "members", "n_rows", "vol_12m_low", "vol_12m_high", "basis", "excluded_missing", "unreturned", "label"]
    write_csv(out / "groups.csv", gcols, gsum)
    scols = []
    if same:
        scols = list(same[0].keys())
        write_csv(out / "same_period.csv", scols, same)

    groups_on = any(r.get("group") for r in table)
    engines_on = any(r.get("vol_12m_nv") not in ("", None) or r.get("vol_12m_gg") not in ("", None)
                     for r in table if r["match_status"] != "미반환")
    dcols, deck = deck_rows(table, ref, groups_on, engines_on, custom)
    write_csv(out / "deck.csv", dcols, deck)
    prev_ref = previous_ref(a.previous) if a.previous else ""
    new_data = (ref > prev_ref) if prev_ref else None

    spacing = [x for x in matching if x["match_status"] == "표기 매칭"]
    flagged = [r["keyword"] for r in table if r.get("last_month_flag")]
    summary = {
        "header": f"기준월 {ref} / 조회일 {a.queried_at} / 지연 {lag}개월",
        "ref_month": ref, "queried_at": a.queried_at, "lag_months": lag, "gl": gl,
        "requested": len(requested), "response_rows_raw": len(raw), "response_rows_unique": len(rows),
        "identical_rows_merged": merged_n, "conflict_rows": conflicts,
        "returned_requests": len(returned_req), "unreturned": len(unreturned), "extra_returned": sum(1 for r in table if r["match_status"] == "추가 반환"),
        "spacing_matches": len(spacing),
        "retry": {"done": bool(retry_vars), "queried": sum(len(v) for v in retry_vars.values()),
                  "found": sorted({r for kw in retry_query for r in match[kw][1]}, key=requested.index),
                  "still_unreturned": retried_unreturned,
                  "found_as": {r: retry_query[kw] for kw in retry_query for r in match[kw][1]}}, "possible_matches": sum(1 for r in table if r.get("possible_match")),
        "same_series_dups": sum(1 for r in table if r.get("dup_of")),
        "last_month_suspect": len(flagged), "last_month_suspect_shared_rule": sum(1 for r in table if r.get("_shared_flag")), "last_month_suspect_check_refmonth": rm["last_month_suspect"],
        "gate_rows": sum(1 for r in table if r.get("status") == "gate"),
        "na_rows": sum(1 for r in table if r.get("status") == "na"),
        "months_shown": [months[0], months[-1], len(months)] if months else [],
        "unreflected_months": unreflected,
        "period_note": period_note, "yoy_windows": windows, "table_schema": TABLE_SCHEMA,
        "previous_ref_month": prev_ref or None, "new_data": new_data,
        "deck_columns": dcols,
        "deck_note": (f"{'기준월 ' + ref} · 출처 ListeningMind keyword_info [실제 데이터] · 전년 대비 3개월은 마지막 달 {ref}을 뺀 "
                      f"{short_win(shift(ref, 3), shift(ref, 1))} — 마지막 달은 덜 집계됐을 수 있어서다(12개월 합·12개월 전년 대비에는 들어 있다)"),
        "cost_detail": obj.get("cost_detail"),
        "engines": "구글·네이버 분리" if any(r.get("vol_12m_nv") != "" for r in table if r["match_status"] != "미반환") else "총량만(엔진 열 제공 안 됨)",
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")

    if a.xlsx:
        from xlsx_lite import write_xlsx
        def grid(cs, rs):
            return [cs] + [[r.get(c, "") for c in cs] for r in rs]
        wide_cols = ["keyword", "group"] + months
        wide = []
        for r in table:
            if r["match_status"] == "미반환":
                continue
            s = series[r["keyword"]]
            wide.append({"keyword": r["keyword"], "group": r["group"],
                         **{m: (s[m]["total"] if m in s and "total" in s[m] else "미반영" if m > ref else "") for m in months}})
        # 머리줄(기준월·출처·마지막 달을 뺀 이유)은 표 아래 각주로 — 첫 줄은 열 이름이어야 이 파일을 다시 목록으로 넣어도 읽힌다
        deck_sheet = grid(dcols, deck) + [[""], ["출처: " + summary["header"] + " · " + summary["deck_note"].split(" · ", 1)[1]]]
        notes = json.load(open(a.notes, encoding="utf-8")) if a.notes else None
        srows, sopts = summary_sheet(table, series, ref, months, summary, requested, unreturned, gl, notes, custom)
        # 엑셀은 사람이 읽는 판 — 열 이름·상태·엔진 값을 한국어로(1.1.1). 영문 코드는 «열 설명» 시트와 CSV 에만 남긴다
        wide_head = ["키워드", "그룹"] + months
        ycols, yrows, _ = year_rows(table, series, ref)
        m48 = window(ref, 48)
        w48 = [[r["keyword"], r["group"]] + [(series[r["keyword"]][m]["total"] if m in series[r["keyword"]] and "total" in series[r["keyword"]][m] else "")
                                            for m in m48] for r in table if r["match_status"] != "미반환"]
        sheets = [("요약", srows, sopts), ("장표용", deck_sheet),
                  ("월별", [wide_head] + grid(wide_cols, wide)[1:]),
                  ("연도별", grid(ycols, yrows)), ("월별_48개월", [["키워드", "그룹"] + m48] + w48),
                  ("전체 지표", ko_grid(cols, table)), ("월별_엔진", ko_grid(mcols, monthly)),
                  ("매칭", ko_grid(MATCH_COLS, matching))]
        used_cols = [("전체 지표", cols), ("월별_엔진", mcols), ("매칭", MATCH_COLS)]
        if gsum:   # 그룹 입력도 자동 표기 변형 묶음도 없으면 제목 줄만 있는 빈 시트를 만들지 않는다
            sheets.append(("그룹", ko_grid(gcols, gsum))); used_cols.append(("그룹", gcols))
        if same:
            sheets.append(("동기간", ko_grid(scols, same))); used_cols.append(("동기간", scols))
        if a.ads:   # CPC·경쟁도를 물었을 때만 — 같은 엑셀 안 시트로(1.1.2)
            acols, arows = ads_rows(table, raw_ads)
            sheets.append(("광고 지표", grid(acols, arows)))
        sheets.append(("정보", [["항목", "값"], ["표 머리", summary["header"]], ["출처", "ListeningMind keyword_info [실제 데이터]"],
                               ["요청", len(requested)], ["미반환", len(unreturned)], ["추가 반환", summary["extra_returned"]],
                               ["전년 대비 3개월(기본)", "마지막 달 제외 3개월 " + windows["yoy_3m"]],
                               ["전년 대비 12개월", "표의 12개월 합과 같은 창 " + windows["yoy_12m"]],
                               ["관측 기간", period_note], ["표 규격", TABLE_SCHEMA],
                               ["미반영 달", ", ".join(unreflected) or "없음"],
                               ["게이트", f"전년 3개월 합 < {a.gate:,} → 증감 생략"],
                               ["마지막 달을 빼는 이유", f"기준월 {ref}은 덜 집계됐을 수 있어 3개월 전년 대비에서 뺀다(계약 T2). "
                                                   "12개월 합·12개월 전년 대비는 표에 적은 12개월 그대로다"],
                               ["장표에 쓸 시트", "«장표용» — 입력 순서 · 반환 여부 · 조회 표기 · 열 이름에 비교 기간. "
                                             "«전체 지표»는 계산 열 전부(검토·재계산용)"],
                               ["빈칸", "0이 아니라 데이터 없음(미반환 · 결측 달 · 엔진 값 없음 · 기저 부족). 빈칸을 0으로 채우지 않았다"]],
                       {"widths": [24, 90]}))
        desc = [["시트", "엑셀 열 이름", "CSV 열 코드", "뜻"]]
        for sh, cs in used_cols:
            for c in cs:
                desc.append([sh, ko(c), c, COL_KO.get(c, ("", ""))[1]])
        sheets.append(("열 설명", desc, {"widths": [12, 34, 28, 70]}))
        write_xlsx(out / "table.xlsx", sheets)

    # ── 화면 출력
    if new_data is False:
        print(f"새 데이터 없음 — 기준월 {ref} = 지난번 기준월 {prev_ref}. 숫자는 지난번과 같은 달까지다")
    elif new_data:
        print(f"새 데이터 — 기준월 {ref} (지난번 {prev_ref})")
    print(summary["header"])
    print(f"요청 {len(requested)}개 → 응답 {len(raw)}행(고유 {len(rows)}) · 미반환 {len(unreturned)} · 추가 반환 {summary['extra_returned']}"
          f" · 띄어쓰기 매칭 {len(spacing)} · 완전 중복 행 합침 {merged_n} · 같은 검색 중복 {summary['same_series_dups']}행")
    if retry_vars:
        fa = summary["retry"]["found_as"]
        print(f"재조회: 후보 {summary['retry']['queried']}개 → 찾음 {len(fa)}개"
              + (" (" + ", ".join(f"{k} ← «{v}»" for k, v in fa.items()) + ")" if fa else "")
              + f" · 그래도 미반환 {len(retried_unreturned)}개")
    elif unreturned:
        print(f"미반환 {len(unreturned)}개 — STEP 3.5 retry_variants.py plan 으로 다른 표기를 한 번 다시 조회할 것")
    if conflicts:
        print(f"⚠️ keyword는 같은데 내용이 다른 행 {len(conflicts)}건 — 첫 행만 사용: {', '.join(conflicts[:5])}")
    if unreflected:
        print(f"⚠️ 요청 기간 중 {unreflected[0]}~{unreflected[-1]}({len(unreflected)}개월)은 아직 미반영 — 기준월 {ref}. "
              "월별 표에 «미반영»으로 남겼고 그 달이 든 합·평균·전년 대비는 빈칸")
    if flagged:
        print(f"마지막 달 미완결 의심 {len(flagged)}행: {', '.join(flagged[:5])} — 비교 지표 yoy_3m은 마지막 달 제외라 영향 없음"
              " · 12개월 합·yoy_12m 은 표와 같은 창이라 그 달이 들어 있음")
    top = sorted([r for r in table if r.get("vol_12m") not in ("", None) and not r.get("dup_of")], key=lambda r: -r["vol_12m"])[:10]
    for r in top:
        y = r["yoy_3m"]; ytxt = f"{y:+.1%}" if y != "" else {"gate": "기저 부족", "na": "계산 불가"}.get(r["status"], "")
        print(f"  {r['keyword']}: 12개월 {r['vol_12m']:,} · 전년 대비(3개월, 마지막 달 제외) {ytxt} · 정점 {r['peak_month_12m']}")
    print(f"→ {out}/table.csv · deck.csv(장표용)" + (" · table.xlsx(첫 시트 «장표용»)" if a.xlsx else ""))


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    main()
