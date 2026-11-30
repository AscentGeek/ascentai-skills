"""sb_common.py · 광고 스토리보드 공통 · 길이 · 스토리 유형 · 장면 수 · 글자 수 · 장면 이미지 프롬프트 틀.

숫자 · 규칙은 여기 한 곳에 둔다. 화면 문구는 labels/ad-storyboard.<lang>.json 에서만 온다.
장면 이미지 프롬프트(영문)는 외부 이미지 툴에 붙여 넣는 원문이라 언어와 무관하게 영어로 조립한다.
원본 · 광고 콘티 에이전트 프롬프트 (문장은 그대로 옮겼다).
"""

# 영상 길이(초)
DURATIONS = (30, 60, 90, 120, 180)
# 스토리 유형 4 · 키 (화면 이름은 라벨 story.<키>)
STORY_TYPES = ("impactOnecut", "problemSolution", "beforeAfter", "productInfo")
# 시나리오 프롬프트의 스토리 유형 안내 키 (scenario 프롬프트 · 화면 키와 다르다)
STORY_GUIDE_KEY = {"impactOnecut": "impactOnecut", "problemSolution": "empathy-story",
                   "beforeAfter": "before-after", "productInfo": "spec-focus / productInfo"}
STRATEGY_CANDIDATES = 3     # 전략 후보 · 사용자가 하나 고른다
SCENARIO_CANDIDATES = 2     # 시나리오 후보 · 사용자가 하나 고른다
TITLE_MAX = 10              # 시나리오 제목 · 공백 포함
CAPTION_MAX = 20            # 장면 자막 · 공백 포함
VG_KEYS = ("situation", "character", "setting", "palette", "lighting", "style")
SCENE_KEYS = ("shot", "description", "caption", "voiceover", "composition", "lighting", "props")


# 컷 수 · 길이별 기본값 · 2~20 · 사용자가 고른다
SCENE_DEFAULTS = {30: 6, 60: 8, 90: 8, 120: 10, 180: 12}
SCENE_MIN, SCENE_MAX = 2, 20
DEFAULT_DURATION = 60   # 기본 길이 (1분)


def scene_count(duration, cuts=None):
    """컷 수 · 사용자가 고른 값 · 없으면 길이별 기본값."""
    return cuts if isinstance(cuts, int) else SCENE_DEFAULTS.get(duration, 8)


def scene_times(duration, n):
    """장면마다 [시작, 끝] 초 · 마지막 장면은 길이에 맞춘다."""
    step = duration / n
    return [(int(i * step), duration if i == n - 1 else int((i + 1) * step)) for i in range(n)]


def roles(n):
    """장면 역할 · 첫 장면 Hook · 마지막 CTA · 사이 Body 1 … (storyboard 규칙 · 코드가 붙인다)."""
    return ["Hook" if i == 0 else "CTA" if i == n - 1 else f"Body {i}" for i in range(n)]


def text_len(s):
    return len(str(s or ""))


# ───────────── 장면 이미지 프롬프트 (scene_image_generation · 4:3) ─────────────

STYLE_BASE_PHOTOREAL = ("photorealistic advertising still photograph, professional commercial photography, "
                        "high detail, sharp focus")
VISUAL_STYLE_REALSHOT = ("cinematic live-action photography, real people and products, natural lighting, "
                         "photorealistic, 4K quality")
COUNTRY = {"kr": "South Korea", "jp": "Japan", "us": "the United States"}
PERSON_LINE = "Any person shown is fictional and resembles no real individual."


def country_clause(gl):
    name = COUNTRY.get(gl)
    if not name:
        return ""
    return (f"localized casting for the {name} market — the people must authentically represent the local audience of "
            f"{name} (appropriate ethnicity, styling, wardrobe and grooming), reflecting the visual aesthetics and beauty "
            f"standards preferred in {name}'s advertising")


def guide_clauses(vg):
    """visualGuide → 영문 절 (style 은 style_guide 로 따로)."""
    parts = []
    if vg.get("situation"):
        parts.append(f"overarching situation across the whole video — {vg['situation']}")
    if vg.get("character"):
        parts.append(f"consistent cast across all frames (one person or a group/crowd as described) — {vg['character']}")
    if vg.get("setting"):
        parts.append(f"consistent setting — {vg['setting']}")
    if vg.get("palette"):
        parts.append(f"color palette: {vg['palette']}")
    if vg.get("lighting"):
        parts.append(f"lighting: {vg['lighting']}")
    return ". ".join(parts)


