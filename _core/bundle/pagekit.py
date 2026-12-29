#!/usr/bin/env python3
"""pagekit.py · 형제 스킬을 통째로 품는 스킬(bundles)이 함께 쓰는 조립 도구.

통합 스킬(lm-search-flow · lm-cep-analysis · lm-brand-growth)은 기존 스킬이 만든 페이지에
① 맨 위의 요약(질문마다 한 문장)을 얹고 ② 다른 기존 스킬의 결과를 같은 디자인으로 그려 넣는다.
그때 두 스킬이 똑같이 쓰는 것만 여기 둔다 — 파일 읽기 · 숫자 검사 · 요약 상자 · 색 한 벌 · 섹션 모양.
빌드가 bundles 스킬의 zip 에만 scripts/pagekit.py 로 싣는다 (다른 스킬의 zip 은 달라지지 않는다).
"""
from __future__ import annotations

import html
import importlib.util
import json
import re
import sys
from pathlib import Path


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def fmt(n):
    return f"{int(n):,}" if isinstance(n, (int, float)) else "–"


def esc(s):
    return html.escape(str(s))


def rich(text):
    """기존 스킬의 분석 글 · <strong> 만 살리고 나머지는 글자로 보인다."""
    return esc(text).replace("&lt;strong&gt;", "<strong>").replace("&lt;/strong&gt;", "</strong>")


def borrowed(here, skill, mod, sub="scripts"):
    """형제 스킬의 스크립트를 모듈로 읽는다 · zip 에서는 borrowed/<스킬>/<sub>/, 리포에서는 skills/<스킬>/<sub>/."""
    for d in (here.parent / "borrowed" / skill / sub, here.parent.parent / skill / sub):
        f = d / f"{mod}.py"
        if f.exists():
            spec = importlib.util.spec_from_file_location(f"borrowed_{mod}", f)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            return m
    sys.exit(f"❌ 빌려 온 스크립트가 없습니다 · {skill}/{mod}.py")


def need(obj, keys, what):
    """빌려 온 스크립트의 결과에 이 스킬이 읽는 값이 있는지 본다 · 그 스킬이 바뀌면 여기서 드러난다."""
    miss = [k for k in keys if k not in obj]
    if miss:
        sys.exit(f"❌ {what} 에 필요한 값이 없습니다: {', '.join(miss)} · 빌려 온 스크립트의 출력 형식이 바뀌었는지 확인하세요")
    return obj


# ───────── 답 문장의 숫자 · LLM 은 숫자를 쓰지 않고 자료의 번호를 쓴다. 숫자는 코드가 채운다 ─────────
#
# 예전에는 답 문장에 적힌 숫자가 자료 어딘가에 있는지만 봤다. 부호를 떼고 맞췄고(+12% 와 −12% 가 같았다),
# 다른 항목의 숫자를 옮겨 써도 통과했고, 10 이하 정수와 「만 · 억」 은 보지 않았다 (2026-12-28 리뷰).
# 그래서 방식을 바꿨다 · digest 가 숫자마다 번호를 붙여 보여 주고({n12}), 답 문장은 그 번호만 쓴다.
# 부호 · 단위 · 자릿수는 digest 가 적은 그대로 코드가 채우므로 LLM 이 바꿀 수 없다.

class Refs:
    """답에 쓸 수 있는 숫자의 장부 · digest 를 만들 때 채우고, inject 가 같은 순서로 다시 만들어 맞춘다."""

    def __init__(self):
        self.items = {}          # 번호 → (적힌 그대로의 글, 쓸 수 있는 질문들, 무엇의 숫자인가)
        self.qs = ()

    def use(self, *qs):
        """지금부터 붙이는 번호는 이 질문들의 답에서만 쓸 수 있다."""
        self.qs = tuple(qs)

    def __call__(self, text, of=None):
        """숫자 하나를 장부에 올리고 「숫자 {번호}」 로 돌려준다. 값이 없으면(None · –) 번호를 붙이지 않는다."""
        if text is None or str(text).strip() in ("", "–", "-"):
            return "–"
        i = f"n{len(self.items) + 1}"
        self.items[i] = (str(text), self.qs, of)
        return f"{text} {{{i}}}"


RULES = ["- 숫자는 직접 쓰지 않는다. 이 자료에서 숫자 옆의 번호를 중괄호째 쓴다 (예: 월 {n12}). 코드가 그 자리에 숫자를 부호 · 단위째 채운다.",
         "- 번호는 그 질문의 절에 있는 것만 쓸 수 있다. 자료에 없는 숫자(직접 센 개수 · 직접 계산한 비율 · 배수)는 쓰지 않는다.",
         "- 기간을 말하는 수(6개월 · 4년)만 그대로 쓸 수 있다. 검색어와 브랜드 이름은 「」로 감싼다."]

