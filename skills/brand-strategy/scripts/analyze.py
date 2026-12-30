#!/usr/bin/env python3
"""analyze.py <회차> · 받은 데이터 → work/analysis.json · work/keywords.json · 화면 요약(digest)

시장 정의
  brand    : 확정한 브랜드 이름(별칭 포함)이 든 검색어 전부. 두 브랜드가 든 검색어는 시장에서 한 번, 각 브랜드 몫에는 둘 다 센다.
  category : 카테고리 말(category_regex)이 든 검색어 전부(브랜드가 있든 없든). 브랜드 몫 = 브랜드+카테고리 검색 ÷ 시장.
판정
  주체가 1위면 우위(2위와 비교), 1위의 70% 이상이면 경합, 그 아래면 열위. 둘 다 0이면 판정하지 않는다.
경로
  경로 파일은 시드에서 출발(맨 앞)하거나 시드로 도착(맨 뒤)한다. 방향은 출발 경로끼리 비교한다.
  「길」 = 다른 브랜드에 처음 닿기까지 앞부분이 서로 다른 경로 수. 「넘어가는 지점」 = 직전 검색어 → 그 브랜드 검색어.
"""
import collections, json, os, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lmkit import Run, months_of, load_rows, aio_items, demo, intent, yoy, jload

JUDGE_RATIO = 0.7


def dedupe_variants(raw, catraw, X):
    """같은 48개월 검색량을 가진 검색어 묶음에서 하나(대표)만 남긴다.
    대표 = 브랜드가 든 것 > 시장 파일(keyword_info)에 있는 것 > 한 글자 토막이 적은 것(「す ぴー どきゃ っ と」 같은 오타 띄어쓰기) > 짧은 것 > 먼저 받은 것. 나머지는 대표의 alt 로 남긴다.
    낮은 검색량에서 우연히 같은 값이 나오는 것을 피하려고 12개월 1,200 이상이거나 값이 3가지 이상인 것만 묶는다."""
    pool = [(k, r, 0, i) for i, (k, r) in enumerate(raw.items())] + [(k, r, 1, i) for i, (k, r) in enumerate(catraw.items())]
    G = collections.defaultdict(list)
    for x in pool:
        s = x[1]['s']
        if sum(s) and (x[1]['v12'] >= 1200 or len(set(s)) >= 3): G[tuple(s)].append(x)
    n_g = n_rm = v_rm = 0
    for xs in G.values():
        if len(xs) < 2: continue
        xs.sort(key=lambda x: (not X.brand_of(x[0]), x[2], sum(len(t) == 1 for t in x[0].split()), len(x[0].replace(' ', '')), x[3]))
        rep = xs[0]; rep[1]['alt'] = [x[0] for x in xs[1:]]; n_g += 1
        for k, r, src, _ in xs[1:]:
            (raw if src == 0 else catraw).pop(k, None); n_rm += 1; v_rm += r['v12']
    return dict(groups=n_g, removed=n_rm, v12_removed=v_rm)


