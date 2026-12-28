#!/usr/bin/env bash
# build_kr.sh · dist/lm-search-volume-tracker.zip → dist/lm-search-volume-tracker-kr.zip
#
# 같은 스킬의 한국어판이다. 스크립트·metrics.json 은 영문판 zip 과 바이트까지 같고,
# SKILL.md 와 references/*.md 만 kr/ 의 한국어 문서로 바꾼다. 스킬 이름(name)·skill_desc 는 영문판과 같다 —
# 같은 스킬을 한국어로 읽는 판이지 다른 스킬이 아니다.
#
#   scripts/build.sh search-volume-tracker && skills/search-volume-tracker/tests/build_kr.sh
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL="$(cd "$HERE/.." && pwd)"
ROOT="$(cd "$SKILL/../.." && pwd)"
NAME="lm-search-volume-tracker"
SRC_ZIP="$ROOT/dist/$NAME.zip"
OUT_ZIP="$ROOT/dist/$NAME-kr.zip"
[[ -f "$SRC_ZIP" ]] || { echo "✗ $SRC_ZIP 없음 · scripts/build.sh search-volume-tracker 먼저" >&2; exit 1; }

version="$(sed -n 's/^version: *//p' "$SKILL/skill.yaml" | head -1 | tr -d '"')"
stage="$(mktemp -d)"; trap 'rm -rf "$stage"' EXIT
(cd "$stage" && unzip -q "$SRC_ZIP")
d="$stage/$NAME"
rm -f "$d"/references/*.md
cp "$SKILL/kr/references/"*.md "$d/references/"
# frontmatter 주입은 build.sh 와 같은 규칙 (version · service_type · locale)
awk -v ver="$version" '
  /^metadata:/ { inmeta = 1 }
  /^---$/ && inmeta { inmeta = 0 }
  inmeta && /^  version:/ { next }
  { print }
  /^metadata:/ && !done {
    print "  version: \"" ver "\""
    print "  service_type: saas"
    print "  locale: kr"
    done = 1
  }
' "$SKILL/kr/SKILL.md" > "$d/SKILL.md"
for md in "$d/SKILL.md" "$d"/references/*.md; do
  sed -e "s/__SKILL_NAME__/$NAME/g" -e "s/__SKILL_VERSION__/$version/g" "$md" > "$md.tmp" && mv "$md.tmp" "$md"
done
if grep -rl "__SKILL_NAME__\|__SKILL_VERSION__" "$d" >/dev/null 2>&1; then
  echo "✗ 플레이스홀더 남음" >&2; exit 1
fi
rm -f "$OUT_ZIP"
(cd "$stage" && zip -qr "$OUT_ZIP" "$NAME" -x "*.pyc" -x "**/__pycache__/**" -x "*.DS_Store")
echo "  ✓ $NAME-kr.zip  v$version  ($(unzip -Z1 "$OUT_ZIP" | wc -l | tr -d ' ')파일)"
