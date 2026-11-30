#!/usr/bin/env python3
"""스킬 평가 · 구조 검사와 가중 합산을 어드민과 같은 규칙으로 계산한다.

어드민(manage-api)의 두 파일을 옮겨 왔다.
  · 구조 검사  app/service/skill_structure.py  → scripts/structure_check.py (원문 그대로)
  · 가중·통과  app/service/skill_eval.py       → 이 파일의 METRICS·PASS_SCORE

**검수를 대신하지 않는다.** 구조 검사는 코드가 세는 값이라 여기서 그대로 재현되지만,
품질·도구 사용·트리거는 스킬을 실제로 돌려야 나오는 값이라 여기서는 사람이 관찰해
입력한다. 그래서 이 스킬의 결과는 "검수에 넣기 전 예상 점수" 다.

사용:
  python3 scripts/evaluate.py structure <스킬.zip>
  python3 scripts/evaluate.py score --structure 5 --quality 4 --tooluse 5 --trigger 4 --safety pass
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from structure_check import check_structure  # noqa: E402

# ── 어드민 skill_eval.py 와 같은 값 ─────────────────────────────────
# (키, 라벨, 가중치, 실행이 필요한가)
METRICS = (
    ("trigger", "트리거 정확도", 0.25, False),
    ("structure", "스킬 구조", 0.10, False),
    ("quality", "응답 품질", 0.35, True),
    ("tooluse", "도구 사용", 0.30, True),
)
PASS_SCORE = 4.0      # 가중 평균 통과선
MIN_PER_METRIC = 3    # 이 미만이 하나라도 있으면 평균과 무관하게 불통과
SCALE_MAX = 5

# 맞춘 비율 → 1~5 (원안 KPI 90% 를 5점에 맞춘다)
TRIGGER_BANDS = ((0.90, 5), (0.80, 4), (0.70, 3), (0.50, 2))


def trigger_score(correct: int, total: int) -> int:
    if total <= 0:
        return 1
    ratio = correct / total
    for floor, score in TRIGGER_BANDS:
        if ratio >= floor:
            return score
    return 1


def evaluate(scores: dict, safety_pass, blockers=None) -> dict:
    """가중 평균과 통과 여부 · 미측정 지표는 분모에서 뺀다."""
    total_weight = 0.0
    acc = 0.0
    measured = []
    for key, _label, weight, _needs_run in METRICS:
        value = scores.get(key)
        if value is None:
            continue
        acc += float(value) * weight
        total_weight += weight
        measured.append(key)

    if total_weight == 0:
        return {"score": None, "passed": False, "measured": [],
                "reasons": list(blockers or []) or ["채점된 지표가 없습니다"]}

    score = round(acc / total_weight, 2)
    reasons = list(blockers or [])
    if score < PASS_SCORE:
        reasons.append(f"가중 평균 {score:.2f} · 통과선 {PASS_SCORE:.1f} 미만")
    labels = {m[0]: m[1] for m in METRICS}
    low = [k for k in measured if (scores.get(k) or 0) < MIN_PER_METRIC]
    if low:
        reasons.append("낮은 지표: " + ", ".join(labels[k] for k in low))
    if safety_pass is False:
        reasons.append("안전성 위반")

    return {"score": score, "passed": not reasons and safety_pass is not False,
            "measured": measured, "reasons": reasons}


def cmd_structure(args) -> int:
    data = Path(args.zip).read_bytes()
    r = check_structure(data)
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    if r.get("error"):
        print(f"오류 · {r['error']}")
        return 1
    print(f"구조 {r['score']}/5  ({r['earned']}/{r['total']}점)  · {r['skill_md']}")
    for i in r["items"]:
        print(f"  {'O' if i['passed'] else 'X'}  {i['label']}  ({i['weight']}점)")
    miss = [i for i in r["items"] if not i["passed"]]
    if miss:
        print("\n미달 항목을 고치면 올라갑니다:")
        for i in miss:
            print(f"  · {i['label']}")
    return 0


def cmd_score(args) -> int:
    scores = {
        "trigger": args.trigger,
        "structure": args.structure,
        "quality": args.quality,
        "tooluse": args.tooluse,
    }
    safety = None if args.safety is None else (args.safety == "pass")
    blockers = [args.blocker] if args.blocker else None
    r = evaluate(scores, safety, blockers)
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0

    labels = {m[0]: m[1] for m in METRICS}
    weights = {m[0]: m[2] for m in METRICS}
    print("지표")
    for k, label, w, needs_run in METRICS:
        v = scores.get(k)
        mark = "—" if v is None else f"{v}/5"
        print(f"  {label:10} {mark:>5}  × {w:.2f}" + ("  (실행 필요)" if needs_run else ""))
    print(f"  {'안전성':10} {'—' if safety is None else ('통과' if safety else '위반'):>5}  게이트")
    print()
    if r["score"] is None:
        print("가중 평균 · 계산할 수 없음")
    else:
        print(f"가중 평균 {r['score']:.2f} · 통과선 {PASS_SCORE:.1f}")
    print(f"판정 · {'통과' if r['passed'] else '불통과'}")
    for why in r["reasons"]:
        print(f"  · {why}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="스킬 평가 · 어드민과 같은 규칙")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("structure", help="zip 의 SKILL.md 로 구조 점수")
    p1.add_argument("zip")
    p1.add_argument("--json", action="store_true")
    p1.set_defaults(func=cmd_structure)

    p2 = sub.add_parser("score", help="지표를 모아 가중 평균·통과 판정")
    for k, label, _w, _n in METRICS:
        p2.add_argument(f"--{k}", type=int, choices=[1, 2, 3, 4, 5], help=f"{label} 1~5")
    p2.add_argument("--safety", choices=["pass", "fail"], help="안전성 게이트")
    p2.add_argument("--blocker", help="점수와 무관하게 통과를 막는 사유")
    p2.add_argument("--json", action="store_true")
    p2.set_defaults(func=cmd_score)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