_QUOTED = r"[「『\"“][^」』\"”]*[」』\"”]"
_PERIOD = r"\d+\s*(?:개월|년|달|주|months?|years?|weeks?|か月|ヶ月|カ月|年|週間?)"


def fill_answer(q, text, refs):
    """답 문장의 번호를 숫자로 바꿔 돌려준다. 쓸 수 없는 번호나 직접 쓴 숫자가 있으면 알리고 None 을 돌려준다."""
    bad = []
    used = re.findall(r"\{(n\d+)\}", text)
    for i in dict.fromkeys(used):
        if i not in refs.items:
            bad.append(f"{{{i}}} 는 자료에 없는 번호입니다")
        elif q not in refs.items[i][1]:
            bad.append(f"{{{i}}} 는 {' · '.join(refs.items[i][1])} 의 숫자입니다 · {q} 에서는 쓸 수 없습니다")
    bare = re.sub(_QUOTED, " ", text)
    bare = re.sub(r"\{n\d+\}", " ", bare)
    bare = re.sub(_PERIOD, " ", bare)
    lit = list(dict.fromkeys(re.findall(r"\d[\d,.]*", bare)))
    if lit:
        bad.append(f"직접 쓴 숫자가 있습니다: {', '.join(lit)} · 자료의 번호로 바꾸세요 (자료에 없는 숫자는 쓰지 않습니다)")
    if bad:
        for b in bad:
            print(f"⚠ {q} · {b}")
        return None
    for i in dict.fromkeys(used):
        of = refs.items[i][2]
        if of and str(of) not in text:
            print(f"· {q} · {{{i}}} 는 「{of}」의 숫자입니다 · 문장에 그 이름이 없습니다. 다른 항목에 붙이지 않았는지 확인하세요")
    return re.sub(r"\{(n\d+)\}", lambda m: refs.items[m.group(1)][0], text)


def fill_answers(order, ans, refs):
    """질문 순서대로 채운다 · 하나라도 걸리면 None (페이지를 고치지 않게)."""
    out = {q: fill_answer(q, str(ans[q]), refs) for q in order}
    return None if any(v is None for v in out.values()) else out


# ───────── 비용 장부 · 합계는 LLM 이 암산하지 않고 이 파일이 낸다 ─────────
#   python3 pagekit.py cost --dir W --tool path_finder --cost 5     호출 한 건을 적는다 (캐시 적중은 적지 않는다)
#   python3 pagekit.py cost --dir W                                 합계를 본다
#   장부는 W 아래의 모든 _cost.jsonl 이다 · 검색 클러스터 분석의 mcp_cache.py 는 store 때 스스로 적는다

# 호출당 단가(Lima) · 형제 스킬의 장부가 0 으로 적은 호출에만 쓴다 · 2026-12-29 실측
UNIT_COST = {"intent_finder": 2.0, "path_finder": 2.0, "cluster_finder": 2.0, "keyword_info": 2.0,
             "ai_overview": 2.0, "serp": 0.1}


def cost(workdir, tool=None, value=None):
    wd = Path(workdir)
    if tool is not None:
        with (wd / "_cost.jsonl").open("a", encoding="utf-8") as h:
            h.write(json.dumps({"tool": tool, "cost": float(value), "source": "cost_detail"}, ensure_ascii=False) + "\n")
    rows = []
    for f in sorted(wd.rglob("_cost.jsonl")):
        rows += [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]
    if not rows:
        return "비용을 확정하지 못했습니다 · 호출 기록(_cost.jsonl)이 없습니다. 합계를 지어내지 말고 그대로 알리세요."
    by = {}
    for r in rows:
        by[r.get("tool") or "?"] = by.get(r.get("tool") or "?", 0) + 1
    total, unknown = 0.0, 0
    for r in rows:
        c = float(r.get("cost") or 0)
        if not c:                       # 형제 스킬의 장부가 단가를 몰라 0 으로 적은 호출
            c = UNIT_COST.get(r.get("tool"), 0.0)
            unknown += not c
        total += c
    line = f"MCP 호출 {len(rows)}번 · 합계 {total:g} Lima ({' · '.join(f'{k} {v}번' for k, v in sorted(by.items()))})"
    if unknown:
        line += f" · 이 가운데 {unknown}번은 비용을 확정하지 못해 합계에 넣지 않았습니다"
    return line


def main():
    import argparse
    ap = argparse.ArgumentParser()
    x = ap.add_subparsers(dest="cmd", required=True).add_parser("cost")
    x.add_argument("--dir", required=True); x.add_argument("--tool"); x.add_argument("--cost", type=float)
    a = ap.parse_args()
    if (a.tool is None) != (a.cost is None):
        sys.exit("❌ --tool 과 --cost 는 함께 줍니다 (둘 다 빼면 합계만 봅니다)")
    print(cost(a.dir, a.tool, a.cost))


