#!/usr/bin/env python3
"""verify.py <case_dir> · 스킬 before_after.csv 를 독립 oracle(tests/testset/oracle.py)로 merged.json 에서 다시 계산해 대조하고,
log.jsonl 에서 호출·비용, issues.csv 에서 기준월±1·관련성·[추정] 라벨을 센다. JSON 한 줄을 낸다."""
import csv, glob, json, pathlib, subprocess, sys, tempfile
ORA = "/Users/ascentkorea/git/ascent-skills-saas-AR-59/skills/campaign-before-after/tests/testset/oracle.py"
d = pathlib.Path(sys.argv[1])
res = {"case": d.name}
calls, cost, tools = 0, 0.0, []
for f in d.glob("log*.jsonl"):
    for ln in f.read_text().splitlines():
        try: e = json.loads(ln)
        except Exception: continue
        t = e.get("tool") or e.get("name") or ""
        if t:
            calls += 1; tools.append(t.split("__")[-1])
            c = e.get("cost") or (e.get("cost_detail") or {}).get("total_cost") or 0
            try: cost += float(c)
            except Exception: pass
res.update(calls=calls, tools=tools, cost=cost)
outs = sorted(glob.glob(str(d / "cba_work/*/out/before_after.csv")))
if not outs:
    res["table"] = "none"; print(json.dumps(res, ensure_ascii=False)); sys.exit()
ba = outs[-1]; wd = pathlib.Path(ba).parent.parent
res["work"] = str(pathlib.Path(ba).parent)
rows = list(csv.DictReader(open(ba, encoding="utf-8")))
base = rows[0]["base_month"]; res["base_month"] = base; res["base_basis"] = rows[0]["base_basis"]
cat = next((r["keyword"] for r in rows if r["role"] == "category"), None)
merged = wd / "merged.json"
tmp = tempfile.mktemp(suffix=".csv")
cmd = ["python3", ORA, str(merged), "--base", base, "-o", tmp] + (["--category", cat] if cat else [])
subprocess.run(cmd, capture_output=True)
ora = {r["keyword"]: r for r in csv.DictReader(open(tmp, encoding="utf-8"))}
cmp_n, bad = 0, []
for r in rows:
    o = ora.get(r["keyword"])
    if not o: continue
    for k in ("pre_sum", "post_sum", "pre_months", "post_months", "lift", "post_yoy", "excess_vs_category_pp"):
        a, b = r.get(k, ""), o.get(k, "")
        if a == "" and b == "": continue
        cmp_n += 1
        try:
            if abs(float(a) - float(b)) > (0.05 if k.startswith("excess") else 1e-4): bad.append((r["keyword"], k, a, b))
        except ValueError:
            if a != b: bad.append((r["keyword"], k, a, b))
res.update(compared=cmp_n, mismatches=bad[:10], rows=len(rows))
iss = glob.glob(str(wd / "out/issues.csv"))
if iss:
    ir = list(csv.DictReader(open(iss[0], encoding="utf-8")))
    shown = [x for x in ir if x["relevance"] == "brand_related" and x["timing"] == "in_window"]
    res.update(issues=len(ir), brand_related_in_window=len(shown),
               labels=sorted({x["label"] for x in ir}), window_dates=(min((x["recorded_at"] for x in shown), default=""), max((x["recorded_at"] for x in shown), default="")))
sp = glob.glob(str(wd / "out/spikes.csv"))
if sp:
    res["spikes_top"] = [(x.get("keyword"), x.get("spike_month") or x.get("month"), x.get("ratio")) for x in list(csv.DictReader(open(sp[0], encoding="utf-8")))[:4]]
print(json.dumps(res, ensure_ascii=False))
