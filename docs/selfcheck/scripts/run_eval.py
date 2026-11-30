#!/usr/bin/env python3
"""평가 한 번에 돌리기 · 구조 검사 + 실행 관찰 + 가중 합산 + 보고서.

평가자가 스킬을 **직접 돌려 본 바로 그 세션**에서 부르는 것을 전제로 한다.
궤적이 그 기록에 남아 있어 도구 사용 점수를 자동으로 매길 수 있다.

사용:
  python3 scripts/run_eval.py --zip <스킬.zip> --skill lm-foo \\
      [--quality 4] [--trigger 5] [--safety pass] [--out 보고서.html]

품질·트리거는 모델이 판단해 넘긴다 (SKILL.md 의 2·3단계 참고).
주지 않으면 미측정으로 두고 분모에서 뺀다 — 점수를 지어내지 않는다.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from evaluate import evaluate  # noqa: E402
from observe import (artifacts, check_compliance,  # noqa: E402
                     latest_session, read_calls, score_tool_use, trace_rows)
from structure_check import check_structure  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", required=True, help="평가할 스킬 zip")
    ap.add_argument("--skill", help="스킬 이름 · 생략하면 zip 이름에서 딴다")
    ap.add_argument("--session", help="실행 세션 jsonl · 생략하면 가장 최근")
    ap.add_argument("--quality", type=int, choices=[1, 2, 3, 4, 5])
    ap.add_argument("--trigger", type=int, choices=[1, 2, 3, 4, 5])
    ap.add_argument("--safety", choices=["pass", "fail"])
    ap.add_argument("--no-observe", action="store_true",
                    help="실행 관찰을 건너뛴다 (구조만 본다)")
    ap.add_argument("--out", help="보고서 HTML 경로")
    a = ap.parse_args()

    zp = Path(a.zip)
    if not zp.exists():
        print(f"zip 을 찾지 못했습니다 · {zp}")
        return 1
    skill = a.skill or zp.stem

    # 1 · 구조 (코드가 센다)
    st = check_structure(zp.read_bytes())
    if st.get("error"):
        print(f"구조 검사 오류 · {st['error']}")
        return 1

    # 2 · 도구 사용 (궤적에서 자동)
    tooluse = None
    blockers, tnotes, sess, obs = [], [], None, {}
    if not a.no_observe:
        sp = Path(a.session) if a.session else latest_session()
        if sp and sp.exists():
            run = read_calls(sp, skill)
            tooluse, tnotes, blockers, ndata = score_tool_use(run, skill)
            sess = str(sp)
            obs = {
                "data_calls": ndata,
                "total_calls": len(run["calls"]),
                "prompt": (run.get("prompt") or "")[:600],
                "started": run.get("started"),
                "ended": run.get("ended"),
                "final_excerpt": (run.get("final") or "")[:1500],
                "trace": trace_rows(run),
                "artifacts": artifacts(run),
                "compliance": check_compliance(run, skill),
            }
        else:
            tnotes = ["세션 기록을 찾지 못해 도구 사용을 재지 못했습니다"]

    # 3 · 가중 합산
    scores = {"trigger": a.trigger, "structure": st["score"],
              "quality": a.quality, "tooluse": tooluse}
    safety = None if a.safety is None else (a.safety == "pass")
    verdict = evaluate(scores, safety, blockers or None)

    # 4 · 고칠 자리
    notes = [f"구조 미달 · {i['label']}" for i in st["items"] if not i["passed"]]
    notes += [f"도구 사용 · {n}" for n in tnotes]
    if a.quality is None:
        notes.append("응답 품질 미측정 · 실행 결과를 보고 1~5 를 정해 --quality 로 넘기세요")
    if a.trigger is None:
        notes.append("트리거 미측정 · 발동 문구를 모아 --trigger 로 넘기세요")

    payload = {"skill": skill, "structure": st, "verdict": verdict,
               "scores": scores, "safety": safety, "notes": notes,
               "session": sess, "observe": obs}

    out = a.out or f"{skill}-자가진단.html"
    subprocess.run([sys.executable, str(HERE / "report.py"),
                    "--input", "-", "--out", out],
                   input=json.dumps(payload, ensure_ascii=False),
                   text=True, check=True)

    avg = verdict["score"]
    print(f"\n{skill}")
    print(f"  구조      {st['score']}/5  ({st['earned']}/{st['total']}점)")
    print(f"  도구 사용  {tooluse if tooluse is not None else '—'}/5")
    print(f"  품질      {a.quality if a.quality is not None else '—'}/5")
    print(f"  트리거    {a.trigger if a.trigger is not None else '—'}/5")
    print(f"  가중 평균  {avg if avg is not None else '—'} · "
          f"{'통과 예상' if verdict['passed'] else '불통과 예상'}")
    for r in verdict["reasons"]:
        print(f"    · {r}")
    print(f"\n보고서 · {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
