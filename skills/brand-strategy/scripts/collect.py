#!/usr/bin/env python3
"""collect.py · 검색어 모으기 보조

  python3 collect.py tokens <회차> <파일...>
      의도·클러스터·경로 파일에서 카테고리 말을 뺀 앞 낱말을 세어 브랜드 후보를 고르는 재료를 보여 준다.
      (브랜드인지 아닌지는 Claude 가 판단하고 사용자에게 확인받는다.)
  python3 collect.py batches <회차> <의도 파인더 파일...> [--extra 파일...]
      시장 규칙(config 의 brands 또는 category_regex)에 맞는 검색어만 골라 keyword_info 요청 파일
      work/kw_params_<n>.json (1,000개씩)을 만든다. 3,000개를 넘으면 경고한다:
      그때는 모든 시드의 intent_finder 를 같은 volume_threshold 로 올려(10→20→50→100) 다시 받는다.
"""
import collections, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lmkit import Run, jload

LIMIT = 3000


def items(f):
    out = []
    for x in jload(f):
        if isinstance(x, str): out.append(x)
        elif isinstance(x, list): out.extend(k for k in x if isinstance(k, str))   # 경로
        elif isinstance(x, dict):
            for key in ('keyword', 'source', 'target', 'name'):
                if isinstance(x.get(key), str): out.append(x[key])
    return out


def tokens(run, files):
    X = Run(run); cnt = collections.Counter(); best = {}
    for f in files:
        for i, k in enumerate(items(f)):
            t = X.cat_re.sub(' ', k.lower()) if X.cat_re else k.lower()
            w = t.split()
            if not w: continue
            tok = w[0]; cnt[tok] += 1; best[tok] = min(best.get(tok, 10 ** 9), i)
    known = {b for b in X.brands}
    print('낱말 | 등장 | 가장 앞 순위 | 이미 config 브랜드')
    for tok, n in cnt.most_common(120):
        hit = X.brand_of(tok)
        print(f'{tok} | {n} | {best[tok]} | {",".join(hit) if hit else ""}')
    print(f'\n(config 브랜드 {len(known)}개)')


def batches(run, files, extra=()):
    X = Run(run); seen = set(); kws = []
    def add(k):
        u = k.replace(' ', '').lower()
        if u in seen: return
        seen.add(u); kws.append(k.lower() if k.isascii() else k)
    for f in files:
        for k in items(f):
            if X.is_noise(k): continue
            if (X.mode == 'brand' and X.brand_of(k)) or (X.mode == 'category' and X.in_category(k)): add(k)
    n_market = len(kws)
    for f in extra:
        for k in items(f): add(k)
    W = os.path.join(run, 'work'); os.makedirs(W, exist_ok=True)
    for old in [x for x in os.listdir(W) if x.startswith('kw_params_')]: os.remove(os.path.join(W, old))
    for i in range(0, len(kws), 1000):
        json.dump({'keywords': kws[i:i + 1000], 'gl': X.cfg.get('gl', 'kr'), 'data_type': 'all'},
                  open(os.path.join(W, f'kw_params_{i // 1000 + 1}.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'시장 규칙에 맞는 검색어 {n_market:,}개 · 추가 {len(kws) - n_market:,}개 → kw_params {(len(kws) + 999) // 1000}개 파일')
    if n_market > LIMIT:
        print(f'⚠ {LIMIT:,}개 초과 · 모든 시드의 intent_finder volume_threshold 를 한 단계 올려(10→20→50→100) 다시 받으세요. '
              '브랜드마다 다르게 올리지 않습니다(몫이 왜곡됩니다).')
    per = collections.Counter(b for k in kws[:n_market] for b in X.brand_of(k))
    if per: print('브랜드별 검색어 수:', ', '.join(f'{b} {n}' for b, n in per.most_common()))


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) < 3: sys.exit(__doc__)
    if a[0] == 'tokens': tokens(a[1], a[2:])
    elif a[0] == 'batches':
        ex = []
        if '--extra' in a: i = a.index('--extra'); ex = a[i + 1:]; a = a[:i]
        batches(a[1], a[2:], ex)
    else: sys.exit(__doc__)
