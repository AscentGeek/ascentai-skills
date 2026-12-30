#!/usr/bin/env python3
"""before_after.py · before/after table, base-month candidates, spike months and the one-month check (SKILL.md STEP 3–4).

Reads one keyword_info response (envelope JSON, a bare array from download_url, or merged.json from merge_responses.py)
and plan.json from plan_queries.py. Writes into --outdir:

  before_after.csv   one row per keyword · pre 3 months vs post 3 months, same months last year, the same windows in
                     past years, excess vs category (the full table, English codes)
  report.csv         the customer table — «campaign before/after search response» — in the user's language, no internal
                     values (no gate, no decimal ratios, no codes); also the first sheet of table.xlsx
  monthly.csv        long table · every month with its window mark (pre · event · post · pre_ly · post_ly) and event marks
  candidates.csv     (no base month) months that could date the event · combo first appearance and spike months
  spikes.csv         spike months: value ÷ median of the previous 12 months ≥ 1.8 and value ≥ 3,000
  month_check.csv    one month vs the previous 3-month average and vs the same month last year (no causes)
  matching.csv       request ↔ response · unreturned · retry matches · extra returns · same-series duplicates
  summary.json       header (ref month · query date · lag · base · post-window status), the decision and the reply lines
  table.xlsx         the same tables as sheets (with --xlsx)

    python3 before_after.py merged.json --plan plan.json --queried-at 2026-12-28 --outdir out --xlsx --lang ko
    python3 before_after.py merged.json --plan plan.json --base 2026-05-12 --base-basis user_confirmed --outdir out

Rules (the skill's own; contract v1.6 for the rest):
  event month B = the month the event started. It is in the post window only when the event started on the 1st;
    otherwise (a day after the 1st, or no day known) it is reported on its own and the post window starts at B+1.
    (A month half before and half after the event mixes both; measured: a 10/24 ad counted October as «post».)
  pre = B-3…B-1 · post = P…P+2 (P = B or B+1), never past the ref month (post_months tells how many are in)
  lift = post average ÷ pre average − 1 · pre sum < 3,000 → low_base · pre sum 0 and post > 0 → new_entry
  post_yoy = post sum ÷ same months last year − 1 (same gate) · a missing month (no `total`) in a window → na
  past-years windows: the same pre/post windows 12 and 24 months earlier → prev_year_lift · prev2_year_lift;
    lift_vs_past_pp = (lift − mean of the past lifts that are ok) × 100 — the keyword's own season taken out
  excess = keyword − category (percentage points) for lift and for post_yoy
  seasonal flags: category_peak_in_pre · category_shift (|category lift| > 30%) · own_last_year_shift · own_two_years_shift
    (|past lift| > 30%) · own_past_years_shift (|mean past lift| ≥ 10%)
    → with a flag the number to lead with is lift_vs_past_pp (else post_yoy) — never the plain lift
  spike: value ÷ median(previous 12 months) ≥ 1.8 and value ≥ 3,000 [assumption]
  no date: when someone can answer (default), the month is never taken from the data — decision ask_user, with the
    candidate months as hints. Only with plan `interactive: false` (--non-interactive) is it estimated from the data
    (combo first appearance, else the strongest spike) and marked estimated.
Every value written to before_after.csv and the other code files is an English code; the reply translates it.
"""
import argparse, csv, json, pathlib, statistics, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from series_dedup import canon, collapse_identical, dedup_map  # noqa: E402
from xlsx_report import engine_note  # noqa: E402

GATE = 3000          # pre (or last-year) 3-month sum below this → low_base  [assumption, contract T4]
SEASON_SHIFT = 0.30  # |category lift| above this → category_shift              [assumption]
PAST_SHIFT = 0.10    # |mean lift of the same windows in past years| at or above this → own_past_years_shift [assumption]
SPIKE_K, SPIKE_FLOOR = 1.8, 3000  # spike month rule                               [assumption]
ENTRY_LEVEL = 1000   # a combo keyword "enters" at the first month ≥ this (else its first non-zero month) [assumption]
DATA_LAG = 1         # the last month is about one month before the query date                        [assumption]

BA_COLS = ["keyword", "role", "requested_as", "match_status", "retry_query", "gl", "ref_month", "queried_at",
           "base_month", "base_basis", "base_estimated", "event_month_value", "event_in_post",
           "pre_from", "pre_to", "post_from", "post_to",
           "pre_sum", "pre_months", "pre_missing", "post_sum", "post_months", "post_missing", "pre_avg", "post_avg",
           "lift", "lift_status", "post_yoy", "yoy_status", "excess_vs_category_pp", "excess_yoy_vs_category_pp",
           "prev_year_lift", "prev2_year_lift", "past_windows", "lift_vs_past_pp", "seasonal_flag", "judge_basis", "post_status",
           "first_seen", "entry_month",
           "lift_gg", "lift_status_gg", "post_yoy_gg", "lift_nv", "lift_status_nv", "post_yoy_nv",
           "engine_note", "dup_of", "missing_reason", "label", "table_schema"]
SCHEMA = "cba-table/v1"


def shift(m, n):
    y, mo = int(m[:4]), int(m[5:7])
    t = y * 12 + mo - 1 + n
    return f"{t // 12}-{t % 12 + 1:02d}"


def load_rows(path):
    obj = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    if isinstance(obj, list):
        return obj, {}
    if isinstance(obj, dict) and isinstance(obj.get("data"), list):
        return obj["data"], obj
    sys.exit(f"{path}: not a keyword_info response (no data array)")


def series_of(row, key="total"):
    out = {}
    for r in row.get("monthly_volume") or []:
        m = r.get("month")
        if not m:
            continue
        m = m[:7]
        out[m] = r.get(key) if key in r else None
    return out


