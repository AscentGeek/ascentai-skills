#!/usr/bin/env python3
"""aggregate.py · keyword_info 원본 + 묶음 정의 → 리포트 숫자(lm_data.json)

숫자는 이 스크립트만 만든다. LLM 은 묶음(어떤 검색어를 어느 묶음에 넣을지)만 정하고,
검색량 합계·1년 변화·카테고리 대비·급증 여부는 여기서 계산한다.

사용:
  python3 aggregate.py --kw "{WORKDIR}/lm_kw_1.json" [--kw ... ] \
      --groups "{WORKDIR}/lm_groups.json" --out "{WORKDIR}/lm_data.json"

lm_groups.json (LLM 이 쓴다):
  {"category": "로봇 청소기",
   "groups": [{"id": "poop", "side": "불안", "name": "바닥의 강아지 똥을 밟을까 걱정될 때",
               "fit": "예", "keywords": ["로봇청소기 강아지 똥", "로봇청소기 대참사"]}, ...]}

수치 규칙:
  - 월평균 = 최근 12개월 평균 · 1년 = 그 전 12개월 대비 %
  - gd = 묶음의 1년 변화 − 카테고리의 1년 변화 (%p)
  - share = 묶음 월평균 / 카테고리 월평균 (%)
  - spike = 최근 12개월 중 한 달이 월평균의 3배를 넘으면 True (판단에 쓰지 않거나 표시한다)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from mcp_cache import unwrap_content_blocks  # type: ignore
except Exception:  # pragma: no cover
    def unwrap_content_blocks(x):
        return x


def load_records(path: str) -> list[dict]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    raw = unwrap_content_blocks(raw)
    if isinstance(raw, dict):
        raw = raw.get("data", raw)
    if not isinstance(raw, list):
        raise SystemExit(f"❌ {path}: keyword_info 레코드 배열을 찾지 못했다")
    return raw


def series(rec: dict) -> tuple[list[str], list[int]]:
    mv = rec.get("monthly_volume") or []
    months = [m["month"] for m in mv]
    # 구글만 · 한국은 gg/nv 로 나뉘어 오고, 한국 밖은 total 만 온다(= 구글) · ds_common.py 와 같은 규칙
    split = any(m.get("gg") is not None or m.get("nv") is not None for m in mv)
    vals = [int((m.get("gg") if split else m.get("total")) or 0) for m in mv]
    return months, vals


def stat(t: list[int]) -> dict:
    last, prev = t[-12:], t[-24:-12]
    a = sum(last) / 12
    b = sum(prev) / 12 if len(prev) == 12 else 0
    g = round((a / b - 1) * 100) if b else None
    spike = bool(a) and max(last) > 3 * a
    return {"avg": round(a), "g": g, "spike": spike}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kw", action="append", required=True, help="keyword_info(ads_info) 원본 응답 파일")
    ap.add_argument("--groups", required=True, help="LLM 이 쓴 묶음 정의 JSON")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    S: dict[str, list[int]] = {}
    months: list[str] = []
    for f in a.kw:
        for rec in load_records(f):
            m, t = series(rec)
            if len(t) < 24:
                continue
            S[rec["keyword"]] = t
            if len(m) > len(months):
                months = m

    G = json.loads(Path(a.groups).read_text(encoding="utf-8"))
    cat_kw = G["category"]
    if cat_kw not in S:
        raise SystemExit(f"❌ 카테고리 검색어 '{cat_kw}' 의 검색량이 없다 — keyword_info 에 넣었는지 확인")

    def agg(keys: list[str]) -> list[int]:
        n = len(S[cat_kw])
        return [sum(S[k][i] for k in keys) for i in range(n)]

    K = {}
    for k, t in S.items():
        K[k] = {"k": k, **stat(t), "t": t[-24:]}
    cat = K[cat_kw]

    rows, missing = [], []
    for g in G["groups"]:
        keys = [k for k in g["keywords"] if k in S]
        missing += [k for k in g["keywords"] if k not in S]
        if not keys:
            continue
        t = agg(keys)
        st = stat(t)
        mem = sorted((K[k] for k in keys), key=lambda m: -m["avg"])
        rows.append({
            "id": g["id"], "side": g.get("side", ""), "name": g["name"], "fit": g.get("fit", ""),
            "avg": st["avg"], "g": st["g"],
            "gd": (st["g"] - cat["g"]) if st["g"] is not None and cat["g"] is not None else None,
            "share": round(st["avg"] / cat["avg"] * 100, 1) if cat["avg"] else None,
            "spike_members": [m["k"] for m in mem if m["spike"]],
            "members": mem, "t": t[-24:],
        })
    rows.sort(key=lambda r: (r["fit"] != "예", -(r["gd"] if r["gd"] is not None else -999)))

    out = {"category": cat_kw, "months": months[-24:], "cat": cat, "rows": rows, "K": K}
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")

    print(f"카테고리 '{cat_kw}' 월 {cat['avg']:,} · 1년 {cat['g']}%")
    print("묶음 (제품 적합 예 먼저, 카테고리보다 나은 순):")
    for r in rows:
        flag = f" · 급증 섞임: {', '.join(r['spike_members'])}" if r["spike_members"] else ""
        # 중첩 따옴표를 f-string 밖으로 뺀다 — PEP 701 은 3.12+ 라 3.9~3.11 에서 깨진다.
        gd = r["gd"]
        gd_txt = f"{gd:+}%p" if gd is not None else "1년 전 검색량 없음"
        print(f"  [{r['fit']}] {r['id']:<10} {r['name']} — 월 {r['avg']:,} · {r['g'] if r['g'] is not None else '–'}% · "
              f"{gd_txt} · {r['share']}%{flag}")
    if missing:
        print(f"⚠ 검색량이 없는 검색어 {len(missing)}개(빠짐): {', '.join(missing[:20])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
