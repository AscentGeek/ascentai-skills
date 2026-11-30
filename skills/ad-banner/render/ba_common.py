"""ba_common.py · 광고 배너 공통 · 사이즈 · 이미지 형식 · 글자 수 · 프롬프트 조립 규칙.

숫자·규칙은 여기 한 곳에 둔다. 화면 문구는 labels/ad-banner.<lang>.json 에서만 온다.
프롬프트(영문)는 외부 이미지 생성 툴에 붙여 넣는 원문이라 언어와 무관하게 영어로 조립한다.
"""
import re

# 배너 카피 한도 · 공백 포함 글자 수 (전각도 1자)
LIMIT = {"main": 20, "sub": 30, "cta": 10}
APPEAL_MAX = 20   # 소구 한 줄 · '사실 · 이점' 짧게 (탭 · 요약에 그대로 보인다 · 자세한 사실은 evidence.fact)

COPY_TYPES = ("informational", "emotional", "problem_solving", "hooking")
TONES = ("formal", "trendy", "emotional_tone", "direct")

# 배너 방향 3개 · 형식은 고정하지 않는다 (콘셉트는 LLM 이 정한다) · 코드가 알아야 하는 것만 값으로 받는다
PRODUCT_MODES = ("photo", "scene")         # photo = 받은 제품 사진을 그대로 살림 · scene = 사진을 참조로 장면 속에 새로 그림
# 사람이 나오면 · 그림 유형은 두지 않는다 (장면은 비주얼 포인트가 정한다) · 안전 장치 한 줄만 늘 붙인다
PERSON_LINE = "Any person shown is fictional and resembles no real individual."
LAYOUT_PRESETS = ("left", "right", "top", "bottom", "center")   # 글자 블록 자리 (나머지는 비주얼)
CIRCLED = "①②③④⑤⑥⑦⑧⑨"

# 비율 4개 → (사이즈 key, 폭, 높이, 비율, 배치 종류, 쓰일 곳 영문)
# 구글 반응형 디스플레이 이미지는 글자·로고를 얹을 수 없어 다루지 않는다 (Google Ads 도움말 9823397)
RATIOS = {
    "1.91:1": ("1200x628", 1200, 628, "1.91:1", "wide", "link-preview (OG) ad image for Kakao and Naver"),
    "1:1": ("1080x1080", 1080, 1080, "1:1", "square", "Instagram and Facebook feed ad"),
    "4:5": ("1080x1350", 1080, 1350, "4:5", "portrait", "Instagram vertical feed ad"),
    "9:16": ("1080x1920", 1080, 1920, "9:16", "story", "Stories, Reels and TikTok ad"),
}
DEFAULT_RATIOS = ("1:1",)

# 사이즈 종류별 · 세이프존 % · 서브 카피를 싣는지 · 세로형인지 · 매체 화면이 가리는 영역
KIND = {
    "wide": {"safe": 8, "sub": True, "tall": False, "ui": ""},
    "square": {"safe": 8, "sub": True, "tall": False, "ui": ""},
    "portrait": {"safe": 12, "sub": True, "tall": True, "ui": ""},
    "story": {"safe": 10, "sub": True, "tall": True,
              "ui": "Keep the top 14% and the bottom 35% free of any text (the Stories, Reels and TikTok interfaces cover them)."},
}

# 글자 블록 자리 → 영문 지시 · 세로형에서는 왼쪽·오른쪽 열이 너무 좁아 위·아래로 바꾼다
ZONE = {
    "left": "the left third of the frame",
    "right": "the right third of the frame",
    "top": "the upper third of the frame",
    "bottom": "the lower third of the frame",
    "center": "the centre of the frame, over the scene",
}
TALL_SWAP = {"left": "top", "right": "bottom"}
ALIGN = {"left": "left-aligned", "right": "left-aligned", "top": "centred", "bottom": "centred", "center": "centred"}


def effective_preset(preset, kind):
    return TALL_SWAP.get(preset, preset) if KIND[kind]["tall"] else preset


