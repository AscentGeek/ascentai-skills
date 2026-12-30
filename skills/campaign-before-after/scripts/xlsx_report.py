#!/usr/bin/env python3
"""xlsx_report.py · the customer workbook (table.xlsx) for lm-campaign-before-after (called by before_after.py --xlsx).

The 1.1.0 workbook lost a fair comparison (2026-12-30) against a no-skill answer asked to "put it in Excel": it had the
better evidence, but apart from the first sheet it was English code tables with no reading. So the workbook is written for
the customer, in the user's language (--lang ko|en|ja):

  1  Summary          title · data line · event date and basis · the months compared · provisional / estimated marks ·
                      3–5 conclusion lines (before/after, then after season and category) · engine note · implications
                      (code lines + the reply's own lines from --notes) · what this data cannot tell · when it is final
  2  Before/after     the report table (same as report.csv)
  3  Monthly trend    month × keyword with the window of each month, and a line chart of it
  4  Monthly data     every month per keyword with Google / Naver, missing reason, window, event mark — readable words
  5+ Spike months · One-month check · Candidate months · Keyword matching · Info (only the ones that have rows)

Internal values (gate, judge_basis, status codes, 4-decimal ratios, table schema names) stay in the CSV files, not here.
Every sentence is built from the numbers the script computed; the reply's own sentences come in only through --notes.
"""
import json

from xlsx_lite import write_xlsx


def shift(m, n):
    y, mo = int(m[:4]), int(m[5:7])
    t = y * 12 + mo - 1 + n
    return f"{t // 12}-{t % 12 + 1:02d}"


def months_range(lo, hi):
    out, m = [], lo
    while m <= hi:
        out.append(m)
        m = shift(m, 1)
    return out


def pct(v):
    return "" if v in ("", None) else f"{float(v) * 100:+.1f}%".replace("-", "−")


def pp(v):
    return "" if v in ("", None) else f"{float(v):+.1f}%p".replace("-", "−")


def num(v):
    return "" if v in ("", None) else f"{round(float(v)):,}"


ENGINE_GAP = 0.30    # |Google − Naver| change at or above this, with the total pulled ≥ 15%p off the steadier engine [assumption]
ENGINE_PULL = 0.15


def engine_note(r):
    """Which engine pulled the total: [(metric, engine, total, gg, nv)] for lift and post_yoy (Korea only)."""
    out = []
    for metric, tot, gg, nv in (("lift", r.get("lift"), r.get("lift_gg"), r.get("lift_nv")),
                                ("post_yoy", r.get("post_yoy"), r.get("post_yoy_gg"), r.get("post_yoy_nv"))):
        if "" in (tot, gg, nv) or None in (tot, gg, nv):
            continue
        tot, gg, nv = float(tot), float(gg), float(nv)
        if abs(gg - nv) < ENGINE_GAP:
            continue
        driver, steady = ("gg", nv) if abs(gg) > abs(nv) else ("nv", gg)
        if abs(tot - steady) >= ENGINE_PULL:
            out.append((metric, driver, tot, gg, nv))
    return out


