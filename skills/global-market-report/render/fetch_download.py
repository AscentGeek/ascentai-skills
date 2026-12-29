#!/usr/bin/env python3
"""fetch_download.py · response_format=download_url 로 받은 MCP 응답의 파일을 내려받는다.

MCP 응답에는 데이터 대신 `download` 메타(browser_download_url · sha256 · item_count)만 온다.
그 메타를 파일로 저장해 넘기면, 이 스크립트가 파일을 받고 sha256 을 확인한 뒤 --out 에 쓴다.
sha256 이 맞지 않으면 쓰지 않고 실패한다 (잘린 파일로 집계하지 않는다).

사용:
  python3 _shared/render/fetch_download.py --meta "{WORKDIR}/meta_cluster_1.json" \
      --out "{WORKDIR}/cluster_1.json"

  --meta 는 MCP 응답 전체(JSON) 또는 download 객체만 담은 파일 · 둘 다 읽는다.
  호스트 프록시 환경에서는 curl 을 먼저 쓰고, 없으면 urllib 로 받는다.

exit code · 0 성공 / 1 실패
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path


def _find_download(obj):
    """응답 어디에 있든 download 메타(dict)를 찾는다."""
    if isinstance(obj, dict):
        if "browser_download_url" in obj or "download_url" in obj:
            return obj
        if isinstance(obj.get("download"), dict):
            return obj["download"]
        for v in obj.values():
            r = _find_download(v)
            if r:
                return r
    elif isinstance(obj, list):
        # MCP 콘텐츠 블록 [{"type":"text","text":"<JSON>"}]
        for b in obj:
            if isinstance(b, dict) and b.get("type") == "text":
                try:
                    r = _find_download(json.loads(b.get("text") or ""))
                except json.JSONDecodeError:
                    r = None
                if r:
                    return r
            r = _find_download(b)
            if r:
                return r
    return None


def _get(url: str, out: Path) -> None:
    if shutil.which("curl"):
        subprocess.run(["curl", "-sSfL", "--retry", "2", "-o", str(out), url], check=True)
        return
    with urllib.request.urlopen(url, timeout=120) as r, open(out, "wb") as f:
        shutil.copyfileobj(r, f)


def main() -> int:
    p = argparse.ArgumentParser(description="download_url 파일 받기 + sha256 확인")
    p.add_argument("--meta", required=True, help="MCP 응답(또는 download 메타) JSON 파일")
    p.add_argument("--out", required=True, help="내려받은 데이터를 쓸 경로")
    a = p.parse_args()

    try:
        meta = _find_download(json.loads(Path(a.meta).read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError) as e:
        print(f"❌ 메타 파일을 읽지 못했습니다 · {e}", file=sys.stderr)
        return 1
    if not meta:
        print("❌ 응답에 download 메타가 없습니다 · response_format=download_url 로 불렀는지 확인하세요",
              file=sys.stderr)
        return 1

    url = meta.get("browser_download_url") or meta.get("download_url")
    want = (meta.get("sha256") or "").lower()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(out.suffix + ".part")
    try:
        _get(url, tmp)
    except Exception as e:  # noqa: BLE001
        print(f"❌ 내려받기 실패 · {e}", file=sys.stderr)
        return 1

    got = hashlib.sha256(tmp.read_bytes()).hexdigest()
    if want and got != want:
        tmp.unlink(missing_ok=True)
        print(f"❌ sha256 불일치 · 기대 {want[:12]}… · 받은 파일 {got[:12]}… · 다시 받으세요",
              file=sys.stderr)
        return 1
    tmp.replace(out)
    n = meta.get("item_count")
    print(f"✓ 내려받음 · {out.name} · {out.stat().st_size:,} bytes · sha256 확인"
          + (f" · item_count {n}" if n is not None else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
