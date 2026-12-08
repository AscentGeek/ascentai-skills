#!/usr/bin/env python3
"""run_example.py · 예시 리포트를 만드는 동안 사람(LLM)이 할 일을 최소로 줄인다.

    EVAL_DIR=<작업 폴더> SKILL_DIR=<스킬 zip 또는 폴더> \
      python3 run_example.py --seed "ダウンジャケット" --gl jp --lang jp

**MCP 는 이 스크립트가 못 부른다.** 도구 호출은 LLM 만 할 수 있다. 그래서 이
스크립트는 호출을 대신하지 않고, 호출 **말고 전부**를 한다 —

  · 다음에 무엇을 불러야 하는지 한 줄로 알려준다
  · 그 호출의 파라미터를 파일로 깔아 둔다 (LLM 은 파일을 읽어 그대로 보낸다)
  · 응답을 받으면 내려받기 · sha256 확인 · 캐시 저장 · 전달 확인까지 한다
  · 다 끝나면 brief 까지 만들어 둔다

왜 이렇게까지 하나 · 예시를 3국가 만들려면 왕복이 20번을 넘는데, 그중 대부분이
"키워드 1,000개를 그대로 옮겨 적는" 일이다. 옮겨 적다 틀리면 그 키워드는 검색량을
잃는다(v1.9.1 이 check-sent 를 넣은 이유). 사람이 하는 부분을 **파일 경로 하나
읽고 그대로 보내기**로 줄이면 틀릴 자리가 사라진다.

상태는 `<작업 폴더>/state.json` 에 남는다. 중간에 끊겨도 같은 명령으로 이어간다.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

EV = Path(os.environ.get("EVAL_DIR", ".")).resolve()
SKD = Path(os.environ.get("SKILL_DIR", ""))

if SKD.suffix == ".zip" and SKD.is_file():
    tmp = Path(tempfile.mkdtemp(prefix="runex-"))
    with zipfile.ZipFile(SKD) as zf:
        zf.extractall(tmp)
    roots = [d for d in tmp.iterdir() if d.is_dir()]
    SKD = roots[0] if len(roots) == 1 else tmp
if not SKD.is_dir():
    sys.exit("SKILL_DIR 이 필요합니다 · SKILL_DIR=<스킬 zip 또는 폴더>")

SCRIPTS = SKD / "scripts"
STATE = EV / "state.json"


def sh(*args: str) -> tuple[int, str]:
    p = subprocess.run([sys.executable, *args], capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr).strip()


def load_state() -> dict:
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}


def save_state(s: dict) -> None:
    STATE.write_text(json.dumps(s, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def tell(step: str, body: str) -> None:
    """LLM 에게 줄 지시 · 이 블록만 읽고 그대로 하면 된다."""
    print(f"\n{'─' * 62}\n▶ 다음에 할 일 · {step}\n{'─' * 62}")
    print(body.rstrip())
    print("─" * 62)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--gl", required=True, choices=["kr", "jp", "us"])
    ap.add_argument("--lang", required=True, choices=["kr", "jp", "us"])
    ap.add_argument("--skill", default="lm-search-cluster")
    ap.add_argument("--version", default="")
    ap.add_argument("--date", default="")
    # 응답을 받은 뒤 이 옵션으로 다시 부르면 그 단계를 마무리한다
    ap.add_argument("--got", help="방금 받은 응답 종류 (cluster · kw · serp)")
    ap.add_argument("--url", help="download.browser_download_url")
    ap.add_argument("--sha256", help="download.sha256")
    ap.add_argument("--expect", type=int, help="download.item_count")
    ap.add_argument("--collected-at", help="serp 응답의 collected_at")
    ap.add_argument("--code", help="serp 근거 코드 (E1 등)")
    a = ap.parse_args()

    EV.mkdir(parents=True, exist_ok=True)
    (EV / "serp").mkdir(exist_ok=True)
    st = load_state()
    st.setdefault("seed", a.seed)
    st.setdefault("gl", a.gl)
    st.setdefault("lang", a.lang)

    version = a.version or st.get("version") or ""
    if not version:
        import re
        # 빌드된 스킬은 SKILL.md 에 version 이 박혀 있고, **소스는 없다**
        # (AGENTS.md §7 · 빌드가 skill.yaml 에서 주입한다). 소스로 돌릴 때는
        # skill.yaml 을 본다 — 못 찾고 0.0.0 으로 보내면 호출 기록이 틀린다.
        md = (SKD / "SKILL.md").read_text(encoding="utf-8", errors="replace")
        m = re.search(r'^version:\s*"?([0-9][^"\s]*)"?', md, re.M)
        if not m:
            y = SKD / "skill.yaml"
            if y.is_file():
                m = re.search(r'^version:\s*"?([0-9][^"\s]*)"?',
                              y.read_text(encoding="utf-8", errors="replace"), re.M)
        if not m:
            sys.exit("version 을 찾지 못했습니다 — --version 으로 직접 넘기세요 "
                     "(0.0.0 으로 호출하면 사용 기록이 틀립니다)")
        version = m.group(1)
    st["version"] = version
    desc = {"name": a.skill, "version": version}

    # ── 응답 받은 뒤 마무리 ───────────────────────────────────────
    if a.got == "cluster":
        out = EV / "lm_cluster.json"
        rc, msg = sh(str(SCRIPTS / "fetch_download.py"), "--url", a.url,
                     "--sha256", a.sha256, "--out", str(out))
        print(msg)
        if rc:
            return rc
        params = {"keyword": a.seed, "gl": a.gl, "data_type": "all", "hop": 2,
                  "limit": 10000, "orientation": "UNDIRECTED", "time_point": "curr"}
        pf = EV / "_cluster_params.json"
        pf.write_text(json.dumps(params, ensure_ascii=False), encoding="utf-8")
        print(sh(str(SCRIPTS / "mcp_cache.py"), "store", "cluster_finder",
                 "--params-file", str(pf), "--file", str(out))[1])
        rc, msg = sh(str(SCRIPTS / "scl.py"), "enrich-plan", "--cluster", str(out),
                     "--gl", a.gl, "--seed", a.seed, "--out", str(EV / "kw_params.json"))
        print(msg)
        st["stage"] = "kw"
        st["kw_done"] = []
        st["kw_total"] = len(list(EV.glob("kw_params_*.json")))
        save_state(st)

    elif a.got == "kw":
        n = len(st.get("kw_done", [])) + 1
        out = EV / f"lm_keyword_info_{n}.json"
        args = [str(SCRIPTS / "fetch_download.py"), "--url", a.url,
                "--sha256", a.sha256, "--out", str(out)]
        if a.expect:
            args += ["--expect", str(a.expect)]
        rc, msg = sh(*args)
        print(msg)
        if rc:
            return rc
        pf = EV / f"kw_params_{n}.json"
        print(sh(str(SCRIPTS / "mcp_cache.py"), "store", "keyword_info",
                 "--params-file", str(pf), "--file", str(out))[1])
        # 전달 확인 · 빠진 키워드가 있으면 그것만 다시 부르게 한다
        rc, msg = sh(str(SCRIPTS / "scl.py"), "check-sent", "--params", str(pf),
                     "--resp", str(out), "--out", str(EV / f"kw_params_{n}r.json"))
        print(msg)
        st.setdefault("kw_done", []).append(n)
        save_state(st)

    elif a.got == "serp":
        out = EV / "serp" / f"serp_{a.code}.json"
        args = [str(SCRIPTS / "fetch_download.py"), "--url", a.url,
                "--sha256", a.sha256, "--out", str(out)]
        if a.collected_at:
            args += ["--collected-at", a.collected_at]
        rc, msg = sh(*args)
        print(msg)
        if rc:
            return rc
        st.setdefault("serp_done", []).append(a.code)
        save_state(st)

    # ── 다음에 할 일을 알려준다 ──────────────────────────────────
    stage = st.get("stage", "cluster")

    if stage == "cluster":
        tell("cluster_finder 를 1회 부른다", f"""