# ───────── 끼워 넣기 · 다시 돌려도 한 번만 들어가게 표시를 남긴다 ─────────

def mark(ns, name, body):
    return f"<!--{ns}:{name}-->{body}<!--/{ns}:{name}-->"


def unmark(page, ns):
    return re.sub(rf"<!--{ns}:(\w+)-->.*?<!--/{ns}:\1-->", "", page, flags=re.S)


def answer_list(rows, link_label):
    """요약 상자의 본문 · rows = [(질문, 답 한 문장, 근거 절의 id)]."""
    return '<ul class="pk-ans">' + "".join(
        f'<li><b>{esc(t)}</b><span>{esc(s)}</span><a href="#{esc(to)}">{esc(link_label)}</a></li>' for t, s, to in rows) + "</ul>"


def kw_chip(kw, vol_label="", cls=""):
    return f'<span class="pk-kw{cls}">{esc(kw)}<i>{esc(vol_label or "")}</i></span>'


# 색은 정하지 않는다 · 바탕 페이지(원본 스킬)의 색 변수를 그대로 쓴다 (그 스킬의 파일은 고치지 않는다).
def shape_css():
    """섹션 모양 + 요약 상자 + 검색어 칩 · 색은 바탕 페이지(원본 스킬)의 색 변수를 그대로 쓴다."""
    return _SECTION_CSS + _PK_CSS


def answer_css():
    """요약 상자와 검색어 칩의 모양만 · 색 변수(--accent · --chip · --muted · --panel · --line · --fg)는 부르는 쪽이 정한다.
    바탕 페이지가 제 색 체계를 그대로 쓰는 통합 스킬(lm-brand-growth)이 쓴다."""
    return _PK_CSS


_SECTION_CSS = """
.chip{border-color:var(--line);color:var(--fg);background:var(--chip);border-radius:6px;padding:1px 8px}
.chip .sh{color:var(--accent);opacity:1}
.wrap{gap:28px;counter-reset:pk}
section.box{counter-increment:pk;padding:22px 24px 24px;border-radius:14px;box-shadow:0 1px 2px rgba(16,24,40,.05)}
section.box h2{font-size:18px;font-weight:700;letter-spacing:-.01em;line-height:1.35;margin:0}
section.box>h2,section.box>.sec-h,section.box>.chat-h,section.box>.sh{padding-bottom:14px;margin:0 0 18px;border-bottom:1px solid var(--line)}
section.box>.sec-h h2,section.box>.chat-h h2,section.box>.sh h2{padding:0;border:0}
section.box>h2::before,section.box>.sec-h h2::before,section.box>.chat-h h2::before,section.box>.sh h2::before{content:counter(pk,decimal-leading-zero);font:600 12.5px var(--mono);color:var(--accent);margin-right:12px;vertical-align:1.5px}
section.box.folded>.sec-h,section.box.folded>.chat-h,section.box.closed>.sh{padding-bottom:0;border-bottom:0;margin-bottom:0}
"""

_PK_CSS = """.pk-ans{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:8px}
.pk-ans li{display:grid;grid-template-columns:220px 1fr auto;gap:14px;align-items:start;border-left:3px solid var(--accent);background:var(--chip);border-radius:0 8px 8px 0;padding:10px 14px}
.pk-ans b{font-size:12.5px;color:var(--accent);padding-top:2px}
.pk-ans span{font-size:15px;font-weight:600;line-height:1.55}
.pk-ans a{font-size:12px;color:var(--muted);white-space:nowrap;padding-top:3px}
.pk-basis{margin:10px 0 0;font-size:12px;color:var(--muted)}
.pk-h{font-size:13px;font-weight:700;margin:20px 0 4px;letter-spacing:.01em}
.pk-h:first-of-type{margin-top:4px}
.pk-hint{font-size:12.5px;color:var(--muted);margin:0 0 10px}
.pk-kw{display:inline-flex;align-items:baseline;gap:7px;background:var(--panel);border:1px solid var(--line);border-radius:7px;padding:4px 10px;font-size:12.5px;font-weight:600;white-space:nowrap}
.pk-kw i{font:500 11px var(--mono,ui-monospace,monospace);color:var(--accent);font-style:normal;font-variant-numeric:tabular-nums}
.pk-kw.pk-root{border-color:var(--accent);box-shadow:inset 3px 0 0 var(--accent)}
.pk-num{font:600 12px var(--mono,ui-monospace,monospace);color:var(--muted)}
.pk-meta{font-size:12px;color:var(--muted);margin-left:auto}
.pk-meta b{font:600 12px var(--mono,ui-monospace,monospace);color:var(--fg)}
.pk-chips{display:flex;flex-wrap:wrap;gap:6px}
@media (max-width:760px){.pk-ans li{grid-template-columns:1fr;gap:2px}.pk-meta{margin-left:0}}
"""


if __name__ == "__main__":
    main()
