#!/usr/bin/env python3
"""weekly.py · 검색 수요 정기 점검의 주간 이슈 (선택 기능 · 기본 끔).

  weekly.py filter --workdir W --gt raw/gt_food_kr.json [--brand 이름] [--related "급상승어=raw/if_x.json" ...]
      Google Trends 지난 7일 급상승 목록(브라우저에서 옮긴 것)에서 등록 키워드·제품라인과
      실제로 붙은 것만 남긴다. 붙는 방법은 둘이다.
        text    급상승어와 등록 키워드(또는 제품라인)가 글자로 서로 포함된다
        related 급상승어의 연관 검색(intent_finder 결과)에 등록 키워드가 들어 있다
      남은 것이 없으면 그 사실을 한 줄로 알리고 끝낸다 (exit 3).

  weekly.py render --workdir W --spec weekly.json --lang kr [--terms ko_terms.json]
      LLM 이 쓴 weekly.json 으로 페이지를 만든다. 숫자는 원자료에서 data-src 와 함께 넣는다.
      리포트 언어가 kr 이고 이슈 시장이 jp/us 면 검색어 뒤에 한국어 뜻을 붙인다 ·
      번역 목록(--terms)에 없는 말이 하나라도 있으면 빌드를 멈추고 빠진 말을 모두 알린다.

  렌더할 때마다 그 주의 판정을 {WORKDIR}/state.json 의 brands.<브랜드>.weekly 에 저장한다 ·
  Google Trends 급상승은 지난 7일만 보여 주므로 지난주는 다시 볼 수 없다. 월간 보고가 이 기록을
  "주간에서 본 것의 후속" 칸에서 월 검색량으로 확인한다.

월 단위 스냅샷·달라진 것은 여기서 다시 내놓지 않는다 (월간 점검의 몫).
"""
import argparse, collections, html, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}
VERDICTS = ("direct", "via", "watch", "none", "hold")
SOURCES = ("category", "all", "issue_log", "monthly")
HTML_LANG = {"kr": "ko", "jp": "ja", "us": "en"}


def die(msg):
    print(f"✗ {msg}", file=sys.stderr)
    sys.exit(1)


def squash(s):
    return re.sub(r"\s+", "", str(s)).lower()


def load_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def brand_rows(w, brand):
    kw = load_json(Path(w) / "keywords.json")
    bs = kw["brands"]
    if brand:
        bs = [b for b in bs if b["brand"] == brand]
        if not bs:
            die(f"keywords.json 에 브랜드 '{brand}' 가 없습니다")
    elif len(bs) > 1:
        die("브랜드가 여럿입니다 · --brand 로 하나를 고르세요")
    return bs[0]


def cmd_filter(a):
    b = brand_rows(a.workdir, a.brand)
    terms = {r["keyword"] for r in b["rows"]} | {r["line"] for r in b["rows"] if r["line"] != "-"}
    tq = {t: squash(t) for t in terms}
    gt = load_json(a.gt)
    rel = {}
    for x in a.related or []:
        k, _, f = x.partition("=")
        d = load_json(f)
        d = d.get("data", d) if isinstance(d, dict) else d
        rel[k.strip()] = [r if isinstance(r, str) else r.get("keyword", "") for r in d]
    kept = []
    for it in gt["items"]:
        q = squash(it["keyword"])
        text = sorted(t for t, s in tq.items() if s and (q in s or s in q))
        related = sorted({t for r in rel.get(it["keyword"], []) for t, s in tq.items() if s and s in squash(r)})
        if text or related:
            kept.append({"keyword": it["keyword"], "bucket": it.get("bucket"), "news_url": it.get("news_url"),
                         "match_text": text[:8], "match_related": related[:8]})
    if not kept:
        L = load_json(HERE.parent / "labels" / f"regular-check.{a.lang}.json")
        print(L["w_none"])
        sys.exit(3)
    print(json.dumps({"source": gt.get("source"), "captured_at": gt.get("captured_at"),
                      "total": len(gt["items"]), "kept": kept}, ensure_ascii=False, indent=1))


