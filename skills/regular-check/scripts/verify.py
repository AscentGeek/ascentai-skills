#!/usr/bin/env python3
"""verify.py · 점검 화면(월간 check_*.html · 주간 weekly_*.html)의 숫자와 링크를 원자료와 다시 대조한다.

rc.py · weekly.py 와 계산 코드를 공유하지 않는다. 같은 버그가 양쪽에 숨지 않게 하려는 것이다.
공유하는 것은 기준값(config.json)과 라벨(labels/) 뿐이다.

  python3 verify.py --workdir W out/샘표/check_2026-11.html [--stamp]

실패로 치는 것
  - data-src 로 다시 계산한 값과 화면 값이 다르다
  - 비교 달 값이 작은데(small_base 미만) % 를 썼다 · 구간 시장에서 한 구간 이내인데 % 를 썼다
  - 같은 48개월 값(오타 변형)을 합계에 두 번 넣었다
  - 출처 표시 없이 본문에 적힌 숫자 (세 자리 이상 · 천 단위 쉼표 · %)
  - 원자료 파일 어디에도 없는 링크 (class="src")
--stamp 를 주면 화면 머리의 검증 칸에 결과를 적는다. exit 0 통과 · 1 실패
"""
import argparse, collections, csv, html, json, math, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CFG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))


class Src:
    def __init__(self, w):
        self.w = Path(w)
        self.raw = self.w / "raw"
        self.cache = {}

    def load(self, f):
        if f not in self.cache:
            p = self.raw / f"{f}.json"
            if not p.exists():
                raise LookupError(f"원자료 파일 없음: {f}.json")
            d = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("data"), list):
                d = d["data"]
            self.cache[f] = d
        return self.cache[f]

    def series(self, f, kw):
        for r in self.load(f):
            if isinstance(r, dict) and r.get("keyword") == kw:
                out = {}
                for m in r.get("monthly_volume") or []:
                    t = m.get("total")
                    out[m["month"]] = t if t is not None else (m.get("gg") or 0) + (m.get("nv") or 0)
                return out
        raise LookupError(f"원자료에 키워드 없음: {f}/{kw}")

    def all_keywords(self):
        ks = set()
        for p in self.raw.glob("*.json"):
            d = self.load(p.stem)
            if isinstance(d, list) and d and isinstance(d[0], dict) and "monthly_volume" in d[0]:
                ks.update(r.get("keyword") for r in d)
        return ks


def step(v):
    bs = CFG["buckets"]
    return -1 if v <= 0 else min(range(len(bs)), key=lambda i: abs(math.log(bs[i]) - math.log(v)))


