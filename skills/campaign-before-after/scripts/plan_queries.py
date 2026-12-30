#!/usr/bin/env python3
"""plan_queries.py · builds the query list and the estimate for one before/after question (SKILL.md STEP 1).

From a brand, the event (model · collaboration · ad · new product · relaunch), category words and competitors it makes the
keyword_info list with a role per keyword, writes the cache key file for keyword_info, and prints the call and credit
estimate. It never calls anything.

Roles (output column `role`):
  brand            the brand as written (and aliases)
  combo            brand + event ("<brand> <event>": model · collaboration · ad) — when it first appears it dates the event
  product          brand + product — dates the event only when the event is that product's launch or relaunch (--launch)
  brand_category   brand + category word — guards against a brand name that is also a person or another thing
  category         category word alone — the baseline for excess change
  competitor       competitor brand
  keyword          any other keyword the user named (spike check without a brand)

    python3 plan_queries.py --brand 하늘사이다 --event 광고 --category 사이다 --competitor 바다사이다 \
        --base 2026-08 --gl kr --today 2026-12-28 -o plan.json
    python3 plan_queries.py --keyword 히비스커스차 --mode spike --month 2026-08 --gl kr -o plan.json
    python3 plan_queries.py --brand 하늘사이다 --event 팝업 --base 2026-08-17 --base-basis web_found \
        --base-source https://example.com/news --extra-event 2026-09-05:exhibition -o plan.json

The event month (the month of --base) is never part of the post window unless the event started on the 1st
(--base YYYY-MM-01): a month given without a day, or a day after the 1st, is reported on its own as the event month and the
post window starts the month after. If the first post month cannot be in the data yet (data is monthly and about one month
behind), the script prints `decision: not_judgeable` and exits 5 — answer "this data cannot judge it yet" and make no call.

Writes plan.json and params_kw.json (next to plan.json). Messages are English codes; translate them in the reply.
"""
import argparse, datetime as dt, json, math, pathlib, re, sys, unicodedata

ISSUE_INDEX_START = dt.date(2025, 5, 26)   # trend_finder daily index starts here (tool description)
MAX_PERIOD_DAYS = 365                      # trend_finder period_days maximum
TF_PAGES_MAX = 3                           # trend_finder calls per question (date-ascending pages)
UNIT_COST = 2                              # Lima per call, measured 2026-12-28 (keyword_info · trend_finder)
RETRY_CALLS = 1                            # unreturned keywords are asked once more with other spellings (retry_variants.py)
DATA_LAG = 1                               # keyword_info's last month is about one month before today  [assumption]


def canon(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s).lower())


def month_of(v):
    """'2026-08' or '2026-08-17' → ('2026-08', day or None)."""
    if not v:
        return None, None
    m = re.fullmatch(r"(\d{4})-(\d{1,2})(?:-(\d{1,2}))?", v.strip())
    if not m:
        sys.exit(f"bad_date: {v} (use YYYY-MM or YYYY-MM-DD)")
    y, mo, d = int(m.group(1)), int(m.group(2)), m.group(3)
    return f"{y}-{mo:02d}", (int(d) if d else None)


def shift(m, n):
    y, mo = int(m[:4]), int(m[5:7])
    t = y * 12 + mo - 1 + n
    return f"{t // 12}-{t % 12 + 1:02d}"


def first_day(m):
    return dt.date(int(m[:4]), int(m[5:7]), 1)


def last_day(m):
    return first_day(shift(m, 1)) - dt.timedelta(days=1)


def issue_window(month, today):
    """Can trend_finder see month-1 … month+1?  → (status, period_days for page 1)."""
    if not month:
        return "unknown", None
    start = max(first_day(shift(month, -1)), ISSUE_INDEX_START)
    end = last_day(shift(month, 1))
    oldest = today - dt.timedelta(days=MAX_PERIOD_DAYS)
    if end < max(oldest, ISSUE_INDEX_START):
        return "out_of_range", None
    if start < oldest:
        return "partial", MAX_PERIOD_DAYS
    status = "partial" if start > first_day(shift(month, -1)) else "in_range"
    return status, (today - start).days + 1


def post_start(base, base_day):
    """First post month: the event month itself only when the event started on the 1st, else the month after."""
    if not base:
        return None
    return base if base_day == 1 else shift(base, 1)


