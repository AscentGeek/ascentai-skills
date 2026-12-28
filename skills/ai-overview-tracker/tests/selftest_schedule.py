#!/usr/bin/env python3
"""selftest_schedule.py · the scheduled-run prompt templates (references/schedule-prompt-template.md en + ko, kr edition).

Why: a ChatGPT web schedule runs in the cloud and cannot use a skill installed only on a Mac. If the prompt loses its storage,
cost, file rules, state rule, freshness rule, comparison rules, partial save/resume or stop rule, a run without the skill gives
other numbers or overwrites files. This test catches a template edit that drops one of them. No MCP call.

Checks: T01 every slot is there and no unknown slot · T02 every required rule phrase · T03 filled with the virtual example
(schedule_prompt.py on a virtual registration), no slot left, length within the cap (kr 2,400 · en 3,600) · T04 SKILL.md
points at the template · T05 the run_log columns in the prompt are the first columns of run_state.py LOG_COLS, and the state
and change codes are the codes the scripts write · T06 the Korean block in the English file equals the Korean edition.

    python3 tests/selftest_schedule.py [-v]
"""
import json, pathlib, re, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
EN_F = ROOT / "references" / "schedule-prompt-template.md"
KR_F = ROOT / "kr" / "references" / "schedule-prompt-template.md"
KR = {"markers": ("<!-- 틀 시작 -->", "<!-- 틀 끝 -->"), "limit": 2400, "lang": "ko",
      "slots": ["이름", "시장", "gl", "저장 위치", "폴더 ID", "키워드 수", "예상 비용", "자사", "자사 도메인"],
      "rules": [("스킬 없이", "이 지시문만으로 실행"), ("시장 고정", "바꾸지 않음"), ("저장 한 곳", "이곳 한 곳만"), ("비용 상한", "넘기 전에는 멈추고"),
                ("재시도 별도", "재시도 별도"), ("새 파일만", "새 파일만 쓴다"), ("수정 금지", "수정·삭제·이름변경 금지"),
                ("CSV 변환 막기", "disableConversionToGoogleType true"), ("_r2", "_r2"), ("실행 ID", "실행 ID는 이번 달 YYYY-MM"),
                ("이미 끝난 달", "조회 없이 끝낸다"), ("partial 건너뛰기", "partial에 결과가 있는 키워드는 건너뛴다"),
                ("순차 호출", "한 번에 하나씩 순서대로"), ("features", 'features=["ai_overview"]'), ("건별 저장", "한 건마다 결과 한 줄"),
                ("체크포인트", "10건마다"), ("재시도 1회", "1회 다시"), ("상태 error", "호출 실패면 error"),
                ("상태 no_snapshot", "collected_at이 없거나 null이면 no_snapshot"), ("상태 aio_present", "블록이면 aio_present"),
                ("상태 snapshot_no_aio", "data가 비면 snapshot_no_aio"), ("신선도", "나중이면 refreshed, 같으면 same, 이르면 regressed"),
                ("refreshed만 비교", "refreshed만 비교"), ("사라짐 아님", "사라짐이 아니다"), ("held 제외", "held 제외"), ("NFKC", "NFKC"),
                ("하위 도메인", "점으로 구분된 하위 도메인"), ("제목 일치 아님", "제목 일치는 인용 아님"), ("references 없음", "인용은 모름"),
                ("양쪽 aio_present", "양쪽 aio_present일 때만"), ("observed/confirmed", "confirmed"), ("최소 표본", "10개 미만이거나 등록 수의 50% 미만"),
                ("스냅숏 파일", "aio_snapshot_{실행 ID}.json"), ("변화 파일", "aio_changes_{실행 ID}.csv"), ("추세 파일", "aio_trend_{실행 ID}.csv"),
                ("run_log 이름", "run_log_YYYYMMDD-HHMM.csv"), ("갱신 0", "status=no_new_snapshot"), ("전부 실패", "status=failed"),
                ("중단", "status=partial"), ("기준선 보존", "부분 결과로 기준선·스냅숏을 바꾸지 않는다"), ("범위 첫 줄", "앞에 다른 문장 없이): 첫 줄 \"구글 AI 개요"), ("다음 단계 규칙", "AI 옵티마이저 안내(50리마, 실행 안 함)"),
                ("무갱신 문장", "실행 완료 · 갱신 0/N · 변화 판단 불가"), ("끝 줄", "마지막 줄은 다음 단계 한 줄")]}
