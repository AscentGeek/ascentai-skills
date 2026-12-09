"""리포트 질문하기 영역 (sample capability). build_qa_section(context_text, title, suggestions)"""
import json

QA_CSS = """
#sq .qa-box{display:flex;gap:8px;align-items:flex-end}
#sq textarea{flex:1;min-height:64px;padding:10px 12px;border:1px solid var(--line);border-radius:8px;font:inherit;resize:vertical;background:var(--panel,#fff);color:inherit}
#sq .qa-btn{padding:10px 18px;border:0;border-radius:8px;background:var(--band2,#1d2b53);color:#fff;font:inherit;font-weight:700;cursor:pointer}
#sq .qa-btn:disabled{opacity:.5;cursor:default}
#sq .qa-chips{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 4px}
#sq .qa-chips button{border:1px solid var(--line);background:var(--panel,#fff);border-radius:999px;padding:5px 12px;font:inherit;font-size:.86em;cursor:pointer;color:inherit}
#sq .qa-chips button:hover{border-color:var(--acc)}
#sq .qa-log{display:flex;flex-direction:column;gap:12px;margin-top:16px}
#sq .qa-q{align-self:flex-end;max-width:80%;background:#eef1f8;border-radius:10px;padding:8px 12px;white-space:pre-wrap}
#sq .qa-a{border-left:3px solid var(--acc);padding:4px 0 4px 14px;white-space:pre-wrap;line-height:1.65}
#sq .qa-a.err{border-color:#c0392b;color:#c0392b}
#sq .qa-foot{display:flex;justify-content:space-between;gap:12px;margin-top:10px}
#sq .qa-foot button{border:0;background:none;color:var(--mute,#667);text-decoration:underline;cursor:pointer;font:inherit;font-size:.86em}
#sq .qa-off{display:none}
"""

QA_JS = r"""
<script>
(function(){
  var CTX=JSON.parse(document.getElementById('qactx').textContent);
  var box=document.getElementById('qa'), off=document.getElementById('qaoff');
  var ta=document.getElementById('qain'), btn=document.getElementById('qago'), log=document.getElementById('qalog'), clr=document.getElementById('qaclr');
  var hist=[], busy=false, ctrl=null, sample=null;
  var KW=null;
  function kw(){ if(!KW){ try{ KW=JSON.parse(document.getElementById('kwdata').textContent);}catch(e){KW={rows:[]};} } return KW; }
  var Q=CTX.L;
  var SYS=Q.sys+'\n\n'+Q.title_label+': '+CTX.title+'\n<report>\n'+CTX.text+'\n</report>';
  var TOOLS=[{name:'search_keywords',
    description:Q.tool_desc,
    inputSchema:{type:'object',properties:{
      contains:{type:'string',description:Q.p_contains},
      brand:{type:'string',description:Q.p_brand},
      need:{type:'string',description:Q.p_need},
      cep:{type:'string',description:Q.p_cep},
      limit:{type:'integer',description:Q.p_limit}}},
    execute:function(a){
      a=a||{}; var D=kw(), out=[], n=0, sum=0, c=(a.contains||'').replace(/\s/g,'').toLowerCase();
      D.rows.forEach(function(r){
        if(c && r[0].replace(/\s/g,'').toLowerCase().indexOf(c)<0) return;
        if(a.brand){ if(a.brand===Q.none){ if(r[1].length) return; } else if(r[1].indexOf(a.brand)<0) return; }
        if(a.need && String(r[2]).indexOf(a.need)<0) return;
        if(a.cep && String(r[3]).indexOf(a.cep)<0) return;
        n++; sum+=r[5]||0; out.push(r);
      });
      out.sort(function(x,y){return (y[5]||0)-(x[5]||0)});
      var lim=Math.min(Math.max(a.limit||15,1),40);
      return {matched:n, volume_12m_sum:sum, top:out.slice(0,lim).map(function(r){return {keyword:r[0],brands:r[1],need:r[2],cep:r[3]||'',volume_12m:r[5],yoy_pct:r[6]}})};
    }}];
  function add(cls,t){var d=document.createElement('div');d.className=cls;d.textContent=t;log.appendChild(d);return d;}
  function setBusy(b){busy=b;btn.disabled=false;btn.textContent=b?Q.stop:Q.ask;ta.disabled=b;}
  async function ask(q){
    q=(q||'').trim(); if(!q||busy) return;
    if(!sample){ add('qa-a err',Q.off_short); return; }
    add('qa-q',q); var a=add('qa-a',Q.thinking); ta.value='';
    hist.push({role:'user',content:q});
    var msgs=[{role:'user',content:SYS+'\n\n'+Q.q_label+': '+hist[0].content}].concat(hist.slice(1));
    ctrl=new AbortController(); setBusy(true);
    try{
      var r=await sample(msgs,{cache:false,signal:ctrl.signal,tools:TOOLS,modelTier:'default',onText:function(e){a.textContent=e.text;}});
      a.textContent=r.text||Q.empty;
      hist.push({role:'assistant',content:r.text||''});
    }catch(e){
      hist.pop();
      if(e&&e.code==='not_granted'){ box.classList.add('qa-off'); off.classList.remove('qa-off'); }
      else if(e&&e.name==='AbortError'){ a.textContent=(a.textContent||'')+'\n'+Q.stopped; }
      else { a.className='qa-a err'; a.textContent=(e&&e.code==='rate_limited')?Q.rate:Q.fail+(e&&e.message?': '+e.message:''); }
    }finally{ ctrl=null; setBusy(false); ta.focus(); }
  }
  btn.addEventListener('click',function(){ if(busy&&ctrl){ctrl.abort();return;} ask(ta.value); });
  ta.addEventListener('keydown',function(e){ if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault(); ask(ta.value);} });
  document.querySelectorAll('#qachips button').forEach(function(b){ b.addEventListener('click',function(){ ask(b.textContent); }); });
  clr.addEventListener('click',function(){ if(busy) return; hist=[]; log.textContent=''; });
  btn.disabled=true; btn.textContent=Q.prep;
  window.claude && window.claude.use ? window.claude.use('sample').then(function(s){
    sample=s; if(!s){ box.classList.add('qa-off'); off.classList.remove('qa-off'); return; }
    btn.disabled=false; btn.textContent=Q.ask;
  }).catch(function(){ box.classList.add('qa-off'); off.classList.remove('qa-off'); }) : (box.classList.add('qa-off'), off.classList.remove('qa-off'));
})();
</script>
"""