def ref_month_of(rows):
    """Contract v1.6: the earliest of the rows' last months that have a value."""
    lasts = []
    for d in rows:
        ms = [m for m, v in series_of(d).items() if v is not None]
        if ms:
            lasts.append(max(ms))
    return min(lasts) if lasts else None


def win(s, start, size, ref):
    vals, miss = [], 0
    for i in range(size):
        m = shift(start, i)
        if m > ref:
            break
        v = s.get(m)
        if v is None:
            miss += 1
        else:
            vals.append(v)
    return vals, miss


def before_after(s, B, ref, gate=GATE, P=None, size=3):
    """pre = B-3…B-1 · post = P…P+size-1 (P defaults to B). Past-years windows pass size = this year's post months."""
    P = P or B
    pre, pm = win(s, shift(B, -3), 3, ref)
    post, qm = win(s, P, size, ref)
    yo, ym = win(s, shift(P, -12), len(post) + qm, ref)
    o = dict(pre_sum=sum(pre), pre_months=len(pre), pre_missing=pm, post_sum=sum(post), post_months=len(post),
             post_missing=qm, pre_avg=round(sum(pre) / len(pre), 1) if pre else "",
             post_avg=round(sum(post) / len(post), 1) if post else "")
    if pm or qm or not post or not pre:
        o.update(lift="", lift_status="na")
    elif sum(pre) == 0 and sum(post) > 0:
        o.update(lift="", lift_status="new_entry")
    elif sum(pre) < gate:
        o.update(lift="", lift_status="low_base")
    else:
        raw = (sum(post) / len(post)) / (sum(pre) / len(pre)) - 1
        o.update(lift=round(raw, 4), lift_status="ok", _lift_raw=raw)
    if ym or qm or not post:
        o.update(post_yoy="", yoy_status="na")
    elif sum(yo) < gate:
        o.update(post_yoy="", yoy_status="low_base")
    else:
        o.update(post_yoy=round(sum(post) / sum(yo) - 1, 4), yoy_status="ok")
    return o


def post_start(B, day):
    """The event month is in the post window only when the event started on the 1st."""
    return B if day == 1 else shift(B, 1)


def split_date(v):
    """'2026-08' → ('2026-08', None) · '2026-08-17' → ('2026-08', 17)."""
    if not v:
        return None, None
    parts = v.strip().split("-")
    m = f"{int(parts[0])}-{int(parts[1]):02d}"
    return m, (int(parts[2]) if len(parts) > 2 else None)


def pct(v, lang):
    if v in ("", None):
        return ""
    return f"{float(v) * 100:+.1f}%".replace("-", "−")


def pp(v):
    if v in ("", None):
        return ""
    return f"{float(v):+.1f}%p".replace("-", "−")


def first_seen(s, ref):
    seen_zero = False
    for m in sorted(x for x in s if x <= ref):
        v = s[m]
        if not v:
            seen_zero = True
            continue
        return m if seen_zero else ""
    return ""


def entry_month(s, ref):
    fs = first_seen(s, ref)
    if not fs:
        return ""
    for m in sorted(x for x in s if fs <= x <= ref):
        if (s[m] or 0) >= ENTRY_LEVEL:
            return m
    return fs


def spikes(s, ref, k=SPIKE_K, floor=SPIKE_FLOOR):
    hits = []
    for m in sorted(x for x in s if x <= ref):
        v = s[m]
        if v is None or v < floor:
            continue
        prev = [s[p] for p in (shift(m, -i) for i in range(1, 13)) if s.get(p) is not None]
        if len(prev) < 12:
            continue
        med = statistics.median(prev)
        if med > 0 and v / med >= k:
            nxt = s.get(shift(m, 1)) if shift(m, 1) <= ref else None
            hits.append(dict(spike_month=m, value=v, median_prev12=med, ratio=round(v / med, 2),
                             next_value="" if nxt is None else nxt,
                             next_ratio="" if nxt is None else round(nxt / med, 2)))
    hits.sort(key=lambda h: (h["ratio"], h["spike_month"]), reverse=True)
    return hits


def month_check(s, M):
    v = s.get(M)
    pre = [s.get(shift(M, -i)) for i in (1, 2, 3)]
    ly = s.get(shift(M, -12))
    o = dict(month=M, value="" if v is None else v)
    o["vs_prev3"] = round(v / (sum(pre) / 3) - 1, 4) if v is not None and None not in pre and sum(pre) else ""
    o["prev3_avg"] = round(sum(pre) / 3, 1) if None not in pre else ""
    o["vs_last_year"] = round(v / ly - 1, 4) if v is not None and ly else ""
    o["last_year_value"] = "" if ly is None else ly
    return o


def months_range(lo, hi):
    out, m = [], lo
    while m <= hi:
        out.append(m)
        m = shift(m, 1)
    return out


def write_csv(path, cols, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})


