#!/usr/bin/env python3
"""global_aggregate.py — 국가별 검색 비교 리포트의 집계기.

MCP 응답 원문(keyword_info · intent_finder)을 읽어 화면에 나오는 모든 숫자를 만든다.
숫자는 전부 여기서 계산하고, LLM 은 판정(무관 키워드 · 특징 표현 후보 · 주제)과 문장만 쓴다.

하위 명령 (references/global-market.md 의 단계 순서와 같다)
  spellings  표기 후보의 검색량 → 대상 확인 ① 에 보여 줄 표 · 연관 키워드 조회에 쓸 대표 표기
  kwparams   연관 키워드 목록 → keyword_info 파라미터 파일 (국가별 · 최대 1,000)
  clean      중복(같은 시계열) 빼기 → LLM 이 무관 여부를 볼 키워드 목록
  aggregate  국가별 검색 규모 · 월별 흐름 · 토픽 · 상위 키워드
  enrich     LLM 이 낸 특징 표현 후보 · 주제를 코드로 판정 · 문장용 숫자표(digest)
  check      LLM 이 쓴 문장의 숫자 · 금지 표현 검사

정의
- 구글 월 검색량만 쓴다 · kr 은 monthly_volume 의 'gg' · jp/us 는 'total' (한국도 네이버 제외)
- 기간 · 자료에 있는 마지막 48개월 · 최근 12개월 = 끝 12개월 · 직전 12개월 = 그 앞 12개월
- 검색량 단위 · 최근 12개월 월평균 (12개월 합 ÷ 12 · 반올림) · 월별 흐름만 달마다 실제 값
- 검색 규모 = 대상 표기의 합 · 48개월 시계열이 똑같은 표기는 한 번만 · 연관 키워드는 넣지 않는다
- 성장 = 최근 12개월 합 ÷ 직전 12개월 합 · ≥1.10 상승 · ≤0.90 하락 · 그 사이 보합
- 국가 간 크기 · 차이가 10% 미만이면 같은 묶음(「비슷」)

표준 라이브러리만 쓴다.
"""

import argparse
import json
import re
import sys
from pathlib import Path

MARKETS = ("kr", "jp", "us")
MAX_KW = 1000          # keyword_info maxItems
N_MONTHS = 48
TIE = 0.10             # 국가 간 차이가 이보다 작으면 「비슷」
MOVE_MIN = 50          # 특징 표현 / 주제별 비교 / 단어(단일 키워드) 의 최소 월평균
THEME_IN = 20          # LLM 이 낼 수 있는 주제 수 (전체 검색어를 나눈다)
THEME_SHOW = 5         # 차이 카드로 싣는 주제 수
TOPIC_COVER_MIN = 0.70 # 주제가 덮은 검색량이 국가마다 이 비율 이상이어야 주제 표를 싣는다
TOPIC_KW = 3           # 주제 표에서 국가마다 보이는 대표 검색어 수
UNCOVERED_SHOW = 40    # enrich 가 보여 주는 「주제에 안 든 검색어」 수 (국가마다)
THEME_MIN_N = 1        # 통과한 주제가 이보다 적으면 섹션을 뺀다
LEAD_IN = 3            # 주제마다 국가별로 낼 수 있는 「내세울 말」 수
LEAD_RATIO = 3         # 다른 국가의 주제 안 몫이 이 국가 몫의 1/LEAD_RATIO 이하여야 내세울 수 있다
LEAD_MIN_SHARE = 0.05  # 그 국가 주제 안 몫이 이보다 작은 말은 내세우지 않는다
EXPR_RATIO = 10        # 다른 국가 비중이 이 국가의 1/EXPR_RATIO 미만이어야 특징 표현
EXPR_MIN = 2           # 통과한 표현이 이보다 적으면 그 국가 칸을 비운다
WORD_TOP = 30
JUDGE_CUM = 0.95       # 무관 판정 대상 · 누적 검색량 이 비율까지
JUDGE_MIN = 300        # 또는 상위 이 개수 중 큰 쪽
SEED_MAX = 3           # 연관 키워드 조회에 쓰는 대표 표기 수 (국가마다)
INSIGHT_TAGS = ("size", "theme", "expr")   # 화면의 섹션 순서와 같다


# ─────────────────────────────────────────
# 공통
# ─────────────────────────────────────────