# 시장 → 이미지에 찍을 글자의 언어 · 문자 · 기본 서체
RENDER_LANG = {
    "kr": ("Korean", "Hangul", "Noto Sans KR Black"),
    "jp": ("Japanese", "Hiragana/Katakana/Kanji", "Noto Sans JP Black"),
    "us": ("English", "the Latin alphabet", "Inter Black"),
}

HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
COLOR_ROLES = ("text", "button")   # 브랜드 색 · 배경은 방향마다 자유 (2026-11-23) · background 는 선택 (시안 배경색)

# 검수표 · 표현 자동 점검 (걸리면 '확인 필요')


def sizes_for(ratios):
    """비율 목록 → 사이즈 목록 (고른 순서 · 중복 제거)."""
    out, seen = [], set()
    for r in ratios or DEFAULT_RATIOS:
        if r in RATIOS and r not in seen:
            seen.add(r)
            k, w, h, ratio, kind, use = RATIOS[r]
            out.append({"key": k, "w": w, "h": h, "ratio": ratio, "kind": kind, "use": use})
    return out


def text_len(s):
    """배너 카피 글자 수 · 공백 포함."""
    return len(str(s or ""))


# 글자 크기 지시 (영문) · 공백 뺀 글자 수 상한 → 지시 · 페이지 JS 도 이 표를 쓴다
SUB_HINTS = {
    "narrow": [[14, "small-medium"], [999, "small; wrap to 2 lines if it exceeds the safe zone width"]],
    "wide": [[999, "small-medium"]],
}
HINTS = {
    "narrow": [[7, "large, one line"], [11, "medium-large; break into 2 lines if one line risks clipping"],
               [999, "medium; wrap into 2 lines and shrink until every character is fully visible"]],
    "wide": [[10, "large"], [16, "medium-large; wrap to 2 lines if needed"], [999, "medium; wrap to 2 lines, never clip"]],
}

# 프롬프트 글자 항목 (영문 · {n} 순번 · {t} 문구 · {hint} 크기) · 페이지 JS 가 이 틀로 조립한다
ITEMS = {
    "sub": '({n}) the sub line "{t}" \u2014 {hint}, clearly smaller and lighter than the headline',
    "main": '({n}) the headline "{t}" \u2014 the largest text ({hint})',
    "main_lines": '({n}) the headline in {k} lines: {t} \u2014 the largest text ({hint})',
    "cta": '({n}) a button with the text "{t} \u2192", kept on one line',
}


def size_hint(text, kind):
    """헤드라인 글자 수 · 비율 → 글자 크기 지시."""
    n = len(str(text or "").replace(" ", ""))
    table = HINTS["narrow" if kind in ("portrait", "story") else "wide"]
    return next(h for lim, h in table if n <= lim)


