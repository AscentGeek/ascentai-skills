#!/usr/bin/env python3
"""check_answer.py · 답에 적힌 숫자가 저장된 keyword_info 응답에서 나오는지 대조한다 (내부 검사용).

usage:
  python3 check_answer.py --answer 답.txt <응답.json> [<응답.json> ...] [--out 결과.json] [--strict]

하는 일
  1) 답에서 숫자를 뽑는다. 연도·월·날짜·순번·기간(3개월)·개수(25개)·키워드 안의 숫자는 거른다.
     월·연도 범위("6~8월", "9→10월", "2024·2025년"), 날짜("10/14", "10/15~20"), 경로 시점("3m")도 거른다.
  2) 숫자마다 근거를 찾는다 (반올림 허용):
       원값        monthly_volume 의 gg·nv·total · ads_metrics 값 · cost_detail.total_cost
       합·평균     한 키워드·한 매체의 연속된 3·6·12개월 합과 평균 · 같은 달 두 키워드 합 · 같은 달 전체 합
       증감·증감률 전월비 · 전년 동월비 · 한 달과 그 앞 3개월 평균 사이 · 3개월 평균끼리 · 12개월 합끼리
       비중        구글/합계 · 네이버/합계 (한 달 · 3개월 · 12개월)
       배수        같은 키워드의 전월·전년 동월 · 같은 달 두 키워드
  3) 따로 보는 것: 가장 최근 달을 적었는가 · 기준 줄이 있는가 · 값이 없는 달을 0 으로 쓴 흔적
     (표 칸이나 줄에 0 으로 적음 / 없는 달을 0 으로 쳐야만 나오는 합·평균)
  숫자와 같은 줄에 키워드가 있으면 그 키워드의 값에서만 근거를 찾는다. 표 안의 줄에 키워드가 없으면
  표 머리글과 표 바로 위 3줄의 키워드를 쓴다.
  숫자 근처(같은 줄 · 위 3줄 · 표 머리글)에 기준 구간(예: "6~8월", "2026-06~08")이 적혀 있으면 그 구간 평균,
  그 평균 대비 증감·증감률·배수도 근거로 본다. 구간에 연도가 없으면 근처에 적힌 연도를, 그것도 없으면
  응답에 있는 모든 해를 맞춰 본다. 7개월 이상 구간(예: 최근 24개월)은 기준 구간으로 보지 않는다.

  근거를 못 찾은 숫자는 둘로 나눈다.
    unmatched     확인해야 할 숫자
    unverifiable  이 응답만으로는 검증할 수 없는 숫자 · 범위로 적은 요약("+12~22%"), 여러 해를 묶은 요약
                  ("과거 3년 범위"), 경로·클러스터·이슈 도구의 숫자. unmatched 와 섞지 않는다.

결과는 JSON. --strict 면 근거를 못 찾은 숫자가 있을 때 exit 1.
근거를 못 찾았다고 틀린 숫자라는 뜻은 아니다 — 사람이 확인할 목록이다.
"""
import argparse
import bisect
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lmdata as L  # noqa: E402

WINDOWS = (3, 6, 12)   # 합·평균을 보는 연속 구간 길이 · 아무 구간이나 허용하면 엉뚱한 숫자도 근거가 생긴다

# ── 근거 값 모으기 ─────────────────────────────────────────

class Pool:
    """근거 값 목록 · (값, 설명, 관련 키워드, 우선순위). 우선순위가 낮을수록 먼저 고른다(원값 0 · 계산 1)."""

    def __init__(self):
        self.items = []
        self._keys = None

    def add(self, v, label, kws=(), prio=1):
        if v is None:
            return
        self.items.append((float(v), label, frozenset(kws), prio))
        self._keys = None

    def find(self, x, tol, kws=None):
        if self._keys is None:
            self.items.sort(key=lambda t: t[0])
            self._keys = [t[0] for t in self.items]
        i = bisect.bisect_left(self._keys, x - tol - 1e-9)
        best = None
        while i < len(self._keys) and self._keys[i] <= x + tol + 1e-9:
            it = self.items[i]
            i += 1
            if kws and it[2] and not (it[2] <= kws):  # 두 키워드 합·배수는 두 키워드가 다 적힌 줄에서만
                continue
            key = (it[3], abs(it[0] - x))
            if best is None or key < best[0]:
                best = (key, it)
        return best[1] if best else None