EN = {"markers": ("<!-- template start -->", "<!-- template end -->"), "limit": 3600, "lang": "en",
      "slots": ["name", "market", "gl", "folder URL", "folder ID", "keyword count", "estimate", "owner", "owner domains"],
      "rules": [("스킬 없이", "Run from this prompt alone"), ("시장 고정", "never change it"), ("저장 한 곳", "this one place only"),
                ("비용 상한", "Before going over this, stop"), ("재시도 별도", "retries apart"), ("새 파일만", "Write new files only"),
                ("수정 금지", "Never edit, delete, rename"), ("CSV 변환 막기", "disableConversionToGoogleType true"), ("_r2", "_r2"),
                ("실행 ID", "Run ID = this month, YYYY-MM"), ("이미 끝난 달", "make no call and stop"),
                ("partial 건너뛰기", "Skip keywords that already have a line in partial"), ("순차 호출", "one at a time, in order"),
                ("features", 'features=["ai_overview"]'), ("건별 저장", "After each call append one line"), ("체크포인트", "every 10 calls"),
                ("재시도 1회", "retry the same call once"), ("상태 error", "a failed call is error"),
                ("상태 no_snapshot", "no collected_at (missing or null) is no_snapshot"), ("상태 aio_present", "aio_present"),
                ("상태 snapshot_no_aio", "empty data is snapshot_no_aio"), ("신선도", "later is refreshed, equal is same, earlier is regressed"),
                ("refreshed만 비교", "Compare refreshed keywords only"), ("사라짐 아님", 'never mean "disappeared"'), ("held 제외", "held ones excluded"),
                ("NFKC", "NFKC"), ("하위 도메인", "dot-separated subdomain"), ("제목 일치 아님", "a title match is not a citation"),
                ("references 없음", "citation unknown"), ("양쪽 aio_present", "need aio_present on both sides"), ("observed/confirmed", "confirmed"),
                ("최소 표본", "Under 10 comparable pairs or under 50%"), ("스냅숏 파일", "aio_snapshot_<run ID>.json"),
                ("변화 파일", "aio_changes_<run ID>.csv"), ("추세 파일", "aio_trend_<run ID>.csv"), ("run_log 이름", "run_log_YYYYMMDD-HHMM.csv"),
                ("갱신 0", "status=no_new_snapshot"), ("전부 실패", "status=failed"), ("중단", "status=partial"),
                ("기준선 보존", "A partial result never changes the baseline"), ("범위 첫 줄", 'nothing before it): first line "Google AI Overviews'), ("다음 단계 규칙", "AI Optimizer (50 Lima, never run here)"),
                ("무갱신 문장", "Run complete · refreshed 0/N · change cannot be judged"), ("끝 줄", "The last line is one next-step line")]}
V = "-v" in sys.argv


def block(path, markers):
    m = re.search(re.escape(markers[0]) + r"\n(.*?)\n" + re.escape(markers[1]), path.read_text(encoding="utf-8"), re.S)
    return m.group(1) if m else None


def virtual_store(tmp):
    sk = ROOT / "scripts"
    run = lambda *a: subprocess.run([sys.executable, *map(str, a)], capture_output=True, text=True, check=True)
    run(sk / "domain_alias.py", "init", "--owner", "별빛렌터카", "--domain", "example-starlight.com", "--competitor", "달빛렌터카", "-o", tmp / "d.json")
    kw = tmp / "kw.csv"
    kw.write_text("keyword,state,volume\n" + "".join(f"렌트 키워드 {i},aio_present,{1000 - i}\n" for i in range(30)), encoding="utf-8")
    run(sk / "run_state.py", "register", "--store", tmp / "s", "--name", "별빛렌터카 장기렌트", "--gl", "kr", "--dict", tmp / "d.json", "--keywords", kw)
    return tmp / "s"


