"""공통: 회차 설정 읽기, keyword_info 행 읽기, 브랜드·판매처·니즈·상황 매칭, AI 개요 문장 뽑기."""
import ast, collections, json, os, re

AGE = [('a13', '10대'), ('a20', '20~24'), ('a25', '25~29'), ('a30', '30대'), ('a40', '40대'), ('a50', '50대+')]


def jload(p):
    d = json.load(open(p, encoding='utf-8'))
    return d.get('data', d) if isinstance(d, dict) else d


def lit(v):
    if isinstance(v, str):
        try: return ast.literal_eval(v)
        except Exception: return {}
    return v or {}


class Run:
    """run/config.json 을 읽어 매칭 함수를 만든다. 경로는 회차 폴더 기준."""
    def __init__(self, run):
        self.run = run
        self.cfg = c = json.load(open(os.path.join(run, 'config.json'), encoding='utf-8'))
        self.mode = c.get('mode', 'brand')
        self.gl = (c.get('gl') or 'kr').lower()                 # 분석 시장 kr · jp · us
        self.lang = (c.get('lang') or self.gl).lower()           # 리포트 언어 kr · jp · us (시장과 따로 정한다)
        self.subject = c['subject']
        self.cat_re = re.compile(c['category_regex'], re.I) if c.get('category_regex') else None
        self.brands = {}
        for b, v in c['brands'].items():
            v = {'aliases': v} if isinstance(v, list) else dict(v)
            v['aliases'] = [a.lower() for a in v['aliases']]
            v.setdefault('exclude', c.get('brand_exclude', {}).get(b, []))
            self.brands[b] = v
        self.channels = c.get('channels', {})
        self.needs = c.get('needs', [])
        self.cep = c.get('cep', [])
        self.strip_tags = c.get('strip_brands_for_tags', self.mode == 'brand')
        self.noise = c.get('noise', [])

    def path(self, p): return p if os.path.isabs(p) else os.path.join(self.run, p)

    def brand_of(self, k):
        t = ' ' + k.lower() + ' '
        out = []
        for b, v in self.brands.items():
            if v.get('word_start'):
                ok = any(re.search(r'(^|\s)' + re.escape(a.strip()), t) for a in v['aliases'])
            else:
                ok = any(a in t for a in v['aliases'])
            if not ok or any(x in t for x in v['exclude']): continue
            if v.get('require') and not any(x in t for x in v['require']): continue
            out.append(b)
        return out

    def channel_of(self, k):
        t = ' ' + k.lower() + ' '
        return [ch for ch, al in self.channels.items() if any(a in t for a in al)]

    def tag_text(self, k):
        t = ' ' + k.lower() + ' '
        if self.strip_tags:
            for a in sorted({a for v in self.brands.values() for a in v['aliases']}, key=len, reverse=True):
                t = t.replace(a, ' ')
        return re.sub(r'\s+', ' ', t)

    def tags(self, k, groups):
        t = self.tag_text(k)
        return [g[0] for g in groups if any(c in t for c in g[1]) and not any(x in t for x in (g[3] if len(g) > 3 else []))]

    def in_category(self, k): return bool(self.cat_re and self.cat_re.search(k))

    def is_noise(self, k): return any(n in k for n in self.noise)


def months_of(files, end=None, n=48):
    if not end:
        cnt = collections.Counter()
        for f in files:
            for r in jload(f)[:200]:
                mv = lit(r.get('monthly_volume'))
                ms = [x['month'] for x in mv if x.get('total')]
                if ms: cnt[max(ms)] += 1
        end = cnt.most_common(1)[0][0]
    y, m = map(int, end.split('-')); M = []
    for _ in range(n):
        M.append(f'{y:04d}-{m:02d}'); m -= 1
        if m == 0: y -= 1; m = 12
    return M[::-1]


