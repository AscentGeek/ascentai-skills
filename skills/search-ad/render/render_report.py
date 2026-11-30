#!/usr/bin/env python3
"""render_report.py · 인텐트 그룹 페이지 (인텐트 그룹별 키워드 · 인텐트 그룹별 카피 작성).

  # 세그먼트를 고른 뒤 · 이 세그먼트의 인텐트 그룹 키워드와 카피 방향 후보를 본다
  python3 render_report.py brief --data data.json --seg 2

  # 카피(ad_<id>.json)를 쓴 뒤 · 검사 → page.json 에 인텐트 그룹을 넣는다 (같은 세그먼트면 바꾼다)
  python3 render_report.py add --data data.json --seg 2 --ad ad_2.json --page page.json

  # 페이지 HTML (화면 문구는 labels/search-ad.<lang>.json · lang 은 data.json 에서 page.json 으로 온다)
  python3 render_report.py render --page page.json --out ad-page.html

ad_<id>.json (LLM 이 쓴다 · 카피 줄만)
  {"short": "수부지·복합성 피부", "type": "problem_solving", "tone": "emotional_tone",
   "h": [{"c": "kw", "role": "수부지 쿠션 검색에 답", "t": "수부지 쿠션 찾고 계셨죠?"}, …],   # 10~15줄
   "d": [{"c": "benefit", "role": "고민 → 해결", "t": "…"}, …]}                                # 4줄
  h 의 c: kw · benefit · feature · brand · cta (처음 10줄 = 3 · 2 · 2 · 1 · 2)
  d 의 c: benefit · feature · trust · cta

숫자(검색량 · CPC · 경쟁도 · 의도 · 선정 기준)는 data.json 에서만 온다. 글자 수는 구글 기준(전각 2자).
exit · 0 성공 / 1 입력 오류 / 3 카피 검사 실패 (나열된 줄만 고치고 다시)
"""
import argparse
import html
import json
import re
import time
import sys
from pathlib import Path
from urllib.parse import urlparse, unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sa_common as C  # noqa: E402
import seg_common as SC  # noqa: E402 · 모든 스킬이 같게 쓰는 것 (인텐트 그룹 이름 · 핵심 소구점)

# zip 안 · _shared/{render,templates,labels,styles}
PKG = Path(__file__).resolve().parent.parent
TEMPLATE = PKG / "templates" / "search-ad.html"
HTML_LANG = {"kr": "ko", "jp": "ja", "us": "en"}
FONT_LINK = {
    "kr": '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
          '<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700&display=swap" rel="stylesheet">',
    "jp": '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
          '<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;500;700&display=swap" rel="stylesheet">',
    "us": "",
}



