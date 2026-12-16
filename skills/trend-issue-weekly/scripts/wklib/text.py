"""글자 다루기 · 비교용 정규화와 구간 표기.

비교는 모두 이 모듈의 함수를 거친다. 규칙이 여러 곳에 흩어지면 select 와 diff 가
같은 검색어를 서로 다르게 본다.
"""
import hashlib
import re
import unicodedata

_SPACE = re.compile(r"\s+")
_PUNCT = re.compile(r"[\s\-_.·,:;!?'\"()\[\]{}/\\|]+")


def norm(s):
    """소문자 · 유니코드 정규화 · 공백 하나로."""
    s = unicodedata.normalize("NFKC", str(s or "")).lower().strip()
    return _SPACE.sub(" ", s)


def compact(s):
    """공백과 문장부호를 뺀 비교 키. '클로드 듀엣' == '클로드듀엣'."""
    return _PUNCT.sub("", norm(s))


def tokens(s):
    return [t for t in _PUNCT.split(norm(s)) if t]


def is_hangul(ch):
    return "가" <= ch <= "힣"


def meaningful(tok, common, min_hangul=2, min_latin=3):
    """한 글자·흔한 말을 걸러 낸 '뜻 있는 말'인지.

    한글은 두 글자부터, 라틴 문자는 세 글자부터 (kt·ai 같은 두 글자 약어는 흔한 말 목록
    밖이라도 단독으로는 겹침 근거가 되지 않는다). 숫자만 있는 말은 버린다.
    """
    t = compact(tok)
    if not t or t in common or t.isdigit():
        return False
    if any(is_hangul(c) for c in t):
        return len(t) >= min_hangul
    return len(t) >= min_latin


def bucket_to_volume(b):
    """'5만+' · '2천+' · '50000+' · '100+' → 정수. 모르면 None."""
    if b is None:
        return None
    if isinstance(b, (int, float)):
        return int(b)
    s = str(b).replace(",", "").replace("+", "").strip()
    m = re.fullmatch(r"([\d.]+)\s*(만|천)?", s)
    if not m:
        return None
    n = float(m.group(1))
    n *= {"만": 10000, "천": 1000}.get(m.group(2) or "", 1)
    return int(round(n))


def bucket_label(n):
    """정수 → 화면 표기. 기존 실물(build.py)과 같은 규칙."""
    if n is None:
        return ""
    if n >= 10000:
        return "%g만+" % (n / 10000)
    if n >= 1000:
        return "%g천+" % (n / 1000)
    return "%d+" % n


def slug(s):
    """이슈 id · 파일 이름용 · ASCII 만. 한글 등이 섞이면 'i' + 비교 키의 해시 8자리.

    파일 이름에 한글을 쓰면 macOS(NFD)와 리눅스(NFC) 사이에서 같은 이름이 다르게 보일 수 있다.
    """
    t = re.sub(r"[^a-z0-9]+", "-", norm(s)).strip("-")
    if t and t.replace("-", "") == compact(s) and compact(s).isascii():
        return t
    return "i" + hashlib.sha1(compact(s).encode("utf-8")).hexdigest()[:8]
