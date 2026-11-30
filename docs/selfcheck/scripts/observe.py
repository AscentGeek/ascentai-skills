#!/usr/bin/env python3
"""실행 궤적 관찰 · 클로드코드 세션 기록에서 도구 사용 점수를 **자동으로** 매긴다.

평가자가 스킬을 직접 돌린 뒤 이 스크립트를 부르면, 그 세션의 기록을 읽어
어드민(schedule-api `score_tool_use`)과 같은 규칙으로 깎는다.

세션 기록은 `~/.claude/projects/<프로젝트>/<세션>.jsonl` 에 쌓인다.
`--session` 을 주지 않으면 **가장 최근에 고쳐진 기록**을 쓴다 — 방금 돌린 그 세션이다.

사용:
  python3 scripts/observe.py --skill lm-foo
  python3 scripts/observe.py --skill lm-foo --session <경로.jsonl> --json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

# ── 어드민 skill_eval_score.py 와 같은 규칙 ─────────────────────────
_HTTP_HINTS = ("curl", "wget", "http")

# 환경이 못 갖춘 실패는 감점하지 않는다 (스킬 잘못이 아니다)
_ENV_FAIL_HINTS = (
    "tool not found", "not connected", "connector", "econnrefused",
    "insufficient lima", "account locked", "not authenticated",
    "invalid api key", "too many requests",
)


def is_data_call(name: str, inp: dict) -> bool:
    """실제 데이터 조회인가 · 파일 읽기·폴더 찾기는 세지 않는다.

    Bash·Read 까지 세면 스킬 폴더를 찾고 레퍼런스를 읽은 것만으로 만점이 나온다.
    """
    n = (name or "").lower()
    if n.startswith("mcp__listeningmind"):
        return True
    if name == "Bash":
        cmd = str((inp or {}).get("command") or "").lower()
        # DaaS 판은 HTTP 로 친다
        return ("listeningmind" in cmd or "daas_call" in cmd) and any(
            h in cmd for h in _HTTP_HINTS
        )
    return False


def is_env_failure(text: str) -> bool:
    t = (text or "").lower()
    return any(h in t for h in _ENV_FAIL_HINTS)


def read_calls(path: Path, skill: str | None = None) -> dict:
    """세션 기록에서 도구 호출·결과·발화·최종 답을 뽑는다.

    **skill 을 주면 그 스킬이 발동한 지점부터만 읽는다.** 한 대화에서 여러 작업을
    하다 보면 앞선 작업의 실패까지 함께 세어 점수가 깎인다 (실측 · 긴 세션에서
    남의 실패 69건이 섞여 도구 사용이 5점에서 3점으로 내려갔다).
    """
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue

    # 대상 스킬이 발동한 자리를 찾아 그 뒤만 본다.
    #
    # **Skill 도구 호출만 본다.** 스킬 이름은 Bash 명령어 안에도 흔히 들어가서
    # (경로·grep·zip 이름 등) 본문을 뒤지면 엉뚱한 과거 작업을 경계로 잡는다
    # (실측 · 같은 이름이 Bash 에 100번 넘게 나와 8,000행 앞을 시작점으로 골랐다).
    # 같은 스킬을 여러 번 돌렸다면 **마지막 실행**을 본다.
    start = 0
    if skill:
        for i, d in enumerate(rows):
            c = (d.get("message") or {}).get("content")
            if not isinstance(c, list):
                continue
            for x in c:
                if not (isinstance(x, dict) and x.get("type") == "tool_use"):
                    continue
                if str(x.get("name")) != "Skill":
                    continue
                if str((x.get("input") or {}).get("skill") or "") == skill:
                    start = i

    calls, results, skills, final = [], {}, set(), ""
    prompt, started, ended = "", None, None
    for d in rows[start:]:
        msg = d.get("message") or {}
        ts = d.get("timestamp")
        content = msg.get("content")
        # 발화는 Skill 호출의 args 에서 가져온다.
        # 스킬이 발동하면 SKILL.md 본문이 user 메시지로 들어와, 그걸 집으면
        # 지침서가 "사람이 시킨 말" 로 실린다 (실측).
        if not isinstance(content, list):
            if isinstance(content, str) and msg.get("role") == "assistant":
                final = content
                ended = ts or ended
            continue
        for c in content:
            if not isinstance(c, dict):
                continue
            if c.get("type") == "tool_use":
                if started is None:
                    started = ts
                ended = ts or ended
                calls.append({"id": c.get("id"), "name": c.get("name"),
                              "input": c.get("input") or {}, "ts": ts})
                nm = str(c.get("name") or "")
                if nm == "Skill" or nm.lower().startswith("skill"):
                    v = (c.get("input") or {}).get("skill") or ""
                    if v:
                        skills.add(str(v))
                    if v == skill and not prompt:
                        prompt = str((c.get("input") or {}).get("args") or "")
            elif c.get("type") == "tool_result":
                body = c.get("content")
                text = body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)
                results[c.get("tool_use_id")] = {"error": bool(c.get("is_error")),
                                                 "text": text}
            elif c.get("type") == "text" and msg.get("role") == "assistant":
                # 마지막 데이터 호출 전까지만 답으로 본다 — 그 뒤는 평가·정리
                # 단계라, 끝까지 가면 평가자의 말이 "스킬의 답" 으로 실린다.
                final = c.get("text") or final
                ended = ts or ended
    # 최종 답 · 마지막 데이터 호출 이후 첫 긴 답을 쓴다
    last_data_ts = None
    for c in calls:
        if is_data_call(c["name"], c["input"]):
            last_data_ts = c.get("ts")
    # 마지막 데이터 호출 **직후** 나온 답을 쓴다. 뒤로 더 가면 평가·정리 단계의
    # 말이 섞인다 (실측 · 평가자가 보고서를 설명한 문장이 "스킬의 답" 으로 실렸다).
    if last_data_ts:
        picked, seen_after = "", 0
        for d in rows[start:]:
            msg = d.get("message") or {}
            if msg.get("role") != "assistant":
                continue
            ts = d.get("timestamp") or ""
            if ts < last_data_ts:
                continue
            c = msg.get("content")
            texts = ([c] if isinstance(c, str)
                     else [x.get("text") or "" for x in c
                           if isinstance(x, dict) and x.get("type") == "text"])
            for t in texts:
                if len(t.strip()) > 80 and not picked:
                    picked = t
            seen_after += 1
            if picked or seen_after > 40:
                break
        if picked:
            final = picked

    return {"calls": calls, "results": results, "skills": sorted(skills),
            "final": final, "prompt": prompt, "started": started, "ended": ended}


def check_compliance(run: dict, skill: str, version: str = "") -> dict:
    """규약을 지켜 호출했는가 · 궤적의 입력값을 그대로 본다.

    진영님 「스킬 로그 가이드」(Confluence)의 **실행 검사**를 옮긴 것이다.
    호출 횟수만 세면 "데이터는 받아왔지만 로그가 안 남은" 실행이 만점을 받는다 —
    그러면 누가 무엇을 조회했는지 나중에 추적할 수 없다.

    SaaS(MCP) 기준이다. DaaS 는 log_event.py 로 이벤트를 발행하므로 여기서
    재지 않는다 (궤적에 Bash 호출로만 보인다).
    """
    data = [c for c in run["calls"] if is_data_call(c["name"], c["input"])]
    mcp = [c for c in data if str(c["name"]).lower().startswith("mcp__listeningmind")]
    if not mcp:
        return {"checked": False, "items": []}

    miss_skills, miss_desc, miss_query, bad_name = [], [], [], []
    for c in mcp:
        inp = c["input"] or {}
        short = str(c["name"]).replace("mcp__ListeningMind__", "")
        if inp.get("is_skills") is not True:
            miss_skills.append(short)
        sd = inp.get("skill_desc")
        if not isinstance(sd, dict) or not sd.get("name"):
            miss_desc.append(short)
        elif sd.get("name") != skill or (version and str(sd.get("version")) != version):
            bad_name.append(f"{short}({sd.get('name')} {sd.get('version')})")
        if not str(inp.get("user_query") or "").strip():
            miss_query.append(short)

    def item(key, label, bad):
        return {
            "key": key,
            "label": label,
            "passed": not bad,
            "detail": (f"{len(bad)}/{len(mcp)}회 누락 · " + ", ".join(sorted(set(bad))[:4]))
            if bad else f"{len(mcp)}회 모두 적용",
        }

    return {
        "checked": True,
        "calls": len(mcp),
        "items": [
            item("is_skills", "is_skills · 스킬 호출 표시", miss_skills),
            item("skill_desc", "skill_desc · 스킬·버전 기록", miss_desc),
            item("skill_desc_match", "skill_desc 가 실제 스킬·버전과 같다", bad_name),
            item("user_query", "user_query · 사용자 발화 기록", miss_query),
        ],
    }


def score_tool_use(run: dict, skill: str) -> tuple:
    """5점에서 깎는다 · 어드민과 같은 감점 규칙."""
    data = [c for c in run["calls"] if is_data_call(c["name"], c["input"])]
    notes, blockers = [], []

    # 대상 스킬이 실제로 돌았는지 — 아니면 측정 자체가 무효다
    used = any(skill in s for s in run["skills"]) if run["skills"] else False
    if not used:
        others = ", ".join(run["skills"][:3])
        blockers.append(
            f"대상 스킬({skill})을 부른 기록이 없습니다"
            + (f" · 대신 {others}" if others else " · 스킬 호출이 보이지 않습니다")
        )

    if not data:
        notes.append("데이터 도구를 한 번도 부르지 않았습니다")
        return 1, notes, blockers, len(data)

    score = 5
    env_fail = real_fail = 0
    for c in run["calls"]:
        got = run["results"].get(c["id"]) or {}
        if got.get("error"):
            if is_env_failure(got.get("text", "")):
                env_fail += 1
            else:
                real_fail += 1
    if real_fail:
        score -= min(2, real_fail)
        notes.append(f"도구 호출 실패 {real_fail}건")
    if env_fail:
        notes.append(f"환경 문제로 실패 {env_fail}건 (감점 없음)")

    seen, dup = set(), 0
    for c in data:
        key = json.dumps({"n": c["name"], "i": c["input"]}, sort_keys=True,
                         ensure_ascii=False)
        if key in seen:
            dup += 1
        seen.add(key)
    if dup:
        score -= min(2, dup)
        notes.append(f"같은 호출 반복 {dup}건")

    if len(data) > 25:
        score -= 1
        notes.append(f"호출이 많습니다 ({len(data)}회)")

    # 로그 규약 · 데이터는 받아왔어도 기록이 빠지면 나중에 추적할 수 없다.
    # 횟수만 세면 그런 실행이 만점을 받으므로 여기서 함께 깎는다.
    comp = check_compliance(run, skill)
    if comp.get("checked"):
        broken = [i["label"] for i in comp["items"] if not i["passed"]]
        if broken:
            score -= min(2, len(broken))
            notes.append(f"로그 규약 미준수 {len(broken)}건 · " + ", ".join(broken))

    if not notes:
        notes.append(f"데이터 호출 {len(data)}회 · 감점 없음")
    return max(1, score), notes, blockers, len(data)


def trace_rows(run: dict) -> list:
    """보고서에 실을 호출 이력 · 데이터 조회와 실패만 남긴다.

    전부 실으면 파일 읽기·경로 찾기까지 수십 줄이 되어 읽히지 않는다.
    검수자가 보려는 것은 "어떤 데이터를 어떤 값으로 불렀나" 다.
    """
    rows = []
    for c in run["calls"]:
        got = run["results"].get(c["id"]) or {}
        data = is_data_call(c["name"], c["input"])
        if not data and not got.get("error"):
            continue
        inp = c["input"] or {}
        if data:
            brief = " · ".join(
                f"{k}={inp[k]}" for k in ("keyword", "gl", "limit", "num", "time_point")
                if k in inp
            )
            if "keywords" in inp:
                brief += f" · 키워드 {len(inp['keywords'])}개"
        else:
            brief = str(inp.get("command") or "")[:70]
        rows.append({
            "ts": (c.get("ts") or "")[11:19],
            "name": str(c["name"]).replace("mcp__ListeningMind__", ""),
            "brief": brief,
            "data": data,
            "error": bool(got.get("error")),
        })
    return rows


def artifacts(run: dict) -> list:
    """스킬이 만든 파일 · 중간 파일과 산출물을 모은다.

    **마지막 데이터 호출까지만 본다.** 그 뒤는 평가·정리 작업이라, 거기까지
    세면 평가 보고서 자신이나 무관한 파일이 산출물로 잡힌다 (실측).
    """
    import re
    last = 0
    for i, c in enumerate(run["calls"]):
        if is_data_call(c["name"], c["input"]):
            last = i
    # 데이터 호출 뒤 렌더까지는 보도록 여유를 조금 둔다
    window = run["calls"][: last + 12] if last else run["calls"]

    seen, out = set(), []
    pat = re.compile(r"[\w./\-가-힣]+\.(?:json|html|md|csv)")
    for c in window:
        got = run["results"].get(c["id"]) or {}
        for m in pat.findall(str(got.get("text") or "")):
            name = m.split("/")[-1]
            if name in seen or name.startswith("."):
                continue
            seen.add(name)
            out.append(name)
    return out[:40]




def latest_session() -> Path | None:
    root = Path.home() / ".claude" / "projects"
    files = sorted(root.glob("*/*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
    return files[0] if files else None


def main() -> int:
    ap = argparse.ArgumentParser(description="실행 궤적에서 도구 사용 점수를 매긴다")
    ap.add_argument("--skill", required=True, help="평가할 스킬 이름 (lm-...)")
    ap.add_argument("--session", help="세션 jsonl · 생략하면 가장 최근 것")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    path = Path(a.session) if a.session else latest_session()
    if not path or not path.exists():
        print("세션 기록을 찾지 못했습니다. --session 으로 경로를 주세요.")
        return 1

    run = read_calls(path, a.skill)
    score, notes, blockers, ndata = score_tool_use(run, a.skill)
    out = {
        "session": str(path),
        "tooluse": score,
        "data_calls": ndata,
        "total_calls": len(run["calls"]),
        "skills_fired": run["skills"],
        "notes": notes,
        "blockers": blockers,
        "prompt": run.get("prompt", "")[:600],
        "started": run.get("started"),
        "ended": run.get("ended"),
        "final_excerpt": (run["final"] or "")[:1500],
        "trace": trace_rows(run),
        "artifacts": artifacts(run),
        "compliance": check_compliance(run, a.skill),
    }
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    print(f"세션 · {path.name}")
    print(f"도구 사용 {score}/5  · 데이터 호출 {ndata}회 / 전체 {len(run['calls'])}회")
    for n in notes:
        print(f"  · {n}")
    for b in blockers:
        print(f"  [블로커] {b}")
    comp = check_compliance(run, a.skill)
    if comp["checked"]:
        print(f"로그 규약 · MCP {comp['calls']}회")
        for i in comp["items"]:
            print(f"  {'O' if i['passed'] else 'X'}  {i['label']} · {i['detail']}")
    if run["skills"]:
        print(f"발동한 스킬 · {', '.join(run['skills'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