def main(run):
    X = Run(run); c = X.cfg; F = c['files']; OWN = X.subject
    kif = [X.path(p) for p in F['keyword_info']]
    M = months_of(kif, c.get('end_month'))
    seen = set()
    raw = load_rows(kif, M, seen)
    catraw = load_rows([X.path(p) for p in F['category_keyword_info']], M, seen) if F.get('category_keyword_info') else {}
    # Google 단독 검색량(jp·us)은 표기 변형(어순·조사·오타)이 한 검색량을 함께 받는다 → 같은 48개월 값의 검색어는 하나만 센다
    vstat = dedupe_variants(raw, catraw, X) if c.get('dedupe_variants', X.gl in ('jp', 'us')) else None
    # ---------- 시장 행 ----------
    R = {}
    for k, r in raw.items():
        if X.is_noise(k): continue
        r['b'] = X.brand_of(k); r['c'] = X.channel_of(k)
        inm = bool(r['b']) if X.mode == 'brand' else X.in_category(k)
        if not inm: continue
        r['kind'] = '브랜드' if r['b'] else ('판매처' if r['c'] else '니즈')
        r['need'] = X.tags(k, X.needs); r['cep'] = X.tags(k, X.cep)
        R[k] = r
    # 브랜드 입력: 카테고리 비교용 검색어(브랜드 없는 것만)
    C = {}
    if X.mode == 'brand':  # keyword_info 에 함께 받은 브랜드 없는 카테고리 검색어도 비교용으로 쓴다
        for k, r in raw.items():
            if k in R or X.brand_of(k) or X.is_noise(k) or (X.cat_re and not X.in_category(k)): continue
            r['b'] = []; r['c'] = X.channel_of(k); r['kind'] = '카테고리'
            r['need'] = X.tags(k, X.needs); r['cep'] = X.tags(k, X.cep); C[k] = r
    if catraw:
        for k, r in catraw.items():
            if X.brand_of(k) or X.is_noise(k): continue
            r['b'] = []; r['c'] = X.channel_of(k); r['kind'] = '카테고리'
            r['need'] = X.tags(k, X.needs); r['cep'] = X.tags(k, X.cep); C[k] = r
    if not R: sys.exit('시장 검색어가 없습니다 · config 의 brands / category_regex 와 keyword_info 파일을 확인하세요')
    T = sum(r['v12'] for r in R.values()); Tp = sum(r['v_prev'] for r in R.values()); T3 = sum(r['v3y'] for r in R.values())
    # 전년 대비 · 3년 전 대비 · 3년 전 몫은 네이버 미수집 달을 두 창에서 같은 달끼리 뺀 합으로 낸다 (*_c · lmkit.load_rows)
    #   total_3y · years(연도 막대)는 채운 값(gg+nv) 그대로 · 미수집이 있으면 nvmiss 로 알리고 화면에 적는다
    def cs(rs, k): return sum(r[k] for r in rs)
    T3c = cs(R.values(), 'v3y_c')
    mk = [r for r in R.values() if r['miss3y']]
    out = dict(mode=X.mode, seed=c.get('seed'), subject=OWN, months=M, n=len(R), n_cat=len(C), total12=T, total_prev=Tp, total_3y=T3,
               yoy=yoy(cs(R.values(), 'v12_cp'), cs(R.values(), 'v_prev_c')), vs3y=yoy(cs(R.values(), 'v12_c3'), T3c), gl=X.gl, variants=vstat,
               nvmiss=dict(kw=len(mk), months=sum(r['miss3y'] for r in mk), v12_share=round(cs(mk, 'v12') / T * 100, 1) if T else 0))
    tot = [sum(r['s'][i] for r in R.values()) for i in range(48)]
    out['monthly'] = tot; out['years'] = [sum(tot[a:a + 12]) for a in (0, 12, 24, 36)]
    out['year_labels'] = [f"{M[a][2:4]}.{M[a][5:]}~{M[a+11][2:4]}.{M[a+11][5:]}" for a in (0, 12, 24, 36)]
    cal = collections.defaultdict(list)
    for i, m in enumerate(M): cal[int(m[5:])].append(tot[i])
    mm = {k: statistics.mean(v) for k, v in cal.items()}; a = statistics.mean(mm.values())
    out['season'] = {k: round(v) for k, v in sorted(mm.items())}; out['season_idx'] = {k: round(v / a * 100) for k, v in sorted(mm.items())}
    if X.mode == 'category':
        comp = collections.defaultdict(lambda: [0, 0, 0, 0])
        for r in R.values():
            q = comp[r['kind']]; q[0] += r['v12']; q[1] += r['v_prev']; q[2] += r['v3y_c']; q[3] += 1
        out['composition'] = {k: dict(v12=v[0], n=v[3], share=round(v[0] / T * 100, 1), share_prev=round(v[1] / Tp * 100, 1) if Tp else None,
                                      share_3y=round(v[2] / T3c * 100, 1) if T3c else None) for k, v in comp.items()}
    # ---------- 브랜드 ----------
    bm = {}
    for b in X.brands:
        rs = [r for r in R.values() if b in r['b']]
        if not rs: continue
        v = sum(r['v12'] for r in rs); p = sum(r['v_prev'] for r in rs); v3 = sum(r['v3y'] for r in rs)
        bm[b] = dict(v12=v, prev=p, v3y=v3, share=round(v / T * 100, 2), share_prev=round(p / Tp * 100, 2) if Tp else None,
                     share_3y=round(cs(rs, 'v3y_c') / T3c * 100, 2) if T3c else None, yoy=yoy(cs(rs, 'v12_cp'), cs(rs, 'v_prev_c')), n=len(rs),
                     monthly=[sum(r['s'][i] for r in rs) for i in range(48)],
                     top=sorted(((r['v12'], r['k']) for r in rs), reverse=True)[:5])
    order = sorted(bm, key=lambda b: -bm[b]['v12'])
    top_n = c.get('top_n') or len(order)
    TOP = order[:top_n]
    if OWN not in bm: sys.exit(f'주체 「{OWN}」 검색어가 시장에 없습니다 · brands 별칭을 확인하세요')
    if OWN not in TOP: TOP.append(OWN)
    lead = c.get('lead') or next(b for b in order if b != OWN)
    out.update(brands=bm, order=order, top=TOP, lead=lead, rank=order.index(OWN) + 1,
               others=sum(bm[b]['v12'] for b in bm if b not in TOP), n_brands=len(bm))
    # ---------- 니즈·상황 ----------
    def group(rows, key, names):
        res = {}
        for g in names:
            rs = [r for r in rows if g in r[key]]
            v = sum(r['v12'] for r in rs)
            if not v: continue
            br = collections.Counter()
            for r in rs:
                for b in r['b']: br[b] += r['v12']
            bsum = sum(br.values())
            res[g] = dict(v12=v, yoy=yoy(cs(rs, 'v12_cp'), cs(rs, 'v_prev_c')), n=len(rs), branded=round(sum(r['v12'] for r in rs if r['b']) / v * 100, 1),
                          brands=br.most_common(), lead=[br.most_common(1)[0][0], round(br.most_common(1)[0][1] / bsum * 100, 1)] if bsum else None,
                          top=sorted(((r['v12'], r['k']) for r in rs), reverse=True)[:6])
        return res
    allrows = list(R.values()) + list(C.values())
    out['needs'] = group(list(R.values()), 'need', [g[0] for g in X.needs])
    out['cep'] = group(allrows, 'cep', [g[0] for g in X.cep])
    if C: out['cat_needs'] = group(list(C.values()), 'need', [g[0] for g in X.needs]); out['cat_total12'] = sum(r['v12'] for r in C.values())
    # ---------- 검색자·의도 ----------
    dm, w = demo(R.values()); out['demo'] = dm; out['demo_cover'] = round(w / T * 100) if T else 0; out['intent'] = intent(R.values())
    out['demo_brand'] = {b: demo([r for r in R.values() if b in r['b']])[0] for b in TOP}
    # ---------- 주체 라인 ----------
    lines = collections.Counter()
    for r in R.values():
        if OWN not in r['b']: continue
        t = r['k'].lower(); lab = next((n for n, cues in c.get('own_lines', []) if any(x in t for x in cues)), '(라인 언급 없음)')
        lines[lab] += r['v12']
    out['own_lines'] = lines.most_common()
    # ---------- AI 개요 ----------
    A = aio_items([X.path(p) for p in F.get('aio', [])])
    if A:
        unb = [(k, v, s, d, dm_) for k, v, s, d, dm_ in A if not X.brand_of(k)]
        vt = sum(v for _, v, *_ in unb) or 1
        ab = collections.Counter(); byneed = collections.defaultdict(collections.Counter); needtot = collections.Counter(); dom = collections.Counter()
        for k, v, s, d, doms in unb:
            bs = set(X.brand_of(' '.join(s)))
            for b in bs: ab[b] += v
            for g in X.tags(k, X.needs):
                needtot[g] += v
                for b in bs: byneed[g][b] += v
            for h in doms: dom[h] += 1
        out['aio'] = dict(n=len(unb), v=vt, n_all=len(A), dates=[min(x[3] for x in A), max(x[3] for x in A)],
                          brands=[[b, v, round(v / vt * 100, 1)] for b, v in ab.most_common()],
                          by_need={g: dict(total=needtot[g], brands=[[b, v, round(v / needtot[g] * 100)] for b, v in byneed[g].most_common()]) for g in needtot},
                          domains=dom.most_common(15))
        # 브랜드 검색어 AI 개요가 연결한 상황 (검색량 가중, 주의·부작용 문장 제외)
        caution = c.get('aio_caution', [])
        bt = collections.Counter(); bc = collections.defaultdict(collections.Counter)
        for k, v, s, d, _ in A:
            bs = X.brand_of(k)
            if len(bs) != 1: continue
            b = bs[0]; bt[b] += v; ok = [x for x in s if not any(z in x for z in caution)]
            for g in X.cep:
                cues = g[2] if len(g) > 2 and g[2] else g[1]
                if any(any(cu in x for cu in cues) for x in ok): bc[b][g[0]] += v
        if bt: out['aio_cep'] = {b: dict(total=bt[b], cep={g: round(x / bt[b] * 100) for g, x in bc[b].most_common()}) for b in bt}
    # ---------- 경로 ----------
    P = F.get('paths') or {}
    def nb(k):
        b = X.brand_of(k); return b[0] if len(b) == 1 else None
    def outs(fn, own):
        Pp = jload(X.path(fn)); fwd = [p for p in Pp if nb(p[0]) == own]
        rt = collections.defaultdict(set); hop = collections.defaultdict(collections.Counter)
        for p in fwd:
            for j in range(1, len(p)):
                b = nb(p[j])
                if b and b != own: rt[b].add(tuple(p[:j + 1])); hop[b][(p[j - 1], p[j])] += 1; break
        nxt = collections.Counter(p[1] for p in fwd if len(p) > 1)
        return dict(file=os.path.basename(fn), n=len(Pp), fwd=len(fwd), routes={b: len(s) for b, s in sorted(rt.items(), key=lambda x: -len(x[1]))},
                    hops={b: [[a, z, n] for (a, z), n in hop[b].most_common(3)] for b in rt}, next=nxt.most_common(8))
    pth = {}
    if P.get('own'): pth['own'] = [outs(f, OWN) for f in P['own']]
    if P.get('competitors'): pth['competitors'] = {b: outs(f, b) for b, f in P['competitors'].items()}
    if P.get('category'):
        Pc = [p for f in P['category'] for p in jload(X.path(f))]
        rt = collections.defaultdict(set); hit = 0; nxt = collections.defaultdict(set)
        for p in Pc:
            hb = False
            st = next((i for i, k in enumerate(p) if X.in_category(k) and not X.brand_of(k)), 0) if X.cat_re else 0
            for j in range(st + 1, len(p)):
                b = nb(p[j]) or (X.brand_of(p[j]) or [None])[0]
                if b: rt[b].add(tuple(p[:j + 1])); hb = True; break
            hit += hb
            if len(p) > st + 1:
                k2 = p[st + 1]; g = ('브랜드' if X.brand_of(k2) else (X.tags(k2, X.needs) or ['기타'])[0]); nxt[g].add(tuple(p[:st + 2]))
        pth['category'] = dict(n=len(Pc), with_brand=hit, routes={b: len(s) for b, s in sorted(rt.items(), key=lambda x: -len(x[1]))},
                               next=sorted(((g, len(s)) for g, s in nxt.items()), key=lambda x: -x[1]))
    out['paths'] = pth
    # ---------- 위치 판정 ----------
    J = []
    NT = c.get('need_title') or ('니즈' if X.mode == 'category' else '검색 목적')
    def judge(id_, group_, seat, counter, unit='', note=''):
        ov = counter.get(OWN, 0); oth = [(b, v) for b, v in sorted(counter.items(), key=lambda x: -x[1]) if b != OWN]
        if not oth and not ov: return
        lb, lv = oth[0] if oth else ('-', 0)
        if not ov and not lv: return
        rk = 1 + sum(1 for _, v in oth if v > ov)
        if ov >= lv: vd = '우위'
        elif ov >= JUDGE_RATIO * lv: vd = '경합'
        else: vd = '열위'
        J.append(dict(id=id_, group=group_, seat=seat, own=ov, other=lb, other_v=lv, rank=rk, verdict=vd, unit=unit, note=note,
                      ratio=round(ov / lv * 100) if lv else None))
    J_share = {b: bm[b]['share'] for b in bm}
    judge('share', '시장', '시장 몫', J_share, '%')
    for g, v in out['needs'].items():
        if v['brands']: judge(f'need:{g}', NT, f'{g} ({NT}+브랜드 검색)', dict(v['brands']), '', f"{NT} 검색 {v['v12']:,} · 전년 대비 {v['yoy']}%")
    for g, v in out['cep'].items():
        if v['brands']: judge(f'cep:{g}', '상황', f'상황: {g}', dict(v['brands']), '', f"상황 검색 {v['v12']:,} · 전년 대비 {v['yoy']}%")
    if 'aio' in out:
        judge('aio:all', 'AI 개요', 'AI 개요 언급 (브랜드 없는 검색어 전체)', {b: p for b, _, p in out['aio']['brands']}, '%')
        for g, v in out['aio']['by_need'].items():
            judge(f'aio:{g}', 'AI 개요', f'AI 개요: {g}', {b: p for b, _, p in v['brands']}, '%', f"AI 개요 검색어 월 {v['total']:,}")
    if pth.get('own') and pth.get('competitors'):
        for b, cp in pth['competitors'].items():
            o2b = max(o['routes'].get(b, 0) for o in pth['own']); b2o = cp['routes'].get(OWN, 0)
            if o2b or b2o:
                vd = '우위' if b2o > o2b else ('경합' if b2o >= JUDGE_RATIO * o2b else '열위')
                J.append(dict(id=f'path:{b}', group='경로', seat=f'{b} ↔ {OWN} 경로', own=b2o, other=b, other_v=o2b, rank=None, verdict=vd, unit='길',
                              note=f'{b} → {OWN} 길 {b2o} · {OWN} → {b} 길 {o2b}', ratio=None))
    if pth.get('category'):
        judge('path:category', '경로', '카테고리 경로에서 닿는 길', pth['category']['routes'], '길')
    out['judge'] = J
    # ---------- 빈자리: 브랜드 결합이 거의 없는 큰 니즈·상황 ----------
    out['gaps'] = [dict(kind='니즈', name=g, v12=v['v12'], branded=v['branded']) for g, v in out['needs'].items() if v['branded'] < 5 and v['v12'] >= T * 0.01] + \
                  [dict(kind='상황', name=g, v12=v['v12'], branded=v['branded']) for g, v in out['cep'].items() if v['branded'] < 5 and v['v12'] >= T * 0.003]
    W = os.path.join(run, 'work'); os.makedirs(W, exist_ok=True)
    json.dump(out, open(os.path.join(W, 'analysis.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=list)
    K = [dict(k=r['k'], b=r['b'], c=r['c'], kind=r['kind'], need=r['need'], cep=r['cep'], s=r['s'], v12=r['v12'], v_prev=r['v_prev'],
              ad=r['ad'], it=r['it'], market=k in R, alt=r.get('alt', [])) for k, r in list(R.items()) + list(C.items())]
    json.dump(K, open(os.path.join(W, 'keywords.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    digest(out)


def digest(o):
    """전략(strategy.json)을 쓸 때 보는 요약"""
    P = lambda *a: print(*a)
    if o.get('variants'): P(f"■ 표기 변형 묶음 {o['variants']['groups']:,}개 · 뺀 검색어 {o['variants']['removed']:,}개 · 뺀 12개월 검색량 {o['variants']['v12_removed']:,}")
    P(f"■ 시장 {o['total12']:,} (검색어 {o['n']:,}) · 전년 대비 {o['yoy']}% · 3년 전 대비 {o['vs3y']}% · 연도 {o['years']}")
    nm = o.get('nvmiss') or {}
    if nm.get('kw'): P(f"  ※ 네이버 미수집 달 · 검색어 {nm['kw']:,}개 · 첫 12개월에 {nm['months']:,}개월 (최근 12개월 검색량의 {nm['v12_share']}%) — 3년 전 대비 · 3년 전 몫은 그 달을 같은 달끼리 빼고 냈다. 연도 막대 첫해는 구글 값만 든 달이 섞여 작다")
    P('  시즌 지수', o['season_idx'])
    if o.get('composition'): P('  구성', {k: (v['share_3y'], v['share_prev'], v['share']) for k, v in o['composition'].items()})
    P('  검색자', o['demo'], f"(정보 있는 검색량 {o['demo_cover']}%)", '의도', o['intent'])
    P(f"■ 브랜드 {o['n_brands']}개 · 주체 {o['subject']} {o['rank']}위 · 비교 상대(lead) {o['lead']}")
    for b in o['top']:
        x = o['brands'][b]; P(f"  {b}: {x['v12']:,} 몫 {x['share']}% (전년 {x['share_prev']} · 3년 전 {x['share_3y']}) 전년 대비 {x['yoy']}% · {[k for _, k in x['top'][:2]]}")
    P('■ 니즈'); [P(f"  {g}: {v['v12']:,} {v['yoy']}% 브랜드 {v['branded']}% 1위 {v['lead']} · {v['brands'][:3]} · {[k for _, k in v['top'][:3]]}") for g, v in sorted(o['needs'].items(), key=lambda x: -x[1]['v12'])]
    P('■ 상황'); [P(f"  {g}: {v['v12']:,} {v['yoy']}% · {v['brands'][:3]} · {[k for _, k in v['top'][:3]]}") for g, v in sorted(o['cep'].items(), key=lambda x: -x[1]['v12'])]
    if o.get('aio'):
        a = o['aio']; P(f"■ AI 개요 (브랜드 없는 검색어 {a['n']}개, 월 {a['v']:,}) {a['dates']}"); P('  ', a['brands'][:10])
        for g, v in a['by_need'].items(): P(f"  {g} (월 {v['total']:,}): {v['brands'][:3]}")
        P('  인용', a['domains'][:8])
    if o.get('aio_cep'): P('■ 브랜드 AI 개요의 상황', {b: list(v['cep'].items())[:3] for b, v in o['aio_cep'].items()})
    pt = o['paths']
    for x in pt.get('own', []): P(f"■ 경로 {x['file']} 출발 {x['fwd']} · 나가는 길 {list(x['routes'].items())[:6]}"); [P('   ', b, h) for b, h in list(x['hops'].items())[:4]]; P('   다음 검색', x['next'][:6])
    for b, x in (pt.get('competitors') or {}).items(): P(f"■ 경로 {b} 출발 {x['fwd']} · 나가는 길 {list(x['routes'].items())[:6]}")
    if pt.get('category'): x = pt['category']; P(f"■ 카테고리 경로 {x['n']} · 브랜드에 닿음 {x['with_brand']} · 길 {list(x['routes'].items())[:8]} · 다음 {x['next'][:6]}")
    P('■ 판정'); [P(f"  [{j['id']}] {j['seat']}: {j['own']} vs {j['other']} {j['other_v']} → {j['verdict']}") for j in o['judge']]
    P('■ 빈자리', o['gaps'])
    P('■ 주체 라인', o['own_lines'])


if __name__ == '__main__':
    if len(sys.argv) < 2: sys.exit(__doc__)
    main(sys.argv[1])
