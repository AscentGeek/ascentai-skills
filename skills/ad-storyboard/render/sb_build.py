#!/usr/bin/env python3
"""sb_build.py · 세그먼트 1개 선택 · 스토리보드를 쓸 때 읽는 자료(brief.md).

세그먼트까지는 공용 모듈의 seg_build.py 가 만든다 (communities → plan → keyword_info → build → data.json · table · split).

  # 사용자가 고른 세그먼트 → data.json 에 쌓는다 · brief.md 작성 (인텐트 그룹 나누기 뒤에 돌린다)
  python3 sb_build.py select --data data.json --id 2

exit · 0 성공 / 1 입력 오류
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sb_common as S  # noqa: E402
import seg_common as C  # noqa: E402


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_brief(d, s, folder):
    """스토리보드를 쓸 때 읽는 자료 (brief.md) · 제품 · 고른 세그먼트 · 인텐트 그룹(탭) · 영상 조건."""
    P = d["product"]
    gl = d["meta"]["gl"]
    has_img = any(folder.glob("product_image.*"))
    EST = set(P.get("estimated") or [])

    def est(f):
        return " (추정 · 사실로 쓰지 않고 방향으로만)" if f in EST else ""

    md = ["# brief · 스토리보드를 쓸 때 읽는 자료 (숫자는 코드가 정했다)", "",
          f"제품 {P.get('name')} · 브랜드 {P.get('brand')} · 카테고리 {P.get('category')} · 시장 {gl}",
          f"제품 사진: {'있음 (product_image.* 를 열어 보고 product_desc 를 쓴다)' if has_img else '없음 → 글로만 묘사'}",
          "",
          "## 제품 정보 (쓸 수 있는 사실은 여기까지)",
          f"- 핵심 특징{est('feature')}: {P.get('feature') or '(입력 없음)'}",
          f"- 마케팅 맥락{est('marketing')}: {P.get('marketing') or '(입력 없음)'}",
          f"- 브랜드 가이드 / 금지사항{est('brand_guideline')}: {P.get('brand_guideline') or '(입력 없음)'}",
          "",
          f"## 고른 세그먼트 #{s['id']} · {s['name']}",
          f"- 검색 특징: {s['description']}",
          f"- 타겟 적합 이유: {s['fit']}",
          f"- 월 검색량 {C.fmt(s['volume'])} · 키워드 {s['n_kw']}개",
          "- 대표 키워드 (검색량 큰 순):"]
    md += [f"  - {r['k']} · {C.fmt(r['vol'])}" for r in s["keywords"][:20]]
    gs = s.get("groups") or []
    md += ["", "## 인텐트 그룹 = 탭 (공용 seg_build.py split 결과 · 묶음 순서) · 사용자가 고른 그룹부터 · 전략 3 중 1 · 시나리오 2 중 1"]
    if gs:
        for i, g in enumerate(gs):
            ks = sorted((r for r in s["keywords"] if r.get("g") == g["gid"]), key=lambda r: -r["vol"])
            md += [f"### {'ABC'[i]} · {g['name']} · 월 {C.fmt(g['volume'])} · 키워드 {len(ks)}개",
                   f"- 검색 특징: {g['desc']}" if g.get("desc") else "- (설명 없음)"]
            md += [f"  - {r['k']} · {C.fmt(r['vol'])}" for r in ks[:20]]
    else:
        md += [f"- 나뉘지 않음 → 탭 1개 (A) · 인텐트 그룹 이름 {C.group_name(s)}"]
    md += ["", "## 영상 조건 (사용자가 고른 길이 · 컷 수 · 스토리 유형)",
           "- 길이(초): " + " · ".join(str(x) for x in S.DURATIONS) + f" · 기본 {S.DEFAULT_DURATION}",
           "- 컷 수: " + " · ".join(f"{k}초 {v}" for k, v in S.SCENE_DEFAULTS.items()) + f" (기본 · {S.SCENE_MIN}~{S.SCENE_MAX} 사이로 바꿀 수 있다)",
           "- 스토리 유형: " + " · ".join(S.STORY_TYPES)]
    (folder / "brief.md").write_text("\n".join(md), encoding="utf-8")


def cmd_select(a):
    d = load(a.data)
    ids = [s["id"] for s in d["segments"]]
    if a.id not in ids:
        print(f"❌ 없는 세그먼트 번호 {a.id} · 가능한 번호 {ids}", file=sys.stderr)
        return 1
    # 고른 세그먼트를 쌓는다 (한 페이지에 세그먼트 드롭다운 · 마지막 = 지금 만드는 세그먼트)
    d["selected"] = [x for x in d.get("selected") or [] if x != a.id] + [a.id]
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