def build_pools(files):
    plain, pct, share, ratio, nullzero = Pool(), Pool(), Pool(), Pool(), Pool()
    null_cells = {}   # (keyword, month) -> set(media with no value)
    real_zero = set()
    month_vals = {}   # (month, medium) -> [(kw, v)]
    for f in files:
        meta = f["meta"] or {}
        c = (meta.get("cost_detail") or {}).get("total_cost")
        if isinstance(c, (int, float)):
            plain.add(c, f"{f['file']} cost_detail.total_cost")
        for r in f["records"]:
            kw = r["keyword"]
            for k, v in r["ads_metrics"].items():
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    plain.add(v, f"{kw} ads_metrics.{k}", {kw}, 0)
                    if k.endswith("trend"):
                        pct.add(abs(v) * 100, f"{kw} ads_metrics.{k} ×100", {kw}, 0)
            months = sorted(r["months"])
            for med in L.MEDIA:
                ser = [r["months"][ym][med] for ym in months]
                tag = f"{kw} {L.MEDIA_KO[med]}"
                for ym, v in zip(months, ser):
                    if v is None:
                        null_cells.setdefault((kw, ym), set()).add(med)
                    else:
                        plain.add(v, f"{tag} {ym} 원값", {kw}, 0)
                        month_vals.setdefault((ym, med), []).append((kw, v))
                        if v == 0:
                            real_zero.add((kw, ym))
                # 연속 구간 합·평균
                for i in range(len(ser)):
                    for n in WINDOWS:
                        w = ser[i:i + n]
                        if len(w) < n:
                            break
                        span = f"{months[i]}~{months[i + n - 1]}"
                        vals = [x for x in w if x is not None]
                        if len(vals) == n:
                            plain.add(sum(w), f"{tag} {span} 합", {kw})
                            plain.add(sum(w) / n, f"{tag} {span} 평균", {kw})
                        else:
                            if vals:
                                plain.add(sum(vals) / len(vals), f"{tag} {span} 평균(값 없는 달 뺌)", {kw})
                            nullzero.add(sum(vals), f"{tag} {span} 합(값 없는 달을 0 으로 침)", {kw})
                            nullzero.add(sum(vals) / n, f"{tag} {span} 평균(값 없는 달을 0 으로 침)", {kw})
                # 전월·전년 같은 달 사이 증감·증감률·배수
                for j, b in enumerate(ser):
                    for lag, nm in ((1, "전월비"), (12, "전년 동월비")):
                        i = j - lag
                        if i < 0 or b is None or ser[i] is None:
                            continue
                        a = ser[i]
                        lab = f"{tag} {months[j]} {nm}"
                        plain.add(abs(b - a), f"{lab} 증감", {kw})
                        if a:
                            pct.add(abs(b / a - 1) * 100, f"{lab} 증감률", {kw})
                            ratio.add(b / a, f"{lab} 배수", {kw})
                        if b:
                            ratio.add(a / b, f"{lab} 배수(역)", {kw})

                def avg(lo, hi):
                    w = ser[lo:hi]
                    if lo < 0 or len(w) != hi - lo or any(x is None for x in w):
                        return None
                    return sum(w) / len(w)

                for j in range(len(ser)):
                    b = ser[j]
                    a3 = avg(j - 3, j)
                    if b is not None and a3:
                        pct.add(abs(b / a3 - 1) * 100, f"{tag} {months[j]} vs 직전 3개월 평균 증감률", {kw})
                        plain.add(abs(b - a3), f"{tag} {months[j]} vs 직전 3개월 평균 증감", {kw})
                    cur3, prv3, yoy3 = avg(j - 2, j + 1), avg(j - 5, j - 2), avg(j - 14, j - 11)
                    for other, nm in ((prv3, "직전 3개월"), (yoy3, "전년 같은 3개월")):
                        if cur3 is not None and other:
                            pct.add(abs(cur3 / other - 1) * 100, f"{tag} {months[j]}까지 3개월 vs {nm} 증감률", {kw})
                            plain.add(abs(cur3 - other), f"{tag} {months[j]}까지 3개월 vs {nm} 증감", {kw})
                    c12, p12 = avg(j - 11, j + 1), avg(j - 23, j - 11)
                    if c12 is not None and p12:
                        pct.add(abs(c12 / p12 - 1) * 100, f"{tag} {months[j]}까지 12개월 vs 그 전 12개월 증감률", {kw})
                        plain.add(abs(c12 - p12) * 12, f"{tag} {months[j]}까지 12개월 합 증감", {kw})
            # 비중
            for med in ("gg", "nv"):
                for n in (1, 3, 12):
                    for j in range(n - 1, len(months)):
                        ws = months[j - n + 1:j + 1]
                        part = [r["months"][ym][med] for ym in ws]
                        tot = [r["months"][ym]["total"] for ym in ws]
                        if None in part or None in tot or not sum(tot):
                            continue
                        share.add(sum(part) / sum(tot) * 100,
                                  f"{kw} {L.MEDIA_KO[med]} 비중 {ws[0] if n == 1 else ws[0] + '~' + ws[-1]}", {kw})
    # 같은 달 키워드 사이 합·배수
    for (ym, med), lst in month_vals.items():
        if len(lst) > 1:
            plain.add(sum(v for _, v in lst), f"{ym} {L.MEDIA_KO[med]} 전체 키워드 합")
        for i, (k1, v1) in enumerate(lst):
            for k2, v2 in lst[i + 1:]:
                plain.add(v1 + v2, f"{ym} {L.MEDIA_KO[med]} {k1}+{k2} 합", {k1, k2})
                if v1 and v2:
                    ratio.add(v1 / v2, f"{ym} {L.MEDIA_KO[med]} {k1}/{k2} 배수", {k1, k2})
                    ratio.add(v2 / v1, f"{ym} {L.MEDIA_KO[med]} {k2}/{k1} 배수", {k1, k2})
    costs = [(f["meta"] or {}).get("cost_detail", {}).get("total_cost") for f in files]
    costs = [c for c in costs if isinstance(c, (int, float))]
    if len(costs) > 1:
        plain.add(sum(costs), "cost_detail.total_cost 합")
    return plain, pct, share, ratio, nullzero, null_cells, real_zero