# ── 이미지 3장 · 같은 카피 · 비주얼 포인트로 글자 디자인만 달리해 서로 다른 그림이 나오게 (글자 디자인 목록 · 원문 그대로)
# 1장째 = 시안의 글자 자리(layout.preset · 페이지 배치 가이드) · 2 · 3장째 = 아래 4개 중 DESIGN_PAIRS 의 2개
# 원본 목록은 6개 · 강조점을 바꾸는 sub_emphasis(서브가 메인보다 큼) · cta_driven(CTA 가 가장 큼)은 뺐다 · 헤드라인이 늘 주인공 (2026-11-25)
# (글자 크기는 글자 수 힌트가 우선 · CTA 만 디자인 크기) · 해석 폭(보수 · 균형 · 창의)은 SHOTS 로 3장을 달리한다
N_IMAGES = 3
TEXT_DESIGN_LIST = [
    {"id": "hero_headline", "textLayout": {
        "main": {"position": "Center", "size": "Extra-Large — dominant, 3× larger than sub", "emphasis": "Maximum — boldest weight, highest contrast"},
        "sub": {"position": "Just above main, Center-aligned", "size": "Small — understated supporting line", "emphasis": "Low — thin weight, subtle"},
        "cta": {"position": "Bottom-Center", "size": "Medium", "emphasis": "Medium — clear button shape"}}},
    {"id": "left_hierarchy", "textLayout": {
        "main": {"position": "Center-Left", "size": "Large — primary heading, left-aligned", "emphasis": "High — bold weight, strong presence"},
        "sub": {"position": "Above main, Left-aligned", "size": "Medium — secondary line, clearly smaller than main", "emphasis": "Medium — regular weight"},
        "cta": {"position": "Below main, Left-aligned", "size": "Small-Medium — rounded pill button", "emphasis": "Medium — accent color fill"}}},
    {"id": "balanced_center", "textLayout": {
        "main": {"position": "Center", "size": "Large — headline but not overwhelming", "emphasis": "High — bold, clear hierarchy"},
        "sub": {"position": "Below main, Center-aligned", "size": "Medium-Large — nearly matching main, paired", "emphasis": "Medium-High — visible, balanced with main"},
        "cta": {"position": "Bottom-Center", "size": "Medium", "emphasis": "Medium — pill or bar button"}}},
    {"id": "spread_apart", "textLayout": {
        "main": {"position": "Center of image", "size": "Large — anchored in the middle", "emphasis": "High — bold, eye-catching"},
        "sub": {"position": "Top area", "size": "Small-Medium — top caption or tagline", "emphasis": "Low-Medium — light, airy"},
        "cta": {"position": "Bottom edge", "size": "Medium — grounded at bottom", "emphasis": "Medium — contrasting bar or pill"}}},
]

# 2 · 3장째 글자 항목 · 자리 · 크기 · 강조를 디자인에서 받는다 (RULE 1b)
ITEMS_DESIGN = {
    "sub": '({n}) the sub line "{t}" — at {pos}; size: {hint}; emphasis: {emph}',
    "main": '({n}) the headline "{t}" — at {pos}; size: {hint}; emphasis: {emph}',
    "main_lines": '({n}) the headline in {k} lines: {t} — at {pos}; size: {hint}; emphasis: {emph}',
    "cta": '({n}) a button with the text "{t} →", kept on one line — at {pos}; size: {size}; emphasis: {emph}',
}


# 2 · 3장째 글자 디자인 · 1장째 글자 자리(preset)와 가장 다른 두 개 (해시로 고르면 3장이 비슷하게 나와 바꿨다 · 2026-11-24)
DESIGN_PAIRS = {
    "left": ("hero_headline", "spread_apart"), "right": ("hero_headline", "spread_apart"),
    "top": ("left_hierarchy", "spread_apart"), "center": ("left_hierarchy", "spread_apart"),
    "bottom": ("left_hierarchy", "spread_apart"),
}

# 3장의 해석 폭 · 원본은 3장마다 생성 온도를 0.4 · 1.0 · 1.4 (conservative · balanced · creative) 로 달리한다
# (communication/llm/profiles.py BANNER_VARIANTS) · 외부 이미지 툴에는 온도를 줄 수 없어 같은 세 단계를 문장으로 준다
# 비주얼 포인트(장면)는 3장 모두 같다 · 장마다 따로 들어가므로 다른 장과 비교하는 말은 쓰지 않는다
SHOTS = (
    "Interpretation: conservative — follow the visual details faithfully, in a natural, steady composition.",
    "Interpretation: balanced — follow the visual details, with natural freedom in viewpoint and composition.",
    "Interpretation: creative — keep the place, subjects and action of the visual details, but be bold with viewpoint, "
    "composition, light and colour.",
)
SHOT_NOTE = "Create this image fresh; do not edit or copy any earlier image."


def designs_for(preset):
    """2 · 3장째 글자 디자인 · 1장째 글자 자리(layout.preset)와 가장 다른 두 개."""
    by_id = {d["id"]: d for d in TEXT_DESIGN_LIST}
    return [by_id[i] for i in DESIGN_PAIRS.get(preset, DESIGN_PAIRS["center"])]


def sub_hint(text, kind):
    n = len(str(text or "").replace(" ", ""))
    table = SUB_HINTS["narrow" if kind in ("portrait", "story") else "wide"]
    return next(h for lim, h in table if n <= lim)
