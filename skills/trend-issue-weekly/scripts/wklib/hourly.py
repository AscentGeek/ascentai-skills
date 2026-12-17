"""구글 트렌드 탐색 화면에서 최근 7일 시간별 관심도 읽기 (헤드리스 Chrome, 선택 단계).

탐색 화면은 값을 자바스크립트로 그리므로 페이지를 한 번 요청해서는 나오지 않는다. 이미 깔린 Chrome 을
헤드리스로 띄워 화면을 그리게 한 뒤(--dump-dom, 가상 시간 예산 안에서 스크립트 실행) 그려진 HTML 의
그래프 접근성 표(<table>)에서 값을 읽는다. 파이썬 표준 라이브러리만 쓴다.

Chrome 찾는 순서: 환경 변수 CHROME_PATH (클라우드 실행 VM 에 미리 잡혀 있음) → 흔한 설치 경로.

원칙 — 한 번 시도하고, 막히면 그 칸을 건너뛴다.
  - 재시도 반복 · 프록시 · 쿠키 가져오기 · 사용자 에이전트 위장 같은 회피는 넣지 않는다.
    빈 프로필(임시 user-data-dir)로 Chrome 기본 그대로 연다.
  - 429 · 로봇 확인 · 표가 안 뜸 · Chrome 없음 → HourlyError(코드, 정확한 사유) 로 끝낸다.
  - 못 받은 실행에서는 묵은 곡선을 옮기지 않는다. 페이지는 급상승 목록의 시작·끝 시각으로
    "언제 떠서 언제 식었나" 막대를 대신 그린다 (build.timeline_of).
"""
import datetime as dt
import html.parser
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.parse

MAX_TERMS = 5
CHROME_CANDIDATES = [
    "/usr/bin/google-chrome", "/usr/bin/google-chrome-stable", "/usr/bin/chromium", "/usr/bin/chromium-browser",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
]


class HourlyError(Exception):
    def __init__(self, code, reason):
        super().__init__(reason)
        self.code = code
        self.reason = reason


def find_chrome():
    env = os.environ.get("CHROME_PATH")
    if env and os.path.exists(env):
        return env
    for c in CHROME_CANDIDATES:
        if os.path.exists(c):
            return c
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        p = shutil.which(name)
        if p:
            return p
    return None


def explore_url(terms, geo="KR"):
    q = {"date": "now 7-d", "geo": geo.upper(), "q": ",".join(terms), "hl": "ko"}
    return "https://trends.google.com/trends/explore?" + urllib.parse.urlencode(q, safe=",")


class _Tables(html.parser.HTMLParser):
    """그려진 HTML 에서 표만 뽑는다: [[[셀 글자, ...], ...행], ...표]"""

    def __init__(self):
        super().__init__()
        self.tables, self._cell, self._row, self._depth = [], None, None, 0

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self._depth += 1
            self.tables.append([])
        elif tag == "tr" and self._depth:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None:
            self._row.append("".join(self._cell).replace("‪", "").replace("‬", "").strip())
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self.tables:
                self.tables[-1].append(self._row)
            self._row = None
        elif tag == "table" and self._depth:
            self._depth -= 1

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


_LABEL = re.compile(r"(\d+)월 (\d+)일 (오전|오후) (\d+):(\d+)")


def parse_label(s, now):
    """'12월 10일 오전 3:00' → '2026-12-10T03:00'. 연도는 표에 없어서 오늘 기준으로 정한다(연말·연초 넘김 처리)."""
    m = _LABEL.search(s)
    if not m:
        raise ValueError("시각 표기를 못 읽음: %r" % s)
    mon, day, ampm, h, mi = int(m.group(1)), int(m.group(2)), m.group(3), int(m.group(4)) % 12, m.group(5)
    if ampm == "오후":
        h += 12
    year = now.year - 1 if mon > now.month + 1 else now.year
    return "%04d-%02d-%02dT%02d:%s" % (year, mon, day, h, mi)


def tables_from_dom(dom):
    p = _Tables()
    p.feed(dom)
    return p.tables