T = {
    "ko": {
        "sheets": ["요약", "전후 표", "월별 추이", "월별 원자료", "급변 달", "한 달 점검", "후보 달", "키워드 매칭", "정보"],
        "sec": {"title": "제목", "data": "데이터", "event": "사건 날짜", "months": "비교한 달", "marks": "표시", "concl": "결론",
                "engine": "엔진 주의", "impl": "시사점", "cannot": "이 데이터로 알 수 없는 것", "final": "확정 시점"},
        "basis": {"input": "입력한 날짜", "web_found": "웹에서 찾은 날짜", "user_confirmed": "사용자 확인", "combo_entry": "데이터로 추정",
                  "spike": "데이터로 추정(급변 달)", "recent_rise": "최근 가장 많이 오른 달"},
        "months": "전 {a}~{b} · 사건 시작월 {m}{sep} · 후 {post}{prov} · 작년 같은 달 {ly} · 예년 같은 구간 {p1}·{p2}년 {pa}~{pb} → {pc}",
        "sep_on": "(전·후 어디에도 넣지 않음)", "sep_off": "(1일 시작이라 후에 넣음)",
        "prov": " (잠정 {n}/3개월)", "none": "없음 — 후 3개월이 모두 찬 확정치",
        "l_main": "{kw}: 전 3개월 평균 {pre} → 후 평균 {post}, 전후 {lift} · 작년 같은 달 대비 {yoy}.",
        "l_main_gate": "{kw}: 전 3개월 평균 {pre} → 후 평균 {post} (기준이 작아 비율은 내지 않음).",
        "l_past": "같은 달들이 1·2년 전에는 {p1} · {p2} 움직였다. 이 계절 몫을 빼면 {lvp}.",
        "l_cat": "카테고리 «{cat}» 전후 {clift} · «{kw}» 카테고리 대비 {ex}.",
        "l_comp": "경쟁사 {items}.",
        "l_comp_item": "«{kw}» {lift}(카테고리 대비 {ex})",
        "v_up": "판단: {basis} 변화를 빼고도 {kw} 검색은 더 늘었다.",
        "v_down": "판단: {basis} 변화를 빼고도 {kw} 검색은 더 줄었다.",
        "v_flat": "판단: {basis} 변화를 빼면 {kw} 검색의 뚜렷한 변화로 보기 어렵다.",
        "vb": {"both": "계절·카테고리", "a": "계절", "b": "카테고리"},
        "v_mixed": "판단: 기준에 따라 엇갈린다 — 계절을 빼면 {a}, 카테고리와 견주면 {b}.",
        "eng": "«{kw}»의 {metric} {tot}는 {drv} 급변({dv})이 끈 값이다. {other}만 보면 {steady}.",
        "metric": {"lift": "전후 변화", "post_yoy": "작년 같은 달 대비"}, "eng_name": {"gg": "구글", "nv": "네이버"},
        "i_prov": "후 3개월 중 {n}개월만 들어와 결론이 바뀔 수 있다 — 확정치로 보고하지 않는다.",
        "i_est": "사건 시작월이 데이터로 추정한 달이다 — 실제 날짜를 받아 다시 계산하기 전에는 보고서에 쓰지 않는다.",
        "i_top": "가장 크게 오른 검색어는 «{kw}»({lift}) — 브랜드 단독보다 이 검색어로 반응을 보고하는 편이 선명하다.",
        "i_new": "새로 검색되기 시작한 말: {items} — 규모는 작아 비율은 내지 않았다.",
        "i_season": "이 시기에는 해마다 같은 방향으로 움직인다 — 단순 전후 변화보다 «예년 같은 구간 대비» 숫자를 쓴다.",
        "i_engine": "합계 변화가 한 엔진의 급변에 끌렸다 — 엔진별 숫자를 함께 적는다.",
        "i_notes": "답에서 옮긴 문장",
        "i_lead": "보고서에는 «{name}» 숫자({val})를 앞세운다.",
        "lead": {"lift": "전후 변화", "post_yoy": "작년 같은 달 대비", "lift_vs_past_years": "예년 같은 구간 대비"},
        "cannot": ["검색량은 월 단위라 한 달 안의 변화(시작 전후 며칠·몇 주)는 나눌 수 없다.",
                   "검색은 관심 신호이지 매출·구매가 아니다. 원인은 이 데이터로 확인되지 않는다."],
        "monthly_head": ["월", "구간"], "win": {"pre": "전", "event": "사건 시작월", "post": "후", "pre_ly": "작년 전", "post_ly": "작년 후", "": ""},
        "raw_head": ["키워드", "역할", "월", "합계", "구글", "네이버", "결측", "구간", "캠페인 기간", "사건 표시", "라벨"],
        "miss": {"no_total": "합계 없음(수집 안 된 달 — 0이 아님)", "": ""}, "camp": {"in_campaign": "캠페인 중", "": ""},
        "label": {"actual_data": "[실제 데이터]", "data_gap": "[데이터 공백]", "estimate": "[추정]", "": ""},
        "spk_head": ["키워드", "역할", "급변 달", "값", "직전 12개월 중앙값", "배율", "다음 달 값", "다음 달 모양", "최근 12개월"],
        "pattern": {"one_month_spike": "한 달 뒤 돌아감", "sustained": "이어짐", "": ""}, "yesno": {"yes": "예", "no": "아니오", "": ""},
        "mc_head": ["키워드", "역할", "월", "값", "직전 3개월 평균 대비", "직전 3개월 평균", "작년 같은 달 대비", "작년 같은 달 값",
                    "네이버 값", "네이버 직전 3개월 대비", "네이버 작년 같은 달 대비"],
        "cand_head": ["키워드", "역할", "후보 달", "근거", "처음 잡힌 달", "값"], "cand_basis": {"combo_entry": "조합어 첫 등장", "spike": "급변 달"},
        "match_head": ["요청한 키워드", "역할", "응답 키워드", "매칭", "다른 표기", "같은 수치"],
        "match": {"returned": "반환", "spelling_match": "표기만 다름", "retry_match": "다른 표기로 찾음", "extra_return": "요청 안 했는데 옴",
                  "unreturned": "미반환(0건이 아님)"},
        "info_head": ["항목", "값"],
        "info": {"ref_month": "데이터 기준월", "queried_at": "조회일", "lag_months": "지연(개월)", "gl": "시장", "base_month": "사건 시작월",
                 "base_basis": "날짜 근거", "base_source": "날짜 출처", "post_from": "후 구간 시작", "post_to": "후 구간 끝",
                 "post_status": "후 구간 상태", "category_reference": "기준 카테고리", "cost": "이 답의 조회 비용(Lima)"},
        "post_status": {"complete": "확정(3/3)", "provisional_1of3": "잠정(1/3)", "provisional_2of3": "잠정(2/3)", "not_started": "후 달 없음"},
        "chart": "월별 검색량 (구간: 전 · 사건 시작월 · 후)",
    },
    "en": {
        "sheets": ["Summary", "Before-after", "Monthly trend", "Monthly data", "Spike months", "One-month check", "Candidate months",
                   "Keyword matching", "Info"],
        "sec": {"title": "Title", "data": "Data", "event": "Event date", "months": "Months compared", "marks": "Marks", "concl": "Conclusion",
                "engine": "Engine note", "impl": "Implications", "cannot": "What this data cannot tell", "final": "When final"},
        "basis": {"input": "given", "web_found": "found on the web", "user_confirmed": "confirmed by the user", "combo_entry": "estimated from the data",
                  "spike": "estimated from the data (spike month)", "recent_rise": "the recent month that rose most"},
        "months": "pre {a}–{b} · event month {m}{sep} · post {post}{prov} · same months last year {ly} · past years {p1}·{p2} {pa}–{pb} → {pc}",
        "sep_on": " (in neither window)", "sep_off": " (started on the 1st, counted as post)",
        "prov": " (provisional {n}/3 months)", "none": "none — the post window is complete",
        "l_main": "{kw}: pre 3-month avg {pre} → post avg {post}, change {lift} · vs same months last year {yoy}.",
        "l_main_gate": "{kw}: pre 3-month avg {pre} → post avg {post} (base too small for a ratio).",
        "l_past": "The same months moved {p1} and {p2} one and two years earlier; without that season it is {lvp}.",
        "l_cat": "Category «{cat}» changed {clift}; {kw} was {ex} against it.",
        "l_comp": "Competitors: {items}.",
        "l_comp_item": "«{kw}» {lift} ({ex} vs category)",
        "v_up": "Reading: after {basis}, searches for {kw} rose.",
        "v_down": "Reading: after {basis}, searches for {kw} fell.",
        "v_flat": "Reading: after {basis}, no clear change for {kw}.",
        "vb": {"both": "season and category", "a": "season", "b": "category"},
        "v_mixed": "Reading: mixed — {a} after the season, {b} against the category.",
        "eng": "«{kw}» {metric} {tot} was pulled by a {drv} swing ({dv}). {other} alone: {steady}.",
        "metric": {"lift": "change", "post_yoy": "vs same months last year"}, "eng_name": {"gg": "Google", "nv": "Naver"},
        "i_prov": "Only {n} of the 3 post months are in — do not report it as final.",
        "i_est": "The event month is estimated from the data — recompute with the real date before reporting.",
        "i_top": "The keyword that rose most is «{kw}» ({lift}) — it shows the response more clearly than the brand alone.",
        "i_new": "New searches: {items} — too small for a ratio.",
        "i_season": "These months move the same way every year — use «vs same windows in past years», not the plain change.",
        "i_engine": "One engine's swing pulled the total — give the per-engine numbers too.",
        "i_notes": "From the reply",
        "i_lead": "In a report, lead with «{name}» ({val}).",
        "lead": {"lift": "change", "post_yoy": "vs same months last year", "lift_vs_past_years": "vs same windows in past years"},
        "cannot": ["Search volume is monthly: changes inside a month (the days or weeks around the start) cannot be separated.",
                   "Search is interest, not sales. This data does not confirm a cause."],
        "monthly_head": ["Month", "Window"], "win": {"pre": "pre", "event": "event month", "post": "post", "pre_ly": "pre (last year)",
                                                    "post_ly": "post (last year)", "": ""},
        "raw_head": ["Keyword", "Role", "Month", "Total", "Google", "Naver", "Missing", "Window", "Campaign", "Event mark", "Label"],
        "miss": {"no_total": "no total (month not collected — not 0)", "": ""}, "camp": {"in_campaign": "in campaign", "": ""},
        "label": {"actual_data": "[actual data]", "data_gap": "[data gap]", "estimate": "[estimate]", "": ""},
        "spk_head": ["Keyword", "Role", "Spike month", "Value", "Median of previous 12", "Ratio", "Next month", "After", "Last 12 months"],
        "pattern": {"one_month_spike": "back next month", "sustained": "sustained", "": ""}, "yesno": {"yes": "yes", "no": "no", "": ""},
        "mc_head": ["Keyword", "Role", "Month", "Value", "vs previous 3-month avg", "Previous 3-month avg", "vs same month last year",
                    "Same month last year", "Naver value", "Naver vs previous 3", "Naver vs last year"],
        "cand_head": ["Keyword", "Role", "Candidate month", "Basis", "First seen", "Value"],
        "cand_basis": {"combo_entry": "combo first appearance", "spike": "spike month"},
        "match_head": ["Requested", "Role", "Response keyword", "Match", "Other spelling", "Same series as"],
        "match": {"returned": "returned", "spelling_match": "spacing differs", "retry_match": "found under another spelling",
                  "extra_return": "returned, not requested", "unreturned": "unreturned (not 0)"},
        "info_head": ["Item", "Value"],
        "info": {"ref_month": "Ref month", "queried_at": "Queried", "lag_months": "Lag (months)", "gl": "Market", "base_month": "Event month",
                 "base_basis": "Date basis", "base_source": "Date source", "post_from": "Post from", "post_to": "Post to",
                 "post_status": "Post window", "category_reference": "Category baseline", "cost": "Cost of this answer (Lima)"},
        "post_status": {"complete": "final (3/3)", "provisional_1of3": "provisional (1/3)", "provisional_2of3": "provisional (2/3)",
                        "not_started": "no post month"},
        "chart": "Monthly search volume (windows: pre · event month · post)",
    },
    "ja": {
        "sheets": ["要約", "前後表", "月別推移", "月別データ", "急変月", "単月チェック", "候補月", "キーワード照合", "情報"],
        "sec": {"title": "タイトル", "data": "データ", "event": "施策の日付", "months": "比較した月", "marks": "表示", "concl": "結論",
                "engine": "エンジン注意", "impl": "示唆", "cannot": "このデータでわからないこと", "final": "確定の時期"},
        "basis": {"input": "入力された日付", "web_found": "Webで確認した日付", "user_confirmed": "ユーザー確認", "combo_entry": "データから推定",
                  "spike": "データから推定（急変月）", "recent_rise": "直近で最も伸びた月"},
        "months": "前 {a}〜{b} · 開始月 {m}{sep} · 後 {post}{prov} · 前年同月 {ly} · 例年の同じ区間 {p1}・{p2}年 {pa}〜{pb} → {pc}",
        "sep_on": "（前後どちらにも入れない）", "sep_off": "（1日開始のため後に含める）",
        "prov": "（暫定 {n}/3か月）", "none": "なし — 後3か月がそろった確定値",
        "l_main": "{kw}：前3か月平均 {pre} → 後の平均 {post}、前後 {lift}・前年同月比 {yoy}。",
        "l_main_gate": "{kw}：前3か月平均 {pre} → 後の平均 {post}（基数が小さく比率は出さない）。",
        "l_past": "同じ月は1・2年前に {p1}・{p2} 動いた。この季節分を除くと {lvp}。",
        "l_cat": "カテゴリ「{cat}」は前後 {clift}。{kw} はカテゴリより {ex}。",
        "l_comp": "競合 {items}。",
        "l_comp_item": "「{kw}」{lift}（カテゴリとの差 {ex}）",
        "v_up": "判断：{basis}の変化を除いても {kw} の検索は増えた。",
        "v_down": "判断：{basis}の変化を除いても {kw} の検索は減った。",
        "v_flat": "判断：{basis}の変化を除くと {kw} の検索にはっきりした変化は見られない。",
        "vb": {"both": "季節・カテゴリ", "a": "季節", "b": "カテゴリ"},
        "v_mixed": "判断：基準によって分かれる — 季節を除くと {a}、カテゴリと比べると {b}。",
        "eng": "「{kw}」の{metric} {tot} は {drv} の急変（{dv}）に引っぱられた値。{other}だけなら {steady}。",
        "metric": {"lift": "前後の変化", "post_yoy": "前年同月比"}, "eng_name": {"gg": "Google", "nv": "Naver"},
        "i_prov": "後3か月のうち{n}か月分のみ — 確定値として報告しない。",
        "i_est": "開始月はデータから推定した月 — 実際の日付で再計算するまで報告に使わない。",
        "i_top": "最も伸びた検索語は「{kw}」（{lift}）— ブランド単独より反応がはっきり見える。",
        "i_new": "新しく検索され始めた語：{items} — 規模が小さく比率は出さない。",
        "i_season": "この時期は毎年同じ方向に動く — 単純な前後比ではなく「例年の同じ区間との差」を使う。",
        "i_engine": "合計の変化が一方のエンジンの急変に引っぱられた — エンジン別の数字も併記する。",
        "i_notes": "回答からの文",
        "i_lead": "報告では「{name}」の数字（{val}）を先に示す。",
        "lead": {"lift": "前後の変化", "post_yoy": "前年同月比", "lift_vs_past_years": "例年の同じ区間との差"},
        "cannot": ["検索数は月単位のため、月内の変化（開始前後の数日・数週）は分けられない。",
                   "検索は関心のシグナルであり売上・購入ではない。原因はこのデータでは確認できない。"],
        "monthly_head": ["月", "区間"], "win": {"pre": "前", "event": "開始月", "post": "後", "pre_ly": "前年の前", "post_ly": "前年の後", "": ""},
        "raw_head": ["キーワード", "役割", "月", "合計", "Google", "Naver", "欠落", "区間", "施策期間", "施策の印", "ラベル"],
        "miss": {"no_total": "合計なし（未収集月 — 0ではない）", "": ""}, "camp": {"in_campaign": "施策中", "": ""},
        "label": {"actual_data": "[実データ]", "data_gap": "[データ欠落]", "estimate": "[推定]", "": ""},
        "spk_head": ["キーワード", "役割", "急変月", "値", "直前12か月の中央値", "倍率", "翌月の値", "その後", "直近12か月"],
        "pattern": {"one_month_spike": "翌月に戻る", "sustained": "継続", "": ""}, "yesno": {"yes": "はい", "no": "いいえ", "": ""},
        "mc_head": ["キーワード", "役割", "月", "値", "直前3か月平均比", "直前3か月平均", "前年同月比", "前年同月の値",
                    "Naverの値", "Naver 直前3か月比", "Naver 前年同月比"],
        "cand_head": ["キーワード", "役割", "候補月", "根拠", "初出月", "値"], "cand_basis": {"combo_entry": "組合せ語の初出", "spike": "急変月"},
        "match_head": ["依頼したキーワード", "役割", "応答キーワード", "照合", "別表記", "同じ数値"],
        "match": {"returned": "返却", "spelling_match": "表記違いのみ", "retry_match": "別表記で取得", "extra_return": "依頼外で返却",
                  "unreturned": "未返却（0ではない）"},
        "info_head": ["項目", "値"],
        "info": {"ref_month": "データ基準月", "queried_at": "照会日", "lag_months": "遅れ（か月）", "gl": "市場", "base_month": "開始月",
                 "base_basis": "日付の根拠", "base_source": "日付の出典", "post_from": "後の区間の開始", "post_to": "後の区間の終わり",
                 "post_status": "後の区間", "category_reference": "基準カテゴリ", "cost": "この回答の照会費用（Lima）"},
        "post_status": {"complete": "確定（3/3）", "provisional_1of3": "暫定（1/3）", "provisional_2of3": "暫定（2/3）", "not_started": "後の月なし"},
        "chart": "月別検索数（区間：前・開始月・後）",
    },
}
ROLE_ORDER = ("brand", "product", "combo", "keyword", "brand_category")


