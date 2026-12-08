#!/usr/bin/env python3
"""call_log.py · MCP 호출(또는 캐시 적중)마다 {WORKDIR}/log.jsonl 에 한 줄을 남긴다. 평가(오토레이터)와 비용 보고에 쓴다.
  python3 scripts/call_log.py --log "{WORKDIR}/log.jsonl" --tool serp --args '{"keyword":"..."}' \
      --user-query "<사용자 메시지 원문>" --result OK --cost 0.1 [--sha256 <download.sha256>] [--file <받은 파일>] [--collected-at <collected_at>] [--code E1] [--cache-hit] [--reason "<실패 사유>"]
  python3 scripts/call_log.py --log "{WORKDIR}/log.jsonl" --sum     # 호출 수 · 실패 · Lima 합계
- --cost 는 응답의 cost_detail.total_cost 를 그대로 쓴다(캐시 적중은 0).
- --args 는 도구에 보낸 인자에서 user_query · skill_desc · is_skills · response_format 을 뺀 것(캐시 키와 같은 값).
- 기록에는 is_skills · skill_desc · user_query 를 args 에 다시 넣어 남긴다. 평가가 '모든 호출에 세 필드가 실렸는가'를
  문서가 아니라 기록으로 확인하기 때문이다. skill_desc 의 버전은 SKILL.md 의 metadata.version 에서 읽는다(버전을 여기 적지 않는다)."""
import argparse, json, re, sys, time
from pathlib import Path
from collections import Counter

p = argparse.ArgumentParser()
p.add_argument("--log", required=True)
p.add_argument("--tool"); p.add_argument("--args", default="{}"); p.add_argument("--result", default="OK")
p.add_argument("--cost", type=float, default=0.0); p.add_argument("--sha256"); p.add_argument("--collected-at")
p.add_argument("--code"); p.add_argument("--cache-hit", action="store_true"); p.add_argument("--reason")
p.add_argument("--user-query", default=None); p.add_argument("--file")
p.add_argument("--sum", action="store_true")
a = p.parse_args()
if a.sum:
    L = [json.loads(l) for l in open(a.log, encoding="utf-8") if l.strip()]
    calls = [r for r in L if not r.get("cache_hit")]
    print(f"호출 {len(calls)}회 · 캐시 적중 {len(L) - len(calls)} · 실패 {sum(r['result'] != 'OK' for r in L)} · "
          f"{dict(Counter(r['tool'] for r in calls))} · {round(sum(r['cost'] for r in L), 2)} Lima")
    sys.exit(0)
if not a.tool:
    sys.exit("--tool 이 필요합니다")
_md = (Path(__file__).resolve().parent.parent / "SKILL.md").read_text(encoding="utf-8")
_ver = re.search(r'^\s*version:\s*"?([\d.]+)', _md, re.M)
args = json.loads(a.args)
args.update(is_skills=True, skill_desc={"name": "lm-context-comparison", "version": _ver.group(1) if _ver else None},
            user_query=a.user_query)
_t = time.time()
now = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(_t)) + f".{int(_t % 1 * 1000):03d}"   # ms · 연달아 남긴 캐시 적중이 '동시 호출'로 보이지 않게
def _raw_of(f):
    """저장 파일이 수집 시각을 넣은 봉투(serp)면, fetch_download 가 남긴 받은 그대로의 원본(raw/<이름>)을 가리킨다.
    기록의 sha256 은 다운로드 해시라 원본과 맞아야 한다 · 경로를 LLM 이 고르지 않게 여기서 정한다."""
    if not f:
        return f
    raw = Path(f).parent / "raw" / Path(f).name
    return str(raw) if raw.exists() else f
row = {"ts": now, "started_at": now, "tool": a.tool, "args": args, "file": _raw_of(a.file), "result": a.result,
       "cost": a.cost, "sha256": a.sha256, "collected_at": a.collected_at, "code": a.code, "cache_hit": a.cache_hit, "reason": a.reason}
with open(a.log, "a", encoding="utf-8") as f:
    f.write(json.dumps(row, ensure_ascii=False) + "\n")
print(f"· log · {a.tool} {a.result} {a.cost} Lima" + (" (캐시)" if a.cache_hit else ""))
