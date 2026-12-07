#!/usr/bin/env node
/**
 * ui_test.js · 산출물 HTML 을 실제 브라우저로 열어 본다 (Q1).
 *
 *   node ui_test.js <케이스> <산출물.html> [검색어] > /dev/null
 *   → <평가 폴더>/grading/ui_<케이스>.json
 *
 * **로컬에서만 돈다.** 어드민 배치 서버에는 Playwright 가 없어서
 * (requirements·package.json 확인) 여기서 돌린 결과를 업로드한다.
 *
 * 보는 것은 셋이다 — 콘솔 오류, 가로 넘침(1280·390), 그리고 스킬이 정한 상호작용.
 * 스킬별 상호작용은 cases.json 의 ui_checks 이름과 맞춰 적는다.
 */
const fs = require("fs");
const path = require("path");

const [, , caseId, reportPath, keyword] = process.argv;
if (!caseId || !reportPath) {
  console.error("usage: node ui_test.js <case> <report.html> [keyword]");
  process.exit(2);
}

const OUT = path.join(process.env.EVAL_DIR || path.join(__dirname, ".."), "grading");
const WIDTHS = [1280, 390];

(async () => {
  let chromium;
  try {
    ({ chromium } = require("playwright"));
  } catch {
    console.error("playwright 가 필요합니다 · npm i -D playwright && npx playwright install chromium");
    process.exit(3);
  }

  const result = { case: caseId, report: reportPath, console_errors: [], overflow: [], checks: {} };
  const browser = await chromium.launch();

  for (const width of WIDTHS) {
    const page = await browser.newPage({ viewport: { width, height: 900 } });
    page.on("console", (m) => {
      if (m.type() === "error") result.console_errors.push(`${width}px: ${m.text().slice(0, 300)}`);
    });
    page.on("pageerror", (e) => result.console_errors.push(`${width}px: ${String(e).slice(0, 300)}`));

    await page.goto("file://" + path.resolve(reportPath), { waitUntil: "networkidle" });

    // 문서가 화면보다 넓으면 가로 스크롤이 생긴다 — 모바일에서 가장 흔한 결함이다
    const over = await page.evaluate(
      (w) => document.documentElement.scrollWidth - w,
      width
    );
    if (over > 1) result.overflow.push(`${width}px: +${over}px`);

    if (width === WIDTHS[0]) {
      // 스킬 공통으로 볼 수 있는 것만 여기서 본다. 나머지는 스킬이 더한다.
      result.checks["본문이 비어 있지 않음"] =
        (await page.evaluate(() => document.body.innerText.trim().length)) > 200;

      if (keyword) {
        result.checks["검색어가 화면에 있음"] = await page.evaluate(
          (k) => document.body.innerText.includes(k),
          keyword
        );
      }
    }
    await page.close();
  }

  await browser.close();
  fs.mkdirSync(OUT, { recursive: true });
  fs.writeFileSync(
    path.join(OUT, `ui_${caseId}.json`),
    JSON.stringify(result, null, 1),
    "utf-8"
  );
  const bad = result.console_errors.length || result.overflow.length;
  console.log(`${caseId} ${bad ? "문제 있음" : "이상 없음"}`);
})();
