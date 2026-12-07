#!/usr/bin/env bash
# build-starter.sh · docs/ 와 템플릿을 묶어 dist/templates/skill-starter.zip 을 만든다.
#
# 왜 zip 하나인가:
#   어드민에서 한 번 내려받아 압축만 풀면 바로 스킬 개발을 시작할 수 있게 한다.
#   가이드·템플릿·공용 스크립트가 흩어져 있으면 받는 사람이 조립해야 한다.
#
# 왜 dist/ 가 아니라 dist/templates/ 인가:
#   어드민 sync 잡(sync_skills.py)은 dist/*.zip 을 전부 **스킬로 등록**한다.
#   dist/ 바로 아래 두면 스타터 키트가 스킬 카탈로그에 뜬다.
#   sync 는 dist/* · examples/* 만 sparse-checkout 하므로 한 단계 안쪽은 건드리지 않는다.
#
# 사용:
#   scripts/build-starter.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="$ROOT/dist/templates"
WORK="${TMPDIR:-/tmp}/skill-starter-$$"
KIT="$WORK/skill-starter"
trap 'rm -rf "$WORK"' EXIT

echo "▶ 구성"
mkdir -p "$KIT"/{templates,scripts}

# ── 가이드 ──
cp "$ROOT/docs/skill-authoring-guide.md" "$KIT/"
cp "$ROOT/docs/flow-diagram-prompt.md"   "$KIT/"
cp "$ROOT/docs/one-pager-guide.md"       "$KIT/"
cp "$ROOT/docs/brand-tokens.css"         "$KIT/"

# ── 템플릿 ──
cp "$ROOT/docs/templates/SKILL.md.saas.template" "$KIT/templates/"
cp "$ROOT/docs/templates/SKILL.md.daas.template" "$KIT/templates/"
cp "$ROOT/docs/templates/skill.yaml.template"    "$KIT/templates/"
cp "$ROOT/docs/templates/one-pager-template.md" "$KIT/templates/"

# ── 공용 스크립트 ──
#   SaaS 캐시는 search-context 판을 싣는다 (_core 판보다 새것이다).
#   serp 를 알고, 실패한 응답을 캐시에 넣지 않으며, 로그 3필드를 캐시 키에서 뺀다.
cp "$ROOT/skills/search-context/scripts/mcp_cache.py" "$KIT/scripts/"
cp "$ROOT/_core/LICENSE.txt" "$KIT/" 2>/dev/null || true

# ── 길잡이 ──
# 길잡이는 docs/ 에 둔다 — 훅이 docs/ 만 리뷰 대상으로 보고,
# DaaS 템플릿을 설명하는 표가 여기 들어 있다 (호출 경로가 아니라 설명이다).
cp "$ROOT/docs/starter-README.md" "$KIT/README.md"

echo "▶ 압축"
mkdir -p "$OUT"
rm -f "$OUT/skill-starter.zip"
( cd "$WORK" && zip -qr "$OUT/skill-starter.zip" skill-starter )

# ── 자가진단 스킬 · 따로 받아 ~/.claude/skills 에 넣는다 ──
#   스타터 키트에 섞지 않는다. 키트는 "스킬을 만드는 재료" 고, 이쪽은 설치해서
#   돌리는 **스킬 자체**다. 한 zip 에 담으면 어디에 풀어야 하는지 헷갈린다.
rm -rf "$WORK/lm-skill-selfcheck" "$OUT/lm-skill-selfcheck.zip"
cp -r "$ROOT/docs/selfcheck" "$WORK/lm-skill-selfcheck"
( cd "$WORK" && zip -qr "$OUT/lm-skill-selfcheck.zip" lm-skill-selfcheck )

# 가이드는 낱장으로도 내려받을 수 있게 둔다 (어드민에서 바로 링크)
cp "$ROOT/docs/skill-authoring-guide.md" "$OUT/"
cp "$ROOT/docs/flow-diagram-prompt.md"   "$OUT/"
cp "$ROOT/docs/one-pager-guide.md"       "$OUT/"
cp "$ROOT/docs/templates/one-pager-template.md" "$OUT/"
cp "$ROOT/docs/selfcheck/SKILL.md" "$OUT/selfcheck-SKILL.md"

