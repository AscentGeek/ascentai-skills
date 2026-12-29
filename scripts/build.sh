#!/usr/bin/env bash
# build.sh · _core + skills/<name> → dist/lm-<name>.zip
#
# 왜 빌드인가:
#   공통 코드(_core)와 스킬 코드를 합쳐 설치 가능한 zip 한 벌을 만든다.
#
# 스킬은 언어마다 나누지 않는다. 프롬프트는 영어 한 벌이고, 분석 대상 시장과
# 리포트 언어는 실행할 때 정한다(--gl / --lang). 그래서 라벨 3종(kr·jp·us)을
# 모두 싣고, 스킬 하나당 zip 하나만 나온다.
#
#   skills/ 폴더 수 = dist/ zip 수
#
# 사용:
#   scripts/build.sh                     # 전 스킬
#   scripts/build.sh queryfinder-report  # 한 스킬만
#
# 산출 zip 의 내부 구조는 기존과 동일하다 (스킬 루트 아래 _shared/ scripts/ references/).
# 구조를 바꾸면 설치된 스킬이 자기 파일을 못 찾으므로 여기서 원래 배치로 되돌려 놓는다.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CORE="$ROOT/_core"
SRC="$ROOT/skills"
OUT="$ROOT/dist"

# 리포트를 쓸 수 있는 언어 (라벨이 있는 언어) · 시장(gl)과 별개다
REPORT_LANGS="kr jp us"

ONLY_SKILL="${1:-}"

# 작명 규약 · lm-<스킬명> · 언어 코드는 붙지 않는다 (DaaS 판이 -daas 를 단다)
zip_name() { echo "lm-$1"; }

# skill.yaml 에서 값 하나 읽기 (외부 의존 없이)
yval() { sed -n "s/^$2: *//p" "$1" | head -1 | tr -d '"'; }

