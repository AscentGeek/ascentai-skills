#!/usr/bin/env python3
"""예약 지시문 틀 검사 — references/schedule-prompt-template.md 가 «스스로 완결된 실행 지시문»을 만들 수 있는지 본다.

왜: ChatGPT 예약은 클라우드에서 돌아 설치한 스킬을 쓰지 못한다(v0.1.3). 지시문에 저장 위치·비용·파일 규칙·
기준월 판단·계산 규칙이 빠지면 스킬 없는 환경에서 실패하거나 기존 파일을 덮는다. 틀을 고치다 한 줄이라도 빠지면 여기서 잡는다.

검사: ① 필수 자리(`{{…}}`)가 다 있다 ② 필수 규칙 문구가 다 있다 ③ 봄나물 예시로 채우면 남는 자리가 없고
2,400자 이하다 ④ SKILL.md가 틀을 가리킨다 ⑤ snapshot 열이 build_table.py CORE_COLS(표 규격 svt-table/v2)와 같다. MCP 호출 없음.

    python3 tests/selftest_schedule.py [-v]     # 채운 예시를 찍으려면 -v
"""
import pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
# lm-search-volume-tracker: 영문판(배포 zip)과 한국어판(-kr zip) 두 틀을 같은 규칙으로 검사한다.
TPL = ROOT / "kr" / "references" / "schedule-prompt-template.md"
SKILL = ROOT / "kr" / "SKILL.md"
LIMIT = 2400  # 목표 2,000자 안팎. 플랫폼 실제 한도는 미확인 [가정]

SLOTS = ["등록 이름", "시장", "gl", "엔진", "폴더 URL", "폴더 ID", "최초 키워드", "키워드 수",
         "최초 기준월", "전체 호출 수", "전체 크레딧", "합계 크레딧", "실행 주기", "월간 크레딧"]
# (이름, 틀에 꼭 있어야 하는 문구)
RULES = [
    ("스킬 없이 실행", "이 지시문만으로 실행"),
    ("저장 위치 한 곳", "이곳 한 곳만"),
    ("최신 등록 목록 사용", "최신 등록 목록을 쓴다"),
    ("기준월 확인 비용", "기준월 확인 1회 약 2크레딧"),
    ("범위 초과 전 확인", "넘기 전에는 멈추고"),
    ("새 파일만", "새 파일만 쓴다"),
    ("수정·삭제·이름변경 금지", "수정·삭제·이름변경"),
    ("CSV 변환 막기", "disableConversionToGoogleType true"),
    ("watchlist 최신본", "watchlist_YYYYMMDD-HHMM.csv"),
    ("snapshot 이름", "snapshot_YYYY-MM"),
    ("changes 이름", "changes_YYYY-MM"),
    ("같은 달 _rN", "_r2"),
    ("run_log 이름", "run_log_YYYYMMDD-HHMM.csv"),
    ("run_log 같은 분 _N", "같은 분이면 _2"),
    ("run_log 열", "run_at,name,step,result,prev_ref_month,ref_month,calls,credits,note"),
    ("같은 이름 여러 개", "modifiedTime이 가장 늦은"),
    ("새 달 없음", "\"새 달 없음\" 한 줄만"),
    ("마지막 달 제외 기본", "마지막 달(기준월)을 뺀 최근 3개월"),
    ("기저 게이트 3,000", "3,000 미만이면 변화값을 비우고"),
    ("nv_code 결측", "nv_code=1인 달은 결측"),
    ("결측 0 합산 금지", "0으로 더하지 않고"),
    ("구글·네이버 분리", "gg·nv 따로"),
    ("미반환은 0 아님", "0이 아니라 미반환"),
    ("실패 시 스냅샷 없음", "snapshot을 만들지 않고"),
    ("라벨 실제 데이터", "[실제 데이터]"),
    ("라벨 데이터 공백", "[데이터 공백]"),
    ("결과 요약", "결과 요약(3~5줄)"),
    # v0.2.0
    ("표 규격 판", "svt-table/v2"),
    ("시장 고정", "바꾸지 않음"),
    ("설정 파일", "settings_YYYYMMDD-HHMM.csv"),
    ("월간 비용", "월 약"),
    ("부분합 금지", "부분합 금지"),
    ("공통 기준월 확인", "모든 행이 가진 마지막 달"),
    ("변화 임계값", "변화 작음"),
    ("미반환 연속", "미반환 지속(연속 2회 이상)"),
    ("평균", "avg_12m=÷12"),
]
EXAMPLE = {
    "등록 이름": "봄나물 검색량", "시장": "한국", "gl": "kr", "엔진": "구글·네이버",
    "폴더 URL": "https://drive.google.com/drive/folders/1AbCdEfGhIjKlMnOpQrStUvWxYz012345",
    "폴더 ID": "1AbCdEfGhIjKlMnOpQrStUvWxYz012345",
    "최초 키워드": "냉이, 달래, 봄동, 참두릅, 취나물 외 4개", "키워드 수": "9", "최초 기준월": "2026-11",
    "전체 호출 수": "1", "전체 크레딧": "2", "합계 크레딧": "4", "실행 주기": "주 1회(월 4회 확인)", "월간 크레딧": "10",
}