# ───────────────────────── 렌더 ─────────────────────────

class Ctx:
    def __init__(self, w, lang, terms):
        self.raw = Path(w) / "raw"
        self.lang, self.terms, self.cache = lang, terms, {}
        self.missing = set()

    def load(self, f):
        if f not in self.cache:
            p = self.raw / f"{f}.json"
            if not p.exists():
                die(f"원자료 파일이 없습니다: raw/{f}.json")
            d = load_json(p)
            if isinstance(d, dict) and isinstance(d.get("data"), list):
                d = d["data"]
            self.cache[f] = d
        return self.cache[f]

    def series(self, f, kw):
        for r in self.load(f):
            if isinstance(r, dict) and r.get("keyword") == kw:
                return {m["month"]: (m["total"] if m.get("total") is not None else (m.get("gg") or 0) + (m.get("nv") or 0))
                        for m in r.get("monthly_volume") or []}
        die(f"원자료에 키워드 없음: {f}/{kw}")

    def T(self, kw, market):
        """검색어 표기 · 한국어 리포트에서 다른 시장 검색어면 뜻을 괄호로"""
        e = html.escape(kw)
        if self.lang == "kr" and market in ("jp", "us"):
            if kw not in self.terms:
                self.missing.add(kw)
                return e
            return f'{e} <span class="ko">({html.escape(self.terms[kw])})</span>'
        return e


def num(text, d):
    s = html.escape(json.dumps(d, ensure_ascii=False, separators=(",", ":")), quote=True)
    return f'<span class="num" data-src="{s}">{text}</span>'


def A(url, text):
    return f'<a class="src" href="{html.escape(url)}" target="_blank" rel="noopener">{text}</a>'


def butterfly(C, L, f, seed, market, nb=5, na=5, nf=2):
    """검색 여정: 씨앗 검색어 바로 앞 · 바로 다음 · 그다음 (주간 샘플 5판의 butterfly 를 옮김)"""
    paths = C.load(f)
    pv, nx, n2 = collections.Counter(), collections.Counter(), collections.defaultdict(collections.Counter)
    for p in paths:
        if seed in p:
            i = p.index(seed)
            if i > 0:
                pv[p[i - 1]] += 1
            if i + 1 < len(p):
                nx[p[i + 1]] += 1
                if i + 2 < len(p):
                    n2[p[i + 1]][p[i + 2]] += 1
    left, right = pv.most_common(nb), nx.most_common(na)
    mx = max([c for _, c in left + right] or [1])
    lab = lambda k: C.T(k, market)
    o = [f'<div class="bf"><div class="bfcol l"><h4>{html.escape(L["w_bf_before"])}</h4>']
    for k, c in left:
        o.append(f'<div class="bfr"><span class="bl">{lab(k)}</span><span class="bn">{num(f"{c:,}", {"k": "pathb", "f": f, "seed": seed, "q": k})}</span>'
                 f'<div class="bt"><i style="width:{max(3, c / mx * 100):.0f}%"></i></div></div>')
    o.append(f'</div><div class="bfseed"><span>{lab(seed)}</span></div><div class="bfcol r"><h4>{html.escape(L["w_bf_after"])} <small>→ {html.escape(L["w_bf_then"])}</small></h4>')
    for k, c in right:
        fol = "".join(f'<span class="fol">→ {lab(k2)} {num(f"{c2:,}", {"k": "path2", "f": f, "seed": seed, "q": k, "q2": k2})}</span>'
                      for k2, c2 in n2[k].most_common(nf))
        o.append(f'<div class="bfr"><div class="bt"><i style="width:{max(3, c / mx * 100):.0f}%"></i></div>'
                 f'<span class="bn">{num(f"{c:,}", {"k": "path", "f": f, "seed": seed, "q": k})}</span>'
                 f'<span class="bl">{lab(k)}{f"<span class=fols>{fol}</span>" if fol else ""}</span></div>')
    o.append("</div></div>")
    return "".join(o)


