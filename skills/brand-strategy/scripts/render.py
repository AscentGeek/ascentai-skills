#!/usr/bin/env python3
"""render.py <회차> · work/analysis.json + work/keywords.json + work/strategy.json → report/index.html

숫자·표·차트·계산 주석·키워드 상세·질문하기는 데이터에서 자동으로 만든다.
제목·해석 문장·판정에 붙일 실행 계획·실행 계획·로드맵·KPI 는 strategy.json 에서 읽는다(references/strategy-spec.md).
화면 문구는 config 의 lang(리포트 언어)으로 labels/<lang>.json 에서 읽는다. 시장(gl)은 따로 정한다.
성별·연령은 데이터에 있을 때만(kr) 보이고, 없으면(jp·us) 검색 인텐트로 바꿔 보인다.
config 의 translations 파일({원문: 번역})이 있으면 검색어 번역 토글을 단다(시장 언어 ≠ 리포트 언어일 때).
"""
import collections, json, os, re, sys

# 빌드가 skill.yaml 의 값을 박는다 (AGENTS.md §7) · 여기에 숫자를 적지 않는다
SKILL_NAME = "__SKILL_NAME__"
SKILL_VERSION = "__SKILL_VERSION__"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import report_kit as K
from report_kit import E, f, pct, line_svg, bars, season_svg
from kw_detail import build_kw_section
from qa_section import build_qa_section, report_text, QA_CSS
from lmkit import Run, intent
from i18n import Labels

TAGC = {'방어': 't-up', '극복': 't-dn', '기회': 't-op', '장기': 't-lt'}
JC = {'우위': 'j-up', '경합': 'j-mid', '열위': 'j-dn'}
COLS = ['#3B4A60', '#7F18FF', '#1ABC9C', '#FBBD08', '#AAB4C4', '#CD3197']   # LM 토큰: gray-700 · violet · success · warning · gray-400 · magenta
TRCSS = '.kw-t{display:none}body.kw-translated .kw-o{display:none}body.kw-translated .kw-t{display:inline}.trb{margin-left:6px;flex:none;font:600 13px "Red Hat Text",sans-serif;border:1px solid var(--line);background:var(--panel);color:var(--ink);border-radius:6px;padding:6px 10px;margin-block:6px;cursor:pointer}body.kw-translated .trb{background:var(--ink);color:#fff}'


def RD(x):  # 문자열 또는 문자열 목록 → <li> / <p>
    if not x: return ''
    if isinstance(x, str): return f'<p class="read">{x}</p>'
    return '<ul class="read" style="list-style:none">' + ''.join(f'<li>{i}</li>' for i in x) + '</ul>'


