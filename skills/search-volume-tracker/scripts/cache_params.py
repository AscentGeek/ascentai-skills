#!/usr/bin/env python3
"""cache_params.py · keyword_info 캐시 키용 파라미터 파일을 만든다 (1.0.0 추가).

mcp_cache.py 는 lookup 과 store 의 --params 가 **바이트까지 같아야** 적중한다. 1,000개 배열을
LLM 이 두 번 옮겨 적으면 한 글자만 달라도 다음 실행에서 같은 데이터를 다시 산다. 그래서 배치마다
파라미터를 파일로 깔아 두고, lookup·store 양쪽에 같은 --params-file 을 넘기게 한다.

넣는 것은 데이터를 정하는 값뿐이다 · keywords · gl · data_type.
user_query · is_skills · skill_desc · response_format 은 캐시 키가 아니므로 넣지 않는다.

    python3 cache_params.py request.json                       # → params_1.json, params_2.json …
    python3 cache_params.py --probe 냉이 --gl kr -o params_probe.json   # 정기 모드 기준월 확인 1개
"""
import argparse
import json
import pathlib
import sys


def write(path: pathlib.Path, keywords, gl, data_type):
    body = {"keywords": list(keywords), "gl": gl, "data_type": data_type}
    path.write_text(json.dumps(body, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("request", nargs="?", help="parse_input.py 또는 diff_previous.py request 가 만든 request.json")
    ap.add_argument("--probe", help="기준월 확인용 키워드 하나")
    ap.add_argument("--gl", choices=("kr", "jp", "us"))
    ap.add_argument("--data-type", default="ads_info", choices=("ads_info", "all"))
    ap.add_argument("--outdir", default=None, help="params_N.json 을 둘 폴더 (기본: request.json 옆)")
    ap.add_argument("-o", "--out", default="params_probe.json", help="--probe 일 때 출력 파일")
    a = ap.parse_args()

    if a.probe:
        if not a.gl:
            sys.exit("--probe 에는 --gl 이 필요합니다 (등록 설정의 시장을 그대로)")
        p = write(pathlib.Path(a.out), [a.probe], a.gl, a.data_type)
        print(f"✓ {p} · keyword 1 · gl {a.gl} · {a.data_type}")
        return 0
    if not a.request:
        sys.exit("request.json 경로 또는 --probe 가 필요합니다")
    req = json.loads(pathlib.Path(a.request).read_text(encoding="utf-8"))
    outdir = pathlib.Path(a.outdir) if a.outdir else pathlib.Path(a.request).resolve().parent
    outdir.mkdir(parents=True, exist_ok=True)
    gl, dt = req.get("gl"), req.get("data_type", "ads_info")
    if not gl:
        sys.exit("request.json 에 gl 이 없습니다 — parse_input.py 나 diff_previous.py request 로 다시 만드세요")
    for i, batch in enumerate(req.get("batches") or [], 1):
        p = write(outdir / f"params_{i}.json", batch, gl, dt)
        print(f"✓ {p.name} · keywords {len(batch)} · gl {gl} · {dt}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
