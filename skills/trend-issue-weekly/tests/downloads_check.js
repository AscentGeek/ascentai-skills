// 페이지의 내려받기 동작 시험 (node). claude.use("downloads") · fetch · DOM 을 흉내 내고 페이지 스크립트를 그대로 돌린다.
// 쓰는 법: node downloads_check.js <page.html> <mode>   mode = ok | null | declined | rate
const fs = require("fs");
const [, , pagePath, mode] = process.argv;
const html = fs.readFileSync(pagePath, "utf8");
const js = html.slice(html.indexOf("<script>") + 8, html.lastIndexOf("</script>"));
const msgs = [], saved = [];
const msgBox = { set textContent(v) { msgs.push(v); }, get textContent() { return msgs[msgs.length - 1] || ""; } };
const box = { querySelector: () => msgBox };
const mkBtn = ds => ({ dataset: ds, disabled: true, hidden: false, closest: sel => (sel === ".pool" ? box : null) });
const fileBtn = mkBtn({ dlPath: "data/gt/kr/2026-12-17.csv", dlName: "gt_kr_2026-12-17.csv" });
const seenBtn = mkBtn({ dlSeen: "1" });
const els = {};
const mk = id => ({ id, innerHTML: "", clientWidth: 900, style: {}, setAttribute() {}, addEventListener() {},
  getBoundingClientRect: () => ({ left: 0, width: 900 }), querySelector: () => mk("q") });
let clickHandler = null;
global.document = {
  getElementById: id => (els[id] = els[id] || mk(id)),
  querySelectorAll: sel => (sel.includes("data-dl-msg") ? [msgBox] : [fileBtn, seenBtn]),
  addEventListener: (t, fn) => { if (t === "click") clickHandler = fn; },
};
global.window = { addEventListener() {} };
global.fetch = async p => ({ ok: true, status: 200, text: async () => "keyword,start\n뮤즈,2026-12-10T07:30+09:00\n" });
const fake = {
  save: async req => {
    if (mode === "declined") throw { code: "declined", message: "no" };
    if (mode === "rate") throw { code: "rate_limited", message: "wait" };
    saved.push(req); return { status: "saved" };
  },
};
global.claude = { use: name => Promise.resolve(mode === "null" ? null : (name === "downloads" ? fake : null)) };
eval(js + "\n;globalThis.__t = {csvOf, seenCsv, BOM, get DL() { return DL; }};");
(async () => {
  await new Promise(r => setTimeout(r, 0));
  const out = { mode, dl: globalThis.__t.DL === null ? "null" : typeof globalThis.__t.DL,
    fileDisabled: fileBtn.disabled, fileHidden: fileBtn.hidden };
  if (clickHandler && mode !== "null") {
    clickHandler({ target: { closest: () => fileBtn }, preventDefault() {} });
    await new Promise(r => setTimeout(r, 10));
    clickHandler({ target: { closest: () => seenBtn }, preventDefault() {} });
    await new Promise(r => setTimeout(r, 10));
  }
  out.saved = [];
  // Blob.text() 는 맨 앞 BOM 을 떼고 읽으므로 바이트로 본다
  for (const s of saved) {
    const b = Buffer.from(await s.data.arrayBuffer());
    out.saved.push({ filename: s.filename, isBlob: s.data instanceof Blob,
      bom: b[0] === 0xef && b[1] === 0xbb && b[2] === 0xbf, text: b.toString("utf8") });
  }
  out.msgs = msgs;
  out.csvQuote = globalThis.__t.csvOf([["a,b", 'x"y', "plain"]]);
  console.log(JSON.stringify(out));
})();