# ── 합본 · 어드민에서 버튼 하나로 받는다 ──
#   낱개 zip 둘과 가이드 넉 장을 받는 사람이 조립하지 않게 한 벌로 묶는다.
#   **디렉터리로 용도를 나눈다** — 섞으면 어디에 풀어야 하는지 헷갈린다.
#     1-onepager/  2-skill/  3-flow/  4-selfcheck/  5-pricing/
#   본부장님 5문서 순서 그대로다. 받은 사람이 순서대로 열면 그게 작업 순서다.
echo "▶ 합본"
BUNDLE="$WORK/skill-proposal-kit"
rm -rf "$BUNDLE" "$OUT/skill-proposal-kit.zip"
mkdir -p "$BUNDLE"/{1-onepager,2-skill,3-flow,4-selfcheck,5-pricing}

cp "$ROOT/docs/one-pager-guide.md"              "$BUNDLE/1-onepager/"
cp "$ROOT/docs/templates/one-pager-template.md" "$BUNDLE/1-onepager/"

cp -r "$KIT/." "$BUNDLE/2-skill/"
# 다른 폴더가 주인인 것은 뺀다 — **같은 파일이 두 군데 있으면 어느 것이
# 정본인지 알 수 없다.** 고칠 때 한쪽만 고치게 된다.
rm -f "$BUNDLE/2-skill/one-pager-guide.md" \
      "$BUNDLE/2-skill/flow-diagram-prompt.md" \
      "$BUNDLE/2-skill/brand-tokens.css" \
      "$BUNDLE/2-skill/templates/one-pager-template.md"

cp "$ROOT/docs/flow-diagram-prompt.md" "$BUNDLE/3-flow/"
cp "$ROOT/docs/brand-tokens.css"       "$BUNDLE/3-flow/"

cp -r "$ROOT/docs/selfcheck" "$BUNDLE/4-selfcheck/lm-skill-selfcheck"

# 가격 설명은 자가진단 안(references/pricing.md)이 정본이다. 여기서는
# 어디를 보라고만 적는다 — 복사해 두면 둘이 갈라진다.
cat > "$BUNDLE/5-pricing/README.md" <<'KITMD'
# 가격 예시

가격 예시는 **자가진단이 만듭니다.** 따로 재지 않습니다 — 평가보고서와
같은 실행 기록에서 나오므로 숫자가 어긋나지 않습니다.

```bash
EVAL_DIR=<평가 폴더> python3 <자가진단>/scripts/make_price.py
# → <평가 폴더>/grading/가격예시.html
```

설정은 `cases.json` 의 `spec.pricing` 입니다. 쓰는 법과 **비용이 정해지는
방식의 근거**는 아래에 있습니다.

    ../4-selfcheck/lm-skill-selfcheck/references/pricing.md

한 줄로 말하면 — 리스닝마인드 과금은 **호출당 상수**라, 큰 카테고리의
비용을 알려고 큰 카테고리를 실제로 살 필요가 없습니다. 단가만 실측으로
확정하면 나머지는 산수입니다.
KITMD

cp "$ROOT/docs/kit-README.md" "$BUNDLE/README.md"
( cd "$WORK" && zip -qr "$OUT/skill-proposal-kit.zip" skill-proposal-kit )

# ── 꾸러미 설명 · 어드민이 목록과 미리보기를 그리는 데 쓴다 ──
#   화면이 zip 을 열지 않고도 "안에 무엇이 들었나" 를 그릴 수 있어야 한다.
#   preview=true 인 것만 미리보기 탭을 띄운다 (마크다운만 그릴 수 있다).
python3 "$ROOT/scripts/build_kit_manifest.py" "$OUT/skill-proposal-kit.zip" \
        --bundle "$BUNDLE" --docs "$OUT/kit-docs" \
        > "$OUT/skill-proposal-kit.json"

echo "✅ $OUT/skill-proposal-kit.zip · 낱개: skill-starter.zip · lm-skill-selfcheck.zip"
unzip -l "$OUT/skill-proposal-kit.zip" | tail -n +4 | head -30
