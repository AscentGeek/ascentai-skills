#!/usr/bin/env python3
"""issue_filter.py · trend_finder pages around the base month, and the relevance filter (SKILL.md STEP 5).

trend_finder looks back N days from today and, by default, returns the top N issues by score — spread over the whole year,
so the base month is barely covered (measured 2026-12-28: 1 of 30 issues in the target month). Sorted by date, ascending,
with the window starting one month before the base month, issues come in time order from that month; the next page is the
same call with period_days shortened to the last recorded day — or to the first day of the next window month (base, then
base+1) when a busy seed has not reached it yet, and never the same start twice. So: up to 3 pages, sort=date, order=asc,
limit=100.

    python3 issue_filter.py page --plan plan.json -o params_tf_1.json                 # page 1 · exit 3 = out of range, no call
    python3 issue_filter.py page --plan plan.json --after tf_1.json -o params_tf_2.json   # exit 10 = no next page needed
    python3 issue_filter.py filter tf_1.json [tf_2.json …] --plan plan.json -o issues.csv

Relevance (column `relevance`, English codes):
  brand_related   the brand appears as a whole word in the issue keyword or a key phrase, AND a context word is there too
                  (category · event · product words from the plan, or a business word: ad, campaign, collaboration, launch,
                  sales, stock …), or the issue category is a company category
  mention_only    the brand appears as a whole word but nothing ties it to the brand (often a person or another thing with the
                  same name, or a passing mention)
  partial_match   the brand only appears inside a longer word (e.g. part of another name) — not the brand
  unrelated       the brand does not appear
Timing (column `timing`): in_window = recorded between the first day of base-1 and the last day of base+1; else outside_window.
Follow-up runs (plan from follow_up.py): the window is the months after the last ref month up to today (`window_from`), 1 page.
Issues are always an estimate: "an issue at the same time", never "the cause".
"""
import argparse, csv, datetime as dt, json, pathlib, re, sys, unicodedata

ISSUE_INDEX_START = dt.date(2025, 5, 26)
MAX_PERIOD_DAYS = 365
LIMIT = 100

BUSINESS = ["광고", "모델", "앰버서더", "캠페인", "콜라보", "협업", "출시", "신제품", "리뉴얼", "재출시", "런칭", "론칭",
            "매출", "매각", "인수", "주가", "영업이익", "실적", "팝업", "리콜", "단종",
            "広告", "キャンペーン", "コラボ", "発売", "新商品", "新製品", "アンバサダー", "売上", "株価", "買収", "リニューアル",
            "ad", "ads", "advert", "commercial", "campaign", "collab", "collaboration", "launch", "launches", "ambassador",
            "sales", "revenue", "stock", "shares", "acquisition", "acquires", "recall", "relaunch"]
COMPANY_CATEGORY = ("기업", "企業", "business", "company")
PARTICLES = ("이", "가", "은", "는", "을", "를", "의", "와", "과", "도", "에", "에서", "로", "으로", "만", "이랑", "랑")


def norm(s):
    return unicodedata.normalize("NFKC", str(s or "")).lower()


def canon(s):
    return re.sub(r"\s+", "", norm(s))


def shift(m, n):
    y, mo = int(m[:4]), int(m[5:7])
    t = y * 12 + mo - 1 + n
    return f"{t // 12}-{t % 12 + 1:02d}"


def first_day(m):
    return dt.date(int(m[:4]), int(m[5:7]), 1)


def last_day(m):
    return first_day(shift(m, 1)) - dt.timedelta(days=1)


def load_items(path):
    obj = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict) and isinstance(obj.get("data"), list):
        return obj["data"]
    sys.exit(f"{path}: not a trend_finder response (no data array)")


def tokens(text):
    return [t for t in re.split(r"[\s,./·|:;!?()\[\]\"'“”‘’<>]+", norm(text)) if t]


def has_word(phrase, forms):
    """True if one of `forms` (already token lists) appears as whole tokens in phrase (a particle may follow)."""
    toks = tokens(phrase)
    if canon(phrase) in {canon(" ".join(f)) for f in forms}:
        return True
    for f in forms:
        n = len(f)
        for i in range(len(toks) - n + 1):
            seg = toks[i:i + n]
            if seg[:-1] == f[:-1] and (seg[-1] == f[-1] or (seg[-1].startswith(f[-1]) and seg[-1][len(f[-1]):] in PARTICLES)):
                return True
    return False