# ── customer table (report.csv · first xlsx sheet) — the user's language, no internal values ─────────────
L10N = {
    "ko": {
        "title": "캠페인 전후 검색 반응", "provisional": "잠정 ({n}/3개월)", "estimated": "추정 월",
        "cols": ["키워드", "역할", "전 3개월 평균 ({a}~{b})", "사건 시작월 ({m})", "후 3개월 평균 ({c}~{d})", "전후 변화",
                 "작년 같은 달 대비", "예년 같은 구간 대비 ({pa}~{pb} → {pp}, 1·2년 전)", "카테고리 대비", "비고"],
        "roles": {"brand": "브랜드", "combo": "브랜드+사건", "product": "제품", "brand_category": "브랜드+카테고리",
                  "category": "카테고리(기준)", "competitor": "경쟁사", "keyword": "키워드", "extra_return": "추가로 돌아온 키워드"},
        "status": {"low_base": "기준이 작아 비율 대신 평균만", "new_entry": "새로 생긴 키워드", "na": "빈 달이 있어 계산 안 함",
                   "unreturned": "데이터 없음(조회했지만 돌아오지 않음)", "retry": "다른 표기로 찾음: «{q}»", "retry_none": "다른 표기로도 없음: «{q}»",
                   "seasonal": "계절 영향 — 예년 같은 구간 대비로 판단", "dup": "«{d}»와 같은 수치(한 번만 셈)",
                   "in_post": "사건 시작월이 1일이라 후 구간에 넣음",
                   "engine": "{metric}는 {drv} 급변이 끈 값(구글 {gg} · 네이버 {nv})", "metric": {"lift": "전후 변화", "post_yoy": "작년 같은 달 대비"},
                   "eng": {"gg": "구글", "nv": "네이버"}},
        "header": "데이터 기준월 {ref} / 조회일 {q} / 지연 {lag}개월 · 출처 ListeningMind keyword_info [실제 데이터]",
        "first_line": "검색량은 월 단위이고 약 1개월 늦게 들어옵니다(지금 마지막 달 {ref}). 일·주 단위 변화와 SNS 언급량은 이 데이터에 없습니다.",
        "confirm": "후 3개월({c}~{d})이 다 찬 확정치는 {d} 데이터가 들어오는 {e} 이후 같은 질문으로 다시 물으면 나옵니다.",
        "not_judgeable": "{m}에 시작한 사건은 이 데이터로 아직 판단할 수 없습니다. 검색량이 월 단위이고 약 1개월 늦게 들어와, 지금은 {ref}까지만 있습니다. 첫 후 달({c}) 데이터는 {e} 이후에 볼 수 있습니다.",
        "estimated_line": "사건 시작월({m})은 실제 날짜가 아니라 데이터로 추정한 달입니다. 실제 날짜를 알려 주시면 받은 데이터로 추가 비용 없이 다시 계산합니다.",
        "event_line": "사건 시작월({m})은 {why} 전·후 어느 쪽에도 넣지 않고 따로 적었습니다.",
        "why_day": "{day}일에 시작해 한 달 안에 전과 후가 섞이므로",
        "why_noday": "시작일을 몰라 그 달에 전과 후가 섞였을 수 있으므로",
        "multi": "같은 사건의 다른 날짜({marks})가 후 구간에 있어, 날짜 하나의 몫을 따로 나눌 수 없습니다.",
    },
    "en": {
        "title": "Campaign before/after search response", "provisional": "provisional ({n}/3 months)", "estimated": "estimated month",
        "cols": ["Keyword", "Role", "Pre 3-month avg ({a}–{b})", "Event month ({m})", "Post 3-month avg ({c}–{d})", "Change",
                 "vs same months last year", "vs same windows 1–2 years earlier ({pa}–{pb} → {pp})", "vs category", "Note"],
        "roles": {"brand": "brand", "combo": "brand + event", "product": "product", "brand_category": "brand + category",
                  "category": "category (baseline)", "competitor": "competitor", "keyword": "keyword", "extra_return": "extra return"},
        "status": {"low_base": "small base — averages only, no ratio", "new_entry": "new keyword", "na": "a month is missing — not computed",
                   "unreturned": "no data (asked, not returned)", "retry": "found as «{q}»", "retry_none": "not found as «{q}» either",
                   "seasonal": "seasonal — judged against the same windows in past years", "dup": "same series as «{d}» (counted once)",
                   "in_post": "event started on the 1st — counted as post",
                   "engine": "{metric} pulled by a {drv} swing (Google {gg} · Naver {nv})", "metric": {"lift": "change", "post_yoy": "vs last year"},
                   "eng": {"gg": "Google", "nv": "Naver"}},
        "header": "Ref month {ref} / queried {q} / lag {lag} month(s) · source ListeningMind keyword_info [actual data]",
        "first_line": "Search volume is monthly and about one month behind (last month in the data: {ref}). Daily or weekly changes and social mentions are not in this data.",
        "confirm": "The final numbers for the full post window ({c}–{d}) come once {d} is in the data — ask the same question again after {e}.",
        "not_judgeable": "An event that started in {m} cannot be judged with this data yet. Search volume is monthly and about one month behind, so the data reaches {ref}. The first post month ({c}) can be seen after {e}.",
        "estimated_line": "The event month {m} is estimated from the data, not a real date. Give the real date and the table is recomputed from the same data at no extra cost.",
        "event_line": "The event month {m} is shown on its own, in neither window, because {why}.",
        "why_day": "the event started on day {day}, so the month mixes before and after",
        "why_noday": "the start day is unknown, so the month may mix before and after",
        "multi": "Other dates of the same event ({marks}) fall in the post window, so one date's share cannot be split out.",
    },
    "ja": {
        "title": "キャンペーン前後の検索反応", "provisional": "暫定（{n}/3か月）", "estimated": "推定月",
        "cols": ["キーワード", "役割", "前3か月平均（{a}〜{b}）", "開始月（{m}）", "後3か月平均（{c}〜{d}）", "前後の変化",
                 "前年同月比", "例年の同じ区間との差（1・2年前の{pa}〜{pb} → {pp}）", "カテゴリとの差", "備考"],
        "roles": {"brand": "ブランド", "combo": "ブランド＋施策", "product": "商品", "brand_category": "ブランド＋カテゴリ",
                  "category": "カテゴリ（基準）", "competitor": "競合", "keyword": "キーワード", "extra_return": "追加で返ったキーワード"},
        "status": {"low_base": "基数が小さいため比率ではなく平均のみ", "new_entry": "新しく出たキーワード", "na": "欠けた月があり算出せず",
                   "unreturned": "データなし（照会したが返らず）", "retry": "別表記「{q}」で取得", "retry_none": "別表記「{q}」でもなし",
                   "seasonal": "季節要因あり — 例年の同じ区間との差で判断", "dup": "「{d}」と同じ数値（1回だけ数える）",
                   "in_post": "1日開始のため後の区間に含めた",
                   "engine": "{metric}は{drv}の急変に引っぱられた値（Google {gg}・Naver {nv}）", "metric": {"lift": "前後の変化", "post_yoy": "前年同月比"},
                   "eng": {"gg": "Google", "nv": "Naver"}},
        "header": "データ基準月 {ref} / 照会日 {q} / 遅れ {lag}か月 · 出典 ListeningMind keyword_info [実データ]",
        "first_line": "検索数は月単位で、約1か月遅れて入ります（最新月 {ref}）。日・週単位の変化やSNSの言及数はこのデータにありません。",
        "confirm": "後3か月（{c}〜{d}）がそろった確定値は、{d} のデータが入る {e} 以降に同じ質問をすると出ます。",
        "not_judgeable": "{m} に始まった施策は、このデータではまだ判断できません。検索数は月単位で約1か月遅れて入るため、今は {ref} までです。最初の後の月（{c}）は {e} 以降に見られます。",
        "estimated_line": "開始月 {m} は実際の日付ではなく、データから推定した月です。実際の日付を教えていただければ、取得済みのデータで追加費用なしに再計算します。",
        "event_line": "開始月 {m} は {why}、前後どちらにも入れず別に示しました。",
        "why_day": "{day}日開始で月内に前後が混ざるため",
        "why_noday": "開始日が不明で月内に前後が混ざる可能性があるため",
        "multi": "同じ施策の別の日付（{marks}）が後の区間にあるため、日付ひとつの寄与は分けられません。",
    },
}


