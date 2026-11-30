#!/usr/bin/env python3
"""render_report.py · data.json(세그먼트 · 사이즈, 코드) + banner.json(전략 · 방향 · 카피 · 설계, LLM) → 검토 → 배너 프롬프트 빌더 (HTML 한 장).

  python3 render_report.py --data data.json --banner banner.json --out ad-banner.html [--product product.json] [--lang kr]

페이지 · 방향 탭 3 · 비율 버튼(고른 사이즈) · 시안 미리보기(배치 가이드 / 제품 사진) · 문구 편집 · 이미지 설계 ·
영문 프롬프트 · 네거티브 · 생성 전후 체크.
영문 프롬프트 1~7칸과 네거티브는 여기서 조립한다. 8칸(글자)은 페이지에서 문구를 고칠 때마다 JS 가 다시 조립하므로
틀(ba_common.ITEMS · HINTS)만 넘긴다. 미리보기 배치는 방향마다 정한 글자 자리(layout.preset)를 따른다.
HTML/CSS 를 손으로 고치지 않는다.

검토 (하나라도 걸리면 exit 3 · 렌더하지 않는다 · 걸린 칸만 고쳐 다시 돌린다)
  · 방향 3개 · 추천 메인 1개 · 방향마다 유형 1 · 톤 1 · 메인 ≤20 · 서브 ≤30 · CTA ≤10 · 주석(선택) ≤30 (공백 포함)
  · 비주얼 포인트 3 · 설계 5칸(text · en) · 사람이 나오면 model(text · en) · 디자인 가이드 색 background · text · button (hex)

exit · 0 성공 / 1 입력 오류 / 3 검토 실패
"""
import argparse
import base64
import html
import io
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from inline_styles import inline_styles  # noqa: E402
from style_order import SKILL_STYLES  # noqa: E402
import ba_common as B  # noqa: E402
import seg_common as C  # noqa: E402

PKG = HERE.parent
TEMPLATE = PKG / "templates" / "ad-banner.html"
HTML_LANG = {"kr": "ko", "jp": "ja", "us": "en"}
FONT_LINK = {
    "kr": '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700;900&display=swap">',
    "jp": '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;500;700;900&display=swap">',
    "us": '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans:wght@400;500;700;900&display=swap">',
}
REPORT_LANGS = ("kr", "jp", "us")
KEYS = "ABC"   # 처음 세 방향 · 더 만든 방향은 banner.json 의 key (예: D · A2)
EXTRA_KEY = re.compile(r"^[A-Z][0-9]?$")
MIME = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp", "gif": "image/gif"}

LB = {}


def L(key, **kw):
    s = LB.get(key, key)
    for k, v in kw.items():
        s = s.replace("{" + k + "}", str(v))
    return s


# ───────────── 검토 ─────────────

def _sent(x):
    """프롬프트 칸 한 문장 · 끝 문장부호가 없으면 마침표를 붙인다 (칸끼리 이어 붙일 때 문장이 섞이지 않게)."""
    t = _txt(x)
    return t + "." if t and t[-1] not in ".!?;:" else t


def _txt(x):
    return str(x or "").strip()


