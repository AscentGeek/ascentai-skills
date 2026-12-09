"""「키워드 상세」 섹션: 필터·정렬·인텐트 토글·페이지·스파크라인 호버가 있는 검색어 표.
build_kw_section(K, months12, brand_order, need_order, cep_order, own, ...) -> HTML
K: analyze.py 의 keywords.json 행 목록 (dict: k, b, need, cep, s, v12, v_prev, ad, it)"""
import json

JS = r'''
(function(){var D=JSON.parse(document.getElementById('kwdata').textContent),R=D.rows,B=D.brands,P=D.purposes,CE=D.ceps,MO=D.months;
var LB=D.L,IT=LB.it;
var S={b:'',p:'',e:'',q:'',s:'v',d:-1,pg:0,ps:50,it:{}},TRON=function(){return document.body.classList.contains('kw-translated')};
var $=function(id){return document.getElementById(id)},esc=function(t){return String(t).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})};
var fmt=function(n){return n==null?'-':Number(n).toLocaleString(LB.loc)};
function opt(el,all,arr){el.innerHTML='<option value="">'+all+'</option>'+arr.map(function(x){return '<option value="'+esc(x[0])+'">'+esc(x[0])+' ('+fmt(x[1])+')</option>'}).join('')}
function cnt(f){var c={};R.forEach(function(r){f(r).forEach(function(x){if(x)c[x]=(c[x]||0)+1})});return c}
var cb=cnt(function(r){return r[1].length?r[1]:[D.none]}),cp=cnt(function(r){return [r[2]]}),ce=cnt(function(r){return [r[3]]});
opt($('kwb'),LB.all_brands,B.concat([D.none]).filter(function(b){return cb[b]}).map(function(b){return [b,cb[b]]}));
opt($('kwp'),LB.all_p.replace('{p}',D.ptitle),P.filter(function(p){return cp[p]}).map(function(p){return [p,cp[p]]}));
opt($('kwe'),LB.all_cep,CE.filter(function(p){return ce[p]}).map(function(p){return [p,ce[p]]}));
function spark(a){if(!a||a.length<2)return '';var mx=Math.max.apply(null,a),mn=Math.min.apply(null,a),w=64,h=20,r=mx-mn||1;
  var pts=a.map(function(v,j){return (j*w/(a.length-1)).toFixed(1)+','+(h-1-(v-mn)/r*(h-2)).toFixed(1)}).join(' ');
  return '<svg class="spk" viewBox="0 0 '+w+' '+h+'" width="'+w+'" height="'+h+'" aria-hidden="true"><polyline points="0,'+h+' '+pts+' '+w+','+h+'" class="a"/><polyline points="'+pts+'" class="l"/></svg>'}
var COL={k:0,b:1,p:2,e:3,v:4,t:5,g:6,c:8,m:9,i:10};
function val(r,s){var x=r[COL[s]];if(s==='b')return r[1].join('·')||'~';if((s==='g'||s==='c'||s==='m')&&x==null)return -1e9;return x}
function rows(){var q=S.q.replace(/\s+/g,'').toLowerCase(),on=Object.keys(S.it).filter(function(x){return S.it[x]});
  return R.filter(function(r){return (!S.b||(S.b===D.none?!r[1].length:r[1].indexOf(S.b)>=0))&&(!S.p||r[2]===S.p)&&(!S.e||r[3]===S.e)
    &&(!on.length||on.some(function(x){return (r[10]||'').indexOf(x)>=0}))&&(!q||(r[0]+' '+(r[11]||'')).replace(/\s+/g,'').toLowerCase().indexOf(q)>=0)})}
function draw(){var rs=rows();rs.sort(function(x,y){var a=val(x,S.s),b=val(y,S.s);if(typeof a==='string')return S.d*(a<b?-1:a>b?1:0)||y[4]-x[4];return S.d*(a-b)||y[4]-x[4]});
  var pages=Math.max(1,Math.ceil(rs.length/S.ps));if(S.pg>=pages)S.pg=pages-1;var from=S.pg*S.ps,show=rs.slice(from,from+S.ps);
  var tot=rs.reduce(function(a,r){return a+r[5]},0);
  $('kwsum').innerHTML='<span>'+LB.sum_n.replace('{n}','<b>'+fmt(rs.length)+'</b>')+'</span><span>'+LB.sum_v.replace('{v}','<b>'+fmt(tot)+'</b>')+'</span>';
  $('kwtb').innerHTML=show.length?show.map(function(r){var g=r[6];
    return '<tr data-r="'+R.indexOf(r)+'"'+(r[1].indexOf(D.own)>=0?' class="own"':'')+'><td'+(r[12]&&r[12].length?' title="'+esc(LB.alt+': '+r[12].join(', '))+'"':'')+'>'+(TRON()&&r[11]?esc(r[11]):esc(r[0]))+(r[12]&&r[12].length?' <span class="mute">+'+r[12].length+'</span>':'')+'</td><td>'+esc(r[1].join(' · ')||D.none)+'</td><td>'+esc(r[2])+'</td><td>'+esc(r[3]||'-')+'</td>'
      +'<td class="n">'+fmt(r[4])+'</td><td class="n">'+fmt(r[5])+'</td>'
      +'<td class="n '+(g==null?'':g>0?'up':g<0?'dn':'')+'">'+(g==null?LB.new:g+'%')+'</td><td>'+spark(r[7])+'</td>'
      +'<td class="n">'+(r[8]==null?'-':r[8].toFixed(2))+'</td>'
      +'<td class="n">'+(r[9]==null?'-':'<span class="cd '+(r[9]<34?'lo':r[9]<67?'mid':'hi')+'"></span>'+r[9])+'</td>'
      +'<td>'+(r[10]||'').split('').map(function(x){return '<span class="ib '+x+'" title="'+IT[x]+'">'+x.toUpperCase()+'</span>'}).join('')+'</td></tr>'}).join('')
    :'<tr><td colspan="11" class="mute">'+LB.empty+'</td></tr>';
  $('kwn').textContent=LB.range.replace('{n}',fmt(rs.length)).replace('{a}',fmt(rs.length?from+1:0)).replace('{b}',fmt(from+show.length));
  var p=S.pg,btn=function(i,l,dis,on){return '<button type="button" data-pg="'+i+'"'+(dis?' disabled':'')+(on?' class="on" aria-current="page"':'')+'>'+l+'</button>'},h='<span class="pgs">'+btn(0,'«',p===0)+btn(p-1,'‹',p===0);
  var lo=Math.max(0,p-2),hi=Math.min(pages-1,p+2);if(lo>0)h+=btn(0,1)+(lo>1?'<span class="gap">…</span>':'');for(var i=lo;i<=hi;i++)h+=btn(i,i+1,false,i===p);
  if(hi<pages-1)h+=(hi<pages-2?'<span class="gap">…</span>':'')+btn(pages-1,pages);h+=btn(p+1,'›',p>=pages-1)+btn(pages-1,'»',p>=pages-1)+'</span>';
  h+='<label>'+LB.per+' <select id="kwps">'+[25,50,100].map(function(n){return '<option'+(n===S.ps?' selected':'')+'>'+n+'</option>'}).join('')+'</select></label>';
  $('kwpg').innerHTML=h;
  [].forEach.call(document.querySelectorAll('#kwt th[data-s]'),function(th){var on=th.getAttribute('data-s')===S.s;th.classList.toggle('on',on);th.setAttribute('aria-sort',on?(S.d<0?'descending':'ascending'):'none')});
  $('kwsort').value=S.s}
document.querySelector('#kwt thead').addEventListener('click',function(e){var th=e.target.closest('th[data-s]');if(!th)return;var s=th.getAttribute('data-s');if(S.s===s)S.d=-S.d;else{S.s=s;S.d=(s==='k'||s==='b'||s==='p'||s==='e')?1:-1}S.pg=0;draw()});
[['kwb','b'],['kwp','p'],['kwe','e']].forEach(function(x){$(x[0]).addEventListener('change',function(e){S[x[1]]=e.target.value;S.pg=0;draw()})});
$('kwq').addEventListener('input',function(e){S.q=e.target.value;S.pg=0;draw()});
$('kwsort').addEventListener('change',function(e){S.s=e.target.value;S.d=-1;S.pg=0;draw()});
document.querySelector('#kwsec .kwi').addEventListener('click',function(e){var b=e.target.closest('[data-it]');if(!b)return;var x=b.getAttribute('data-it');S.it[x]=!S.it[x];b.setAttribute('aria-pressed',S.it[x]?'true':'false');S.pg=0;draw()});
$('kwpg').addEventListener('click',function(e){var b=e.target.closest('[data-pg]');if(!b||b.disabled)return;S.pg=+b.getAttribute('data-pg');draw();$('kwwrap').scrollTop=0;var r=$('kwsec').getBoundingClientRect();if(r.top<0)$('kwsec').scrollIntoView({block:'start'})});
$('kwpg').addEventListener('change',function(e){if(e.target.id!=='kwps')return;S.ps=+e.target.value;S.pg=0;draw()});
window.kwShow=function(o){if(o.b!=null){S.b=o.b;$('kwb').value=o.b}if(o.p!=null){S.p=o.p;$('kwp').value=o.p}if(o.e!=null){S.e=o.e;$('kwe').value=o.e}S.pg=0;draw();$('kwsec').scrollIntoView({behavior:'smooth',block:'start'})};
$('kwtb').addEventListener('pointermove',function(e){var sv=e.target.closest('.spk');if(!sv||!window.__tip){if(window.__tip)window.__tip.hide();return}var r=R[+sv.closest('tr').getAttribute('data-r')],a=r[7],b=sv.getBoundingClientRect(),i=Math.round((e.clientX-b.left)/b.width*(a.length-1));i=Math.max(0,Math.min(a.length-1,i));var m=MO[i];
  window.__tip.show(esc(r[0])+'<br>'+LB.ym.replace('{y}',m.slice(0,4)).replace('{m}',+m.slice(5,7))+' · '+LB.vol+' <b>'+fmt(a[i])+'</b>',e)});
$('kwtb').addEventListener('pointerleave',function(){if(window.__tip)window.__tip.hide()});
window.kwRedraw=draw;draw()})();
'''


