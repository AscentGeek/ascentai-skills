#!/usr/bin/env python3
"""run_cases.py · 자가진단 케이스를 케이스마다 **새 대화**(claude -p)로 실제 MCP 에 돌린다.

    python3 run_cases.py <round_dir> <skill_zip> [--only c01,c04]

- 케이스 폴더마다 .claude/skills/<스킬> 에 zip 을 풀어 프로젝트 스킬로 둔다 (대화마다 격리).
- 순서대로 하나씩 돈다 (API 키 동시 호출 1개 제한).
- 견적 확인처럼 스킬이 설계상 묻고 멈추면, 정상 케이스에 한해 "네, 진행해 주세요." 로 이어 간다 (최대 2회).
- 끝나면 호스트 대화 기록에서 log.jsonl 을 만든다 (make_log.py) · 답변은 reply_<턴>.md 로 남긴다.
"""
import json, os, pathlib, shutil, subprocess, sys, time, uuid, zipfile

HERE = pathlib.Path(__file__).resolve().parent
RD = pathlib.Path(sys.argv[1]).resolve()
ZIP = pathlib.Path(sys.argv[2]).resolve()
ONLY = None
if "--only" in sys.argv:
    ONLY = set(sys.argv[sys.argv.index("--only") + 1].split(","))
SKILL = "lm-ai-overview-tracker"
APPEND = ""
FOLLOW = "네, 진행해 주세요."
EV = pathlib.Path(__file__).resolve().parent.parent

CASES = json.loads((RD / "plan.json").read_text(encoding="utf-8"))


def env():
    e = dict(os.environ)
    for k in list(e):
        if k.startswith(("CLAUDE_CODE_SESSION", "CLAUDE_CODE_REMOTE_SESSION", "ORCA_", "CLAUDECODE")):
            e.pop(k, None)
    return e


def claude(cwd, msg, sid, resume):
    cmd = ["claude", "-p", msg, "--permission-mode", "bypassPermissions", "--output-format", "json"]
    cmd += ["--resume", sid] if resume else ["--session-id", sid]
    t0 = time.time()
    p = subprocess.run(cmd, cwd=cwd, env=env(), capture_output=True, text=True, timeout=2400)
    try:
        out = json.loads(p.stdout)
        txt = out.get("result", "")
    except json.JSONDecodeError:
        out, txt = {}, p.stdout + p.stderr
    return txt, round(time.time() - t0), out


def transcript(sid):
    hits = list((pathlib.Path.home() / ".claude" / "projects").rglob(f"{sid}.jsonl"))
    return hits[0] if hits else None


def lm_called(tr, skip):
    """대화 기록에 ListeningMind ai_overview · serp 실제 호출(tool_use)이 있는가."""
    for ln in tr.read_text(encoding="utf-8").splitlines()[skip:]:
        try:
            m = (json.loads(ln).get("message") or {})
        except json.JSONDecodeError:
            continue
        c = m.get("content")
        if isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "tool_use"
                                       and b.get("name", "").endswith(("ai_overview", "serp")) for b in c):
            return True
    return False


def install(d):
    sk = d / ".claude" / "skills"
    if (sk / SKILL).exists():
        shutil.rmtree(sk / SKILL)
    sk.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ZIP) as zf:
        zf.extractall(sk)


def main():
    state_f = RD / "run_state.json"
    state = json.loads(state_f.read_text()) if state_f.exists() else {}
    for c in CASES:
        n = c["n"]
        if ONLY and n not in ONLY:
            continue
        d = RD / "cases" / (c.get("same_dir_as") or n)
        d.mkdir(parents=True, exist_ok=True)
        if not c.get("same_dir_as"):
            install(d)
            for src, dst in (c.get("copy") or {}).items():
                s, t = (pathlib.Path(src) if pathlib.Path(src).is_absolute() else EV / src), d / dst
                if s.is_dir():
                    shutil.copytree(s, t, dirs_exist_ok=True)
                else:
                    t.parent.mkdir(parents=True, exist_ok=True); shutil.copy(s, t)
        if c.get("resume_of"):
            sid = state[c["resume_of"]]["sid"]
            tr = transcript(sid)
            skip = len(tr.read_text(encoding="utf-8").splitlines()) if tr else 0
            resume = True
        else:
            sid, skip, resume = str(uuid.uuid4()), 0, False
        turns = []
        msg = c["msg"]
        for t in range(1 + (c.get("follow", 0))):
            print(f"▶ {n} turn {t + 1} · {msg[:60]}", flush=True)
            txt, secs, out = claude(d, msg, sid, resume or t > 0)
            (d / f"reply_{n}_{t + 1}.md").write_text(f"# {n} turn {t + 1} ({secs}s)\n\n> {msg}\n\n{txt}\n", encoding="utf-8")
            turns.append({"msg": msg, "secs": secs, "cost_usd": out.get("total_cost_usd"), "reply_head": txt[:300]})
            print(f"  {secs}s · {txt[:160]!r}", flush=True)
            # 산출물이 아직 없으면 이어 간다 (설계상 견적·주장 목록 확인에서 멈춘 경우)
            made = [p for p in d.rglob("aio_*.csv") if ".claude" not in p.parts]
            tr_now = transcript(sid)
            called = bool(tr_now) and lm_called(tr_now, skip)
            import re as _re
            if c.get("follow_if") and _re.search(c["follow_if"], txt or "") and t == 0:
                msg = c.get("follow_msg") or FOLLOW
                continue
            if c.get("follow") and not made and not called:
                msg = c.get("follow_msg") or FOLLOW
                continue
            break
        tr = transcript(sid)
        logname = c.get("logname", "log.jsonl")
        if tr:
            subprocess.run([sys.executable, str(HERE / "make_log.py"), str(tr), str(d), "-o", str(d / logname),
                            "--skip-lines", str(skip)], check=False)
            shutil.copy(tr, d / f"transcript_{n}.jsonl")
        state[n] = {"sid": sid, "dir": str(d), "turns": turns, "transcript": str(tr) if tr else None}
        state_f.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print("done", flush=True)


if __name__ == "__main__":
    main()
