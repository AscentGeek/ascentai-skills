#!/usr/bin/env python3
"""호출 하나를 log.jsonl 에 한 줄로 남긴다 (checks.py P1·P2 가 읽는 형식)."""
import argparse, hashlib, json, os, sys, time

p = argparse.ArgumentParser()
p.add_argument("tool")
p.add_argument("--args", required=True, help="MCP 에 실제로 보낸 인자 JSON (is_skills·skill_desc·user_query 포함)")
p.add_argument("--result", default="OK")
p.add_argument("--reason", default="")
p.add_argument("--cost", type=float, default=0.0)
p.add_argument("--file", default="")        # 받은 응답 파일 (케이스 폴더 기준 상대경로)
p.add_argument("--started-at", default="")  # ms 단위 · 비우면 현재 시각
p.add_argument("--log", default="log.jsonl")
a = p.parse_args()

rec = {
    "tool": a.tool,
    "args": json.loads(a.args),
    "result": a.result,
    "started_at": a.started_at or f"{time.time():.3f}",
    "cost": a.cost,
}
if a.reason: rec["reason"] = a.reason
if a.file:
    rec["file"] = a.file
    fp = os.path.join(os.path.dirname(os.path.abspath(a.log)) or ".", a.file)
    if os.path.exists(fp):
        rec["sha256"] = hashlib.sha256(open(fp, "rb").read()).hexdigest()
with open(a.log, "a", encoding="utf-8") as f:
    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
print(f"logged {a.tool} · {a.result} · {a.cost} Lima")