def report_rows(ba_rows, lang, base, P, ref):
    L = L10N[lang]
    S = L["status"]
    a, b, c, d = shift(base, -3), shift(base, -1), P, min(shift(P, 2), ref)
    mm = lambda m: m[5:] if lang != "ko" else f"{int(m[5:])}월"
    head = [x.format(a=a, b=b, m=base, c=c, d=d, pa=mm(a), pb=mm(b),
                      pp=mm(c) if c == d else f"{mm(c)}~{mm(d)}") for x in L["cols"]]
    sep = P != base
    if not sep:
        head = head[:3] + head[4:]
    out = [head]
    for r in ba_rows:
        notes = []
        if r.get("match_status") == "unreturned":
            notes.append(S["unreturned"])
        if r.get("retry_query"):
            key = "retry_none" if r.get("match_status") == "unreturned" else "retry"
            notes.append(S[key].format(q=r["retry_query"].replace("|", "», «")))
        if r.get("dup_of"):
            notes.append(S["dup"].format(d=r["dup_of"]))
        st = r.get("lift_status")
        if st in ("low_base", "new_entry") or (st == "na" and r.get("match_status") != "unreturned"):
            notes.append(S[st])
        if r.get("seasonal_flag") and r.get("judge_basis") in ("lift_vs_past_years", "post_yoy"):
            notes.append(S["seasonal"])
        for metric, drv, tot, gg, nv in engine_note(r):
            notes.append(S["engine"].format(metric=S["metric"][metric], drv=S["eng"][drv], gg=pct(gg, lang), nv=pct(nv, lang)))
        avg = lambda v: "" if v in ("", None) else f"{round(float(v)):,}"
        row = [r["keyword"], L["roles"].get(r.get("role"), r.get("role", "")), avg(r.get("pre_avg")),
               avg(r.get("event_month_value")), avg(r.get("post_avg")),
               pct(r.get("lift"), lang) if st == "ok" else "", pct(r.get("post_yoy"), lang), pp(r.get("lift_vs_past_pp")),
               pp(r.get("excess_vs_category_pp")), " · ".join(notes)]
        if not sep:
            row = row[:3] + row[4:]
        out.append(row)
    return out


