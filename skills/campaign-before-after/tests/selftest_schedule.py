#!/usr/bin/env python3
"""selftest_schedule.py · follow-up scheduled-run prompt templates (references/schedule-prompt-template.md, en and kr).

Why: a ChatGPT web schedule runs in the cloud and cannot use a skill installed only on a Mac. If the prompt loses its storage,
cost, file rules, ref-month check, calculation rules or stop rule, a run without the skill fails or overwrites files. This test
catches a template edit that drops one of them. The same way as lm-search-volume-tracker's selftest_schedule.py. No MCP call.

Checks: T01 every slot is there and no unknown slot · T02 every required rule phrase is there · T03 filled with the virtual
example, no slot is left and the length is within the cap (kr 2,400 · en 3,600) · T04 SKILL.md points at the template ·
T05 the before_after columns named in the prompt are real columns of before_after.py, and the run_log columns equal follow_up.py.

    python3 tests/selftest_schedule.py [-v]     # -v prints the filled prompts
"""
import pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

KR = {
    "tpl": ROOT / "kr" / "references" / "schedule-prompt-template.md", "skill": ROOT / "kr" / "SKILL.md", "limit": 2400,
    "markers": ("<!-- 틀 시작 -->", "<!-- 틀 끝 -->"), "ba": r"before_after_R\.csv\(열 ([a-z_,]+)\)",
    "slots": ["캠페인 이름", "시장", "gl", "폴더 URL", "폴더 ID", "기준월", "기준월 근거", "키워드", "대표 키워드", "이슈 시드",
              "마지막 기준월", "채운 개월", "지난 결론"],
    "rules": [
        ("스킬 없이 실행", "이 지시문만으로 실행"),
        ("시장 고정", "바꾸지 않음"),
        ("저장 위치 한 곳", "이곳 한 곳만"),
        ("기준월 확인 비용", "기준월 확인 1회 약 2크레딧"),
        ("범위 초과 전 확인", "넘기 전에는 멈추고"),
        ("새 파일만", "새 파일만 쓴다"),
        ("수정·삭제·이름변경 금지", "수정·삭제·이름변경 금지"),
        ("CSV 변환 막기", "disableConversionToGoogleType true"),
        ("상태 파일", "campaign_YYYY-MM.json"),
        ("현재 상태 고르기", "기준월이 가장 늦은 것이 현재 상태"),
        ("같은 이름 _r2", "_r2"),
        ("run_log 이름", "run_log_YYYYMMDD-HHMM.csv"),
        ("run_log 같은 분", "같은 분이면 _2"),
        ("완료면 조회 없음", "status가 complete면 조회 없이"),
        ("대표 키워드 1개", "대표 키워드 1개로"),
        ("새 달 없음", "no_new_month 한 줄만"),
        ("공통 기준월 확인", "모든 행이 가진 마지막 달"),
        ("미반환은 0 아님", "0이 아니라 미반환"),
        ("전후 구간", "전 구간 B-3~B-1, 후 구간 B~min(B+2,R)"),
        ("lift 식", "lift=후 평균÷전 평균−1"),
        ("기저 게이트", "3,000 미만이면 lift를 비우고 low_base"),
        ("새로 등장", "new_entry"),
        ("전년 대비", "post_yoy=후 합÷1년 전 같은 달 합−1"),
        ("결측 0 합산 금지", "0으로 더하지 않고"),
        ("결론 변화", "20%p 이상 바뀌거나 부호가 바뀌면"),
        ("이슈 새 달만", "이슈(새 달만)"),
        ("이슈 날짜순", "sort=date, order=asc"),
        ("원인 금지", "원인이라 쓰지 않는다"),
        ("3/3 종료", "3/3이면 status=complete"),
        ("예약 끄기 안내", "이 예약 작업을 꺼 주세요"),
        ("잠정 표시", "잠정 (n/3개월)"),
        ("실패 시 상태 그대로", "campaign 파일을 만들지 않고"),
        ("다음 실행 이어서", "다음 실행은 기준월 확인부터"),
        ("라벨 실제 데이터", "[실제 데이터]"),
        ("라벨 데이터 공백", "[데이터 공백]"),
        ("라벨 추정", "[추정]"),
        ("결과 요약", "결과 요약(3~5줄)"),
    ],
    "example": {"캠페인 이름": "별빛라면 9월 광고", "시장": "한국", "gl": "kr",
                "폴더 URL": "https://drive.google.com/drive/folders/1AbCdEfGhIjKlMnOpQrStUvWxYz012345",
                "폴더 ID": "1AbCdEfGhIjKlMnOpQrStUvWxYz012345", "기준월": "2026-09", "기준월 근거": "입력",
                "키워드": "별빛라면(brand), 별빛라면 광고(combo), 별빛라면 라면(brand_category), 라면(category)",
                "대표 키워드": "별빛라면", "이슈 시드": "별빛라면", "마지막 기준월": "2026-09", "채운 개월": "1",
                "지난 결론": "lift +200.6%, 전년 대비 +203.5%"},
}
EN = {
    "tpl": ROOT / "references" / "schedule-prompt-template.md", "skill": ROOT / "SKILL.md", "limit": 3600,
    "markers": ("<!-- template start -->", "<!-- template end -->"), "ba": r"before_after_R\.csv \(columns ([a-z_,]+)\)",
    "slots": ["name", "market", "gl", "folder URL", "folder ID", "base month", "base basis", "keywords", "probe keyword",
              "issue seed", "last ref month", "months filled", "last conclusion"],
    "rules": [
        ("스킬 없이 실행", "run from this prompt alone"),
        ("시장 고정", "never change it"),
        ("저장 위치 한 곳", "this one place only"),
        ("기준월 확인 비용", "one ref-month check ≈ 2 credits"),
        ("범위 초과 전 확인", "Before going over this, stop"),
        ("새 파일만", "Write new files only"),
        ("수정·삭제·이름변경 금지", "Never edit, delete, rename"),
        ("CSV 변환 막기", "disableConversionToGoogleType true"),
        ("상태 파일", "campaign_YYYY-MM.json"),
        ("현재 상태 고르기", "latest ref month is the current state"),
        ("같은 이름 _r2", "_r2"),
        ("run_log 이름", "run_log_YYYYMMDD-HHMM.csv"),
        ("run_log 같은 분", "same minute: _2"),
        ("완료면 조회 없음", "If status is complete, make no call"),
        ("대표 키워드 1개", "on the probe keyword only"),
        ("새 달 없음", "only a no_new_month run_log line"),
        ("공통 기준월 확인", "the last month that every row has"),
        ("미반환은 0 아님", "is unreturned, not 0"),
        ("전후 구간", "pre = B-3…B-1, post = B…min(B+2, R)"),
        ("lift 식", "lift = post average ÷ pre average − 1"),
        ("기저 게이트", "under 3,000, leave lift empty (low_base)"),
        ("새로 등장", "new_entry"),
        ("전년 대비", "post_yoy = post sum ÷ same months a year earlier − 1"),
        ("결측 0 합산 금지", "never add it as 0"),
        ("결론 변화", "20%p or more, or a sign flip"),
        ("이슈 새 달만", "Issues (new months only)"),
        ("이슈 날짜순", "sort=date, order=asc"),
        ("원인 금지", "Never call one a cause"),
        ("3/3 종료", "At 3/3 set status=complete"),
        ("예약 끄기 안내", "please turn this scheduled task off"),
        ("잠정 표시", "provisional (n/3 months)"),
        ("실패 시 상태 그대로", "make no campaign file"),
        ("다음 실행 이어서", "next run starts again from the ref-month check"),
        ("라벨 실제 데이터", "[실제 데이터]"),
        ("라벨 데이터 공백", "[데이터 공백]"),
        ("라벨 추정", "[추정]"),
        ("결과 요약", "Result summary (3–5 lines)"),
    ],
    "example": {"name": "별빛라면 Sep ad", "market": "Korea", "gl": "kr",
                "folder URL": "https://drive.google.com/drive/folders/1AbCdEfGhIjKlMnOpQrStUvWxYz012345",
                "folder ID": "1AbCdEfGhIjKlMnOpQrStUvWxYz012345", "base month": "2026-09", "base basis": "given",
                "keywords": "별빛라면 (brand), 별빛라면 광고 (combo), 별빛라면 라면 (brand_category), 라면 (category)",
                "probe keyword": "별빛라면", "issue seed": "별빛라면", "last ref month": "2026-09", "months filled": "1",
                "last conclusion": "lift +200.6%, vs last year +203.5%"},
}
LOG = "run_at,name,step,result,prev_ref_month,ref_month,post_months,calls,credits,note"


