#!/usr/bin/env python3
"""Downloads a `response_format: download_url` file (keyword_info · trend_finder) and checks sha256 and size (SKILL.md STEP 2 · 4).

Copied from lm-search-volume-tracker 1.0.0 (scripts/fetch_download.py); printed messages are English codes here.

도구 응답 본문의 `download.browser_download_url` · `sha256` · `size_bytes`를 그대로 넘긴다.
링크는 8시간 뒤 만료된다(2026-12-23 실측) — 만료되면 같은 요청을 다시 부른다(비용이 다시 든다).
내려받은 파일은 `data` 배열만 들어 있다(최상위가 list). cost_detail·request_detail은 파일에 없으므로
도구 응답 본문에서 따로 meta 파일로 적어 둔다(SKILL.md STEP 2).

    python3 fetch_download.py "<browser_download_url>" --sha256 <hex> --size <bytes> -o part_1.json

sha256이 다르면 파일을 지우고 exit 2 — 계산하지 않는다.
"""
import argparse, hashlib, json, pathlib, sys, time, urllib.request


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--sha256", help="도구 응답의 download.sha256")
    ap.add_argument("--size", type=int, help="도구 응답의 download.size_bytes")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--timeout", type=int, default=120)
    a = ap.parse_args()
    t0 = time.time()
    req = urllib.request.Request(a.url, headers={"User-Agent": "__SKILL_NAME__/__SKILL_VERSION__"})
    try:
        with urllib.request.urlopen(req, timeout=a.timeout) as r:
            body = r.read()
    except Exception as e:  # noqa: BLE001 — 사유를 그대로 보여 준다
        sys.exit(f"download_failed: {e} — link expired or network blocked; try download_url, else the json fallback in STEP 2")
    got = hashlib.sha256(body).hexdigest()
    out = pathlib.Path(a.out)
    if a.sha256 and got.lower() != a.sha256.lower():
        print(f"✗ sha256_mismatch: got {got} ≠ response {a.sha256} — file not written")
        return 2
    if a.size is not None and len(body) != a.size:
        print(f"✗ size_mismatch: got {len(body)} ≠ response {a.size} — file not written")
        return 2
    out.write_bytes(body)
    try:
        obj = json.loads(body.decode("utf-8"))
        n = len(obj) if isinstance(obj, list) else len(obj.get("data", []))
    except ValueError:
        print("✗ not_json — check the response format"); return 2
    print(f"downloaded {len(body):,} bytes · {n} rows · {time.time() - t0:.1f}s · sha256 {'match' if a.sha256 else 'not_checked'} {got[:16]}…")
    print(f"→ {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
