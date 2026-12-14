#!/usr/bin/env python3
"""check_fit.py · 장표마다 한 화면에 들어가는지 확인한다 (선택 단계).

Playwright(크로미움)가 있을 때만 돈다. 없으면 건너뛴다는 안내만 내고 0 으로 끝난다.
1280×800 · 1440×900 · 1920×1080 에서 장표(section.sl) 높이가 화면 높이를 넘는지 보고,
--shots 폴더를 주면 1280×800 기준 장표별 스크린숏(p0.png …)을 남긴다.
콘솔 오류(JS 오류)가 있으면 실패로 본다.

사용:
  python3 scripts/check_fit.py "{WORKDIR}/product-concept-report.html" [--shots "{WORKDIR}/shots"]
exit code · 0 통과(또는 Playwright 없음) / 1 넘치는 장표나 JS 오류 있음
"""
from __future__ import annotations

import argparse
import asyncio
import shutil
import sys
from pathlib import Path

SIZES = [(1280, 800), (1440, 900), (1920, 1080)]


async def run(path: Path, shots: Path | None) -> int:
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        print("· Playwright 가 없어 화면 확인을 건너뜁니다 (pip install playwright 후 다시 실행 가능)")
        return 0
    exe = next((p for p in ("google-chrome", "chromium", "chromium-browser") if shutil.which(p)), None)
    bad = 0
    async with async_playwright() as p:
        b = await (p.chromium.launch(executable_path=shutil.which(exe)) if exe else p.chromium.launch())
        for w, h in SIZES:
            pg = await b.new_page(viewport={"width": w, "height": h})
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto(path.resolve().as_uri())
            await pg.wait_for_timeout(900)
            secs = await pg.evaluate(
                "[...document.querySelectorAll('section.sl')].map(s=>[s.id,Math.round(s.getBoundingClientRect().height)])")
            a4 = await pg.evaluate("document.documentElement.classList.contains('sa')")
            over = [] if a4 else [s for s in secs if s[1] > h]
            # 고정 캔버스 템플릿 · 캔버스 안에서 넘치는 영역
            over += await pg.evaluate(
                "[...document.querySelectorAll('.cvs, .cvs .main, .cvs .frame, .sa .main, .sa .frame')].filter(e=>e.scrollHeight>e.clientHeight+1)"
                ".map(e=>[e.closest('section').id+' '+e.className.split(' ')[0], e.scrollHeight-e.clientHeight])")
            print(f"{'파일보기 ' if a4 else ''}{w}×{h} · 장표 {len(secs)}개 · 넘침 {over or '없음'}" + (f" · JS 오류 {errs}" if errs else ""))
            bad += len(over) + len(errs)
            if shots and (w, h) == SIZES[0]:
                shots.mkdir(parents=True, exist_ok=True)
                await pg.add_style_tag(content="html{scroll-behavior:auto!important;scroll-snap-type:none!important}")
                for i, (sid, _) in enumerate(secs):
                    await pg.evaluate(f"document.getElementById('{sid}').scrollIntoView({{behavior:'instant',block:'start'}})")
                    await pg.wait_for_timeout(250)
                    await pg.screenshot(path=str(shots / f"p{i}.png"))
            await pg.close()
        await b.close()
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("html")
    ap.add_argument("--shots")
    a = ap.parse_args()
    return asyncio.run(run(Path(a.html), Path(a.shots) if a.shots else None))


if __name__ == "__main__":
    sys.exit(main())