def _focal(ba):
    for role in ROLE_ORDER:
        for r in ba:
            if r.get("role") == role and r.get("lift_status") == "ok" and not r.get("dup_of"):
                return r
    return next((r for r in ba if r.get("role") in ROLE_ORDER and r.get("match_status") != "unreturned"), None)


def summary_rows(lang, s, ba, roles_l10n, lines, notes):
    L = T[lang]
    sec = L["sec"]
    rows = [[sec["title"], lines.get("table_title", "")], [sec["data"], s.get("header_local") or s.get("header", "")]]
    base, P, ref = s.get("base_month"), s.get("post_from"), s.get("ref_month")
    if base:
        ev = base + (f"-{s['base_day']:02d}" if s.get("base_day") else "")
        basis = L["basis"].get(s.get("base_basis"), s.get("base_basis", ""))
        rows.append([sec["event"], f"{ev} · {basis}" + (f" · {s['base_source']}" if s.get("base_source") else "")])
        n = len([m for m in months_range(P, shift(P, 2)) if m <= ref])
        d = shift(P, n - 1) if n else P
        mm = (lambda m: f"{int(m[5:])}월") if lang == "ko" else (lambda m: m[5:])
        span = lambda x, y: x if x == y else f"{x}~{y}"
        rows.append([sec["months"], L["months"].format(
            a=shift(base, -3), b=shift(base, -1), m=base, sep=L["sep_on"] if P != base else L["sep_off"], post=span(P, d),
            prov=L["prov"].format(n=n) if 0 < n < 3 else "", ly=span(shift(P, -12), shift(d, -12)),
            p1=shift(base, -12)[:4], p2=shift(base, -24)[:4], pa=mm(shift(base, -3)), pb=mm(shift(base, -1)),
            pc=span(mm(P), mm(d)))])
        rows.append([sec["marks"], lines.get("table_header_mark") or L["none"]])
        for k in ("event_line", "estimated_line", "multi_event_line"):
            if lines.get(k):
                rows.append(["", lines[k]])
    # conclusions
    concl = []
    f = _focal(ba)
    cat = next((r for r in ba if r.get("role") == "category" and r.get("lift_status") == "ok"), None)
    if f:
        if f.get("lift_status") == "ok":
            concl.append(L["l_main"].format(kw=f["keyword"], pre=num(f.get("pre_avg")), post=num(f.get("post_avg")),
                                            lift=pct(f.get("lift")), yoy=pct(f.get("post_yoy")) or "—"))
        else:
            concl.append(L["l_main_gate"].format(kw=f["keyword"], pre=num(f.get("pre_avg")), post=num(f.get("post_avg"))))
        if f.get("lift_vs_past_pp") not in ("", None):
            concl.append(L["l_past"].format(p1=pct(f.get("prev_year_lift")) or "—", p2=pct(f.get("prev2_year_lift")) or "—",
                                            lvp=pp(f.get("lift_vs_past_pp"))))
        if cat and f is not cat and f.get("excess_vs_category_pp") not in ("", None):
            concl.append(L["l_cat"].format(cat=cat["keyword"], clift=pct(cat.get("lift")), kw=f["keyword"], ex=pp(f.get("excess_vs_category_pp"))))
        comps = [r for r in ba if r.get("role") == "competitor" and r.get("lift_status") == "ok"]
        if comps:
            concl.append(L["l_comp"].format(items=", ".join(
                L["l_comp_item"].format(kw=r["keyword"], lift=pct(r.get("lift")), ex=pp(r.get("excess_vs_category_pp")) or "—") for r in comps)))
        a = f.get("lift_vs_past_pp")
        a = float(a) if a not in ("", None) else (float(f["post_yoy"]) * 100 if f.get("post_yoy") not in ("", None) else None)
        b = f.get("excess_vs_category_pp")
        b = float(b) if b not in ("", None) else None
        vals = [v for v in (a, b) if v is not None]
        vb = L["vb"]["both" if a is not None and b is not None else ("a" if a is not None else "b")]
        if vals:
            if all(v > 5 for v in vals):
                concl.append(L["v_up"].format(kw=f["keyword"], basis=vb))
            elif all(v < -5 for v in vals):
                concl.append(L["v_down"].format(kw=f["keyword"], basis=vb))
            elif all(abs(v) <= 5 for v in vals):
                concl.append(L["v_flat"].format(kw=f["keyword"], basis=vb))
            else:
                concl.append(L["v_mixed"].format(a=pp(a) if a is not None else "—", b=pp(b) if b is not None else "—"))
    for i, c in enumerate(concl[:5]):
        rows.append([sec["concl"] if i == 0 else "", c])
    # engine note
    eng = []
    for r in ba:
        for metric, drv, tot, gg, nv in engine_note(r):
            oth = "nv" if drv == "gg" else "gg"
            eng.append(L["eng"].format(kw=r["keyword"], metric=L["metric"][metric], tot=pct(tot), drv=L["eng_name"][drv],
                                       dv=pct(gg if drv == "gg" else nv), other=L["eng_name"][oth], steady=pct(nv if drv == "gg" else gg)))
    for i, e in enumerate(eng):
        rows.append([sec["engine"] if i == 0 else "", e])
    # implications
    impl = []
    n_post = len([m for m in months_range(P, shift(P, 2)) if m <= ref]) if base else 0
    if 0 < n_post < 3:
        impl.append(L["i_prov"].format(n=n_post))
    if s.get("base_estimated"):
        impl.append(L["i_est"])
    if f and f.get("judge_basis") == "lift_vs_past_years":
        impl.append(L["i_season"])
    oks = [r for r in ba if r.get("lift_status") == "ok" and r.get("role") in ROLE_ORDER and not r.get("dup_of")]
    if oks and f:
        top = max(oks, key=lambda r: float(r["lift"]))
        if top is not f and float(top["lift"]) > float(f.get("lift") or 0) + 0.2:
            impl.append(L["i_top"].format(kw=top["keyword"], lift=pct(top["lift"])))
    new = [r["keyword"] for r in ba if r.get("lift_status") == "new_entry"]
    if new:
        impl.append(L["i_new"].format(items=", ".join(f"«{k}»" for k in new)))
    if eng:
        impl.append(L["i_engine"])
    if f and f.get("judge_basis") in L["lead"]:
        jb = f["judge_basis"]
        val = pp(f.get("lift_vs_past_pp")) if jb == "lift_vs_past_years" else pct(f.get("post_yoy" if jb == "post_yoy" else "lift"))
        impl.append(L["i_lead"].format(name=L["lead"][jb], val=val))
    for i, x in enumerate(impl):
        rows.append([sec["impl"] if i == 0 else "", x])
    for i, x in enumerate(notes):
        rows.append([L["i_notes"] if i == 0 else "", x])
    cannot = list(L["cannot"]) + ([lines["multi_event_line"]] if lines.get("multi_event_line") else [])
    for i, x in enumerate(cannot):
        rows.append([sec["cannot"] if i == 0 else "", x])
    if lines.get("confirm_line"):
        rows.append([sec["final"], lines["confirm_line"]])
    return rows