def load_data(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def find_seg(d, sid, gid=None):
    """세그먼트 → 인텐트 그룹 하나의 보기. 나눈 세그먼트는 gid(a·b·c)로 그 인텐트 그룹의 키워드만 담는다."""
    for s in d["segments"]:
        if s["id"] == sid:
            gs = s.get("groups") or []
            if not gs:
                if gid:
                    print(f"❌ 세그먼트 {sid} 는 나누지 않았다 · --group 없이", file=sys.stderr)
                    sys.exit(1)
                return dict(s, key=str(sid), gid=None, gname="", feat=s.get("description", ""))
            g = next((g for g in gs if g["gid"] == gid), None)
            if not g:
                print(f"❌ 세그먼트 {sid} 는 인텐트 그룹 {[x['gid'] for x in gs]} 로 나뉘어 있다 · --group 으로 하나를 고른다", file=sys.stderr)
                sys.exit(1)
            return dict(s, key=f"{sid}_{gid}", gid=gid, gname=g["name"], feat=g.get("desc") or s.get("description", ""),
                        cmed=g["cmed"], volume=g["volume"],
                        n_kw=g["n_kw"], n_ok=g["n_ok"], keywords=[r for r in s["keywords"] if r.get("g") == gid])
    ids = [s["id"] for s in d["segments"]]
    print(f"❌ 없는 세그먼트 번호 {sid} · 가능한 번호 {ids}", file=sys.stderr)
    sys.exit(1)


def url_display(url):
    """https://int.laneige.com/products/neo-cushion → int.laneige.com › products › neo-cushion"""
    if not url:
        return ""
    p = urlparse(url if "://" in url else "https://" + url)
    # 구글 표시 경로처럼: 디코딩한 경로 중 15자 이하만 · 최대 2개 (긴 상품 슬러그·인코딩 주소는 뺀다)
    parts = [unquote(x) for x in p.path.split("/") if x]
    parts = [x for x in parts if len(x) <= 15][:2]
    return " › ".join([p.netloc.removeprefix("www.")] + parts)


def taken_by(page, key):
    """다른 인텐트 그룹이 이미 선정한 키워드 {정규화: 인텐트 그룹 이름} · 인텐트 그룹끼리 키워드는 겹치지 않는다 (먼저 만든 쪽이 갖는다)."""
    out = {}
    for x in (page or {}).get("segs", []):
        if x.get("k", str(x["id"])) == key:
            continue
        for r in x["all"]:
            if r[5]:
                out.setdefault(C.norm_kw(r[0]), x["short"])
    return out


def pick(seg, taken):
    """인텐트 그룹 키워드 → {키워드: crit}. 다른 인텐트 그룹이 쓰는 키워드는 빼고, 빠진 볼륨 중심 자리는
    남은 키워드(하한 이상 · 검색량 순)로 다시 채운다 (볼륨 중심 최대 VOL_TOP 개)."""
    crit = {}
    for r in seg["keywords"]:
        free = C.norm_kw(r["k"]) not in taken
        crit[r["k"]] = r["crit"] if free else None
    nvol = sum(1 for c in crit.values() if "vol" in C.crit_tokens(c))
    if nvol < C.VOL_TOP:
        rest = sorted((r for r in seg["keywords"] if "vol" not in C.crit_tokens(crit[r["k"]])
                       and r["vol"] >= C.VOL_FLOOR and not r.get("brand")
                       and C.norm_kw(r["k"]) not in taken), key=lambda r: (-r["vol"], r["k"]))
        for r in rest[:C.VOL_TOP - nvol]:
            toks = set(C.crit_tokens(crit[r["k"]])) | {"vol"}
            crit[r["k"]] = "+".join(t for t in C.CRIT_ORDER if t in toks)
    return crit


def load_page(path):
    return json.loads(Path(path).read_text(encoding="utf-8")) if path and Path(path).is_file() else None


def unused(seg, ad, taken=None):
    """헤드라인에 아직 안 쓴 키워드 · 검색량 순 (카피 방향 후보).
    이 인텐트 그룹에 들어간 키워드에서만 고른다 · 인텐트 그룹 밖 키워드로 카피 방향을 잡지 않는다."""
    used = " ".join(C.norm_kw(x["t"]) for x in (ad or {}).get("h", []))
    taken = taken or {}
    pool = [r for r in seg["keywords"] if r["crit"] and C.norm_kw(r["k"]) not in taken]
    return [r for r in pool if r["vol"] > 0 and not covered(r["k"], used) and not priced(r["k"])]


# 카피로 답할 수 없는 검색 (확인되지 않은 가격·할인은 카피에 못 쓴다) · 인텐트 그룹 키워드로는 남지만 카피 방향에서는 뺀다
PRICE = ("할인", "최저가", "쿠폰", "세일", "가격", "특가", "핫딜", "저렴", "싼곳", "싸게", "이벤트", "1+1")  # i18n-ok · 한국어 검색어 매칭


def priced(k):
    s = str(k).replace(" ", "")
    return any(w in s for w in PRICE)


# 방향을 바꾸지 않는 말 · 이것만 다른 키워드는 이미 답한 것으로 본다 ('지성 쿠션 추천' ≈ '지성 쿠션')
GENERIC = {"추천", "더쿠", "순위", "후기", "리뷰", "비교", "올영", "올리브영", "올리브", "영", "인생", "베스트"}  # i18n-ok · kr 검색어 사전


def covered(k, used):
    """키워드의 핵심 단어(GENERIC 제외)가 모두 헤드라인에 이미 있으면 True."""
    core = [w for w in str(k).split() if w not in GENERIC]
    return bool(core) and all(C.norm_kw(w) in used for w in core)


def cmd_brief(a):
    d = load_data(a.data)
    s = find_seg(d, a.seg, a.group)
    ad = json.loads(Path(a.ad).read_text(encoding="utf-8")) if a.ad and Path(a.ad).is_file() else None
    taken = taken_by(load_page(a.page), s["key"])
    print(f"세그먼트 {s['id']}{' · 인텐트 그룹 ' + s['gid'] + ' ' + s['gname'] if s['gid'] else ''} · {s['name']} · 구글 월 {C.fmt(s['volume'])} · 키워드 {s['n_kw']} · {C.VOL_FLOOR} 이상 {s['n_ok']}")
    print("인텐트 그룹 키워드:")
    crit = pick(s, taken)
    gone = [f"{r['k']} ({taken[C.norm_kw(r['k'])]})" for r in s["keywords"] if r["crit"] and C.norm_kw(r["k"]) in taken]
    for r in s["keywords"]:
        if crit[r["k"]]:
            print(f"  [{C.crit_name(crit[r['k']])}] {r['k']} · 월 {C.fmt(r['vol'])} · CPC {C.usd(r['cpc'])} · {C.intent_label(r['intent'])}")
    if gone:
        print("다른 인텐트 그룹에서 사용 중이라 빠지는 키워드: " + ", ".join(gone))
    n_sel = sum(1 for c in crit.values() if c)
    if n_sel < 2:
        print(f"⚠ 선정 키워드가 {n_sel}개 · 인텐트 그룹으로 운영하기 어렵다 · 사용자에게 알리고 다른 세그먼트를 권한다")
    u = unused(s, ad, taken)[:6]
    print("카피 방향 후보 (헤드라인이 아직 답하지 않은 키워드 · 가격·할인 검색 제외 · 카피를 더할 때 위에서부터 채운다): " + (", ".join(f"{r['k']} {C.fmt(r['vol'])}" for r in u) or "없음"))
    if ad:
        print(f"지금 카피: 헤드라인 {len(ad.get('h', []))}/{C.H_MAX} · 설명 {len(ad.get('d', []))}/{C.D_N} · "
              f"유형 {C.TYPE_NAMES.get(ad.get('type'), '–')} · 톤 {C.TONE_NAMES.get(ad.get('tone'), '–')}")
    return 0


def check_ad(ad):
    """카피 검사 → 오류 목록 (빈 목록이면 통과)."""
    errs = []
    e = SC.check_point(ad.get("point"))   # 핵심 소구점 · segment.md 핵심 소구점 (모든 스킬 같은 규칙)
    if e:
        errs.append(e)
    if ad.get("type") not in C.COPY_TYPES:
        errs.append(f"type 은 {C.COPY_TYPES} 중 하나")
    if ad.get("tone") not in C.TONES:
        errs.append(f"tone 은 {C.TONES} 중 하나")
    H, D = ad.get("h") or [], ad.get("d") or []
    if not (C.H_MIN <= len(H) <= C.H_MAX):
        errs.append(f"헤드라인 {len(H)}줄 · {C.H_MIN}~{C.H_MAX}줄이어야 한다")
    if len(D) != C.D_N:
        errs.append(f"설명 {len(D)}줄 · {C.D_N}줄이어야 한다")
    for c, n in C.H_MIN_ROLE.items():
        have = sum(1 for x in H if x.get("c") == c)
        if have < n:
            errs.append(f"헤드라인 {C.H_CLS[c]} {have}줄 · 최소 {n}줄")
    seen = {}
    for kind, rows, cls, lim in (("헤드라인", H, C.H_CLS, C.LIMIT["headline"]), ("설명", D, C.D_CLS, C.LIMIT["description"])):
        for i, x in enumerate(rows, 1):
            t = str(x.get("t") or "").strip()
            tag = f"{kind} {i} '{t}'"
            if x.get("c") not in cls:
                errs.append(f"{tag} · c 는 {tuple(cls)} 중 하나")
            if not str(x.get("role") or "").strip():
                errs.append(f"{tag} · role 이 비었다")
            if not t:
                errs.append(f"{kind} {i} · 문구가 비었다")
                continue
            w = C.ad_width(t)
            if w > lim:
                errs.append(f"{tag} · {w}/{lim} · 줄이기 (단어를 빼고, 뜻은 그대로)")
            k = C.norm_kw(t)
            if k in seen:
                errs.append(f"{tag} · {seen[k]} 와 같은 문구")
            seen.setdefault(k, tag)
    return errs


def cmd_add(a):
    d = load_data(a.data)
    s = find_seg(d, a.seg, a.group)
    ad = json.loads(Path(a.ad).read_text(encoding="utf-8"))
    errs = check_ad(ad)
    if errs:
        print(f"❌ 카피 검사 실패 {len(errs)}건 · 나열된 줄만 고치고 다시", file=sys.stderr)
        for e in errs:
            print("  " + e, file=sys.stderr)
        return 3
    pp = Path(a.page)
    page = json.loads(pp.read_text(encoding="utf-8")) if pp.is_file() else None
    prod = d["product"]
    if not page:
        page = {"product": {"brand": prod.get("brand", ""), "name": prod.get("name", ""),
                            "url": url_display(prod.get("url", ""))}, "segs": []}
    page["lang"] = (d.get("meta") or {}).get("lang") or "kr"
    page["floor"] = C.VOL_FLOOR
    page["season"] = (d.get("meta") or {}).get("season_months") or []
    old = next((x for x in page["segs"] if x.get("k", str(x["id"])) == s["key"]), None)
    order = list(C.H_CLS)
    H = sorted(ad["h"], key=lambda x: order.index(x["c"]))
    taken = taken_by(page, s["key"])
    crit = pick(s, taken)
    # 페이지 데이터는 코드로 둔다 (의도 'ic' · 경쟁도 low/medium/high · 분류 kw/benefit…) · 표기는 페이지가 라벨로
    rows = [[r["k"], C.intent_code(r["intent"]), r["vol"], r["cpc"], r["comp"] if r["comp"] in C.COMP_LABEL else None,
             crit[r["k"]], taken.get(C.norm_kw(r["k"])), 1 if r.get("brand") else 0, r.get("si"), r.get("ms")]
            for r in s["keywords"]]
    u = unused(s, ad, taken)
    cur = {"type": ad["type"], "tone": ad["tone"], "point": str(ad.get("point") or "").strip(),
           "h": [[x["c"], x["role"].strip(), x["t"].strip()] for x in H],
           "d": [[x["c"], x["role"].strip(), x["t"].strip()] for x in ad["d"]]}
    # 카피 버전: 유형·톤이 같으면 그 버전을 바꾸고, 다르면 새 버전으로 더한다 (사용자가 페이지에서 비교해 고른다)
    vers = list((old or {}).get("vers") or ([{"type": old.get("type"), "tone": old.get("tone"), **old["ad"]}] if old else []))
    same = next((i for i, v in enumerate(vers) if v.get("type") == cur["type"] and v.get("tone") == cur["tone"]), None)
    if same is None:
        vers.append(cur)
    else:
        vers[same] = cur
    # 인텐트 그룹 이름 · 세그먼트의 short (Step 4) · 나뉘면 묶음 이름만 (공용 · segment.md Step 6 results)
    base = s if str(s.get("short") or "").strip() else dict(s, short=str(ad.get("short") or "").strip())   # 예전 data.json 은 ad 의 short
    short = SC.group_name(base, s["gid"])
    entry = {"id": s["id"], "k": s["key"], "gid": s["gid"], "gname": s["gname"], "name": s["name"], "short": short, "feat": s.get("feat", ""),
             "type": ad["type"], "tone": ad["tone"], "hint": " ".join(w for w in u[0]["k"].split() if w not in GENERIC) or u[0]["k"] if u else "",
             "all": rows, "cmed": s.get("cmed"), "vers": vers, "vi": same if same is not None else len(vers) - 1,
             "ad": {"h": cur["h"], "d": cur["d"]}}
    # 가장 최근에 넣은 세그먼트가 맨 뒤 → 페이지는 그 세그먼트로 열린다
    page["segs"] = [x for x in page["segs"] if x.get("k", str(x["id"])) != s["key"]] + [entry]
    # 다른 인텐트 그룹이 먼저 선정한 키워드는 이 인텐트 그룹에서 뺀다 (인텐트 그룹끼리 경쟁하지 않게)
    notes = []
    crit0 = {r["k"]: r["crit"] for r in s["keywords"]}
    gone = [r for r in rows if r[6] and crit0[r[0]]]
    if gone:
        notes.append("  다른 인텐트 그룹에서 사용 중이라 뺀 키워드: " + ", ".join(f"{r[0]} ({r[6]})" for r in gone))
        if sum(1 for r in rows if r[5]) < 2:
            notes.append("  ⚠ 남은 선정 키워드가 2개 미만 · 사용자에게 알린다")
    pp.write_text(json.dumps(page, ensure_ascii=False, indent=1), encoding="utf-8")
    nsel = sum(1 for r in rows if r[5])
    vname = f"{C.TYPE_NAMES.get(ad['type'], ad['type'])}·{C.TONE_NAMES.get(ad['tone'], ad['tone'])}"
    print(f"✓ {pp.name} · 세그먼트 {s['id']} {entry['short']} · 키워드 {nsel}개 · 카피 버전 {len(vers)}개 "
          f"({'새 버전' if same is None else '버전 갱신'}: {vname}) · 헤드라인 {len(H)}/{C.H_MAX} · 설명 {len(ad['d'])}/{C.D_N}")
    for x in H:
        print(f"  H {C.ad_width(x['t'])}/{C.LIMIT['headline']} [{C.H_CLS[x['c']]}] {x['t']}")
    for x in ad["d"]:
        print(f"  D {C.ad_width(x['t'])}/{C.LIMIT['description']} [{C.D_CLS[x['c']]}] {x['t']}")
    for n in notes:
        print(n)
    return 0


def cmd_render(a):
    from inline_styles import inline_styles  # noqa: E402 · _core (zip 안 같은 폴더)
    from style_order import SKILL_STYLES  # noqa: E402
    page = json.loads(Path(a.page).read_text(encoding="utf-8"))
    lang = page.get("lang") if page.get("lang") in HTML_LANG else "kr"
    labels = json.loads((PKG / "labels" / f"search-ad.{lang}.json").read_text(encoding="utf-8"))
    tpl = TEMPLATE.read_text(encoding="utf-8")
    if tpl.count("/*DATA*/") != 1 or tpl.count("/*LABELS*/") != 1:
        print("❌ 템플릿에 /*DATA*/ · /*LABELS*/ 자리가 없다", file=sys.stderr)
        return 1
    missing = sorted(set(re.findall(r"\{\{L:([\w.]+)\}\}", tpl)) - set(labels))
    if missing:
        print(f"❌ 라벨 없음 · {missing}", file=sys.stderr)
        return 1
    out = re.sub(r"\{\{L:([\w.]+)\}\}", lambda m: html.escape(labels[m.group(1)]), tpl)
    out = (out.replace("{{HTML_LANG}}", HTML_LANG[lang])
              .replace("{{FONT_LINK}}", FONT_LINK[lang])
              .replace("{{INLINED_CSS}}", inline_styles(PKG / "styles", "search-ad", SKILL_STYLES)))
    # build: 게시할 때마다 바뀌는 값. 페이지는 해시의 build 가 다르면 가장 최근 인텐트 그룹으로 연다
    data = json.dumps({**page, "build": time.time_ns() // 1_000_000}, ensure_ascii=False).replace("</", "<\\/")
    lab = json.dumps(labels, ensure_ascii=False).replace("</", "<\\/")
    Path(a.out).write_text(out.replace("/*DATA*/", data).replace("/*LABELS*/", lab), encoding="utf-8")
    print(f"✓ {a.out} · 인텐트 그룹 {len(page['segs'])}개 · 열리는 세그먼트 {page['segs'][-1]['id']}")
    print("→ 다음 · 페이지를 게시하고 요약 → Step 7c 카드 「다음으로 뭘 할까요?」 · 페이지 링크로 턴을 끝내지 않는다")  # i18n-ok · LLM 이 읽는 다음 단계
    return 0


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("brief")
    b.add_argument("--data", required=True)
    b.add_argument("--seg", type=int, required=True)
    b.add_argument("--group", help="나눈 세그먼트의 인텐트 그룹 (a · b · c)")  # i18n-ok · CLI 도움말
    b.add_argument("--ad")
    b.add_argument("--page", help="이미 만든 인텐트 그룹 · 그쪽에서 쓰는 키워드는 이 인텐트 그룹에서 빠진다")  # i18n-ok · CLI 도움말
    c = sub.add_parser("add")
    c.add_argument("--data", required=True)
    c.add_argument("--seg", type=int, required=True)
    c.add_argument("--group", help="나눈 세그먼트의 인텐트 그룹 (a · b · c)")  # i18n-ok · CLI 도움말
    c.add_argument("--ad", required=True)
    c.add_argument("--page", required=True)
    r = sub.add_parser("render")
    r.add_argument("--page", required=True)
    r.add_argument("--out", required=True)
    a = p.parse_args()
    return {"brief": cmd_brief, "add": cmd_add, "render": cmd_render}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
