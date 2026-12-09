"""리포트 공통 부품: 숫자 서식, 선·막대·시즌 차트(호버), 접기, 툴팁 스크립트"""
import json, html, collections, statistics, re as _re
E = html.escape
LB = None   # i18n.Labels (render 가 set_labels 로 넣는다)
def set_labels(lb):
    global LB; LB = lb
def _l(key, **kw): return LB(key, **kw)
def f(n): return f'{n:,.0f}'
def pct(x, d=1): return f'{x:+.{d}f}%'

def line_svg(series, labels, w=760, h=220, colors=None, names=None):
    mx = max(max(s) for s in series) * 1.08; n = len(labels); px = lambda i: 46 + i * (w - 60) / (n - 1); py = lambda v: h - 28 - v / mx * (h - 48)
    cols = [(colors or ['var(--band2)'])[j] for j in range(len(series))]
    meta = E(json.dumps(dict(x=labels, y=[list(map(int, s)) for s in series], n=names or [_l('js.vol')], c=cols, x0=46, dx=(w - 60) / (n - 1), mx=mx, h=h), ensure_ascii=False))
    g = [f'<svg viewBox="0 0 {w} {h}" role="img" class="chart hov" data-line="{meta}">']
    for t in range(0, 5):
        v = mx * t / 4; y = py(v)
        g.append(f'<line x1="46" x2="{w-14}" y1="{y:.1f}" y2="{y:.1f}" class="grid"/><text x="40" y="{y+4:.1f}" class="ax" text-anchor="end">{v/1e3:,.0f}k</text>')
    for i, l in enumerate(labels):
        if l.endswith('-01') or i == n - 1:
            # 축 글자 · 마지막 눈금만 "'26.12" 꼴, 나머지는 연도 네 자리.
            # f-string 안에 같은 따옴표를 겹치면 파이썬 3.12+ 에서만 돈다(PEP 701) —
            # 3.9~3.11 에서는 SyntaxError 라 리포트가 아예 안 만들어진다. 밖으로 뺀다.
            lab = "'" + l[2:4] + '.' + l[5:7] if i == n - 1 else l[:4]
            g.append(f'<text x="{px(i):.1f}" y="{h-8}" class="ax" text-anchor="middle">{lab}</text>')
    for j, s in enumerate(series):
        c = cols[j]
        g.append(f'<polyline fill="none" stroke="{c}" stroke-width="2.2" points="{" ".join(f"{px(i):.1f},{py(v):.1f}" for i, v in enumerate(s))}"/>')
        if names: g.append(f'<text x="{px(n-1)-4:.1f}" y="{py(s[-1])-8:.1f}" class="lab" text-anchor="end" fill="{c}">{E(names[j])}</text>')
    g.append(f'<line class="guide" x1="0" x2="0" y1="12" y2="{h-28}" visibility="hidden"/><g class="dots"></g>')
    g.append(f'<rect class="hit" x="40" y="0" width="{w-48}" height="{h-20}" fill="transparent"/></svg>'); return ''.join(g)
def bars(items, unit='', mx=None, hi=None):
    mx = mx or max(v for _, v in items)
    return '<div class="bars">' + ''.join(
        f'<div class="br"><span class="bl">{E(k)}</span><span class="bt"><i style="width:{v/mx*100:.1f}%" class="{"hi" if k==hi else ""}"></i></span><span class="bv">{v:,.1f}{unit}</span></div>'
        if isinstance(v, float) else
        f'<div class="br"><span class="bl">{E(k)}</span><span class="bt"><i style="width:{v/mx*100:.1f}%" class="{"hi" if k==hi else ""}"></i></span><span class="bv">{v:,}{unit}</span></div>'
        for k, v in items) + '</div>'