def review(D, BN, sel):
    errs = []
    if not sel:
        return ["data.json · 세그먼트를 고르지 않았다 · ba_build.py select 를 먼저 돌린다"]
    for f in ("insight", "need", "message", "product_desc", "product_look"):
        if not _txt(BN.get(f)):
            errs.append(f"banner.json · {f} 가 비었다")
    ap = BN.get("appeals") or []
    if not (1 <= len(ap) <= 3) or not all(_txt(x) for x in ap):
        errs.append("banner.json · appeals 는 비지 않은 1~3개 (우선순위 순)")
    for x in ap:
        if B.text_len(_txt(x)) > B.APPEAL_MAX:
            errs.append(f"banner.json · appeals · {B.text_len(_txt(x))}/{B.APPEAL_MAX} · {_txt(x)} · '사실 · 이점' 짧게 (예: 플립 스트로 · 한 손으로 바로)")
    des = BN.get("design") or {}
    roles = {}
    for c in des.get("colors") or []:
        if not B.HEX.match(_txt(c.get("hex"))):
            errs.append(f"design.colors · hex 형식이 아니다 {c.get('hex')!r} (예: #C7DADA)")
        if not _txt(c.get("name")):
            errs.append("design.colors · name 이 비었다")
        roles.setdefault(_txt(c.get("role")), c)
    for r in B.COLOR_ROLES:
        if r not in roles:
            errs.append(f"design.colors · role '{r}' 색이 없다 (text · button 필수)")
    if not (des.get("donts") or []):
        errs.append("design.donts · 금지 표현이 비었다")

    dirs = BN.get("directions") or []
    groups = sel.get("groups") or []   # 공용 seg_build.py split 이 기록한 인텐트 그룹 (keywords[].g)
    base_dirs = [d for d in dirs if not _txt(d.get("key"))]
    n_tab = len(groups) or 1   # 탭 = 인텐트 그룹 · 사용자가 고른 그룹만 탭이 된다 (한 라운드에 하나 · 고른 카피 1개로 시작)
    if len(ap) != n_tab:
        errs.append(f"appeals · 인텐트 그룹 수만큼 {n_tab}개 · 그룹 순서대로 (지금 {len(ap)}개)")
    keys = dir_keys(dirs)
    for i, (k, d) in enumerate(zip(keys, dirs)):
        if _txt(d.get("key")) and (not EXTRA_KEY.match(k) or k in keys[:i]):
            errs.append(f"directions[{i}] · 더 만든 방향은 겹치지 않는 key 가 필요 (예: A2 · B2 · 지금 {k!r})")
        rs = d.get("ratios") or list(B.DEFAULT_RATIOS)
        for r, v in (d.get("images") or {}).items():   # 생성 이미지 (선택) · 비율 → 작업 폴더의 파일 3장 (프롬프트 1 · 2 · 3 순서)
            if r not in rs:
                errs.append(f"방향 {k} · images 의 비율 {r!r} 가 ratios {rs} 에 없다")
                continue
            fs = image_files(v)
            if not 1 <= len(fs) <= B.N_IMAGES:
                errs.append(f"방향 {k} · images[{r!r}] 는 파일 {B.N_IMAGES}개 목록 (프롬프트 1 · 2 · 3 순서 · 못 만든 장은 null)")
            for f in fs:
                fp = Path(D.get("_dir") or ".") / _txt(f)
                if f is not None and (not fp.is_file() or fp.suffix[1:].lower() not in MIME):
                    errs.append(f"방향 {k} · images[{r!r}] 파일이 없거나 이미지가 아니다 ({f})")
        bad = [r for r in d.get("ratios") or [] if r not in B.RATIOS]
        if bad or ("ratios" in d and not d.get("ratios")):
            errs.append(f"방향 {k} · ratios 는 {' · '.join(B.RATIOS)} 중 1개 이상 (지금 {d.get('ratios')!r} · 없으면 1:1)")
    for i, d in enumerate(dirs):
        tag = f"방향 {keys[i]}"
        a = d.get("appeal")
        if not (isinstance(a, int) and 1 <= a <= len(ap)):
            errs.append(f"{tag} · appeal 은 appeals 의 번호 (1~{len(ap)} · 지금 {a!r})")
        ev = d.get("evidence") or {}
        for k in ("segment", "fact"):
            if not _txt(ev.get(k)):
                errs.append(f"{tag} · evidence.{k} 가 비었다 (세그먼트 · 제품 사실 근거는 필수)")
        for k in ("concept", "title", "why", "type_why"):
            if not _txt(d.get(k)):
                errs.append(f"{tag} · {k} 가 비었다")
        e = C.check_point(d.get("point"))   # 핵심 소구점 · 공용 규칙 (segment.md 핵심 소구점)
        if e:
            errs.append(f"{tag} · {e}")
        if d.get("copy_type") not in B.COPY_TYPES:
            errs.append(f"{tag} · copy_type 은 {' · '.join(B.COPY_TYPES)} 중 하나 (지금 {d.get('copy_type')!r})")
        if d.get("tone") not in B.TONES:
            errs.append(f"{tag} · tone 은 {' · '.join(B.TONES)} 중 하나 (지금 {d.get('tone')!r})")
        cp = d.get("copy") or {}
        for k, lim in B.LIMIT.items():
            t = _txt(cp.get(k))
            if not t:
                errs.append(f"{tag} · copy.{k} 가 비었다")
            elif B.text_len(t) > lim:
                errs.append(f"{tag} · copy.{k} · {B.text_len(t)}/{lim} · {t}")
        if _txt(cp.get("main")) and C.norm_kw(cp.get("main")) == C.norm_kw(cp.get("sub")):
            errs.append(f"{tag} · 서브 카피가 메인 카피와 같다")
        vp = d.get("visual_points") or []
        if len(vp) != 3 or not all(_txt(x) for x in vp):
            errs.append(f"{tag} · visual_points 는 비지 않은 3문장")
        stl = d.get("strategy") or []   # 배너 전략 4줄 (유형 선택 · 감정/니즈 · 소구점 · 비주얼 방향) · 카피 · 비주얼 포인트보다 먼저
        if len(stl) != 4 or not all(_txt(x) for x in stl):
            errs.append(f"{tag} · strategy 는 비지 않은 4줄 (카피 유형 선택 · 핵심 감정/니즈 · 핵심 소구점 · 비주얼 방향)")
        if d.get("product_mode") not in B.PRODUCT_MODES:
            errs.append(f"{tag} · product_mode 는 {' · '.join(B.PRODUCT_MODES)} 중 하나 (지금 {d.get('product_mode')!r})")
        lay = d.get("layout") or {}
        if lay.get("preset") not in B.LAYOUT_PRESETS:
            errs.append(f"{tag} · layout.preset 은 {' · '.join(B.LAYOUT_PRESETS)} 중 하나 (지금 {lay.get('preset')!r})")
    # 처음 세 방향은 소구가 달라야 한다 · 확인된 소구가 3개 미만이면 같은 소구를 다시 써도 된다 (그때도 아래 구성은 달라야 한다)
    base = [d.get("appeal") for d in base_dirs]
    if len(set(base)) < len(base):
        errs.append(f"탭(key 없는 첫 시안) · 같은 인텐트 그룹에 둘 {base} · 탭 하나에 첫 시안 하나 (같은 그룹의 다음 시안은 key A2 처럼)")
    made = {d.get("appeal") for d in dirs}
    if made - set(base):
        errs.append(f"directions · key 가 있는 시안의 탭에 첫 시안(key 없음)이 없다 · {sorted(made - set(base), key=str)}")
    # 시안끼리 장면이 같으면 안 된다 · 비주얼 포인트 2번(구체 장면)으로 본다 (Diversity · 나머지는 LLM 판단)
    for a in range(len(dirs)):
        for b in range(a + 1, len(dirs)):
            x, y = dirs[a], dirs[b]
            vx, vy = x.get("visual_points") or [], y.get("visual_points") or []
            if len(vx) > 1 and len(vy) > 1 and C.norm_kw(vx[1]) == C.norm_kw(vy[1]):
                errs.append(f"방향 {keys[a]} · {keys[b]} · 장면(visual_points 2번)이 같다")
    for x in BN.get("facts") or []:
        if x.get("status") not in ("pass", "check") or not _txt(x.get("claim")):
            errs.append(f"facts · claim 과 status(pass · check) 필요 · {x!r}")
    return errs