build_one() {
  local name="$1"
  local sdir="$SRC/$name"

  local skill_name; skill_name="$(zip_name "$name")"
  local version;    version="$(yval "$sdir/skill.yaml" version)"
  local vendor;     vendor="$(yval "$sdir/skill.yaml" vendor_chart)"

  local standalone; standalone="$(yval "$sdir/skill.yaml" standalone)"

  local stage; stage="$(mktemp -d)"
  local d="$stage/$skill_name"

  # ── 형제 스킬을 통째로 품는 스킬 (bundles) ───────────────────────
  #
  #   기존 스킬 여럿을 묶어 한 페이지로 답하는 통합 스킬이 쓴다 (search-flow ·
  #   cep-analysis). 그런 스킬은 형제 스킬을 **그 스킬의 zip
  #   과 같은 배치 그대로** borrowed/<스킬>/ 아래에 싣는다 — 절차 문서가 부르는 경로
  #   ({SKILL_DIR}/_shared/render/… · $SKILL_DIR/scripts/…)가 SKILL_DIR 만 바꾸면
  #   그대로 맞는다. borrows 와 다른 점 · borrows 는 코드만 한 폴더에 섞어 넣어
  #   render_report.py 처럼 이름이 같은 파일을 둘 이상 못 싣는다.
  #
  #   형제의 SKILL.md 는 GUIDE.md 로 이름을 바꾸고 frontmatter 를 뗀다 — zip 안에
  #   SKILL.md 가 둘이면 호스트가 스킬을 둘로 읽는다. 플레이스홀더에는 **품는 스킬**의
  #   이름·버전이 박힌다 (사용량이 들어온 스킬 이름으로 잡히게).
  #   형제 스킬은 고치지 않는다 · 그 스킬의 zip 도 달라지지 않는다.
  local bundles; bundles="$(sed -n 's/^bundles: *\[\(.*\)\]/\1/p' "$sdir/skill.yaml" | tr -d ' ' | tr ',' ' ')"
  if [[ -n "$bundles" ]]; then
    mkdir -p "$d/borrowed"
    cp "$CORE/LICENSE.txt"             "$d/LICENSE.txt"
    cp "$sdir/SKILL.md"                "$d/SKILL.md"
    if compgen -G "$sdir/references/*.md" >/dev/null; then
      mkdir -p "$d/references"; cp "$sdir"/references/*.md "$d/references/"
    fi
    # 품는 스킬의 고유 코드 · 기존 페이지에 얹을 것만 만든다 (있을 때만)
    if compgen -G "$sdir/scripts/*.py" >/dev/null; then
      mkdir -p "$d/scripts"; cp "$sdir"/scripts/*.py "$d/scripts/"
    fi
    # 품는 스킬들이 함께 쓰는 도구 (요약 상자 · 답의 숫자 채우기 · 비용 합계) · 복제하지 않고 _core 에서 싣는다
    mkdir -p "$d/scripts"; cp "$CORE/bundle/pagekit.py" "$d/scripts/pagekit.py"
    if compgen -G "$sdir/labels/*.json" >/dev/null; then
      mkdir -p "$d/labels"; cp "$sdir"/labels/*.json "$d/labels/"
      local brl
      for brl in $REPORT_LANGS; do
        ls "$d/labels/"*."$brl".json >/dev/null 2>&1 \
          || { echo "  ✗ $name · $brl 라벨 없음" >&2; rm -rf "$stage"; return 1; }
      done
    fi
    local bn bd f
    for bn in $bundles; do
      [[ -f "$SRC/$bn/skill.yaml" ]] || { echo "  ✗ $name · bundles 대상 없음: $bn" >&2; rm -rf "$stage"; return 1; }
      bd="$d/borrowed/$bn"
      STAGE_ONLY_TO="$bd" build_one "$bn" || { rm -rf "$stage"; return 1; }
      # 첫 줄에 버전을 남긴다 · 형제 스크립트 중에 제 SKILL.md 에서 버전을 읽는 것이 있다
      # (context-comparison 의 call_log.py). 실린 사본에서만 읽는 파일 이름을 GUIDE.md 로 바꾼다.
      { echo "version: \"$version\""; echo
        echo "> **Bundled copy inside $skill_name.** This guide is followed only for the steps $skill_name's own"
        echo "> SKILL.md and references/workflow.md point to. **Where this guide differs from them, they win** —"
        echo "> what to ask the user, when to state cost and wait, how a response is saved, what to do when a call fails."
        echo "> \`SKILL_DIR\` in this guide means this folder (\`borrowed/$bn\`); do not run the \"Discover SKILL_DIR\""
        echo "> snippet below — it looks for a separately installed skill."
        echo
        awk 'NR==1 && /^---$/ {fm=1; next} fm && /^---$/ {fm=0; next} !fm {print}' "$bd/SKILL.md"; } > "$bd/GUIDE.md"
      rm -f "$bd/SKILL.md" "$bd/LICENSE.txt"
      # 무엇을 어느 버전에서 실었고 빌드가 어디를 바꿨는지 남긴다 (원본과 대조할 수 있게)
      { echo "lm-$bn  원본 버전 $(sed -n 's/^version: *//p' "$SRC/$bn/skill.yaml" | tr -d '"'"'"'"')"
        echo "  · SKILL.md → GUIDE.md (frontmatter 를 떼고 첫 줄에 이 스킬의 버전을 적음 · 그 아래 \"묶인 사본 · 다르면 묶은 스킬의 문서가 우선\" 안내 6줄을 넣음)"
        echo "  · LICENSE.txt 는 뺌 (이 스킬의 것 하나만 싣는다)"
        echo "  · skill_desc 의 이름 · 버전은 $skill_name $version 으로 적음 (호출을 부른 스킬 기준)"
        echo "  · 스크립트가 읽는 \"SKILL.md\" 를 \"GUIDE.md\" 로 바꿈"
        echo "  · 그 밖의 파일은 원본 빌드와 같다"; echo; } >> "$d/borrowed/BUNDLED.txt"
      while IFS= read -r f; do
        sed -e 's/"SKILL\.md"/"GUIDE.md"/g' "$f" > "$f.tmp" && mv "$f.tmp" "$f"
      done < <(grep -l '"SKILL\.md"' "$bd"/scripts/*.py 2>/dev/null)
      while IFS= read -r f; do
        sed -e "s/__SKILL_NAME__/$skill_name/g" -e "s/__SKILL_VERSION__/$version/g" "$f" > "$f.tmp" && mv "$f.tmp" "$f"
      done < <(grep -rl "__SKILL_NAME__\|__SKILL_VERSION__" "$bd" 2>/dev/null)
    done
    build_finish "$d" "$stage" "$name" "$skill_name" "$version"
    return $?
  fi

  # ── standalone 스킬 · 공용 렌더러를 쓰지 않는다 ──────────────────
  #
  #   산출물이 정적 리포트가 아닌 스킬이 있다 (대화형 경로 맵 등). 그런 스킬은
  #   _core/render 의 조립 방식과 맞지 않아 자기 scripts/ 안에서 렌더한다.
  #   _shared 를 억지로 넣으면 쓰지 않는 코드·스타일이 배포물에 섞이고,
  #   라벨 검증(_shared/labels)에서 빌드가 멈춘다.
  #
  #   디자인은 토큰 수준에서 맞춘다 — 공용 CSS 를 싣는 대신 스킬이 같은 색·
  #   폰트·헤더 카드 값을 제 스타일에 적는다.
  if [[ "$standalone" == "true" ]]; then
    mkdir -p "$d"/{scripts,references}
    cp "$CORE/LICENSE.txt"             "$d/LICENSE.txt"
    cp "$sdir"/scripts/*.py            "$d/scripts/"
    # 렌더러가 실행 중에 읽는 자산 (CSS · JS · 라벨 JSON).
    #
    #   search-context 는 이것들을 렌더러에 인라인해 뒀지만, 파일로 두는 스킬도
    #   있다 (page.js 가 5만 줄이면 파이썬 문자열에 넣을 수 없다).
    #   `*.py` 만 복사하면 **zip 에서 조용히 빠져 리포트가 안 만들어진다.**
    #   실제로 search-cluster 에서 129KB 가 빠질 뻔했다.
    cp "$sdir"/scripts/*.css           "$d/scripts/" 2>/dev/null || true
    cp "$sdir"/scripts/*.js            "$d/scripts/" 2>/dev/null || true
    cp "$sdir"/scripts/*.json          "$d/scripts/" 2>/dev/null || true
    # scripts/ 아래 한 단계 더 들어간 자산 폴더 · 폴더째 싣는다.
    #
    #   product-positioning 은 CSS 를 scripts/styles/ 에, product-concept 은 템플릿을
    #   scripts/templates/ 에 두고 렌더러가 `ROOT/"styles"` · `ROOT/"templates"` 로 읽는다.
    #   위의 `scripts/*.css` 는 한 단계만 보므로 이 경로를 못 잡는다 —
    #   빠지면 zip 에서 조용히 사라져 렌더가 죽는다 (실제로 두 스킬 다 빠졌다).
    for sub in styles templates; do
      [[ -d "$sdir/scripts/$sub" ]] && cp -R "$sdir/scripts/$sub" "$d/scripts/$sub"
    done
    cp "$sdir/SKILL.md"                "$d/SKILL.md"
    cp "$sdir"/references/*.md         "$d/references/" 2>/dev/null || true
    # 참조용 JSON (예시 taxonomy 등) · 있으면 references/ 에 그대로 싣는다
    cp "$sdir"/references/*.json       "$d/references/" 2>/dev/null || true

    # scripts/ 밖에 자산을 두는 스킬 · 폴더째 싣는다.
    #
    #   brand-strategy 는 CSS 를 assets/ 에, 설정·전략 예시를 examples/ 에 두고
    #   렌더러가 `__file__/../assets` 로 읽는다. 아래 자산 검사는 `HERE / "..."`
    #   꼴만 보므로 이 경로는 못 잡는다 — 빠지면 CSS 없이 렌더가 죽는다.
    for extra in assets examples; do
      [[ -d "$sdir/$extra" ]] && cp -R "$sdir/$extra" "$d/$extra"
    done

    # standalone 스킬은 보통 라벨을 렌더러에 인라인하지만, labels/ 를 둔 스킬도 있다
    # (엑셀 시트 문구처럼 키가 많아 코드에 넣기 어려운 경우). 있으면 싣고, 비표준
    # 렌더러가 제 경로로 읽으므로 _shared 가 아니라 labels/ 그대로 둔다.
    if compgen -G "$sdir/labels/*.json" >/dev/null; then
      mkdir -p "$d/labels"
      cp "$sdir"/labels/*.json         "$d/labels/"
      # 이름은 두 가지를 받는다 · `<슬러그>.<언어>.json` 과 `<언어>.json`.
      #   렌더러가 제 경로로 읽으므로 이름을 맞추라고 강요하면 스킬 코드를 고쳐야 한다
      #   (brand-strategy 의 i18n.py 는 `labels/<lang>.json` 을 읽는다).
      for rl in $REPORT_LANGS; do
        ls "$d/labels/"*."$rl".json >/dev/null 2>&1 || [[ -f "$d/labels/$rl.json" ]] \
          || { echo "  ✗ $name · $rl 라벨 없음" >&2; rm -rf "$stage"; return 1; }
      done
    fi

    # 렌더러가 읽는 파일이 실제로 실렸는지 본다.
    #
    #   복사 규칙을 늘려도 새 확장자가 생기면 또 조용히 빠진다. 그래서 규칙이
    #   아니라 **결과**를 본다 — scripts 안의 .py 가 `HERE / "..."` 로 여는
    #   파일 이름을 모아, 실린 것과 대조한다. 빠지면 빌드를 멈춘다.
    local missing; missing=""
    while IFS= read -r asset; do
      [[ -z "$asset" ]] && continue
      [[ -f "$d/scripts/$asset" ]] || missing="$missing $asset"
    done < <(grep -hoE 'HERE */ *"[^"]+\.(css|js|json|txt|html)"' "$sdir"/scripts/*.py 2>/dev/null \
             | sed 's/.*"\(.*\)"/\1/' | sort -u)
    if [[ -n "$missing" ]]; then
      echo "  ✗ $name · 렌더러가 읽는 파일이 zip 에 없음:$missing" >&2
      rm -rf "$stage"; return 1
    fi

    build_finish "$d" "$stage" "$name" "$skill_name" "$version"
    return $?
  fi

  mkdir -p "$d"/{_shared/{render,styles,templates,labels},scripts,references}

  # ── 공통 코드 (_core) ──
  cp "$CORE"/styles/*.css              "$d/_shared/styles/"
  cp "$CORE"/render/*.py               "$d/_shared/render/"
  cp "$CORE"/scripts/*.py              "$d/scripts/"

  # ── 형제 스킬에서 빌려오는 코드 (borrows) ──
  #   total-report 처럼 다른 리포트를 통째로 품는 스킬은 그 코드를 복제하지 않는다.
  #   먼저 빌려온 뒤 자기 파일로 덮어써야 고유 render_report.py 가 살아남는다.
  local borrows; borrows="$(sed -n 's/^borrows: *\[\(.*\)\]/\1/p' "$sdir/skill.yaml" | tr -d ' ' | tr ',' ' ')"
  local bname
  for bname in $borrows; do
    [[ -d "$SRC/$bname" ]] || { echo "  ✗ $name · borrows 대상 없음: $bname" >&2; rm -rf "$stage"; return 1; }
    find "$SRC/$bname/render" -name '*.py' \
         ! -name render_report.py ! -name style_order.py \
         -exec cp {} "$d/_shared/render/" \;
    cp "$SRC/$bname"/templates/*        "$d/_shared/templates/"
    cp "$SRC/$bname"/styles/*.css       "$d/_shared/styles/" 2>/dev/null || true
    cp "$SRC/$bname"/labels/*.json      "$d/_shared/labels/"
    cp "$SRC/$bname"/references/*.md     "$d/references/"
  done

  # ── 스킬 전용 ──
  cp "$sdir"/render/*.py               "$d/_shared/render/"
  cp "$sdir"/styles/*.css              "$d/_shared/styles/" 2>/dev/null || true
  cp "$sdir"/templates/*               "$d/_shared/templates/"
  [[ "$vendor" == "true" ]] && { mkdir -p "$d/_shared/vendor"; cp "$sdir"/vendor/* "$d/_shared/vendor/"; }
  # prompts/ 는 zip 에 넣지 않는다 — DaaS 운영 프롬프트를 무수정으로 뜬 사본이라
  # 실행에 쓰이지 않고, 대조는 저장소를 보는 유지보수자만 한다 (고객 배포물 제외).
  cp "$CORE/LICENSE.txt"               "$d/LICENSE.txt"

  # ── 문서 · 라벨 ──
  cp "$sdir/SKILL.md"                  "$d/SKILL.md"
  cp "$sdir"/references/*.md           "$d/references/" 2>/dev/null || true
  # 라벨은 리포트 언어(kr·jp·us)마다 한 벌씩 있고 전부 싣는다 — 실행 시 --lang
  # 으로 고른다. 빠진 언어가 있으면 그 언어로 렌더할 때 파일을 못 찾아 죽는다.
  cp "$sdir"/labels/*.json             "$d/_shared/labels/"
  for rl in $REPORT_LANGS; do
    ls "$d/_shared/labels/"*."$rl".json >/dev/null 2>&1 \
      || { echo "  ✗ $name · $rl 라벨 없음" >&2; rm -rf "$stage"; return 1; }
  done


  build_finish "$d" "$stage" "$name" "$skill_name" "$version"
}

# 공통 마무리 · frontmatter 주입 → 플레이스홀더 치환 → zip
# standalone 여부와 무관하게 같은 규약을 적용한다.
build_finish() {
  local d="$1" stage="$2" name="$3" skill_name="$4" version="$5"
  # 다른 스킬에 통째로 실릴 때 (bundles) · 조립한 폴더만 넘기고 끝낸다.
  # 이름·버전은 품는 스킬이 박으므로 여기서는 플레이스홀더를 건드리지 않는다.
  if [[ -n "${STAGE_ONLY_TO:-}" ]]; then
    mv "$d" "$STAGE_ONLY_TO"; rm -rf "$stage"; return 0
  fi
  # ── frontmatter 주입 · version · service_type · locale ──
  #   admin 은 SKILL.md 의 metadata.version 을 읽어 카탈로그에 기록한다.
  #   버전의 출처는 skill.yaml 하나로 두고 빌드가 여기에 박는다 —
  #   소스 SKILL.md 에는 version 을 적지 않는다.
  #
  #   service_type · locale 도 admin 이 목록을 갈라 보는 값이다. 이름에서 추론하게
  #   두면 작명 규칙이 바뀔 때 admin 파싱도 같이 깨지므로 여기서 박는다.
  #   이 리포는 SaaS 판 전용이라 service_type 은 항상 saas.
  #   locale 은 "스킬 자체가 쓰인 언어" 다 — 프롬프트가 영어이므로 us 로 고정이며,
  #   리포트 언어와는 무관하다 (그건 실행 시 --lang 으로 정한다).
  awk -v ver="$version" '
    /^metadata:/ { inmeta = 1 }
    /^---$/ && inmeta { inmeta = 0 }
    inmeta && /^  version:/ { next }          # 소스에 남아 있으면 버린다
    { print }
    /^metadata:/ && !done {
      print "  version: \"" ver "\""
      print "  service_type: saas"
      print "  locale: us"
      done = 1
    }
  ' "$d/SKILL.md" > "$d/SKILL.md.tmp" && mv "$d/SKILL.md.tmp" "$d/SKILL.md"

  # ── skill_desc 플레이스홀더 주입 · MCP 호출 예시의 스킬 이름·버전 ──
  #   MCP 서버가 skill_desc 로 "어느 스킬·버전이 부른 호출인지" 를 기록한다.
  #   문서에는 __SKILL_NAME__ · __SKILL_VERSION__ 만 적고 값은 여기서 박는다 —
  #   버전을 사람이 두 곳에 적지 않게 하려는 것이다 (출처는 skill.yaml).
  #   남은 플레이스홀더가 있으면 admin 에 그대로 기록되므로 빌드를 멈춘다.
  local md
  # scripts/*.py 도 본다 — standalone 스킬은 렌더러가 제 버전을 찍는다
  for md in "$d/SKILL.md" "$d"/references/*.md "$d"/scripts/*.py; do
    [[ -f "$md" ]] || continue
    sed -e "s/__SKILL_NAME__/$skill_name/g" -e "s/__SKILL_VERSION__/$version/g" "$md" > "$md.tmp" \
      && mv "$md.tmp" "$md"
  done
  if grep -rl "__SKILL_NAME__\|__SKILL_VERSION__" "$d" >/dev/null 2>&1; then
    echo "  ✗ $name · 플레이스홀더 남음: $(grep -rl "__SKILL_NAME__\|__SKILL_VERSION__" "$d" | sed "s|$d/||" | tr '\n' ' ')" >&2
    rm -rf "$stage"; return 1
  fi

  # ── zip ──
  mkdir -p "$OUT"
  rm -f "$OUT/$skill_name.zip"
  (cd "$stage" && zip -qr "$OUT/$skill_name.zip" "$skill_name" \
      -x "*.pyc" -x "**/__pycache__/**" -x "*.DS_Store")
  rm -rf "$stage"

  echo "  ✓ $skill_name.zip  v$version  ($(unzip -Z1 "$OUT/$skill_name.zip" | wc -l | tr -d ' ')파일)"
}

echo "▶ 빌드"
for sdir in "$SRC"/*/; do
  name="$(basename "$sdir")"
  [[ -n "$ONLY_SKILL" && "$name" != "$ONLY_SKILL" ]] && continue
  [[ -f "$sdir/skill.yaml" ]] || { echo "  · $name · skill.yaml 없음 · 건너뜀"; continue; }

  build_one "$name"
done
echo "▶ 완료 · $OUT"