def main(run):
    X = Run(run); c = X.cfg; W = os.path.join(run, 'work')
    L = Labels(X.lang, X.gl); K.set_labels(L)
    A = json.load(open(os.path.join(W, 'analysis.json'), encoding='utf-8'))
    KW = json.load(open(os.path.join(W, 'keywords.json'), encoding='utf-8'))
    S = json.load(open(os.path.join(W, 'strategy.json'), encoding='utf-8'))
    TR = json.load(open(X.path(c['translations']), encoding='utf-8')) if c.get('translations') else {}
    def kw(k):  # 검색어 한 개 (번역이 있으면 원문·번역 둘 다)
        t = TR.get(k)
        return E(k) if not t else f'<span class="kw-o">{E(k)}</span><span class="kw-t">{E(t)}</span>'
    def kws(ks, sep=' · '): return sep.join(kw(k) for k in ks)
    SEC = S.get('sections', {})
    def st(k, d): return (SEC.get(k) or {}).get('title') or d
    def rd(k, key='read'): return (SEC.get(k) or {}).get(key)
    OWN = A['subject']; LEAD = A['lead']; bm = A['brands']; o = bm[OWN]; T = A['total12']; M = A['months']
    cat = A['mode'] == 'category'; seed = A.get('seed') or ''
    NT = c.get('need_title') or L('need_title.' + ('category' if cat else 'brand'))
    p0, p1 = M[36], M[47]; period = f'{p0} ~ {p1}'
    CL = lambda cid, txt: f'<p class="calc"><b>{L("calc")}</b> {txt} <a href="#{cid}">[{cid.upper()}]</a></p>'
    md = A['demo']; has_demo = bool(md)
    jmap = {j['id']: j for j in A['judge']}
    # ---------- 판정 표 (자리·참고 문구는 리포트 언어로 다시 만든다) ----------
    def seat_note(j):
        i = j['id']
        if i == 'share': return L('seat.share'), ''
        if i == 'path:category': return L('seat.path_cat'), ''
        kind_, g = i.split(':', 1)
        if kind_ == 'need':
            v = A['needs'][g]; return L('seat.need', g=g, nt=NT), L('note.need', nt=NT, v=f(v['v12']), yoy=pct(v['yoy']) if v['yoy'] is not None else '–')
        if kind_ == 'cep':
            v = A['cep'][g]; return L('seat.cep', g=g), L('note.cep', v=f(v['v12']), yoy=pct(v['yoy']) if v['yoy'] is not None else '–')
        if kind_ == 'aio':
            if g == 'all': return L('seat.aio_all'), ''
            return L('seat.aio', g=g), L('note.aio', v=f(A['aio']['by_need'][g]['total']))
        if kind_ == 'path':
            return L('seat.path', b=g, own=OWN), L('note.path', b=g, own=OWN, x=j['own'], y=j['other_v'])
        return j['seat'], j.get('note', '')
    def unit(u): return L('unit.route') if u == '길' else u
    sel = S.get('judge') or [{'id': j['id']} for j in A['judge']]
    # 판정 행 순서: 시장 몫 → 검색 목적 → 상황 → AI 개요 → 경로. 같은 묶음 안에서는 검색량이 큰 순서(strategy 의 순서와 상관없이)
    GORD = {'share': 0, 'need': 1, 'cep': 2, 'aio': 3, 'path': 4}
    def jvol(i):
        k, _, g = i.partition(':')
        if k == 'need': return A['needs'].get(g, {}).get('v12', 0)
        if k == 'cep': return A['cep'].get(g, {}).get('v12', 0)
        if k == 'aio': return 1e18 if g == 'all' else ((A.get('aio') or {}).get('by_need', {}).get(g, {}).get('total', 0))
        return 0
    sel = sorted(sel, key=lambda s_: (GORD.get(s_['id'].split(':')[0], 9), -jvol(s_['id'])))
    jrows = []
    for s_ in sel:
        j = jmap.get(s_['id'])
        if not j: continue
        u = unit(j['unit'])
        ov = f"{j['own']:,}{u}" if isinstance(j['own'], int) else f"{j['own']}{u}"
        lv = f"{j['other_v']:,}{u}" if isinstance(j['other_v'], int) else f"{j['other_v']}{u}"
        if j['id'].startswith('path:') and j['id'] != 'path:category':
            own_s, oth_s = L('judge.path_in', b=j['other'], own=OWN, n=j['own']), L('judge.path_out', b=j['other'], own=OWN, n=j['other_v'])
        else:
            own_s = L('judge.rank', v=ov, r=j['rank']) if j.get('rank') else ov
            oth_s = f"{j['other']} {lv}"
        seat, note = seat_note(j)
        # plan 은 번호(1)로도 문구('방어 ①')로도 쓴다 — spec 이 「실행 계획 번호」라 적어
        # 정수를 넣는 경우가 있는데, 그대로 E()(html.escape)에 넘기면 터진다. 문자열로 맞춘다.
        plan_v = s_.get('plan', '')
        jrows.append((s_.get('seat') or seat, own_s, oth_s, j['verdict'],
                      s_.get('note') or note, '' if plan_v == '' else str(plan_v)))
    cnt = collections.Counter(r[3] for r in jrows)
    # ---------- 표 조각 ----------
    TOP = A['top']; aio = A.get('aio') or {}; aio_p = {b: p for b, _, p in aio.get('brands', [])}
    cat_routes = (A['paths'].get('category') or {}).get('routes', {})
    share_rows = ''.join(
        f"<tr class='{'own' if b == OWN else ''}'><td>{i}</td><td><b>{E(b)}</b></td><td class='n'>{f(bm[b]['v12'])}</td><td class='n'><b>{bm[b]['share']}%</b></td>"
        f"<td class='n'>{pct(bm[b]['yoy']) if bm[b]['yoy'] is not None else L('new')}</td><td class='n'>{bm[b]['share_prev']}%</td><td class='n'>{bm[b]['share_3y']}%</td>"
        + (f"<td class='n'>{cat_routes.get(b, '–')}</td>" if cat_routes else '') + (f"<td class='n'>{aio_p.get(b, 0)}%</td>" if aio else '')
        + f"<td class='small'>{kws(k for _, k in bm[b]['top'][:2])}</td></tr>" for i, b in enumerate(TOP, 1))
    n_oth = A['n_brands'] - len(TOP)
    if n_oth > 0:
        share_rows += f"<tr><td></td><td>{L('others_n', n=n_oth)}</td><td class='n'>{f(A['others'])}</td><td class='n'>{A['others'] / T * 100:.1f}%</td><td colspan='9'></td></tr>"
    share_head = (f'<th>#</th><th>{L("h.brand")}</th><th class="n">{L("h.v12")}</th><th class="n">{L("h.share")}</th><th class="n">{L("h.yoy")}</th><th class="n">{L("h.share_prev")}</th><th class="n">{L("h.share_3y")}</th>'
                  + (f'<th class="n">{L("h.cat_routes")}</th>' if cat_routes else '') + (f'<th class="n">{L("h.aio_mention")}</th>' if aio else '') + f'<th>{L("h.top_kw")}</th>')
    def need_table(nd, by_need, branded_col=True, aio_cols=True):
        aio_cols = aio_cols and bool(aio)
        rows = ''
        for g, v in sorted(nd.items(), key=lambda x: -x[1]['v12']):
            bn = dict(v['brands']); lead_s = f"{v['lead'][0]} {v['lead'][1]}%" if v['lead'] else L('none')
            an = (by_need or {}).get(g) or {}; ab = an.get('brands', [])
            own_a = next((p for b, _, p in ab if b == OWN), 0) if an else None
            rows += (f"<tr><td><b>{E(g)}</b></td><td class='n'>{f(v['v12'])}</td><td class='n'>{pct(v['yoy']) if v['yoy'] is not None else '–'}</td>"
                     + (f"<td class='n'>{v['branded']}%</td>" if branded_col else '')
                     + f"<td>{E(lead_s)}</td><td class='n'>{f(bn[OWN]) if bn.get(OWN) else '–'}</td>"
                     + (f"<td>{E(' · '.join(b for b, _, _ in ab[:3])) or '–'}</td><td class='n'><b>{(str(own_a) + '%') if own_a is not None else '–'}</b></td>" if aio_cols else '')
                     + f"<td class='small'>{kws(k for _, k in v['top'][:3])}</td></tr>")
        head = (f'<th>{E(NT)}</th><th class="n">{L("h.m12")}</th><th class="n">{L("h.yoy")}</th>' + (f'<th class="n">{L("h.branded")}</th>' if branded_col else '')
                + f'<th>{L("h.need_lead", nt=NT)}</th><th class="n">{E(OWN)}</th>' + (f'<th>{L("h.aio_brands")}</th><th class="n">{L("h.aio_own", own=E(OWN))}</th>' if aio_cols else '') + f'<th>{L("h.top_kw")}</th>')
        return f'<div class="scroll"><table class="stack"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'
    cep_rows = ''.join(f"<tr><td><b>{E(g)}</b></td><td class='n'>{f(v['v12'])}</td><td class='n'>{pct(v['yoy']) if v['yoy'] is not None else '–'}</td><td>{E(' · '.join(f'{b} {x:,}' for b, x in v['brands'][:3])) or L('none')}</td><td class='small'>{kws(k for _, k in v['top'][:3])}</td></tr>"
                       for g, v in sorted(A['cep'].items(), key=lambda x: -x[1]['v12']) if v['v12'] >= T * 0.0005)
    aio_rows = ''.join(f"<tr class='{'own' if b == OWN else ''}'><td><b>{E(b)}</b></td><td class='n'>{p_}%</td><td class='n'>{bm[b]['share'] if b in bm else 0}%</td></tr>" for b, v, p_ in aio.get('brands', [])[:12])
    aio_cep = A.get('aio_cep') or {}
    aio_cep_tab = ''
    if aio_cep.get(OWN):
        cmp_b = [OWN] + [b for b in TOP if b != OWN and b in aio_cep][:4]
        names = sorted([g[0] for g in X.cep if any(g[0] in aio_cep[b]['cep'] for b in cmp_b)], key=lambda g: -A['cep'].get(g, {}).get('v12', 0))
        if names:
            aio_cep_tab = (f'<div class="scroll"><table class="stack"><thead><tr><th>{L("h.cep")}</th>' + ''.join(f'<th class="n">{E(b)}</th>' for b in cmp_b) + '</tr></thead><tbody>'
                           + ''.join('<tr><td><b>' + E(g) + '</b></td>' + ''.join(f"<td class='n'>{aio_cep[b]['cep'].get(g, 0)}%</td>" for b in cmp_b) + '</tr>' for g in names) + '</tbody></table></div>')
    dom_s = ' · '.join(f'{E(h)} {n}' for h, n in aio.get('domains', [])[:8])
    mon = TOP[:5] + ([OWN] if OWN not in TOP[:5] else [])
    lines_svg = line_svg([bm[b]['monthly'] for b in mon], M, h=260, colors=[('var(--acc)' if b == OWN else COLS[i % len(COLS)]) for i, b in enumerate(mon)], names=mon)
    yl = A['year_labels']
    od = A['demo_brand'].get(OWN, {})
    ITN = L('intent_names')  # {i,c,n,t}
    own_int = intent([r for r in KW if r['market'] and OWN in r['b']])
    # 경로 표
    P = A['paths']; own_p = P.get('own', [])
    path_html = ''
    if own_p:
        tb = set().union(*[set(x['routes']) for x in own_p])
        tb = sorted(tb, key=lambda b: -sum(x['routes'].get(b, 0) for x in own_p))[:8]
        def hops(b): return ' · '.join(f'{kw(a)} → {kw(z)}' for x in own_p for a, z, _ in x['hops'].get(b, [])[:1])
        if tb:
            path_html = (f'<div class="scroll"><table class="stack"><thead><tr><th>{L("h.brand")}</th>' + ''.join(f"<th class='n'>{L('h.routes_of', file=E(x['file']))}</th>" for x in own_p)
                         + f'<th>{L("h.hop")}</th></tr></thead><tbody>'
                         + ''.join(f"<tr><td><b>{E(b)}</b></td>" + ''.join(f"<td class='n'>{x['routes'].get(b, 0)}</td>" for x in own_p) + f"<td class='small'>{hops(b)}</td></tr>" for b in tb)
                         + '</tbody></table></div>')
        rev = ' '.join(L('path.rev', b=E(b), n=x['fwd'], own=E(OWN), m=x['routes'].get(OWN, 0)) for b, x in (P.get('competitors') or {}).items())
        fw = ' '.join(L('path.fwd', file=E(x['file']), n=x['fwd'], m=sum(x['routes'].values())) for x in own_p)
        nxt = ' · '.join(f'{kw(k)} {n}' for k, n in own_p[0]['next'][:5])
        path_html += f'<p class="small mute">{fw} {rev} {L("path.next", own=E(OWN))}: {nxt}</p>'
        path_html += CL('c8', L('calc.c8', files=', '.join(L('calc.c8_item', file=x['file'], n=x['fwd']) for x in own_p)))
    catp = P.get('category')
    cat_html = ''
    if catp:
        def gname(g): return L('word.brand') if g == '브랜드' else (L('word.other') if g == '기타' else g)
        cat_html = ('<p>' + L('path.cat', n=f"{catp['n']:,}", m=f"{catp['with_brand']:,}", p=f"{catp['with_brand'] / catp['n'] * 100:.1f}") + ' '
                    + L('path.cat_routes') + ': ' + (E(' · '.join(f'{b} {n}' for b, n in list(catp['routes'].items())[:8])) or L('none')) + '. '
                    + L('path.cat_next') + ': ' + E(' · '.join(f'{gname(g)} {n}' for g, n in catp['next'][:6])) + '.</p>'
                    + CL('c8', L('calc.c8_cat')))
    # 실행 묶음
    def match(r, flt):
        if 'any_of' in flt and not any(match(r, x) for x in flt['any_of']): return False
        b = flt.get('brand')
        if b == 'subject' and OWN not in r['b']: return False
        if b == 'none' and r['b']: return False
        if b == 'any' and not r['b']: return False
        if b and b not in ('subject', 'none', 'any') and b not in r['b']: return False
        if flt.get('need') and not set(flt['need']) & set(r['need']): return False
        if flt.get('cep') and not set(flt['cep']) & set(r['cep']): return False
        if flt.get('channel') and not r['c']: return False
        if flt.get('contains') and not any(x in r['k'] for x in flt['contains']): return False
        return True
    g_rows = ''
    for g in S.get('ad_groups', []):
        rs = sorted([r for r in KW if match(r, g.get('filter', {}))], key=lambda r: -r['v12'])[:g.get('n', 8)]
        v = sum(r['v12'] for r in rs); cw = [(r['ad'].get('cpc'), r['v12']) for r in rs if r['ad'].get('cpc')]
        cpc = sum(x * w for x, w in cw) / sum(w for _, w in cw) if cw and sum(w for _, w in cw) else None
        comp = collections.Counter(r['ad'].get('competition') for r in rs if r['ad'].get('competition')).most_common(1)
        kc = L.kind_code(g.get('kind', ''))
        g_rows += (f"<tr><td><span class='tag {TAGC.get(kc, 't-lt')}'>{E(L.kind(kc))}</span></td><td><b>{E(g['title'])}</b><div class='small mute'>{kws((r['k'] for r in rs[:6]), ', ')}</div></td>"
                   f"<td class='n'>{f(v)}</td><td class='n'>{('%.2f' % cpc) if cpc else '–'}</td><td>{E(L('comp.' + comp[0][0]) if comp and L.has('comp.' + comp[0][0]) else (comp[0][0] if comp else '–'))}</td></tr>")
    # ---------- HTML ----------
    # 네이버 미수집 달 안내 (AR-61) · 3년 전 대비 · 3년 전 몫은 analyze.py 가 같은 달끼리 뺀 값이다
    nvm = A.get('nvmiss') or {}
    nvm_note = f'<p class="small mute">{L("note.nvmiss", kw=nvm["kw"], m=nvm["months"])}</p>' if nvm.get('kw') else ''
    title = S.get('title') or L('title', seed=seed)
    mode_w = L('word.category' if cat else 'word.brand')
    kicker = L('kicker', mode=mode_w, seed=E(seed), own=E(OWN), market=L.country, src=L.source, m0=M[0], m1=M[-1], period=period)
    kpis = S.get('kpis') or [
        dict(value=L.big(T), label=L('kpi.market', what=L('word.category' if cat else 'word.brand_sum'), yoy=pct(A["yoy"]))),
        dict(value=f"{o['share']}%", label=L('kpi.own', own=OWN, r=A['rank'], s3=o['share_3y'])),
        dict(value=f"{bm[LEAD]['share']}%", label=L('kpi.lead', lead=LEAD)),
        dict(value=f"{cnt['우위']} · {cnt['경합']} · {cnt['열위']}", label=L('kpi.judge'))]
    nav = [('s0', L('nav.s0')), ('s1', L('nav.s1')), ('s2', L('nav.s2')), ('s3', L('nav.s3')), ('s4', L('nav.s4', nt=NT)), ('s5', L('nav.s5')),
           ('s6', L('nav.s6', own=OWN)), ('s7', L('nav.s7')), ('kwsec', L('nav.kw')), ('sq', L('nav.qa')), ('sa', L('nav.app'))]
    if not P: nav = [x for x in nav if x[0] != 's5']
    trbtn = f'<button type="button" class="trb" aria-pressed="false">{L("tr_btn")}</button>' if TR else ''
    H = [f'''<!DOCTYPE html><html lang="{L.html_lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)}</title>
<meta name="claude:search" content="{E(L('meta_desc', seed=seed, nt=NT, own=OWN))}">
<link rel="preconnect" href="https://fonts.googleapis.com">{L.font_link}
<style>{K.css}{K.KWCSS}{QA_CSS}{TRCSS if TR else ''}{K.THEME}{L.font_css}</style>
<script>new MutationObserver(()=>{{for(const c of document.querySelectorAll('.stack td:not([data-l])')){{let i=0,p=c;while(p=p.previousElementSibling)i+=p.colSpan;c.dataset.l=c.closest('table').rows[0].cells[i]?.textContent||''}}}}).observe(document,{{childList:true,subtree:true}})</script>
</head><body>
<header class="hero band"><div class="wrap"><div class="k">{kicker}</div>
<h1>{E(title)}</h1><p class="lede">{S.get('lede', '')}</p>
<div class="kpis">{''.join(f'<div class="kpi"><b>{E(str(k["value"]))}</b><span>{E(k["label"])}</span></div>' for k in kpis)}</div>
<p class="k" style="margin-top:12px">{L('hero_calc')}</p></div></header>
<nav class="nav" aria-label="{L('nav.label')}"><div class="wrap">{''.join(f'<a href="#{a}">{E(b)}</a>' for a, b in nav)}{trbtn}</div></nav>''']
    sm = S.get('summary', {})
    H.append(f'''<section id="s0" class="band"><div class="wrap"><div class="num">00</div><h2>{L('h2.s0')}</h2>
<div class="grid2"><div class="panel"><h3>{L('h3.market')}</h3><ul>{''.join(f'<li>{x}</li>' for x in sm.get('market', []))}</ul></div>
<div class="panel"><h3>{E(OWN)}</h3><ul>{''.join(f'<li>{x}</li>' for x in sm.get('subject', []))}</ul></div></div>
{f'<p class="read">{sm["plan"]}</p>' if sm.get('plan') else ''}</div></section>''')
    # 01
    vs = A.get('variants')
    n_s = f"{A['n']:,}"; ncat_s = f"{A.get('n_cat', 0):,}"
    var_note = (f'<p class="small mute">' + L('s1.variants', g=f"{vs['groups']:,}", n=f"{vs['removed']:,}", v=f(vs['v12_removed'])) + '</p>') if vs and vs.get('removed') else ''
    if cat:
        words = ' · '.join(E(w) for w in c.get('category_words', [seed]))
        s1_left = (f'<p style="max-width:86ch">{L("s1.cat_def")}</p>'
                   f'<ol><li><b>{L("s1.cat_words")}:</b> {words}</li><li><b>{L("s1.collect")}:</b> {L("s1.collect_cat", n=n_s)}</li>'
                   f'<li><b>{L("s1.brands")}:</b> {L("s1.brands_cat", n=A["n_brands"], top=len(TOP))}</li><li><b>{L("s1.subject")}:</b> {E(OWN)}</li></ol>{var_note}')
        s1_right = f'<h3>{L("s1.kinds_h")}</h3><p class="small">{L("s1.kinds")}</p>'
    else:
        s1_left = (f'<p style="max-width:86ch">{L("s1.brand_def", n=A["n_brands"])}</p>'
                   f'<ol><li><b>{L("s1.cands")}:</b> {L("s1.cands_t", brands=", ".join(E(b) for b in A["order"]))}</li><li><b>{L("s1.collect")}:</b> {L("s1.collect_brand", n=n_s)}</li><li><b>{L("s1.subject")}:</b> {E(OWN)}</li></ol>{var_note}')
        s1_right = f'<h3>{L("s1.catcmp_h")}</h3><p class="small">{L("s1.catcmp", n=ncat_s, nt=NT)}</p>' if A.get('n_cat') else ''
    prods = c.get('products') or {}
    if prods: s1_right = f'<div class="panel"><h3>{L("s1.prods_h")}</h3><p class="small">{" · ".join(f"{E(k)} → {E(v)}" for k, v in prods.items())}</p>{s1_right}</div>'
    else: s1_right = f'<div class="panel">{s1_right}</div>' if s1_right else ''
    H.append(f'''<section id="s1" class="band"><div class="wrap"><div class="num">01</div><h2>{st('s1', L('h2.s1'))}</h2>
<div class="grid2"><div>{s1_left}</div>{s1_right}</div>{RD(rd('s1', 'note'))}</div></section>''')
    # 02
    comp = A.get('composition')
    comp_html = ''
    if comp:
        comp_html = (f'<div class="panel"><h3>{L("s2.comp_h")}</h3><div class="scroll"><table><thead><tr><th></th><th class="n">{L("h.y3")}</th><th class="n">{L("h.yprev")}</th><th class="n">{L("h.now")}</th><th class="n">{L("h.m12")}</th><th class="n">{L("h.kwn")}</th></tr></thead><tbody>'
                     + ''.join(f"<tr><td><b>{L('kind.' + k)}</b></td><td class='n'>{comp[k]['share_3y']}%</td><td class='n'>{comp[k]['share_prev']}%</td><td class='n'><b>{comp[k]['share']}%</b></td><td class='n'>{f(comp[k]['v12'])}</td><td class='n'>{comp[k]['n']:,}</td></tr>" for k in ['니즈', '브랜드', '판매처'] if k in comp)
                     + '</tbody></table></div>' + CL('c2', L('calc.c2')) + '</div>')
    pk = max(A['season_idx'].items(), key=lambda x: x[1]); lo = min(A['season_idx'].items(), key=lambda x: x[1])
    it = A['intent']
    int_line = L('s2.intent', t=it.get('t', 0), c=it.get('c', 0), i=it.get('i', 0), n=it.get('n', 0))
    if has_demo:
        who = (f'<div class="panel" style="margin-top:16px"><h3>{L("s2.who_h")}</h3>'
               + bars([(L('demo.female'), md.get('여성', 0)), (L('demo.20s'), round(md.get('20~24', 0) + md.get('25~29', 0), 1)), (L('demo.30s'), md.get('30대', 0)), (L('demo.40s'), md.get('40대', 0)), (L('demo.50s'), md.get('50대+', 0)), (L('demo.10s'), md.get('10대', 0))], unit='%', mx=100)
               + f'<p class="small mute">{int_line}</p>' + CL('c4', L('calc.c4_demo', cover=A['demo_cover'])) + '</div>')
    else:
        who = (f'<div class="panel" style="margin-top:16px"><h3>{L("s2.intent_h")}</h3>'
               + bars([(f"{x.upper()} {ITN[x]}", it.get(x, 0)) for x in 'tcin'], unit='%', mx=100)
               + f'<p class="small mute">{L("demo.none", market=L.country)}</p>' + CL('c4', L('calc.c4_intent')) + '</div>')
    H.append(f'''<section id="s2" class="band"><div class="wrap"><div class="num">02</div><h2>{st('s2', L('h2.s2'))}</h2>
<div class="grid2"><div class="panel"><h3>{L('s2.years_h', a=M[0][5:], b=M[11][5:])}</h3>{bars(list(zip(yl, A['years'])), hi=yl[-1])}{CL('c1', L('calc.c1'))}{nvm_note}</div>
<div class="panel"><h3>{L('s2.monthly_h')}</h3>{line_svg([A['monthly']], M)}</div></div>
<div class="grid2" style="margin-top:16px">{comp_html}
<div class="panel"><h3>{L('s2.season_h', m=pk[0])}</h3>{season_svg(A['season_idx'], avg=A['season'])}<p class="small mute">{L('s2.season_lo', m=lo[0], v=lo[1])}</p>{CL('c3', L('calc.c3'))}</div></div>
{who}
{RD(rd('s2'))}</div></section>''')
    # 03
    H.append(f'''<section id="s3" class="band"><div class="wrap"><div class="num">03</div><h2>{st('s3', L('h2.s3'))}</h2>
<div class="scroll"><table class="stack"><thead><tr>{share_head}</tr></thead><tbody>{share_rows}</tbody></table></div>{nvm_note}
{CL('c5', L('calc.c5', t=f(T), own=OWN, v=f(o['v12']), s=o['share']) + (' ' + L('calc.c5_routes') if cat_routes else '') + (' ' + L('calc.c5_aio') if aio else ''))}
<div class="panel" style="margin-top:16px"><h3>{L('s3.lines_h', own=E(OWN))}</h3>{lines_svg}</div>{RD(rd('s3'))}</div></section>''')
    # 04
    cat_cmp = ''
    if A.get('cat_needs'):
        cat_cmp = (f'<div class="subsec" style="margin-top:28px;padding-top:20px;border-top:2px solid var(--line)"><h3 class="subh">{L("s4.catcmp_h", v=f(A["cat_total12"]))}</h3>'
                   + need_table(A['cat_needs'], aio.get('by_need'), branded_col=False) + RD(rd('s4', 'category_read')) + '</div>')
    aio_html = ''
    if aio:
        aio_html = f'''<h3 class="subh" style="margin-top:24px">{L('s4.aio_h', n=aio['n'], v=f(aio['v']))}</h3>
<div class="grid2"><div class="scroll"><table><thead><tr><th>{L('h.brand')}</th><th class="n">{L('h.aio_mention')}</th><th class="n">{L('h.search_share')}</th></tr></thead><tbody>{aio_rows}</tbody></table></div>
<div class="panel">{RD(rd('s4', 'aio_read'))}<p class="small">{L('s4.aio_cites')}: {dom_s}</p><p class="small mute">{L('s4.aio_dates', a=aio['dates'][0], b=aio['dates'][1])}</p></div></div>
{CL('c7', L('calc.c7'))}'''
    if aio_cep_tab:
        aio_html += f'<h3 class="subh" style="margin-top:24px">{L("s4.aio_cep_h")}</h3>{aio_cep_tab}' + CL('c11', L('calc.c11'))
    H.append(f'''<section id="s4" class="band"><div class="wrap"><div class="num">04</div><h2>{st('s4', L('h2.s4', nt=NT))}</h2>
<p style="max-width:90ch">{L('s4.intro', nt=NT)}{(' ' + L('s4.intro_cat')) if cat else ''}</p>
{need_table(A['needs'], aio.get('by_need'), branded_col=cat, aio_cols=cat or not A.get('cat_needs'))}
{CL('c6', L('calc.c6', nt=NT, own=OWN))}
{RD(rd('s4'))}{cat_cmp}
<div class="subsec" id="s4c" style="margin-top:28px;padding-top:20px;border-top:2px solid var(--line)"><h3 class="subh">{L('s4.cep_h')}</h3>
<div class="scroll"><table class="stack"><thead><tr><th>{L('h.cep')}</th><th class="n">{L('h.m12')}</th><th class="n">{L('h.yoy')}</th><th>{L('h.cep_brands')}</th><th>{L('h.top_kw')}</th></tr></thead><tbody>{cep_rows}</tbody></table></div>
{CL('c6', L('calc.c6_cep'))}
{RD(rd('s4', 'cep_read'))}{aio_html}</div></div></section>''')
    # 05
    if P:
        H.append(f'''<section id="s5" class="band"><div class="wrap"><div class="num">05</div><h2>{st('s5', L('h2.s5'))}</h2>
{f'<h3>{L("s5.own_h", own=E(OWN))}</h3>' + path_html if path_html else ''}{RD(rd('s5'))}
{f'<div class="subsec" id="sc" style="margin-top:28px;padding-top:20px;border-top:2px solid var(--line)"><h3 class="subh">{L("s5.cat_h")}</h3>{cat_html}{RD(rd("s5", "category_read"))}</div>' if cat_html else ''}
</div></section>''')
    # 06
    own_years = [sum(o['monthly'][a:a + 12]) for a in (0, 12, 24, 36)]
    def lab_line(n): return L('lines.none') if n == '(라인 언급 없음)' else n
    if has_demo:
        p3 = (f'<div class="panel"><h3>{L("s6.who_h")}</h3><div class="scroll"><table><thead><tr><th></th><th class="n">{L("demo.female")}</th><th class="n">{L("demo.20s")}</th><th class="n">{L("demo.40s")}</th><th class="n">{L("demo.50s")}</th></tr></thead><tbody>'
              f'<tr class="own"><td>{E(OWN)}</td><td class="n">{od.get("여성", 0)}%</td><td class="n">{round(od.get("20~24", 0) + od.get("25~29", 0), 1)}%</td><td class="n">{od.get("40대", 0)}%</td><td class="n">{od.get("50대+", 0)}%</td></tr>'
              f'<tr><td>{L("h3.market")}</td><td class="n">{md.get("여성", 0)}%</td><td class="n">{round(md.get("20~24", 0) + md.get("25~29", 0), 1)}%</td><td class="n">{md.get("40대", 0)}%</td><td class="n">{md.get("50대+", 0)}%</td></tr></tbody></table></div></div>')
    else:
        p3 = (f'<div class="panel"><h3>{L("s6.intent_h", own=E(OWN))}</h3><div class="scroll"><table><thead><tr><th></th>' + ''.join(f'<th class="n" title="{ITN[x]}">{x.upper()}</th>' for x in 'tcin') + '</tr></thead><tbody>'
              + f'<tr class="own"><td>{E(OWN)}</td>' + ''.join(f'<td class="n">{own_int.get(x, 0)}%</td>' for x in 'tcin') + '</tr>'
              + f'<tr><td>{L("h3.market")}</td>' + ''.join(f'<td class="n">{it.get(x, 0)}%</td>' for x in 'tcin') + '</tr></tbody></table></div>'
              + f'<p class="small mute">{" · ".join(f"{x.upper()} {ITN[x]}" for x in "tcin")}</p><p class="small mute">{L("demo.none", market=L.country)}</p></div>')
    H.append(f'''<section id="s6" class="band"><div class="wrap"><div class="num">06</div><h2>{st('s6', L('h2.s6', own=OWN))}</h2>
<div class="grid3"><div class="panel"><h3>{L('s6.years_h', own=E(OWN))}</h3>{bars(list(zip(yl, own_years)), hi=yl[-1])}<p class="small mute">{L('s6.yoy', v=pct(o['yoy']) if o['yoy'] is not None else '–', m=pct(A['yoy']))}</p></div>
<div class="panel"><h3>{L('s6.lines_h')}</h3>{bars([(lab_line(n), v) for n, v in A['own_lines']]) if A['own_lines'] else f'<p class="small mute">{L("s6.no_lines")}</p>'}</div>
{p3}</div>
<div class="subsec" id="sj" style="margin-top:28px;padding-top:20px;border-top:2px solid var(--line)"><h3 class="subh">{L('s6.judge_h')}</h3>
<p style="max-width:86ch">{L('s6.judge_rule', own=E(OWN), up=f'<span class="tag j-up">{L.verdict("우위")}</span>', mid=f'<span class="tag j-mid">{L.verdict("경합")}</span>', dn=f'<span class="tag j-dn">{L.verdict("열위")}</span>')}</p>
<div class="scroll"><table class="stack"><thead><tr><th>{L('h.seat')}</th><th>{E(OWN)}</th><th>{L('h.first')}</th><th>{L('h.verdict')}</th><th>{L('h.note')}</th><th>{L('h.plan')}</th></tr></thead><tbody>
{''.join(f"<tr><td><b>{E(a)}</b></td><td>{E(b)}</td><td>{E(c_)}</td><td><span class='tag {JC[d]}'>{L.verdict(d)}</span></td><td>{E(e)}</td><td>{E(g)}</td></tr>" for a, b, c_, d, e, g in jrows)}
</tbody></table></div>
{CL('c9', L('calc.c9', own=OWN))}
<p class="read">{L('s6.count', a=cnt['우위'], b=cnt['경합'], c=cnt['열위'])} {rd('s6') or ''}</p></div></div></section>''')
    # 07
    def plan_li(p):
        kc = L.kind_code(p['kind'])
        return (f'''<li><span class="tag {TAGC.get(kc, 't-lt')}">{E(L.kind(kc))}</span> <b>{p['title']}</b> {p.get('body', '')}<dl class="kv">'''
                + (f"<dt>{L('plan.basis')}</dt><dd>{p['basis']}</dd>" if p.get('basis') else '') + (f"<dt>KPI</dt><dd>{p['kpi']}</dd>" if p.get('kpi') else '') + '</dl></li>')
    plan = ''.join(plan_li(p) for p in S.get('plan', []))
    road = ''.join(f'<div class="panel"><h4>{E(r["when"])}</h4><p>{r["text"]}</p></div>' for r in S.get('roadmap', []))
    kpit = ''.join(f"<tr><td>{E(k['metric'])}</td><td class='n'>{E(str(k['now']))}</td><td class='n'>{E(str(k['target']))}</td><td>{E(k.get('how', ''))}</td></tr>" for k in S.get('kpi_table', []))
    H.append(f'''<section id="s7" class="band"><div class="wrap"><div class="num">07</div><h2>{st('s7', L('h2.s7'))}</h2>
<ol class="tasks">{plan}</ol>
{f'<div class="subsec" id="s8" style="margin-top:28px;padding-top:20px;border-top:2px solid var(--line)"><h3 class="subh">{L("s7.ads_h")}</h3><div class="scroll"><table class="stack"><thead><tr><th>{L("h.kind")}</th><th>{L("h.group")}</th><th class="n">{L("h.v12")}</th><th class="n">CPC(USD)</th><th>{L("h.comp")}</th></tr></thead><tbody>{g_rows}</tbody></table></div>' + CL('c10', L('calc.c10')) + '</div>' if g_rows else ''}
{f'<h3 style="margin-top:24px">{L("s7.road_h")}</h3><div class="road">{road}</div>' if road else ''}
{f'<h3 style="margin-top:24px">{L("s7.kpi_h")}</h3><div class="scroll"><table class="stack"><thead><tr><th>{L("h.metric")}</th><th class="n">{L("h.now")}</th><th class="n">{L("h.target")}</th><th>{L("h.how")}</th></tr></thead><tbody>{kpit}</tbody></table></div><p class="small mute">{L("s7.kpi_note")}</p>' if kpit else ''}
</div></section>''')
    # 키워드 상세
    n_m = sum(1 for r in KW if r['market'])
    intro = (f'<p class="small mute" style="max-width:90ch">' + L('kw.intro_n', n=f'{len(KW):,}') + (L('kw.intro_split', m=f'{n_m:,}', c=f'{len(KW) - n_m:,}') if len(KW) > n_m else '')
             + L('kw.intro', top=len(TOP), nt=NT, period=period, own=E(OWN)) + (' ' + L('kw.intro_variants') if vs and vs.get('removed') else '') + '</p>')
    # 필터 목록도 검색량이 큰 순서
    need_ord = sorted([g[0] for g in X.needs], key=lambda g: -A['needs'].get(g, {}).get('v12', 0))
    cep_ord = sorted([g[0] for g in X.cep], key=lambda g: -A['cep'].get(g, {}).get('v12', 0))
    H.append(build_kw_section(KW, M[36:], TOP, need_ord, cep_ord, OWN, L, need_title=NT, intro=intro, tr=TR))
    # 부록
    data_li = [L('data.intent', n=f"{A['n']:,}") + (L('data.intent_cat', n=f"{A['n_cat']:,}") if A.get('n_cat') else ''),
               L('data.ki_demo' if has_demo else 'data.ki', src=L.source)]
    if vs and vs.get('removed'): data_li.append(L('data.variants', g=f"{vs['groups']:,}", n=f"{vs['removed']:,}", v=f(vs['v12_removed'])))
    if P: data_li.append(L('data.paths') + ': ' + ', '.join([x['file'] for x in own_p] + [x['file'] for x in (P.get('competitors') or {}).values()]) + (L('data.paths_cat', n=f"{catp['n']:,}") if catp else ''))
    if aio: data_li.append(L('data.aio', n=aio['n_all'], a=aio['dates'][0], b=aio['dates'][1]))
    data_li.append(L('data.period', m0=M[0], m1=M[-1], period=period))
    limits = S.get('limits') or []
    limits = limits + L('limits.common') + (L('limits.kr') if X.gl == 'kr' else L('limits.google'))
    if not has_demo: limits.append(L('limits.no_demo', market=L.country))
    GL = [('c1', L('gl.c1'), L('gl.c1d'), f(T)), ('c2', L('gl.c2'), L('gl.c2d'), f"{L('kind.니즈')} {comp['니즈']['share']}%" if comp and '니즈' in comp else '–'),
          ('c3', L('gl.c3'), L('gl.c3d'), L('gl.c3e', a=pk[0], b=pk[1], c=lo[0], d=lo[1])),
          ('c4', L('gl.c4_demo' if has_demo else 'gl.c4_intent'), L('gl.c4d'), L('gl.c4e_demo', v=md.get('여성', 0)) if has_demo else f"T {it.get('t', 0)}%"),
          ('c5', L('gl.c5'), L('gl.c5d'), f"{OWN} {o['share']}%"), ('c6', L('gl.c6', nt=NT), L('gl.c6d'), '–'),
          ('c7', L('gl.c7'), L('gl.c7d'), f"{OWN} {aio_p.get(OWN, 0)}%" if aio else '–'),
          ('c8', L('gl.c8'), L('gl.c8d'), '–'),
          ('c9', L('gl.c9'), L('gl.c9d', own=OWN), '–'), ('c10', L('gl.c10'), L('gl.c10d'), '–'),
          ('c11', L('gl.c11'), L('gl.c11d'), '–'),
          ('c13', L('gl.c13'), L('gl.c13d'), L('gl.c13e', n=f'{len(KW):,}'))]
    H.append(f'''<section id="sa" class="band"><div class="wrap"><div class="num">{L('num.app')}</div><h2>{L('h2.sa')}</h2>
<div class="grid2"><div><h3>{L('sa.data_h')}</h3><ul>{''.join(f'<li>{E(x)}</li>' for x in data_li)}</ul></div><div><h3>{L('sa.limits_h')}</h3><ul>{''.join(f'<li>{x}</li>' for x in limits)}</ul></div></div>
<div class="subsec" id="calc" style="margin-top:28px;padding-top:20px;border-top:2px solid var(--line)"><h3 class="subh">{L('sa.calc_h')}</h3>
<div class="scroll"><table class="stack"><thead><tr><th>{L('h.no')}</th><th>{L('h.metric')}</th><th>{L('h.formula')}</th><th>{L('h.example')}</th></tr></thead><tbody>{''.join(f"<tr id='{a}'><td><b>{a.upper()}</b></td><td>{E(b)}</td><td>{E(c_)}</td><td class='small'>{E(d)}</td></tr>" for a, b, c_, d in GL)}</tbody></table></div></div>
</div></section>
<footer><div class="wrap">{L('footer', mode=mode_w, seed=E(seed), own=E(OWN), market=L.country, m0=M[0], m1=M[-1])} · {SKILL_NAME} v{SKILL_VERSION}</div></footer></body></html>''')
    doc = '\n'.join(H)
    doc_ctx = re.sub(r'<span class="kw-t">.*?</span>', '', doc)
    ctx = report_text(doc_ctx) + f'\n\n[{L("nav.app")}]\n' + report_text(doc_ctx[doc_ctx.index('id="sa"'):] + 'id="END"', 'sa', 'END')
    qs = S.get('qa_suggestions') or L('qa.suggest', own=OWN)
    doc = doc.replace('<section id="sa" class="band">', build_qa_section(ctx, title, qs, L) + '\n<section id="sa" class="band">', 1)
    trjs = ('<script>(function(){var b=document.querySelector(".trb");if(b)b.addEventListener("click",function(){var on=document.body.classList.toggle("kw-translated");b.setAttribute("aria-pressed",on?"true":"false");if(window.kwRedraw)window.kwRedraw()})})();</script>' if TR else '')
    doc = doc.replace('<footer><div class="wrap">', K.tipjs() + trjs + '<footer><div class="wrap">', 1)
    doc = K._collapsible(doc)
    os.makedirs(os.path.join(run, 'report'), exist_ok=True)
    out = os.path.join(run, 'report', 'index.html')
    open(out, 'w', encoding='utf-8').write(doc)
    print('ok', out, f'{len(doc):,} bytes · lang {L.lang} · gl {L.gl} · demo {"on" if has_demo else "off"} · 판정', dict(cnt))


if __name__ == '__main__':
    if len(sys.argv) < 2: sys.exit(__doc__)
    main(sys.argv[1])