def dir_keys(dirs):
    """시안 이름 · 탭의 첫 시안(key 없음)은 인텐트 그룹 번호대로 A · B · C (그룹을 고른 순서와 무관) · 다음 시안은 key (A2 …)."""
    out = []
    for d in dirs:
        k = _txt(d.get("key"))
        if not k:
            a = d.get("appeal")
            k = KEYS[a - 1] if isinstance(a, int) and 1 <= a <= len(KEYS) else f"?{a}"
        out.append(k)
    return out


def dir_sizes(d):
    """이 버전의 사이즈 · banner.json directions[].ratios (없으면 1:1)."""
    return B.sizes_for(d.get("ratios") or list(B.DEFAULT_RATIOS))


def appeal_text(BN, d):
    ap = BN.get("appeals") or []
    a = d.get("appeal")
    return _txt(ap[a - 1]) if isinstance(a, int) and 1 <= a <= len(ap) else ""


# ───────────── 프롬프트 (앞부분 · 글자 머리 · 꼬리) ─────────────

def colors(BN):
    out = {}
    for c in (BN.get("design") or {}).get("colors") or []:
        out.setdefault(_txt(c.get("role")), _txt(c.get("hex")).upper())
    out.setdefault("sub", out.get("text", "#222222"))
    return out


def has_image(D):
    return bool(D["product"].get("image_data") or D["product"].get("image") or D.get("_img"))


