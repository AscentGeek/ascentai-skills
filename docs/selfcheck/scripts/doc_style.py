"""doc_style.py · 평가보고서와 가격 예시가 함께 쓰는 서식.

두 문서는 **같은 실행 기록에서 나오므로 같아 보여야 한다.** 한쪽만 고쳐
서식이 갈라지면, 읽는 사람은 다른 사람이 만든 다른 문서로 받아들인다.
그래서 괘선·글꼴·판정색을 여기 한곳에 둔다.

고칠 때는 양쪽을 다 열어 보고 고친다.
"""
from __future__ import annotations

import html
import re

e = lambda s: html.escape(str(s if s is not None else ""))


def mark(s: str) -> str:
    """`코드` 와 **굵게** 를 태그로 · 사람이 쓴 글에 그대로 쓸 수 있게."""
    out = e(s)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    return out


def tbl(headers, rows, cls="", tbody_cls=""):
    """표 하나 · 첫 칸이 \\x00fail 로 시작하면 그 줄을 경고색으로 그린다."""
    if not rows:
        return ""
    h = "".join(f"<th>{e(x)}</th>" for x in headers)
    body = ""
    for r in rows:
        tr_cls = ' class="fail"' if r and str(r[0]).startswith("\x00fail") else ""
        cells = [str(c).replace("\x00fail", "") for c in r]
        body += f"<tr{tr_cls}>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"
    tb = ' class="%s"' % tbody_cls if tbody_cls else ""
    tcls = ' class="%s"' % cls if cls else ""
    return ('<div class="tbl"><table' + tcls + ">"
            + "<thead><tr>%s</tr></thead>" % h
            + "<tbody%s>%s</tbody></table></div>" % (tb, body))