def die(msg):
    print(f"❌ {msg}", file=sys.stderr)
    raise SystemExit(1)


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def dump_json(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def records(path):
    """MCP 응답 파일 → 레코드 배열. 봉투({"data": [...]})와 배열 둘 다 받는다."""
    p = Path(path)
    if not p.exists():
        die(f"file not found: {p}")
    d = load_json(p)
    if isinstance(d, dict):
        if str(d.get("result", "")).upper() == "FAILED":
            die(f"{p.name}: the MCP response is FAILED ({d.get('reason') or d.get('message') or ''})")
        d = d.get("data", [])
    if not isinstance(d, list):
        die(f"{p.name}: unexpected response shape")
    return d


def load_targets(path):
    T = load_json(path)
    mk = T.get("markets") or []
    if len(mk) < 2 or any(m not in MARKETS for m in mk) or len(set(mk)) != len(mk):
        die("targets.markets needs 2 or 3 of kr · jp · us (this report compares countries)")
    tg = T.get("targets") or []
    own = [t for t in tg if t.get("own")]
    if len(own) != 1:
        die("targets.targets needs exactly one entry with \"own\": true (the subject)")
    if len(tg) != 1:
        die("targets.targets takes exactly one entry — the subject (this report compares one subject across countries)")
    names = [t.get("name") for t in tg]
    if any(not n for n in names) or len(set(names)) != len(names):
        die("every target needs a distinct name")
    for t in tg:
        for m in mk:
            sp = (t.get("spellings") or {}).get(m) or []
            if not sp:
                die(f"target '{t['name']}' has no spelling for {m}")
            t["spellings"][m] = list(dict.fromkeys(s.strip() for s in sp if s and s.strip()))
    if not T.get("subject"):
        T["subject"] = own[0]["name"]
    return T


def own_target(T):
    return next(t for t in T["targets"] if t.get("own"))


def month_axis(recs_by_market):
    months = set()
    for recs in recs_by_market.values():
        for r in recs:
            for mv in r.get("monthly_volume") or []:
                if mv.get("month"):
                    months.add(str(mv["month"])[:7])
    months = sorted(months)[-N_MONTHS:]
    if len(months) < 24:
        die(f"monthly data covers only {len(months)} months — 24 or more are needed for a year-over-year comparison")
    return months


def series(rec, market, months):
    key = "gg" if market == "kr" else "total"
    by = {str(mv.get("month"))[:7]: (mv.get(key, 0) or 0) for mv in rec.get("monthly_volume") or []}
    return [by.get(mo, 0) for mo in months]


def growth(last, prev):
    if not prev:
        return ("up" if last > 0 else "flat"), None
    r = last / prev
    return ("up" if r >= 1.10 else "down" if r <= 0.90 else "flat"), round(r, 4)


def mavg(x):
    """12개월 합 → 월평균 (반올림)."""
    return None if x is None else (1 if x >= 0 else -1) * int(abs(x) / 12 + 0.5)


def fmt_vol(x, lang):
    """검색량 표기 · 리포트 언어를 따른다. 렌더러 · digest · check 가 모두 이 함수를 쓴다."""
    if x is None:
        return None
    a = abs(x)
    if lang == "us":
        if a >= 1_000_000:
            return f"{x / 1_000_000:,.2f}M"
        if a >= 100_000:
            return f"{x / 1000:,.1f}K"
        return f"{x:,}"
    unit = "万" if lang == "jp" else "만"
    return f"{x / 10000:,.1f}{unit}" if a >= 100_000 else f"{x:,}"


def fmt_mv(x, lang):
    return fmt_vol(mavg(x), lang)


def fmt_chg(r):
    return None if r is None else f"{(r - 1) * 100:+.1f}%"


def expr_hit(expr, kw):
    """표현이 키워드에 들어 있나 · 영문·숫자 표현은 단어 경계로 (line 이 online 에 걸리지 않게) · 그 밖은 부분 문자열"""
    e, k = expr.lower().strip(), kw.lower()
    if not e:
        return False
    if re.fullmatch(r"[a-z0-9 '+\-]+", e):
        return re.search(r"(?<![a-z0-9])" + re.escape(e) + r"(?![a-z0-9])", k) is not None
    return e in k


# ─────────────────────────────────────────
# 표기
# ─────────────────────────────────────────

def spelling_groups(spellings, recs, market, months):
    """표기별 검색량 · 48개월 시계열이 똑같은 표기는 한 줄로 묶는다 (구글이 같은 말로 본 표기)."""
    g, nodata = {}, []
    for a in spellings:
        rec = recs.get(a)
        if not rec:
            nodata.append(a)
            continue
        g.setdefault(tuple(series(rec, market, months)), []).append(a)
    rows = [{"spellings": v, "last12": sum(sr[-12:]), "prev12": sum(sr[-24:-12])} for sr, v in g.items()]
    live = [sr for sr in g if any(sr)]
    monthly = [sum(sr[i] for sr in live) for i in range(len(months))]
    tot, prev = sum(monthly[-12:]), sum(monthly[-24:-12])
    gr, ratio = growth(tot, prev)
    rows.sort(key=lambda r: -r["last12"])
    return {"rows": rows, "no_data": nodata,
            "size": {"last12": tot, "prev12": prev, "growth": gr, "ratio": ratio, "monthly": dict(zip(months, monthly))}}


def norm_kw(k):
    """도구는 띄어쓴 표기를 붙여 쓴 이름으로 돌려주기도 한다 → 공백 · 대소문자를 빼고 맞춘다."""
    return re.sub(r"\s+", "", str(k)).lower()


class RecIndex(dict):
    """키워드 → 레코드 · 정확히 같은 이름이 없으면 공백 · 대소문자를 뺀 이름으로 찾는다."""

    def __init__(self):
        super().__init__()
        self.loose = {}

    def put(self, r):
        k = r.get("keyword")
        if isinstance(k, str):
            self.setdefault(k, r)
            self.loose.setdefault(norm_kw(k), r)

    def get(self, k, default=None):
        return self[k] if k in self else self.loose.get(norm_kw(k), default)

    def has(self, k):
        return self.get(k) is not None


def rec_index(recs):
    idx = RecIndex()
    for r in recs:
        idx.put(r)
    return idx


def cmd_spellings(a):
    T = load_targets(a.targets)
    W = Path(a.workdir)
    raw = {m: records(W / f"gm_spell_{m}.json") for m in T["markets"]}
    months = month_axis(raw)
    out = {"months": [months[0], months[-1]], "by_market": {}, "seeds": {}}
    for m in T["markets"]:
        idx = rec_index(raw[m])
        per = {}
        for t in T["targets"]:
            per[t["name"]] = spelling_groups(t["spellings"][m], idx, m, months)
        out["by_market"][m] = per
        own = per[own_target(T)["name"]]
        out["seeds"][m] = [r["spellings"][0] for r in own["rows"] if r["last12"] > 0][:SEED_MAX]
    dump_json(a.out, out)
    print(f"period {months[0]} ~ {months[-1]} · monthly average of the last 12 months (Google)")
    for m in T["markets"]:
        print(f"\n[{m}]")
        for t in T["targets"]:
            g = out["by_market"][m][t["name"]]
            tag = " (subject)" if t.get("own") else ""
            print(f"  {t['name']}{tag} · total {fmt_mv(g['size']['last12'], a.lang)} · {fmt_chg(g['size']['ratio']) or 'n/a'} YoY")
            for r in g["rows"]:
                same = "  ← counted once (same series)" if len(r["spellings"]) > 1 else ""
                print(f"    {' = '.join(r['spellings'])}\t{fmt_mv(r['last12'], a.lang)}{same}")
            if g["no_data"]:
                print(f"    no data: {', '.join(g['no_data'])}")
        if not out["seeds"][m]:
            print(f"  ⚠ {m}: every subject spelling is 0 or missing — add spellings or drop this country")
        else:
            print(f"  seeds for the related-keyword lookup: {out['seeds'][m]}")
    print(f"\nwrote {a.out}")


# ─────────────────────────────────────────
# 연관 키워드 파라미터
# ─────────────────────────────────────────

def cmd_kwparams(a):
    T = load_targets(a.targets)
    W = Path(a.workdir)
    for m in T["markets"]:
        lst = [k for k in records(W / f"gm_list_{m}.json") if isinstance(k, str)]
        have = {norm_kw(r.get("keyword", "")) for r in records(W / f"gm_spell_{m}.json")}
        picked, seen = [], set()
        for k in lst:
            if norm_kw(k) in have or k in seen:
                continue
            seen.add(k)
            picked.append(k)
            if len(picked) >= MAX_KW:
                break
        dump_json(W / f"gm_kwparams_{m}.json", {"keywords": picked, "gl": m, "data_type": "all"})
        print(f"{m}: related list {len(lst)} → keyword_info {len(picked)} keywords · gm_kwparams_{m}.json")
        if not picked:
            print(f"  ⚠ {m}: no related keywords — only the spellings will be shown for this country")


# ─────────────────────────────────────────
# 정리 (중복 빼기 · 무관 판정 대상)
# ─────────────────────────────────────────

def market_records(W, T, m):
    """표기 조회 + 연관 키워드 조회를 합친 레코드 · 순서 = 연관 목록 순 뒤에 대상 표기."""
    spell = records(W / f"gm_spell_{m}.json")
    kwp = W / f"gm_kw_{m}.json"
    kw = records(kwp) if kwp.exists() else []
    idx = rec_index(spell + kw)
    return spell, kw, idx


def dedupe(W, T, m, months):
    """R1 · 48개월 시계열이 같은 키워드는 하나만 · 전부 0 인 키워드 제외.
    남기는 이름 = 대상 표기 → 연관 목록 순(검색량 큰 순) 중 먼저 나온 것. 응답 순서에 기대지 않는다."""
    spell, kw, idx = market_records(W, T, m)
    own = own_target(T)["spellings"][m]
    lst = [k for k in records(W / f"gm_list_{m}.json") if isinstance(k, str)]
    order = list(dict.fromkeys([s for s in own if idx.has(s)]
                               + [k for k in lst if idx.has(k)]
                               + [r["keyword"] for r in kw if isinstance(r.get("keyword"), str)]))
    seen, kept = set(), []
    for k in order:
        rec = idx.get(k)
        s = tuple(series(rec, m, months))
        if not any(s) or s in seen:
            continue
        seen.add(s)
        kept.append((k, s, rec))
    return kept, len(lst), idx


def all_months(W, T):
    raw = {}
    for m in T["markets"]:
        spell, kw, _ = market_records(W, T, m)
        raw[m] = spell + kw
    return month_axis(raw)


def cmd_clean(a):
    T = load_targets(a.targets)
    W = Path(a.workdir)
    months = all_months(W, T)
    for m in T["markets"]:
        kept, n_list, _ = dedupe(W, T, m, months)
        own = {norm_kw(s) for s in own_target(T)["spellings"][m]}
        rows = sorted(((k, sum(s[-12:])) for k, s, _ in kept if norm_kw(k) not in own), key=lambda x: -x[1])
        tot = sum(v for _, v in rows)
        cut, acc = 0, 0
        for i, (_, v) in enumerate(rows):
            acc += v
            if tot and acc / tot >= JUDGE_CUM:
                cut = i + 1
                break
        n = max(cut, min(JUDGE_MIN, len(rows)))
        lines = ["keyword\tmonthly_avg"] + [f"{k}\t{mavg(v)}" for k, v in rows[:n]]
        (W / f"gm_judge_{m}.tsv").write_text("\n".join(lines), encoding="utf-8")
        print(f"{m}: related {n_list} → after removing no-data and duplicate keywords {len(kept)} → to judge {n} · gm_judge_{m}.tsv")


# ─────────────────────────────────────────
# 토픽 (키워드에서 대상 표기를 떼고 나눈 단어)
# ─────────────────────────────────────────

STOP = set("a an the of for in to and or with on at is are by vs my me what how does do can you it".split())
PUNCT = " \t,.:;!?()[]{}'\"&/|+·・「」『』（）、。-"


def is_ascii(t):
    return re.fullmatch(r"[\x00-\x7f]+", t) is not None


def word_freq(kept, adopt, market, top=WORD_TOP):
    """국가별 토픽 · 남긴 키워드에서 대상 표기를 떼고 띄어쓰기로 나눈 단어별 검색량 합
    - 단어 · 2글자 이상 · 숫자만인 것과 영어 기능어 제외 · 키워드 2개 이상에 나왔거나 월평균 MOVE_MIN 이상
    - 일본어 · 붙여 쓴 덩어리 안에 이미 나온 단어가 있으면 그 단어로도 센다 · 겹치는 단어는 한쪽만 남긴다
    - 한 키워드에 단어가 여러 개면 각각 센다 → 단어별 값을 더하면 안 된다"""
    sp = [x.lower() for x in adopt]
    compact = {re.sub(r"[\s\-]", "", x) for x in sp}
    seeds = sorted(set(sp) | compact, key=len, reverse=True)
    seed_tok = {t for x in sp for t in x.split()} | compact
    if market == "jp":
        seeds = sorted(set(seeds) | {t for t in seed_tok if len(t) >= 4 and not is_ascii(t)}, key=len, reverse=True)
    per = []
    for k in kept:
        text = k["keyword"].lower()
        for sd in seeds:
            if market == "jp" and not is_ascii(sd):
                text = text.replace(sd, " ")
            else:
                text = re.sub(r"(?<![^\s])" + re.escape(sd) + r"(?![^\s])", " ", text)
        toks = set()
        for t in text.split():
            t = t.strip(PUNCT)
            if not is_ascii(t):
                for sd in seeds:
                    if len(sd) >= 3 and not is_ascii(sd) and len(t) > len(sd) and (t.startswith(sd) or t.endswith(sd)):
                        t = t[len(sd):] if t.startswith(sd) else t[:-len(sd)]
                        break
            if len(t) < 2 or t in STOP or t in seed_tok or re.sub(r"[\s\-]", "", t) in compact or re.fullmatch(r"[\d.,]+", t):
                continue
            if market == "jp" and any(t in c for c in compact):
                continue
            toks.add(t)
        per.append((toks, k["last12"]))
    vocab = {}
    for toks, _ in per:
        for t in toks:
            vocab[t] = vocab.get(t, 0) + 1
    res = {}
    for toks, v in per:
        hit = set(toks)
        if market == "jp":
            hit |= {w for w in vocab if not is_ascii(w) and any(w != t and w in t for t in toks)}
        for w in hit:
            c = res.setdefault(w, [0, 0])
            c[0] += 1
            c[1] += v
    rows = [{"word": w, "count": c, "last12": v} for w, (c, v) in res.items() if c >= 2 or mavg(v) >= MOVE_MIN]
    rows.sort(key=lambda r: (-r["last12"], r["word"]))
    if market == "jp":
        drop = set()
        for x in rows:
            for y in rows:
                if x["word"] != y["word"] and x["word"] in y["word"] and not is_ascii(x["word"]):
                    drop.add(x["word"] if y["last12"] >= 0.7 * x["last12"] else y["word"])
        rows = [r for r in rows if r["word"] not in drop]
    return {"top": rows[:top], "by_count": sorted(rows, key=lambda r: (-r["count"], -r["last12"], r["word"]))[:top],
            "words": len(rows)}


# ─────────────────────────────────────────
# 집계
# ─────────────────────────────────────────

def compare(blocks, markets, excluded):
    size = lambda m: blocks[m]["size"]["last12"]
    inc = [m for m in markets if m not in excluded]
    if not inc:
        return {"order": [], "relative_to_top": {}, "tiers": [], "excluded": excluded}
    order = sorted(inc, key=lambda m: -size(m))
    top = size(order[0])
    rel = {m: round(size(m) / top * 100, 1) if top else None for m in order}
    tiers, cur = [], [order[0]]
    for m in order[1:]:
        if size(cur[-1]) and (size(cur[-1]) - size(m)) / size(cur[-1]) < TIE:
            cur.append(m)
        else:
            tiers.append(cur)
            cur = [m]
    tiers.append(cur)
    return {"order": order, "relative_to_top": rel, "tiers": tiers, "excluded": excluded}


def cmd_aggregate(a):
    T = load_targets(a.targets)
    W = Path(a.workdir)
    scope = load_json(a.scope) if a.scope and Path(a.scope).exists() else {}
    unrel_in = scope.get("unrelated") or {}
    excluded = {m: str(why) for m, why in (scope.get("not_comparable") or {}).items() if m in T["markets"]}
    months = all_months(W, T)
    own = own_target(T)
    blocks = {}
    for m in T["markets"]:
        kept_all, n_list, idx = dedupe(W, T, m, months)
        own_sp = {norm_kw(s) for s in own["spellings"][m]}
        bad = {k.lower() for k in unrel_in.get(m, []) if norm_kw(k) not in own_sp}
        unknown = bad - {k.lower() for k, _, _ in kept_all}
        if unknown:
            print(f"  · {m}: {len(unknown)} 'unrelated' keywords are not in the data and were ignored", file=sys.stderr)
        rows, unrel = [], []
        for k, s, rec in kept_all:
            row = {"keyword": k, "series": list(s), "last12": sum(s[-12:]), "prev12": sum(s[-24:-12]),
                   "intents": rec.get("intents") or {}, "ads": rec.get("ads_metrics") or {}}
            (unrel if k.lower() in bad else rows).append(row)
        rows.sort(key=lambda r: -r["last12"])
        unrel.sort(key=lambda r: -r["last12"])
        last, prev = sum(r["last12"] for r in rows), sum(r["prev12"] for r in rows)
        top = []
        for r in rows[:30]:
            g, rr = growth(r["last12"], r["prev12"])
            top.append({"keyword": r["keyword"], "last12": r["last12"], "prev12": r["prev12"], "growth": g, "ratio": rr,
                        "competition_index": r["ads"].get("competition_index")})
        csv_rows = [{"keyword": r["keyword"],
                     "intents": "".join(x for x in "inct" if r["intents"].get(x)).upper(),
                     "competition_index": r["ads"].get("competition_index"), "cpc": r["ads"].get("cpc"),
                     "series": r["series"]} for r in rows]
        sp = spelling_groups(own["spellings"][m], idx, m, months)
        kept = [{"keyword": r["keyword"], "last12": r["last12"], "prev12": r["prev12"]} for r in rows]
        blocks[m] = {
            "size": sp.pop("size"), "spellings": sp,
            "related_last12": last, "related_prev12": prev,
            "counts": {"related_list": n_list, "deduped": len(kept_all), "unrelated": len(unrel), "kept": len(rows),
                       "unrelated_last12": sum(r["last12"] for r in unrel)},
            "unrelated_examples": [r["keyword"] for r in unrel[:5]],
            "top": top, "csv_rows": csv_rows, "kept_keywords": kept,
            "words": word_freq(kept, own["spellings"][m], m),
        }
        lines = ["keyword\tmonthly_avg\tprev_monthly_avg"] + [
            f"{k['keyword']}\t{mavg(k['last12'])}\t{mavg(k['prev12'])}" for k in kept]
        (W / f"gm_keywords_{m}.tsv").write_text("\n".join(lines), encoding="utf-8")
    out = {"subject": T["subject"], "markets": T["markets"], "date": a.date,
           "months": months,
           "period": {"last12": [months[-12], months[-1]], "prev12": [months[-24], months[-13]]},
           "blocks": blocks, "compare": compare(blocks, T["markets"], excluded)}
    dump_json(a.out, out)
    for m in T["markets"]:
        z, c = blocks[m]["size"], blocks[m]["counts"]
        print(f"{m}: size {mavg(z['last12']):,}/mo · {z['growth']} {fmt_chg(z['ratio']) or 'n/a'} · "
              f"kept {c['kept']} keywords (unrelated removed {c['unrelated']}) · gm_keywords_{m}.tsv"
              + ("  [not compared]" if m in excluded else ""))
    print(f"tiers {out['compare']['tiers']} · wrote {a.out}")


# ─────────────────────────────────────────
# enrich — 특징 표현 · 주제별 비교 · digest
# ─────────────────────────────────────────

def own_spellings(b):
    return ({norm_kw(x) for r in b["spellings"]["rows"] for x in r["spellings"]}
            | {norm_kw(x) for x in b["spellings"].get("no_data", [])})


def pct(x):
    return f"{round(x * 100)}%"


def themes_of(R, cands):
    """주제별 비교 · LLM 이 주제 이름, 국가별 조건 단어, 국가별 「내세울 말」과 다른 국가의 같은 뜻 말을 낸다
    코드가 하는 일 —
    ① 조건 단어가 들어간 키워드를 모은다 (비교 국가 모두 1개 이상 · 월평균 합 MOVE_MIN 이상이어야 주제 후보)
    ② 내세울 말마다 그 국가 주제 안 몫과, 다른 국가 주제 안에서 같은 뜻 말의 몫을 센다
       통과 = 이 국가 월평균 MOVE_MIN 이상 · 주제 안 몫 LEAD_MIN_SHARE 이상 · 다른 국가 몫이 전부 이 국가 몫의 1/LEAD_RATIO 이하
    ③ 통과한 말이 하나도 없는 주제는 싣지 않는다 — 양쪽이 같은 말을 쓰는 주제를 차이처럼 적지 않게 한다
    순서 = 통과한 말이 있는 국가 수 → 가장 큰 몫 차이. THEME_SHOW 개까지. 한 키워드는 여러 주제에 들 수 있다."""
    mk = R["markets"]
    res, seen = [], set()
    clean = lambda xs: list(dict.fromkeys(str(w).strip() for w in (xs or []) if str(w).strip()))
    for x in (cands or [])[:THEME_IN]:
        name = str((x or {}).get("name") or "").strip()
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        by, pool = {}, {}
        for m in mk:
            b = R["blocks"][m]
            own = own_spellings(b)
            pool[m] = [k for k in b["kept_keywords"] if norm_kw(k["keyword"]) not in own]
            ws = clean((x.get("match") or {}).get(m))
            ks = [k for k in pool[m] if any(expr_hit(w, k["keyword"]) for w in ws)]
            tot, den = sum(k["last12"] for k in ks), b["related_last12"]
            by[m] = {"match": ws, "count": len(ks), "last12": tot, "share": round(tot / den, 4) if den else 0,
                     "keywords": [[k["keyword"], k["last12"]] for k in ks], "leads": []}
        ok = all(by[m]["count"] >= 1 and mavg(by[m]["last12"]) >= MOVE_MIN for m in mk)
        part = lambda m, ws: (min(1.0, sum(k["last12"] for k in pool[m] if any(expr_hit(w, k["keyword"]) for w in ws))
                                  / by[m]["last12"]) if by[m]["last12"] else 0.0)
        gap = 0.0
        if ok:
            for m in mk:
                for ld in ((x.get("leads") or {}).get(m) or [])[:LEAD_IN]:
                    ws = clean((ld or {}).get("words"))
                    if not ws:
                        continue
                    vol = sum(k["last12"] for k in pool[m] if any(expr_hit(w, k["keyword"]) for w in ws))
                    own_s = part(m, ws)
                    oth = {o: round(part(o, clean(((ld.get("equivalents") or {}).get(o)))), 4) for o in mk if o != m}
                    good = mavg(vol) >= MOVE_MIN and own_s >= LEAD_MIN_SHARE and all(v * LEAD_RATIO <= own_s for v in oth.values())
                    by[m]["leads"].append({"words": ws, "gloss": str(ld.get("gloss") or "").strip(), "last12": vol,
                                           "share": round(own_s, 4), "other_share": oth, "pass": good})
                    if good:
                        gap = max(gap, own_s - max(oth.values(), default=0))
        for m in mk:
            by[m]["leads"].sort(key=lambda l: (not l["pass"], -l["share"]))
        n_ok = sum(1 for m in mk if any(l["pass"] for l in by[m]["leads"]))
        res.append({"name": name, "pass": ok and n_ok >= 1, "has_keywords": ok, "lead_markets": n_ok,
                    "gap": round(gap, 4), "by_market": by})
    sel = sorted((t for t in res if t["pass"]), key=lambda t: (-t["lead_markets"], -t["gap"]))[:THEME_SHOW]
    # 주제 표 · 전체 검색어를 주제로 나눈 결과. 덮은 비율과 표의 줄 순서(국가 안 합이 큰 주제부터)를 낸다.
    cover, uncovered = {}, {}
    for m in mk:
        b = R["blocks"][m]
        own = own_spellings(b)
        pool = [k for k in b["kept_keywords"] if norm_kw(k["keyword"]) not in own]
        hit = {kw for t in res for kw, _ in t["by_market"][m]["keywords"]}
        tot = sum(k["last12"] for k in pool)
        cov = sum(k["last12"] for k in pool if k["keyword"] in hit)
        cover[m] = {"share": round(cov / tot, 4) if tot else 0, "keywords": len(hit), "of": len(pool)}
        rest = sorted((k for k in pool if k["keyword"] not in hit), key=lambda k: -k["last12"])
        uncovered[m] = [[k["keyword"], k["last12"]] for k in rest[:UNCOVERED_SHOW]]
        live = sorted((t for t in res if mavg(t["by_market"][m]["last12"]) >= MOVE_MIN), key=lambda t: -t["by_market"][m]["last12"])
        for t in res:
            t["by_market"][m]["rank"] = None
            t["by_market"][m]["share"] = round(t["by_market"][m]["last12"] / tot, 4) if tot else 0   # 덮은 비율과 같은 분모
        for i, t in enumerate(live, 1):
            t["by_market"][m]["rank"] = i
    rows = [t["name"] for t in res if any(t["by_market"][m]["rank"] for m in mk)]
    rows.sort(key=lambda n: min(next(t for t in res if t["name"] == n)["by_market"][m]["rank"] or 999 for m in mk))
    table = len(rows) >= 3 and all(cover[m]["share"] >= TOPIC_COVER_MIN for m in mk)
    return {"candidates": res, "selected": sel if len(sel) >= THEME_MIN_N else [],
            "coverage": cover, "uncovered": uncovered, "table": table, "rows": rows if table else []}


def unique_exprs(R, W, cands):
    """국가별 특징 표현 · LLM 후보를 코드로 판정
    통과 = 그 국가 남긴 키워드 2개 이상 · 다른 국가의 조회한 키워드 전체에서 같은 뜻 표현의 비중이 이 국가의 1/EXPR_RATIO 미만
           · 월평균 MOVE_MIN 이상. 통과한 표현이 EXPR_MIN 개 미만인 국가는 비운다."""
    months = R["months"]
    allv, denom = {}, {}
    for m in R["markets"]:
        d = {}
        for name in (f"gm_spell_{m}.json", f"gm_kw_{m}.json"):
            p = W / name
            if p.exists():
                for r in records(p):
                    if isinstance(r.get("keyword"), str):
                        d.setdefault(r["keyword"], sum(series(r, m, months)[-12:]))
        allv[m] = d
        denom[m] = R["blocks"][m]["related_last12"]
    out = {}
    for m in R["markets"]:
        kept, tot = R["blocks"][m]["kept_keywords"], denom[m]
        res, seen = [], set()
        for x in cands.get(m) or []:
            e = str(x.get("expr", "")).strip()
            if not e or e.lower() in seen:
                continue
            seen.add(e.lower())
            own = sorted((k for k in kept if expr_hit(e, k["keyword"])), key=lambda k: -k["last12"])
            ov = sum(k["last12"] for k in own)
            osh = round(ov / tot, 4) if tot else 0
            other = {}
            eq = x.get("equivalents") or {}
            for o in R["markets"]:
                if o == m:
                    continue
                ws = [e] + [str(w) for w in (eq.get(o) or []) if str(w).strip()]
                v = sum(val for kw, val in allv[o].items() if any(expr_hit(w, kw) for w in ws))
                other[o] = round(v / denom[o], 4) if denom[o] else 0
            ok = (len(own) >= 2 and mavg(ov) >= MOVE_MIN and all(sv < osh / EXPR_RATIO for sv in other.values()))
            res.append({"expr": e, "gloss": str(x.get("gloss") or "").strip(), "count": len(own), "last12": ov,
                        "share": osh, "other_share": other, "pass": ok,
                        "keywords": [[k["keyword"], k["last12"]] for k in own]})
        sel = sorted((r for r in res if r["pass"]), key=lambda r: -r["last12"])
        out[m] = {"candidates": res, "selected": sel if len(sel) >= EXPR_MIN else []}
    return out


def has_expr_section(R):
    return any(v["selected"] for v in (R.get("unique_expr") or {}).values())


def has_topic_table(R):
    return bool((R.get("themes") or {}).get("table"))


def has_theme_section(R):
    return bool((R.get("themes") or {}).get("selected")) or has_topic_table(R)


def allowed_tags(R):
    have = ({"size"} | ({"expr"} if has_expr_section(R) else set())
            | ({"theme"} if has_theme_section(R) else set()))
    return [t for t in INSIGHT_TAGS if t in have]


def digest(R, lang):
    """문장을 쓸 때 볼 숫자표 · 화면과 같은 표기 · 여기 없는 숫자는 문장에 쓰지 않는다."""
    V = lambda x: fmt_mv(x, lang)
    L = [f"# digest · subject = {R['subject']} · report language = {lang}",
         f"# period · last 12 months {R['period']['last12'][0]}~{R['period']['last12'][1]} · "
         f"previous 12 months {R['period']['prev12'][0]}~{R['period']['prev12'][1]}",
         "# every volume below is a MONTHLY AVERAGE of Google searches · copy the numbers exactly as written",
         f"# insight tags you may use: {', '.join(allowed_tags(R))}", ""]
    cp = R["compare"]
    L.append("## size (sum of the subject's spellings · related keywords are NOT included)")
    for m in R["markets"]:
        z = R["blocks"][m]["size"]
        pos = ""
        if m in cp["excluded"]:
            pos = f" · NOT COMPARED ({cp['excluded'][m]})"
        elif cp["order"] and m == cp["order"][0]:
            pos = " · largest"
        elif m in cp["relative_to_top"]:
            pos = f" · {cp['relative_to_top'][m]}% of {cp['order'][0]}"
        L.append(f"- {m}: {V(z['last12'])} · {z['growth']} {fmt_chg(z['ratio']) or 'n/a'} YoY{pos}")
        for r in R["blocks"][m]["spellings"]["rows"]:
            if mavg(r["last12"]):
                L.append(f"    spelling {' = '.join(r['spellings'])}: {V(r['last12'])}")
    ties = [t for t in cp["tiers"] if len(t) > 1]
    L.append(f"- countries within 10% of each other (may be called similar): {ties if ties else 'none — do NOT call any two countries similar'}")
    L.append("")
    if (R.get("themes") or {}).get("selected"):
        L.append("## themes compared across countries (same theme · what each country leads with)")
        L.append("# write theme_notes with exactly these theme names as keys · never compare a theme's sum between countries")
        L.append("# a title may say \"country X searches <word>\" ONLY for a word under MAY STATE · words under MUST NOT STATE are searched in the other countries too")
        L.append("# share = the word's part of that country's keywords in this theme · the other countries' figure is the same-meaning words there")
        for t in R["themes"]["selected"]:
            L.append(f"- {t['name']}:")
            for m in R["markets"]:
                d = t["by_market"][m]
                L.append(f"    {m}: {V(d['last12'])} · {d['count']} keywords · "
                         + ", ".join(f"'{k}' {V(v)}" for k, v in d["keywords"][:5]))
                for l in d["leads"]:
                    L.append(f"        {'MAY STATE' if l['pass'] else 'MUST NOT STATE'} · '{l['words'][0]}'"
                             + (f" ({l['gloss']})" if l["gloss"] else "") + f" · {V(l['last12'])} · {pct(l['share'])} of this theme here · "
                             + ", ".join(f"{o} {pct(v)}" for o, v in l["other_share"].items()))
                if not any(l["pass"] for l in d["leads"]):
                    L.append("        (no word to lead with — describe this country's keywords without contrasting it)")
        L.append("")
    if has_expr_section(R):
        L.append("## feature expressions (searched markedly more here than in the other countries · within the looked-up keywords)")
        for m in R["markets"]:
            L.append(f"- {m}:")
            sel = R["unique_expr"][m]["selected"]
            L += [f"    {c['expr']} ({c['gloss']}): {V(c['last12'])} · {c['count']} keywords · top '{c['keywords'][0][0]}' {V(c['keywords'][0][1])}" for c in sel] or ["    (none passed — leave this country's note out)"]
        L.append("")
    L.append("## top words · sum of the keywords containing the word")
    for m in R["markets"]:
        L.append(f"- {m}: " + ", ".join(f"{w['word']} {V(w['last12'])}" for w in R["blocks"][m]["words"]["top"][:12]))
    L.append("")
    L.append("## top keywords")
    for m in R["markets"]:
        L.append(f"- {m}:")
        L += [f"    '{t['keyword']}': {V(t['last12'])} · {fmt_chg(t['ratio']) or 'n/a'}" for t in R["blocks"][m]["top"][:12]]
    return "\n".join(L) + "\n"


def cmd_enrich(a):
    R = load_json(a.result)
    W = Path(a.workdir)
    llm = load_json(a.llm) if a.llm and Path(a.llm).exists() else {}
    for k in ("category_brands", "competitors", "mode"):
        R.pop(k, None)
    R["unique_expr"] = unique_exprs(R, W, llm.get("unique_candidates") or {})
    R["themes"] = themes_of(R, llm.get("themes") or [])
    R["lang"] = a.lang
    dump_json(a.result, R)
    dg = W / "gm_digest.md"
    dg.write_text(digest(R, a.lang), encoding="utf-8")
    for m in R["markets"]:
        u = R["unique_expr"][m]
        print(f"{m}: feature expressions {len(u['selected'])}/{len(u['candidates'])} passed")
    T = R["themes"]
    for t in T["candidates"]:
        print(f"theme '{t['name']}': {'pass' if t['pass'] else 'fail'} · "
              + " · ".join(f"{m} {mavg(t['by_market'][m]['last12']):,}/mo ({t['by_market'][m]['count']} kw)" for m in R["markets"]))
        for m in R["markets"]:
            for l in t["by_market"][m]["leads"]:
                print(f"    {m} lead '{l['words'][0]}': {'pass' if l['pass'] else 'fail'} · {pct(l['share'])} here · "
                      + ", ".join(f"{o} {pct(v)}" for o, v in l["other_share"].items()))
    print(f"difference cards {len(T['selected'])} shown of {sum(1 for t in T['candidates'] if t['pass'])} passed / {len(T['candidates'])} topics proposed")
    for m in R["markets"]:
        c = T["coverage"][m]
        print(f"topics cover {m}: {pct(c['share'])} of the related search volume ({c['keywords']}/{c['of']} keywords)"
              + ("" if c["share"] >= TOPIC_COVER_MIN else f" · BELOW {pct(TOPIC_COVER_MIN)}"))
        print(f"    not in any topic (largest first): " + " | ".join(f"{k} {mavg(v):,}" for k, v in T["uncovered"][m]))
    print(f"topic table {'yes' if T['table'] else 'NO — add topics or matching words for the keywords listed above and run enrich again'}")
    print(f"sections · expression {'yes' if has_expr_section(R) else 'no'}"
          f" · theme {'yes' if has_theme_section(R) else 'no'}"
          f" · insight tags {allowed_tags(R)}")
    print(f"wrote {a.result} · {dg}")


# ─────────────────────────────────────────
# check — 문장 검사
# ─────────────────────────────────────────

BANNED = {
    "kr": ["시장 규모", "큰 시장", "시장 1위", "에만 있", "에만 나오", "에서만 검색", "고유 표현", "고유한 표현",
           "다른 국가에는 없", "다른 나라에는 없", "다른 국가에 없", "다른 나라에 없", "검색 습관"],
    "jp": ["市場規模", "最大の市場", "市場1位", "だけにある", "にしかない", "でしか検索", "固有の表現", "他の国にはない", "他国にはない"],
    "us": ["market size", "largest market", "biggest market", "only in ", "unique to", "exclusive to",
           "not searched in", "no other country", "nowhere else"],
}
SIMILAR = {"kr": ["비슷"], "jp": ["同程度", "ほぼ同じ", "同じくらい"], "us": ["about the same", "similar in size", "roughly equal", "on par"]}
QUOTED = re.compile(r"'[^'\n]*'|\"[^\"\n]*\"|「[^」\n]*」|『[^』\n]*』|‘[^’\n]*’|“[^”\n]*”")
# 영문에 붙은 숫자(브랜드 · 제품 이름의 일부)는 숫자로 보지 않는다
NUMTOK = re.compile(r"(?<![A-Za-z\d.,])[+\-−]?\d+(?:,\d{3})*(?:\.\d+)?\s?(?:만|万|K|M|%|배|倍|x|×)?(?![A-Za-z])")


def allowed_numbers(R, lang):
    S = set()

    def add_vol(x):
        if x is None:
            return
        v = mavg(x)
        S.add(fmt_vol(v, lang))
        S.add(str(v))
        S.add(f"{v:,}")

    def add_ratio(r):
        if r is not None:
            S.add(fmt_chg(r))
            S.add(fmt_chg(r).lstrip("+-"))

    for m in R["markets"]:
        b = R["blocks"][m]
        add_vol(b["size"]["last12"]); add_vol(b["size"]["prev12"]); add_ratio(b["size"]["ratio"])
        for r in b["spellings"]["rows"]:
            add_vol(r["last12"])
        for k in b["kept_keywords"]:
            add_vol(k["last12"]); add_vol(k["prev12"])
        for t in b["top"]:
            add_ratio(t["ratio"])
        for w in b["words"]["top"] + b["words"]["by_count"]:
            add_vol(w["last12"])
    for m, v in (R["compare"].get("relative_to_top") or {}).items():
        if v is not None:
            S.add(f"{v}%"); S.add(str(v))
    for m, v in (R.get("unique_expr") or {}).items():
        for c in v["selected"]:
            add_vol(c["last12"])
            for _, x in c["keywords"]:
                add_vol(x)
    for t in (R.get("themes") or {}).get("selected", []):
        for d in t["by_market"].values():
            add_vol(d["last12"])
            for l in d["leads"]:
                add_vol(l["last12"])
                for v in [l["share"], *l["other_share"].values()]:
                    S.add(pct(v)); S.add(pct(v).rstrip("%"))
    S.discard(None)
    return {s.replace(" ", "") for s in S}


def numbers_in(text):
    """문장 속 숫자 · 따옴표 안(검색어)과 날짜는 빼고 본다. 단위 없는 20 미만 정수는 개수로 보고 넘긴다."""
    t = QUOTED.sub(" ", re.sub(r"<[^>]+>", " ", str(text)))
    t = re.sub(r"\d{4}[-./]\d{1,2}(?:[-./]\d{1,2})?", " ", t)
    out = []
    for mt in NUMTOK.finditer(t):
        tok = mt.group(0).strip().replace(" ", "").replace("−", "-")
        bare = tok.lstrip("+-")
        if re.fullmatch(r"\d{1,2}", bare) and int(bare) < 20:
            continue
        if re.fullmatch(r"(19|20)\d\d", bare):
            continue
        out.append(tok)
    return out


def narrative_texts(N):
    out = [("overview", N.get("overview", ""))]
    for i, x in enumerate(N.get("insights") or []):
        out += [(f"insights[{i}].title", x.get("title", "")), (f"insights[{i}].text", x.get("text", "")),
                (f"insights[{i}].stat", " ".join(str(v) for v in (x.get("stat") or [])))]
    for key in ("expr_note",):
        for m, v in (N.get(key) or {}).items():
            out.append((f"{key}.{m}", v))
    for name, v in (N.get("theme_notes") or {}).items():
        v = v if isinstance(v, dict) else {}
        out += [(f"theme_notes.{name}.title", v.get("title", "")), (f"theme_notes.{name}.text", v.get("text", ""))]
    return out


def check_narrative(R, N, lang):
    errs = []
    ok = allowed_numbers(R, lang)
    tags = allowed_tags(R)
    ins = N.get("insights") or []
    if not N.get("overview"):
        errs.append("overview is empty")
    lo = min(2, len(tags))
    if not lo <= len(ins) <= len(INSIGHT_TAGS):
        errs.append(f"insights must have {lo}–{len(INSIGHT_TAGS)} cards (got {len(ins)})")
    used = []
    for i, x in enumerate(ins):
        if x.get("tag") not in tags:
            errs.append(f"insights[{i}].tag '{x.get('tag')}' — allowed here: {tags}")
        used.append(x.get("tag"))
        st = x.get("stat") or []
        if len(st) != 2 or not str(st[0]).strip() or not str(st[1]).strip():
            errs.append(f"insights[{i}].stat must be [value, label]")
        elif str(st[0]).replace(" ", "").replace("−", "-") not in ok and str(st[0]).replace(" ", "").lstrip("+-") not in ok:
            errs.append(f"insights[{i}].stat value '{st[0]}' is not a number from the digest")
        if not x.get("title") or not x.get("text"):
            errs.append(f"insights[{i}] needs title and text")
    if used and used[0] != "size":
        errs.append("the first insight must be tagged 'size'")
    for key in ("expr_note",):
        for m in (N.get(key) or {}):
            if m not in R["markets"] and not (key == "expr_note" and m == "top"):
                errs.append(f"{key}.{m} — unknown country")
    shown = [t["name"] for t in (R.get("themes") or {}).get("selected", [])]
    tn = N.get("theme_notes") or {}
    for name in tn:
        if name not in shown:
            errs.append(f"theme_notes '{name}' — not a theme the report shows (shown: {shown})")
    for name in shown:
        v = tn.get(name) if isinstance(tn.get(name), dict) else {}
        if not v.get("title") or not v.get("text"):
            errs.append(f"theme_notes '{name}' needs title and text")
        th = next(t for t in R["themes"]["selected"] if t["name"] == name)
        for m in R["markets"]:
            for l in th["by_market"][m]["leads"]:
                if not l["pass"]:
                    for w in l["words"]:
                        if w.lower() in str(v.get("title", "")).lower():
                            errs.append(f"theme_notes '{name}'.title: '{w}' did not pass as a word {m} leads with "
                                        f"(the other countries search the same thing) — do not put it in the title")
                elif m != lang:
                    for w in l["words"]:
                        if w.lower() in str(v.get("title", "")).lower():
                            errs.append(f"theme_notes '{name}'.title: '{w}' is written in {m}'s language — a title must read "
                                        f"in the report language alone, so write its meaning ('{l['gloss']}') instead; "
                                        f"the original stays in the text and in the card")
    has_tie = any(len(t) > 1 for t in R["compare"]["tiers"])
    for where, text in narrative_texts(N):
        low = str(text).lower()
        for w in BANNED[lang]:
            if w.lower() in low:
                errs.append(f"{where}: banned wording '{w.strip()}'")
        if "**" in str(text):
            errs.append(f"{where}: use <strong>…</strong>, not ** **")
        if not has_tie and where.startswith(("overview", "insights")):
            for w in SIMILAR[lang]:
                if w.lower() in low:
                    errs.append(f"{where}: '{w}' — no two countries are within 10% of each other")
        if where.endswith(".stat"):
            continue
        for tok in numbers_in(text):
            if tok not in ok and tok.lstrip("+-") not in ok:
                errs.append(f"{where}: number '{tok}' is not in the digest (put search terms in quotes · copy numbers exactly)")
    return errs


def cmd_check(a):
    R = load_json(a.result)
    N = load_json(a.narrative)
    lang = a.lang or R.get("lang") or "kr"
    errs = check_narrative(R, N, lang)
    if errs:
        print(f"❌ {len(errs)} problem(s) in {a.narrative} — fix the text and run check again:")
        for e in errs:
            print(f"  - {e}")
        raise SystemExit(1)
    print(f"✓ narrative OK · {len(N.get('insights') or [])} insights")


# ─────────────────────────────────────────
# CLI
# ─────────────────────────────────────────

def main():
    ap = argparse.ArgumentParser(description="Cross-country search comparison aggregator")
    sub = ap.add_subparsers(dest="cmd", required=True)
    langs = list(MARKETS)

    p = sub.add_parser("spellings")
    p.add_argument("--targets", required=True); p.add_argument("--workdir", required=True)
    p.add_argument("--lang", choices=langs, default="us"); p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_spellings)

    p = sub.add_parser("kwparams")
    p.add_argument("--targets", required=True); p.add_argument("--workdir", required=True)
    p.set_defaults(fn=cmd_kwparams)

    p = sub.add_parser("clean")
    p.add_argument("--targets", required=True); p.add_argument("--workdir", required=True)
    p.set_defaults(fn=cmd_clean)

    p = sub.add_parser("aggregate")
    p.add_argument("--targets", required=True); p.add_argument("--workdir", required=True)
    p.add_argument("--scope"); p.add_argument("--date", required=True); p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_aggregate)

    p = sub.add_parser("enrich")
    p.add_argument("--result", required=True); p.add_argument("--workdir", required=True)
    p.add_argument("--llm"); p.add_argument("--lang", choices=langs, required=True)
    p.set_defaults(fn=cmd_enrich)

    p = sub.add_parser("check")
    p.add_argument("--result", required=True); p.add_argument("--narrative", required=True)
    p.add_argument("--lang", choices=langs)
    p.set_defaults(fn=cmd_check)

    a = ap.parse_args()
    a.fn(a)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