def expect(d, S, ctx):
    k = d["k"]
    small = CFG["thresholds"]["small_base"]
    if k == "vol":
        return f'{S.series(d["f"], d["q"]).get(d["m"], 0):,}'
    if k in ("pct", "band"):
        s = S.series(d["f"], d["q"])
        a, b = s.get(d["a"], 0), s.get(d["b"], 0)
        if b < small:
            raise ValueError(f"비교 달 값 {b} 이 {small} 미만인데 변화율을 표시함")
        within = abs(step(a) - step(b)) <= 1
        if ctx["market"] in CFG["bucket_markets"]:
            if k == "pct" and within:
                raise ValueError("구간 시장에서 한 구간 이내 차이를 % 로 표시함")
            if k == "band" and not within:
                raise ValueError("한 구간을 넘는 차이를 '변화 없음 범위'로 표시함")
        elif k == "band":
            raise ValueError("구간 시장이 아닌데 '변화 없음 범위'를 씀")
        return ctx["L"]["band"] if k == "band" else f"{round((a / b - 1) * 100):+d}%"
    if k in ("sum", "sumpct"):
        sers = [S.series(f, q) for f, q in d["i"]]
        sig = [json.dumps(sorted(s.items())) for s in sers if any(s.values())]
        if len(sig) != len(set(sig)):
            raise ValueError("48개월 값이 같은 키워드(오타 변형)를 합계에 두 번 넣음")
        if k == "sum":
            return f'{sum(s.get(d["m"], 0) for s in sers):,}'
        a = sum(s.get(d["a"], 0) for s in sers)
        b = sum(s.get(d["b"], 0) for s in sers)
        if b < small:
            raise ValueError(f"합계 비교 값 {b} 이 {small} 미만인데 변화율을 표시함")
        return f"{round((a / b - 1) * 100):+d}%"
    if k == "cfg":
        if d.get("sec"):
            return f'{CFG[d["sec"]][d["key"]]:,}'
        v = CFG["thresholds"][d["key"]]
        return f"{v:,}%" if d["key"] == "change_pct" else f"{v:,}"
    if k in ("ratio", "sumratio"):
        if k == "ratio":
            s = S.series(d["f"], d["q"])
            a, b = s.get(d["a"], 0), s.get(d["b"], 0)
        else:
            sers = [S.series(f, q) for f, q in d["i"]]
            sig = [json.dumps(sorted(x.items())) for x in sers if any(x.values())]
            if len(sig) != len(set(sig)):
                raise ValueError("48개월 값이 같은 키워드(오타 변형)를 합계에 두 번 넣음")
            a = sum(x.get(d["a"], 0) for x in sers)
            b = sum(x.get(d["b"], 0) for x in sers)
        if b < small:
            raise ValueError(f"비교 값 {b} 이 {small} 미만인데 배수를 표시함")
        x = a / b
        return ctx["L"]["ratio_fmt"].replace("{x}", f"{x:.0f}" if x >= 10 else (f"{x:.1f}" if x >= 0.1 else f"{x:.2f}"))
    if k == "demo":
        rec = next((r for r in S.load(d["f"]) if isinstance(r, dict) and r.get("keyword") == d["q"]), None)
        if not rec or d["fld"] not in (rec.get("demography") or {}):
            raise LookupError(f'연령·성별 값 없음: {d["q"]}/{d["fld"]}')
        return f'{round(rec["demography"][d["fld"]])}%'
    if k == "gtavg":
        ser = S.load(d["f"])["series"][d["term"]]
        xs = [v for day, v in ser.items() if d["a"] <= day <= d["b"]]
        if not xs:
            raise LookupError("기간 안에 일별 값이 없음")
        return str(round(sum(xs) / len(xs)))
    if k == "tfdate":
        rec = next((r for r in S.load(d["f"]) if r.get("keyword") == d["q"]), None)
        if not rec:
            raise LookupError(f'이슈 기록에 없음: {d["q"]}')
        return (rec.get("index_date") or rec.get("recorded_at") or "")[:10]
    if k in ("nkw", "nlines", "nmore"):
        rows = next(b["rows"] for b in ctx["kw"]["brands"] if b["brand"] == d["brand"])
        if k == "nkw":
            return str(len(rows))
        if k == "nlines":
            return str(len({r["line"] for r in rows}))
        have = {x.lower() for x in S.all_keywords() if x}
        n = sum(1 for r in rows if (r[d["unit"]] or "-") == d["key"] and r["group"] == d["g"] and r["keyword"].lower() in have)
        return str(n - d["shown"])
    if k == "gt":
        hit = [x for x in S.load(d["f"])["items"] if x["keyword"] == d["q"]] if isinstance(S.load(d["f"]), dict) else []
        if not hit:
            raise LookupError(f'급상승 목록에 없음: {d["q"]}')
        return hit[0]["bucket"]
    if k in ("pathb", "path", "path2"):
        n = 0
        for p in S.load(d["f"]):
            if d["seed"] not in p:
                continue
            i = p.index(d["seed"])
            if k == "pathb" and i > 0 and p[i - 1] == d["q"]:
                n += 1
            if k == "path" and i + 1 < len(p) and p[i + 1] == d["q"]:
                n += 1
            if k == "path2" and i + 2 < len(p) and p[i + 1] == d["q"] and p[i + 2] == d["q2"]:
                n += 1
        return f"{n:,}"
    if k == "ccount":
        return str(len(S.load(d["f"])["communities"][d["c"]]))
    if k == "csum":
        tot = 0
        for q in S.load(d["f"])["communities"][d["c"]]:
            try:
                tot += S.series(d["ki"], q).get(d["m"], 0)
            except LookupError:
                pass
        return f"{tot:,}"
    if k == "stamp":
        return None
    raise ValueError(f"모르는 종류: {k}")