def visual_part(D, BN, d, z, design=None, img=0):
    """프롬프트 앞부분 (제품 · 레퍼런스 · 비주얼 포인트 · 배치) · 문구와 무관한 부분."""
    gl = D["meta"]["gl"]
    lang = B.RENDER_LANG[gl][0]
    has_img = has_image(D)
    kind = B.KIND[z["kind"]]
    preset = B.effective_preset(d["layout"]["preset"], z["kind"])
    parts = [f"A finished {lang} {z['use']}, aspect ratio {z['ratio']} ({z['w']}×{z['h']}), "
             "designed like a premium brand campaign: one clear focal point, a strong visual hierarchy, nothing cluttered."]
    # 제품 · 참조 이미지는 역할을 번호로 지정한다 (Gemini · GPT 이미지 공식 가이드) · 제품 사진이 늘 Image 1
    pd = _txt(BN["product_desc"])
    if has_img and d["product_mode"] == "photo":
        parts.append("Image 1 (attached) is the product. Use it exactly as it is — keep its shape, colors, logo, "
                     f"label and every printed detail unchanged. {pd}")
    elif has_img:
        parts.append("Image 1 (attached) is the product. Render it inside the scene with exactly the same shape, colors, "
                     f"logo, label and printed details — do not redesign or simplify the label. {pd}")
    else:
        parts.append(pd)
    # 레퍼런스 스타일 (있을 때만)
    if _txt(BN.get("reference_style")):
        who = "The other attached images are" if has_img else "The attached images are"
        parts.append(f"{who} style references only — follow their composition, colour and light, not their products, "
                     "people or text. Blend them equally with the visual details below: " + _txt(BN["reference_style"]))
    # 비주얼 포인트 (semantic_relationships · #1 이 가장 중요) + 사람이 나올 때의 안전 한 줄
    vp = [_txt(x) for x in d.get("visual_points") or [] if _txt(x)]
    if vp:
        parts.append("Visual details in priority order — #1 is the most important and must be the most visually prominent: "
                     + " ".join(f"#{i + 1} {_sent(x)}" for i, x in enumerate(vp))
                     + " Connect the copy's message to a tactile or emotional cue in the scene")
    parts.append(B.SHOTS[img] + " " + B.SHOT_NOTE)   # 해석 폭 (보수 · 균형 · 창의) · 장면은 같다
    parts.append(B.PERSON_LINE)
    # 배치 · 비율
    where = ("Place each text at the position given below, over calm, low-detail parts of the same scene"
             if design else f"Place the text block in {B.ZONE[preset]}, over a calm, low-detail part of the same scene")
    parts.append(f"One continuous picture — do not split the frame into a photo half and a separate text panel. "
                 f"{where} (a soft local gradient "
                 f"only if needed for contrast); the main visual fills the rest of the frame. "
                 f"Keep ALL text at least {kind['safe']}% inside every edge. {kind['ui']}".strip())
    return " ".join(_sent(p) for p in parts if _txt(p))


def text_head(D, BN, d, z, design=None):
    """글자 · 문구 앞부분 · RULE 1 · 1b (문구 그대로 · 다른 글자 금지 · 크기 위계) · 색 · 서체는 모델에 맡긴다."""
    lang, script = B.RENDER_LANG[D["meta"]["gl"]][:2]
    if design:   # 2 · 3장째 · RULE 1b (자리 · 크기 · 강조를 항목마다)
        return (f"All text in the image is {lang} ({script}), in a clean, highly legible sans-serif, "
                "with strong contrast against what is behind it. Render exactly these words, character by character — do not add, "
                "translate or change any text. Follow a clear visual hierarchy: position each text at its stated location, scale it "
                "to its stated size and apply its emphasis: ")
    preset = B.effective_preset(d["layout"]["preset"], z["kind"])
    return (f"All text in the image is {lang} ({script}), {B.ALIGN[preset]}, in a clean, highly legible sans-serif, "
            "with strong contrast against what is behind it. Render exactly these words, character by character — do not add, "
            "translate or change any text. Follow this size hierarchy, top to bottom: ")


def _lines(s):
    return [x.strip() for x in str(s or "").split("\n") if x.strip()]


