#!/usr/bin/env python3
"""seg_build.py · 타겟 세그먼트 · 커뮤니티 정리 · 세그먼트 검증 · 검색량 집계 · 세그먼트 목록.

공용 모듈 (`_modules/segment/`) · search-ad · ad-banner 등이 borrows: [segment] 로 빌려 쓴다 · 고치면 모두 바뀐다.
절차는 references/segment.md (Step 1~6).

  # ① 세그먼트를 쓰기 전 · 커뮤니티별 키워드를 읽기 좋게 정리 (검색량 없음 · 키워드만)
  python3 seg_build.py communities --seeds seeds.json --cluster lm_cluster_seed_*.json --out communities.md

  # ② 세그먼트를 쓴 뒤 · 검증 → 배정된 키워드만 keyword_info 파라미터로 (kw_params_<n>.json)
  python3 seg_build.py plan --product product.json --segments segments.json --cluster lm_cluster_seed_*.json \\
      --gl kr --out-dir "$WORKDIR"

  # ③ keyword_info 를 받은 뒤 · 세그먼트 검색량 합산 · 순위 → data.json
  python3 seg_build.py build --product product.json --segments segments.json --cluster lm_cluster_seed_*.json \\
      --kw lm_keyword_info_*.json --seeds seeds.json --gl kr --lang kr --out-dir "$WORKDIR"

  # ④ 채팅에 보여 줄 세그먼트 목록
  python3 seg_build.py table --data data.json

  # ⑤ 세그먼트를 고른 뒤 · 더 찾아보기 · intent_finder 결과에서 새 키워드만 → keyword_info → 더하기
  python3 seg_build.py expand-plan --data data.json --seg 2 --intent expand_2_intent.json --out expand_2_kw_params.json
  python3 seg_build.py expand --data data.json --seg 2 --kw expand_2_kw.json --review expand_2_review.json --seeds "지성 쿠션"

  # ⑥ 인텐트 그룹 나누기 · LLM 이 쓴 묶음(split.json) · 묶음마다 월 10 이상 · 타 브랜드 아닌 키워드 3개 이상이면 나눈다
  python3 seg_build.py split --data data.json --seg 2 --split split_2.json [--apply]

시드는 여러 개다 (seeds.json 순서 = lm_cluster_seed_<n>.json 번호). 시드마다 커뮤니티 번호가 0 부터 다시 시작하므로
커뮤니티 id 는 '<시드 번호>-<커뮤니티 번호>' (예: 2-4). 같은 키워드가 여러 시드의 커뮤니티에 나올 수 있다.

숫자는 전부 여기서 정한다. LLM 은 세그먼트(이름·설명·적합 이유·키워드 배정)만 쓴다.
검색량은 구글 월평균 검색량(ads_metrics.gg_volume_avg)만 쓴다.

세그먼트 집계
  검색량 = 배정 키워드 구글 월 검색량 합 · 대표 키워드 = 검색량 상위 5개 · 검색량 큰 순으로 1번부터 번호를 다시 붙인다
  스킬 고유 계산(검색광고의 인텐트 그룹 키워드 선정 등)은 data.json 을 받아 스킬 코드가 더한다

exit · 0 성공 / 1 입력 오류 / 3 세그먼트 검증 실패 (segments.json 을 고치고 다시) · split 은 3 형식 오류 / 6 나누지 않는다
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seg_common as C  # noqa: E402

SEG_MIN, SEG_MAX = 4, 10
# 한 키워드는 한 세그먼트에만 (세그먼트끼리 키워드가 겹치지 않는다)


def _rec(rows, k):
    r = rows.get(C.norm_kw(k))
    if r:
        return dict(r, k=k)
    return {"k": k, "vol": 0, "cpc": None, "comp": "", "ci": None, "intent": {"i": 0, "n": 0, "c": 0, "t": 0}}


def _seed_n(path):
    """lm_cluster_seed_<n>.json → n (번호가 없으면 1)."""
    m = re.search(r"_(\d+)\.json$", str(path))
    return int(m.group(1)) if m else 1


def load_comms(paths):
    """cluster_finder 응답 여러 개 → (communities {'<시드>-<id>': [kw]}, 시드별 커뮤니티 수 {n: count})."""
    comm, per_seed = {}, {}
    for path in sorted(paths, key=_seed_n):
        n = _seed_n(path)
        c, _ = C.cluster_communities(C.load_json(path))
        per_seed[n] = len(c)
        for cid, members in c.items():
            comm[f"{n}-{cid}"] = members
    return comm, per_seed


def load_seeds(path):
    """seeds.json → [시드 키워드] (순서 = lm_cluster_seed_<n>.json 번호)."""
    if not path:
        return []
    raw = C.load_json(path)
    items = raw.get("seeds") if isinstance(raw, dict) else raw
    return [str(x.get("keyword") if isinstance(x, dict) else x).strip() for x in (items or [])]


def load_seed_rows(path):
    """seeds.json → [{type, keyword, from, quote}] · 리포트 시드 표용 (C 의 근거 = product.json 칸 + 인용)."""
    if not path:
        return []
    raw = C.load_json(path)
    items = raw.get("seeds") if isinstance(raw, dict) else raw
    out = []
    for x in items or []:
        x = x if isinstance(x, dict) else {"keyword": x}
        out.append({"type": str(x.get("type") or "").strip().upper(), "keyword": str(x.get("keyword") or "").strip(),
                    "from": str(x.get("from") or "").strip(), "quote": str(x.get("quote") or "").strip()})
    return out


def cmd_communities(a):
    """시드별 · 커뮤니티를 키워드 수 큰 순으로 · 키워드만 (검색량은 세그먼트를 정한 뒤 배정된 키워드만 조회한다)."""
    comm, per_seed = load_comms(a.cluster)
    seeds = load_seeds(a.seeds)
    empty = [n for n, k in per_seed.items() if not k]
    for n in empty:
        name = seeds[n - 1] if n <= len(seeds) else f"#{n}"
        print(f"⚠ 시드 {n} '{name}' · 커뮤니티 없음 · 같은 유형의 다른 시드로 한 번 다시 부르세요 (references/segment.md)",
              file=sys.stderr)
    if not comm:
        print("❌ cluster_finder 결과에 커뮤니티가 없습니다 · 시드를 바꿔 다시 부르세요 (references/segment.md)", file=sys.stderr)
        return 1
    out = ["# 커뮤니티 (시드별 · 함께 검색되는 키워드 묶음 · 키워드 수 큰 순)", "",
           "세그먼트의 keywords 에는 아래 키워드를 **글자 그대로** 옮긴다. communities 에는 커뮤니티 id (예: 2-4) 를 적는다.", ""]
    for n in sorted(per_seed):
        name = seeds[n - 1] if n <= len(seeds) else ""
        blocks = sorted(((cid, m) for cid, m in comm.items() if cid.startswith(f"{n}-")), key=lambda kv: -len(kv[1]))
        out.append(f"# 시드 {n} · {name} · 커뮤니티 {len(blocks)}개")
        out.append("")
        for cid, members in blocks:
            out.append(f"## 커뮤니티 {cid} · 키워드 {len(members)}개")
            out.append(" · ".join(members))
            out.append("")
    Path(a.out).write_text("\n".join(out), encoding="utf-8")
    uniq = {C.norm_kw(k) for v in comm.values() for k in v}
    print(f"✓ {a.out} · 시드 {len(per_seed)}개 · 커뮤니티 {len(comm)}개 · 키워드 {len(uniq)}개 (시드 간 중복 제외)")
    return 0


def validate(prod, segs_in, comm):
    """product · segments 검증 → (errs, segs, member{정규화: 원문})."""
    errs = []
    for f in ("name", "brand", "category"):
        if not str(prod.get(f) or "").strip():
            errs.append(f"product.json · {f} 가 비었다")
    segs = segs_in.get("segments") if isinstance(segs_in, dict) else segs_in
    segs = segs or []
    if not (SEG_MIN <= len(segs) <= SEG_MAX):
        errs.append(f"세그먼트 {len(segs)}개 · {SEG_MIN}~{SEG_MAX}개여야 한다")
    member = {C.norm_kw(k): k for v in comm.values() for k in v}
    owner = {}
    for i, s in enumerate(segs, 1):
        tag = f"세그먼트 {i} ({s.get('name', '')})"
        for f in ("name", "short", "description", "fit"):
            if not str(s.get(f) or "").strip():
                errs.append(f"{tag} · {f} 가 비었다")
        kws = s.get("keywords") or []
        if not kws:
            errs.append(f"{tag} · keywords 가 비었다")
        kset = {C.norm_kw(k) for k in kws}
        for k in s.get("brand") or []:
            if C.norm_kw(k) not in kset:
                errs.append(f"{tag} · brand 의 '{k}' 가 keywords 에 없다")
        for k in kws:
            nk = C.norm_kw(k)
            if nk not in member:
                errs.append(f"{tag} · 커뮤니티에 없는 키워드 '{k}' · communities.md 의 글자 그대로 옮긴다")
            else:
                owner.setdefault(nk, set()).add(i)
    for nk, who in owner.items():
        if len(who) > 1:
            errs.append(f"'{member[nk]}' 가 세그먼트 {sorted(who)} 에 있다 · 한 키워드는 한 세그먼트에만")
    return errs, segs, member


def report_errs(errs):
    print("❌ 세그먼트 검증 실패 · segments.json 을 고치고 다시 돌리세요 (references/segment.md · Segment rules)", file=sys.stderr)
    for e in errs[:60]:
        print("  " + e, file=sys.stderr)
    if len(errs) > 60:
        print(f"  … 외 {len(errs) - 60}건", file=sys.stderr)
    return 3


def assigned(segs, member):
    """세그먼트별 배정 키워드(원문 · 중복 제거)."""
    out = []
    for s in segs:
        uniq, seen = [], set()
        for k in s["keywords"]:
            nk = C.norm_kw(k)
            if nk not in seen:
                seen.add(nk)
                uniq.append(member[nk])
        out.append(uniq)
    return out


KW_CHUNK = 1000


def cmd_plan(a):
    """세그먼트 검증 → 배정된 키워드만 keyword_info 파라미터로 (세그먼트를 정한 뒤 조회)."""
    prod = C.load_json(a.product)
    comm, _ = load_comms(a.cluster)
    errs, segs, member = validate(prod, C.load_json(a.segments), comm)
    if errs:
        return report_errs(errs)
    kws = list(dict.fromkeys(k for lst in assigned(segs, member) for k in lst))
    out = Path(a.out_dir)
    for old in out.glob("kw_params_*.json"):
        old.unlink()
    n = 0
    for i in range(0, len(kws), KW_CHUNK):
        n += 1
        (out / f"kw_params_{n}.json").write_text(
            json.dumps({"keywords": kws[i:i + KW_CHUNK], "gl": a.gl, "data_type": "all"}, ensure_ascii=False),
            encoding="utf-8")
    print(f"✓ 세그먼트 {len(segs)}개 검증 통과 · 배정 키워드 {len(kws)}/{len(member)} → keyword_info {n}회")
    for i in range(1, n + 1):
        print(f"  kw_params_{i}.json")
    return 0


def build_segments(a):
    """product · segments · cluster · keyword_info → (data, errs) · 키워드 레코드에 월별 검색량 mv 가 남아 있다
    (스킬 코드가 시즌 등에 쓴다 · data.json 에 쓸 때는 cmd_build 가 뺀다)."""
    prod = C.load_json(a.product)
    comm, _ = load_comms(a.cluster)
    seeds = load_seed_rows(a.seeds) or [{"type": "B", "keyword": prod.get("category", ""), "from": "", "quote": ""}]
    rows = C.load_keyword_rows(a.kw)
    errs, segs, member = validate(prod, C.load_json(a.segments), comm)
    if errs:
        return None, errs
    out_segs = []
    for s, uniq in zip(segs, assigned(segs, member)):
        recs = sorted((_rec(rows, k) for k in uniq), key=lambda r: -r["vol"])
        brand = {C.norm_kw(k) for k in (s.get("brand") or [])}
        for r in recs:
            if C.norm_kw(r["k"]) in brand:
                r["brand"] = True
        out_segs.append({
            "name": s["name"].strip(), "short": s["short"].strip(), "description": s["description"].strip(), "fit": s["fit"].strip(),
            "communities": [str(x) for x in (s.get("communities") or [])],
            "volume": sum(r["vol"] for r in recs), "n_kw": len(recs),
            "rep": [r["k"] for r in recs[:5]],
            "keywords": recs, "dropped": [],
        })
    out_segs.sort(key=lambda s: -s["volume"])
    for i, s in enumerate(out_segs, 1):
        s["id"] = i
    # 세그먼트끼리 겹치는 키워드는 한 번만 센다
    uniq_rec = {C.norm_kw(r["k"]): r for s in out_segs for r in s["keywords"]}
    data = {
        "meta": {
            "gl": a.gl, "lang": a.lang, "seeds": seeds,
            "collected": datetime.date.today().isoformat(),
            "n_communities": len(comm), "n_cluster_kw": len(member), "n_assigned": len(uniq_rec),
            "total_volume": sum(r["vol"] for r in uniq_rec.values()),
        },
        "product": {k: prod.get(k, "") for k in ("name", "brand", "category", "url", "feature", "marketing",
                                                  "brand_guideline")},
        "segments": out_segs,
    }
    return data, []


def write_data(out_dir, data):
    """data.json 쓰기 · 월별 검색량 mv 는 최근 12개월 m12 로 줄여 쓴다 (페이지 트렌드 그래프)."""
    for s in data["segments"]:
        for r in s["keywords"]:
            C.keep_m12(r)
    (Path(out_dir) / "data.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def cmd_build(a):
    data, errs = build_segments(a)
    if errs:
        return report_errs(errs)
    write_data(a.out_dir, data)
    m = data["meta"]
    print(f"✓ data.json · 세그먼트 {len(data['segments'])}개 · 배정 키워드 {m['n_assigned']}/{m['n_cluster_kw']}")
    for s in data["segments"]:
        print(f"  {s['id']:>2}. {s['name']} · 월 {C.fmt(s['volume'])} · 키워드 {s['n_kw']}")
    return 0


# ─────────────── 더 찾아보기 (Step 6 · 6-3 · 세그먼트를 고른 뒤) ───────────────

def _have(d):
    """어느 세그먼트에든 이미 있는 키워드 (뺀 키워드 포함 · 더 찾아보기에서 다시 후보로 올리지 않는다)."""
    return {C.norm_kw(k) for x in d["segments"] for k in [r["k"] for r in x["keywords"]] + (x.get("dropped") or [])}


def _intent_kws(raw):
    raw = C.unwrap_content_blocks(raw)
    rows = raw.get("data") if isinstance(raw, dict) else raw
    out = []
    for r in rows or []:
        k = r if isinstance(r, str) else (r.get("keyword") if isinstance(r, dict) else None)
        if k:
            out.append(str(k))
    return out


def _seg(d, sid):
    s = next((x for x in d["segments"] if x["id"] == sid), None)
    if not s:
        sys.exit(f"❌ 세그먼트 {sid} 없음")
    return s


def cmd_expand_plan(a):
    """Step 7a-2 · intent_finder 결과 → 어느 세그먼트에도 없는 키워드만 keyword_info 파라미터로."""
    d = C.load_json(a.data)
    s = _seg(d, a.seg)
    have = _have(d)
    new, seen = [], set()
    for k in _intent_kws(C.load_json(a.intent)):
        nk = C.norm_kw(k)
        if nk in have or nk in seen:
            continue
        seen.add(nk)
        new.append(k)
    if not new:
        print(f"· 세그먼트 {s['id']} · 새 키워드 없음 · keyword_info 생략 · 그대로 진행")
        return 4
    cand = Path(a.out).with_name(f"expand_{s['id']}_cand.json")
    if not a.review:
        cand.write_text(json.dumps({"segment": s["name"], "keywords": new}, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"· 세그먼트 {s['id']} · 새 키워드 후보 {len(new)}개 → {cand}")
        print(f"  세그먼트·제품에 맞는 것만 골라 expand_{s['id']}_review.json 을 쓰고 --review 로 다시 돌린다")
        for k in new:
            print("  " + k)
        return 5
    rv = C.load_json(a.review)
    norm_new = {C.norm_kw(k): k for k in new}
    keep = [k for k in rv.get("keep") or []]
    bad = [k for k in keep + list(rv.get("brand") or []) if C.norm_kw(k) not in norm_new]
    if bad:
        print("❌ 후보에 없는 키워드: " + ", ".join(bad) + " · 후보 목록의 글자 그대로 옮긴다", file=sys.stderr)
        return 3
    nb = [k for k in rv.get("brand") or [] if C.norm_kw(k) not in {C.norm_kw(x) for x in keep}]
    if nb:
        print("❌ brand 는 keep 안의 키워드만: " + ", ".join(nb), file=sys.stderr)
        return 3
    if not keep:
        print(f"· 세그먼트 {s['id']} · 맞는 새 키워드 없음 · keyword_info 생략 · 그대로 진행")
        return 4
    Path(a.out).write_text(json.dumps({"keywords": keep[:KW_CHUNK], "gl": d["meta"]["gl"], "data_type": "all"},
                                      ensure_ascii=False), encoding="utf-8")
    print(f"✓ 세그먼트 {s['id']} · 후보 {len(new)}개 중 {len(keep)}개 (타 브랜드 {len(rv.get('brand') or [])}) → {a.out} "
          f"(keyword_info 1회)")
    return 0


def cmd_expand(a):
    """Step 6 · 더 찾아보기 · 고른 세그먼트에 새 키워드를 더한다 (리뷰에서 남긴 것만 · 타 브랜드 표시) → data.json.
    스킬 고유 계산(검색광고의 인텐트 그룹 키워드 선정 등)은 그 뒤에 스킬 코드가 다시 돌린다."""
    d = C.load_json(a.data)
    s = _seg(d, a.seg)
    rows = C.load_keyword_rows(a.kw)
    rv = C.load_json(a.review) if a.review else {}
    keep = {C.norm_kw(k) for k in rv.get("keep") or []} or None
    brand = {C.norm_kw(k) for k in rv.get("brand") or []}
    have = _have(d)
    vol0 = s["volume"]
    added = []
    for nk, r in rows.items():
        if nk in have or (keep is not None and nk not in keep):
            continue
        r = C.keep_m12(dict(r))
        if nk in brand:
            r["brand"] = True
        added.append(r)
        have.add(nk)
    recs = sorted(s["keywords"] + added, key=lambda r: -r["vol"])
    s.update(keywords=recs, volume=sum(r["vol"] for r in recs), n_kw=len(recs), rep=[r["k"] for r in recs[:5]],
             expand={"seeds": a.seeds or [], "added": len(added), "volume_before": vol0})
    uniq = {C.norm_kw(r["k"]): r for x in d["segments"] for r in x["keywords"]}
    d["meta"].update(n_assigned=len(uniq), total_volume=sum(r["vol"] for r in uniq.values()))
    Path(a.data).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"✓ 세그먼트 {s['id']} · 키워드 {len(added)}개 추가 · 월 검색량 {C.fmt(vol0)} → {C.fmt(s['volume'])} · 키워드 {s['n_kw']} · data.json")
    return 0


TABLE_HEAD = {
    "kr": ("구글 월 검색량 합계 {v} (키워드 {n}개)", "대표 키워드", "검색 특징", "타겟 적합 이유"),
    "jp": ("Google 月間検索数の合計 {v}(キーワード {n} 件)", "代表キーワード", "検索の特徴", "ターゲット適合理由"),
    "us": ("Total Google monthly searches {v} ({n} keywords)", "Top keywords", "Search pattern", "Why it fits"),
}


def cmd_table(a):
    """Step 6 · 채팅에 보여 줄 세그먼트 목록 · 세그먼트마다 블록 (이름 / 검색량 합계 · 키워드 수 / 대표 키워드 3 / 검색 특징 / 적합 이유)."""
    d = json.loads(Path(a.data).read_text(encoding="utf-8"))
    h = TABLE_HEAD.get(d["meta"].get("lang"), TABLE_HEAD["kr"])
    one = lambda x: " ".join(str(x).split())  # noqa: E731
    out = []
    head = [x for x in (f"## {a.step}" if a.step else "", f"**{a.title}**" if a.title else "", a.line or "") if x]
    if head:   # 단계 머리 · 스킬이 넘긴 그대로 (보낼 글 전체를 코드가 만든다 · LLM 은 그대로 붙여 넣는다)
        out += head + ["", "---", ""]
    for s in d["segments"]:
        out += [f"**{s['id']}. {one(s['name'])}**",
                f"- {h[0].format(v=C.fmt(s['volume']), n=s['n_kw'])}",
                f"- {h[1]}: {one(', '.join(s['rep'][:3]))}",
                f"- {h[2]}: {one(s['description'])}",
                f"- {h[3]}: {one(s['fit'])}", ""]
    print("\n".join(out).rstrip())
    return 0


def add_build_args(b):
    b.add_argument("--product", required=True)
    b.add_argument("--segments", required=True)
    b.add_argument("--cluster", nargs="+", required=True)
    b.add_argument("--kw", nargs="+", required=True)
    b.add_argument("--gl", required=True, choices=("kr", "jp", "us"))
    b.add_argument("--lang", required=True, choices=("kr", "jp", "us"))
    b.add_argument("--seeds", required=True)
    b.add_argument("--out-dir", required=True)


def cmd_split(a):
    """Step 6 · 인텐트 그룹 나누기 (공용) · LLM 이 쓴 묶음 [{name, words, desc}] 로 고른 세그먼트 키워드를 나눈다.
    묶음마다 월 검색량 10 이상 · 다른 브랜드가 아닌 키워드가 3개 이상이어야 나눈다 (아니면 한 그룹).
    exit 0 나눌 수 있다 (--apply 면 data.json 의 segments[].groups · keywords[].g 에 기록) / 6 나누지 않는다 / 3 형식 오류.
    나눈 뒤의 일(검색광고 키워드 다시 고르기 · 배너 brief)은 스킬 코드가 한다."""
    d = C.load_json(a.data)
    s = next((x for x in d["segments"] if x["id"] == a.seg), None)
    if s is None:
        print(f"❌ 없는 세그먼트 번호 {a.seg}", file=sys.stderr)
        return 3
    gs = C.load_json(a.split).get("groups") or []
    if not 2 <= len(gs) <= 3:
        print(f"❌ 묶음은 2~3개 · 지금 {len(gs)}개", file=sys.stderr)
        return 3
    if any(not str(g.get("name") or "").strip() or not (g.get("words") or []) for g in gs):
        print("❌ 묶음마다 name 과 words 가 있어야 한다", file=sys.stderr)
        return 3
    who = C.assign_bundles(s["keywords"], gs)
    out = []
    for i, g in enumerate(gs):
        recs = sorted(who[i], key=lambda r: -r["vol"])
        out.append({"gid": GIDS[i], "name": str(g["name"]).strip(), "words": g["words"], "desc": str(g.get("desc") or "").strip(),
                    "n_kw": len(recs), "n_split": C.split_ok_count(recs), "volume": sum(r["vol"] for r in recs),
                    "rep": [r["k"] for r in recs[:5]], "_keys": [r["k"] for r in recs]})
        print(f"  {GIDS[i]}. {out[-1]['name']} · 키워드 {len(recs)} · 기준 충족 {out[-1]['n_split']} · 월 {C.fmt(out[-1]['volume'])} · 대표 {', '.join(out[-1]['rep'][:3])}")
    small = [g["name"] for g in out if g["n_split"] < C.SPLIT_MIN]
    if small:
        print(f"· 나누지 않는다 · 월 {C.SPLIT_VOL} 이상 · 타 브랜드 아닌 키워드가 {C.SPLIT_MIN}개 미만인 묶음: {', '.join(small)} · 한 그룹으로 진행")
        return 6
    if not a.apply:
        print(f"✓ 세그먼트 {s['id']} · {len(out)}개로 나눌 수 있다 · --apply 로 나눈다 (묻지 않는다)")
        return 0
    gid_of = {k: g["gid"] for g in out for k in g.pop("_keys")}
    for r in s["keywords"]:
        r["g"] = gid_of.get(r["k"])
    s["groups"] = out
    Path(a.data).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"✓ 세그먼트 {s['id']} · 인텐트 그룹 {len(out)}개로 나눔 · data.json")
    return 0


GIDS = "abc"


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("communities")
    c.add_argument("--cluster", nargs="+", required=True)
    c.add_argument("--seeds")
    c.add_argument("--out", required=True)
    c = sub.add_parser("plan")
    c.add_argument("--product", required=True)
    c.add_argument("--segments", required=True)
    c.add_argument("--cluster", nargs="+", required=True)
    c.add_argument("--gl", required=True, choices=("kr", "jp", "us"))
    c.add_argument("--out-dir", required=True)
    add_build_args(sub.add_parser("build"))
    c = sub.add_parser("table")
    c.add_argument("--data", required=True)
    c.add_argument("--step", help="단계 머리 (예: STEP 2 / 5 · 타겟 세그먼트) · 스킬 문서의 값")  # i18n-ok · CLI 도움말
    c.add_argument("--title", help="굵은 제목 (예: 타겟 세그먼트 발견)")  # i18n-ok · CLI 도움말
    c.add_argument("--line", help="제목 아래 한 줄 (스킬 문서의 고정 문장)")  # i18n-ok · CLI 도움말
    c = sub.add_parser("expand-plan")
    c.add_argument("--data", required=True)
    c.add_argument("--seg", required=True, type=int)
    c.add_argument("--intent", required=True)
    c.add_argument("--review")
    c.add_argument("--out", required=True)
    c = sub.add_parser("expand")
    c.add_argument("--data", required=True)
    c.add_argument("--seg", required=True, type=int)
    c.add_argument("--kw", nargs="+", required=True)
    c.add_argument("--review")
    c.add_argument("--seeds", nargs="*")
    c = sub.add_parser("split")
    c.add_argument("--data", required=True)
    c.add_argument("--seg", required=True, type=int)
    c.add_argument("--split", required=True)
    c.add_argument("--apply", action="store_true")
    a = p.parse_args()
    return {"communities": cmd_communities, "plan": cmd_plan, "build": cmd_build, "table": cmd_table,
            "expand-plan": cmd_expand_plan, "expand": cmd_expand, "split": cmd_split}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