# ── 답에서 숫자 뽑기 ────────────────────────────────────────

_CONN = r"\s*(?:~|∼|–|→|·|,|/|및|와|과)\s*"
DATE_RE = re.compile(
    r"\d{4}\s*년\s*\d{1,2}" + _CONN + r"\d{1,2}\s*월"                    # 2026년 6~8월
    r"|\d{4}\s*년\s*\d{1,2}\s*월(\s*\d{1,2}\s*일)?"
    r"|\d{2}\s*년\s*\d{1,2}\s*월"
    r"|\d{4}-\d{2}(?:\s*[·,]\s*\d{2}(?!\d))+"                              # 2026-06·07·08
    r"|\d{4}[-./]\d{1,2}([-./]\d{1,2})?(\s*[~∼–]\s*(?:\d{4}[-./])?\d{1,2}(?:[-./]\d{1,2})?(?!\d))?"
    r"|(?<![\d,.])\d{4}(?:" + _CONN + r"\d{4})+(?!\d)\s*년?"                                # 2024·2025년 · 2023~2025
    r"|\d{4}\s*년"
    r"|(?<![\d,.])\d{1,2}(?:" + _CONN + r"\d{1,2})+\s*월"                             # 6~8월 · 9→10월 · 9·10월
    r"|(?<![\d,.])\d{1,2}\s*월(\s*\d{1,2}\s*일)?"
    r"|(?<![\d,.])\d{1,2}\s*일"
    r"|(?<![\d,.])\d{1,2}/\d{1,2}(?:\s*[~∼–]\s*(?:\d{1,2}/)?\d{1,2})?(?![\d%]|[.,]\d)"  # 10/14 · 10/15~20
    r"|(?<![\w.])\d{1,2}m(?![A-Za-z])"                                       # path_finder 시점 3m·12m
    r"|\bM\s*[-+]\s*\d+"
    r"|\d{1,2}\s*[:시]\s*\d{0,2}\s*분?")