# scene_image_generation 본문 (US · 변수 자리만 format) · 원문을 바꾸지 않는다
SCENE_TEMPLATE = (
    "{style_guide}. Aim for award-winning advertising caliber — a striking, memorable, cinematic frame that makes the "
    "viewer forget it is an ad, not a plain product shot.\n\n"
    "A cinematic advertising film still / storyboard frame — an in-world dramatic moment, not a flat graphic poster; "
    "heightened, exaggerated cinematography for impact.\n\n"
    "Shot framing: {shot_guide}, clearly distinct from a repeated generic medium shot — size, angle and composition "
    "dictated by what THIS scene must say.\n\n"
    "This frame is driven equally by the scene action and the implied spoken line: depict the SITUATION behind the line "
    "(not the act of speaking) so the story reads at a glance. Scene action — {scene_description}. {voiceover_context}\n\n"
    "Staging may vary boldly: a product-only hero shot, a graphic / motion shot dramatizing the product's effect, a "
    "character + product + graphics + scenery blend, or an exaggerated / surreal advertising metaphor for the benefit "
    "(swooning at a scent, a crowd applauding as the space becomes a stage, flying like a hero, lifting a trophy, walking "
    "on clouds, eyes flying wide). Include supporting characters, background extras or a crowd when useful; range freely "
    "from extreme long shot to hyper close-up; do not always center one lone protagonist.\n\n"
    "IF the scene action carries a metaphor or transformation (e.g. the space turning into a concert hall or stage, "
    "soaring into the sky), realize it BOLDLY and front-and-center — let the metaphor drive and dominate the frame so it "
    "reads at a single glance; render the surreal elements prominently, never timid or subtle, and never fall back to "
    "only the plain literal setting.\n\n"
    "The only product that may appear is {product_name}. If a product is shown it must be exactly this product, "
    "rendered accurately and recognizably; never invent or substitute an unrelated or generic device (e.g. do not show a "
    "smartwatch, phone or random gadget if that is not the product).\n\n"
    "Live-action photorealism is the base, and stylized graphic effects may be used both to express the scene's "
    "message/benefit AND to shape its staging, atmosphere and mood. Range freely from powerful (motion-graphics, "
    "speed/energy lines, light bursts, particles, bold VFX) to emotional/atmospheric (soft bokeh, warm haze, light leaks, "
    "gentle glows, soft focus, film grain). But every effect must FIT this specific scene — coherent with what is "
    "happening, its tone and mood, and enhancing it. Do NOT drop in incongruous or random motifs that clash with the "
    "scene (e.g. a floating cloud in a calm living-room shot). Match intensity to mood — bold for high-energy beats, "
    "subtle for quiet ones; and if no effect suits the scene, a clean realistic shot is perfectly fine.\n\n"
    "On-screen text matched to the beat: for a hook, punchline or CTA use large bold KEY TEXT dynamically integrated "
    "into the scene (composited with depth, lighting and motion); for a quiet or emotional beat use a small restrained "
    "subtitle, or none — never a flat label pasted on top. Keep any text within safe margins, never cropped.\n\n"
    "{audience_clause}\n\n{country_mood}\n\n{guide_block}\n\n"
    "4:3 aspect ratio. Single frame, no comic panels, no multiple frames, no border boxes, no speech bubbles."
)


# ───────────── 참고 이미지 3장 (scene_image_generator · key_visual · character_sheet · background_plate) ─────────────
# 장면 이미지를 만들기 전에 만든다 · 캐릭터 시트는 장면 이미지마다 인물 참고로 첨부한다.
# 문장은 인라인 빌더 그대로 · 스토리보드에는 메인 카피가 없어 키비주얼 헤드라인은 넣지 않는다.

GUIDE_KINDS = ("key_visual", "character_sheet", "background_plate")
GUIDE_FILE = {"key_visual": "kv", "character_sheet": "cs", "background_plate": "bg"}   # generated_<key>_<이것>.png
AMBITION = ("aim for award-winning advertising caliber — confident art direction, decisive "
            "composition, the kind of frame that wins agency portfolios")
PRODUCT_ACCURACY = ("the product must remain accurate to its real appearance — packaging, label, "
                    "color and proportions consistent with the actual product, never invented")
NO_TEXT_RULE = ("absolutely no text, no letters, no words, no captions, no labels, no watermarks, "
                "no typography of any kind anywhere in the image")
CHARACTER_REF_INSTRUCTION = ("Use the attached reference image as the character reference: keep the "
                             "same person — identical face, hairstyle, body type and outfit — but "
                             "place them in this new scene.")


def _join(*parts):
    return ". ".join(p for p in parts if p)


def key_visual_prompt(product_name, product_brand, product_marketing, segment_name, vg, gl):
    vg = vg or {}
    return _join(
        STYLE_BASE_PHOTOREAL, AMBITION,
        (f"CAMPAIGN KEY VISUAL — the single hero image that represents the ENTIRE "
         f"{product_name} advertising campaign, designed to work as a poster / cover / "
         "thumbnail across media. Iconic and instantly memorable, bold commercial art "
         "direction, the product is the unmistakable hero of the frame with a strong "
         "focal point, polished premium finish, with clean negative space for branding"),
        f"brand: {product_brand}" if product_brand else "",
        f"core selling message to embody visually: {product_marketing}" if product_marketing else "",
        f"campaign concept and mood: {vg['situation']}" if vg.get("situation") else "",
        f"speaks to the target audience: {segment_name}" if segment_name else "",
        PRODUCT_ACCURACY, guide_clauses(vg), country_clause(gl),
        "4:3 aspect ratio, single frame", NO_TEXT_RULE,
    )


def character_sheet_prompt(vg, gl):
    vg = vg or {}
    return _join(
        STYLE_BASE_PHOTOREAL,
        ("character reference sheet — the SAME single person shown in three angles "
         "within one image (front view, three-quarter view, side profile), neutral "
         "seamless studio background, identical appearance and outfit in every angle, "
         "full body, plain reference for storyboard consistency"),
        vg.get("character") or "", country_clause(gl),
        "4:3 aspect ratio, single frame", NO_TEXT_RULE,
    )


def background_plate_prompt(product_name, vg):
    vg = vg or {}
    return _join(
        STYLE_BASE_PHOTOREAL,
        (f"detailed empty location establishing shot for {product_name} advertisement, "
         "environment only, absolutely no people in frame"),
        vg.get("setting") or "",
        f"lighting: {vg['lighting']}" if vg.get("lighting") else "",
        f"color palette: {vg['palette']}" if vg.get("palette") else "",
        "4:3 aspect ratio, single frame", NO_TEXT_RULE,
    )