def prompts(D, BN, d, z):
    """이미지 3장 프롬프트 (영문 · 붙여 넣는 원문) · 1장째 = 시안의 글자 자리 · 2 · 3장째 = 글자 디자인 목록.
    페이지 · 엑셀 · 이미지 만들기가 모두 이 문자열을 그대로 쓴다 (--prompts 로 출력)."""
    cp = d["copy"]
    sub, hl, cta = _txt(cp.get("sub")), _lines(cp.get("main")), _txt(cp.get("cta"))
    out = []
    designs = [None] + B.designs_for(B.effective_preset(d["layout"]["preset"], z["kind"]))
    for img, design in enumerate(designs):
        T = B.ITEMS_DESIGN if design else B.ITEMS
        tl = (design or {}).get("textLayout") or {}
        items = []

        def add(key, role, **o):
            o["n"] = len(items) + 1
            if design:
                o.update(pos=tl[role]["position"], emph=tl[role]["emphasis"], size=tl[role]["size"])
            items.append(T[key].format(**o))
        if sub:
            add("sub", "sub", t=sub, hint=B.sub_hint(sub, z["kind"]))
        if len(hl) == 1:
            add("main", "main", t=hl[0], hint=B.size_hint(hl[0], z["kind"]))
        elif hl:
            add("main_lines", "main", k=len(hl), t=" / ".join(f'"{x}"' for x in hl), hint=B.size_hint("".join(hl), z["kind"]))
        if cta:
            add("cta", "cta", t=cta)
        out.append(visual_part(D, BN, d, z, design, img) + " " + text_head(D, BN, d, z, design) + "; ".join(items) + ". " + text_tail(D))
    return out


def text_tail(D):
    return ("Leave a small empty space at the top left for the brand logo, added later. "
            "Text must never be clipped at any edge: if a line would overflow, first wrap it to the next line, then reduce "
            "the font size until it fits — clipping a single character is a failure. "
            "No other text, in any language, anywhere in the image — no signs, labels or decorative letters.")


def image_uri(D, data_path, product_path):
    """제품 사진 → data URI (페이지 한 장으로 보이게). product.json 의 image_file → 같은 폴더 product_image.* 순."""
    if D["product"].get("image_data"):
        return D["product"]["image_data"]
    folder = Path(data_path).parent
    names = []
    pp = Path(product_path) if product_path else folder / "product.json"
    if pp.is_file():
        try:
            f = _txt(json.loads(pp.read_text(encoding="utf-8")).get("image_file"))
            if f:
                names.append(pp.parent / f)
        except ValueError:
            pass
    names += sorted(folder.glob("product_image.*"))
    for f in names:
        mime = MIME.get(f.suffix[1:].lower())
        if f.is_file() and mime:
            return f"data:{mime};base64,{base64.b64encode(f.read_bytes()).decode()}"
    return ""


GEN_MAX, GEN_Q = 800, 80   # 페이지에 넣는 생성 이미지 사본 · 긴 변 800px · JPEG 80 (원본은 작업 폴더에 그대로)
GEN_RAW = []   # 줄이지 못하고 원본을 넣은 파일 (Pillow 가 없을 때) · 렌더가 끝에 알린다


def small_image(fp):
    """생성 이미지 → 페이지용 data URI · Pillow 가 있으면 줄인 JPEG 사본 · 없으면 원본 그대로 (GEN_RAW 에 적는다)."""
    try:
        from PIL import Image   # 선택 · 설치하지 않는다 · 있으면 쓴다 (이미지를 만드는 환경에는 보통 있다)
        im = Image.open(fp).convert("RGB")
        im.thumbnail((GEN_MAX, GEN_MAX))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=GEN_Q, optimize=True)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:  # noqa: BLE001 · Pillow 없음 · 열 수 없는 이미지 → 원본
        GEN_RAW.append(fp.name)
        return f"data:{MIME[fp.suffix[1:].lower()]};base64,{base64.b64encode(fp.read_bytes()).decode()}"


def image_files(v):
    """images 의 값 · 3장 목록 (예전 한 장 문자열도 받는다 · 1장째로)."""
    return [v] if isinstance(v, str) else list(v or [])