def cluster_tiles(C, L, cf, ki, clusters, month, market):
    """클러스터 묶음을 크기순 타일로 · 이름은 LLM 이 붙인 해석 (주간 샘플 5판의 cluster_tiles 를 옮김)"""
    comm = C.load(cf)["communities"]
    have = {r["keyword"] for r in C.load(ki)}
    rows = []
    for cid, name, ex in clusters:
        cid = str(cid)
        if cid not in comm:
            die(f"클러스터 {cf} 에 묶음 {cid} 가 없습니다")
        tot = sum(C.series(ki, k).get(month, 0) for k in comm[cid] if k in have)
        rows.append((tot, cid, name, ex))
    mx = max([r[0] for r in rows] or [1]) or 1
    o = ['<div class="ctiles">']
    for tot, cid, name, ex in sorted(rows, key=lambda r: -r[0]):
        chips = "".join(f'<span class="chip">{C.T(k, market)}</span>' for k in ex)
        meta = (html.escape(L["w_cl_meta"]).replace("{n}", num(str(len(comm[cid])), {"k": "ccount", "f": cf, "c": cid}))
                .replace("{m}", f"<time>{month}</time>").replace("{v}", num(f"{tot:,}", {"k": "csum", "f": cf, "ki": ki, "c": cid, "m": month})))
        o.append(f'<div class="ctile"><b>{html.escape(name)}</b><div class="track"><div class="fill" style="width:{max(2, tot / mx * 100):.1f}%"></div></div>'
                 f'<span class="cmeta">{meta}</span><span class="chips">{chips}</span></div>')
    o.append("</div>")
    return "".join(o)


LOOSE = re.compile(r"\d{1,3}(?:,\d{3})+|\d{3,}|\d+(?:\.\d+)?\s*%")


def plain(s, where):
    if LOOSE.search(s or ""):
        die(f"weekly.json {where}: 숫자를 글로 쓰지 마세요 (근거 검색량은 evidence 로) → {s!r}")
    return html.escape(s or "")


CSS_EXTRA = """
.chart{width:100%;height:auto;display:block}.tick{fill:var(--muted);font-size:10px;font-family:var(--mono)}.bar-on{fill:var(--accent)}.bar-off{fill:var(--line)}
.card.wk>summary{display:flex;flex-direction:column;align-items:flex-start;gap:6px}
.card .body h4{margin:6px 0 0;font-size:14px}
.ko{color:var(--muted);font-size:.92em;font-weight:400}
.vd{display:inline-block;font-size:12px;font-weight:700;padding:2px 9px;border-radius:999px;margin-right:6px}
.vd.direct{color:var(--ok);background:var(--ok-bg)}.vd.via{color:var(--part);background:var(--part-bg)}
.vd.watch{color:var(--accent);background:var(--chip)}.vd.none,.vd.hold{color:var(--muted);background:var(--chip)}
.bf{display:grid;grid-template-columns:1fr auto 1fr;gap:12px;align-items:center}
.bfcol{display:flex;flex-direction:column;gap:8px;min-width:0}.bfcol h4{margin:0;font-size:13px;color:var(--muted);font-weight:600}
.bfcol.l h4,.bfcol.l .bl{text-align:right}
.bfr{display:grid;gap:8px;align-items:center;font-size:13px}.bfcol.l .bfr{grid-template-columns:1fr 36px 70px}.bfcol.r .bfr{grid-template-columns:70px 36px 1fr}
.bt{height:12px;background:var(--chip);border-radius:3px;position:relative;overflow:hidden}.bt i{position:absolute;top:0;bottom:0;background:var(--accent);border-radius:3px}
.bfcol.l .bt i{right:0}.bfcol.r .bt i{left:0}.bn{font-family:var(--mono);text-align:center}
.bfseed span{display:inline-block;background:var(--fg);color:var(--bg);font-weight:700;padding:10px 12px;border-radius:8px;font-size:14px;text-align:center;max-width:160px}
.bfseed .ko{color:inherit;opacity:.8}.fols{display:block;margin-top:2px}.fol{display:block;font-size:12px;color:var(--muted)}
.ctiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:10px}
.ctile{border:1px solid var(--line);border-radius:8px;padding:12px;display:flex;flex-direction:column;gap:6px;background:var(--panel);font-size:14px;min-width:0}
.track{height:10px;background:var(--chip);border-radius:3px;overflow:hidden}.fill{height:100%;background:var(--accent)}
.cmeta{font-size:12px;color:var(--muted)}.chips{display:flex;flex-wrap:wrap;gap:4px}
.chip{font-size:12px;border:1px solid var(--line);border-radius:999px;padding:2px 8px;overflow-wrap:anywhere}
@media (max-width:640px){.bf{grid-template-columns:1fr}.bfcol.l h4,.bfcol.l .bl{text-align:left}.bfcol.l .bfr{grid-template-columns:70px 36px 1fr}.bfcol.l .bt{order:-2}.bfcol.l .bn{order:-1}.bfcol.l .bt i{left:0;right:auto}}
"""