def build(path, lang, summary, lines, ba_rows, report, mon_rows, sp_rows, mc_rows, cand_rows, match, roles_l10n, notes=()):
    L = T[lang]
    tr = lambda d, v: d.get(v, v)
    role = lambda v: roles_l10n.get(v, v)
    sheets, widths, charts = [], {}, {}
    sheets.append((L["sheets"][0], summary_rows(lang, summary, ba_rows, roles_l10n, lines, list(notes))))
    widths[0] = [16, 120]
    if report:
        sheets.append((L["sheets"][1], report))
        widths[len(sheets) - 1] = [22, 16] + [16] * (len(report[0]) - 3) + [40]
    # monthly trend (wide) + chart
    ref = summary.get("ref_month")
    base, P = summary.get("base_month"), summary.get("post_from")
    shown = [r for r in ba_rows if r.get("match_status") != "unreturned" and not r.get("dup_of")
             and r.get("role") != "extra_return"][:6]
    if mon_rows and ref:
        kws = [r["keyword"] for r in shown] or list(dict.fromkeys(m["keyword"] for m in mon_rows))[:6]
        lo = min(shift(ref, -23), shift(base, -15)) if base else shift(ref, -23)
        val = {(m["keyword"], m["month"]): m for m in mon_rows}
        head = L["monthly_head"] + kws
        rows = [head]
        for m in months_range(lo, ref):
            w = ""
            for k in kws:
                if (k, m) in val:
                    w = val[(k, m)].get("window", "")
                    break
            rows.append([m, L["win"].get(w, w)] + [("" if (k, m) not in val or val[(k, m)]["total"] == "" else int(float(val[(k, m)]["total"])))
                                                   for k in kws])
        sheets.append((L["sheets"][2], rows))
        si = len(sheets) - 1
        widths[si] = [10, 12] + [14] * len(kws)
        n = len(rows)
        # lines only for keywords with a computed change (small, gated ones flatten the scale); all stay in the table
        big = {r["keyword"] for r in shown if r.get("lift_status") == "ok"} or set(kws)
        charts[si] = {"title": L["chart"], "cat": (0, 2, n), "series": [(k, 2 + i, 2, n) for i, k in enumerate(kws) if k in big],
                      "anchor": (len(head) + 1, 1, len(head) + 13, 24)}
    if mon_rows:
        rows = [L["raw_head"]] + [[m["keyword"], role(m["role"]), m["month"], m["total"], m["gg"], m["nv"], tr(L["miss"], m["missing_reason"]),
                                   L["win"].get(m["window"], m["window"]), tr(L["camp"], m["campaign"]), m.get("event_mark", ""),
                                   tr(L["label"], m["label"])] for m in mon_rows]
        sheets.append((L["sheets"][3], rows))
        widths[len(sheets) - 1] = [20, 14, 9, 10, 10, 10, 26, 10, 10, 16, 14]
    if sp_rows:
        sheets.append((L["sheets"][4], [L["spk_head"]] + [[r["keyword"], role(r["role"]), r["spike_month"], r["value"], r["median_prev12"],
                                                            f"{r['ratio']}×", r["next_value"], tr(L["pattern"], r["pattern"]),
                                                            tr(L["yesno"], r["recent_12m"])] for r in sp_rows]))
    if mc_rows:
        sheets.append((L["sheets"][5], [L["mc_head"]] + [[r["keyword"], role(r["role"]), r["month"], r["value"], pct(r["vs_prev3"]), r["prev3_avg"],
                                                           pct(r["vs_last_year"]), r["last_year_value"], r.get("value_nv", ""),
                                                           pct(r.get("vs_prev3_nv", "")), pct(r.get("vs_last_year_nv", ""))] for r in mc_rows]))
    if cand_rows:
        sheets.append((L["sheets"][6], [L["cand_head"]] + [[r["keyword"], role(r["role"]), r["candidate_month"], tr(L["cand_basis"], r["basis"]),
                                                             r["first_seen"], r["value"]] for r in cand_rows]))
    sheets.append((L["sheets"][7], [L["match_head"]] + [[m["requested"], role(m["role"]), m["response_keyword"], tr(L["match"], m["match_status"]),
                                                         m.get("retry_query", ""), m.get("dup_of", "")] for m in match]))
    info = [L["info_head"]]
    for k, lab in L["info"].items():
        if k == "cost":
            c = (summary.get("cost_detail") or {}).get("total_cost")
            v = "" if c is None else c
        elif k == "base_basis":
            v = L["basis"].get(summary.get(k), summary.get(k, ""))
        elif k == "post_status":
            v = L["post_status"].get(summary.get(k), summary.get(k, ""))
        else:
            v = summary.get(k, "")
        if v not in ("", None):
            info.append([lab, v if not isinstance(v, (dict, list)) else json.dumps(v, ensure_ascii=False)])
    sheets.append((L["sheets"][8], info))
    widths[len(sheets) - 1] = [22, 60]
    write_xlsx(path, sheets, widths=widths, charts=charts, nofreeze=(0,))
    return [n for n, _ in sheets]