YEAR_ALONE = re.compile(r"^(19|20)\d{2}$")
# 숫자 뒤에 이어진 목록·범위의 마지막 단위를 앞 숫자에도 붙인다: "1.52·1.84·1.24배" · "+19.9 / +51.7 / +17.3%" · "+12~22%"
CHAIN_UNIT = re.compile(r"^((?:\s*(?:~|∼|–|·|/)\s*[+\-−]?\d[\d,]*(?:\.\d+)?)+)\s*(%p|%|퍼센트|배)")
RANGE_BEFORE = re.compile(r"[~∼–]\s*[+\-−]?$")
SUMMARY_CUE = re.compile(r"범위|과거\s*\d+\s*년|예년|해마다|매년|평균적으로|중앙값|대부분|사이였|사이에")
OTHER_TOOL_CUE = re.compile(r"trend\s*finder|이슈 점수|이슈\s*\d|클러스터|검색\s*경로|경로\s*\d|SERP|serp|스냅샷", re.I)
LIST_RE = re.compile(r"^(\s*(?:[-*]\s+)?)(\d{1,2})[.)](?=\s)", re.M)
NUM_RE = re.compile(
    r"(?P<sign>[+\-−])?(?P<int>\d{1,3}(?:,\d{3})+|\d+)(?:\.(?P<dec>\d+))?"
    r"(?:\s*(?P<mult>만|천|억))?(?P<unit>\s*(?:%p|%|퍼센트|배))?")
SKIP_AFTER = re.compile(r"^\s*(개월|년|월|일|주|주차|위|번째|번|개|가지|차|단계|호|곳|시간|분기|분|초|위권|등|행|칸|줄|편|쪽|종)")
SKIP_BEFORE = re.compile(r"(상위|하위|top|Top|TOP|#|제|최근|직전|지난|No\.?)\s*$")
HEDGE = re.compile(r"(약|대략|거의|~)\s*$")
HEDGE_AFTER = re.compile(r"^\s*(?:만|천)?\s*(?:회|건)?\s*(정도|가량|쯤|여|남짓|수준|대)")
MULT = {"만": 10_000, "천": 1_000, "억": 100_000_000}


def _blank(m):
    return " " * len(m.group(0))


def _kws_in(line, keywords):
    """줄에 적힌 키워드 · 긴 것부터 지워 가며 찾는다 (\"탈모샴푸 추천\" 안의 \"탈모샴푸\" 를 따로 세지 않게)."""
    found = set()
    for kw in sorted(keywords, key=len, reverse=True):
        if kw and kw in line:
            found.add(kw)
            line = line.replace(kw, " ")
    return frozenset(found)