def fill(body, values):
    return re.sub(r"\{\{([^{}]+)\}\}", lambda m: values.get(m.group(1), m.group(0)), body)


def check(cfg, label):
    fails = []
    tpl = cfg["tpl"]
    if not tpl.is_file():
        return [f"{label} {tpl.relative_to(ROOT)} missing"], ""
    s, e = cfg["markers"]
    m = re.search(re.escape(s) + r"\n(.*?)\n" + re.escape(e), tpl.read_text(encoding="utf-8"), re.S)
    if not m:
        return [f"{label} template start/end markers missing"], ""
    body = m.group(1)
    found = set(re.findall(r"\{\{([^{}]+)\}\}", body))
    fails += [f"{label} T01 slot missing: {{{{{x}}}}}" for x in cfg["slots"] if x not in found]
    fails += [f"{label} T01 unknown slot: {{{{{x}}}}}" for x in sorted(found - set(cfg["slots"]))]
    fails += [f"{label} T02 rule missing: {n} («{p}»)" for n, p in cfg["rules"] if p not in body]
    filled = fill(body, cfg["example"])
    left = re.findall(r"\{\{[^{}]+\}\}", filled)
    if left:
        fails.append(f"{label} T03 slots left after filling: {left}")
    if len(filled) > cfg["limit"]:
        fails.append(f"{label} T03 filled example {len(filled)} chars > {cfg['limit']}")
    sk = cfg["skill"]
    if not sk.is_file() or "references/schedule-prompt-template.md" not in sk.read_text(encoding="utf-8"):
        fails.append(f"{label} T04 SKILL.md does not point at the template")
    sys.path.insert(0, str(ROOT / "scripts"))
    from before_after import BA_COLS
    from follow_up import LOG_COLS
    m = re.search(cfg["ba"], body)
    cols = m.group(1).split(",") if m else []
    if not cols or any(c not in BA_COLS for c in cols):
        fails.append(f"{label} T05 before_after columns in the prompt are not before_after.py columns: {cols}")
    if LOG not in body or LOG.split(",") != LOG_COLS:
        fails.append(f"{label} T05 run_log columns differ from follow_up.py LOG_COLS")
    return fails, filled


def main():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    fails, out = [], []
    for label, cfg in (("[kr]", KR), ("[en]", EN)):
        f, filled = check(cfg, label)
        fails += f
        out.append((label, cfg, filled))
        if "-v" in sys.argv:
            print(label); print(filled); print(f"\n[{len(filled)} chars]\n")
    if fails:
        print(f"failed {len(fails)}"); [print("  ✗", f) for f in fails]; return 1
    for label, cfg, filled in out:
        print(f"pass {label} — follow-up prompt template: {len(cfg['slots'])} slots · {len(cfg['rules'])} rules · "
              f"example {len(filled)} chars (≤{cfg['limit']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