SPAN = re.compile(r'<span class="num" data-src="([^"]+)">(.*?)</span>', re.S)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", required=True)
    ap.add_argument("page")
    ap.add_argument("--stamp", action="store_true")
    a = ap.parse_args()
    S = Src(a.workdir)
    page = Path(a.page)
    doc = page.read_text(encoding="utf-8")
    lang = re.search(r'<meta name="rc-lang" content="(\w+)"', doc).group(1)
    market = re.search(r'<meta name="rc-market" content="(\w+)"', doc).group(1)
    L = json.loads((HERE.parent / "labels" / f"regular-check.{lang}.json").read_text(encoding="utf-8"))
    kwp = Path(a.workdir) / "keywords.json"
    ctx = {"L": L, "market": market, "kw": json.loads(kwp.read_text(encoding="utf-8")) if kwp.exists() else {"brands": []}}
    bad, kinds, n = [], collections.Counter(), 0
    for raw_src, shown in SPAN.findall(doc):
        d = json.loads(html.unescape(raw_src))
        kinds[d["k"]] += 1
        try:
            want = expect(d, S, ctx)
        except Exception as e:
            bad.append({"src": d, "shown": html.unescape(shown), "problem": str(e)})
            continue
        if want is None:
            continue
        n += 1
        if html.unescape(re.sub(r"<[^>]+>", "", shown)) != want:
            bad.append({"src": d, "shown": html.unescape(shown), "raw": want})
    body = re.sub(r"<style.*?</style>|<script.*?</script>|<textarea.*?</textarea>|<svg.*?</svg>|<time>.*?</time>|<title>.*?</title>|<head>.*?</head>", " ", doc, flags=re.S)
    body = SPAN.sub(" ", body)
    body = re.sub(r"<[^>]+>", " ", body)
    loose = sorted(set(re.findall(r"(?<![\w.#-])(?:\d{1,3}(?:,\d{3})+|\d{3,}|\d+(?:\.\d+)?\s*%)(?![\w])", html.unescape(body))))
    for x in loose:
        bad.append({"src": "unsourced", "shown": x, "problem": "출처 표시 없는 숫자"})
    blob = "".join(p.read_text(encoding="utf-8") for p in sorted(S.raw.glob("*.json")))
    links = [html.unescape(u) for u in re.findall(r'<a class="src" href="([^"#][^"]*)"', doc)]
    badlinks = [u for u in links if u not in blob and json.dumps(u)[1:-1] not in blob]
    for u in badlinks:
        bad.append({"src": "link", "shown": u, "problem": "원자료에 없는 주소"})
    res = {"page": page.name, "checked": n, "links_checked": len(links), "failed": len(bad),
           "by_kind": dict(kinds), "problems": bad}
    (page.parent / f"{page.stem}.verify.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "problems"}, ensure_ascii=False))
    for p in bad[:30]:
        print("  ✗", json.dumps(p, ensure_ascii=False))
    if a.stamp:
        if bad:
            txt = html.escape(L["verify_fail"]).replace("{n}", f'<span class="num" data-src="{html.escape(json.dumps({"k": "stamp"}))}">{len(bad)}</span>')
        else:
            sp = lambda v: f'<span class="num" data-src="{html.escape(json.dumps({"k": "stamp"}))}">{v:,}</span>'
            txt = html.escape(L["verify_ok"]).replace("{n}", sp(n)).replace("{m}", sp(len(links)))
        doc2 = re.sub(r'<span id="vstamp">.*?</span>(?=</dd>)', f'<span id="vstamp">{txt}</span>', doc, count=1, flags=re.S)
        page.write_text(doc2, encoding="utf-8")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
