#!/usr/bin/env python3
"""aio_evidence.py · 메시지 점검에 쓰는 AI 개요를 읽기 쉽게 정리하고, 기준마다 근거 개요를 센다.

사용:
  python3 aio_evidence.py --raw "{WORKDIR}/raw/lm_aio_<group>.json" --lang kr \
      [--exclude '<뜻이 다른 검색어 정규식>'] --out "{WORKDIR}/lm_aio.json"

  --out      검색어마다 본문 줄 · 인용 출처 · 되묻는 줄 번호 (render_report.py --aio 의 입력)
  같은 이름의 .txt  사람과 LLM 이 읽는 본문 · AI 가 사용자에게 되묻는 문장은 빠져 있다
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# AI 개요가 사용자에게 되묻거나 더 알려 달라고 하는 문장 · 근거로 세지 않는다
FOLLOWUP = {
    "kr": r"알려\s?주|말씀해|알려\s?드릴|추천해\s?드릴|필요하신가요|있으신가요|있나요\s?\?|찾으시나요|원하시나요|하시나요\s?\?|이신가요|인가요\s?\?\s*\(",
    "jp": r"教えて|お知らせください|お聞かせ|お探しですか|ありますか[?？]|でしょうか[?？]",
    "us": r"let me know|tell me|if you (?:can )?share|could you share|are you looking|do you (?:have|need|prefer|want)|would you like|are you (?:cleaning|using|dealing)|if you want, i can",
}
NOISE = re.compile(r"この商品をプロダクト ビューアで確認します。|\s*\[ハイライトの(?:開始|終了)\]\s*")   # 화면 조작 안내가 본문에 섞인 것
SENT_SPLIT = r"(?<=[.!?。！？])\s+"


def norm(k) -> str:
    return re.sub(r"\s+", " ", str(k).strip().lower())


def load(path):
    obj = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(obj, list) and obj and all(isinstance(b, dict) and b.get("type") == "text" for b in obj):
        obj = json.loads("".join(b.get("text") or "" for b in obj))
    return obj


def records(obj):
    """ai_overview 응답에서 레코드 배열을 꺼낸다 (배열 그대로 · data · data.data)."""
    while isinstance(obj, dict) and "data" in obj:
        obj = obj["data"]
    if not isinstance(obj, list):
        sys.exit("❌ ai_overview 응답 형식을 읽을 수 없습니다")
    return obj


def texts(o, acc):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("references", "snippet_links", "url", "link"):
                continue
            if k in ("snippet", "text", "title") and isinstance(v, str):
                acc.append(NOISE.sub("", v).strip())
            else:
                texts(v, acc)
    elif isinstance(o, list):
        for v in o:
            texts(v, acc)
    return acc


def refs(o, acc, key="references", name="title"):
    """인용 출처 · 제목과 주소만 (같은 주소는 한 번)."""
    if isinstance(o, dict):
        for k, v in o.items():
            if k == key and isinstance(v, list):
                for r in v:
                    u, t = str(r.get("url") or ""), str(r.get(name) or "").strip()
                    if u.startswith(("http://", "https://")) and t and u not in [x[1] for x in acc]:
                        acc.append([t, u])
            else:
                refs(v, acc, key, name)
    elif isinstance(o, list):
        for v in o:
            refs(v, acc, key, name)
    return acc


def find_hits(pattern: str, items: dict, same: dict) -> list[dict]:
    """기준 하나를 말한 개요 목록 · 되묻는 문장은 보지 않고, same 으로 묶인 개요는 하나로 센다.
    {"k": 검색어, "also": [묶인 검색어], "m": [걸린 표현], "l": 그 표현이 나온 줄 번호}"""
    rx, hits, at = re.compile(pattern, re.I), [], {}
    for k, it in items.items():
        found = [(i, [x.group(0) for x in rx.finditer(s) if x.group(0).strip()]) for i, s in enumerate(it["body"])]
        found = [(i, m) for i, m in found if m]
        if not found:
            continue
        gk = same.get(k, k)
        if gk in at:
            hits[at[gk]]["also"].append(k)
            continue
        at[gk] = len(hits)
        hits.append({"k": k, "also": [], "m": list(dict.fromkeys(x for _, m in found for x in m)), "l": found[0][0]})
    return hits


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True, nargs="+")
    ap.add_argument("--lang", required=True, choices=("kr", "jp", "us"), help="AI 개요가 쓰인 언어 (= 분석 시장)")
    ap.add_argument("--exclude", help="뜻이 다른 검색어 정규식 · 그 개요는 뺀다")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    fu, ex = re.compile(FOLLOWUP[a.lang], re.I), re.compile(a.exclude, re.I) if a.exclude else None
    items, dates, skipped, asked = {}, set(), [], 0
    for path in a.raw:
        for x in records(load(path)):
            k = norm(x.get("keyword", ""))
            if not k or k in items:
                continue
            if ex and ex.search(k):
                skipped.append(k)
                continue
            lines = [s for s in texts(x.get("data"), []) if s]
            if not lines:
                continue
            body, tail = [], False
            for i, s in enumerate(lines):   # 줄 번호를 지키려고 되묻는 문장만 비운다
                if tail:                    # 되묻는 말 뒤의 목록(예산 · 공간 …)도 묻는 내용이다
                    body.append("")
                    continue
                sents = re.split(SENT_SPLIT, s)
                keep = [t for t in sents if not fu.search(t)]
                asked += len(sents) - len(keep)
                tail = len(keep) < len(sents) and i >= len(lines) / 3
                body.append(" ".join(keep))
            r = refs(x.get("data"), []) or refs(x.get("data"), [], "snippet_links", "text")
            items[k] = {"lines": lines, "body": body, "refs": r}
            if x.get("collected_at"):
                dates.add(str(x["collected_at"])[:10])
    if not items:
        sys.exit("❌ 남은 AI 개요가 없습니다 · --exclude 를 확인하세요")
    Path(a.out).write_text(json.dumps({"items": items, "dates": sorted(dates)}, ensure_ascii=False), encoding="utf-8")
    txt = Path(a.out).with_suffix(".txt")
    txt.write_text("\n\n".join(f"### {k}\n" + "\n".join(s for s in v["body"] if s) for k, v in items.items()), encoding="utf-8")
    print(f"✓ AI 개요 {len(items)}개 · 되묻는 문장 {asked}개 제외 · 뜻이 달라 뺀 개요 {len(skipped)}개 {skipped or ''}")
    print(f"  → 본문: {txt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