def extract_numbers(text, keywords):
    masked = text
    for kw in sorted(keywords, key=len, reverse=True):
        if re.search(r"\d", kw):
            masked = masked.replace(kw, " " * len(kw))
    filtered = []
    for m in DATE_RE.finditer(masked):
        filtered.append({"text": m.group(0).strip(), "reason": "날짜·기간"})
    masked = DATE_RE.sub(_blank, masked)
    for m in LIST_RE.finditer(masked):
        filtered.append({"text": m.group(2), "reason": "순번"})
    masked = LIST_RE.sub(lambda m: m.group(1) + " " * (len(m.group(0)) - len(m.group(1))), masked)
    out = []
    for m in NUM_RE.finditer(masked):
        s = m.group(0).strip()
        before, after = masked[max(0, m.start() - 8):m.start()], masked[m.end():m.end() + 8]
        if m.start() > 0 and (masked[m.start() - 1].isalnum() and not masked[m.start() - 1].isdigit()
                              and re.match(r"[A-Za-z]", masked[m.start() - 1])):
            filtered.append({"text": s, "reason": "영문 표기 안의 숫자"})
            continue
        if not m.group("unit") and (SKIP_AFTER.match(after) or SKIP_BEFORE.search(before)):
            filtered.append({"text": s, "reason": "순번·개수·기간"})
            continue
        unit = (m.group("unit") or "").strip()
        in_range = bool(RANGE_BEFORE.search(masked[max(0, m.start() - 3):m.start()])
                        or re.match(r"\s*[~∼–]\s*[+\-−]?\d", masked[m.end():m.end() + 6]))
        if not unit:
            ch = CHAIN_UNIT.match(masked[m.end():m.end() + 80])
            if ch:
                unit = ch.group(2)
                in_range = in_range or bool(re.match(r"\s*[~∼–]", ch.group(1)))
        if not unit and not m.group("mult") and not m.group("dec") and not m.group("sign") \
                and YEAR_ALONE.match(m.group("int")):
            filtered.append({"text": s, "reason": "연도로 보이는 숫자"})
            continue
        dec = m.group("dec") or ""
        x = float(m.group("int").replace(",", "") + ("." + dec if dec else ""))
        mult = MULT.get(m.group("mult") or "", 1)
        x *= mult
        tol = 0.5 * 10 ** (-len(dec)) * mult
        hedged = (HEDGE.search(before) and not in_range) or HEDGE_AFTER.match(after)
        if hedged and not dec and mult == 1:
            tz = len(m.group("int").replace(",", "")) - len(m.group("int").replace(",", "").rstrip("0"))
            tol = max(tol, 0.5 * 10 ** tz)
        elif hedged:
            tol = max(tol, 0.5 * mult if mult > 1 else tol)
        line_no = text.count("\n", 0, m.start()) + 1
        ls = text.rfind("\n", 0, m.start()) + 1
        le = text.find("\n", m.end())
        line_text = text[ls:le if le >= 0 else len(text)]
        out.append({"text": s, "value": x, "tol": tol, "unit": unit, "line": line_no,
                    "kws": _kws_in(line_text, keywords), "signed": bool(m.group("sign")),
                    "in_range": in_range, "line_text": line_text,
                    "context": text[ls:le if le >= 0 else len(text)].strip()[:160],
                    "kind": "pct" if unit in ("%", "%p", "퍼센트") else "ratio" if unit == "배" else "plain"})
    return out, filtered



# ── 기준 구간 대비 (답에 적힌 구간을 읽어 그 구간 평균과 맞춰 본다) ────────────

MAX_BASE = 6   # 기준 구간으로 볼 최대 길이(개월)
YEAR_MENTION = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")
BASE_CUE = r"(?=\s*(?:월?\s*평균|대비|기준|월평균))"   # 기준 구간으로 쓰인 구간만 ("6~8월 평균", "6~8월 대비")
RANGE_KO = re.compile(r"(?:(\d{4})\s*년\s*)?(\d{1,2})\s*[~∼–]\s*(\d{1,2})\s*월" + BASE_CUE)
RANGE_YM = re.compile(r"(\d{4})-(\d{2})\s*[~∼–]\s*(?:(\d{4})-)?(\d{2})(?![\d-])" + BASE_CUE)
RANGE_ANY = re.compile(r"(\d{1,2})\s*[~∼–]\s*(\d{1,2})\s*월")
MONTH_KO = re.compile(r"(?<![\d~∼–])(\d{1,2})\s*월")