def gen_images(D, d):
    """생성 이미지 (선택) · 이 버전의 {사이즈 키: [data URI | None] × 3} · ⑤ 에서 만들었을 때만 · 페이지에는 줄인 사본."""
    out = {}
    for r, v in (d.get("images") or {}).items():
        if r not in B.RATIOS:
            continue
        got = []
        for f in image_files(v)[:B.N_IMAGES]:
            fp = Path(D.get("_dir") or ".") / _txt(f)
            got.append(small_image(fp) if _txt(f) and fp.is_file() and fp.suffix[1:].lower() in MIME else None)
        if any(got):
            out[B.RATIOS[r][0]] = got
    return out


def seg_dirs(D, BN, sel):
    """한 세그먼트의 시안 목록 (페이지 데이터) · 키는 세그먼트 번호를 붙여 페이지 안에서 겹치지 않게 (4-A · 4-A2)."""
    sid = sel["id"]
    dirs = []
    keys_all = [f"{sid}-{k}" for k in dir_keys(BN["directions"])]
    base_of = {}   # 소구 번호 → 그 소구의 탭(기본 방향) 키 (A2 처럼 더 만든 버전이 들어갈 탭)
    for k, d in zip(keys_all, BN["directions"]):
        if not _txt(d.get("key")):
            base_of.setdefault(d.get("appeal"), k)
    groups = sel.get("groups") or []
    base_sel = sel if _txt(sel.get("short")) else dict(sel, short=_txt(BN.get("short")))   # 예전 data.json 은 banner.json 의 short

    def gid_of(d):   # 이 시안 탭의 인텐트 그룹 (나뉘지 않았으면 None · 세그먼트 전체)
        a = d.get("appeal")
        return groups[a - 1]["gid"] if groups and isinstance(a, int) and 1 <= a <= len(groups) else None

    def gname(d):   # 인텐트 그룹 이름 · 공용 group_name (세그먼트 short · 나뉘면 묶음 이름만)
        a = d.get("appeal")
        g = groups[a - 1] if groups and isinstance(a, int) and 1 <= a <= len(groups) else None
        return C.group_name(base_sel, g["gid"] if g else None), (_txt(g.get("desc")) if g else "") or _txt(sel.get("description"))
    for k, d in sorted(zip(keys_all, BN["directions"]), key=lambda x: (x[1].get("appeal") or 0, x[0])):   # 탭 순서 = 그룹 순서
        cp = d["copy"]
        dirs.append({
            "k": k, "sid": sid, "title": _txt(d["title"]), "gname": gname(d)[0], "feat": gname(d)[1], "type": d.get("copy_type"), "tone": d.get("tone"), "base": base_of.get(d.get("appeal"), "") if _txt(d.get("key")) and base_of.get(d.get("appeal")) != k else "", "main": d.get("main") is True, "appeal": appeal_text(BN, d),
            "ev": {"fact": _txt((d.get("evidence") or {}).get("fact")),
                   # 표 · 이 탭 인텐트 그룹의 키워드 전체 (검색광고와 같은 기준 · 시안은 그룹에 맞춰 짰다)
                   "kw": sorted([[r["k"], r["vol"], "".join(c for c in "inct" if (r.get("intent") or {}).get(c)),
                                  r.get("cpc"), r.get("comp"), r.get("chg3"), r.get("m12") or []]
                                 for r in C.group_keywords(sel, gid_of(d))], key=lambda x: (-x[1], x[0]))},
            "gen": d["product_mode"] != "photo",
            "why": _txt(d.get("why")), "point": _txt(d.get("point")),
            "copy": {"sub": _txt(cp.get("sub")), "head": _txt(cp.get("main")),
                     "cta": _txt(cp.get("cta"))},
            "vp": [_txt(x) for x in d.get("visual_points") or []],
            "z": {z["key"]: {"preset": B.effective_preset(d["layout"]["preset"], z["kind"]),
                             "ps": prompts(D, BN, d, z)} for z in dir_sizes(d)},
            "zs": [z["key"] for z in dir_sizes(d)],
            "gimg": gen_images(D, d),
        })
    return dirs


