// 페이지 스크립트를 node 로 그려 보고 화면 글자를 돌려준다 (내려받기 기능 없음 상태).
const fs = require("fs");
const html = fs.readFileSync(process.argv[2], "utf8");
const js = html.slice(html.indexOf("<script>") + 8, html.lastIndexOf("</script>"));
const els = {};
const mk = id => ({ id, innerHTML: "", clientWidth: 900, style: {}, setAttribute() {}, addEventListener() {},
  getBoundingClientRect: () => ({ left: 0, width: 900 }), querySelector: () => mk("q") });
global.document = { getElementById: id => (els[id] = els[id] || mk(id)), querySelectorAll: () => [], addEventListener() {} };
global.window = { addEventListener() {} };
eval(js);
process.stdout.write(els.app.innerHTML);