def build_kw_section(K, months12, brand_order, need_order, cep_order, own, L, need_title='', intro='', tr=None):
    """L = i18n.Labels. tr = {검색어: 번역} (있으면 번역 토글이 표의 검색어도 바꾼다)"""
    tr = tr or {}; other_b = L('word.other_brands'); other = L('word.other')
    rows = []
    for r in K:
        yoy = round((r['v12'] / r['v_prev'] - 1) * 100) if r['v_prev'] else None
        ad = r.get('ad') or {}
        cpc = ad.get('cpc'); ci = ad.get('competition_index')
        cpc = None if cpc in (None, '') else cpc; ci = None if ci in (None, '') else ci
        it = r.get('it') or {}
        bs = [b if b in brand_order else other_b for b in r['b']][:2]
        bs = list(dict.fromkeys(bs))
        rows.append([r['k'], bs, (r['need'] or [other])[0], (r['cep'] or [''])[0], round(r['v12'] / 12), r['v12'], yoy, r['s'][-12:],
                     round(cpc, 2) if cpc is not None else None, ci, ''.join(x for x in 'icnt' if it.get(x)), tr.get(r['k'], ''), r.get('alt') or []])
    rows.sort(key=lambda x: -x[5])
    bo = list(brand_order) + ([other_b] if any(other_b in r[1] for r in rows) else [])
    used_p = list(dict.fromkeys([p for p in list(need_order) + [other] if any(r[2] == p for r in rows)]))
    lb = L.js(); lb['it'] = L('intent_names')
    data = dict(months=months12, rows=rows, brands=bo, purposes=used_p, ceps=list(cep_order), own=own, none=L('word.no_brand'), ptitle=need_title, L=lb)
    blob = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    pt = need_title; IT = L('intent_names')
    ib = ''.join(f'<button type="button" class="ib {x} it-f" data-it="{x}" aria-pressed="false">{x.upper()} <span class="itn">{IT[x]}</span></button>' for x in 'icnt')
    return f'''<section id="kwsec" class="band"><div class="wrap"><div class="num">{L('num.kw')}</div><h2>{L('h2.kw')}</h2>
{intro}
<div class="kwbar"><select id="kwb" aria-label="{L('h.brand')}"></select><select id="kwp" aria-label="{pt}"></select><select id="kwe" aria-label="{L('h.cep_full')}"></select>
<label>{L('kw.sort')} <select id="kwsort"><option value="v">{L('h.vavg')}</option><option value="t">{L('h.v12v')}</option><option value="g">{L('h.yoy')}</option><option value="c">CPC (USD)</option><option value="m">{L('h.ad_comp')}</option></select></label>
<span class="kwi" role="group" aria-label="{L('h.intent')}"><span class="mute">{L('h.intent')}</span>{ib}</span>
<input type="search" id="kwq" placeholder="{L('kw.search')}" aria-label="{L('kw.search')}" autocomplete="off"><span class="mute" id="kwn"></span></div>
<div class="kwsum" id="kwsum"></div>
<div class="kwwrap" id="kwwrap"><table class="kwt" id="kwt"><thead><tr><th data-s="k">{L('h.kw')}</th><th data-s="b">{L('h.brand')}</th><th data-s="p">{pt}</th><th data-s="e">{L('h.cep_full')}</th><th class="n" data-s="v">{L('h.vavg')}</th><th class="n" data-s="t">{L('h.v12v')}</th><th class="n" data-s="g">{L('h.yoy')}</th><th class="sp">{L('h.trend')}</th><th class="n" data-s="c">CPC (USD)</th><th class="n" data-s="m">{L('h.ad_comp')}</th><th data-s="i">{L('h.intent')}</th></tr></thead><tbody id="kwtb"></tbody></table></div>
<div class="kwpg" id="kwpg"></div>
<p class="calc"><b>{L('calc')}</b> {L('kw.calc')} <a href="#c13">[C13]</a></p>
<script type="application/json" id="kwdata">{blob}</script>
<script>{JS}</script>
</div></section>'''