def check(cfg, path, label, store):
    fails = []
    b = block(path, cfg["markers"])
    if b is None:
        return [f"{label} markers missing in {path.name}"]
    found = set(re.findall(r"\{\{([^{}]+)\}\}", b))
    fails += [f"{label} T01 slot missing {{{{{x}}}}}" for x in cfg["slots"] if x not in found]
    fails += [f"{label} T01 unknown slot {{{{{x}}}}}" for x in sorted(found - set(cfg["slots"]))]
    fails += [f"{label} T02 rule missing: {n} «{p}»" for n, p in cfg["rules"] if p not in b]
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "schedule_prompt.py"), "--store", str(store), "--lang", cfg["lang"],
                        "--folder-url", "https://drive.google.com/drive/folders/1AbCdEfGhIjKlMnOpQrStUvWxYz012345",
                        "--folder-id", "1AbCdEfGhIjKlMnOpQrStUvWxYz012345", "--template", str(path)], capture_output=True, text=True)
    if p.returncode not in (0, 3):
        return fails + [f"{label} T03 schedule_prompt.py failed: {p.stderr.strip()}"]
    filled = p.stdout.rsplit("\nlength:", 1)[0]
    if re.search(r"\{\{[^{}]+\}\}", filled):
        fails.append(f"{label} T03 slots left")
    if len(filled) > cfg["limit"]:
        fails.append(f"{label} T03 filled {len(filled)} chars > {cfg['limit']}")
    if V:
        print(f"--- {label} ({len(filled)} chars)\n{filled}\n")
    print(f"{label}: filled {len(filled)} / {cfg['limit']} chars")
    return fails


def main():
    fails = []
    with tempfile.TemporaryDirectory() as t:
        store = virtual_store(pathlib.Path(t))
        fails += check(EN, EN_F, "en", store)
        fails += check(KR, EN_F, "ko (in en file)", store)
        fails += check(KR, KR_F, "kr edition", store)
    if block(EN_F, KR["markers"]) != block(KR_F, KR["markers"]):
        fails.append("T06 the Korean template in references/ differs from kr/references/")
    for sk, lab in ((ROOT / "SKILL.md", "en"), (ROOT / "kr" / "SKILL.md", "kr")):
        if not sk.is_file() or "references/schedule-prompt-template.md" not in sk.read_text(encoding="utf-8"):
            fails.append(f"T04 {lab} SKILL.md does not point at the template")
    sys.path.insert(0, str(ROOT / "scripts"))
    import run_state, aio_diff, aio_parse
    want = "run_id,run_at,status,registered,new_baseline,refreshed,same,regressed,no_snapshot,error,comparable"
    for cfg, f in ((EN, EN_F), (KR, KR_F)):
        b = block(f, cfg["markers"])
        m = re.search(r"run_log_YYYYMMDD-HHMM\.csv ?\(([a-z_,]+)\)", b)
        cols = m.group(1).split(",") if m else []
        if ",".join(cols[:11]) != want or any(c not in run_state.LOG_COLS for c in cols):
            fails.append(f"T05 {cfg['lang']} run_log columns {cols} not in run_state.LOG_COLS")
        m = re.search(r"aio_changes_.{1,20}?\.csv ?\(([a-z_,]+)\)", b)
        if not m or any(c not in aio_diff.CH_COLS for c in m.group(1).split(",")):
            fails.append(f"T05 {cfg['lang']} change columns not in aio_diff.CH_COLS")
        for st in aio_parse.STATES[:4]:
            if st not in b:
                fails.append(f"T05 {cfg['lang']} state {st} missing")
    print(f"selftest_schedule: {'pass' if not fails else 'FAIL'}")
    for f in fails:
        print("  ✗", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
