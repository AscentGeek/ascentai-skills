#!/usr/bin/env python3
"""collect.py · 검색어 모으기 보조

  python3 collect.py tokens <회차> <파일...>
      의도·클러스터·경로 파일에서 카테고리 말을 뺀 앞 낱말을 세어 브랜드 후보를 고르는 재료를 보여 준다.
      (브랜드인지 아닌지는 Claude 가 판단하고 사용자에게 확인받는다.)
  python3 collect.py batches <회차> <의도 파인더 파일...> [--extra 파일...]
      시장 규칙(config 의 brands 또는 category_regex)에 맞는 검색어만 골라 keyword_info 요청 파일
      work/kw_params_<n>.json (1,000개씩)을 만든다. 3,000개를 넘으면 경고한다:
      그때는 모든 시드의 intent_finder 를 같은 volume_threshold 로 올려(10→20→50→100→500→1000) 다시 받는다.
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


# 한 호출에 실어 보낼 수 있는 keywords 배열의 최대 직렬화 크기(바이트).
# 실측 한계는 약 54.8KB · 경계에서는 비결정적으로 실패해 여유를 둔다.
BYTES = 46000


def batches(run, files, extra=()):
    X = Run(run); seen = set(); kws = []
    def add(k):
        u = k.replace(' ', '').lower()
        if u in seen: return
        seen.add(u); kws.append(k.lower() if k.isascii() else k)
    file_rows = {}
    for f in files:
        rows = list(items(f))
        file_rows[f] = len(rows)          # 행 상한에 걸렸는지 보려고 센다
        for k in rows:
            if X.is_noise(k): continue
            if (X.mode == 'brand' and X.brand_of(k)) or (X.mode == 'category' and X.in_category(k)): add(k)
    n_market = len(kws)
    for f in extra:
        for k in items(f): add(k)
    W = os.path.join(run, 'work'); os.makedirs(W, exist_ok=True)
    for old in [x for x in os.listdir(W) if x.startswith('kw_params_')]: os.remove(os.path.join(W, old))
    # 묶음 크기는 **개수가 아니라 직렬화 크기**로 정한다.
    #
    #   API 상한은 1,000개지만, 한글 키워드는 도구 인자에서 \uXXXX 로 이스케이프돼
    #   1,000개가 50~59KB 가 된다. 도구 인자 크기 한계(실측 약 54.8KB)를 넘으면
    #   **요청이 서버에 닿지도 못하고** InputValidationError 로 끝난다 — 과금도 안 되고
    #   재시도해도 같다 (실측 2026-12-09 · kr 나이키 회차에서 배치 5~9 가 전부 실패).
    #   영어 시장은 이스케이프가 없어 드러나지 않는다. kr·jp 에서만 터진다.
    #
    #   그래서 개수(1,000)와 크기(BYTES) 중 **먼저 걸리는 쪽**에서 끊는다.
    batch, parts = [], []
    for k in kws:
        batch.append(k)
        if len(batch) >= 1000 or len(json.dumps(batch)) >= BYTES:
            parts.append(batch); batch = []
    if batch: parts.append(batch)
    for i, part in enumerate(parts, 1):
        json.dump({'keywords': part, 'gl': X.cfg.get('gl', 'kr'), 'data_type': 'all'},
                  open(os.path.join(W, f'kw_params_{i}.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'시장 규칙에 맞는 검색어 {n_market:,}개 · 추가 {len(kws) - n_market:,}개 → kw_params {len(parts)}개 파일')
    # 받아 온 파일이 10,000(intent_finder 행 상한)을 찍었으면 그 시드는 **잘린 것**이다.
    #   잘린 시드와 안 잘린 시드를 섞어 몫을 내면 **큰 브랜드가 과소평가된다** —
    #   큰 브랜드일수록 상한에 먼저 걸리기 때문이다.
    #   실측 2026-12-09 · us 나이키·아디다스가 둘 다 10,000 으로 잘렸다(임계값 100).
    capped = [os.path.basename(f) for f, c in file_rows.items() if c >= 10000]
    if capped:
        print(f'⚠ 행 상한(10,000)에 걸린 파일: {", ".join(capped)} · 이 시드는 검색어가 잘렸습니다. '
              'volume_threshold 를 올려 다시 받으세요 — 잘린 채로 가면 몫이 틀립니다.')
    # 3,000 은 **비용·크기 기준의 권고**이지 분석의 상한이 아니다.
    #   잘림(위 경고)은 몫을 틀리게 하므로 반드시 고쳐야 하지만, 3,000 초과는
    #   호출이 몇 번 더 느는 것뿐이다. 임계값을 더 올리면 니즈·상황 분류가 기대는
    #   긴 꼬리 검색어가 깎여 리포트가 얇아진다 — 숫자를 맞추려고 분석을 버리지 말 것.
    #   (실측 2026-12-09 · us 는 임계값 1000 에서 7,030개 · 8묶음 16 Lima 로 진행했다)
    if n_market > LIMIT:
        print(f'⚠ {LIMIT:,}개 초과 · 모든 시드의 intent_finder volume_threshold 를 한 단계 올려(10→20→50→100→500→1000) 다시 받으세요. '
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
