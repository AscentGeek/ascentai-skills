#!/usr/bin/env python3
"""verify_brand_path.py · lm-search-flow 가 새로 쓴 브랜드 경로 계산이 lm-brand-strategy 와 같은 숫자를 내는지 대조한다.

lm-brand-strategy 의 계산은 analyze.py 안에 시장 분석과 묶여 있어 따로 실행할 수 없다. 그 스킬은 고치지 않으므로,
여기서는 analyze.py 소스에서 「경로」 구간만 읽어 같은 입력으로 실행하고 flow.py 의 결과와 비교한다.
구간 표시(주석)가 바뀌면 이 검사는 실패로 끝난다 — 그때는 두 계산을 사람이 다시 맞춰 본다.

  python3 eval/search-flow/verify_brand_path.py --category <카테고리 시드 경로> --seed <시드> --brands <brands.json> \
      [--own-a <A 경로> --own-b <B 경로> --a <A> --b <B>]
exit 0 = 같음 · 1 = 다름
"""
import argparse, collections, json, os, re, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BS = ROOT / "skills" / "brand-strategy" / "scripts"
FLOW = ROOT / "skills" / "search-flow" / "scripts" / "flow.py"
sys.path.insert(0, str(BS))
from lmkit import Run, jload  # noqa: E402


def bs_paths(run_dir):
    """analyze.py 의 경로 구간을 그대로 실행해 out['paths'] 를 얻는다."""
    src = (BS / "analyze.py").read_text(encoding="utf-8")
    m = re.search(r"\n    # -+ 경로 -+\n(.*?\n    out\['paths'\] = pth\n)", src, re.S)
    if not m:
        sys.exit("❌ analyze.py 에서 경로 구간을 찾지 못했습니다 · 그 스킬의 구조가 바뀌었습니다")
    body = "\n".join(l[4:] if l.startswith("    ") else l for l in m.group(1).split("\n"))
    X = Run(run_dir)
    env = dict(X=X, F=X.cfg["files"], OWN=X.subject, jload=jload, collections=collections, os=os, out={})
    exec(body, env)
    return env["out"]["paths"]


def run_flow(*args):
    r = subprocess.run([sys.executable, str(FLOW), *args], capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stdout + r.stderr)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--category"); p.add_argument("--seed"); p.add_argument("--brands")
    p.add_argument("--own-a"); p.add_argument("--own-b"); p.add_argument("--a"); p.add_argument("--b")
    a = p.parse_args()
    bad = 0
    with tempfile.TemporaryDirectory() as td:
        if a.category:
            spec = json.load(open(a.brands, encoding="utf-8"))
            # 시드를 지나는 경로만 · analyze.py 는 카테고리 말이 없는 경로를 맨 앞부터 세므로 입력을 맞춘다
            raw = jload(a.category); raw = raw.get("data") if isinstance(raw, dict) else raw
            json.dump([q for q in raw if a.seed in q], open(f"{td}/cat.json", "w", encoding="utf-8"), ensure_ascii=False)
            json.dump({"subject": next(iter(spec)), "mode": "category", "brands": spec,
                       "category_regex": "^" + re.escape(a.seed) + "$", "files": {"paths": {"category": ["cat.json"]}}},
                      open(f"{td}/config.json", "w", encoding="utf-8"), ensure_ascii=False)
            ref = bs_paths(td)["category"]
            run_flow("brands", "--paths", f"{td}/cat.json", "--seed", a.seed, "--gl", "kr", "--brands", a.brands, "--out", f"{td}/q2.json")
            got = json.load(open(f"{td}/q2.json", encoding="utf-8"))
            mine = {r["brand"]: r["routes"] for r in got["brands"] if r["routes"]}
            ok = mine == ref["routes"] and got["reach"] == ref["with_brand"]
            bad += not ok
            print(f"{'✓' if ok else '✗'} 논브랜드 → 브랜드 · 닿는 경로 {got['reach']} vs {ref['with_brand']} · 길 {mine} vs {ref['routes']}")
        if a.own_a:
            spec = {a.a: [a.a], a.b: [a.b]}
            for tag, f, src, dst, extra in (("ab", a.own_a, a.a, a.b, []), ("ba", a.own_b, a.b, a.a, [])):
                if not f:
                    continue
                json.dump({"subject": src, "mode": "brand", "brands": spec, "files": {"paths": {"own": [os.path.abspath(f)]}}},
                          open(f"{td}/config.json", "w", encoding="utf-8"), ensure_ascii=False)
                ref = bs_paths(td)["own"][0]
                args = ["hypo", "--a", src, "--b", dst, "--gl", "kr", "--paths-a", f, "--out", f"{td}/q4.json"]
                run_flow(*args)
                got = json.load(open(f"{td}/q4.json", encoding="utf-8"))["ab"]
                rh = [list(x) for x in ref["hops"].get(dst, [])]
                ok = got["fwd"] == ref["fwd"] and got["routes"] == ref["routes"].get(dst, 0) and sorted(map(tuple, got["hops"])) == sorted(map(tuple, rh))
                bad += not ok
                print(f"{'✓' if ok else '✗'} {src} → {dst} · 출발 {got['fwd']} vs {ref['fwd']} · 길 {got['routes']} vs {ref['routes'].get(dst, 0)} · 넘어가는 지점 {'같음' if sorted(map(tuple, got['hops'])) == sorted(map(tuple, rh)) else '다름'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