def parse_marks(values):
    """--extra-event YYYY-MM[-DD][:label] → [{"month", "day", "label"}] (other dates of the same event)."""
    out = []
    for v in values:
        d, _, label = v.partition(":")
        m, day = month_of(d)
        out.append({"month": m, "day": day, "label": label.strip() or "event"})
    return out


def seed_of(brand):
    """trend_finder seed: Hangul/Kana brands with the spaces removed (a spaced seed matches any one word)."""
    if re.search(r"[぀-ヿ가-힣]", brand):
        return re.sub(r"\s+", "", brand)
    return brand.lower().strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--brand")
    ap.add_argument("--alias", action="append", default=[])
    ap.add_argument("--event", action="append", default=[], help="model · collaboration · ad · campaign word")
    ap.add_argument("--product", action="append", default=[], help="product name (brand + product is queried)")
    ap.add_argument("--launch", action="store_true", help="the event IS the product's launch or relaunch → its first appearance can date it")
    ap.add_argument("--category", action="append", default=[])
    ap.add_argument("--category-suggested", action="store_true", help="the category word was suggested, not given")
    ap.add_argument("--competitor", action="append", default=[])
    ap.add_argument("--keyword", action="append", default=[], help="other keywords named by the user")
    ap.add_argument("--gl", default="kr", choices=("kr", "jp", "us"))
    ap.add_argument("--mode", choices=("base", "no_base", "spike"), help="default: base if --base, else no_base")
    ap.add_argument("--base", help="event start: YYYY-MM or YYYY-MM-DD")
    ap.add_argument("--base-basis", choices=("input", "web_found", "user_confirmed"), default=None,
                    help="where the date came from: the user (input) · a web page found by search (web_found) · the user's answer")
    ap.add_argument("--base-source", default="", help="web_found: the page the date was read from")
    ap.add_argument("--extra-event", action="append", default=[],
                    help="other dates of the same event (open · preview · exhibition · pop-up): YYYY-MM[-DD][:label]")
    ap.add_argument("--non-interactive", action="store_true",
                    help="nobody can answer a question (scheduled or batch run): with no date, the month is estimated from "
                         "the data and marked estimated instead of asking")
    ap.add_argument("--campaign-end", help="YYYY-MM or YYYY-MM-DD")
    ap.add_argument("--month", help="spike mode: the month asked about (YYYY-MM)")
    ap.add_argument("--today", help="YYYY-MM-DD (default: system date)")
    ap.add_argument("-o", "--out", default="plan.json")
    a = ap.parse_args()

    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    mode = a.mode or ("base" if a.base else ("spike" if a.month else "no_base"))
    base, base_day = month_of(a.base)
    end, _ = month_of(a.campaign_end)
    month, _ = month_of(a.month)
    if mode == "base" and not base:
        sys.exit("missing_base: mode base needs --base")
    if not a.brand and not a.keyword:
        sys.exit("missing_input: give --brand or --keyword (ask the user once, then stop)")
    marks = parse_marks(a.extra_event)
    if base and marks:
        # several dates for one event: the earliest public date is the event start; the others are marks
        firsts = sorted([(base, base_day or 0)] + [(m["month"], m["day"] or 0) for m in marks])
        if firsts[0] != (base, base_day or 0):
            sys.exit(f"base_not_earliest: --base {a.base} is later than an --extra-event date — give the earliest public date as --base")
    p0 = post_start(base, base_day) if mode == "base" else None
    expected_ref = shift(f"{today.year}-{today.month:02d}", -DATA_LAG)
    judgeable = not (p0 and p0 > expected_ref)

    items, seen = [], set()

    def add(kw, role):
        kw = re.sub(r"\s+", " ", unicodedata.normalize("NFKC", kw).strip().lower())
        if kw and canon(kw) not in seen:
            seen.add(canon(kw))
            items.append({"keyword": kw, "role": role})

    if a.brand:
        add(a.brand, "brand")
        for x in a.alias:
            add(x, "brand")
        for x in a.event:
            add(x if canon(a.brand) in canon(x) else f"{a.brand} {x}", "combo")
        for x in a.product:
            add(x if canon(a.brand) in canon(x) else f"{a.brand} {x}", "product")
        for c in a.category:
            add(f"{a.brand} {c}", "brand_category")
    for x in a.keyword:
        add(x, "keyword")
    for c in a.category:
        add(c, "category")
    for x in a.competitor:
        add(x, "competitor")

    n = len(items)
    if n > 1000:
        sys.exit(f"too_many_keywords: {n} > 1000 — this skill compares a handful of keywords; use lm-search-volume-tracker for big lists")
    kw_calls = math.ceil(n / 1000)
    target = base if mode == "base" else (month if mode == "spike" else None)
    status, period = issue_window(target, today)
    seed = seed_of(a.brand) if a.brand else (seed_of(a.keyword[0]) if a.keyword else None)
    tf_min, tf_max = (0, 0) if status == "out_of_range" else ((1, TF_PAGES_MAX) if target else (0, TF_PAGES_MAX))
    out_dir = pathlib.Path(a.out).resolve().parent
    out_dir.mkdir(parents=True, exist_ok=True)
    params = {"keywords": [x["keyword"] for x in items], "gl": a.gl, "data_type": "ads_info"}
    (out_dir / "params_kw.json").write_text(json.dumps(params, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    lima_lo, lima_hi = UNIT_COST * (kw_calls + tf_min), UNIT_COST * (kw_calls + tf_max + RETRY_CALLS)
    plan = {
        "schema": "cba-plan/v1",
        "mode": mode, "gl": a.gl, "today": today.isoformat(),
        "brand": a.brand, "aliases": a.alias, "events": a.event, "products": a.product, "launch": a.launch,
        "categories": a.category, "category_suggested": a.category_suggested, "competitors": a.competitor,
        "base_month": base, "base_day": base_day, "base_straddle": bool(base_day and base_day > 1),
        "base_basis": a.base_basis or ("input" if base else ""), "base_source": a.base_source,
        "post_start": p0, "event_month_separate": bool(p0 and p0 != base),
        "event_marks": marks, "interactive": not a.non_interactive,
        "expected_ref_month": expected_ref, "judgeable": judgeable,
        "campaign_end": end, "month": month,
        "keywords": items,
        "batches": [[x["keyword"] for x in items]], "data_type": "ads_info",
        "issue": {"seed": seed, "target_month": target, "status": status, "first_period_days": period,
                  "sort": "date", "order": "asc", "limit": 100, "pages_max": TF_PAGES_MAX},
        "estimate": {"keyword_info_calls": kw_calls, "trend_finder_calls": [tf_min, tf_max],
                     "retry_calls_max": RETRY_CALLS,
                     "lima": [lima_lo, lima_hi], "unit_cost": UNIT_COST,
                     "per_keyword_billing_lima_max": n + UNIT_COST * (tf_max + RETRY_CALLS),
                     "small_run": kw_calls == 1 and tf_max <= TF_PAGES_MAX},
    }
    pathlib.Path(a.out).write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    if not judgeable:
        print(f"decision: not_judgeable · event {base} · first post month {p0} · data reaches about {expected_ref} "
              f"(monthly, about {DATA_LAG} month behind) — answer that this data cannot judge it yet; make no call")
        print(f"→ {a.out}")
        return 5
    roles = {}
    for x in items:
        roles[x["role"]] = roles.get(x["role"], 0) + 1
    print(f"mode {mode} · keywords {n} · " + " · ".join(f"{k} {v}" for k, v in roles.items()))
    for x in items:
        print(f"  {x['role']:<15}{x['keyword']}")
    if p0:
        print(f"windows: pre {shift(base, -3)}~{shift(base, -1)} · event month {base}"
              + (" (in post: started on the 1st)" if p0 == base else " (reported on its own)")
              + f" · post from {p0}")
    for m in marks:
        print(f"  event_mark {m['month']}{'-%02d' % m['day'] if m['day'] else ''} · {m['label']}")
    print(f"issue_window {status}" + (f" · seed '{seed}' · period_days {period}" if period else ""))
    rng = f"{lima_lo}" if lima_lo == lima_hi else f"{lima_lo}-{lima_hi}"
    print(f"estimate: keyword_info {kw_calls} call (+{RETRY_CALLS} retry if a keyword comes back unreturned) + trend_finder "
          f"{tf_min}-{tf_max} calls = about {rng} Lima ({UNIT_COST} per call, measured) · if the account bills keyword_info per "
          f"keyword: up to {n + UNIT_COST * (tf_max + RETRY_CALLS)} Lima")
    print(f"→ {a.out} · params_kw.json")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
