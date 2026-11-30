#!/usr/bin/env python3
"""sa_build.py · 검색광고 고유 · 인텐트 그룹 키워드(볼륨 · 효율 · 빈틈 · 시즌) 선정 · facts.md.

세그먼트까지는 공용 모듈의 seg_build.py 가 만든다 (communities → plan → keyword_info → build → data.json · table).

  # ① 세그먼트를 만든 뒤 · 인텐트 그룹 키워드 선정 → data.json 갱신 · facts.md
  python3 sa_build.py pick --data data.json --kw lm_keyword_info_*.json

  # ② 더 찾아보기(seg_build.py expand-plan · expand) · 인텐트 그룹 나누기(seg_build.py split) 뒤 · 키워드 파일을 모두 넘겨 다시 선정
  #    나뉜 세그먼트(segments[].groups)는 인텐트 그룹마다 따로 고른다
  python3 sa_build.py pick --data data.json --kw lm_keyword_info_*.json expand_2_kw.json

숫자는 전부 여기서 정한다. LLM 은 카피만 쓴다.
검색량은 구글 월평균 검색량(ads_metrics.gg_volume_avg)만 쓴다 · 구글 검색광고라서.

인텐트 그룹 키워드 (후보는 그 세그먼트에 배정된 키워드만 · 월 검색량 10 이상 · VOL_FLOOR)
  기준 네 개를 따로 판정하고, 여러 개에 해당하면 함께 붙인다 (crit = 'vol+eff+low' 처럼)
  vol 볼륨 중심  검색량 큰 순으로 최대 10개 (VOL_TOP)
  eff 효율 구매  상업 또는 거래 의도 · CPC ≤ 세그먼트 CPC 중앙값 (CPC 없음 제외)
  low 경쟁 빈틈  상업 또는 거래 의도 · 경쟁도 낮음 또는 보통
  sea 시즌       상업 또는 거래 의도 · 다가오는 2개월이 해마다 그 해 평균의 1.3배 이상 (2년치 이상 · 평소 월 30 이상인 키워드만)
  선정 키워드가 2개 미만이면 ⚠ · 채우지 않고 사용자에게 다른 세그먼트를 권한다

exit · 0 성공 / 1 입력 오류 / 3 검사 실패
"""
import argparse
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sa_common as C  # noqa: E402
import seg_common as SC  # noqa: E402

def _median(xs):
    xs = sorted(xs)
    if not xs:
        return None
    m = len(xs) // 2
    return xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2


def shown(recs):
    """페이지·분포·중앙값에 쓰는 키워드 = 전부 (타 브랜드 포함 · 검색량 제한 없음). 선정만 타 브랜드 제외 · VOL_FLOOR 이상.
    (남길 것, 뺀 키워드 문자열)"""
    return list(recs), []


def select_keywords(recs):
    """세그먼트 키워드 → 레코드마다 crit ('vol+eff+low' 중 해당하는 것 · 없으면 None) · 중앙값."""
    ok = [r for r in recs if r["vol"] >= C.VOL_FLOOR]
    cand = [r for r in ok if not r.get("brand")]  # 타 브랜드 키워드는 세그먼트에 두되 자동 선정하지 않는다
    vmed = _median([r["vol"] for r in ok])
    # CPC 중앙값 = 페이지 '전체' 탭 키워드 중 CPC 가 있는 것 전부 (타 브랜드 포함 · 검색량 제한 없음)
    cmed = _median([r["cpc"] for r in recs if r["cpc"] is not None])
    top = {id(r) for r in sorted(cand, key=lambda r: (-r["vol"], r["k"]))[:C.VOL_TOP]}
    for r in recs:
        r["crit"] = None
        if r["vol"] < C.VOL_FLOOR or r.get("brand"):
            continue
        buy = C.is_buy(r["intent"])
        hit = {"vol": id(r) in top,
               "eff": buy and r["cpc"] is not None and cmed is not None and r["cpc"] <= cmed,
               "low": buy and r["comp"] in ("low", "medium"),
               "sea": buy and (r.get("si") or 0) >= C.SEASON_RATIO}
        r["crit"] = "+".join(t for t in C.CRIT_ORDER if hit[t]) or None
    return len(ok), vmed, cmed


def season_fields(r, mv, months):
    """월별 검색량 → 시즌 지수 si · 시즌 히트맵용 월별 검색량 ms."""
    r["si"] = C.season_index(mv, months)
    r["ms"] = sorted([m, round(v or 0)] for m, v in mv if m)[-48:] if C.month_profile(mv) else None