def season_svg(idx, w=760, h=170, hi=None, avg=None):
    bw = (w - 60) / 12; g = [f'<svg viewBox="0 0 {w} {h}" role="img" class="chart hov">']
    y100 = h - 26 - 100 / 200 * (h - 40)
    for m in range(1, 13):
        v = idx[str(m)] if str(m) in idx else idx[m]; x = 46 + (m - 1) * bw; bh = v / 200 * (h - 40)
        cls = 'pk' if v >= 108 else 'bar'
        a = (avg.get(str(m)) if str(m) in avg else avg.get(m)) if avg else None
        tip = _l('season.tip', m=m, v=v) + (_l('season.tip_avg', a=f'{round(a):,}') if a is not None else '')
        mon = _l('season.mon', m=m)   # f-string 밖에서 — PEP 701 (3.12+) 없이 3.9 에서도 돌게
        g.append(f'<rect x="{x+4:.1f}" y="{h-26-bh:.1f}" width="{bw-8:.1f}" height="{bh:.1f}" class="{cls}"/><text x="{x+bw/2:.1f}" y="{h-26-bh-5:.1f}" class="ax" text-anchor="middle">{v}</text><text x="{x+bw/2:.1f}" y="{h-8}" class="ax" text-anchor="middle">{mon}</text>')
        g.append(f'<rect class="hitb" x="{x:.1f}" y="0" width="{bw:.1f}" height="{h-20}" fill="transparent" data-t="{E(tip)}"/>')
    g.append(f'<line x1="46" x2="{w-14}" y1="{y100:.1f}" y2="{y100:.1f}" class="base"/></svg>'); return ''.join(g)


import os as _os
_A = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'assets')
css = open(_os.path.join(_A, 'report.css'), encoding='utf-8').read() + '.t-op{background:#2f7fb5}'
KWCSS = open(_os.path.join(_A, 'kw_detail.css'), encoding='utf-8').read()
THEME = open(_os.path.join(_A, 'lm-theme.css'), encoding='utf-8').read()   # lm-queryfinder-report 와 같은 스타일

import re as _re
def _collapsible(doc):
    """각 섹션: 제목은 늘 보이고, 본문은 「펼치기」로 연다. 00 요약만 처음부터 열림."""
    def one(m):
        head, sid, body = m.group(1), m.group(2), m.group(3)
        opened = sid in ('s0', 'sq')
        btn = (f'<button type="button" class="ctog" aria-expanded="{"true" if opened else "false"}" aria-controls="b-{sid}">'
               f'<span class="o">{_l("js.fold")}</span><span class="c">{_l("js.unfold")}</span></button>')
        return f'{head}<div class="shd">{m.group(4)}{btn}</div><div class="sb" id="b-{sid}"{"" if opened else " hidden"}>{body}</div></div></section>'
    pat = _re.compile(r'(<section id="([^"]+)" class="band"[^>]*><div class="wrap"><div class="num">[^<]*</div>)(?P<h2><h2>.*?</h2>)(.*?)</div></section>', _re.S)
    def wrap(m):
        class M:  # 그룹 순서를 one()에 맞춤
            def group(self, i): return {1: m.group(1), 2: m.group(2), 3: m.group(4), 4: m.group('h2')}[i]
        return one(M())
    doc = pat.sub(wrap, doc)
    ui = """<style>.shd{display:flex;align-items:flex-start;gap:12px;justify-content:space-between}.shd h2{margin-bottom:.4em}
.ctog{flex:none;margin-top:4px;font:600 13px "Red Hat Text",sans-serif;border:1px solid var(--line);background:var(--panel);color:var(--ink);border-radius:6px;padding:7px 12px;min-height:36px;cursor:pointer}
.ctog:hover{border-color:var(--acc);color:var(--acc)}.ctog[aria-expanded=true] .c,.ctog[aria-expanded=false] .o{display:none}
section.band:has(.sb[hidden]){padding-block:18px}.allt{margin-right:6px;flex:none;font:600 13px "Red Hat Text",sans-serif;border:1px solid var(--line);background:var(--panel);color:var(--ink);border-radius:6px;padding:6px 10px;margin-block:6px;cursor:pointer}
@media print{.sb[hidden]{display:block!important}.ctog,.allt{display:none}}</style>
<script>(function(){var B=[].slice.call(document.querySelectorAll('.ctog'));
function set(b,on){b.setAttribute('aria-expanded',on?'true':'false');document.getElementById(b.getAttribute('aria-controls')).hidden=!on;if(on)window.dispatchEvent(new Event('resize'))}
B.forEach(function(b){b.addEventListener('click',function(){set(b,b.getAttribute('aria-expanded')!=='true')})});
function openFor(id){var el=document.getElementById(id);if(!el)return;var sec=el.closest('section.band');if(!sec)return;var b=sec.querySelector('.ctog');if(b&&b.getAttribute('aria-expanded')!=='true')set(b,true)}
var nav=document.querySelector('.nav .wrap'),all=document.createElement('button');all.type='button';all.className='allt';all.textContent=__UO;nav.insertBefore(all,nav.firstChild);
all.addEventListener('click',function(){var open=all.textContent===__UO;B.forEach(function(b){set(b,open)});all.textContent=open?__UC:__UO});
document.addEventListener('click',function(e){var a=e.target.closest('a[href^="#"]');if(!a)return;var id=a.getAttribute('href').slice(1);if(id){openFor(id);var t=document.getElementById(id);if(t){e.preventDefault();t.scrollIntoView({block:'start'});history.replaceState(null,'','#'+id)}}});
if(location.hash)openFor(location.hash.slice(1));
window.addEventListener('beforeprint',function(){B.forEach(function(b){set(b,true)})});
window.kwOpen=openFor})();</script>"""
    ui = ui.replace('__UO', json.dumps(_l('js.unfold_all'), ensure_ascii=False)).replace('__UC', json.dumps(_l('js.fold_all'), ensure_ascii=False))
    return doc.replace('<footer><div class="wrap">', ui + '<footer><div class="wrap">', 1)


