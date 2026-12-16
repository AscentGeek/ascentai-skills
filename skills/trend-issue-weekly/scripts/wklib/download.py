"""MCP 응답을 response_format=download_url 로 받았을 때 파일을 내려받아 검증한다.

응답의 download 블록(browser_download_url · sha256 · item_count)을 그대로 넘긴다.
sha256 이 다르면 저장하지 않고 실패한다 — MCP 도구를 다시 부르지 말고 내려받기만 다시 한다.
(trend-issue-report/scripts/fetch_download.py 와 같은 규칙, 표준 라이브러리만)
"""
import hashlib
import json
import os
import time
import urllib.request


class DownloadError(Exception):
    pass


def download(url, sha256, out, expect=None, retries=3, opener=urllib.request.urlopen):
    last = None
    body = None
    for i in range(retries):
        try:
            with opener(url, timeout=60) as r:
                body = r.read()
            break
        except Exception as e:  # 네트워크 일시 오류
            last = e
            time.sleep(2 * (i + 1))
    if body is None:
        raise DownloadError("내려받기 실패: %s" % last)
    h = hashlib.sha256(body).hexdigest()
    if h != (sha256 or "").strip().lower():
        raise DownloadError("sha256 불일치: 받은 %s… ≠ 기대 %s…" % (h[:12], (sha256 or "")[:12]))
    try:
        d = json.loads(body)
    except ValueError as e:
        raise DownloadError("JSON 이 아님: %s" % e)
    n = len(d) if isinstance(d, list) else len(d.get("data") or []) if isinstance(d, dict) else 0
    if n == 0:
        raise DownloadError("레코드 0건 · 저장하지 않음")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "wb") as f:
        f.write(body)
    warn = "" if expect is None or n == expect else "레코드 %d건 · item_count %d건과 다름" % (n, expect)
    return n, warn
