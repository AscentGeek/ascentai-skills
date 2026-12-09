"""리포트 언어(lang)와 분석 시장(gl).

두 값은 따로 정한다 (미국 시장을 일본어 리포트로 쓸 수 있다). 코드: kr · jp · us.
화면 문구는 labels/<lang>.json 에서 읽는다. 시장 이름·검색량 출처는 모든 언어 파일에 시장별 키로 들어 있다.

문구 틀
  {name}          값 넣기
  {name|이/가}    한국어 조사. 받침에 맞춰 붙인다 (kr 파일에서만 쓴다)
"""
import json, os, re
from lmkit import josa

LANGS = ('kr', 'jp', 'us')
HTML_LANG = {'kr': 'ko', 'jp': 'ja', 'us': 'en'}
LOCALE = {'kr': 'ko-KR', 'jp': 'ja-JP', 'us': 'en-US'}
# 서체: lm-queryfinder-report 와 같은 Noto Sans (언어별)
_FONT = {'kr': 'Noto+Sans+KR', 'jp': 'Noto+Sans+JP', 'us': 'Noto+Sans'}
FONT_LINK = {k: f'<link href="https://fonts.googleapis.com/css2?family={v}:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">' for k, v in _FONT.items()}
FONT_CSS = {
    'kr': ":root{--font-family:'Noto Sans KR',-apple-system,BlinkMacSystemFont,sans-serif}",
    'jp': ":root{--font-family:'Noto Sans JP',-apple-system,BlinkMacSystemFont,sans-serif}",
    'us': ":root{--font-family:'Noto Sans',-apple-system,BlinkMacSystemFont,sans-serif}",
}
DEMO_MARKETS = ('kr',)          # 성별·연령이 있는 시장
_D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'labels')
_JOSA = re.compile(r'\{(\w+)\|([^}]+)\}')


class Labels:
    def __init__(self, lang, gl):
        lang = (lang or gl or 'kr').lower(); gl = (gl or 'kr').lower()
        if lang not in LANGS: raise SystemExit(f'lang 은 {LANGS} 중 하나: {lang}')
        if gl not in LANGS: raise SystemExit(f'gl 은 {LANGS} 중 하나: {gl}')
        self.lang, self.gl = lang, gl
        self.d = json.load(open(os.path.join(_D, f'{lang}.json'), encoding='utf-8'))
        if lang != 'kr':   # 빠진 키는 한국어로 채우지 않고 바로 알린다
            base = json.load(open(os.path.join(_D, 'kr.json'), encoding='utf-8'))
            miss = [k for k in base if k not in self.d]
            if miss: raise SystemExit(f'labels/{lang}.json 에 없는 키: {miss[:10]}')
        self.html_lang = HTML_LANG[lang]; self.locale = LOCALE[lang]
        self.font_link = FONT_LINK[lang]; self.font_css = FONT_CSS[lang]
        self.has_demo_market = gl in DEMO_MARKETS
        self.country = self('country.' + gl)
        self.source = self('source.' + gl)          # 검색량 출처 (Naver + Google / Google)

    def __call__(self, key, **kw):
        t = self.d[key]
        if isinstance(t, dict): return t
        if isinstance(t, list): return [self._fmt(x, kw) if isinstance(x, str) else x for x in t]
        return self._fmt(t, kw)

    def _fmt(self, t, kw):
        if self.lang == 'kr':
            t = _JOSA.sub(lambda m: josa(str(kw.get(m.group(1), '')), m.group(2)).replace('{', '{{').replace('}', '}}'), t)
        else:
            t = _JOSA.sub(lambda m: '{' + m.group(1) + '}', t)
        return t.format(**kw) if kw else t

    def has(self, key): return key in self.d

    def big(self, n):
        """큰 수 줄여 쓰기: kr 만·억 · jp 万·億 · us K·M·B"""
        n = float(n)
        if self.lang in ('kr', 'jp'):
            u4, u8 = ('만', '억') if self.lang == 'kr' else ('万', '億')
            return f'{n / 1e8:,.1f}{u8}' if n >= 1e8 else f'{n / 1e4:,.0f}{u4}'
        for d, u in ((1e9, 'B'), (1e6, 'M'), (1e3, 'K')):
            if n >= d: return f'{n / d:,.1f}{u}'
        return f'{n:,.0f}'

    def js(self):
        """화면 스크립트에 넘길 문구 (js.* 키 + 로캘)"""
        o = {k[3:]: v for k, v in self.d.items() if k.startswith('js.')}
        o['loc'] = self.locale
        return o

    def verdict(self, v): return self('v.' + v)
    def kind(self, k): return self('kind.' + k) if self.has('kind.' + k) else k

    def kind_code(self, k):
        """strategy.json 의 kind 를 내부 코드(방어·극복·기회·장기)로. 리포트 언어로 써도 받는다."""
        for code in ('방어', '극복', '기회', '장기'):
            if k in (code, self.d.get('kind.' + code)): return code
        return k
