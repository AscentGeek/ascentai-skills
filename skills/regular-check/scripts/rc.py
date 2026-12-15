#!/usr/bin/env python3
"""rc.py · 검색 수요 정기 점검 (lm-regular-check) 월간 본체.

LLM 은 MCP 를 부르고 notes.json(읽기·원인·지켜볼 목록)만 쓴다. 표·요약·숫자·상태 파일은
이 스크립트가 원자료(raw/)에서 만든다. 화면의 모든 숫자에는 data-src 를 달고,
verify.py 가 이 파일과 코드를 공유하지 않고 다시 대조한다.

  rc.py ingest  --in <csv|tsv|txt|xlsx> [--sheet 이름] [--brand 이름] [--brands A,B] --workdir W
  rc.py plan    --workdir W [--market kr]
  rc.py request --workdir W [--market kr]          keyword_info 호출 파라미터(1,000개씩)
  rc.py changes --workdir W [--market kr]          달라진 것 + 원인 찾기 대상
  rc.py build   --workdir W [--market kr] [--lang kr] [--actions actions.csv] [--run-at YYYY-MM-DD]

작업 폴더(W):
  keywords.json   ingest 결과          raw/ki_main_NN.json  keyword_info 원자료 (그 밖의 raw/*.json 은 원인 찾기 원자료)
  notes.json      LLM 이 쓰는 읽기      state.json           이어받을 파일 (이전 점검이 있으면 읽고, 새 값으로 다시 쓴다)
  out/<브랜드>/snapshot_<월>.csv · check_<월>.html
표준 라이브러리만 쓴다.
"""
import argparse, csv, html, io, json, math, os, re, sys, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
CFG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
SKILL = {"name": "__SKILL_NAME__", "version": "__SKILL_VERSION__"}
GROUPS = ("ours", "competitor", "category", "watch")


def die(msg):
    print(f"✗ {msg}", file=sys.stderr)
    sys.exit(1)


def labels(lang):
    p = HERE.parent / "labels" / f"regular-check.{lang}.json"
    if not p.exists():
        die(f"리포트 언어 라벨이 없습니다: {p.name}")
    return json.loads(p.read_text(encoding="utf-8"))