도구 · cluster_finder
파라미터
{json.dumps({"keyword": a.seed, "gl": a.gl, "data_type": "all", "hop": 2,
             "limit": 10000, "orientation": "UNDIRECTED", "time_point": "curr",
             "response_format": "download_url", "is_skills": True,
             "skill_desc": desc}, ensure_ascii=False, indent=2)}
user_query · 사용자 발화를 그대로

받은 뒤
  python3 {Path(__file__).name} --seed "{a.seed}" --gl {a.gl} --lang {a.lang} \\
    --got cluster --url "<browser_download_url>" --sha256 "<sha256>"
""")
        return 0

    if stage == "kw":
        done = set(st.get("kw_done", []))
        # kw_params_2r.json(빠진 것 재조회용)은 묶음이 아니다 — 숫자로만 끝나는 것만 센다
        batches = sorted(
            (q for q in EV.glob("kw_params_*.json")
             if q.stem.rsplit("_", 1)[1].isdigit()),
            key=lambda q: int(q.stem.rsplit("_", 1)[1]))
        nxt = next((q for q in batches
                    if int(q.stem.rsplit("_", 1)[1]) not in done), None)
        if nxt is not None:
            n = int(nxt.stem.rsplit("_", 1)[1])
            kws = json.loads(nxt.read_text(encoding="utf-8"))["keywords"]
            tell(f"keyword_info 묶음 {n}/{len(batches)} 를 부른다", f"""
