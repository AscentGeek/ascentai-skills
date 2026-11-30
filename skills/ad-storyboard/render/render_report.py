#!/usr/bin/env python3
"""render_report.py · data.json(세그먼트, 코드) + storyboard.json(전략 · 시나리오 · 장면, LLM) → 검토 → 광고 스토리보드 페이지 (HTML 한 장).

  python3 render_report.py --data data.json --storyboard storyboard*.json --out ad-storyboard.html [--product product.json] [--lang kr]

페이지 · 타겟 세그먼트 드롭다운 · 인텐트 그룹 탭 · 시나리오 1 · 2 · 전략 · 비주얼 가이드 · 장면 카드(시간 · 역할 · 샷 ·
장면 · 자막 · 내레이션 · 구도 · 조명 · 소품 · 장면 이미지 프롬프트) · 인텐트 그룹 키워드 · 인텐트 그룹 패널 · 엑셀.
장면 이미지 프롬프트(영문 · 4:3)는 여기서 조립한다 (scene_image_generation 틀 · sb_common.SCENE_TEMPLATE).
장면 시간 · 역할(Hook · Body · CTA)도 코드가 붙인다. HTML/CSS 를 손으로 고치지 않는다.

검토 (하나라도 걸리면 exit 3 · 렌더하지 않는다 · 걸린 칸만 고쳐 다시 돌린다)
  · 만든 탭(인텐트 그룹)마다 전략 1 · 새 탭은 시나리오 1개로 시작 (사용자가 고른 것) · 같은 탭의 다음 시나리오는 key A2 …
  · 시나리오 · 제목 ≤10 · 스토리 유형 · 길이 · 장면 수 = 길이로 정한 수 · 비주얼 가이드 6칸 · 장면 7칸 · 자막 ≤20 · 샷이 모두 다름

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
import sb_common as S  # noqa: E402
import seg_common as C  # noqa: E402

PKG = HERE.parent
TEMPLATE = PKG / "templates" / "ad-storyboard.html"
HTML_LANG = {"kr": "ko", "jp": "ja", "us": "en"}
FONT_LINK = {
    "kr": '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700;900&display=swap">',
    "jp": '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;500;700;900&display=swap">',
    "us": '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans:wght@400;500;700;900&display=swap">',
}
REPORT_LANGS = ("kr", "jp", "us")
KEYS = "ABC"   # 탭 = 인텐트 그룹 순서 (그룹 1 = A) · 같은 탭의 다음 시나리오는 storyboard.json 의 key (A2 · A3 …)
EXTRA_KEY = re.compile(r"^[A-Z][0-9]?$")
MIME = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp", "gif": "image/gif"}

LB = {}


def L(key, **kw):
    s = LB.get(key, key)
    for k, v in kw.items():
        s = s.replace("{" + k + "}", str(v))
    return s


def _txt(x):
    return str(x or "").strip()


def scn_keys(scs):
    """시나리오 이름 · 탭의 첫 시나리오(key 없음)는 인텐트 그룹 번호대로 A · B · C (그룹을 고른 순서와 무관) · 다음은 key (A2 …)."""
    out = []
    for d in scs:
        k = _txt(d.get("key"))
        if not k:
            a = d.get("appeal")
            k = KEYS[a - 1] if isinstance(a, int) and 1 <= a <= len(KEYS) else f"?{a}"
        out.append(k)
    return out


def dur_of(SB, d):
    return d.get("duration") or SB.get("duration")


def cuts_of(SB, d):
    return d.get("cuts") or SB.get("cuts")


def story_of(SB, d):
    return d.get("story_type") or SB.get("story_type")


# ───────────── 검토 ─────────────

def review(D, SB, sel):
    errs = []
    if not sel:
        return ["data.json · 세그먼트를 고르지 않았다 · sb_build.py select 를 먼저 돌린다"]
    for f in ("product_desc", "product_look"):
        if not _txt(SB.get(f)):
            errs.append(f"storyboard.json · {f} 가 비었다")
    groups = sel.get("groups") or []
    n_tab = len(groups) or 1
    sts = SB.get("strategies") or []
    scs = SB.get("scenarios") or []
    made = sorted({d.get("appeal") for d in scs if isinstance(d.get("appeal"), int)})   # 만든 탭 · 사용자가 고른 인텐트 그룹만
    keys = scn_keys(scs)
    skeys = scn_keys(sts)   # 전략도 시나리오마다 1개 · 시나리오와 같은 appeal · key
    if sorted(skeys) != sorted(keys) or len(skeys) != len(set(skeys)):
        errs.append(f"strategies · 시나리오마다 고른 전략 1개 · 시나리오와 같은 appeal · key {sorted(keys)} (지금 {skeys})")
    for k, x in zip(skeys, sts):
        for f in ("mission", "insight", "example"):
            if not _txt(x.get(f)):
                errs.append(f"strategies · {k} · {f} 가 비었다")
    base = [d.get("appeal") for d in scs if not _txt(d.get("key"))]
    if sorted(base) != made or len(base) != len(set(base)):
        errs.append(f"scenarios · 만든 탭마다 key 없는 첫 시나리오 1개 (지금 {base}) · 같은 탭의 다음 시나리오는 key A2 처럼")
    for i, (k, d) in enumerate(zip(keys, scs)):
        tag = f"시나리오 {k}"
        if _txt(d.get("key")) and (not EXTRA_KEY.match(k) or k in keys[:i]):
            errs.append(f"scenarios[{i}] · 같은 탭의 다음 시나리오는 겹치지 않는 key (예: A2 · 지금 {k!r})")
        a = d.get("appeal")
        if not (isinstance(a, int) and 1 <= a <= n_tab):
            errs.append(f"{tag} · appeal 은 탭 번호 1~{n_tab} (지금 {a!r})")
        t = _txt(d.get("title"))
        if not t or S.text_len(t) > S.TITLE_MAX:
            errs.append(f"{tag} · title 은 {S.TITLE_MAX}자 이내 (지금 {S.text_len(t)} · {t!r})")
        if story_of(SB, d) not in S.STORY_TYPES:
            errs.append(f"{tag} · story_type 은 {' · '.join(S.STORY_TYPES)} 중 하나 (지금 {story_of(SB, d)!r})")
        du = dur_of(SB, d)
        if du not in S.DURATIONS:
            errs.append(f"{tag} · duration 은 {' · '.join(map(str, S.DURATIONS))} 초 중 하나 (지금 {du!r})")
            continue
        e = C.check_point(d.get("point"))
        if e:
            errs.append(f"{tag} · {e}")
        vg = d.get("visual_guide") or {}
        for k2 in S.VG_KEYS:
            if not _txt(vg.get(k2)):
                errs.append(f"{tag} · visual_guide.{k2} 가 비었다")
        sc = d.get("scenes") or []
        cu = cuts_of(SB, d)
        if cu is not None and not (isinstance(cu, int) and S.SCENE_MIN <= cu <= S.SCENE_MAX):
            errs.append(f"{tag} · cuts 는 {S.SCENE_MIN}~{S.SCENE_MAX} 사이 정수 (지금 {cu!r})")
            continue
        want = S.scene_count(du, cu)
        if len(sc) != want:
            errs.append(f"{tag} · 장면은 컷 수만큼 {want}개 (지금 {len(sc)}개)")
        shots = []
        for j, x in enumerate(sc, 1):
            for k2 in S.SCENE_KEYS:
                if not _txt(x.get(k2)):
                    errs.append(f"{tag} · 장면 {j} · {k2} 가 비었다")
            if S.text_len(_txt(x.get("caption"))) > S.CAPTION_MAX:
                errs.append(f"{tag} · 장면 {j} · caption {S.text_len(_txt(x.get('caption')))}/{S.CAPTION_MAX} · {_txt(x.get('caption'))}")
            shots.append(C.norm_kw(x.get("shot")))
            f = _txt(x.get("image"))
            if f:
                fp = Path(D.get("_dir") or ".") / f
                if not fp.is_file() or fp.suffix[1:].lower() not in MIME:
                    errs.append(f"{tag} · 장면 {j} · image 파일이 없거나 이미지가 아니다 ({f})")
        if len(set(shots)) != len(shots):
            errs.append(f"{tag} · 장면마다 샷(shot)이 달라야 한다 (같은 샷 반복)")
        gi = d.get("guide_images") or {}
        if not isinstance(gi, dict) or set(gi) - set(S.GUIDE_KINDS):
            errs.append(f"{tag} · guide_images 는 {{{', '.join(S.GUIDE_KINDS)}}} 중 파일 이름 (지금 {gi!r})")
            gi = {}
        for kind, f in gi.items():
            fp = Path(D.get("_dir") or ".") / _txt(f)
            if not _txt(f) or not fp.is_file() or fp.suffix[1:].lower() not in MIME:
                errs.append(f"{tag} · guide_images.{kind} · 파일이 없거나 이미지가 아니다 ({f})")
    for a in range(len(scs)):   # 같은 탭의 시나리오끼리 제목 · 첫 장면이 같으면 안 된다
        for b in range(a + 1, len(scs)):
            x, y = scs[a], scs[b]
            if x.get("appeal") != y.get("appeal"):
                continue
            if C.norm_kw(x.get("title")) == C.norm_kw(y.get("title")):
                errs.append(f"시나리오 {keys[a]} · {keys[b]} · 제목이 같다")
            sx, sy = x.get("scenes") or [{}], y.get("scenes") or [{}]
            if C.norm_kw(sx[0].get("description")) == C.norm_kw(sy[0].get("description")):
                errs.append(f"시나리오 {keys[a]} · {keys[b]} · 첫 장면이 같다")
    return errs


# ───────────── 장면 이미지 프롬프트 (scene_image_generation 틀) ─────────────

def has_image(D):
    return bool(D["product"].get("image_data") or D.get("_img"))


def scene_prompt(D, SB, d, x, sel):
    vg = d.get("visual_guide") or {}
    vo = _txt(x.get("voiceover"))
    body = S.SCENE_TEMPLATE.format(
        style_guide=f"{S.STYLE_BASE_PHOTOREAL}; {_txt(vg.get('style')) or S.VISUAL_STYLE_REALSHOT}",
        shot_guide=_txt(x.get("shot")),
        scene_description=_txt(x.get("description")).rstrip("."),
        voiceover_context=(f'implied line shaping the image (context that shapes the image, not necessarily written): "{vo}"'
                           if vo else ""),
        product_name=_txt(D["product"].get("name")),
        audience_clause=f"art-directed to resonate with the audience: {sel['name']}",
        country_mood=S.country_clause(D["meta"]["gl"]),
        guide_block=S.guide_clauses(vg),
    )
    head = ""
    if has_image(D):   # 제품 사진이 있으면 Image 1 로 · 배너와 같은 문장
        head = ("Image 1 (attached) is the product. Render it inside the scene with exactly the same shape, colors, logo, "
                f"label and printed details — do not redesign or simplify the label. {_txt(SB.get('product_desc'))}\n\n")
    out = head + body + "\n\n" + S.PERSON_LINE
    return re.sub(r"\n{3,}", "\n\n", out).strip()


def guide_prompts(D, SB, d, sel):
    """참고 이미지 3장 프롬프트 (키비주얼 · 캐릭터 시트 · 배경) · 키비주얼만 제품 사진 줄."""
    vg, P, gl = d.get("visual_guide") or {}, D["product"], D["meta"]["gl"]
    name = _txt(P.get("name"))
    kv = S.key_visual_prompt(name, _txt(P.get("brand")), _txt(P.get("marketing")), sel["name"], vg, gl)
    if has_image(D):
        kv = ("Image 1 (attached) is the product. Render it with exactly the same shape, colors, logo, label and printed "
              f"details — do not redesign or simplify the label. {_txt(SB.get('product_desc'))}\n\n" + kv)
    return {"key_visual": kv + "\n\n" + S.PERSON_LINE,
            "character_sheet": S.character_sheet_prompt(vg, gl) + "\n\n" + S.PERSON_LINE,
            "background_plate": S.background_plate_prompt(name, vg)}


def ref_line(D):
    """장면 이미지를 이 대화에서 만들 때 · 캐릭터 시트를 인물 참고로 첨부 (제품 사진이 있으면 Image 2)."""
    if has_image(D):
        return S.CHARACTER_REF_INSTRUCTION.replace("the attached reference image", "Image 2 (attached, the character sheet)")
    return S.CHARACTER_REF_INSTRUCTION


# ───────────── 생성 장면 이미지 (선택) · 페이지에는 줄인 사본 ─────────────

GEN_MAX, GEN_Q = 800, 80
GEN_RAW = []


def small_image(fp):
    """장면 이미지 → 페이지용 data URI · Pillow 가 있으면 줄인 JPEG 사본 · 없으면 원본 (GEN_RAW 에 적는다)."""
    try:
        from PIL import Image   # 선택 · 설치하지 않는다
        im = Image.open(fp).convert("RGB")
        im.thumbnail((GEN_MAX, GEN_MAX))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=GEN_Q, optimize=True)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:  # noqa: BLE001 · Pillow 없음 → 원본
        GEN_RAW.append(fp.name)
        return f"data:{MIME[fp.suffix[1:].lower()]};base64,{base64.b64encode(fp.read_bytes()).decode()}"


def image_uri(D, data_path, product_path):
    """제품 사진 → data URI (있으면 프롬프트에 Image 1 줄) · product.json 의 image_file → product_image.* 순."""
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


# ───────────── 페이지 데이터 ─────────────

def seg_scenarios(D, SB, sel):
    sid = sel["id"]
    scs = SB["scenarios"]
    keys = [f"{sid}-{k}" for k in scn_keys(scs)]
    base_of = {}
    for k, d in zip(keys, scs):
        if not _txt(d.get("key")):
            base_of.setdefault(d.get("appeal"), k)
    groups = sel.get("groups") or []
    sts = SB.get("strategies") or []
    stg = {f"{sid}-{k}": x for k, x in zip(scn_keys(sts), sts)}   # 시나리오마다 자기 전략
    out = []
    for k, d in sorted(zip(keys, scs), key=lambda x: (x[1].get("appeal") or 0, x[0])):   # 탭 순서 = 그룹 순서
        a = d.get("appeal")
        g = groups[a - 1] if groups and isinstance(a, int) and 1 <= a <= len(groups) else None
        du = dur_of(SB, d)
        sc = d.get("scenes") or []
        times, rl = S.scene_times(du, len(sc)), S.roles(len(sc))
        st = stg.get(k) or {}
        out.append({
            "k": k, "sid": sid, "main": d.get("main") is True,
            "base": base_of.get(a, "") if _txt(d.get("key")) and base_of.get(a) != k else "",
            "gname": C.group_name(sel, g["gid"] if g else None), "feat": (_txt(g.get("desc")) if g else "") or _txt(sel.get("description")),
            "point": _txt(d.get("point")), "title": _txt(d.get("title")), "story": story_of(SB, d), "dur": du,
            "stg": {"m": _txt(st.get("mission")), "i": _txt(st.get("insight")), "e": _txt(st.get("example"))},
            "vg": {k2: _txt((d.get("visual_guide") or {}).get(k2)) for k2 in S.VG_KEYS},
            "guide": [{"kind": g2, "prompt": gp,
                       "img": small_image(Path(D.get("_dir") or ".") / _txt((d.get("guide_images") or {}).get(g2)))
                       if _txt((d.get("guide_images") or {}).get(g2)) else ""}
                      for g2, gp in guide_prompts(D, SB, d, sel).items()],
            "scenes": [{"t": list(times[j]), "role": rl[j], "shot": _txt(x.get("shot")), "desc": _txt(x.get("description")),
                        "cap": _txt(x.get("caption")), "vo": _txt(x.get("voiceover")), "comp": _txt(x.get("composition")),
                        "light": _txt(x.get("lighting")), "props": _txt(x.get("props")),
                        "prompt": scene_prompt(D, SB, d, x, sel),
                        "img": small_image(Path(D.get("_dir") or ".") / _txt(x.get("image"))) if _txt(x.get("image")) else ""}
                       for j, x in enumerate(sc)],
            # 표 · 이 탭 인텐트 그룹의 키워드 전체 (검색광고와 같은 기준 · 시나리오는 그룹에 맞춰 짰다)
            "ev": {"kw": sorted([[r["k"], r["vol"], "".join(c for c in "inct" if (r.get("intent") or {}).get(c)),
                                  r.get("cpc"), r.get("comp"), r.get("chg3"), r.get("m12") or []]
                                 for r in C.group_keywords(sel, g["gid"] if g else None)], key=lambda r: (-r[1], r[0]))},
        })
    return out


def page_data(D, pairs, lang):
    dirs = [x for sel, sb in pairs for x in seg_scenarios(D, sb, sel)]
    segs = [{"sid": sel["id"], "name": sel["name"], "n": len(sel.get("keywords") or []), "vol": sel.get("volume", 0)} for sel, _ in pairs]
    return {"lang": lang, "product": _txt(D["product"].get("name")), "brand": _txt(D["product"].get("brand")),
            "segs": segs, "cur": pairs[-1][0]["id"], "dirs": dirs}


# ───────────── main ─────────────

def print_prompts(D, pairs, key):
    """⑤ 이미지 만들기 · 캐릭터 시트 → 키비주얼 → 배경 → 장면 (장면마다 캐릭터 시트 첨부)."""
    sel, SB = pairs[-1]
    if "-" in key:
        sid, key = key.split("-", 1)
        hit = [x for x in pairs if str(x[0]["id"]) == sid]
        if not hit:
            print(f"❌ --prompts · 세그먼트 {sid} 가 없다", file=sys.stderr)  # i18n-ok · LLM 이 읽는 안내
            return 2
        sel, SB = hit[0]
    scs = SB["scenarios"]
    names = scn_keys(scs)
    if key not in names:
        print(f"❌ --prompts · 시나리오 {key} 가 없다 · 있는 것 {names}", file=sys.stderr)  # i18n-ok · LLM 이 읽는 안내
        return 2
    d = scs[names.index(key)]
    gp = guide_prompts(D, SB, d, sel)
    att = "product photo" if has_image(D) else ""
    for kind in ("character_sheet", "key_visual", "background_plate"):
        f = f"generated_{key}_{S.GUIDE_FILE[kind]}.png"
        print(f"=== {kind} · save {f} · attach {att if kind == 'key_visual' and att else 'none'} ===\n{gp[kind]}\n")  # i18n-ok · LLM 이 읽는 안내
    for j, x in enumerate(d.get("scenes") or [], 1):
        f = f"generated_{key}_s{j}.png"
        att2 = " + ".join(t for t in (att, f"character sheet generated_{key}_cs.png") if t)
        print(f"=== scene {j} · save {f} · attach {att2} ===\n{scene_prompt(D, SB, d, x, sel)}\n\n{ref_line(D)}\n")  # i18n-ok · LLM 이 읽는 안내
    return 0


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", required=True)
    p.add_argument("--storyboard", required=True, nargs="+",
                   help="세그먼트마다 storyboard.json (segment 에 세그먼트 번호) · 한 페이지에 드롭다운으로")  # i18n-ok · CLI 도움말
    p.add_argument("--out", required=True)
    p.add_argument("--product", help="product.json (제품 사진 image_file) · 없으면 data.json 옆에서 찾는다")  # i18n-ok · CLI 도움말
    p.add_argument("--lang", choices=REPORT_LANGS)
    p.add_argument("--prompts", metavar="KEY",
                   help="이미지 만들기 · 시나리오(A · A2 · 4-A2)의 참고 이미지 3장 + 장면 프롬프트를 만들 순서대로 출력 · 페이지는 쓰지 않는다")  # i18n-ok · CLI 도움말
    a = p.parse_args()
    D = json.loads(Path(a.data).read_text(encoding="utf-8"))
    lang = a.lang or D["meta"].get("lang") or "kr"
    LB.update(json.loads((PKG / "labels" / f"ad-storyboard.{lang}.json").read_text(encoding="utf-8")))
    D["_img"] = bool(image_uri(D, a.data, a.product))
    D["_dir"] = str(Path(a.data).resolve().parent)
    by_id = {s["id"]: s for s in D.get("segments") or []}
    chosen = D.get("selected") or []
    done = set()   # 이미 페이지에 있는 탭 (4-A …) · 그 탭에는 처음 렌더 규칙(시나리오 1개)을 다시 보지 않는다
    if Path(a.out).exists():
        done = set(re.findall(r'"k":\s*"(\d+-[A-Z])"', Path(a.out).read_text(encoding="utf-8")))
    pairs, errs = [], []
    for f in a.storyboard:
        SB = json.loads(Path(f).read_text(encoding="utf-8"))
        sid = SB.get("segment")
        if sid is None and len(a.storyboard) == 1 and chosen:
            sid = chosen[-1]
        tag = Path(f).name
        if sid not in by_id or sid not in chosen:
            errs.append(f"{tag} · segment 는 sb_build.py select 로 고른 세그먼트 번호 {chosen} 중 하나 (지금 {sid!r})")  # i18n-ok · LLM 이 읽는 검토 메시지
            continue
        if any(x[0]["id"] == sid for x in pairs):
            errs.append(f"{tag} · 세그먼트 {sid} 의 storyboard 파일이 둘이다")  # i18n-ok · LLM 이 읽는 검토 메시지
            continue
        sel = by_id[sid]
        errs += [f"{tag} · {e}" if len(a.storyboard) > 1 else e for e in review(D, SB, sel)]
        # 새 탭 · 처음 올리는 탭은 사용자가 고른 시나리오 1개로 시작 · 같은 탭의 다음 시나리오(A2 …)는 ⑤ 뒤에만
        scs = SB.get("scenarios") or []
        keys = scn_keys(scs)
        for k, d in zip(keys, scs):
            if _txt(d.get("key")) or f"{sid}-{k}" in done:
                continue
            got = [kk for kk, dd in zip(keys, scs) if dd.get("appeal") == d.get("appeal")]
            if got != [k]:
                errs.append(f"{tag} · 새 탭 {k} 는 고른 시나리오 1개로 시작 · 지금 {got} · 다음 시나리오는 페이지를 본 뒤 ⑤ 에서")  # i18n-ok · LLM 이 읽는 검토 메시지
        pairs.append((sel, SB))
    pairs.sort(key=lambda x: chosen.index(x[0]["id"]))
    if errs:
        print(f"❌ 검토 실패 {len(errs)}건 · 걸린 칸만 storyboard.json 에서 고치고 다시 돌리세요 (references/ad-storyboard.md Step 8)",
              file=sys.stderr)
        for e in errs:
            print("  " + e, file=sys.stderr)
        return 3

    if a.prompts:
        return print_prompts(D, pairs, a.prompts)
    page = page_data(D, pairs, lang)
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
              .replace("{{INLINED_CSS}}", inline_styles(PKG / "styles", "ad-storyboard", SKILL_STYLES)))
    out = out.replace("/*DATA*/", json.dumps(page, ensure_ascii=False).replace("</", "<\\/")) \
             .replace("/*LABELS*/", json.dumps(LB, ensure_ascii=False).replace("</", "<\\/"))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(out, encoding="utf-8")
    if GEN_RAW:
        print(f"⚠ 장면 이미지를 줄이지 못해 원본을 넣었다 (Pillow 없음) · {', '.join(GEN_RAW)} · 페이지 {len(out) / 1e6:.1f}MB")  # i18n-ok · LLM 이 읽는 안내
    alls = [d for _, sb in pairs for d in sb["scenarios"]]
    print(f"✅ {a.out} ({len(out):,} bytes) · 세그먼트 {len(pairs)} · 탭 {sum(1 for d in alls if not _txt(d.get('key')))} · "
          f"시나리오 {len(alls)} · 장면 {sum(len(d.get('scenes') or []) for d in alls)} · 제품 사진 {'있음' if D['_img'] else '없음'}")
    print("→ 다음 · 페이지를 게시하고 Step 9 요약 → ⑤ 카드 「다음으로 뭘 할까요?」 · 페이지 링크로 턴을 끝내지 않는다")  # i18n-ok · LLM 이 읽는 다음 단계
    return 0


if __name__ == "__main__":
    sys.exit(main())
