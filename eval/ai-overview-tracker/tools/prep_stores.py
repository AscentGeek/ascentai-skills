#!/usr/bin/env python3
"""자가진단 월간 케이스(c05 · c06)의 저장 폴더를 만든다 — 실행은 저장소 밖 작업 폴더에서: python3 prep_stores.py <T7 폴더> <자가진단 폴더>
 자가진단 월간 케이스용 저장 폴더 두 개를 T7 실제 응답(전기차 충전 30개 중 10개)으로 만든다.
  store_monthly : 기준선을 31일 앞당기고 일부 본문을 바꾼 합성 기준선 → 이번 달 serp 와 비교하면 변화가 나온다
  store_nonew   : 오늘 받은 기준선 그대로 → 같은 달 다시 돌리면 갱신 0 (새 화면 없음)
자사는 가상 '별빛충전'(example-charge.com), 경쟁 표기는 공공기관 '환경부'·'한국전력'."""
import json, pathlib, subprocess, sys, shutil, datetime as dt, re
SK = pathlib.Path(__file__).resolve().parents[3] / "skills" / "ai-overview-tracker" / "scripts"
T7 = pathlib.Path(sys.argv[1])   # the T7 work folder (outside the repository): store/partial_baseline.jsonl · out/aio_keywords.csv
H = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else pathlib.Path.cwd()   # the self-check folder (outside the repository)
PICK = ["전기차 충전소", "전기차 충전 요금", "전기차 충전", "전기차 충전카드", "전기차 충전 방법", "전기차 충전시간",
        "전기차 충전기 설치", "전기차 충전 할인카드", "환경부 전기차 충전카드 신청", "전기차 급속충전"]
def run(*a): subprocess.run([sys.executable, *map(str, a)], check=True, capture_output=True, text=True)
lines = {}
for ln in (T7 / "store/partial_baseline.jsonl").read_text().splitlines():
    x = json.loads(ln); lines[x["keyword"]] = x
for name in ("store_monthly", "store_nonew"):
    s = H / "stores" / name; shutil.rmtree(s, ignore_errors=True); s.parent.mkdir(exist_ok=True)
    run(SK / "domain_alias.py", "init", "--owner", "별빛충전", "--domain", "example-charge.com", "--competitor", "환경부", "--competitor", "한국전력",
        "--generic", "전기차 충전", "-o", H / f"{name}_dict.json")
    args = ["register", "--store", s, "--name", "전기차 충전 감시", "--gl", "kr", "--dict", H / f"{name}_dict.json",
            "--keywords", T7 / "out/aio_keywords.csv", "--storage", "B", "--today", "2026-11-27" if name == "store_monthly" else "2026-12-29"]
    for k in PICK: args += ["--pick", k]
    run(SK / "run_state.py", *args)
    obs = []
    for i, k in enumerate(PICK):
        o = json.loads(json.dumps(lines[k]["obs"]))
        if name == "store_monthly":
            d = dt.datetime.fromisoformat(o["collected_at"].replace("Z", "+00:00")) - dt.timedelta(days=31)
            o["collected_at"] = d.strftime("%Y-%m-%dT%H:%M:%S.000Z")
            if i in (0, 3, 8):   # 합성: 이 키워드들의 지난 화면에서는 '환경부' 문장을 뺀다 → 이번 달 mention_gained 후보
                o["units"] = [u for u in o["units"] if "환경부" not in u["text"]]
            if i == 5:           # 합성: 지난 화면에는 AI 개요가 없었다 → 이번 달 aio_appeared
                o["state"], o["units"], o["refs"], o["refs_field"] = "snapshot_no_aio", [], [], False
            if i == 2:           # 합성: 지난 화면에는 한국전력 문장이 있었다 → 이번 달 mention_lost 후보
                o["units"].append({"text": "한국전력 충전 요금제도 함께 비교됩니다.", "emph": False, "block": 0, "links": [], "refs": []})
        obs.append(o)
    run_at = "2026-11-27 10:00" if name == "store_monthly" else "2026-12-29 03:00"
    snap = {"schema": "aio-snapshot/v1", "run_id": "baseline", "run_at": run_at, "gl": "kr", "device": "mobile", "dict_version": 1, "observations": obs}
    (s / "aio_snapshot_baseline.json").write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
    log = "run_id,run_at,status,registered,new_baseline,refreshed,same,regressed,no_snapshot,error,comparable,calls,credits,retry_calls,remaining,dict_version,note\n"
    log += f"baseline,{run_at},ok,10,10,0,0,0,0,0,0,10,1.0,0,0,1,{'synthetic baseline (local test)' if name == 'store_monthly' else ''}\n"
    stamp = re.sub(r"[^0-9]", "", run_at)
    (s / f"run_log_{stamp[:8]}-{stamp[8:12]}.csv").write_text(log, encoding="utf-8")
    print(name, "ready", s)
