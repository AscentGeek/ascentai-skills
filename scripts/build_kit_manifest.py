#!/usr/bin/env python3
"""build_kit_manifest.py · 합본 zip 의 속을 설명하는 JSON 을 만든다.

    python3 scripts/build_kit_manifest.py dist/templates/skill-proposal-kit.zip > …json

어드민 화면이 **zip 을 열지 않고도** "안에 무엇이 들었나" 를 그릴 수 있게 한다.
받기 전에 속을 보여 주려는 것이므로, 화면이 zip 을 내려받아 풀어 보는 순서가
되면 안 된다.

`preview: true` 인 파일만 미리보기를 연다 — 화면이 그릴 수 있는 것은
마크다운뿐이다. 코드·CSS 는 목록에만 보인다.

미리보기 대상은 `--docs` 폴더에 **납작하게 복사해 둔다.** 화면이 경로로
주소를 지어내게 하면(`selfcheck-rubric.md` 같은 식) 404 가 난다 — 실제로
그렇게 만들었다가 깨졌다. manifest 가 각 파일의 `url` 을 직접 들고 있어야
화면이 추측하지 않는다.
"""
from __future__ import annotations

import json
import shutil
import sys
import zipfile
from pathlib import Path

# 폴더 설명 · 본부장님 5문서 순서 그대로다
GROUPS = {
    "1-onepager": ("원페이저", "왜 이 스킬이 필요한가 · 제안의 첫 문서"),
    "2-skill": ("스킬", "스킬 본체를 만드는 재료 · 가이드 · 템플릿 · 공용 캐시"),
    "3-flow": ("분석 흐름도", "승인자가 스킬을 파악하려고 읽는 그림"),
    "4-selfcheck": ("자가진단 · 평가보고서", "검수 전에 스스로 채점하고 보고서를 낸다"),
    "5-pricing": ("가격 예시", "한 번 돌릴 때 드는 리마 · 근거와 유의사항"),
}

# 파일 설명 · 이름만으로 분명하지 않은 것만 적는다
NOTES = {
    "README.md": "어느 폴더부터 열면 되는지 · 전체 길잡이",
    "1-onepager/one-pager-guide.md": "쓰는 법과 비워두면 안 되는 항목",
    "1-onepager/one-pager-template.md": "빈칸만 채우면 되는 뼈대",
    "2-skill/skill-authoring-guide.md": "스킬 작성 규약 · 검수가 보는 기준",
    "2-skill/README.md": "키트 안내 · DaaS 템플릿 설명표",
    "2-skill/scripts/mcp_cache.py": "같은 데이터를 두 번 사지 않게 하는 캐시 · 그대로 넣어 쓴다",
    "2-skill/templates/SKILL.md.saas.template": "SaaS 스킬 뼈대",
    "2-skill/templates/SKILL.md.daas.template": "DaaS 스킬 뼈대",
    "2-skill/templates/skill.yaml.template": "스킬 메타 뼈대",
    "3-flow/flow-diagram-prompt.md": "흐름도를 만들어 달라고 할 때 그대로 붙여 쓰는 프롬프트",
    "3-flow/brand-tokens.css": "흐름도·보고서에 쓰는 색과 글꼴",
    "4-selfcheck/lm-skill-selfcheck/SKILL.md": "자가진단 사용법 · 6단계",
    "4-selfcheck/lm-skill-selfcheck/references/rubric.md": "S·P·Q·G 10항목 판정 기준",
    "4-selfcheck/lm-skill-selfcheck/references/pricing.md": "비용이 정해지는 방식과 근거",
    "4-selfcheck/lm-skill-selfcheck/cases.example.json": "케이스 설정 예시 · 주석이 설명이다",
    "4-selfcheck/lm-skill-selfcheck/scripts/checks.py": "채점기 · 고치지 않는다",
    "4-selfcheck/lm-skill-selfcheck/scripts/make_report.py": "평가보고서 HTML 생성",
    "4-selfcheck/lm-skill-selfcheck/scripts/make_price.py": "가격 예시 HTML 생성",
    "4-selfcheck/lm-skill-selfcheck/scripts/make_cases.py": "케이스 초안 생성",
    "4-selfcheck/lm-skill-selfcheck/scripts/doc_style.py": "두 문서가 함께 쓰는 서식",
    "4-selfcheck/lm-skill-selfcheck/scripts/run_all.sh": "브라우저 점검 + 채점을 한 번에",
    "4-selfcheck/lm-skill-selfcheck/scripts/run_example.py": "예시 리포트 실행을 끌고 간다",
    "4-selfcheck/lm-skill-selfcheck/scripts/ui_test.js": "산출물 브라우저 점검 (로컬 전용)",
    "5-pricing/README.md": "가격 예시를 어떻게 내는가 · 근거 문서가 어디 있는가",
}