def load_rows(files, months, seen=None):
    """keyword_info 결과 → {keyword: row}. 띄어쓰기만 다른 표기는 하나로 센다."""
    rows = {}; seen = set() if seen is None else seen
    for f in files:
        for r in jload(f):
            u = str(r.get('unique_keyword') or r['keyword']).replace(' ', '').lower()
            if u in seen: continue
            seen.add(u)
            mv = [x for x in lit(r.get('monthly_volume')) or [] if isinstance(x, dict) and x.get('month')]
            raw_m = {x['month']: x for x in mv}
            s = [month_value(raw_m[m]) or 0 if m in raw_m else 0 for m in months]
            # ms = 네이버 미수집 달(kr nv_code 1 · total 없음 · 구글 값만 있음). 3년 전 대비 · 전년 대비는 이 달을
            #   두 창에서 같은 달끼리 빼고 비교한다 (AGENTS.md 「월별 검색량 읽는 규칙」 5)
            ms = [m in raw_m and raw_m[m].get('total') is None for m in months]
            c3, c12 = same_months(s, ms, 0, 36)
            cp, cn = same_months(s, ms, 24, 36)
            rows[r['keyword']] = dict(k=r['keyword'], s=s, v12=sum(s[36:]), v_prev=sum(s[24:36]), v3y=sum(s[:12]),
                                      v3y_c=c3, v12_c3=c12, v_prev_c=cp, v12_cp=cn, miss3y=sum(ms[:12]),
                                      dem=lit(r.get('demography')), it=lit(r.get('intents')), ad=lit(r.get('ads_metrics')))
    return rows


def month_value(x):
    """월 한 칸의 검색량 · total → 없으면 gg + nv → 둘 다 없으면 None (AGENTS.md 「월별 검색량 읽는 규칙」).
    jp · us 는 total 만 오므로 total 을 먼저 본다."""
    if x.get('total') is not None:
        return x['total']
    if x.get('gg') is None and x.get('nv') is None:
        return None
    return (x.get('gg') or 0) + (x.get('nv') or 0)


def same_months(s, ms, a, b):
    """12개월 창 a · b (시작 위치) 를 같은 달끼리 더한다 · 어느 쪽이든 미수집인 달은 양쪽에서 뺀다 → (a 합, b 합)."""
    keep = [j for j in range(12) if not ms[a + j] and not ms[b + j]]
    return sum(s[a + j] for j in keep), sum(s[b + j] for j in keep)


def _texts(x, out):
    if isinstance(x, dict):
        for k, v in x.items():
            if k in ('snippet', 'title', 'text') and isinstance(v, str): out.append(v)
            elif k not in ('references', 'snippet_links', 'ved'): _texts(v, out)
    elif isinstance(x, list):
        for v in x: _texts(v, out)


def aio_items(files):
    """ai_overview 결과 → [(keyword, 월 검색량, [문장], 수집일, [인용 도메인])]"""
    out = []; seen = set()
    for f in files:
        for it in jload(f):
            k = it['keyword']
            if k in seen: continue
            seen.add(k)
            x = lit(it.get('data'))
            parts = []; _texts(x.get('text_blocks') or x, parts)
            sents = [s.strip() for p in parts for s in re.split(r'(?<=[.!?])\s+', p) if s.strip()]
            doms = []
            for r in x.get('references') or []:
                m = re.match(r'https?://([^/]+)', r.get('url') or '')
                h = re.sub(r'^(www\.|m\.)', '', m.group(1)) if m else (r.get('source') or '')
                if h and h not in doms: doms.append(h)
            out.append((k, int(float(it.get('volume') or 0)), sents, (it.get('collected_at') or '')[:10], doms))
    return out


def demo(rows):
    w = 0; acc = collections.Counter()
    for r in rows:
        d = r['dem']
        if not d or not (d.get('f_gender_ratio') or d.get('m_gender_ratio')): continue
        v = r['v12']; w += v; acc['여성'] += v * d.get('f_gender_ratio', 0)
        for a, lab in AGE: acc[lab] += v * d.get(a + '_ratio', 0)
    return ({k: round(x / w, 1) for k, x in acc.items()} if w else {}), w


def intent(rows):
    acc = collections.Counter(); w = 0
    for r in rows:
        it = r['it']; n = sum(it.get(x, 0) for x in 'inct')
        if not n: continue
        w += r['v12']
        for x in 'inct': acc[x] += r['v12'] * it.get(x, 0) / n
    return {x: round(acc[x] / w * 100, 1) for x in 'inct'} if w else {}


def yoy(v, p): return round((v / p - 1) * 100, 1) if p else None


def josa(word, pair):
    """받침에 맞는 조사. pair 는 「받침 있을 때/없을 때」: josa('닥터지', '이/가') → '닥터지가', josa('비플레인', '과/와') → '비플레인과'. 한글이 아니면 앞 것을 괄호로."""
    a, b = pair.split('/')
    ch = word[-1] if word else ''
    if '가' <= ch <= '힣':
        return word + (a if (ord(ch) - 0xAC00) % 28 else b)
    return f'{word}{b}' if ch.isdigit() is False and ch.isalpha() and ch.lower() in 'aeiouy' else f'{word}({a}){b}'