CSS = """
:root{
  color-scheme:light;
  /* 흰 바탕 기술 명세서 · 괘선은 옅게, 판정만 색을 쓴다 */
  --paper:#ffffff; --ink:#17181a; --sub:#6b7076; --rule:#e2e5e8; --rule-strong:#2b2f33;
  --tint:#f5f6f8; --accent:#2f6db5; --mark:#b4541a; --ok:#1f7a52;
  --f-head:"IBM Plex Sans KR","Apple SD Gothic Neo","Malgun Gothic",system-ui,sans-serif;
  --f-body:"IBM Plex Sans KR","Apple SD Gothic Neo","Malgun Gothic",system-ui,sans-serif;
  --f-mono:"IBM Plex Mono",ui-monospace,SFMono-Regular,Menlo,monospace;
}
*{box-sizing:border-box}
body{background:var(--paper);color:var(--ink);font-family:var(--f-body);font-size:15px;line-height:1.75;
  margin:0;padding-left:max(16px,env(safe-area-inset-left,0px));
  padding-right:max(16px,env(safe-area-inset-right,0px));padding-block:48px 80px}
h1,h2,h3{margin:0;text-wrap:balance;line-height:1.35}
h1{font-family:var(--f-head);font-size:clamp(1.65rem,4vw,2.1rem);font-weight:700;letter-spacing:-.01em}
h2{font-family:var(--f-head);font-size:1.3rem;font-weight:700;display:flex;gap:12px;align-items:baseline}
h2 .no,h3 .no{font-family:var(--f-mono);font-weight:500;color:var(--accent);font-size:.9em}
h3{font-size:1rem;font-weight:600;display:flex;gap:10px;align-items:baseline}
p{margin:0}
code,.mono{font-family:var(--f-mono);font-size:.85em}
code{background:var(--tint);padding:1px 4px;border-radius:2px;overflow-wrap:anywhere}
b{font-weight:600}
.lead{color:var(--sub);max-width:68ch}
.lead b{color:var(--ink)}
a{color:var(--accent)}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
html{scroll-behavior:smooth}
@media (prefers-reduced-motion:reduce){*{scroll-behavior:auto!important}}

.cover{display:flex;flex-direction:column;gap:18px;padding-bottom:28px;border-bottom:2px solid var(--rule-strong)}
.cover .kicker{font-family:var(--f-mono);font-size:.78rem;color:var(--sub);letter-spacing:.02em}
.meta{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:4px 20px;font-size:.88rem;margin:0}
.meta dt{color:var(--sub)}
.meta dd{margin:0;min-width:0}

.st{display:inline-block;font-family:var(--f-mono);font-size:.72rem;font-weight:500;letter-spacing:.04em;
  padding:0 6px;border:1px solid var(--rule-strong);border-radius:2px;line-height:1.6;white-space:nowrap;vertical-align:1px}
.st.ok{border-color:var(--ok);color:var(--ok)}
.st.no{border-color:var(--mark);color:var(--paper);background:var(--mark)}
.st.na{border-color:var(--accent);color:var(--accent)}

.verdict{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));border:1px solid var(--rule-strong)}
.verdict div{display:flex;flex-direction:column;gap:6px;padding:12px 14px;border-right:1px solid var(--rule);min-width:0}
.verdict div:last-child{border-right:0;background:var(--tint)}
.verdict .c{font-family:var(--f-mono);font-size:.74rem;color:var(--sub)}
.verdict b{font-size:.95rem}
.verdict .fin b{color:var(--mark)}
@media (max-width:680px){.verdict{grid-template-columns:1fr 1fr}
  .verdict div{border-bottom:1px solid var(--rule)}
  .verdict div:last-child{grid-column:1/-1;border-bottom:0}}
.count{font-family:var(--f-mono);font-size:.86rem;color:var(--sub)}
.count b{color:var(--ink);font-weight:500}

.toc{display:flex;flex-direction:column;gap:8px}
.toc-inline{display:none}
.toc .label{font-size:.78rem;font-weight:600;color:var(--sub);letter-spacing:.06em}
.toc ol{list-style:none;margin:0;padding:0;border-top:1px solid var(--rule)}
.toc li{display:grid;grid-template-columns:3.2em minmax(0,1fr) auto;gap:12px;align-items:baseline;
  padding:7px 0;border-bottom:1px solid var(--rule);font-size:.93rem}
.toc li.sub{padding-left:1.6em}
.toc .n{font-family:var(--f-mono);font-size:.82rem;color:var(--accent)}
.toc a{color:var(--ink);text-decoration:none}
.toc a:hover{color:var(--accent);text-decoration:underline}
.toc small{color:var(--sub);font-size:.8rem;text-align:right}
@media (max-width:600px){.toc li{grid-template-columns:3em minmax(0,1fr)}
  .toc small{grid-column:2;text-align:left}}

section{display:flex;flex-direction:column;gap:20px;scroll-margin-top:16px}
.head{display:flex;flex-direction:column;gap:8px;padding-bottom:12px;border-bottom:1px solid var(--rule)}
.block{display:flex;flex-direction:column;gap:10px;scroll-margin-top:16px}
.note{font-size:.88rem;color:var(--sub);max-width:72ch}

.tbl{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:.9rem}
thead th{text-align:left;font-weight:600;font-size:.8rem;color:var(--sub);padding:8px 12px;
  border-top:1.5px solid var(--rule-strong);border-bottom:1px solid var(--rule-strong);white-space:nowrap}
tbody td,tbody th{text-align:left;padding:9px 12px;border-bottom:1px solid var(--rule);vertical-align:top}
tbody th{font-weight:600}
tbody tr:last-child td,tbody tr:last-child th{border-bottom:1.5px solid var(--rule-strong)}
td ul{margin:0;padding-left:16px;display:flex;flex-direction:column;gap:2px}
.nw{white-space:nowrap}
.id{font-family:var(--f-mono);font-size:.82rem;color:var(--accent);white-space:nowrap}
.w-items{min-width:860px}
.w-res{min-width:700px}
.w-cases{min-width:900px}
tr.fail td,tr.fail th{background:color-mix(in srgb,var(--mark) 6%,var(--paper))}
.num{font-variant-numeric:tabular-nums}

.obs{margin:0;padding-left:20px;display:flex;flex-direction:column;gap:8px;font-size:.93rem;max-width:72ch}
.obs ul{margin:6px 0 0;padding-left:18px;display:flex;flex-direction:column;gap:4px;color:var(--sub)}

pre{margin:0;background:var(--tint);border:1px solid var(--rule);padding:14px 16px;overflow-x:auto;
  font-family:var(--f-mono);font-size:.8rem;line-height:1.6}

.layout{max-width:820px;margin:0 auto;display:flex;flex-direction:column;gap:40px}
.doc{display:flex;flex-direction:column;gap:56px;min-width:0}
@media (min-width:1120px){
  .layout{max-width:1100px;display:grid;grid-template-columns:220px minmax(0,820px);gap:56px;align-items:start}
  .layout > .toc{position:sticky;top:calc(env(safe-area-inset-top,0px) + 32px);padding-top:4px}
  .layout > .toc ol{border-top:0}
  .layout > .toc li{grid-template-columns:2.6em minmax(0,1fr);border-bottom:0;padding:5px 0;font-size:.88rem}
  .layout > .toc li.sub{padding-left:1em}
  .layout > .toc small{display:none}
  .layout > .toc a{color:var(--sub)}
}
@media (max-width:1119px){.layout > .toc{display:none}.layout{gap:0}.doc .toc-inline{display:flex}}
footer{color:var(--sub);font-size:.8rem;border-top:1px solid var(--rule);padding-top:14px}
"""