# 폴더마다 "먼저 열 파일" · 화면이 기본으로 띄운다
ENTRY = {
    "1-onepager": "1-onepager/one-pager-guide.md",
    "2-skill": "2-skill/skill-authoring-guide.md",
    "3-flow": "3-flow/flow-diagram-prompt.md",
    "4-selfcheck": "4-selfcheck/lm-skill-selfcheck/SKILL.md",
    "5-pricing": "5-pricing/README.md",
}


def flat_name(rel: str) -> str:
    """미리보기 파일의 납작한 이름 · 경로의 구분자를 __ 로 바꾼다.

    폴더가 달라도 이름이 같은 파일이 있다(README.md 가 셋). 이름만 쓰면
    서로 덮어쓰므로 경로를 그대로 담는다.
    """
    return rel.replace("/", "__")


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opts = {}
    rest = sys.argv[1:]
    for i, a in enumerate(rest):
        if a.startswith("--") and i + 1 < len(rest):
            opts[a[2:]] = rest[i + 1]
    if not args:
        print("사용: build_kit_manifest.py <kit.zip> [--bundle DIR --docs DIR]",
              file=sys.stderr)
        return 2
    zp = Path(args[0])
    if not zp.exists():
        print(f"파일이 없습니다: {zp}", file=sys.stderr)
        return 1

    with zipfile.ZipFile(zp) as zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]

    root = zp.stem  # skill-proposal-kit
    groups: dict[str, dict] = {}
    loose: list[dict] = []

    # 미리보기 대상을 납작하게 뽑아 둘 곳
    bundle = Path(opts["bundle"]) if opts.get("bundle") else None
    docs = Path(opts["docs"]) if opts.get("docs") else None
    if docs:
        shutil.rmtree(docs, ignore_errors=True)
        docs.mkdir(parents=True, exist_ok=True)

    for i in sorted(infos, key=lambda x: x.filename):
        # zip 안은 skill-proposal-kit/… 으로 시작한다 · 그 앞을 벗긴다
        rel = i.filename.split("/", 1)[1] if "/" in i.filename else i.filename
        if not rel:
            continue
        top = rel.split("/", 1)[0]
        can_preview = rel.lower().endswith(".md")
        entry = {
            "path": rel,
            "name": rel.rsplit("/", 1)[-1],
            "size": i.file_size,
            # 화면이 그릴 수 있는 것만 미리보기를 연다
            "preview": can_preview,
            "note": NOTES.get(rel, ""),
        }
        if can_preview and bundle and docs:
            src = bundle / rel
            if src.exists():
                fn = flat_name(rel)
                shutil.copyfile(src, docs / fn)
                # 화면은 이 주소를 그대로 쓴다 · 경로로 이름을 지어내지 않는다
                entry["url"] = f"kit-docs/{fn}"
        if top in GROUPS:
            label, desc = GROUPS[top]
            g = groups.setdefault(top, {
                "key": top, "label": label, "desc": desc,
                "entry": ENTRY.get(top, ""), "files": [],
            })
            g["files"].append(entry)
        else:
            loose.append(entry)

    out = {
        "root": root,
        "zip": zp.name,
        "total_files": len(infos),
        "total_bytes": sum(i.file_size for i in infos),
        # 폴더 이름이 1- … 5- 로 시작하므로 정렬이 곧 작업 순서다
        "groups": [groups[k] for k in sorted(groups)],
        "loose": loose,
    }
    json.dump(out, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