def clean(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


# ───────────────────────── 입력 읽기 ─────────────────────────

def read_xlsx(path, sheet=None):
    """xlsx 를 표준 라이브러리로 읽는다 (첫 시트 또는 이름으로 고른 시트)."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
          "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
    z = zipfile.ZipFile(path)
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
            shared.append("".join(t.text or "" for t in si.iter(f"{{{ns['m']}}}t")))
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    rmap = {r.get("Id"): r.get("Target") for r in rels}
    sheets = [(s.get("name"), rmap[s.get(f"{{{ns['r']}}}id")]) for s in wb.find("m:sheets", ns)]
    pick = next((t for n, t in sheets if sheet and n == sheet), None) or sheets[0][1]
    pick = pick.lstrip("/")
    pick = pick if pick.startswith("xl/") else "xl/" + pick
    rows = []
    for row in ET.fromstring(z.read(pick)).iter(f"{{{ns['m']}}}row"):
        cells = {}
        for c in row.findall("m:c", ns):
            col = re.match(r"[A-Z]+", c.get("r")).group(0)
            idx = 0
            for ch in col:
                idx = idx * 26 + ord(ch) - 64
            t = c.get("t")
            if t == "inlineStr":
                v = "".join(x.text or "" for x in c.iter(f"{{{ns['m']}}}t"))
            else:
                ve = c.find("m:v", ns)
                v = "" if ve is None else ve.text or ""
                if t == "s" and v:
                    v = shared[int(v)]
            cells[idx - 1] = v
        if cells:
            rows.append([cells.get(i, "") for i in range(max(cells) + 1)])
    return rows


def read_table(path, sheet=None):
    p = Path(path)
    if p.suffix.lower() in (".xlsx", ".xlsm"):
        return read_xlsx(p, sheet)
    text = p.read_text(encoding="utf-8-sig")
    first = text.splitlines()[0] if text.strip() else ""
    delim = "\t" if "\t" in first else ","
    return [r for r in csv.reader(io.StringIO(text), delimiter=delim) if any(clean(x) for x in r)]


def norm_key(s):
    return re.sub(r"[\s_]+", "", str(s)).lower()


def alias_map(section):
    out = {}
    for k, vals in CFG[section].items():
        if k.startswith("_"):
            continue
        for v in vals:
            out[norm_key(v)] = k
    return out


def cmd_ingest(a):
    rows = read_table(a.input, a.sheet)
    if not rows:
        die("키워드 목록이 비어 있습니다")
    hmap = alias_map("headers")
    head = [hmap.get(norm_key(h)) for h in rows[0]]
    if "keyword" not in head:
        die("키워드 열을 찾지 못했습니다 · 머리글에 '키워드'(keyword · キーワード) 가 있어야 합니다. "
            f"받은 머리글: {rows[0]}")
    gmap = alias_map("groups")
    brands, problems = {}, []
    for i, r in enumerate(rows[1:], start=2):
        rec = {h: clean(r[j]) if j < len(r) else "" for j, h in enumerate(head) if h}
        kw = rec.get("keyword", "")
        if not kw:
            continue
        g = gmap.get(norm_key(rec.get("group", "")))
        if not g:
            problems.append(f"{i}행 '{kw}': 묶음 값 '{rec.get('group', '')}' 을 모릅니다 (우리/경쟁사/카테고리/지켜보는 것)")
            continue
        brand = rec.get("brand") or a.brand or "brand"
        if a.brands and brand not in a.brands:
            continue
        line = rec.get("line") or "-"
        b = brands.setdefault(brand, {"brand": brand, "rows": [], "_seen": set()})
        key = kw.lower()
        if key in b["_seen"]:
            continue
        b["_seen"].add(key)
        b["rows"].append({"line": line, "group": g, "item": rec.get("item", ""), "keyword": kw})
    if problems:
        die("목록을 고쳐 주세요:\n  " + "\n  ".join(problems[:20]))
    if not brands:
        die("읽은 키워드가 없습니다")
    for b in brands.values():
        b.pop("_seen")
    w = Path(a.workdir)
    w.mkdir(parents=True, exist_ok=True)
    out = {"source": Path(a.input).name, "has_item": "item" in head,
           "brands": list(brands.values())}
    (w / "keywords.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for b in brands.values():
        lines = sorted({r["line"] for r in b["rows"]})
        cnt = {g: sum(r["group"] == g for r in b["rows"]) for g in GROUPS}
        print(f"✓ {b['brand']}: 키워드 {len(b['rows'])}개 · 제품라인 {len(lines)}개 {lines} · 묶음 {cnt}")


def load_keywords(w):
    p = Path(w) / "keywords.json"
    if not p.exists():
        die("keywords.json 이 없습니다 · 먼저 rc.py ingest 를 실행하세요")
    return json.loads(p.read_text(encoding="utf-8"))


def unique_keywords(kwj, market):
    seen, out = set(), []
    for b in kwj["brands"]:
        for r in b["rows"]:
            k = r["keyword"].lower() if market in ("us",) or r["keyword"].isascii() else r["keyword"]
            if k not in seen:
                seen.add(k)
                out.append(k)
    return out


def cmd_plan(a):
    kwj = load_keywords(a.workdir)
    kws = unique_keywords(kwj, a.market)
    batch = CFG["keyword_info_batch"]
    calls = math.ceil(len(kws) / batch)
    lima = CFG["lima_per_call"]
    cause_known = sum(lima[t] or 0 for t in CFG["cause_calls_per_item"])
    cause_serp = "serp" in CFG["cause_calls_per_item"] and lima.get("serp") is None
    print(json.dumps({
        "brands": [{"brand": b["brand"], "keywords": len(b["rows"])} for b in kwj["brands"]],
        "unique_keywords": len(kws), "market": a.market,
        "keyword_info_calls": calls, "keyword_info_lima": calls * lima["keyword_info"],
        "cause_search_per_item_lima": cause_known,
        "cause_search_serp_cost_known": not cause_serp,
        "cause_top_n": CFG["thresholds"]["cause_top_n"],
    }, ensure_ascii=False, indent=1))


def cmd_request(a):
    kwj = load_keywords(a.workdir)
    kws = unique_keywords(kwj, a.market)
    batch = CFG["keyword_info_batch"]
    rq = Path(a.workdir) / "requests"
    rq.mkdir(exist_ok=True)
    for i in range(0, len(kws), batch):
        n = i // batch + 1
        params = {"keywords": kws[i:i + batch], "gl": a.market, "data_type": "ads_info"}
        f = rq / f"ki_main_{n:02d}.params.json"
        f.write_text(json.dumps(params, ensure_ascii=False), encoding="utf-8")
        print(f"✓ {f.name} · 키워드 {len(params['keywords'])}개 → 결과는 raw/ki_main_{n:02d}.json")


# ───────────────────────── 원자료 ─────────────────────────

class Raw:
    """raw/*.json 을 읽는다. keyword_info 결과(monthly_volume 이 있는 목록)는 키워드별로 모은다.
    ki_main_* 를 먼저 읽고 나머지는 이름순 · 같은 키워드는 먼저 읽은 파일을 쓴다."""

    def __init__(self, w):
        self.dir = Path(w) / "raw"
        if not self.dir.is_dir():
            die(f"원자료 폴더가 없습니다: {self.dir}")
        files = sorted(self.dir.glob("*.json"), key=lambda p: (not p.stem.startswith("ki_main"), p.stem))
        self.src, self.cache = {}, {}
        self.main = set()
        for p in files:
            d = self.load(p.stem)
            if isinstance(d, list) and d and isinstance(d[0], dict) and "monthly_volume" in d[0]:
                for r in d:
                    k = r.get("keyword")
                    if k and k not in self.src:
                        self.src[k] = (p.stem, {m["month"]: vol(m) for m in r.get("monthly_volume") or []})
                if p.stem.startswith("ki_main"):
                    self.main.add(p.stem)
        if not self.main:
            die("raw/ki_main_*.json (등록 키워드의 keyword_info 결과) 가 없습니다")
        months = sorted({m for f, s in self.src.values() if f in self.main for m in s})
        self.months = months

    def load(self, stem):
        if stem not in self.cache:
            d = json.loads((self.dir / f"{stem}.json").read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("data"), list) and "monthly_volume" in json.dumps(d["data"][:1]):
                d = d["data"]
            self.cache[stem] = d
        return self.cache[stem]

    def find(self, kw):
        if kw in self.src:
            return kw
        low = kw.lower()
        for k in self.src:
            if k.lower() == low or k.replace(" ", "") == kw.replace(" ", ""):
                return k
        return None

    def blob(self):
        return "".join(p.read_text(encoding="utf-8") for p in sorted(self.dir.glob("*.json")))


def vol(m):
    if "total" in m and m["total"] is not None:
        return m["total"]
    return (m.get("gg") or 0) + (m.get("nv") or 0)


def shift(month, n):
    y, m = map(int, month.split("-"))
    t = y * 12 + (m - 1) + n
    return f"{t // 12}-{t % 12 + 1:02d}"


def pct(a, b):
    return round((a / b - 1) * 100)


def bucket_idx(v):
    bs = CFG["buckets"]
    if v <= 0:
        return -1
    return min(range(len(bs)), key=lambda i: abs(math.log(bs[i]) - math.log(v)))


# ───────────────────────── 계산 ─────────────────────────

class Brand:
    def __init__(self, spec, raw, market, base):
        self.name, self.raw, self.market = spec["brand"], raw, market
        self.now, self.prev, self.last = base, shift(base, -1), shift(base, -12)
        self.rows = []
        dup_seen = {}
        for r in spec["rows"]:
            k = raw.find(r["keyword"])
            row = dict(r, rk=k, dup_of=None)
            if k:
                ser = raw.src[k][1]
                sig = json.dumps(sorted(ser.items()))
                if any(ser.values()):
                    if sig in dup_seen and dup_seen[sig] != k:
                        row["dup_of"] = dup_seen[sig]
                    else:
                        dup_seen.setdefault(sig, k)
            self.rows.append(row)
        self.lines = list(dict.fromkeys(r["line"] for r in self.rows))

    def v(self, row_or_kw, m=None):
        k = row_or_kw["rk"] if isinstance(row_or_kw, dict) else row_or_kw
        return self.raw.src[k][1].get(m or self.now, 0) if k else None

    def f(self, k):
        return self.raw.src[k][0]

    def change(self, row):
        """작년 같은 달 대비 변화의 종류: pct / small / band / None"""
        a, b = self.v(row), self.v(row, self.last)
        if a is None:
            return None
        if b < CFG["thresholds"]["small_base"]:
            return "small"
        if self.market in CFG["bucket_markets"] and abs(bucket_idx(a) - bucket_idx(b)) <= 1:
            return "band"
        return "pct"

    def changes(self):
        t = CFG["thresholds"]
        w = CFG["group_weight"]
        cand = []
        for r in self.rows:
            if not r["rk"] or r["dup_of"]:
                continue
            a, b = self.v(r), self.v(r, self.last)
            if a < t["min_volume"]:
                continue
            kind = self.change(r)
            if kind == "band":
                continue
            if kind == "pct" and abs(pct(a, b)) < t["change_pct"]:
                continue
            # 순위 = |ln(이번 달 / 작년 같은 달)| × log10(이번 달) × 묶음 가중치
            # 작년 값이 small_base 미만이면 small_base 로 바닥을 깐다 · 배율은 ratio_cap 까지만 (새로 생긴 검색이 혼자 앞서지 않게)
            ratio = min(abs(math.log(a / max(b, t["small_base"]))), math.log(t["ratio_cap"]))
            cand.append((ratio * math.log10(a) * w.get(r["group"], 1), r))
        cand.sort(key=lambda x: -x[0])
        out, per, pair = [], {}, set()
        for _, r in cand:
            # 한 제품라인 안에서 같은 묶음은 한 줄만 · 제품라인당 max_per_line 줄까지
            if per.get(r["line"], 0) >= t["max_per_line"] or (r["line"], r["group"]) in pair:
                continue
            per[r["line"]] = per.get(r["line"], 0) + 1
            pair.add((r["line"], r["group"]))
            out.append(r)
            if len(out) >= t["max_changes"]:
                break
        return out

    def peers(self, row, group, n=2):
        scope = (lambda r: r["item"] == row["item"]) if row.get("item") else (lambda r: r["line"] == row["line"])
        rs = [r for r in self.rows if r["group"] == group and scope(r) and r["rk"] and not r["dup_of"]
              and r["keyword"] != row["keyword"]]
        return sorted(rs, key=lambda r: -self.v(r))[:n]

    def sum_items(self, rows):
        return [[self.f(r["rk"]), r["rk"]] for r in rows if r["rk"] and not r["dup_of"]]


# ───────────────────────── HTML 조각 ─────────────────────────

def src(d):
    return html.escape(json.dumps(d, ensure_ascii=False, separators=(",", ":")), quote=True)


def num(text, d):
    return f'<span class="num" data-src="{src(d)}">{text}</span>'


def tm(text):
    return f"<time>{html.escape(text)}</time>"


class R:
    """한 브랜드의 화면 숫자를 만든다. 모든 숫자는 num() 을 거친다."""

    def __init__(self, b, L):
        self.b, self.L = b, L

    def V(self, k, m=None):
        m = m or self.b.now
        if not k or k not in self.b.raw.src:
            return html.escape(self.L["not_found"])
        return num(f"{self.b.raw.src[k][1].get(m, 0):,}", {"k": "vol", "f": self.b.f(k), "q": k, "m": m})

    def CH(self, k, base=None, prefix=None):
        """변화 표시 · 비교 달 값이 작으면 값을 나란히, 구간 시장에서 한 구간 이내면 변화 없음 범위"""
        b = self.b
        base = base or b.last
        prefix = prefix or (self.L["last_prefix"] if base == b.last else self.L["prev_prefix"])
        if not k or k not in b.raw.src:
            return "—"
        s = b.raw.src[k][1]
        a, c = s.get(b.now, 0), s.get(base, 0)
        if c < CFG["thresholds"]["small_base"]:
            return f"{html.escape(prefix)} {self.V(k, base)}"
        if b.market in CFG["bucket_markets"] and abs(bucket_idx(a) - bucket_idx(c)) <= 1:
            return num(html.escape(self.L["band"]), {"k": "band", "f": b.f(k), "q": k, "a": b.now, "b": base})
        return num(f"{pct(a, c):+d}%", {"k": "pct", "f": b.f(k), "q": k, "a": b.now, "b": base})

    def SUM(self, items, m=None):
        m = m or self.b.now
        tot = sum(self.b.raw.src[k][1].get(m, 0) for _, k in items)
        return num(f"{tot:,}", {"k": "sum", "m": m, "i": items})

    def SUMCH(self, items):
        b = self.b
        a = sum(b.raw.src[k][1].get(b.now, 0) for _, k in items)
        c = sum(b.raw.src[k][1].get(b.last, 0) for _, k in items)
        if c < CFG["thresholds"]["small_base"]:
            return f"{html.escape(self.L['last_prefix'])} {self.SUM(items, b.last)}"
        return num(f"{pct(a, c):+d}%", {"k": "sumpct", "i": items, "a": b.now, "b": b.last})

    def CFGV(self, key):
        v = CFG["thresholds"][key]
        t = f"{v:,}%" if key == "change_pct" else f"{v:,}"
        return num(t, {"k": "cfg", "key": key})

    def spark(self, k, w=110, h=28):
        if not k or k not in self.b.raw.src:
            return ""
        s = self.b.raw.src[k][1]
        ms = [shift(self.b.now, -i) for i in range(47, -1, -1)]
        d = [s.get(m, 0) for m in ms]
        mx = max(d) or 1
        pts = " ".join(f"{2 + i * (w - 4) / (len(d) - 1):.1f},{h - 3 - (h - 6) * v / mx:.1f}" for i, v in enumerate(d))
        return (f'<svg viewBox="0 0 {w} {h}" class="spark" aria-hidden="true"><polyline points="{pts}" fill="none" class="ln"/>'
                f'<circle cx="{w - 2}" cy="{h - 3 - (h - 6) * d[-1] / mx:.1f}" r="2.5" class="dot"/></svg>')


TOKEN = re.compile(r"\[\[(v|yoy|mom|link):(.+?)\]\]")
LOOSE = re.compile(r"\d{1,3}(?:,\d{3})+|\d{3,}|\d+(?:\.\d+)?\s*%")


def rich(text, r, lang, where):
    """notes.json 의 글을 HTML 로. 숫자는 토큰으로만 · 인과 단정 표현은 막는다."""
    out, pos = [], 0
    bad_words = CFG["causal_words"].get(lang, [])

    def plain(s):
        if LOOSE.search(s):
            die(f"notes.json {where}: 숫자를 직접 쓰지 말고 [[v:키워드]] 같은 토큰을 쓰세요 → {s!r}")
        for wd in bad_words:
            if wd.lower() in s.lower():
                die(f"notes.json {where}: 원인을 단정하는 표현 '{wd}' 을 쓰지 마세요 → {s!r}")
        return html.escape(s)

    for m in TOKEN.finditer(text or ""):
        out.append(plain(text[pos:m.start()]))
        kind, arg = m.group(1), m.group(2)
        if kind == "link":
            url, _, label = arg.partition("|")
            out.append(f'<a class="src" href="{html.escape(url.strip())}" target="_blank" rel="noopener">{plain(label.strip() or url)}</a>')
        else:
            kw, _, month = arg.partition(":") if kind == "v" else (arg, "", "")
            k = r.b.raw.find(kw.strip())
            if not k:
                die(f"notes.json {where}: 원자료에 없는 키워드 '{kw}' · 먼저 keyword_info 로 받아 raw/ 에 두세요")
            if kind == "v":
                out.append(r.V(k, month.strip() or None))
            elif kind == "yoy":
                out.append(r.CH(k))
            else:
                out.append(r.CH(k, r.b.prev))
        pos = m.end()
    out.append(plain((text or "")[pos:]))
    return "".join(out)


# ───────────────────────── 상태 파일 ─────────────────────────

def load_state(w):
    p = Path(w) / "state.json"
    if not p.exists():
        return None
    s = json.loads(p.read_text(encoding="utf-8"))
    if s.get("schema") != 1:
        die("state.json 형식을 모릅니다 (schema 1 이 아님)")
    return s


def read_actions(path):
    if not path:
        return []
    out = []
    for r in csv.DictReader(io.StringIO(Path(path).read_text(encoding="utf-8-sig"))):
        r = {norm_key(k): clean(v) for k, v in r.items() if k}
        date = r.get("날짜") or r.get("date") or r.get("日付") or ""
        what = r.get("무엇") or r.get("한일") or r.get("what") or r.get("内容") or ""
        kws = r.get("관련키워드") or r.get("키워드") or r.get("keywords") or r.get("キーワード") or ""
        brand = r.get("브랜드") or r.get("brand") or r.get("ブランド") or ""
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            die(f"한 일 기록의 날짜는 YYYY-MM-DD 로 적어 주세요: {date!r}")
        out.append({"date": date, "what": what, "brand": brand,
                    "keywords": [clean(k) for k in re.split(r"[;|/]", kws) if clean(k)]})
    return out


# ───────────────────────── 화면 ─────────────────────────

CSS = """
:root{--bg:#F7F8FA;--panel:#FFFFFF;--fg:#1E2A3A;--muted:#586882;--line:#E3E8F2;--chip:#F1F3F8;
--accent:#7F18FF;--hl:#FF247A;--ok:#2e8b57;--ok-bg:#e3f3ea;--part:#8A6600;--part-bg:#f7edd2;--bad:#C43D2F;--bad-bg:#f8e1de;
--cover-a:rgb(10,5,16);--cover-b:rgb(26,8,48);--cover-c:rgb(13,21,40);--glow-1:rgba(127,24,255,.33);--glow-2:rgba(24,140,255,.18);
--radius:12px;--sans:"Noto Sans KR","Pretendard","Noto Sans JP",system-ui,-apple-system,"Segoe UI",sans-serif;
--mono:ui-monospace,"SF Mono",Menlo,monospace;color-scheme:light}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#14171c;--panel:#1c2027;--fg:#e6e9ee;--muted:#9aa3b2;--line:#2c323c;--chip:#262b34;
--accent:#a98bff;--hl:#ff8a6b;--ok:#5cc28a;--ok-bg:#183326;--part:#e0a84b;--part-bg:#3a2e12;--bad:#ff8a7c;--bad-bg:#3d1f18;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#14171c;--panel:#1c2027;--fg:#e6e9ee;--muted:#9aa3b2;--line:#2c323c;--chip:#262b34;
--accent:#a98bff;--hl:#ff8a6b;--ok:#5cc28a;--ok-bg:#183326;--part:#e0a84b;--part-bg:#3a2e12;--bad:#ff8a7c;--bad-bg:#3d1f18;color-scheme:dark}
*{box-sizing:border-box}
*{scrollbar-width:thin;scrollbar-color:transparent transparent}
.is-scrolling{scrollbar-color:var(--line) transparent}
::-webkit-scrollbar{width:5px;height:5px}::-webkit-scrollbar-track{background:transparent}
::-webkit-scrollbar-thumb{background:transparent;border-radius:4px}.is-scrolling::-webkit-scrollbar-thumb{background:var(--line)}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.65 var(--sans)}
.wrap{max-width:980px;margin:0 auto;padding:28px max(16px,env(safe-area-inset-right,0px)) 72px max(16px,env(safe-area-inset-left,0px));display:flex;flex-direction:column;gap:40px}
h2{font-size:19px;margin:0;font-weight:700;text-wrap:balance}
p{margin:0}
.num{font-family:var(--mono);font-variant-numeric:tabular-nums}
.muted{color:var(--muted)}.small{font-size:13px}
.dash-card{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);overflow:hidden}
.dash-cover{background:linear-gradient(135deg,var(--cover-a) 0%,var(--cover-b) 50%,var(--cover-c) 100%);padding:22px 28px;position:relative;overflow:hidden}
.dash-cover::before{content:"";position:absolute;top:-50px;right:-30px;width:200px;height:200px;background:radial-gradient(circle,var(--glow-1) 0%,transparent 70%);pointer-events:none}
.dash-cover::after{content:"";position:absolute;bottom:-30px;left:35%;width:160px;height:160px;background:radial-gradient(circle,var(--glow-2) 0%,transparent 70%);pointer-events:none}
.dash-eyebrow{font-size:11px;font-weight:600;color:rgba(255,255,255,.5);letter-spacing:.06em;margin-bottom:6px;position:relative}
.dash-title{font-size:22px;font-weight:700;color:#fff;line-height:1.35;margin:0;position:relative;text-wrap:balance}
.meta{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:1px;background:var(--line);margin:0}
.meta div{background:var(--panel);padding:11px 16px;min-width:0}
.meta dt{font-size:12px;color:var(--muted)}.meta dd{margin:2px 0 0;font-weight:600}
.tools{display:flex;gap:8px;flex-wrap:wrap;padding:12px 16px;border-top:1px solid var(--line)}
.btn{font:inherit;font-size:14px;font-weight:600;padding:8px 14px;border-radius:8px;border:1px solid var(--accent);background:var(--panel);color:var(--accent);cursor:pointer;text-decoration:none}
.btn:focus-visible,a:focus-visible,summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
section{display:flex;flex-direction:column;gap:14px;scroll-margin-top:12px}
.chap{display:flex;align-items:baseline;gap:10px;border-top:2px solid var(--fg);padding-top:14px}
.chap>span:last-child{min-width:0}
.chap .n{font-family:var(--mono);color:var(--accent)}
.chap small{font-size:13px;font-weight:400;color:var(--muted)}
.chg{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:8px}
.chg li{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:12px 16px;display:grid;grid-template-columns:1fr auto;gap:2px 16px;align-items:center}
.chg .t{font-weight:700}.chg .d{grid-column:1;font-size:13px;color:var(--muted)}
.chg .k{grid-row:1/3;grid-column:2;text-align:right;font-family:var(--mono);font-size:18px;font-weight:600;white-space:nowrap}
.chg .k small{display:block;font-family:var(--sans);font-size:12px;font-weight:400;color:var(--muted)}
.tag{display:inline-block;font-size:12px;font-weight:600;padding:1px 8px;border-radius:999px;background:var(--chip);color:var(--muted);margin-right:6px}
.lv{display:inline-block;font-size:12px;font-weight:700;padding:2px 9px;border-radius:999px}
.lv.strong{color:var(--ok);background:var(--ok-bg)}.lv.medium{color:var(--part);background:var(--part-bg)}.lv.weak,.lv.none{color:var(--bad);background:var(--bad-bg)}
.scroll{overflow-x:auto;border:1px solid var(--line);border-radius:10px;background:var(--panel)}
table{border-collapse:collapse;width:100%;min-width:640px;font-size:14px}
th,td{text-align:left;padding:9px 12px;border-bottom:1px solid var(--line);vertical-align:top}
thead th{font-size:12px;color:var(--muted);font-weight:600;background:var(--bg)}
tbody tr:last-child td{border-bottom:0}td.r,th.r{text-align:right;white-space:nowrap}
tr.tot td{font-weight:600;background:var(--bg)}
tbody td:first-child{white-space:nowrap}
.cell div{white-space:nowrap}
.spark{width:110px;height:28px}.ln{stroke:var(--accent);stroke-width:1.6}.dot{fill:var(--accent)}
details.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;overflow:hidden}
details.card>summary{list-style:none;cursor:pointer;padding:14px 16px;display:grid;grid-template-columns:1fr auto;gap:4px 14px;align-items:center}
details.card>summary::-webkit-details-marker{display:none}
.card .it{font-size:16px;font-weight:700}.card .is{font-size:14px;color:var(--muted)}
.card .ik{grid-column:2;grid-row:1/4;text-align:right;font-family:var(--mono);font-size:18px;font-weight:600;white-space:nowrap}
.card .ik small{display:block;font-family:var(--sans);font-size:12px;font-weight:400;color:var(--muted)}
.card .more{font-size:12px;color:var(--accent);font-weight:600;margin-left:6px}
details[open] .more .o,details:not([open]) .more .c{display:none}
.card .body{border-top:1px solid var(--line);padding:14px 16px;background:var(--bg);display:flex;flex-direction:column;gap:12px}
.ev{display:grid;grid-template-columns:auto 1fr;gap:6px 14px;margin:0;font-size:14px}
.ev dt{font-weight:600;color:var(--muted);white-space:nowrap}.ev dd{margin:0;min-width:0;overflow-wrap:anywhere}
a.src{color:var(--accent);text-decoration:underline;text-underline-offset:2px}
.note{border-left:3px solid var(--line);padding:2px 0 2px 14px;font-size:13px;color:var(--muted);display:flex;flex-direction:column;gap:6px}
textarea{width:100%;font:12px var(--mono);background:var(--bg);color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:8px}
@media (max-width:560px){.ev{grid-template-columns:1fr}.chg li{grid-template-columns:1fr}.chg .k{grid-row:auto;grid-column:1;text-align:left}}
"""

JS = """
document.querySelectorAll('a[href^="#"]').forEach(function(a){a.addEventListener('click',function(){var el=document.getElementById(a.getAttribute('href').slice(1));if(el&&el.tagName==='DETAILS')el.open=true;});});
var cb=document.getElementById('copy');if(cb)cb.addEventListener('click',function(){var b=this,t=b.textContent,rows=[].map.call(document.querySelectorAll('#full tr'),function(tr){return [].slice.call(tr.children,0,-1).map(function(c){return c.innerText.trim();}).join('\\t');}).join('\\n');
var done=function(ok){b.textContent=ok?b.dataset.ok:b.dataset.fail;setTimeout(function(){b.textContent=t;},2500);};
try{navigator.clipboard.writeText(rows).then(function(){done(true);},function(){done(false);});}catch(e){done(false);}});
var st;document.addEventListener('scroll',function(e){var el=e.target===document?document.documentElement:e.target;if(!el.classList)return;el.classList.add('is-scrolling');clearTimeout(st);st=setTimeout(function(){el.classList.remove('is-scrolling');},800);},true);
"""

HTML_LANG = {"kr": "ko", "jp": "ja", "us": "en"}


def fill(tpl, **kw):
    """라벨의 {자리} 를 채운다 · 값은 이미 HTML 이다"""
    out = html.escape(tpl)
    for k, v in kw.items():
        out = out.replace("{" + k + "}", str(v))
    return out


def gname(L, g):
    return L[f"g_{g}"]


def render(b, L, lang, notes, prev_run, prev_state_b, actions, run_at, csv_text, state_text, has_item):
    r = R(b, L)
    esc = html.escape
    t = CFG["thresholds"]
    ch = b.changes()
    causes = {c.get("keyword"): c for c in notes.get("causes", [])}
    top = [x["keyword"] for x in ch[:t["cause_top_n"]]]
    for k in causes:
        if k not in top:
            die(f"notes.json causes: '{k}' 는 원인 찾기 대상(상위 {t['cause_top_n']}개: {top})이 아닙니다")
    o = []
    vstamp = f'<span id="vstamp">{esc(L["verify_pending"])}</span>'
    o.append('<div class="dash-card"><div class="dash-cover">'
             f'<div class="dash-eyebrow">{esc(L["eyebrow"])}</div>'
             f'<h1 class="dash-title">{fill(L["title"], brand=esc(b.name), month=tm(b.now))}</h1></div>'
             '<dl class="meta">'
             f'<div><dt>{esc(L["meta_keywords"])}</dt><dd>{fill(L["meta_keywords_v"], n=num(str(len(b.rows)), {"k": "nkw", "brand": b.name}), lines=num(str(len(b.lines)), {"k": "nlines", "brand": b.name}))}</dd></div>'
             f'<div><dt>{esc(L["meta_compare"])}</dt><dd>{esc(L["meta_compare_v"])}</dd></div>'
             f'<div><dt>{esc(L["meta_fetched"])}</dt><dd>{tm(run_at)} · {esc(L["market_" + b.market])}</dd></div>'
             f'<div><dt>{esc(L["meta_verify"])}</dt><dd>{vstamp}</dd></div></dl>'
             f'<div class="tools"><button class="btn" id="copy" data-ok="{esc(L["btn_copied"])}" data-fail="{esc(L["btn_copy_fail"])}">{esc(L["btn_copy"])}</button>'
             f'<a class="btn" href="#files">{esc(L["btn_files"])}</a></div></div>')

    # 1 달라진 것
    heads = notes.get("headlines", {})
    li = []
    for i, row in enumerate(ch):
        k = row["rk"]
        kind = b.change(row)
        if k in heads:
            title = rich(heads[k], r, lang, f"headlines[{k}]")
        else:
            a_, c_ = b.v(row), b.v(row, b.last)
            key = "headline_new" if kind == "small" else ("headline_up" if a_ > c_ else "headline_down")
            title = fill(L[key], group=esc(gname(L, row["group"])), kw=esc(row["keyword"]))
        ctx = []
        for g in ("ours", "competitor"):
            ps = b.peers(row, g)
            if ps:
                ctx.append(f'{esc(L["ctx_" + g])}: ' + ", ".join(f'{esc(p["keyword"])} {r.V(p["rk"])} ({r.CH(p["rk"])})' for p in ps))
        link = f' · <a class="src" href="#c{top.index(k) + 1}">{esc(L["cause_link"])}</a>' if k in causes else ""
        li.append(f'<li><span class="t"><span class="tag">{esc(row["line"])} · {esc(gname(L, row["group"]))}</span>{title}</span>'
                  f'<span class="d">{" · ".join(ctx)}{link}</span>'
                  f'<span class="k">{r.V(k)}<small>{esc(row["keyword"])} · {r.CH(k)}</small></span></li>')
    o.append(f'<section id="s1"><h2 class="chap"><span class="n">1</span><span>{esc(L["s1_title"])} <small>'
             f'{fill(L["s1_sub"], min_volume=r.CFGV("min_volume"), change_pct=r.CFGV("change_pct"), max_changes=r.CFGV("max_changes"))}</small></span></h2>'
             + (f'<ul class="chg">{"".join(li)}</ul>' if li else f'<p class="muted">{esc(L["s1_empty"])}</p>')
             + f'<p class="small muted">{fill(L["s1_note"], small_base=r.CFGV("small_base"))}'
             + (f' {esc(L["s1_band_note"])}' if b.market in CFG["bucket_markets"] else "") + '</p></section>')

    # 2 우리 대 경쟁사
    unit = "item" if has_item and any(x["item"] for x in b.rows) else "line"
    keys = list(dict.fromkeys(x[unit] or "-" for x in b.rows))
    body = []
    for key in keys:
        rs = [x for x in b.rows if (x[unit] or "-") == key]
        cells = []
        for g in ("ours", "competitor", "category"):
            gs = sorted([x for x in rs if x["group"] == g and x["rk"]], key=lambda x: -b.v(x))
            shown = gs[:3]
            c = "".join(f'<div>{esc(x["keyword"])} {r.V(x["rk"])} ({r.CH(x["rk"])})'
                        + (f' <span class="tag" title="{fill(L["dup_note"], a=esc(x["dup_of"]))}">{esc(L["dup_tag"])}</span>' if x["dup_of"] else "")
                        + '</div>' for x in shown)
            if len(gs) > 3:
                c += f'<div class="muted small">{fill(L["more_n"], n=num(str(len(gs) - 3), {"k": "nmore", "brand": b.name, "unit": unit, "key": key, "g": g, "shown": 3}))}</div>'
            cells.append(f'<td class="cell">{c or "—"}</td>')
        body.append(f'<tr><td>{esc(key)}</td>{"".join(cells)}</tr>')
        tot = []
        for g in ("ours", "competitor", "category"):
            items = b.sum_items([x for x in rs if x["group"] == g])
            tot.append(f'<td class="cell">{r.SUM(items)} ({r.SUMCH(items)})</td>' if items else "<td>—</td>")
        body.append(f'<tr class="tot"><td>{esc(L["total_row"])}</td>{"".join(tot)}</tr>')
    o.append(f'<section id="s2"><h2 class="chap"><span class="n">2</span><span>{esc(L["s2_title"])} <small>{esc(L["s2_sub"])}</small></span></h2>'
             f'<div class="scroll"><table><thead><tr><th>{esc(L["th_" + unit])}</th><th>{esc(L["g_ours"])}</th><th>{esc(L["g_competitor"])}</th><th>{esc(L["g_category"])}</th></tr></thead>'
             f'<tbody>{"".join(body)}</tbody></table></div></section>')

    # 3 원인 찾기
    cs = []
    for i, k in enumerate(top):
        c = causes.get(k)
        if not c:
            continue
        row = next(x for x in ch if x["rk"] == k)
        grade = c.get("grade", "weak")
        if grade not in ("strong", "medium", "weak"):
            die(f"notes.json causes[{k}].grade 는 strong / medium / weak 중 하나여야 합니다")
        confirmed = c.get("confirmed", True)
        tag = f'<span class="lv {grade if confirmed else "none"}">{esc(L["grade_" + grade])}</span>'
        if not confirmed:
            tag += f' <span class="lv none">{esc(L["unconfirmed"])}</span>'
        ev = "".join(f'<dt>{esc(e.get("label", ""))}</dt><dd>{rich(e.get("text", ""), r, lang, f"causes[{k}].evidence")}</dd>'
                     for e in c.get("evidence", []))
        if confirmed and "[[link:" not in json.dumps(c, ensure_ascii=False):
            die(f"notes.json causes[{k}]: 확인된 근거에는 링크([[link:URL|이름]])가 하나 이상 있어야 합니다 · 없으면 confirmed=false")
        cs.append(f'<details class="card" id="c{i + 1}"{" open" if not cs else ""}><summary>'
                  f'<span>{tag}<span class="more"><span class="o">{esc(L["open"])}</span><span class="c">{esc(L["close"])}</span></span></span>'
                  f'<span class="it">{rich(c.get("title", row["keyword"]), r, lang, f"causes[{k}].title")}</span>'
                  f'<span class="is">{rich(c.get("summary", ""), r, lang, f"causes[{k}].summary")}</span>'
                  f'<span class="ik">{r.V(k)}<small>{esc(row["keyword"])} · {r.CH(k)}</small></span></summary>'
                  f'<div class="body"><dl class="ev">{ev}</dl></div></details>')
    o.append(f'<section id="s3"><h2 class="chap"><span class="n">3</span><span>{esc(L["s3_title"])} <small>{fill(L["s3_sub"], top_n=r.CFGV("cause_top_n"))}</small></span></h2>'
             + ("".join(cs) if cs else f'<p class="muted">{esc(L["s3_skipped"])}</p>')
             + f'<p class="small muted">{esc(L["s3_rule"])}</p></section>')

    # 4 지난번 후속
    sec = [f'<section id="s4"><h2 class="chap"><span class="n">4</span><span>{esc(L["s4_title"])} <small>{esc(L["s4_sub"])}</small></span></h2>']
    pw = (prev_state_b or {}).get("watch", [])
    fol = notes.get("followups", {})
    if not prev_run and not actions:
        sec.append(f'<p class="muted">{esc(L["s4_first"])}</p>')
    if pw:
        trs = []
        for wi in pw:
            k = b.raw.find(wi["keyword"])
            then = wi.get("base_month") or (prev_run or {}).get("base_month")
            trs.append(f'<tr><td>{esc(wi["keyword"])}</td><td>{r.spark(k)}</td><td class="r">{r.V(k, then) if then else "—"}</td>'
                       f'<td class="r">{r.V(k)}</td><td class="r">{r.CH(k)}</td><td>{esc(wi.get("check", ""))}</td>'
                       f'<td>{rich(fol.get(wi["keyword"], ""), r, lang, "followups")}</td></tr>')
        sec.append(f'<h3>{esc(L["s4_watch"])}</h3><div class="scroll"><table><thead><tr><th>{esc(L["th_keyword"])}</th><th>{esc(L["th_spark"])}</th>'
                   f'<th class="r">{esc(L["th_then"])}</th><th class="r">{esc(L["th_now"])}</th><th class="r">{esc(L["th_yoy"])}</th><th>{esc(L["th_check"])}</th><th>{esc(L["th_note"])}</th></tr></thead>'
                   f'<tbody>{"".join(trs)}</tbody></table></div>')
    if actions:
        trs = []
        for ac in actions:
            am = ac["date"][:7]
            before = shift(am, -1)
            done = am < b.now
            kcells_b, kcells_a = [], []
            lines = set()
            for kw in ac["keywords"]:
                k = b.raw.find(kw)
                row = next((x for x in b.rows if x["rk"] == k), None)
                if row:
                    lines.add(row["line"])
                kcells_b.append(f'<div>{esc(kw)} {r.V(k, before)}</div>')
                kcells_a.append(f'<div>{esc(kw)} {r.V(k) if done else esc(L["pending"])}</div>')
            comp = b.sum_items([x for x in b.rows if x["group"] == "competitor" and x["line"] in lines])
            compc = (f'{r.SUM(comp, before)} → {r.SUM(comp) if done else esc(L["pending"])}' if comp else "—")
            trs.append(f'<tr><td>{tm(ac["date"])}</td><td>{esc(ac["what"])}</td><td class="cell">{"".join(kcells_b)}</td>'
                       f'<td class="cell">{"".join(kcells_a)}</td><td>{compc}</td></tr>')
        sec.append(f'<h3>{esc(L["s4_actions"])}</h3><div class="scroll"><table><thead><tr><th>{esc(L["th_date"])}</th><th>{esc(L["th_what"])}</th>'
                   f'<th>{esc(L["th_before"])}</th><th>{esc(L["th_after"])}</th><th>{esc(L["th_comp"])}</th></tr></thead><tbody>{"".join(trs)}</tbody></table></div>'
                   f'<p class="small muted">{esc(L["s4_action_note"])}</p>')
    sec.append("</section>")
    o.append("".join(sec))

    # 5 지켜볼 목록 (다음 점검이 이어받는다)
    watch = new_watch(b, notes, prev_state_b, causes)
    if watch:
        trs = "".join(f'<tr><td>{esc(wi["keyword"])}</td><td>{r.spark(b.raw.find(wi["keyword"]))}</td><td class="r">{r.V(b.raw.find(wi["keyword"]))}</td>'
                      f'<td class="r">{r.V(b.raw.find(wi["keyword"]), b.last)}</td><td>{esc(wi.get("check", ""))}</td></tr>' for wi in watch)
        tbl = (f'<div class="scroll"><table><thead><tr><th>{esc(L["th_keyword"])}</th><th>{esc(L["th_spark"])}</th><th class="r">{esc(L["th_now"])}</th>'
               f'<th class="r">{esc(L["th_last"])}</th><th>{esc(L["th_check"])}</th></tr></thead><tbody>{trs}</tbody></table></div>')
    else:
        tbl = f'<p class="muted">{esc(L["s5_empty"])}</p>'
    o.append(f'<section id="s5"><h2 class="chap"><span class="n">5</span><span>{esc(L["s5_title"])} <small>{esc(L["s5_sub"])}</small></span></h2>{tbl}</section>')

    # 6 전체 표
    trs = []
    for x in b.rows:
        k = x["rk"]
        dup = f' <span class="tag">{esc(L["dup_tag"])}</span>' if x["dup_of"] else ""
        trs.append(f'<tr><td>{esc(x["line"])}</td><td>{esc(gname(L, x["group"]))}</td><td>{esc(x["keyword"])}{dup}</td>'
                   f'<td class="r">{r.V(k)}</td><td class="r">{r.V(k, b.prev) if k else "—"}</td><td class="r">{r.V(k, b.last) if k else "—"}</td>'
                   f'<td class="r">{r.CH(k)}</td><td class="r">{r.CH(k, b.prev)}</td><td>{r.spark(k)}</td></tr>')
    o.append(f'<section id="s6"><h2 class="chap"><span class="n">6</span><span>{esc(L["s6_title"])} <small>{esc(L["s6_sub"])}</small></span></h2>'
             f'<details class="card"><summary><span class="it">{fill(L["s6_summary"], n=num(str(len(b.rows)), {"k": "nkw", "brand": b.name}))}'
             f'<span class="more"><span class="o">{esc(L["open"])}</span><span class="c">{esc(L["close"])}</span></span></span></summary>'
             f'<div class="body"><div class="scroll"><table id="full"><thead><tr><th>{esc(L["col_line"])}</th><th>{esc(L["col_group"])}</th><th>{esc(L["col_keyword"])}</th>'
             f'<th class="r">{esc(L["th_now"])}</th><th class="r">{esc(L["th_prev"])}</th><th class="r">{esc(L["th_last"])}</th><th class="r">{esc(L["th_yoy"])}</th><th class="r">{esc(L["th_mom"])}</th><th>{esc(L["th_spark"])}</th></tr></thead>'
             f'<tbody>{"".join(trs)}</tbody></table></div></div></details></section>')

    # 7 설정 · 파일
    o.append(f'<section id="s7"><h2 class="chap"><span class="n">7</span><span>{esc(L["s7_title"])}</span></h2><div class="note">'
             f'<p>{esc(L["set_input"])}</p><p>{esc(L["set_cycle"])}</p><p>{esc(L["set_verify"])}</p></div>'
             f'<details class="card" id="files"><summary><span class="it">{esc(L["files_title"])}<span class="more"><span class="o">{esc(L["open"])}</span><span class="c">{esc(L["close"])}</span></span></span>'
             f'<span class="is">{esc(L["files_sub"])}</span></summary><div class="body">'
             f'<b>snapshot_{tm(b.now)}.csv</b><textarea readonly rows="8">{esc(csv_text)}</textarea>'
             f'<b>state.json</b><textarea readonly rows="8">{esc(state_text)}</textarea></div></details></section>')

    title = f'{L["eyebrow"]} · {b.name} · {b.now}'
    return (f'<!doctype html><html lang="{HTML_LANG[lang]}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta name="rc-lang" content="{lang}"><meta name="rc-market" content="{b.market}"><meta name="rc-brand" content="{esc(b.name)}">'
            f'<meta name="rc-skill" content="{SKILL["name"]} {SKILL["version"]}">'
            f'<title>{esc(title)}</title><style>{CSS}</style></head><body><div class="wrap">{"".join(o)}</div><script>{JS}</script></body></html>')


def new_watch(b, notes, prev_state_b, causes):
    if "watch" in notes:
        out = [dict(w) for w in notes["watch"]]
    else:
        out = [dict(w) for w in (prev_state_b or {}).get("watch", [])]
        for k, c in causes.items():
            if not c.get("confirmed", True) and all(w["keyword"] != k for w in out):
                out.append({"keyword": k, "check": ""})
    for w in out:
        if not b.raw.find(w["keyword"]):
            die(f"지켜볼 목록의 '{w['keyword']}' 가 원자료에 없습니다 · 등록 키워드나 받은 키워드만 넣으세요")
        w["base_month"] = b.now
    return out


# ───────────────────────── 표 (CSV) ─────────────────────────

def chg_text(b, k, base, L):
    if not k:
        return ""
    s = b.raw.src[k][1]
    a, c = s.get(b.now, 0), s.get(base, 0)
    if c < CFG["thresholds"]["small_base"]:
        return f"{c:,} → {a:,}"
    if b.market in CFG["bucket_markets"] and abs(bucket_idx(a) - bucket_idx(c)) <= 1:
        return L["band"]
    return f"{pct(a, c):+d}%"


def snapshot_csv(b, L, cols, run_at):
    head = {"brand": L["col_brand"], "line": L["col_line"], "group": L["col_group"], "item": L["col_item"],
            "keyword": L["col_keyword"], "now": L["col_now"].replace("{m}", b.now),
            "prev": L["col_prev"].replace("{m}", b.prev), "last": L["col_last"].replace("{m}", b.last),
            "yoy": L["col_yoy"], "mom": L["col_mom"], "fetched_at": L["col_fetched"], "source": L["col_source"]}
    bad = [c for c in cols if c not in head]
    if bad:
        die(f"모르는 열 id: {bad} · 쓸 수 있는 id: {list(head)}")
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([head[c] for c in cols])
    for x in b.rows:
        k = x["rk"]
        srcs = f"ListeningMind keyword_info ({b.f(k)})" if k else L["not_found"]
        if x["dup_of"]:
            srcs += " · " + L["dup_note"].replace("{a}", x["dup_of"])
        val = {"brand": b.name, "line": x["line"], "group": L["g_" + x["group"]], "item": x["item"], "keyword": x["keyword"],
               "now": b.v(x) if k else "", "prev": b.v(x, b.prev) if k else "", "last": b.v(x, b.last) if k else "",
               "yoy": chg_text(b, k, b.last, L), "mom": chg_text(b, k, b.prev, L), "fetched_at": run_at, "source": srcs}
        w.writerow([val[c] for c in cols])
    return buf.getvalue()


def slug(s):
    return re.sub(r"[^\w가-힣ぁ-んァ-ン一-龥-]+", "_", s).strip("_") or "brand"


# ───────────────────────── 명령 ─────────────────────────

def base_month(raw, a):
    if a.base_month:
        return a.base_month
    return raw.months[-1]


def cmd_changes(a):
    kwj = load_keywords(a.workdir)
    raw = Raw(a.workdir)
    base = base_month(raw, a)
    t = CFG["thresholds"]
    out = []
    for spec in kwj["brands"]:
        b = Brand(spec, raw, a.market, base)
        ch = b.changes()
        missing = [x["keyword"] for x in b.rows if not x["rk"]]
        out.append({"brand": b.name, "base_month": base, "missing_in_raw": missing,
                    "changes": [{"keyword": x["rk"], "line": x["line"], "group": x["group"], "now": b.v(x),
                                 "last_year": b.v(x, b.last), "prev": b.v(x, b.prev), "kind": b.change(x)} for x in ch],
                    "cause_targets": [x["rk"] for x in ch[:t["cause_top_n"]]]})
    print(json.dumps(out, ensure_ascii=False, indent=1))


def cmd_build(a):
    w = Path(a.workdir)
    kwj = load_keywords(w)
    raw = Raw(w)
    base = base_month(raw, a)
    L = labels(a.lang)
    run_at = a.run_at
    notes_all = json.loads((w / "notes.json").read_text(encoding="utf-8")) if (w / "notes.json").exists() else {}
    prev = load_state(w)
    new_actions = read_actions(a.actions)
    state = {"schema": 1, "skill": SKILL["name"], "market": a.market, "lang": a.lang,
             "settings": (prev or {}).get("settings", {}), "brands": {}}
    if a.columns:
        state["settings"]["columns"] = [c.strip() for c in a.columns.split(",") if c.strip()]
    cols = state["settings"].get("columns") or CFG["snapshot_columns"]["default"]
    if len(kwj["brands"]) > 1 and "brand" not in cols:
        cols = ["brand"] + cols
    outs = []
    for spec in kwj["brands"]:
        b = Brand(spec, raw, a.market, base)
        pb = (prev or {}).get("brands", {}).get(b.name, {})
        runs = [x for x in pb.get("runs", []) if x["base_month"] < base]
        prev_run = runs[-1] if runs else None
        # 지난 점검의 지켜볼 목록은 그 회차(run)에 함께 저장된 것을 쓴다 · 같은 달을 다시 돌려도 사라지지 않게
        if prev_run and "watch" in prev_run:
            prev_watch_state = {"watch": prev_run["watch"]}
        else:
            prev_watch_state = {"watch": [x for x in pb.get("watch", []) if x.get("base_month", "") < base]}
        acts = [x for x in pb.get("actions", [])]
        for ac in new_actions:
            if (ac["brand"] or b.name) == b.name and not any(x["date"] == ac["date"] and x["what"] == ac["what"] for x in acts):
                acts.append({k: v for k, v in ac.items() if k != "brand"})
        acts = [x for x in acts if shift(x["date"][:7], CFG["keep_action_months"]) >= base]
        notes = notes_all.get("brands", {}).get(b.name, {})
        causes = {c.get("keyword"): c for c in notes.get("causes", [])}
        watch = new_watch(b, notes, prev_watch_state, causes)
        values = {x["keyword"]: b.v(x) for x in b.rows if x["rk"]}
        runs = runs + [{"base_month": base, "run_at": run_at, "values": values, "watch": watch}]
        state["brands"][b.name] = {"runs": runs[-CFG["keep_runs"]:], "watch": watch, "actions": acts}
        csv_text = snapshot_csv(b, L, cols, run_at)
        outs.append((b, pb, prev_run, prev_watch_state, acts, notes, csv_text))
    state_text = json.dumps(state, ensure_ascii=False, indent=1)
    for b, pb, prev_run, pws, acts, notes, csv_text in outs:
        d = w / "out" / slug(b.name)
        d.mkdir(parents=True, exist_ok=True)
        (d / f"snapshot_{base}.csv").write_text(csv_text, encoding="utf-8-sig")
        page = render(b, L, a.lang, notes, prev_run, pws, acts, run_at, csv_text, state_text, kwj.get("has_item"))
        (d / f"check_{base}.html").write_text(page, encoding="utf-8")
        print(f"✓ {b.name}: out/{slug(b.name)}/check_{base}.html · snapshot_{base}.csv · 숫자 {page.count('data-src=')}개 · 달라진 것 {len(b.changes())}줄")
    if prev and (w / "state.json").exists():
        last_base = max((r["base_month"] for bb in prev.get("brands", {}).values() for r in bb.get("runs", [])), default="")
        if last_base and last_base < base:
            (w / f"state_{last_base}.json").write_text((w / "state.json").read_text(encoding="utf-8"), encoding="utf-8")
    (w / "state.json").write_text(state_text, encoding="utf-8")
    print(f"✓ state.json · 기준 달 {base} · 브랜드 {len(outs)}개")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("ingest")
    s.add_argument("--in", dest="input", required=True)
    s.add_argument("--sheet")
    s.add_argument("--brand", help="브랜드 열이 없을 때 쓸 이름")
    s.add_argument("--brands", type=lambda x: [clean(v) for v in x.split(",")], help="여러 브랜드 중 고를 것")
    s.add_argument("--workdir", required=True)
    for name in ("plan", "request", "changes", "build"):
        s = sp.add_parser(name)
        s.add_argument("--workdir", required=True)
        s.add_argument("--market", default="kr", choices=["kr", "jp", "us"])
        s.add_argument("--base-month", help="기준 달 YYYY-MM · 기본은 원자료의 마지막 달")
        if name == "build":
            s.add_argument("--lang", default="kr", choices=["kr", "jp", "us"])
            s.add_argument("--actions", help="한 일 기록 CSV (날짜, 무엇, 관련 키워드[, 브랜드])")
            s.add_argument("--columns", help="스냅샷 열 id 를 쉼표로 · state.json 에 저장돼 다음 점검도 같은 열")
            s.add_argument("--run-at", required=True, help="조회 시점 YYYY-MM-DD")
    a = p.parse_args()
    {"ingest": cmd_ingest, "plan": cmd_plan, "request": cmd_request, "changes": cmd_changes, "build": cmd_build}[a.cmd](a)


if __name__ == "__main__":
    main()
