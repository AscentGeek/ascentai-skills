#!/usr/bin/env python3
"""make_log.py · Claude Code 대화 기록(transcript .jsonl)에서 자가진단용 log.jsonl 을 만든다.

LLM 이 스스로 적은 기록이 아니라 호스트가 남긴 대화 기록에서 뽑는다 — 실제로 나간 호출 인자와
실제로 받은 응답 봉투를 그대로 옮긴다.

    python3 make_log.py <transcript.jsonl> <case_dir> -o <log.jsonl> [--skip-lines N]

한 줄 = ListeningMind 도구 호출 하나:
  tool · args(보낸 인자 그대로) · started_at · result(봉투 result/reason) · cost(cost_detail.total_cost)
  · sha256(download.sha256) · file(케이스 폴더에서 그 sha256 을 가진 파일) · item_count
"""
import argparse, hashlib, json, pathlib, sys

LM = ("intent_finder", "keyword_info", "cluster_finder", "path_finder", "trend_finder", "ai_overview", "serp")


def text_of(content):
    if isinstance(content, str):
        return content
    out = []
    for b in content or []:
        if isinstance(b, dict) and b.get("type") == "text":
            out.append(b.get("text", ""))
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("transcript"); ap.add_argument("case_dir")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--skip-lines", type=int, default=0, help="이 줄 수 다음부터만 본다 (같은 대화의 다음 턴만 기록할 때)")
    a = ap.parse_args()
    lines = pathlib.Path(a.transcript).read_text(encoding="utf-8").splitlines()[a.skip_lines:]
    calls, results = [], {}
    for ln in lines:
        try:
            e = json.loads(ln)
        except json.JSONDecodeError:
            continue
        msg = e.get("message") or {}
        for b in msg.get("content") or [] if isinstance(msg.get("content"), list) else []:
            if b.get("type") == "tool_use" and b.get("name", "").rsplit("__", 1)[-1] in LM:
                calls.append({"id": b["id"], "tool": b["name"], "args": b.get("input", {}), "started_at": e.get("timestamp")})
            elif b.get("type") == "tool_result":
                results[b.get("tool_use_id")] = (text_of(b.get("content")), b.get("is_error", False))
    # 케이스 폴더 파일 sha256 색인
    idx = {}
    for p in pathlib.Path(a.case_dir).rglob("*.json"):
        if ".claude" in p.parts:
            continue
        try:
            idx.setdefault(hashlib.sha256(p.read_bytes()).hexdigest(), str(p.relative_to(a.case_dir)))
        except OSError:
            pass
    out = []
    for c in calls:
        txt, is_err = results.get(c["id"], ("", True))
        rec = {"tool": c["tool"], "args": c["args"], "started_at": c["started_at"]}
        env = None
        try:
            env = json.loads(txt)
        except (json.JSONDecodeError, TypeError):
            pass
        if isinstance(env, dict):
            rec["result"] = f"{env.get('result')} {env.get('reason', '')}".strip()
            cd = env.get("cost_detail") or {}
            rec["cost"] = cd.get("total_cost")
            dl = env.get("download") or {}
            if dl.get("sha256"):
                rec["sha256"] = dl["sha256"]
                rec["item_count"] = dl.get("item_count")
                if dl["sha256"] in idx:
                    rec["file"] = idx[dl["sha256"]]
                else:
                    rec["file"] = "(내려받은 파일 없음)"
        else:
            rec["result"] = ("ERROR " if is_err else "") + (txt or "")[:300]
        out.append(rec)
    pathlib.Path(a.out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out), encoding="utf-8")
    print(f"{a.out}: 호출 {len(out)}건 · 비용 {sum(float(r.get('cost') or 0) for r in out)}")


if __name__ == "__main__":
    sys.exit(main())