def to_hourly(tables, terms, url, now):
    """화면 표 → {"source","captured_at","times","series"}.
    표 0: 머리줄에 검색어, 표 1: 시각 + 검색어별 값 (2026-12 화면 구조)."""
    hourly = None
    for t in tables:
        if len(t) > 24 and t[0] and t[0][0].lower() in ("x", "시간", "time"):
            hourly = t
            break
    if hourly is None:
        raise HourlyError(4, "NO_TABLE 그려진 화면에 시간별 표가 없음 (표 %d개)" % len(tables))
    head = next((t[0] for t in tables if t and t[0] and t is not hourly and len(t[0]) > 1), None)
    names = [h for h in (head[1:] if head else []) if h] or terms
    rows = hourly[1:]
    times = [parse_label(r[0], now) for r in rows]
    for a, b in zip(times, times[1:]):
        if (dt.datetime.fromisoformat(b) - dt.datetime.fromisoformat(a)) != dt.timedelta(hours=1):
            raise HourlyError(4, "BAD_TABLE 시간 간격이 1시간이 아님: %s → %s" % (a, b))
    series = {}
    for i, name in enumerate(names):
        vals = []
        for r in rows:
            v = (r[i + 1] if i + 1 < len(r) else "").replace("<1", "0")
            vals.append(int(v) if v.isdigit() else 0)
        series[name] = vals
    return {"source": url, "captured_at": now.isoformat(timespec="minutes"),
            "note": "상대값(가장 높은 시점=100). 탐색 화면의 그래프 표를 헤드리스 Chrome 으로 읽음. 마지막 시각은 진행 중이라 낮을 수 있음.",
            "times": times, "series": series}


def blocked_reason(dom):
    low = dom.lower()
    if "/sorry/" in low or "unusual traffic" in low or "recaptcha" in low or "로봇이 아닙니다" in dom:
        return 3, "ROBOT_CHECK 로봇 확인 화면이 뜸"
    if "error 429" in low or "too many requests" in low or ">429<" in low:
        return 2, "HTTP 429 요청이 거절됨 (too many requests)"
    return None


def fetch_hourly(terms, out, geo="KR", budget_ms=30000, timeout_s=90, now=None, chrome=None, runner=subprocess.run,
                 dom_out=None):
    """한 번 시도. 성공하면 (파일 경로, 자료), 실패하면 HourlyError."""
    terms = [t for t in terms if t][:MAX_TERMS]
    if not terms:
        raise HourlyError(1, "검색어가 없음")
    chrome = chrome or find_chrome()
    if not chrome:
        raise HourlyError(5, "CHROME_MISSING Chrome 을 찾지 못함 (CHROME_PATH 없음, 흔한 경로에도 없음)")
    url = explore_url(terms, geo)
    now = now or dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))
    prof = tempfile.mkdtemp(prefix="wk-chrome-")
    cmd = [chrome, "--headless=new", "--disable-gpu", "--no-sandbox", "--no-first-run", "--no-default-browser-check",
           "--user-data-dir=" + prof, "--lang=ko-KR", "--virtual-time-budget=%d" % budget_ms, "--dump-dom", url]
    try:
        r = runner(cmd, capture_output=True, text=True, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        raise HourlyError(4, "TIMEOUT Chrome 이 %d초 안에 끝나지 않음" % timeout_s)
    except OSError as e:
        raise HourlyError(5, "CHROME_LAUNCH_FAILED %s" % e)
    finally:
        shutil.rmtree(prof, ignore_errors=True)
    dom = r.stdout or ""
    if dom_out:  # 실패 사유를 사람이 확인할 수 있게 그려진 HTML 을 남긴다
        with open(dom_out, "w", encoding="utf-8") as f:
            f.write(dom)
    if r.returncode != 0 and not dom:
        raise HourlyError(5, "CHROME_FAILED 종료 코드 %s: %s" % (r.returncode, (r.stderr or "").strip().splitlines()[-1:]))
    blocked = blocked_reason(dom)
    tables = tables_from_dom(dom)
    if blocked and not any(len(t) > 24 for t in tables):
        raise HourlyError(*blocked)
    data = to_hourly(tables, terms, url, now)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    return out, data