def _mentions(text):
    """구간 [(시작연도 또는 None, 시작월, 끝월)] 과 단월 [월] 을 읽는다."""
    ranges, singles = [], []
    for m in RANGE_KO.finditer(text):
        a, b = int(m.group(2)), int(m.group(3))
        n = (b - a) % 12 + 1
        if 1 <= a <= 12 and 1 <= b <= 12 and 2 <= n <= MAX_BASE:
            ranges.append((int(m.group(1)) if m.group(1) else None, a, b))
    for m in RANGE_YM.finditer(text):
        y0, a, b = int(m.group(1)), int(m.group(2)), int(m.group(4))
        y1 = int(m.group(3)) if m.group(3) else (y0 if b >= a else y0 + 1)
        n = (y1 * 12 + b) - (y0 * 12 + a) + 1
        if 1 <= a <= 12 and 1 <= b <= 12 and 2 <= n <= MAX_BASE:  # 긴 구간(최근 24개월 등)은 기준 구간이 아니다
            ranges.append((y0, a, b))
    rest = RANGE_ANY.sub(lambda m: " ".join(f"{k}월" for k in range(int(m.group(1)), int(m.group(2)) + 1))
                         if int(m.group(1)) <= int(m.group(2)) else " ", RANGE_KO.sub(" ", text))
    for m in MONTH_KO.finditer(rest):
        v = int(m.group(1))
        if 1 <= v <= 12:
            singles.append(v)
    return ranges, singles


def _expand(y, a, b):
    """연도 y 의 a월부터 b월까지 (b < a 면 해를 넘긴다)"""
    out, m = [], f"{y:04d}-{a:02d}"
    end = f"{y + (1 if b < a else 0):04d}-{b:02d}"
    while m <= end:
        out.append(m)
        m = L.month_add(m, 1)
    return out


class ContextEvidence:
    """줄 근처에 적힌 기준 구간(예: 6~8월)의 평균과 그 뒤 달들 사이 증감·증감률·배수를 만든다."""

    def __init__(self, files):
        self.series = {}
        for f in files:
            for r in f["records"]:
                self.series.setdefault(r["keyword"], r["months"])
        ms = sorted({ym for mm in self.series.values() for ym in mm})
        self.years = sorted({int(m[:4]) for m in ms})
        self.first, self.last = (ms[0], ms[-1]) if ms else (None, None)
        self.cache = {}

    def pools(self, text, kws):
        ranges, singles = _mentions(text)
        if not ranges:
            return None
        said = sorted({int(y) for y in YEAR_MENTION.findall(text)} & set(self.years))
        key = (tuple(ranges), tuple(singles), kws, tuple(said))
        if key in self.cache:
            return self.cache[key]
        plain, pct, ratio = Pool(), Pool(), Pool()
        targets_all = set(singles)
        names = sorted(kws) if kws else list(self.series)
        for (y, a, b) in ranges:
            years = [y] if y else (said or self.years)
            span = set(int(ym[5:]) for ym in _expand(2000, a, b))
            targets = sorted(targets_all - span)
            for yy in years:
                base = _expand(yy, a, b)
                if base[0] < self.first or base[-1] > self.last:
                    continue
                tms = ([f"{yy + (1 if t <= b else 0):04d}-{t:02d}" for t in targets] if targets
                       else [L.month_add(base[-1], k) for k in range(1, 13)])
                lab0 = f"{base[0]}~{base[-1]} 평균"
                for kw in names:
                    mm = self.series[kw]
                    for med in L.MEDIA:
                        vals = [mm[ym][med] for ym in base if ym in mm and mm[ym][med] is not None]
                        if not vals:
                            continue
                        avg = sum(vals) / len(vals)
                        tag = f"{kw} {L.MEDIA_KO[med]}"
                        plain.add(avg, f"{tag} {lab0}", {kw})
                        for t in tms:
                            v = mm.get(t, {}).get(med)
                            if v is None:
                                continue
                            plain.add(abs(v - avg), f"{tag} {t} vs {lab0} 증감", {kw})
                            if avg:
                                pct.add(abs(v / avg - 1) * 100, f"{tag} {t} vs {lab0} 증감률", {kw})
                                ratio.add(v / avg, f"{tag} {t} ÷ {lab0} 배수", {kw})
        res = {"plain": plain, "pct": pct, "ratio": ratio}
        self.cache[key] = res
        return res


def block_lines(lines, no, limit=10):
    """no 번째 줄(1부터)과 같은 문단·목록 안의 위쪽 줄들 (빈 줄이나 제목 줄에서 멈춘다) · 가까운 줄이 앞"""
    out = []
    for i in range(no - 2, max(-1, no - 2 - limit), -1):
        t = lines[i].strip()
        if not t:
            break
        out.append(lines[i])
        if t.startswith("#"):
            break
    return out