def reply_lines(lang, summary, base, P, ref, day, marks_in_post):
    L = L10N[lang]
    o = {"first_line": L["first_line"].format(ref=ref)}
    n = len([m for m in months_range(P, shift(P, 2)) if m <= ref]) if base else 0
    if base and n == 0:
        o["not_judgeable_line"] = L["not_judgeable"].format(m=base, ref=ref, c=P, e=shift(P, 1))
    title = L["title"]
    marks = []
    if base and 0 < n < 3:
        marks.append(L["provisional"].format(n=n))
    if summary.get("base_estimated"):
        marks.append(L["estimated"])
    o["table_header_mark"] = " · ".join(marks)
    o["table_title"] = " · ".join([title] + marks)
    if base and 0 < n < 3:
        o["confirm_line"] = L["confirm"].format(c=P, d=shift(P, 2), e=shift(P, 3))
    if summary.get("base_estimated"):
        o["estimated_line"] = L["estimated_line"].format(m=base)
    if base and P != base:
        why = L["why_day"].format(day=day) if day else L["why_noday"]
        o["event_line"] = L["event_line"].format(m=base, why=why)
    if marks_in_post:
        o["multi_event_line"] = L["multi"].format(marks=", ".join(marks_in_post))
    return o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("response", help="keyword_info response (envelope, bare array or merged.json)")
    ap.add_argument("--plan", required=True)
    ap.add_argument("--base", help="override the event start (YYYY-MM or YYYY-MM-DD), e.g. the date the user confirmed")
    ap.add_argument("--base-basis", default=None,
                    help="input · web_found · user_confirmed · combo_entry · spike · recent_rise (default: input if --base)")
    ap.add_argument("--month", help="one-month check month (default: plan month)")
    ap.add_argument("--queried-at", default="")
    ap.add_argument("--outdir", default="out")
    ap.add_argument("--lang", choices=("ko", "en", "ja"), default="ko", help="the user's language (report sheet and reply lines)")
    ap.add_argument("--xlsx", action="store_true")
    ap.add_argument("--notes", help="text file: the reply's report sentences and implications, one per line → the Summary sheet")
    a = ap.parse_args()

    plan = json.loads(pathlib.Path(a.plan).read_text(encoding="utf-8"))
    rows, env = load_rows(a.response)
    rows = [r for r in rows if isinstance(r, dict) and isinstance(r.get("keyword"), str)]
    rows, n_merged, _ = collapse_identical(rows)
    gl = plan.get("gl") or (env.get("request_detail") or {}).get("gl") or ""
    out = pathlib.Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    ref = ref_month_of(rows)
    if not ref:
        summary = {"decision": "empty_data", "note": "no keyword returned a monthly value — no table is made"}
        (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
        print("decision: empty_data · nothing returned with monthly values — stop and say so (do not fill in numbers)")
        return 4

    # ── matching (request ↔ response, by canonical form; a retry spelling answers its original) ─────────────
    req = plan.get("keywords") or []
    variants = (plan.get("retry") or {}).get("variants") or {}
    by_canon = {}
    for r in rows:
        by_canon.setdefault(canon(r["keyword"]), []).append(r["keyword"])
    role_of, requested_as, match, retry_q = {}, {}, [], {}
    for it in req:
        hits = by_canon.get(canon(it["keyword"]), [])
        how = "returned" if hits and hits[0] == it["keyword"] else "spelling_match"
        q = ""
        found = {}
        vs = variants.get(it["keyword"], [])
        if hits and any(h in vs for h in hits):
            # the row came back only under a retry spelling that differs in spacing — still a retry match
            found = {h: h for h in hits if h in vs}
            how, q = "retry_match", " | ".join(found.values())
        if not hits:
            # every retry spelling that came back answers the original (e.g. «메치니코프 오곡» and «메치니코프 오곡 시리얼»)
            for v in variants.get(it["keyword"], []):
                for h in by_canon.get(canon(v), []):
                    if h not in role_of and h not in found:
                        found[h] = v
            if found:
                hits, how, q = list(found), "retry_match", " | ".join(dict.fromkeys(found.values()))
        if hits:
            for h in hits:
                role_of.setdefault(h, it["role"])
                requested_as.setdefault(h, []).append(it["keyword"])
                if found:
                    retry_q[h] = found[h]
            match.append(dict(requested=it["keyword"], role=it["role"], response_keyword=" | ".join(hits), match_status=how,
                              retry_query=q))
        else:
            match.append(dict(requested=it["keyword"], role=it["role"], response_keyword="", match_status="unreturned",
                              retry_query="|".join(variants.get(it["keyword"], []))))
    for r in rows:
        if r["keyword"] not in role_of:
            role_of[r["keyword"]] = "extra_return"
            match.append(dict(requested="", role="extra_return", response_keyword=r["keyword"], match_status="extra_return"))
    dmap = dedup_map(rows)
    for m in match:
        k = (m["response_keyword"] or "").split(" | ")[0]
        if k and dmap.get(k, {}).get("rep") not in (None, k):
            m["dup_of"] = dmap[k]["rep"]

    # ── event month ────────────────────────────────────────────────────────────────
    S = {r["keyword"]: series_of(r) for r in rows}
    SG = {r["keyword"]: series_of(r, "gg") for r in rows}
    SN = {r["keyword"]: series_of(r, "nv") for r in rows}
    roles_req = [it["role"] for it in req]
    order = sorted(rows, key=lambda r: (roles_req.index(role_of[r["keyword"]]) if role_of[r["keyword"]] in roles_req else 99))
    mode = plan.get("mode")
    interactive = plan.get("interactive", True)
    if a.base:
        base, day = split_date(a.base)
        basis = a.base_basis or "input"
    else:
        base, day = plan.get("base_month"), plan.get("base_day")
        basis = a.base_basis or (plan.get("base_basis") or "input" if base else "")
    estimated = False
    cand_rows = []
    if mode == "no_base" or not base:
        for r in rows:
            kw, role = r["keyword"], role_of[r["keyword"]]
            if role not in ("combo", "product", "brand", "keyword", "brand_category"):
                continue
            dating = role in ("combo", "keyword") or (role == "product" and plan.get("launch"))
            em = entry_month(S[kw], ref) if dating else ""
            if em and em < shift(ref, -23):
                em = ""   # first appeared over two years ago — it dates something else, not this event
            if em:
                post3, _ = win(S[kw], em, 3, ref)
                cand_rows.append(dict(keyword=kw, role=role, candidate_month=em, basis="combo_entry",
                                      first_seen=first_seen(S[kw], ref), value=S[kw].get(em), strength=sum(post3)))
            for h in spikes(S[kw], ref):
                if h["spike_month"] >= shift(ref, -23):
                    cand_rows.append(dict(keyword=kw, role=role, candidate_month=h["spike_month"], basis="spike",
                                          first_seen="", value=h["value"], strength=h["ratio"]))
        write_csv(out / "candidates.csv", ["keyword", "role", "candidate_month", "basis", "first_seen", "value", "strength"], cand_rows)
        if not base and not interactive:
            # nobody can be asked (scheduled or batch run): the last resort is a month estimated from the data, marked as such
            entries = [c for c in cand_rows if c["basis"] == "combo_entry"]
            sp = [c for c in cand_rows if c["basis"] == "spike"]
            if entries:
                best = max(entries, key=lambda c: (c["strength"], c["candidate_month"]))
            elif sp:
                best = max(sp, key=lambda c: (c["strength"], c["candidate_month"]))
            else:
                best = None
            if best:
                base, day, basis, estimated = best["candidate_month"], None, best["basis"], True
    if mode == "spike" and not base:
        # Spike check: centre the before/after table on the month asked about, else the strongest spike of the last
        # 12 months, else the recent month that rose most against its previous 3 months. The table is always made.
        subj = [r["keyword"] for r in order if role_of[r["keyword"]] in ("brand", "keyword", "combo", "product")] or \
               [r["keyword"] for r in order]
        if plan.get("month") and plan["month"] <= ref:
            base, basis = plan["month"], "input"
        else:
            hits = [(h["ratio"], h["spike_month"]) for kw in subj for h in spikes(S[kw], ref) if h["spike_month"] >= shift(ref, -11)]
            if hits:
                base, basis = max(hits)[1], "spike"
            else:
                rises = []
                for kw in subj[:1]:
                    for m in months_range(shift(ref, -11), ref):
                        mc = month_check(S[kw], m)
                        if mc["vs_prev3"] != "":
                            rises.append((mc["vs_prev3"], m))
                if rises:
                    base, basis = max(rises)[1], "recent_rise"
    # the spike check's month is the subject itself, so it stays in the post window; an event month does only from the 1st
    P = (base if mode == "spike" else post_start(base, day)) if base else None
    n_post = len([m for m in months_range(P, shift(P, 2)) if m <= ref]) if base else 0
    if not base:
        decision = "ask_user" if interactive else "need_date"
    elif mode == "spike":
        decision = "spike_check"
    elif n_post == 0:
        decision = "not_judgeable"
    else:
        decision = "proceed"

    # ── before / after ─────────────────────────────────────────────────────────────
    ba_rows = []
    cat_kw = next((r["keyword"] for r in order if role_of[r["keyword"]] == "category"), None)
    marks = plan.get("event_marks") or []
    marks_in_post = [f"{m['month']} {m['label']}" for m in marks if P and P <= m["month"] <= shift(P, 2)]
    if base and n_post:
        cat = before_after(S[cat_kw], base, ref, P=P) if cat_kw else None
        cat_peak = ""
        if cat_kw:
            w12 = {m: S[cat_kw].get(m) for m in months_range(shift(base, -9), min(shift(P, 2), ref))}
            vals = {m: v for m, v in w12.items() if v is not None}
            if vals:
                cat_peak = max(vals, key=lambda m: (vals[m], m))
        for r in order:
            kw = r["keyword"]
            role = role_of[kw]
            o = before_after(S[kw], base, ref, P=P)
            # past years: the same months as this year's post window — same length (provisional 1/3 → one month a year
            # earlier too; measured: a 1-month post against a 3-month past average gave 9 wrong numbers)
            py = before_after(S[kw], shift(base, -12), ref, P=shift(P, -12), size=n_post)
            py2 = before_after(S[kw], shift(base, -24), ref, P=shift(P, -24), size=n_post)
            o["prev_year_lift"] = py["lift"] if py["lift_status"] == "ok" else ""
            o["prev2_year_lift"] = py2["lift"] if py2["lift_status"] == "ok" else ""
            o["past_windows"] = ";".join(f"{shift(base, -3 - k)}~{shift(base, -1 - k)}>{shift(P, -k)}~{shift(P, n_post - 1 - k)}"
                                         for k in (12, 24))
            # from the unrounded lifts (rounding each to 4 decimals first moved one value by 0.1%p)
            past = [q["_lift_raw"] for q in (py, py2) if q["lift_status"] == "ok"]
            o["lift_vs_past_pp"] = round((o["_lift_raw"] - sum(past) / len(past)) * 100, 1) if o["lift_status"] == "ok" and past else ""
            flags = []
            if cat and kw != cat_kw:
                if cat_peak and shift(base, -3) <= cat_peak <= shift(base, -1):
                    flags.append("category_peak_in_pre")
                if cat["lift_status"] == "ok" and abs(cat["lift"]) > SEASON_SHIFT:
                    flags.append("category_shift")
            if o["prev_year_lift"] != "" and abs(o["prev_year_lift"]) > SEASON_SHIFT:
                flags.append("own_last_year_shift")
            if o["prev2_year_lift"] != "" and abs(o["prev2_year_lift"]) > SEASON_SHIFT:
                flags.append("own_two_years_shift")
            if past and abs(sum(past) / len(past)) >= PAST_SHIFT:
                # the same months moved this way in past years too (measured: a water brand fell 18% and 21% from
                # Jul–Sep to Nov in 2024 and 2025 — the plain lift of −25% is mostly season)
                flags.append("own_past_years_shift")
            o["seasonal_flag"] = ";".join(flags)
            if flags and o["lift_vs_past_pp"] != "":
                o["judge_basis"] = "lift_vs_past_years"
            elif flags and o["yoy_status"] == "ok":
                o["judge_basis"] = "post_yoy"
            else:
                o["judge_basis"] = "lift" if o["lift_status"] == "ok" else ("post_yoy" if o["yoy_status"] == "ok" else "absolute")
            ok = cat and kw != cat_kw
            o["excess_vs_category_pp"] = round((o["lift"] - cat["lift"]) * 100, 1) if ok and o["lift_status"] == "ok" and cat["lift_status"] == "ok" else ""
            o["excess_yoy_vs_category_pp"] = round((o["post_yoy"] - cat["post_yoy"]) * 100, 1) if ok and o["yoy_status"] == "ok" and cat["yoy_status"] == "ok" else ""
            if gl == "kr":
                for suf, ser in (("gg", SG[kw]), ("nv", SN[kw])):
                    e = before_after(ser, base, ref, P=P)
                    o[f"lift_{suf}"], o[f"lift_status_{suf}"], o[f"post_yoy_{suf}"] = e["lift"], e["lift_status"], e["post_yoy"]
            miss = [m for m in months_range(shift(base, -24), min(shift(P, 2), ref)) if S[kw].get(m) is None and m in S[kw]]
            o["missing_reason"] = ";".join(f"{m}:no_total" for m in miss)
            o["post_status"] = "complete" if o["post_months"] == 3 else f"provisional_{o['post_months']}of3"
            ev = S[kw].get(base)
            o.update(keyword=kw, role=role, requested_as=" | ".join(requested_as.get(kw, [])), retry_query=retry_q.get(kw, ""),
                     match_status="extra_return" if role == "extra_return" else
                     ("retry_match" if kw in retry_q else ("returned" if kw in requested_as.get(kw, []) else "spelling_match")),
                     gl=gl, ref_month=ref, queried_at=a.queried_at, base_month=base, base_basis=basis,
                     base_estimated="yes" if estimated else "",
                     event_month_value="" if P == base or ev is None else ev, event_in_post="yes" if P == base else "no",
                     pre_from=shift(base, -3), pre_to=shift(base, -1), post_from=P, post_to=min(shift(P, 2), ref),
                     first_seen=first_seen(S[kw], ref), entry_month=entry_month(S[kw], ref) if role in ("combo", "product", "keyword") else "",
                     dup_of=dmap.get(kw, {}).get("rep") if dmap.get(kw, {}).get("rep") != kw else "",
                     label="estimate" if estimated else "actual_data", table_schema=SCHEMA)
            o["engine_note"] = ";".join(f"{metric}_{drv}_swing" for metric, drv, *_ in engine_note(o)) if gl == "kr" else ""
            ba_rows.append(o)
        for m in match:
            if m["match_status"] == "unreturned":
                ba_rows.append(dict(keyword=m["requested"], role=m["role"], requested_as=m["requested"], match_status="unreturned",
                                    retry_query=m.get("retry_query", ""), gl=gl, ref_month=ref, queried_at=a.queried_at,
                                    base_month=base, base_basis=basis, lift_status="na", yoy_status="na",
                                    missing_reason="unreturned", label="data_gap", table_schema=SCHEMA))
    write_csv(out / "before_after.csv", BA_COLS, ba_rows)
    rep = report_rows(ba_rows, a.lang, base, P, ref) if ba_rows else []
    with open(out / "report.csv", "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerows(rep)

    # ── monthly (long) ─────────────────────────────────────────────────────────────
    end = plan.get("campaign_end")
    lo = shift(ref, -35)
    mark_of = {}
    if base:
        mark_of.setdefault(base, []).append("event_start" + (f"_{day:02d}" if day else ""))
    for mk in marks:
        mark_of.setdefault(mk["month"], []).append(f"{mk['label']}" + (f"_{mk['day']:02d}" if mk.get("day") else ""))
    mon_rows = []
    for r in order:
        kw = r["keyword"]
        for m in months_range(lo, ref):
            if m not in S[kw]:
                continue
            wmark = ""
            if base:
                if shift(base, -3) <= m <= shift(base, -1):
                    wmark = "pre"
                elif P <= m <= shift(P, 2):
                    wmark = "post"
                elif m == base:
                    wmark = "event"
                elif shift(base, -15) <= m <= shift(base, -13):
                    wmark = "pre_ly"
                elif shift(P, -12) <= m <= shift(P, -10):
                    wmark = "post_ly"
            camp = "in_campaign" if base and end and base <= m <= end else ""
            v = S[kw].get(m)
            mon_rows.append(dict(keyword=kw, role=role_of[kw], month=m, total="" if v is None else v,
                                 gg="" if SG[kw].get(m) is None else SG[kw][m], nv="" if SN[kw].get(m) is None else SN[kw][m],
                                 missing_reason="no_total" if v is None else "", window=wmark, campaign=camp,
                                 event_mark=";".join(mark_of.get(m, [])),
                                 base_month=base or "", ref_month=ref, label="actual_data" if v is not None else "data_gap"))
    write_csv(out / "monthly.csv", ["keyword", "role", "month", "total", "gg", "nv", "missing_reason", "window", "campaign",
                                    "event_mark", "base_month", "ref_month", "label"], mon_rows)

    # ── spikes · month check ───────────────────────────────────────────────────────
    sp_rows = []
    for r in order:
        kw = r["keyword"]
        for h in spikes(S[kw], ref)[:5]:
            nr = h["next_ratio"]
            pattern = "" if nr == "" else ("one_month_spike" if nr < SPIKE_K else "sustained")
            sp_rows.append(dict(keyword=kw, role=role_of[kw], ref_month=ref, **h, pattern=pattern,
                                recent_12m="yes" if h["spike_month"] >= shift(ref, -11) else "no", label="actual_data"))
    write_csv(out / "spikes.csv", ["keyword", "role", "ref_month", "spike_month", "value", "median_prev12", "ratio", "next_value",
                                   "next_ratio", "pattern", "recent_12m", "label"], sp_rows)
    M = a.month or plan.get("month") or (base if mode == "spike" else None)
    mc_rows = []
    if M:
        for r in order:
            kw = r["keyword"]
            o = dict(keyword=kw, role=role_of[kw], ref_month=ref, **month_check(S[kw], M), label="actual_data")
            if gl == "kr":
                for suf, ser in (("gg", SG[kw]), ("nv", SN[kw])):
                    e = month_check(ser, M)
                    o[f"value_{suf}"], o[f"vs_prev3_{suf}"], o[f"vs_last_year_{suf}"] = e["value"], e["vs_prev3"], e["vs_last_year"]
            if M > ref:
                o["label"] = "data_gap"
            mc_rows.append(o)
    write_csv(out / "month_check.csv", ["keyword", "role", "ref_month", "month", "value", "vs_prev3", "prev3_avg", "vs_last_year",
                                        "last_year_value", "value_gg", "vs_prev3_gg", "vs_last_year_gg", "value_nv", "vs_prev3_nv",
                                        "vs_last_year_nv", "label"], mc_rows)
    write_csv(out / "matching.csv", ["requested", "role", "response_keyword", "match_status", "retry_query", "dup_of"], match)

    # ── summary ────────────────────────────────────────────────────────────────────
    q = a.queried_at
    lag = ""
    if q:
        lag = (int(q[:4]) * 12 + int(q[5:7])) - (int(ref[:4]) * 12 + int(ref[5:7]))
    post_status = ""
    if base:
        post_status = "complete" if n_post == 3 else (f"provisional_{n_post}of3" if n_post else "not_started")
    cnt = {}
    for m in match:
        cnt[m["match_status"]] = cnt.get(m["match_status"], 0) + 1
    cost = env.get("cost_detail") if env else None
    summary = {
        "schema": SCHEMA, "ref_month": ref, "queried_at": q, "lag_months": lag, "gl": gl, "mode": mode,
        "base_month": base or "", "base_day": day, "base_basis": basis, "base_estimated": estimated,
        "base_source": plan.get("base_source") or "", "base_straddle": bool(day and day > 1),
        "event_in_post": bool(base and P == base), "post_from": P or "", "post_to": min(shift(P, 2), ref) if P else "",
        "campaign_end": end or "", "post_status": post_status, "decision": decision,
        "event_marks": marks, "marks_in_post": marks_in_post,
        "category_reference": cat_kw or "", "match_counts": cnt, "collapsed_identical_rows": n_merged,
        "retry": {"done": bool(variants), "found": {m["requested"]: m["retry_query"] for m in match if m["match_status"] == "retry_match"}},
        "candidates": cand_rows, "month_check": M or "", "cost_detail": cost,
        "header": f"ref_month {ref} / queried_at {q} / lag {lag} month(s) · source ListeningMind keyword_info [actual_data]",
    }
    lines = reply_lines(a.lang, summary, base, P, ref, day, marks_in_post) if base else {"first_line": L10N[a.lang]["first_line"].format(ref=ref)}
    files = [p_.resolve() for p_ in (out / f for f in ("table.xlsx", "report.csv", "before_after.csv", "monthly.csv", "issues.csv",
                                                        "spikes.csv", "month_check.csv", "candidates.csv"))]
    summary["reply"] = lines
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")

    if a.xlsx:
        from xlsx_report import build
        notes = []
        if a.notes:
            notes = [x.strip().lstrip("-·• ").strip() for x in pathlib.Path(a.notes).read_text(encoding="utf-8").splitlines() if x.strip()]
        summary["header_local"] = L10N[a.lang]["header"].format(ref=ref, q=q, lag=lag)
        names = build(out / "table.xlsx", a.lang, summary, lines, ba_rows, rep, mon_rows, sp_rows, mc_rows, cand_rows, match,
                      L10N[a.lang]["roles"], notes)
        print("xlsx_sheets: " + " · ".join(names))

    print(summary["header"])
    print(f"match: " + " · ".join(f"{k} {v}" for k, v in sorted(cnt.items())))
    if cnt.get("unreturned") and not variants:
        print("retry_needed: some keywords came back unreturned — STEP 3.5: retry_variants.py plan, one more call, then rerun")
    if base:
        print(f"event_month {base}{'-%02d' % day if day else ''} ({basis}{', estimated' if estimated else ''}) · "
              f"pre {shift(base, -3)}~{shift(base, -1)} · " + ("" if P == base else f"event month {base} on its own · ")
              + f"post {P}~{min(shift(P, 2), ref)} · {post_status}")
    for mk in marks_in_post:
        print(f"multi_event: {mk} lies in the post window — one date's share cannot be split")
    if cand_rows:
        for c in sorted(cand_rows, key=lambda c: c["candidate_month"]):
            print(f"  candidate {c['candidate_month']} · {c['basis']} · {c['keyword']} · value {c['value']}")
    tail = {"ask_user": " — no date: ask the user for the start date once (show the candidate months as hints); the data is kept, no new call",
            "need_date": " — no date and nothing in the data dates it: give the monthly table and say the start date is needed",
            "not_judgeable": " — the post window has no month in the data yet: say this data cannot judge it yet (first_line + not_judgeable_line)"}
    print(f"decision: {decision}" + tail.get(decision, ""))
    for k in ("first_line", "table_title", "table_header_mark", "event_line", "estimated_line", "multi_event_line",
              "not_judgeable_line", "confirm_line"):
        if lines.get(k):
            print(f"{k}: {lines[k]}")
    if base:
        will_issues = (plan.get("issue") or {}).get("status") not in ("out_of_range", None)   # STEP 4 writes it next
        print("reply_files: " + " | ".join(str(f) for f in files if f.exists() or (f.name == "issues.csv" and will_issues)))
    print(f"→ {out}/before_after.csv · report.csv · monthly.csv · spikes.csv · month_check.csv · matching.csv · summary.json" + (" · table.xlsx" if a.xlsx else ""))
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