# ── 영문판 틀 (references/schedule-prompt-template.md) · 한국어판 규칙을 같은 뜻으로 옮긴 것 ──
EN = {
    "tpl": ROOT / "references" / "schedule-prompt-template.md",
    "skill": ROOT / "SKILL.md",
    "limit": 3600,  # 영어는 같은 내용이 한국어보다 길다. 플랫폼 실제 한도는 미확인 [가정]
    "markers": ("<!-- template start -->", "<!-- template end -->"),
    "snap": r"snapshot columns \(in this order\): ([a-z0-9_,]+)",
    "slots": ["name", "market", "gl", "engines", "folder URL", "folder ID", "first keywords", "keyword count",
              "first ref month", "full calls", "full credits", "total credits", "cadence", "monthly credits"],
    "rules": [
        ("스킬 없이 실행", "run from this prompt alone"),
        ("저장 위치 한 곳", "this one place only"),
        ("최신 등록 목록 사용", "uses the latest watchlist"),
        ("기준월 확인 비용", "one reference-month check ≈ 2 credits"),
        ("범위 초과 전 확인", "going over this range, stop"),
        ("새 파일만", "Write new files only"),
        ("수정·삭제·이름변경 금지", "Never edit, delete, rename"),
        ("CSV 변환 막기", "disableConversionToGoogleType true"),
        ("watchlist 최신본", "watchlist_YYYYMMDD-HHMM.csv"),
        ("snapshot 이름", "snapshot_YYYY-MM"),
        ("changes 이름", "changes_YYYY-MM"),
        ("같은 달 _rN", "_r2"),
        ("run_log 이름", "run_log_YYYYMMDD-HHMM.csv"),
        ("run_log 같은 분 _N", "same minute: _2"),
        ("run_log 열", "run_at,name,step,result,prev_ref_month,ref_month,calls,credits,note"),
        ("같은 이름 여러 개", "latest modifiedTime"),
        ("새 달 없음", "only a \"새 달 없음\""),
        ("마지막 달 제외 기본", "excluding the last month (ref month)"),
        ("기저 게이트 3,000", "under 3,000, leave the change empty"),
        ("nv_code 결측", "nv_code=1 is missing"),
        ("결측 0 합산 금지", "never add it as 0"),
        ("구글·네이버 분리", "gg and nv separately"),
        ("미반환은 0 아님", "is unreturned, not 0"),
        ("실패 시 스냅샷 없음", "make no snapshot"),
        ("라벨 실제 데이터", "[실제 데이터]"),
        ("라벨 데이터 공백", "[데이터 공백]"),
        ("결과 요약", "Result summary (3–5 lines)"),
        ("표 규격 판", "svt-table/v2"),
        ("시장 고정", "never change it"),
        ("설정 파일", "settings_YYYYMMDD-HHMM.csv"),
        ("월간 비용", "credits a month"),
        ("부분합 금지", "no partial sums"),
        ("공통 기준월 확인", "the last month that every row has"),
        ("변화 임계값", "변화 작음"),
        ("미반환 연속", "미반환 지속 (unreturned twice or more in a row)"),
        ("평균", "avg_12m=÷12"),
    ],
    "example": {
        "name": "spring greens volume", "market": "Korea", "gl": "kr", "engines": "Google and Naver",
        "folder URL": "https://drive.google.com/drive/folders/1AbCdEfGhIjKlMnOpQrStUvWxYz012345",
        "folder ID": "1AbCdEfGhIjKlMnOpQrStUvWxYz012345",
        "first keywords": "냉이, 달래, 봄동, 참두릅, 취나물 and 4 more", "keyword count": "9", "first ref month": "2026-11",
        "full calls": "1", "full credits": "2", "total credits": "4", "cadence": "weekly (4 checks a month)",
        "monthly credits": "10",
    },
}