**{nxt.name} 을 Read 해서 `keywords` 배열을 글자 그대로 보낸다** (키워드 {len(kws):,}개).
손으로 고치거나 줄이지 않는다 — 틀리면 그 키워드는 검색량을 잃는다.

도구 · keyword_info
  keywords · {nxt}  의 배열 그대로
  gl · {a.gl} · data_type · all
  response_format · download_url · is_skills · true
  skill_desc · {json.dumps(desc, ensure_ascii=False)}

받은 뒤
  python3 {Path(__file__).name} --seed "{a.seed}" --gl {a.gl} --lang {a.lang} \\
    --got kw --url "<browser_download_url>" --sha256 "<sha256>" --expect <item_count>
""")
            return 0
        # 묶음이 다 끝났으면 plan
        # 재조회 응답(lm_keyword_info_2r.json)까지 모두 넘긴다 — 빼면 그 키워드는 검색량을 잃는다
        infos = ",".join(str(q) for q in sorted(
            EV.glob("lm_keyword_info_*.json"), key=lambda q: q.name))
        rc, msg = sh(str(SCRIPTS / "scl.py"), "plan",
                     "--cluster", str(EV / "lm_cluster.json"), "--info", infos,
                     "--seed", a.seed, "--gl", a.gl, "--lang", a.lang,
                     "--date", a.date or st.get("date", ""), "--out", str(EV / "plan.json"))
        print(msg)
        if rc:
            return rc
        st["stage"] = "serp"
        save_state(st)
        stage = "serp"

    if stage == "serp":
        plan = json.loads((EV / "plan.json").read_text(encoding="utf-8"))
        want = [e["code"] for e in plan.get("evidence", [])]
        done = set(st.get("serp_done", []))
        left = [c for c in want if c not in done]
        if left:
            code = left[0]
            ev = next(e for e in plan["evidence"] if e["code"] == code)
            tell(f"serp · {code} ({len(done) + 1}/{len(want)})", f"""
도구 · serp
{json.dumps({"keyword": ev["keyword"], "gl": a.gl, "num": 10,
             "response_format": "download_url", "is_skills": True,
             "skill_desc": desc}, ensure_ascii=False, indent=2)}

받은 뒤
  python3 {Path(__file__).name} --seed "{a.seed}" --gl {a.gl} --lang {a.lang} \\
    --got serp --code {code} --url "<browser_download_url>" \\
    --sha256 "<sha256>" --collected-at "<응답의 collected_at>"
""")
            return 0
        # SERP 가 다 모였으면 evidence · brief
        print(sh(str(SCRIPTS / "scl.py"), "serp-trim", "--plan", str(EV / "plan.json"),
                 "--serp-dir", str(EV / "serp"), "--out", str(EV / "evidence.json"))[1])
        print(sh(str(SCRIPTS / "scl.py"), "brief", "--plan", str(EV / "plan.json"),
                 "--evidence", str(EV / "evidence.json"), "--out", str(EV / "brief.md"))[1])
        st["stage"] = "write"
        save_state(st)
        tell("요약·마케팅 할 일을 쓴다 (MCP 호출 없음)", f"""
{EV / 'brief.md'} 를 Read 하고 marketing_raw.json 을 쓴다.
형식과 규칙은 스킬의 references/workflow.md Step 5 를 따른다.

쓴 뒤 렌더까지 한 번에
  python3 "{SCRIPTS / 'scl.py'}" render \\
    --plan "{EV / 'plan.json'}" --evidence "{EV / 'evidence.json'}" \\
    --analysis "{EV / 'marketing_raw.json'}" --lang {a.lang} --host claude \\
    --lm-server "ListeningMind MCP Server" --out "{EV / 'report.html'}"
  python3 "{SCRIPTS / 'check_report.py'}" "{EV / 'report.html'}"
""")
        return 0

    print(f"  단계 '{stage}' · 할 일이 없습니다. state.json 을 확인하세요.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
