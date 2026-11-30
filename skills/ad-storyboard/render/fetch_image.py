#!/usr/bin/env python3
"""fetch_image.py · 광고 배너 · 스토리보드 · 제품 사진을 내려받아 WORKDIR 에 저장한다.

순서 · 사용자가 올린 사진(image_file 이 있고 파일이 있음) → product.json 의 image(이미지 주소)
→ 제품 페이지(url)의 제품 사진 (JSON-LD Product.image → og:image · twitter:image → 제품 이미지 <img> · 로고는 건너뜀) · 셋 다 없거나 실패하면 사진 없이 진행.

  python3 fetch_image.py --product "$WORKDIR/product.json"

성공하면 product_image.<ext> 를 product.json 옆에 두고 product.json 에 image_file 을 적는다.
실패해도 흐름을 멈추지 않는다 (exit 0) — 리포트는 이미지 주소로 연결하거나, 그것도 없으면 썸네일 없이 그린다.
쿠키·로그인·차단 우회는 하지 않는다. 평범한 GET 한 번이다.
"""
import argparse
import html
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

MAX_BYTES = 1_500_000
PAGE_BYTES = 800_000
UA = {"User-Agent": "Mozilla/5.0 (compatible; lm-ad-storyboard/fetch_image)"}
META = re.compile(r'<meta\b[^>]*>', re.I)
IMG = re.compile(r'<img\b[^>]*>', re.I)
LD = re.compile(r'<script[^>]*type\s*=\s*["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.I | re.S)
PRODUCTISH = re.compile(r'product|goods|detail|item|prd|/p/', re.I)
NOT_PRODUCT = re.compile(r'logo|icon|favicon|sprite|banner|symbol|/ci[_./-]|placeholder|blank\.', re.I)


def _ld_images(body):
    """JSON-LD 의 Product.image (쇼핑몰이 검색엔진용으로 적는 제품 사진) · 순서대로."""
    out = []

    def walk(o):
        if isinstance(o, list):
            for x in o:
                walk(x)
        elif isinstance(o, dict):
            t = o.get("@type")
            if t == "Product" or (isinstance(t, list) and "Product" in t):
                im = o.get("image")
                for x in im if isinstance(im, list) else [im]:
                    u = x.get("url") if isinstance(x, dict) else x
                    if isinstance(u, str) and u.strip():
                        out.append(u.strip())
            for v in o.values():
                if isinstance(v, (list, dict)):
                    walk(v)
    for m in LD.finditer(body):
        try:
            walk(json.loads(html.unescape(m.group(1)).strip()))
        except ValueError:
            continue
    return out


def page_image(page):
    """제품 페이지 HTML 의 제품 사진 주소 · 없으면 "".
    ① JSON-LD Product.image → ② og:image · twitter:image (로고 · 아이콘 주소는 건너뜀) → ③ 페이지 안 제품 이미지 <img>."""
    req = urllib.request.Request(page, headers=UA)
    with urllib.request.urlopen(req, timeout=15) as r:
        body = r.read(PAGE_BYTES).decode(r.headers.get_content_charset() or "utf-8", "replace")
    found = {}
    for tag in META.findall(body):
        key = re.search(r'(?:property|name)\s*=\s*["\']([^"\']+)', tag, re.I)
        val = re.search(r'content\s*=\s*["\']([^"\']+)', tag, re.I)
        if key and val:
            found.setdefault(key.group(1).lower(), html.unescape(val.group(1)).strip())
    cands = _ld_images(body)
    cands += [found.get(k) for k in ("og:image", "og:image:url", "twitter:image") if found.get(k)]
    for tag in IMG.findall(body):   # 페이지 안 제품 이미지 · 지연 로딩(data-src) 도 본다
        src = re.search(r'\b(?:data-src|data-original|data-lazy|src)\s*=\s*["\']([^"\']+)', tag, re.I)
        if src and PRODUCTISH.search(src.group(1)):
            cands.append(html.unescape(src.group(1)).strip())
    for c in cands:
        if c and not c.startswith("data:") and not NOT_PRODUCT.search(c):
            return urllib.parse.urljoin(page, c)
    return ""

EXT = {"image/jpeg": "jpg", "image/jpg": "jpg", "image/png": "png", "image/webp": "webp", "image/gif": "gif"}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--product", required=True)
    a = p.parse_args()
    path = Path(a.product)
    prod = json.loads(path.read_text(encoding="utf-8"))
    up = str(prod.get("image_file") or "").strip()
    if up and (path.parent / up).is_file():   # 사용자가 올린 사진이 먼저
        print(f"✓ 올린 사진 {up} 을 쓴다")
        return 0
    prod.pop("image_file", None)
    url = str(prod.get("image") or "").strip()
    page = str(prod.get("url") or "").strip()
    if not url.startswith(("http://", "https://")) and page.startswith(("http://", "https://")):
        try:
            url = page_image(page)
            if url:
                prod["image"] = url
                print(f"· 제품 페이지 제품 사진 · {url[:100]}")
        except Exception as e:  # noqa: BLE001 · 실패해도 진행
            print(f"⚠ 제품 페이지를 열지 못함 · {e}", file=sys.stderr)
    if not url.startswith(("http://", "https://")):
        print("· 제품 사진을 찾지 못함 (로고 · 배너만 있거나 자바스크립트로 불러오는 페이지) · 사진 없이 진행")
        path.write_text(json.dumps(prod, ensure_ascii=False, indent=1), encoding="utf-8")
        return 0
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=15) as r:
            ctype = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            data = r.read(MAX_BYTES + 1)
        if ctype not in EXT:
            raise ValueError(f"이미지가 아님 ({ctype or '형식 없음'})")
        if len(data) > MAX_BYTES:
            raise ValueError(f"너무 큼 (> {MAX_BYTES // 1000}KB)")
        out = path.parent / f"product_image.{EXT[ctype]}"
        out.write_bytes(data)
        prod["image_file"] = out.name
        print(f"✓ {out.name} · {len(data) // 1000}KB · 페이지에 넣는다")
    except Exception as e:  # noqa: BLE001 · 실패해도 진행
        print(f"⚠ 이미지 내려받기 실패 · {e} · 배치 가이드로만 보여 준다", file=sys.stderr)
    path.write_text(json.dumps(prod, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
