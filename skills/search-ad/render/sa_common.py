"""sa_common.py · 검색광고 공통 · 키워드 선정 기준 · 시즌 · 카피 글자 수 · 서식.

원자료 파서 · 키워드 표기 · fmt 는 공용 모듈 seg_common.py 에 있고 여기서 그대로 다시 내보낸다 (C.norm_kw 등).
"""
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from seg_common import (  # noqa: E402,F401 · 다시 내보냄
    COMP, cluster_communities, fmt, keyword_rows, load_json, load_keyword_rows, norm_kw, num, unwrap_content_blocks)

# 구글 반응형 검색광고 글자 수 한도 · 한국어·일본어·중국어 같은 전각 문자는 2자로 센다 (Google Ads 도움말)
LIMIT = {"headline": 30, "description": 90}
# 반응형 검색광고 칸 수 (헤드라인 최대 15 · 설명 최대 4)
H_MIN, H_MAX, D_N = 10, 15, 4
# 키워드 선정 공통 하한 (구글 월 검색량)
VOL_FLOOR = 10
# 인텐트 그룹 키워드 기준 (crit 은 이 코드를 '+' 로 잇는다 · 예 'vol+eff')
CRIT_ORDER = ("vol", "eff", "low", "sea")
CRIT_NAMES = {"vol": "볼륨", "eff": "효율", "low": "빈틈", "sea": "시즌"}  # i18n-ok · 콘솔용 · 페이지는 crit.*
# 시즌: 다가오는 SEASON_AHEAD 개월이 해마다 그 해 평균의 SEASON_RATIO 배 이상이었던 키워드
SEASON_AHEAD = 2
SEASON_RATIO = 1.3
SEASON_MIN_MONTHS = 24   # 2년치 이상 데이터가 있어야 판정 (신제품·신조어 제외)
SEASON_MIN_AVG = 30      # 평소 월 검색량이 이 이상이어야 판정 (작은 키워드의 우연한 튐 제외)


def upcoming_months(today, n=SEASON_AHEAD):
    """오늘 다음 달부터 n 개월 → ['2026-12', '2027-01']."""
    y, m, out = today.year, today.month, []
    for _ in range(n):
        m += 1
        if m > 12:
            y, m = y + 1, 1
        out.append(f"{y}-{m:02d}")
    return out


def season_index(series, months):
    """[(YYYY-MM, 구글 검색량)] → 다가오는 달이 그 해 평균의 몇 배였는지 (해마다 계산해 평균 · 성장 효과 제거).
    판정할 수 없으면 None."""
    s = sorted((m, v or 0) for m, v in series if m)
    if len(s) < SEASON_MIN_MONTHS or sum(v for _, v in s) / len(s) < SEASON_MIN_AVG:
        return None
    want = {m[5:] for m in months}
    idx = []
    for i in range(len(s) - 12, -1, -12):   # 최근부터 12개월 묶음
        blk = s[i:i + 12]
        avg = sum(v for _, v in blk) / 12
        vals = [v / avg for m, v in blk if m[5:] in want] if avg > 0 else []
        if vals:
            idx.append(sum(vals) / len(vals))
    return round(sum(idx) / len(idx), 2) if len(idx) >= 2 else None


def month_profile(series):
    """[(YYYY-MM, 구글 검색량)] → 1~12월이 그 해 평균의 몇 배였는지 (해마다 계산해 평균) · 12개 값.
    시즌 판정과 같은 조건(2년 이상 · 평소 월 검색량 SEASON_MIN_AVG 이상)이 아니면 None. 페이지의 시즌 히트맵에 쓴다."""
    s = sorted((m, v or 0) for m, v in series if m)
    if len(s) < SEASON_MIN_MONTHS or sum(v for _, v in s) / len(s) < SEASON_MIN_AVG:
        return None
    acc = {i: [] for i in range(1, 13)}
    for i in range(len(s) - 12, -1, -12):
        blk = s[i:i + 12]
        avg = sum(v for _, v in blk) / 12
        if avg > 0:
            for m, v in blk:
                acc[int(m[5:7])].append(v / avg)
    if any(not acc[i] for i in acc):
        return None
    return [round(sum(acc[i]) / len(acc[i]), 2) for i in range(1, 13)]


def crit_tokens(c):
    return [t for t in (c or "").split("+") if t]


def crit_name(c):
    return " · ".join(CRIT_NAMES[t] for t in crit_tokens(c))
# 볼륨 중심은 하한 이상 키워드 중 검색량 큰 순으로 이 수까지
VOL_TOP = 10
COPY_TYPES = ("informational", "emotional", "problem_solving", "hooking")
TONES = ("formal", "trendy", "emotional_tone", "direct")
# 카피 분류 · 코드 → 콘솔 표기 (LLM 이 읽는 검사·요약 출력). 페이지는 코드만 받고 labels 의 hcls.* · dcls.* 로 그린다
H_CLS = {"kw": "키워드 대응", "benefit": "혜택", "feature": "기능", "brand": "브랜드", "cta": "CTA"}  # i18n-ok
D_CLS = {"benefit": "혜택", "feature": "기능", "trust": "망설임 해소", "cta": "CTA"}  # i18n-ok
TYPE_NAMES = {"informational": "정보형", "emotional": "감성형", "problem_solving": "문제 해결형", "hooking": "후킹형"}  # i18n-ok · 콘솔용
TONE_NAMES = {"formal": "공식적·전문적", "trendy": "트렌디·젊음", "emotional_tone": "감성적·공감", "direct": "직접적·임팩트"}  # i18n-ok · 콘솔용
H_MIN_ROLE = {"kw": 3, "benefit": 2, "feature": 2, "brand": 1, "cta": 2}
INTENT_LABEL = (("i", "정보"), ("n", "탐색"), ("c", "상업"), ("t", "거래"))  # i18n-ok · 콘솔용 · 페이지는 intent.*
COMP_LABEL = {"low": "낮음", "medium": "보통", "high": "높음"}  # i18n-ok · 콘솔용 · 페이지는 comp.*


# ─────────────── 글자 수 ───────────────

def ad_width(text):
    """구글 광고 글자 수 · 전각(W·F) 문자는 2, 나머지는 1."""
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in str(text or ""))



# ─────────────── 서식 ───────────────

def usd(v):
    return "–" if v is None else f"${v:,.2f}"


def intent_label(it):
    """intent {i,n,c,t} → '정보/상업' 같은 표기 · 없으면 '–'."""
    return "/".join(lab for k, lab in INTENT_LABEL if (it or {}).get(k)) or "–"


def intent_code(it):
    """intent {i,n,c,t} → 'ic' 같은 코드 문자열 (페이지 데이터 · 표기는 labels 의 intent.*)."""
    return "".join(k for k, _ in INTENT_LABEL if (it or {}).get(k))


def is_buy(it):
    """상업 또는 거래 의도."""
    return bool((it or {}).get("c") or (it or {}).get("t"))