def cmd_render(a):
    sys.path.insert(0, str(HERE))
    import rc  # 같은 토큰·스타일을 쓴다
    w = Path(a.workdir)
    spec = load_json(a.spec)
    L = load_json(HERE.parent / "labels" / f"regular-check.{a.lang}.json")
    terms = load_json(a.terms) if a.terms else {}
    C = Ctx(w, a.lang, terms)
    esc = html.escape
    home = spec.get("market", "kr")
    issues = spec.get("issues", [])
    cards = []
    for i, it in enumerate(issues):
        v, s, mk = it.get("verdict"), it.get("source"), it.get("market", home)
        if v not in VERDICTS:
            die(f"issues[{i}].verdict 는 {VERDICTS} 중 하나")
        if s not in SOURCES:
            die(f"issues[{i}].source 는 {SOURCES} 중 하나 · 이슈의 출처를 반드시 밝힙니다")
        if s == "issue_log":
            rec = next((x for x in C.load(it["tf_file"]) if x.get("keyword") == it["keyword"]), None)
            if not rec:
                die(f"issues[{i}]: 이슈 기록 {it['tf_file']} 에 '{it['keyword']}' 가 없습니다")
            if not it.get("news"):
                links = [u for u in rec.get("source_links") or [] if "?" not in u and "%" not in u][:2]
                it["news"] = [{"url": u, "title": f'{L["w_news"]} {n + 1}'} for n, u in enumerate(links)]
        if not it.get("news") and s != "monthly":
            die(f"issues[{i}]: 급상승 목록·이슈 기록에서 온 이슈에는 뉴스 링크(news)가 있어야 합니다")
        gtb = ""
        if s in ("category", "all"):
            gtb = f' · {esc(L["w_trend_bucket"])} {num(esc(next((x["bucket"] for x in C.load(it["gt_file"])["items"] if x["keyword"] == it["keyword"]), "?")), {"k": "gt", "f": it["gt_file"], "q": it["keyword"]})}'
        if s == "issue_log":
            gtb = f' · {esc(L["w_recorded"])} {num(esc((rec.get("index_date") or rec.get("recorded_at") or "")[:10]), {"k": "tfdate", "f": it["tf_file"], "q": it["keyword"]})}'
        ev = ", ".join(f'{C.T(k, mk)} {num(f"{C.series(f, k).get(m, 0):,}", {"k": "vol", "f": f, "q": k, "m": m})} (<time>{m}</time>)'
                       for f, k, m in it.get("evidence", []))
        news = " · ".join(A(n["url"], esc(n.get("title") or n["url"])) for n in it.get("news", []))
        body = [f'<dl class="ev"><dt>{esc(L["w_reason"])}</dt><dd>{plain(it.get("reason"), f"issues[{i}].reason")}</dd>',
                f'<dt>{esc(L["w_evidence"])}</dt><dd>{ev or "—"}</dd>']
        if news:
            body.append(f'<dt>{esc(L["w_news"])}</dt><dd>{news}</dd>')
        if it.get("check"):
            body.append(f'<dt>{esc(L["w_check"])}</dt><dd>{", ".join(C.T(q, mk) for q in it["check"])}</dd>')
        if it.get("add_terms"):
            body.append(f'<dt>{esc(L["w_add_terms"])}</dt><dd>{", ".join(C.T(q, mk) for q in it["add_terms"])}</dd>')
        body.append("</dl>")
        deep = it.get("deep")
        if deep:
            body.append(f'<h4>{esc(L["w_deep"])}</h4>')
            if deep.get("pf"):
                body.append(butterfly(C, L, deep["pf"], deep["seed"], mk))
            if deep.get("cf"):
                body.append(f'<h4>{esc(L["w_clusters"])}</h4>' + cluster_tiles(C, L, deep["cf"], deep["ki"], deep["clusters"], deep["month"], mk))
        mkl = "" if mk == home else f' <span class="tag">{esc(L["market_" + mk])}</span>'
        cards.append(f'<details class="card wk"{" open" if (i == 0 or deep) else ""}><summary><span><span class="vd {v}">{esc(L["w_verdict_" + v])}</span>'
                      f'<span class="tag">{esc(L["w_source"])}: {esc(L["w_src_" + s])}</span>{mkl}'
                      f'<span class="more"><span class="o">{esc(L["open"])}</span><span class="c">{esc(L["close"])}</span></span></span>'
                      f'<span class="it">{C.T(it["keyword"], mk)}</span><span class="is">{" · ".join(x for x in (plain(it.get("summary"), f"issues[{i}].summary"), gtb.lstrip(" ·")) if x)}</span></summary>'
                      f'<div class="body">{"".join(body)}</div></details>')
    if C.missing:
        die("번역 목록에 없는 검색어가 있습니다 · ko_terms.json 에 넣고 다시 실행하세요:\n  " + "\n  ".join(sorted(C.missing)))
    m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})\s*~\s*(\d{4}-\d{2}-\d{2})", spec["week"])
    if not m:
        die("weekly.json week 는 'YYYY-MM-DD~YYYY-MM-DD' 로 적어 주세요")
    wfrom, wto = m.groups()
    daily = ""
    if spec.get("daily"):
        dsp = spec["daily"]
        ser = C.load(dsp["file"])["series"][dsp["term"]]
        xs = [v for d, v in ser.items() if wfrom <= d <= wto]
        if not xs:
            die("daily: 이번 주 날짜의 일별 값이 없습니다")
        avg = num(str(round(sum(xs) / len(xs))), {"k": "gtavg", "f": dsp["file"], "term": dsp["term"], "a": wfrom, "b": wto})
        daily = (f'<div class="ans"><h3>{esc(L["w_daily"])} · {C.T(dsp["term"], home)}</h3>'
                 f'<p class="small muted">{esc(L["w_daily_note"]).replace("{avg}", avg)}</p>{daily_bars(ser, wfrom, wto)}</div>')
    todo = "".join(f"<li>{plain(t, 'todo')}</li>" for t in spec.get("todo", []))
    main = daily + ("".join(cards) if cards else f'<p class="muted">{esc(L["w_none"])}</p>')
    if todo:
        main += f'<section><h2 class="chap"><span>{esc(L["w_todo"])}</span></h2><ul>{todo}</ul><p class="small muted">{esc(L["w_todo_note"])}</p></section>'
    week = f'<time>{esc(spec["week"])}</time>'
    head = (f'<div class="dash-card"><div class="dash-cover"><div class="dash-eyebrow">{esc(L["w_eyebrow"])}</div>'
            f'<h1 class="dash-title">{esc(L["w_title"]).replace("{brand}", esc(spec["brand"])).replace("{week}", week)}</h1></div>'
            f'<dl class="meta"><div><dt>{esc(L["meta_market"])}</dt><dd>{esc(L["market_" + home])}</dd></div>'
            f'<div><dt>{esc(L["meta_fetched"])}</dt><dd><time>{esc(spec.get("captured_at", ""))}</time></dd></div>'
            f'<div><dt>{esc(L["meta_verify"])}</dt><dd><span id="vstamp">{esc(L["verify_pending"])}</span></dd></div></dl></div>')
    page = (f'<!doctype html><html lang="{HTML_LANG[a.lang]}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta name="rc-lang" content="{a.lang}"><meta name="rc-market" content="{home}"><meta name="rc-brand" content="{esc(spec["brand"])}">'
            f'<meta name="rc-skill" content="{SKILL["name"]} {SKILL["version"]}">'
            f'<title>{esc(L["w_eyebrow"])} · {esc(spec["brand"])}</title><style>{rc.CSS}{CSS_EXTRA}</style></head>'
            f'<body><div class="wrap">{head}<section>{main}</section></div><script>{rc.JS}</script></body></html>')
    out = w / "out" / rc.slug(spec["brand"])
    out.mkdir(parents=True, exist_ok=True)
    p = out / f"weekly_{re.sub(r'[^0-9-]+', '_', spec['week']).strip('_')}.html"
    p.write_text(page, encoding="utf-8")
    save_week(w, spec, wfrom, wto)
    print(f"✓ {p.relative_to(w)} · 이슈 {len(cards)}개 · 숫자 {page.count('data-src=')}개 · state.json 에 이번 주 저장")