def cmd_pick(a):
    """Step 5a · seg_build 가 만든 data.json 에 인텐트 그룹 키워드(기준)를 더한다 → data.json · facts.md."""
    d = C.load_json(a.data)
    rows = C.load_keyword_rows(a.kw)
    months = C.upcoming_months(datetime.date.today())
    for s in d["segments"]:
        for r in s["keywords"]:
            season_fields(r, (rows.get(C.norm_kw(r["k"])) or {}).get("mv") or [], months)
        n_ok, vmed, cmed = select_keywords(s["keywords"])
        s.update(n_ok=n_ok, vmed=vmed, cmed=cmed)
        if s.get("groups"):   # 공용 seg_build.py split 으로 나뉜 세그먼트 · 인텐트 그룹마다 다시 고른다
            groups, mark = split_groups(s)
            for r in s["keywords"]:
                r["g"], r["crit"] = mark[r["k"]]
            s["groups"] = groups
    d["meta"]["season_months"] = months
    Path(a.data).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    write_facts(Path(a.data).parent, d["product"], d["meta"]["gl"], d["segments"])
    print(f"✓ data.json · facts.md · 세그먼트 {len(d['segments'])}개 · 인텐트 그룹 키워드 선정")
    for s in d["segments"]:
        print_seg(s)
    return 0


def print_seg(s):
    n = {t: sum(1 for r in s["keywords"] if t in C.crit_tokens(r["crit"])) for t in C.CRIT_ORDER}
    nsel = sum(1 for r in s["keywords"] if r["crit"])
    warn = f" · ⚠ 선정 {nsel}개 (2개 미만 · 다른 세그먼트를 권한다)" if nsel < 2 else ""
    print(f"  {s['id']:>2}. {s['name']} · 월 {C.fmt(s['volume'])} · 키워드 {s['n_kw']} · 선정 {nsel} "
          f"(볼륨 {n['vol']} · 효율 {n['eff']} · 빈틈 {n['low']} · 시즌 {n['sea']}){warn}")


def write_facts(out, prod, gl, out_segs):
    def kline(r):
        return (f"{r['k']} (월 {C.fmt(r['vol'])} · CPC {C.usd(r['cpc'])} · 경쟁 {r['comp'] or '–'} · "
                f"{C.intent_label(r['intent'])}" + (f" · 시즌 {r['si']}배" if (r.get("si") or 0) >= C.SEASON_RATIO else "") + ")")

    md = ["# facts · 카피를 쓸 때 읽는 자료 (숫자는 코드가 정했다 · 구글 월 검색량)", "",
          f"제품 {prod.get('name')} · 브랜드 {prod.get('brand')} · 카테고리 {prod.get('category')} · 시장 {gl}", ""]
    for s in out_segs:
        sel = [r for r in s["keywords"] if r["crit"]]
        rest = [r for r in s["keywords"] if not r["crit"] and r["vol"] >= C.VOL_FLOOR]
        md += [f"## 세그먼트 {s['id']} · {s['name']}",
               f"- 설명: {s['description']}", f"- 적합 이유: {s['fit']}",
               f"- 구글 월 검색량 합 {C.fmt(s['volume'])} · 키워드 {s['n_kw']}개 · {C.VOL_FLOOR} 이상 {s['n_ok']}개",
               "- 인텐트 그룹 키워드 (코드 선정):"]
        if s.get("groups"):
            for g in s["groups"]:
                md.append(f"  - 인텐트 그룹 {g['gid']} · {g['name']}:")
                md += [f"    - [{C.crit_name(r['crit'])}] {kline(r)}" for r in sel if r.get("g") == g["gid"]] or ["    - 없음"]
        else:
            md += [f"  - [{C.crit_name(r['crit'])}] {kline(r)}" for r in sel] or ["  - 없음"]
        if rest:
            md.append(f"- 그 밖의 {C.VOL_FLOOR} 이상 키워드 (카피 방향 참고): " + "; ".join(kline(r) for r in rest))
        md.append("")
    (Path(out) / "facts.md").write_text("\n".join(md), encoding="utf-8")


GIDS = "abc"


def split_groups(s):
    """나뉜 세그먼트 (segments[].groups · 공용 seg_build.py split 이 기록) → 인텐트 그룹마다 기존 기준으로 다시 고른다.
    묶음 배정은 공용 assign_bundles 로 다시 한다 (더 찾아보기로 늘어난 키워드도 같은 규칙으로 들어간다).
    → (groups 요약, {키워드: (gid, crit)})"""
    gs = s["groups"]
    who = SC.assign_bundles(s["keywords"], gs)   # 묶음 배정 · 세그먼트 모듈 공용
    out, mark = [], {}
    for i, g in enumerate(gs):
        recs = sorted((dict(r) for r in who[i]), key=lambda r: -r["vol"])
        n_ok, vmed, cmed = select_keywords(recs)
        gid = GIDS[i]
        out.append({"gid": gid, "name": str(g.get("name") or "").strip(), "words": g.get("words") or [],
                    "n_kw": len(recs), "n_ok": n_ok, "vmed": vmed, "cmed": cmed,
                    "volume": sum(r["vol"] for r in recs), "n_sel": sum(1 for r in recs if r["crit"]),
                    "rep": [r["k"] for r in recs[:5]], "desc": str(g.get("desc") or "").strip()})
        for r in recs:
            mark[r["k"]] = (gid, r["crit"])
    return out, mark


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("pick")
    c.add_argument("--data", required=True)
    c.add_argument("--kw", nargs="+", required=True)
    a = p.parse_args()
    return {"pick": cmd_pick}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
