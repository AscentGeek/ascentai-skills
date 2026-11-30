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

echo "✅ $OUT/skill-starter.zip · $OUT/lm-skill-selfcheck.zip"
unzip -l "$OUT/skill-starter.zip" | tail -n +4 | head -20
