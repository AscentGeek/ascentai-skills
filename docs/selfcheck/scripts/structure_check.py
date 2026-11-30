"""스킬 구조 검사 · 모델을 쓰지 않는 결정적 채점.

**어드민(manage-api)의 app/service/skill_structure.py 를 그대로 옮긴 것이다.**
규칙·가중치·정규식을 하나라도 고치면 어드민 점수와 달라진다 — 이 스킬의 값어치는
"검수 전에 같은 점수를 미리 본다" 는 데 있으므로 손대지 않는다.

원본 주석:
스킬 구조 검사 · 모델을 쓰지 않는 결정적 채점 (Google 의 code-based metric 에 해당).

올라온 zip 의 SKILL.md 만 읽어 규칙을 센다. 같은 파일이면 언제 돌려도 같은 점수가 나오고,
비용도 들지 않는다. 그래서 평가 버튼을 누르기 전에도 미리 돌려 둘 수 있다.

원본(ascent-skill-admin)에서 그대로 가져왔다. 입력만 파일 경로 → bytes 로 바꿨다 —
여기서는 저장소(skill_storage)가 바이트를 돌려주고, GCS 로 옮겨도 그대로 쓰기 위해서다.
규칙·가중치·정규식은 손대지 않는다. 바꾸면 과거 회차 점수가 소급해 달라진다.
"""
import io
import re
import zipfile
from typing import Any, Union

# (키, 설명, 가중 · 합 12)
RULES = (
    ("frontmatter", "SKILL.md 앞머리에 name·description 이 있다", 2),
    ("description_len", "description 이 발동 조건을 적을 만큼 충분하다 (80자 이상)", 2),
    ("version", "metadata.version 이 적혀 있다", 1),
    ("author", "metadata.author 가 적혀 있다", 1),
    ("sections", "실행 절차와 입력·출력 설명이 있다", 2),
    ("failure", "정보가 부족하거나 범위를 벗어난 요청의 처리 규칙이 있다", 2),
    ("evidence", "데이터에 없는 사실·수치를 지어내지 않는 규칙이 있다", 2),
)

# evidence 만 zip 안의 마크다운 전체를 본다.
#
# 운영 리포트 스킬 3종은 이 규칙을 SKILL.md 가 아니라 references/*.md 에 적어 둔다
# (실측 · clusterfinder references/cluster-landscape.md:143, pathfinder :138, queryfinder :131).
# SKILL.md 만 보면 전부 미달로 찍힌다. 나머지 항목은 SKILL.md 의 속성이라 범위를 넓히지
# 않는다 — 넓히면 과거 회차 점수가 소급해 달라진다.
_MD_BUDGET = 400_000   # 합산 상한 · references 가 큰 스킬도 있다

_FM = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)
_TOTAL = sum(weight for _k, _d, weight in RULES)


def _read_skill_md(data: bytes) -> tuple:
    """zip 안의 SKILL.md 본문과 경로 · 없으면 빈 문자열."""
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = [n for n in zf.namelist() if n.endswith("SKILL.md")]
        if not names:
            return "", ""
        # 가장 얕은 곳의 SKILL.md 가 스킬 본체다
        name = min(names, key=lambda n: n.count("/"))
        return zf.read(name).decode("utf-8", "replace"), name


def _read_all_markdown(data: bytes) -> str:
    """zip 안 모든 .md 를 이어 붙인다 · 상한까지만 읽는다."""
    out: list = []
    size = 0
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        for name in sorted(zf.namelist()):
            if not name.lower().endswith(".md"):
                continue
            chunk = zf.read(name).decode("utf-8", "replace")
            out.append(chunk[: max(0, _MD_BUDGET - size)])
            size += len(chunk)
            if size >= _MD_BUDGET:
                break
    return "\n".join(out)