def page_data(D, pairs, lang, img):
    """pairs = [(세그먼트, banner.json)] · 고른 순서 · 한 페이지에 세그먼트 드롭다운으로."""
    BN = pairs[-1][1]
    col = colors(BN)
    sizes, seen = [], set()
    for z in [z for _, bn in pairs for d in bn["directions"] for z in dir_sizes(d)]:   # 페이지가 아는 사이즈 = 모든 시안 비율의 합집합
        if z["key"] in seen:
            continue
        seen.add(z["key"])
        k = B.KIND[z["kind"]]
        ui = (0.14, 0.35) if z["kind"] == "story" else (0, 0)
        sizes.append({"key": z["key"], "r": z["ratio"], "px": z["key"].replace("x", "×"), "w": z["w"], "h": z["h"],
                      "kind": z["kind"], "safe": k["safe"], "narrow": k["tall"], "ui": ui})
    dirs = [x for sel, bn in pairs for x in seg_dirs(D, bn, sel)]
    segs = [{"sid": sel["id"], "name": sel["name"], "n": len(sel.get("keywords") or []), "vol": sel.get("volume", 0)} for sel, _ in pairs]
    return {
        "lang": lang, "product": _txt(D["product"].get("name")), "brand": _txt(D["product"].get("brand")), "segs": segs, "cur": pairs[-1][0]["id"],
        "img": img,
        "colors": {"bg": col.get("background", "#F2F2F2"), "text": col.get("text", "#222222"),
                   "sub": col.get("sub", col.get("text", "#222222")), "button": col.get("button", "#222222"),
                   "buttonText": col.get("button_text", "#FFFFFF")},
        "limit": B.LIMIT,
        "sizes": sizes, "dirs": dirs,
    }