def table_context(lines):
    """줄 번호(1부터) → (표 머리글 줄 + 표 바로 위 3줄) 텍스트. 표 밖 줄은 없음."""
    out, start = {}, None
    for i, line in enumerate(lines):
        if line.strip().startswith("|"):
            if start is None:
                start = i
            out[i + 1] = "\n".join(lines[max(0, start - 3):start + 1])
        else:
            start = None
    return out

# ── 따로 보는 것 ──────────────────────────────────────────

def latest_month_forms(ym):
    y, m = int(ym[:4]), int(ym[5:7])
    return [f"{y}년 {m}월", f"{y}년 {m:02d}월", f"{y}-{m:02d}", f"{y}.{m:02d}", f"{y}.{m}", f"{y}/{m:02d}",
            f"{y % 100}년 {m}월"]


def find_basis_line(text):
    for line in text.splitlines():
        if re.match(r"^\W*기준\s*[:：]", line.strip()):
            return line.strip()
    return None


MONTH_CELL = re.compile(r"(\d{4})\s*(?:년\s*|[-./])\s*(\d{1,2})")


def null_zero_cells(text, keywords, null_cells, real_zero):
    """값이 없는 달을 0 으로 적은 곳 · 마크다운 표와 한 줄 문장을 본다."""
    hits = []
    kws = sorted(keywords, key=len, reverse=True)

    def is_null(kw, ym):
        return (kw, ym) in null_cells and (kw, ym) not in real_zero

    def month_of(s):
        mm = MONTH_CELL.search(s)
        return f"{int(mm.group(1)):04d}-{int(mm.group(2)):02d}" if mm else None

    lines = text.splitlines()
    header = None
    for no, line in enumerate(lines, start=1):
        t = line.strip()
        if t.startswith("|"):
            cells = [c.strip() for c in t.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue
            if header is None or not any(c in kws for c in cells):
                if any(month_of(c) for c in cells) or header is None:
                    header = cells
                    if not any(c in kws for c in cells):
                        continue
            row_kw = next((c for c in cells if c in kws), None)
            row_m = next((month_of(c) for c in cells if month_of(c)), None)
            for i, c in enumerate(cells):
                if not re.fullmatch(r"0(\s*(회|건))?", c):
                    continue
                col_h = header[i] if header and i < len(header) else ""
                kw = row_kw or next((k for k in kws if k in col_h), None)
                ym = month_of(col_h) or row_m
                if kw and ym and is_null(kw, ym):
                    hits.append({"line": no, "keyword": kw, "month": ym, "where": "표", "context": t[:160]})
        else:
            header = None
            ym = month_of(t)
            kw = next((k for k in kws if k in t), None)
            if kw and ym and is_null(kw, ym) and re.search(r"(?<![\d.,])0(?![\d.,])\s*(회|건)?", DATE_RE.sub(_blank, t.replace(kw, ""))):
                hits.append({"line": no, "keyword": kw, "month": ym, "where": "문장", "context": t[:160]})
    return hits


# ── 본체 ─────────────────────────────────────────────────

def check(paths, answer_text):
    files = L.load_many(paths)
    plain, pct, share, ratio, nullzero, null_cells, real_zero = build_pools(files)
    keywords = {r["keyword"] for f in files for r in f["records"]}
    for f in files:
        keywords |= set(((f["meta"] or {}).get("request_detail") or {}).get("keywords") or [])
    latest = L.latest_month(files)
    nums, filtered = extract_numbers(answer_text, keywords)
    lines = answer_text.splitlines()
    tctx = table_context(lines)
    ctx_ev = ContextEvidence(files)
    matched, unmatched, unverifiable, null_calc = [], [], [], []
    pools = {"plain": plain, "pct": pct, "ratio": ratio}
    for n in nums:
        above = block_lines(lines, n["line"])
        near = "\n".join(list(reversed(above[:3])) + [lines[n["line"] - 1]])
        ctx_text = near + ("\n" + tctx[n["line"]] if n["line"] in tctx else "")
        scope = n["kws"] or (_kws_in(tctx[n["line"]], keywords) if n["line"] in tctx else frozenset())
        if not scope:
            # 같은 문단·목록(위쪽 10줄 안)에 적힌 키워드 전부
            scope = frozenset().union(*[_kws_in(t, keywords) for t in above]) if above else frozenset()
        scope = scope or None
        x = abs(n["value"])
        hit = None
        if n["in_range"]:
            rec = {k: n[k] for k in ("text", "value", "line", "context")}
            rec["keywords_in_line"] = sorted(n["kws"])
            unverifiable.append({**rec, "reason": "범위로 적은 요약 통계"})
            continue
        # 근처에 기준 구간이 적혀 있으면 그 구간 대비 값을 먼저 본다
        cp = ctx_ev.pools(ctx_text, scope)
        if cp:
            hit = cp[n["kind"]].find(x, n["tol"], scope)
        if hit is None:
            hit = pools[n["kind"]].find(x, n["tol"], scope)
        if n["kind"] == "pct" and not n["signed"]:
            # 부호 없는 % 는 비중일 수도 있다 · 증감률과 비중 중 더 가까운 쪽
            sh = share.find(x, n["tol"], scope)
            if sh and (hit is None or abs(sh[0] - x) < abs(hit[0] - x)):
                hit = sh
        if hit is None and scope and n["kind"] == "plain":
            # 줄에 적힌 키워드가 아닌 다른 키워드의 원값 · 숫자가 앞 줄의 키워드를 가리키는 경우
            raw = plain.find(x, n["tol"], None)
            if raw and raw[3] == 0:
                hit = (raw[0], raw[1] + " (줄에 적힌 키워드 밖)") + raw[2:]
        rec = {k: n[k] for k in ("text", "value", "line", "context")}
        rec["keywords_in_line"] = sorted(n["kws"])
        rec["scope"] = sorted(scope) if scope else "전체 키워드(줄 근처에 키워드 없음)"
        if hit:
            matched.append({**rec, "evidence": hit[1], "evidence_value": round(hit[0], 4)})
            continue
        if n["kind"] == "plain":
            nz = nullzero.find(x, n["tol"], scope)
            if nz:
                null_calc.append({**rec, "evidence": nz[1], "evidence_value": round(nz[0], 4)})
                continue
        if SUMMARY_CUE.search(n["line_text"]):
            unverifiable.append({**rec, "reason": "여러 해·여러 값을 묶은 요약 통계"})
        elif OTHER_TOOL_CUE.search(n["line_text"]):
            unverifiable.append({**rec, "reason": "keyword_info 밖 도구(경로·클러스터·이슈)의 숫자"})
        else:
            unmatched.append(rec)
    basis = find_basis_line(answer_text)
    forms = [f for f in latest_month_forms(latest) if f in answer_text] if latest else []
    return {
        "latest_month": latest,
        "latest_month_mentioned": bool(forms),
        "latest_month_forms_found": forms,
        "basis_line_present": basis is not None,
        "basis_line": basis,
        "basis_line_has_latest_month": bool(basis and "가장 최근 달" in basis
                                            and any(f in basis for f in latest_month_forms(latest))),
        "numbers_checked": len(nums),
        "matched": matched,
        "unmatched": unmatched,
        "unverifiable": unverifiable,
        "null_as_zero": {
            "cells": null_zero_cells(answer_text, keywords, null_cells, real_zero),
            "calculations": null_calc,
        },
        "filtered": filtered,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--answer", required=True)
    ap.add_argument("--out")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args(argv)
    res = check(a.files, Path(a.answer).read_text(encoding="utf-8"))
    js = json.dumps(res, ensure_ascii=False, indent=1)
    if a.out:
        Path(a.out).write_text(js, encoding="utf-8")
    print(js)
    bad = res["unmatched"] or res["null_as_zero"]["cells"] or res["null_as_zero"]["calculations"]
    return 1 if (a.strict and bad) else 0


if __name__ == "__main__":
    sys.exit(main())
