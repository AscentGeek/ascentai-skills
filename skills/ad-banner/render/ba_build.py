#!/usr/bin/env python3
"""ba_build.py · 세그먼트 1개 선택 · 배너를 쓸 때 읽는 자료(brief.md).

세그먼트까지는 공용 모듈의 seg_build.py 가 만든다 (communities → plan → keyword_info → build → data.json · table).

  # 채팅 세그먼트 목록은 공용 모듈의 seg_build.py table 이 만든다

  # 사용자가 고른 세그먼트 1개 → data.json 에 기록 · brief.md 작성 (비율은 버전마다 · banner.json)
  python3 ba_build.py select --data data.json --id 2

  # 인텐트 그룹 나누기는 공용 seg_build.py split (Step 6) · select 는 그 뒤에 돌려 brief.md 에 그룹을 싣는다

exit · 0 성공 / 1 입력 오류
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ba_common as B  # noqa: E402
import seg_common as C  # noqa: E402


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_brief(d, s, folder):
    """배너를 쓸 때 읽는 자료 (brief.md) · 고른 세그먼트 · 묶음(있으면) · 비율 표."""
    P = d["product"]
    gl = d["meta"]["gl"]
    # 제품 사진 · 검색광고 build 는 사진 필드를 싣지 않는다 → data.json 옆 product.json 의 image_file · product_image.* 로 본다
    try:
        img_file = json.loads((folder / "product.json").read_text(encoding="utf-8")).get("image_file") or ""
    except (OSError, ValueError):
        img_file = ""
    has_img = bool(P.get("image_data") or P.get("image") or (img_file and (folder / img_file).is_file())
                   or any(folder.glob("product_image.*")))
    EST = set(P.get("estimated") or [])

    def est(f):
        return " (추정 · 카테고리 일반 특성 · 사실로 쓰지 않고 소구 방향으로만)" if f in EST else ""

    md = ["# brief · 배너를 쓸 때 읽는 자료 (숫자는 코드가 정했다)", "",
          f"제품 {P.get('name')} · 브랜드 {P.get('brand')} · 카테고리 {P.get('category')} · 시장 {gl}",
          f"제품 사진: {'있음 (product_image.* 를 열어 보고 product_desc 를 쓴다)' if has_img else '없음 → 글로만 묘사 · 사용자에게 알린다'}",
          "",
          "## 제품 정보 (카피에 쓸 수 있는 사실은 여기까지)",
          f"- 핵심 특징{est('feature')}: {P.get('feature') or '(입력 없음)'}",
          f"- 마케팅 맥락{est('marketing')}: {P.get('marketing') or '(입력 없음)'}",
          f"- 브랜드 가이드 / 금지사항{est('brand_guideline')}: {P.get('brand_guideline') or '(입력 없음)'}",
          "",
          f"## 고른 세그먼트 #{s['id']} · {s['name']}",
          f"- 인텐트 그룹 이름 (코드가 붙인다 · 다시 쓰지 않는다): {C.group_name(s)}",
          f"- 검색 특징: {s['description']}",
          f"- 타겟 적합 이유: {s['fit']}",
          f"- 월 검색량 {C.fmt(s['volume'])} · 키워드 {s['n_kw']}개",
          "- 키워드 (검색량 큰 순):"]
    md += [f"  - {r['k']} · {C.fmt(r['vol'])}" for r in s["keywords"][:40]]
    gs = s.get("groups") or []
    md += ["", "## 인텐트 그룹 = 소구 = 탭 (공용 seg_build.py split 결과 · 묶음 순서)"]
    if gs:
        for i, g in enumerate(gs):
            ks = sorted((r for r in s["keywords"] if r.get("g") == g["gid"]), key=lambda r: -r["vol"])
            md += [f"### {'ABC'[i]} · {g['name']} · 월 {C.fmt(g['volume'])} · 키워드 {len(ks)}개",
                   f"- {g['desc']}" if g.get("desc") else "- (설명 없음)"]
            md += [f"  - {r['k']} · {C.fmt(r['vol'])}" for r in ks[:20]]
    else:
        md += ["- 나뉘지 않음 → 소구 1개 · 탭 1개 (A) · 처음 시안 1개"]
    md += ["", "## 비율 (버전마다 고른다 · 처음 시안은 1:1 · ⑥ 에서 더 고른다)"]
    md += [f"- {r} · {v[0]} · {v[5]}" for r, v in B.RATIOS.items()]
    (folder / "brief.md").write_text("\n".join(md), encoding="utf-8")


def cmd_select(a):
    d = load(a.data)
    ids = [s["id"] for s in d["segments"]]
    if a.id not in ids:
        print(f"❌ 없는 세그먼트 번호 {a.id} · 가능한 번호 {ids}", file=sys.stderr)
        return 1
    # 고른 세그먼트를 쌓는다 (한 페이지에 세그먼트 드롭다운 · 마지막 = 지금 만드는 세그먼트)
    d["selected"] = [x for x in d.get("selected") or [] if x != a.id] + [a.id]
    for k in ("ratios", "sizes"):   # 비율은 버전마다 (banner.json directions[].ratios) · 예전 data.json 값은 버린다
        d.pop(k, None)
    Path(a.data).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    s = next(x for x in d["segments"] if x["id"] == a.id)
    write_brief(d, s, Path(a.data).parent)
    print(f"✓ 세그먼트 #{s['id']} {s['name']} · 인텐트 그룹 {len(s.get('groups') or []) or 1}개 · brief.md")
    return 0


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("select")
    c.add_argument("--data", required=True)
    c.add_argument("--id", type=int, required=True)
    a = p.parse_args()
    return {"select": cmd_select}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