def fill(body, values):
    return re.sub(r"\{\{([^{}]+)\}\}", lambda m: values.get(m.group(1), m.group(0)), body)


def check(cfg, label):
    """틀 하나를 검사해 실패 목록과 채운 예시를 돌려준다."""
    fails = []
    tpl, skill = cfg["tpl"], cfg["skill"]
    if not tpl.is_file():
        return [f"{label} {tpl.relative_to(ROOT)} 없음"], ""
    s, e = cfg["markers"]
    m = re.search(re.escape(s) + r"\n(.*?)\n" + re.escape(e), tpl.read_text(encoding="utf-8"), re.S)
    if not m:
        return [f"{label} 틀 시작/끝 표시가 없다"], ""
    body = m.group(1)
    found = set(re.findall(r"\{\{([^{}]+)\}\}", body))
    fails += [f"{label} T01 자리 없음: {{{{{x}}}}}" for x in cfg["slots"] if x not in found]
    fails += [f"{label} T01 모르는 자리: {{{{{x}}}}}" for x in sorted(found - set(cfg["slots"]))]
    fails += [f"{label} T02 규칙 빠짐: {n} («{p}»)" for n, p in cfg["rules"] if p not in body]
    filled = fill(body, cfg["example"])
    left = re.findall(r"\{\{[^{}]+\}\}", filled)
    if left:
        fails.append(f"{label} T03 채운 뒤 남은 자리: {left}")
    if len(filled) > cfg["limit"]:
        fails.append(f"{label} T03 채운 예시 {len(filled)}자 > {cfg['limit']}자")
    sys.path.insert(0, str(ROOT / "scripts"))
    from build_table import CORE_COLS, TABLE_SCHEMA
    m = re.search(cfg["snap"], body)
    got = m.group(1).split(",") if m else []
    if got != CORE_COLS:
        fails.append(f"{label} T05 snapshot 열이 표 규격과 다르다 — 틀 {got} ≠ CORE_COLS {CORE_COLS}")
    if TABLE_SCHEMA not in body:
        fails.append(f"{label} T05 틀에 표 규격 판 {TABLE_SCHEMA}이 없다")
    if not skill.is_file() or "references/schedule-prompt-template.md" not in skill.read_text(encoding="utf-8"):
        fails.append(f"{label} T04 SKILL.md가 틀을 가리키지 않는다")
    return fails, filled


def main():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    KR = {"tpl": TPL, "skill": SKILL, "limit": LIMIT, "markers": ("<!-- 틀 시작 -->", "<!-- 틀 끝 -->"),
          "snap": r"snapshot 열\(이 순서\): ([a-z0-9_,]+)", "slots": SLOTS, "rules": RULES, "example": EXAMPLE}
    fails, out = [], []
    for label, cfg in (("[kr]", KR), ("[en]", EN)):
        f, filled = check(cfg, label)
        fails += f
        out.append((label, cfg, filled))
        if "-v" in sys.argv:
            print(label); print(filled); print(f"\n[{len(filled)}자]\n")
    if fails:
        print(f"실패 {len(fails)}건"); [print("  ✗", f) for f in fails]; return 1
    for label, cfg, filled in out:
        print(f"통과 {label} — 예약 지시문 틀: 자리 {len(cfg['slots'])}개 · 규칙 {len(cfg['rules'])}개 · 예시 {len(filled)}자(≤{cfg['limit']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