TIPJS = '<div id="tip" hidden></div>\n<script>(function(){var tip=document.getElementById(\'tip\'),fmt=function(n){return Number(n).toLocaleString(__LOC)};\nfunction show(html,e){tip.innerHTML=html;tip.hidden=false;var x=e.clientX+14,y=e.clientY+14,r=tip.getBoundingClientRect();if(x+r.width>innerWidth-8)x=e.clientX-r.width-14;if(y+r.height>innerHeight-8)y=e.clientY-r.height-14;tip.style.left=x+\'px\';tip.style.top=y+\'px\'}\nfunction hide(){tip.hidden=true}\nfunction vb(svg,e){var p=svg.createSVGPoint();p.x=e.clientX;p.y=e.clientY;return p.matrixTransform(svg.getScreenCTM().inverse())}\ndocument.querySelectorAll(\'svg[data-line]\').forEach(function(svg){var M=JSON.parse(svg.getAttribute(\'data-line\')),g=svg.querySelector(\'.guide\'),dots=svg.querySelector(\'.dots\'),NS=\'http://www.w3.org/2000/svg\';\n  var py=function(v){return M.h-28-v/M.mx*(M.h-48)};\n  function mv(e){var pt=vb(svg,e),i=Math.round((pt.x-M.x0)/M.dx);i=Math.max(0,Math.min(M.x.length-1,i));var x=M.x0+i*M.dx;\n    g.setAttribute(\'x1\',x);g.setAttribute(\'x2\',x);g.setAttribute(\'visibility\',\'visible\');dots.innerHTML=\'\';\n    var rows=M.y.map(function(s,j){return [M.n[j],s[i],M.c[j]]});if(rows.length>1)rows.sort(function(a,b){return b[1]-a[1]});\n    M.y.forEach(function(s,j){var c=document.createElementNS(NS,\'circle\');c.setAttribute(\'cx\',x);c.setAttribute(\'cy\',py(s[i]));c.setAttribute(\'r\',3.5);c.setAttribute(\'fill\',M.c[j]);dots.appendChild(c)});\n    var m=M.x[i];show(\'<div style="margin-bottom:2px">\'+__YM(m)+\'</div>\'+rows.map(function(r){return \'<div><span class="sw" style="background:\'+r[2]+\'"></span>\'+r[0]+\' <b>\'+fmt(r[1])+\'</b></div>\'}).join(\'\'),e)}\n  function out(){g.setAttribute(\'visibility\',\'hidden\');dots.innerHTML=\'\';hide()}\n  svg.addEventListener(\'pointermove\',mv);svg.addEventListener(\'pointerdown\',mv);svg.addEventListener(\'pointerleave\',out)});\ndocument.querySelectorAll(\'[data-t]\').forEach(function(el){el.addEventListener(\'pointermove\',function(e){show(el.getAttribute(\'data-t\'),e)});el.addEventListener(\'pointerdown\',function(e){show(el.getAttribute(\'data-t\'),e)});el.addEventListener(\'pointerleave\',hide)});\nwindow.__tip={show:show,hide:hide};\n})();</script>\n'


def tipjs():
    """툴팁 스크립트 (로캘·연월 표기를 리포트 언어로)"""
    return TIPJS.replace('__LOC', json.dumps(LB.locale)).replace('__YM(m)', '(' + json.dumps(_l('js.ym'), ensure_ascii=False) + ').replace("{y}",m.slice(0,4)).replace("{m}",+m.slice(5,7))')