def build_qa_section(context_text, title, suggestions, L):
    """L = i18n.Labels. 질문 영역 문구·Claude에게 주는 규칙을 리포트 언어로 쓴다."""
    q = {k[3:]: v for k, v in L.d.items() if k.startswith('qa.') and isinstance(v, str)}
    q['none'] = L('word.no_brand')
    ctx = json.dumps({'title': title, 'text': context_text, 'L': q}, ensure_ascii=False).replace('<', '\\u003c')
    chips = ''.join(f'<button type="button">{s}</button>' for s in suggestions)
    ph = L('qa.placeholder', ex=suggestions[1] if len(suggestions) > 1 else (suggestions[0] if suggestions else ''))
    return f'''<section id="sq" class="band"><div class="wrap"><div class="num">Q&amp;A</div><h2>{L('h2.qa')}</h2>
<p style="max-width:86ch">{L('qa.intro')}</p>
<div id="qa"><div class="qa-chips" id="qachips">{chips}</div>
<div class="qa-box"><textarea id="qain" placeholder="{ph}" aria-label="{L('qa.ask')}"></textarea><button class="qa-btn" id="qago" type="button">{L('qa.ask')}</button></div>
<div class="qa-log" id="qalog" aria-live="polite"></div>
<div class="qa-foot"><span class="small mute">{L('qa.foot')}</span><button type="button" id="qaclr">{L('qa.clear')}</button></div></div>
<p id="qaoff" class="qa-off small mute">{L('qa.off')}</p>
<script type="application/json" id="qactx">{ctx}</script>
</div></section>
{QA_JS}'''


def report_text(doc, start_id='s0', stop_id='kwsec'):
    import re, html
    i = doc.index(f'id="{start_id}"'); j = doc.index(f'id="{stop_id}"')
    t = doc[i:j]
    t = re.sub(r'<script.*?</script>|<style.*?</style>|<svg.*?</svg>', ' ', t, flags=re.S)
    t = re.sub(r'</(tr|li|p|h2|h3|h4|div)>', '\n', t)
    t = re.sub(r'</t[dh]>', ' | ', t)
    t = html.unescape(re.sub('<[^>]+>', ' ', t))
    t = re.sub(r'[ \t]+', ' ', t); t = re.sub(r'\n\s*\n+', '\n', t)
    return t.strip()