def check_structure(data: bytes) -> dict:
    """구조 점수(1~5)와 항목별 통과 여부."""
    try:
        text, md_path = _read_skill_md(data)
    except (zipfile.BadZipFile, OSError) as exc:
        return {
            "score": 1, "skill_md": "", "earned": 0, "total": _TOTAL,
            "items": [], "error": f"zip 을 열 수 없습니다: {exc}",
        }

    if not text:
        return {
            "score": 1, "skill_md": "", "earned": 0, "total": _TOTAL, "items": [],
            "error": "zip 안에 SKILL.md 가 없습니다",
        }

    try:
        all_md = _read_all_markdown(data)
    except (zipfile.BadZipFile, OSError):
        all_md = text

    m = _FM.search(text)
    front = m.group(1) if m else ""
    body = text[m.end():] if m else text
    desc = re.search(r"description:\s*(.+?)(?=\n[a-z_-]+:|\Z)", front, re.S)
    desc_text = (desc.group(1).strip() if desc else "")

    # 스킬은 한국어판·영문판·일본어판이 섞여 있다 (SaaS 는 국가별로 언어가 다르다).
    # 한쪽 표현만 보면 다른 언어로 쓴 스킬이 이유 없이 깎인다 — 세 언어를 함께 본다.
    #
    # 일본어를 뒤늦게 넣었다. 일본팀 요청으로 만든 스킬이 일본어로 올라오면서
    # 세 항목(sections·failure·evidence)이 전부 미달로 찍혔다 — 내용은 다 있는데
    # 표현만 일본어였다 (실측 2026-11-25 · lm-search-keyword-dataset · 구조 2/5).
    # 한자가 겹치는 「入力」「出力」조차 한글 "입력" 만 찾아 놓쳤다.
    section_words = (
        r"실행|절차|사용법|사용\s*법|입력|출력|"
        r"手順|使い方|入力|出力|前提条件|実行|原則|"
        r"Execution|Usage|How\s+to|Steps?|Instructions?|Workflow|Inputs?|Outputs?|Prerequisites"
    )
    # 운영 3종이 쓰는 문구를 그대로 받는다 ("데이터 근거만" · "수치 단정 회피" · 영문판의
    # "Evidence only" · "No numeric claims"). 날조 금지와 수치 단정 금지 중 하나면 통과로 본다 —
    # 수치를 코드가 렌더링하지 않는 스킬에도 앞쪽 규칙은 요구할 수 있다.
    evidence_words = (
        r"지어내지|지어내면|지어내기\s*금지|수치\s*단정|데이터\s*근거만|추정하지\s*마|"
        # 일본어 · 「データを作らない」(데이터를 만들지 않는다) 가 가장 흔하다.
        # 「確信がなければ入れない」(확신 없으면 넣지 않는다) 도 같은 뜻으로 쓴다.
        r"作らない|捏造|でっち上げ|推測しない|確信がなければ|データにない|"
        r"never\s+invent|do\s+not\s+invent|do\s+not\s+fabricate|evidence\s+only|"
        r"no\s+numeric\s+claims|not\s+in\s+the\s+csv"
    )
    failure_words = (
        r"중단|거절|안내|실패|부족|범위를\s*벗어|없으면|못\s*받으면|"
        # 일본어 · 「なければ … 止まる」(없으면 멈춘다) 꼴이 가장 흔하다.
        r"止まる|中断|断る|拒否|足りない|不足|範囲外|なければ|ない場合|できない|"
        r"If\s+(the\s+)?(user|key|input|value)?[^.\n]{0,40}(missing|absent|unavailable|not\s+provided)|"
        r"ask\s+the\s+user|do\s+not\s+proceed|stop\s+and|fall\s*back|refuse|out\s+of\s+scope"
    )

    passed = {
        "frontmatter": bool(re.search(r"^name:", front, re.M)) and bool(desc_text),
        "description_len": len(desc_text) >= 80,
        "version": bool(re.search(r"version:\s*\S+", front)),
        "author": bool(re.search(r"author:\s*\S+", front)),
        "sections": bool(re.search(rf"^##+\s*.*({section_words})", body, re.M | re.I)),
        "failure": bool(re.search(failure_words, body, re.I)),
        "evidence": bool(re.search(evidence_words, all_md, re.I)),
    }

    earned = sum(weight for key, _desc, weight in RULES if passed[key])
    total = _TOTAL
    # 12점 만점을 1~5 로 · 전부 틀려도 0점은 주지 않는다 (지표 눈금이 1부터다)
    score = max(1, round(earned / total * 4) + 1)

    return {
        "score": score,
        "skill_md": md_path,
        "earned": earned,
        "total": total,
        "items": [
            {"key": key, "label": desc_text_, "weight": weight, "passed": passed[key]}
            for key, desc_text_, weight in RULES
        ],
        "error": "",
    }