def save_week(w, spec, wfrom, wto):
    """이번 주 판정을 상태 파일에 남긴다 · 같은 주를 다시 돌리면 덮어쓴다"""
    sp = Path(w) / "state.json"
    st = load_json(sp) if sp.exists() else {"schema": 1, "skill": SKILL["name"], "market": spec.get("market", "kr"), "settings": {}, "brands": {}}
    bs = st.setdefault("brands", {}).setdefault(spec["brand"], {"runs": [], "watch": [], "actions": [], "weekly": []})
    entry = {"week": spec["week"], "from": wfrom, "to": wto,
             "issues": [{"keyword": it["keyword"], "verdict": it["verdict"], "source": it["source"],
                         "market": it.get("market", spec.get("market", "kr")),
                         "check": it.get("check", []), "add_terms": it.get("add_terms", [])}
                        for it in spec.get("issues", [])]}
    bs["weekly"] = [x for x in bs.get("weekly", []) if x.get("week") != spec["week"]] + [entry]
    bs["weekly"].sort(key=lambda x: x["from"])
    sp.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def daily_bars(ser, a, b, w=520, h=110):
    """일별 관심도 막대 · 이번 주만 진하게 (시뮬레이션 샘플의 gt_bars 를 옮김)"""
    ds = sorted(ser)
    bw = (w - 20) / max(len(ds), 1)
    o = [f'<svg viewBox="0 0 {w} {h}" class="chart" role="img" aria-hidden="true">']
    for i, d in enumerate(ds):
        bh = (h - 30) * ser[d] / 100
        o.append(f'<rect x="{10 + i * bw + 1:.1f}" y="{h - 20 - bh:.1f}" width="{max(bw - 2, 1):.1f}" height="{bh:.1f}" class="{"bar-on" if a <= d <= b else "bar-off"}"/>')
        if i % 7 == 0:
            o.append(f'<text x="{10 + i * bw + bw / 2:.1f}" y="{h - 6}" text-anchor="middle" class="tick">{int(d[5:7])}/{int(d[8:10])}</text>')
    o.append("</svg>")
    return "".join(o)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("filter")
    s.add_argument("--workdir", required=True)
    s.add_argument("--gt", required=True)
    s.add_argument("--brand")
    s.add_argument("--lang", default="kr", choices=["kr", "jp", "us"])
    s.add_argument("--related", nargs="*")
    s = sp.add_parser("render")
    s.add_argument("--workdir", required=True)
    s.add_argument("--spec", required=True)
    s.add_argument("--lang", default="kr", choices=["kr", "jp", "us"])
    s.add_argument("--terms")
    a = ap.parse_args()
    {"filter": cmd_filter, "render": cmd_render}[a.cmd](a)


if __name__ == "__main__":
    main()