# ───────────── main ─────────────

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", required=True)
    p.add_argument("--banner", required=True, nargs="+",
                   help="세그먼트마다 banner.json (segment 에 세그먼트 번호) · 한 페이지에 드롭다운으로 · 하나면 segment 없어도 된다")  # i18n-ok · CLI 도움말
    p.add_argument("--out", required=True)
    p.add_argument("--product", help="product.json (제품 사진 image_file) · 없으면 data.json 옆에서 찾는다")  # i18n-ok · CLI 도움말
    p.add_argument("--lang", choices=REPORT_LANGS)
    p.add_argument("--prompts", nargs=2, metavar=("KEY", "RATIO"),
                   help="이미지 만들기 · 그 시안(A · A2 …) · 비율의 프롬프트 3개를 출력만 한다 (페이지는 쓰지 않는다)")  # i18n-ok · CLI 도움말
    a = p.parse_args()
    D = json.loads(Path(a.data).read_text(encoding="utf-8"))
    lang = a.lang or D["meta"].get("lang") or "kr"
    LB.update(json.loads((PKG / "labels" / f"ad-banner.{lang}.json").read_text(encoding="utf-8")))

    img = image_uri(D, a.data, a.product)
    D["_img"] = bool(img)
    D["_dir"] = str(Path(a.data).resolve().parent)   # 생성 이미지 파일 위치 (작업 폴더)
    by_id = {s["id"]: s for s in D.get("segments") or []}
    chosen = D.get("selected") or []
    done = set()   # 이미 페이지에 있는 탭 (4-A …) · 그 탭에는 처음 렌더 규칙(고른 카피 1개)을 다시 보지 않는다
    if Path(a.out).exists():
        done = set(re.findall(r'"k":\s*"(\d+-[A-Z])"', Path(a.out).read_text(encoding="utf-8")))
    pairs, errs = [], []
    for f in a.banner:
        BN = json.loads(Path(f).read_text(encoding="utf-8"))
        sid = BN.get("segment")
        if sid is None and len(a.banner) == 1 and chosen:
            sid = chosen[-1]
        tag = Path(f).name
        if sid not in by_id or sid not in chosen:
            errs.append(f"{tag} · segment 는 ba_build.py select 로 고른 세그먼트 번호 {chosen} 중 하나 (지금 {sid!r})")  # i18n-ok · LLM 이 읽는 검토 메시지
            continue
        if any(p[0]["id"] == sid for p in pairs):
            errs.append(f"{tag} · 세그먼트 {sid} 의 banner 파일이 둘이다")  # i18n-ok · LLM 이 읽는 검토 메시지
            continue
        sel = by_id[sid]
        errs += [f"{tag} · {e}" if len(a.banner) > 1 else e for e in review(D, BN, sel)]
        # 새 탭 · 처음 올리는 탭은 사용자가 고른 카피 1개로 시작 · 같은 탭의 다음 시안(A2 …)은 ⑤ 뒤에만
        dirs = BN.get("directions") or []
        keys = dir_keys(dirs)
        for k, d in zip(keys, dirs):
            if _txt(d.get("key")) or f"{sid}-{k}" in done or a.prompts:   # --prompts 는 출력만 (페이지를 쓰지 않는다)
                continue
            got = [kk for kk, dd in zip(keys, dirs) if dd.get("appeal") == d.get("appeal")]
            if got != [k]:
                errs.append(f"{tag} · 새 탭 {k} 는 고른 카피 1개로 시작 · 지금 {got} · 다음 시안은 페이지를 본 뒤 ⑤ 에서")  # i18n-ok · LLM 이 읽는 검토 메시지
        pairs.append((sel, BN))
    pairs.sort(key=lambda p: chosen.index(p[0]["id"]))   # 고른 순서 · 드롭다운 순서
    if a.prompts and not errs:   # 이미지 만들기 · 마지막 세그먼트(지금 만드는 것)의 시안 · 페이지와 같은 문자열
        k, r = a.prompts
        sel, BN = pairs[-1]
        hit = [d for kk, d in zip(dir_keys(BN["directions"]), BN["directions"]) if kk == k]
        z = [z for z in dir_sizes(hit[0]) if z["ratio"] == r] if hit else []
        if not z:
            print(f"❌ 시안 {k} · 비율 {r} 가 없다 · 시안 {dir_keys(BN['directions'])}", file=sys.stderr)  # i18n-ok · LLM 이 읽는 안내
            return 2
        for i, t in enumerate(prompts(D, BN, hit[0], z[0]), 1):
            print(f"=== {i} ===\n{t}\n")
        return 0
    if errs:
        print(f"❌ 검토 실패 {len(errs)}건 · 걸린 칸만 banner.json 에서 고치고 다시 돌리세요 (references/ad-banner.md Step 8)",
              file=sys.stderr)
        for e in errs:
            print("  " + e, file=sys.stderr)
        return 3

    page = page_data(D, pairs, lang, img)
    tpl = TEMPLATE.read_text(encoding="utf-8")
    if tpl.count("/*DATA*/") != 1 or tpl.count("/*LABELS*/") != 1:
        print("❌ 템플릿에 /*DATA*/ · /*LABELS*/ 자리가 없다", file=sys.stderr)
        return 1
    missing = sorted(set(re.findall(r"\{\{L:([\w.]+)\}\}", tpl)) - set(LB))
    if missing:
        print(f"❌ 라벨 없음 · {missing}", file=sys.stderr)
        return 1
    out = re.sub(r"\{\{L:([\w.]+)\}\}", lambda m: html.escape(LB[m.group(1)]), tpl)
    out = (out.replace("{{HTML_LANG}}", HTML_LANG[lang])
              .replace("{{FONT_LINK}}", FONT_LINK[lang])
              .replace("{{INLINED_CSS}}", inline_styles(PKG / "styles", "ad-banner", SKILL_STYLES)))
    data = json.dumps(page, ensure_ascii=False).replace("</", "<\\/")
    lab = json.dumps(LB, ensure_ascii=False).replace("</", "<\\/")
    out = out.replace("/*DATA*/", data).replace("/*LABELS*/", lab)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(out, encoding="utf-8")
    if GEN_RAW:   # LLM 이 사용자에게 한 줄로 알린다 (references/ad-banner.md · Make one image)
        print(f"⚠ 생성 이미지를 줄이지 못해 원본을 넣었다 (Pillow 없음) · {', '.join(GEN_RAW)} · 페이지 {len(out) / 1e6:.1f}MB")  # i18n-ok · LLM 이 읽는 안내
    alld = [d for _, bn in pairs for d in bn["directions"]]
    print(f"✅ {a.out} ({len(out):,} bytes) · 세그먼트 {len(pairs)} · 탭 {sum(1 for d in alld if not _txt(d.get('key')))} · 버전 {len(alld)} · 프롬프트 {sum(len(dir_sizes(d)) for d in alld) * B.N_IMAGES} · 제품 사진 {'있음' if img else '없음'}")
    print("→ 다음 · 페이지를 게시하고 Step 9 요약 → ⑤ 카드 「다음으로 뭘 할까요?」 · 페이지 링크로 턴을 끝내지 않는다")  # i18n-ok · LLM 이 읽는 다음 단계
    return 0


if __name__ == "__main__":
    sys.exit(main())