def context_hit(phrases, ctx_words):
    """First context word found as a whole word (a particle may follow) in the issue keyword or a key phrase."""
    forms = [(w, tokens(w)) for w in ctx_words if tokens(w)]
    for p in phrases:
        for w, f in forms:
            if has_word(p, [f]):
                return w
    return ""


def classify(item, brand_forms, brand_canons, ctx_words):
    kw = item.get("keyword") or ""
    kps = [p for p in (item.get("key_phrase") or []) if isinstance(p, str)]
    summ = [s for s in (item.get("summary") or []) if isinstance(s, str)]
    head = [kw] + kps
    if any(has_word(p, brand_forms) for p in head):
        cat = norm(item.get("category"))
        ctx = context_hit(head, ctx_words)
        if not ctx and cat.startswith(COMPANY_CATEGORY):
            ctx = f"category:{item.get('category')}"
        where = "keyword" if has_word(kw, brand_forms) else "key_phrase"
        return ("brand_related" if ctx else "mention_only"), where, ctx
    if any(has_word(s, brand_forms) for s in summ):
        return "mention_only", "summary", ""
    blob = canon(" ".join(head + summ))
    if any(b in blob for b in brand_canons):
        return "partial_match", "substring", ""
    return "unrelated", "", ""


def cmd_page(a):
    plan = json.loads(pathlib.Path(a.plan).read_text(encoding="utf-8"))
    iss = plan.get("issue") or {}
    month = a.month or iss.get("target_month")
    today = dt.date.fromisoformat(a.today or plan.get("today"))
    if not month:
        print("issue_window unknown — no base month yet; confirm the month first")
        return 3
    start = max(first_day(shift(month, -1)), ISSUE_INDEX_START, today - dt.timedelta(days=MAX_PERIOD_DAYS - 1))
    end = last_day(shift(month, 1))
    wf = iss.get("window_from")   # follow-up run (follow_up.py plan): only the months after the last ref month, up to today
    if wf:
        start = max(first_day(wf), ISSUE_INDEX_START, today - dt.timedelta(days=MAX_PERIOD_DAYS - 1))
        end = today
    if end < start:
        print(f"issue_window out_of_range — {shift(month, -1)}~{shift(month, 1)} is older than the issue index "
              f"(last {MAX_PERIOD_DAYS} days, from {ISSUE_INDEX_START}) · do not call trend_finder · write issues_not_available")
        return 3
    page = 1
    if a.after:
        prev = [load_items(p) for p in a.after]
        page = len(prev) + 1
        last = prev[-1]
        dates = sorted((i.get("recorded_at") or "")[:10] for i in last if i.get("recorded_at"))
        if page > int(iss.get("pages_max") or 3) or len(last) < LIMIT or not dates or dates[-1] > end.isoformat():
            print(f"pages_done · {sum(len(p) for p in prev)} issues in {len(prev)} page(s) — no next page")
            return 10
        # Continue from the last recorded day. A busy seed can fill a page with one day (measured: 100 issues on one
        # day) — then the same call would come back again, so skip to the next day. And if the pages have not reached
        # the next month of the window yet (base month, then base+1), jump to its first day so each month gets a page.
        nxt = dt.date.fromisoformat(dates[-1])
        anchor = max(first_day(shift(month, page - 2)), ISSUE_INDEX_START)
        span = (dt.date.fromisoformat(dates[-1]) - dt.date.fromisoformat(dates[0])).days
        if dates[0] == dates[-1]:
            print(f"dense_day {dates[-1]} — more than {LIMIT} issues on one day; the rest of that day is skipped")
        if span <= 1 and anchor <= nxt:
            # a page that covers one or two days would buy a day or two per call — stop instead
            print(f"pages_done · dense seed ({LIMIT} issues in {span + 1} day(s)) and no later window month to jump to — no next page")
            return 10
        if nxt < anchor:
            print(f"jump_to {anchor} — page {page - 1} ended at {dates[-1]}; days between are skipped")
            nxt = anchor
        start = nxt
    period = (today - start).days + 1
    params = {"keyword": iss.get("seed"), "gl": plan.get("gl"), "period_days": min(period, MAX_PERIOD_DAYS),
              "limit": LIMIT, "sort": "date", "order": "asc"}
    pathlib.Path(a.out).write_text(json.dumps(params, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    partial = start > first_day(shift(month, -1)) and not wf
    print(f"page {page} · seed '{params['keyword']}' · from {start} · period_days {params['period_days']} · sort date asc · limit {LIMIT}"
          + (" · partial_window (the window starts after base-1)" if partial and page == 1 else ""))
    print(f"→ {a.out}")
    return 0


def cmd_filter(a):
    plan = json.loads(pathlib.Path(a.plan).read_text(encoding="utf-8"))
    month = a.month or (plan.get("issue") or {}).get("target_month") or plan.get("base_month")
    brands = [b for b in ([a.brand] if a.brand else [plan.get("brand")] if plan.get("brand") else []) + (a.alias or plan.get("aliases") or []) if b]
    if not brands:
        brands = [k["keyword"] for k in plan.get("keywords", []) if k["role"] == "keyword"][:1]
    forms = [tokens(b) for b in brands] + [[canon(b)] for b in brands]
    brand_canons = [canon(b) for b in brands]
    ctx = list(BUSINESS) + (a.context or []) + plan.get("categories", []) + plan.get("events", []) + plan.get("products", [])
    wf = (plan.get("issue") or {}).get("window_from")   # follow-up run: in_window = on or after the first new month
    seen, rows = set(), []
    for p in a.pages:
        for it in load_items(p):
            key = (it.get("keyword"), (it.get("recorded_at") or "")[:10])
            if key in seen:
                continue
            seen.add(key)
            rel, where, cw = classify(it, forms, brand_canons, ctx)
            rd = (it.get("recorded_at") or "")[:10]
            timing = ""
            if wf and rd:
                timing = "in_window" if rd >= first_day(wf).isoformat() else "outside_window"
            elif month and rd:
                timing = "in_window" if first_day(shift(month, -1)).isoformat() <= rd <= last_day(shift(month, 1)).isoformat() else "outside_window"
            links = [l for l in (it.get("source_links") or []) if isinstance(l, str)][:3]
            rows.append(dict(issue_keyword=it.get("keyword"), recorded_at=rd, issue_score=it.get("issue_score"),
                             relevance=rel, matched_on=where, context_word=cw, timing=timing, base_month=month or "",
                             category=it.get("category") or "", summary=(it.get("summary") or [""])[0],
                             source_links=" | ".join(links), label="estimate"))
    rank = {"brand_related": 0, "mention_only": 1, "partial_match": 2, "unrelated": 3}
    rows.sort(key=lambda r: (rank[r["relevance"]], r["timing"] != "in_window", r["recorded_at"]))
    cols = ["issue_keyword", "recorded_at", "issue_score", "relevance", "matched_on", "context_word", "timing", "base_month",
            "category", "summary", "source_links", "label"]
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    cnt = {}
    for r in rows:
        cnt[r["relevance"]] = cnt.get(r["relevance"], 0) + 1
    hit = [r for r in rows if r["relevance"] == "brand_related" and r["timing"] == "in_window"]
    print(f"issues {len(rows)} · " + " · ".join(f"{k} {cnt.get(k, 0)}" for k in rank) + f" · brand_related in_window {len(hit)}")
    for r in hit[:10]:
        print(f"  {r['recorded_at']} · {r['issue_keyword']} · context '{r['context_word']}'")
    print(f"→ {a.out}")
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("page")
    p.add_argument("--plan", required=True)
    p.add_argument("--month")
    p.add_argument("--today")
    p.add_argument("--after", nargs="*", help="pages already fetched, in order")
    p.add_argument("-o", "--out", required=True)
    f = sub.add_parser("filter")
    f.add_argument("pages", nargs="+")
    f.add_argument("--plan", required=True)
    f.add_argument("--brand")
    f.add_argument("--alias", action="append")
    f.add_argument("--context", action="append", help="extra words that tie an issue to the brand")
    f.add_argument("--month")
    f.add_argument("-o", "--out", default="issues.csv")
    a = ap.parse_args()
    return cmd_page(a) if a.cmd == "page" else cmd_filter(a)


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
