#!/usr/bin/env python3
"""concept_aggregate.py · 제품 컨셉 발굴 · 수치는 전부 여기서 계산한다.

LLM 은 해석(무엇을 뺄지, 어떻게 묶을지, 컨셉 문장, AI 개요 특징)만 JSON 으로 쓰고,
검색량·증감률·순위·개요 수는 이 스크립트가 원본 응답에서 계산한다.

하위 명령 (references/product-concept.md 의 단계 순서):
  collect   cluster_finder 파일들 → 수집 검색어 목록          (Step 2a)
  filter    LLM 의 제외 규칙 적용 → keyword_info 파라미터      (Step 2b)
  volumes   keyword_info 파일들 → 키워드별 구글 검색량         (Step 2c)
  groups    LLM 의 그룹 규칙 적용 → 그룹 지표·순위·상위 3개    (Step 3)
  concepts  LLM 의 컨셉 → 근거 검색어 검증·정렬                (Step 4)
  aio       ai_overview 파일 → 개요 본문 정리(되묻는 문장 제외) (Step 5a)
  aiocount  LLM 의 특징·장면 → 개요 수 세기·거르기            (Step 5b)

검색량은 구글(gg)만 쓴다. 네이버(nv)는 한국에만 있어 나라마다 기준이 달라진다.
표준 라이브러리만 쓴다.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from pathlib import Path

MAX_KW_PER_CALL = 1000          # keyword_info maxItems
FOLLOWUP = {                    # AI 개요가 사용자에게 되묻는 문장
    "kr": r"알려\s?주|말씀해\s?주|말씀해|알려\s?드릴|추천해\s?드릴\s?수",
    "jp": r"教えて|お知らせください|お聞かせ",
    "us": r"let me know|tell me|if you (?:can )?share|could you share",
}
SENT_SPLIT = r"(?<=[.!?다요。！？])\s+"


# ───────────────────────── 공통 ─────────────────────────
def load(path):
    obj = json.loads(Path(path).read_text(encoding="utf-8"))
    # MCP 콘텐츠 블록 래퍼 [{"type":"text","text":"<JSON>"}] 를 벗긴다
    if isinstance(obj, list) and obj and all(isinstance(b, dict) and b.get("type") == "text" for b in obj):
        try:
            obj = json.loads("".join(b.get("text") or "" for b in obj))
        except json.JSONDecodeError:
            pass
    return obj


def dump(obj, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def die(msg):
    print(f"❌ {msg}", file=sys.stderr)
    raise SystemExit(1)


def norm(k: str) -> str:
    return re.sub(r"\s+", " ", str(k).strip().lower())


def records(obj):
    """keyword_info / ai_overview 응답에서 레코드 배열을 꺼낸다."""
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict):
        for key in ("data", "items", "results"):
            if isinstance(obj.get(key), list):
                return obj[key]
    die("레코드 배열을 찾지 못했습니다 · 응답 원본 파일인지 확인하세요")


def growth(s12, p12):
    return None if not p12 else round((s12 / p12 - 1) * 100, 1)


# ───────────────────────── Step 2a collect ─────────────────────────
def cmd_collect(a):
    if len(a.clusters) != len(a.seeds):
        die("--clusters 와 --seeds 는 같은 순서·같은 개수여야 합니다")
    seen, keywords, per_seed = set(), [], {}
    for seed, path in zip(a.seeds, a.clusters):
        obj = load(path)
        if isinstance(obj, dict) and isinstance(obj.get("data"), dict):
            obj = obj["data"]
        if not isinstance(obj, dict) or "communities" not in obj:
            die(f"{path} · communities 가 없습니다 · data_type=communities 로 불렀는지 확인하세요")
        # 키는 있는데 비어 있으면(rels: null · communities: {}) 그 시드는 데이터가 없는 것이다 · 0개로 센다
        comm = obj.get("communities") or {}
        lists = comm.values() if isinstance(comm, dict) else comm
        got = 0
        for lst in lists:
            items = lst.get("keywords", []) if isinstance(lst, dict) else lst
            for k in items:
                k = k.get("keyword") if isinstance(k, dict) else k
                if not isinstance(k, str) or not k.strip():
                    continue
                got += 1
                n = norm(k)
                if n not in seen:
                    seen.add(n)
                    keywords.append(n)
        per_seed[seed] = got
    dump({"seeds": a.seeds, "n_coll": len(keywords), "per_seed": per_seed, "keywords": keywords}, a.out)
    txt = Path(a.out).with_suffix(".txt")
    txt.write_text(" | ".join(keywords), encoding="utf-8")
    print(f"✓ 수집 {len(keywords):,}개 (중복 제거) · 시드별 {per_seed}")
    if len(keywords) < 30:
        print(f"⚠ 검색어가 {len(keywords)}개뿐입니다 (30개 미만) · 시드를 스스로 넓히지 말고 사용자에게 묻고 멈추세요 (Step 1)")
    print(f"  → 검색어 전체를 읽으려면 {txt} 를 보세요 (Step 2b 제외 규칙 작성용)")
    return 0


# ───────────────────────── Step 2b filter ─────────────────────────
def cmd_filter(a):
    col = load(a.collect)
    rules = load(a.exclude)
    if not isinstance(rules, dict):
        die("제외 규칙은 {\"이유\": \"정규식\", ...} 형태여야 합니다")
    comp = []
    for label, rx in rules.items():
        rx = "|".join(rx) if isinstance(rx, list) else rx
        try:
            comp.append((label, re.compile(rx, re.I)))
        except re.error as e:
            die(f"제외 규칙 '{label}' 정규식 오류 · {e}")
    keep, removed = [], {label: [] for label, _ in comp}
    for k in col["keywords"]:
        for label, rx in comp:
            if rx.search(k):
                removed[label].append(k)
                break
        else:
            keep.append(k)
    if not keep:
        die("남은 검색어가 없습니다 · 제외 규칙이 너무 넓습니다")
    workdir = Path(a.out_dir)
    dump({"keep": keep, "removed": removed}, workdir / "lm_keep.json")
    for old in workdir.glob("kw_params_*.json"):
        old.unlink()
    chunks = [keep[i:i + MAX_KW_PER_CALL] for i in range(0, len(keep), MAX_KW_PER_CALL)]
    for i, ch in enumerate(chunks, 1):
        dump({"keywords": ch, "gl": a.gl, "data_type": "ads_info", "response_format": "download_url"},
             workdir / f"kw_params_{i}.json")
    print(f"✓ {col['n_coll']:,}개 → 남김 {len(keep):,}개 · 뺌 " +
          ", ".join(f"{k} {len(v)}" for k, v in removed.items()))
    print(f"  keyword_info 호출 {len(chunks)}회 · kw_params_1..{len(chunks)}.json")
    return 0


# ───────────────────────── Step 2c volumes ─────────────────────────
def cmd_volumes(a):
    keep = load(a.keep)["keep"]
    order = {k: i for i, k in enumerate(keep)}
    rows, ci = {}, {}
    for path in a.raw:
        for r in records(load(path)):
            k = norm(r.get("keyword", ""))
            if k not in order or k in rows:
                continue
            mv = sorted(r.get("monthly_volume") or [], key=lambda m: m["month"])
            # 구글만 · 한국은 gg/nv 로 나뉘어 오고, 한국 밖은 total 만 온다(= 구글) · ds_common.py 와 같은 규칙
            split = any(m.get("gg") is not None or m.get("nv") is not None for m in mv)
            rows[k] = {m["month"]: int((m.get("gg") if split else m.get("total")) or 0) for m in mv}
            ci[k] = (r.get("ads_metrics") or {}).get("competition_index")
    if not rows:
        die("검색량 레코드가 없습니다")
    months = sorted({m for v in rows.values() for m in v})
    # 아직 집계되지 않은 달(전체 검색량 0)은 끝에서 뺀다 · 월별 검색량은 지난달까지만 있다
    while months and sum(v.get(months[-1], 0) for v in rows.values()) == 0:
        print(f"· {months[-1]} 은 아직 집계되지 않아 뺌")
        months.pop()
    months = months[-48:]
    if len(months) < 24:
        die(f"월별 검색량이 {len(months)}개월뿐입니다 · 24개월 이상 필요")
    kv, by_series, dupes = {}, {}, []
    for k in sorted(rows, key=lambda k: order[k]):
        t = [rows[k].get(m, 0) for m in months]
        sig = tuple(t)
        if sum(t) > 0 and sig in by_series:       # 추이가 완전히 같은 검색어는 한 번만 센다
            dupes.append([k, by_series[sig]])
            continue
        by_series.setdefault(sig, k)
        s12, p12 = sum(t[-12:]), sum(t[-24:-12])
        kv[k] = {"t": t, "s12": s12, "p12": p12, "avg": round(s12 / 12), "g": growth(s12, p12), "ci": ci.get(k)}
    missing = [k for k in keep if k not in rows]
    allt = [sum(v["t"][i] for v in kv.values()) for i in range(len(months))]
    out = {"months": months, "last_month": months[-1], "n_use": len(kv), "zero": sum(1 for v in kv.values() if v["s12"] == 0),
           "dupes": dupes, "missing": missing, "all_avg": round(sum(allt[-12:]) / 12),
           "all_g": growth(sum(allt[-12:]), sum(allt[-24:-12])), "kv": kv}
    dump(out, a.out)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["keyword", "avg", "growth"])
    for k, v in sorted(kv.items(), key=lambda x: -x[1]["s12"]):
        w.writerow([k, v["avg"], "" if v["g"] is None else v["g"]])
    Path(a.out).with_suffix(".csv").write_text(buf.getvalue(), encoding="utf-8")
    print(f"✓ 검색량 {len(kv):,}개 · 구글 검색량 0: {out['zero']:,}개 · 같은 추이로 합침 {len(dupes)}개 · "
          f"응답 없음 {len(missing)}개 · 기준 월 {months[-1]}")
    print(f"  → 그룹 작성용 목록: {Path(a.out).with_suffix('.csv')}")
    return 0


# ───────────────────────── Step 3 groups ─────────────────────────
def cmd_groups(a):
    kvd = load(a.kv)
    kv = kvd["kv"]
    raw = load(a.raw_groups)
    raw = raw.get("groups", raw) if isinstance(raw, dict) else raw
    groups, warn = [], []
    for g in raw:
        gid, name = g.get("id"), g.get("name")
        if not gid or not name:
            die("그룹마다 id 와 name 이 필요합니다")
        try:
            rx = re.compile(g["pattern"], re.I) if g.get("pattern") else None
        except re.error as e:
            die(f"그룹 '{gid}' 정규식 오류 · {e}")
        ex = {norm(k) for k in g.get("exclude", [])}
        mem = [k for k in kv if rx and rx.search(k) and k not in ex]
        for k in g.get("include", []):
            k = norm(k)
            if k not in kv:
                warn.append(f"{gid}: '{k}' 은 조회한 검색어가 아니라 뺌")
            elif k not in mem and k not in ex:
                mem.append(k)
        if not mem:
            warn.append(f"{gid}: 묶인 검색어가 없어 그룹을 뺌")
            continue
        mem.sort(key=lambda k: -kv[k]["s12"])
        s12, p12 = sum(kv[k]["s12"] for k in mem), sum(kv[k]["p12"] for k in mem)
        groups.append({"id": gid, "name": name, "kws": mem, "n": len(mem), "s12": s12, "p12": p12,
                       "avg": round(s12 / 12), "g12": growth(s12, p12)})
    groups.sort(key=lambda g: -g["s12"])
    dropped = groups[a.max:]
    groups = groups[:a.max]
    if len(groups) < 4:
        die(f"그룹이 {len(groups)}개뿐입니다 · 4개 이상으로 다시 나누세요")
    for i, g in enumerate(groups, 1):
        g["rank"], g["sel"] = i, i <= a.top
    grouped = {k for g in groups for k in g["kws"]}
    ungrouped = sorted((k for k in kv if k not in grouped), key=lambda k: -kv[k]["s12"])
    dump({"groups": groups, "n_drop": len(dropped), "dropped": [g["name"] for g in dropped],
          "ungrouped_n": len(ungrouped), "warn": warn}, a.out)
    for w_ in warn:
        print("· " + w_)
    for g in groups:
        gs = "–" if g["g12"] is None else f"{g['g12']:+.1f}%"
        print(f"{g['rank']:>2} {'★' if g['sel'] else ' '} {g['id']:<10} 월 {g['avg']:>7,} · "
              f"{gs:>8} · {g['n']}개 · {g['name']}")
    if dropped:
        print(f"· 15개를 넘어 뺀 그룹: {', '.join(g['name'] for g in dropped)}")
    print("UNGROUPED 상위 40:", " | ".join(f"{k} {kv[k]['avg']}" for k in ungrouped[:40]))
    # 상위 그룹의 검색어 목록 (컨셉 작성용)
    lines = []
    for g in groups:
        if g["sel"]:
            lines.append(f"## {g['rank']}. {g['id']} · {g['name']}")
            lines += [f"{k},{kv[k]['avg']},{'' if kv[k]['g'] is None else kv[k]['g']}" for k in g["kws"]]
    Path(a.out).with_name("lm_top_groups.csv").write_text("\n".join(lines), encoding="utf-8")
    print(f"  → 상위 {a.top}개 그룹 검색어: {Path(a.out).with_name('lm_top_groups.csv')}")
    return 0


# ───────────────────────── Step 4 concepts ─────────────────────────
PH = re.compile(r"\{\{kw:([^}]+)\}\}")


def cmd_concepts(a):
    kv = load(a.kv)["kv"]
    gd = {g["id"]: g for g in load(a.groups)["groups"]}
    sel = [g["id"] for g in sorted(gd.values(), key=lambda g: g["rank"]) if g["sel"]]
    raw = load(a.raw)
    raw = raw.get("concepts", raw) if isinstance(raw, dict) else raw
    byid = {c.get("gid"): c for c in raw}
    if set(byid) != set(sel):
        die(f"컨셉은 상위 그룹 {sel} 마다 하나씩 있어야 합니다 · 받은 것 {list(byid)}")
    out = []
    for gid in sel:
        c, g = byid[gid], gd[gid]
        for f in ("line", "worry", "feat", "evidence_keywords", "aio_seeds"):
            if not c.get(f):
                die(f"{gid}: '{f}' 가 비어 있습니다")
        ev, bad = [], []
        for k in c["evidence_keywords"]:
            k = norm(k)
            (ev if k in g["kws"] else bad).append(k)
        if bad:
            print(f"· {gid}: 그룹에 없는 근거 검색어를 뺌 · {bad}")
        ev = sorted({k for k in ev if kv[k]["s12"] > 0}, key=lambda k: -kv[k]["s12"])
        if not ev:
            die(f"{gid}: 검색량이 있는 근거 검색어가 없습니다 · 컨셉 문장과 근거 검색어를 다시 고르세요")
        for k in PH.findall(c["feat"]):
            if norm(k) not in kv:
                die(f"{gid}: 검색 특징의 {{{{kw:{k}}}}} 는 조회한 검색어가 아닙니다")
        seeds = [norm(k) for k in c["aio_seeds"]]
        unknown = [k for k in seeds if k not in kv]
        if unknown:
            print(f"· {gid}: AI 개요 시드 중 수집하지 않은 검색어 · {unknown} (수집한 검색어에서 고르세요)")
        out.append({"gid": gid, "line": c["line"], "worry": c["worry"], "feat": c["feat"],
                    "ev": [[k, kv[k]["avg"]] for k in ev], "aio_seeds": seeds[:5]})
        print(f"✓ {gid} · 근거 검색어 {len(ev)}개 합계 월 {sum(kv[k]['avg'] for k in ev):,} · "
              f"상위: {', '.join(ev[:3])}")
    dump({"concepts": out}, a.out)
    return 0


# ───────────────────────── Step 5a aio ─────────────────────────
def _flat_text(o, acc):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("references", "snippet_links", "url", "link"):
                continue
            if k in ("snippet", "text", "title") and isinstance(v, str):
                acc.append(v)
            else:
                _flat_text(v, acc)
    elif isinstance(o, list):
        for v in o:
            _flat_text(v, acc)


def cmd_aio(a):
    fu = re.compile(FOLLOWUP[a.lang], re.I)
    ex = re.compile(a.exclude, re.I) if a.exclude else None
    items, seen = [], set()
    for path in a.raw:
        for x in records(load(path)):
            k = norm(x.get("keyword", ""))
            if not k or k in seen or (ex and ex.search(k)):
                continue
            seen.add(k)
            acc = []
            _flat_text(x.get("data"), acc)
            sents = [s for s in re.split(SENT_SPLIT, " ".join(acc)) if s.strip()]
            dropped = [s for s in sents if fu.search(s)]
            items.append({"keyword": k, "volume": x.get("volume"), "collected_at": str(x.get("collected_at", ""))[:10],
                          "text": " ".join(s for s in sents if not fu.search(s)), "followup_dropped": len(dropped)})
    dump({"gid": a.gid, "items": items}, a.out)
    txt = Path(a.out).with_suffix(".txt")
    txt.write_text("\n\n".join(f"### {i['keyword']} ({i['volume']})\n{i['text']}" for i in items), encoding="utf-8")
    print(f"✓ {a.gid} · AI 개요 {len(items)}개 · 되묻는 문장 {sum(i['followup_dropped'] for i in items)}개 제외")
    if len(items) < 5:
        print(f"⚠ 개요가 5개 미만입니다 · 시드를 더해 한 번 더 조회하고 --raw 에 두 파일을 함께 넣으세요")
    print(f"  → 본문: {txt}")
    return 0


# ───────────────────────── Step 5b aiocount ─────────────────────────
def cmd_aiocount(a):
    raw = load(a.raw)
    flats = dict(x.split("=", 1) for x in a.flat)
    out = {}
    for gid, path in flats.items():
        items = load(path)["items"]
        spec = raw.get(gid)
        if not spec:
            die(f"{gid}: AI 개요 특징이 없습니다")
        same = {}
        for i, grp in enumerate(spec.get("same_product", [])):
            for k in grp:
                same[norm(k)] = f"same{i}"

        def count(pattern):
            rx = re.compile(pattern, re.I)
            hit = [it["keyword"] for it in items if rx.search(it["text"])]
            return len({same.get(k, k) for k in hit}), hit

        def pick(lst, cap):
            scored = []
            for j, x in enumerate(lst):
                try:
                    n, hit = count(x["pattern"])
                except re.error as e:
                    die(f"{gid}: '{x.get('text')}' 정규식 오류 · {e}")
                scored.append((n, j, x["text"], hit))
            keep = sorted([s for s in scored if s[0] >= 2], key=lambda s: (-s[0], s[1]))[:cap]
            for n, _, t, hit in sorted(scored, key=lambda s: (-s[0], s[1])):
                mark = "✓" if any(t == k[2] for k in keep) else "✗"
                print(f"   {mark} {n} · {t}  ← {', '.join(hit[:6])}{' …' if len(hit) > 6 else ''}")
            return [s[2] for s in keep]

        print(f"■ {gid} · AI 개요 {len(items)}개")
        print("  제품 특징")
        pts = pick(spec.get("features", []), a.max_features)
        print("  사용 상황")
        scenes = pick(spec.get("scenes", []), 6)
        if len(pts) < 2:
            print(f"⚠ {gid}: 2개 이상 개요에 나온 특징이 {len(pts)}개뿐입니다")
        out[gid] = {"n": len(items), "pts": pts, "scenes": scenes,
                    "collected": sorted({i["collected_at"] for i in items if i["collected_at"]})}
    dump(out, a.out)
    print("  → ✗ 는 2개 미만이라 뺀 것 · ✓ 항목은 걸린 개요의 문맥이 정말 그 특징을 말하는지 .txt 에서 확인하세요")
    return 0


# ───────────────────────── Step 6c detail ─────────────────────────
def season_index(t, months):
    """달력 월별 검색 지수 · 12개월 묶음마다 (그 달 ÷ 묶음 평균) 을 구해 평균 낸다."""
    idx = {m: [] for m in range(1, 13)}
    n = len(t) // 12
    for w in range(n):
        seg, ms = t[len(t) - 12 * (w + 1): len(t) - 12 * w], months[len(t) - 12 * (w + 1): len(t) - 12 * w]
        mean = sum(seg) / 12
        if mean <= 0:
            continue
        for v, m in zip(seg, ms):
            idx[int(m[5:7])].append(v / mean)
    return [round(sum(v) / len(v), 2) if v else None for m, v in sorted(idx.items())], n


def cmd_detail(a):
    kvd = load(a.kv)
    kv, months = kvd["kv"], kvd["months"]
    gd = {g["id"]: g for g in load(a.groups)["groups"]}
    cons = {c["gid"]: c for c in load(a.concepts)["concepts"]}
    raw = load(a.raw)
    flats = dict(x.split("=", 1) for x in a.flat)
    out = {"_meta": {"min_base": a.min_base}}
    for gid, c in cons.items():
        g, spec = gd[gid], raw.get(gid) or {}
        # ① 늘어나는 검색어 · 작년 월평균이 기준 이상인 것만 (작은 수에서 튄 증감률을 막는다)
        rising = [k for k in g["kws"] if kv[k]["p12"] / 12 >= a.min_base and (kv[k]["g"] or 0) > 0]
        rising = sorted(rising, key=lambda k: -kv[k]["g"])[:a.rising]
        rising = [[k, round(kv[k]["p12"] / 12), kv[k]["avg"], kv[k]["g"]] for k in rising]
        # ② 세부 니즈 · 그룹 검색어 안에서 LLM 이 준 규칙으로 묶고 합계는 코드가 낸다
        needs, owner = [], {}
        for nd in spec.get("needs", []):
            rx = re.compile(nd["pattern"], re.I)
            ks = [k for k in g["kws"] if rx.search(k) and kv[k]["s12"] > 0]
            for k in ks:
                if k in owner:
                    print(f"⚠ {gid}: '{k}' 가 니즈 '{owner[k]}' 와 '{nd['name']}' 에 모두 걸립니다 · 한 니즈에만 들어가게 규칙을 고치세요")
                owner.setdefault(k, nd["name"])
            if ks:
                s12, p12 = sum(kv[k]["s12"] for k in ks), sum(kv[k]["p12"] for k in ks)
                needs.append({"name": nd["name"], "avg": round(s12 / 12), "g": growth(s12, p12),
                              "kws": [[k, kv[k]["avg"]] for k in ks[:4]], "n": len(ks)})
        needs.sort(key=lambda x: -x["avg"])
        # ③ 검색 시기 · 그룹 합계의 달력 월별 지수
        t = [sum(kv[k]["t"][i] for k in g["kws"]) for i in range(len(months))]
        sidx, years = season_index(t, months)
        peak = sorted([m for m in range(12) if sidx[m] is not None], key=lambda m: -sidx[m])[:2]
        # ④ 광고 경쟁도 · 근거 검색어의 검색량 가중 평균 (값이 있는 것만)
        evk = [k for k, _ in c["ev"] if kv[k].get("ci") is not None]
        w = sum(kv[k]["s12"] for k in evk)
        ci = round(sum(kv[k]["ci"] * kv[k]["s12"] for k in evk) / w) if w else None
        # ⑤ AI 개요에 나온 제품·브랜드 · 2개 이상 개요에 나온 것만
        items = load(flats[gid])["items"] if gid in flats else []
        prods = []
        for pr in spec.get("products", []):
            rx = re.compile(pr["pattern"], re.I)
            n = sum(1 for it in items if rx.search(it["text"]))
            if n >= 2:
                prods.append([pr["name"], n])
        prods.sort(key=lambda x: -x[1])
        out[gid] = {"rising": rising, "needs": needs[:3], "season": sidx, "years": years,
                    "peak": [p + 1 for p in peak], "ci": ci, "ci_n": len(evk), "products": prods[:6]}
        print(f"■ {gid}")
        print("  늘어나는 검색어:", "; ".join(f"{k} {b}→{v} ({gg:+.0f}%)" for k, b, v, gg in rising) or "없음")
        print("  세부 니즈:", "; ".join(f"{x['name']} 월 {x['avg']} ({x['n']}개)" for x in needs[:3]) or "없음")
        print(f"  많이 찾는 달: {[p + 1 for p in peak]} · 지수 {sidx} ({years}년)")
        print(f"  광고 경쟁도: {ci} (근거 검색어 {len(evk)}개)")
        print("  AI 개요 제품:", prods[:6])
    dump(out, a.out)
    return 0


def main():
    p = argparse.ArgumentParser(description="제품 컨셉 발굴 · 집계")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("collect"); s.add_argument("--clusters", nargs="+", required=True)
    s.add_argument("--seeds", nargs="+", required=True); s.add_argument("--out", required=True)

    s = sub.add_parser("filter"); s.add_argument("--collect", required=True)
    s.add_argument("--exclude", required=True); s.add_argument("--gl", required=True, choices=["kr", "jp", "us"])
    s.add_argument("--out-dir", required=True)

    s = sub.add_parser("volumes"); s.add_argument("--raw", nargs="+", required=True)
    s.add_argument("--keep", required=True); s.add_argument("--out", required=True)

    s = sub.add_parser("groups"); s.add_argument("--raw-groups", required=True)
    s.add_argument("--kv", required=True); s.add_argument("--out", required=True)
    s.add_argument("--top", type=int, default=3); s.add_argument("--max", type=int, default=15)

    s = sub.add_parser("concepts"); s.add_argument("--raw", required=True)
    s.add_argument("--groups", required=True); s.add_argument("--kv", required=True); s.add_argument("--out", required=True)

    s = sub.add_parser("aio"); s.add_argument("--gid", required=True); s.add_argument("--raw", nargs="+", required=True)
    s.add_argument("--lang", required=True, choices=["kr", "jp", "us"]); s.add_argument("--exclude")
    s.add_argument("--out", required=True)

    s = sub.add_parser("aiocount"); s.add_argument("--flat", nargs="+", required=True, help="gid=경로")
    s.add_argument("--raw", required=True); s.add_argument("--out", required=True)
    s.add_argument("--max-features", type=int, default=7)

    s = sub.add_parser("detail"); s.add_argument("--raw", required=True)
    s.add_argument("--groups", required=True); s.add_argument("--kv", required=True)
    s.add_argument("--concepts", required=True); s.add_argument("--flat", nargs="*", default=[], help="gid=경로")
    s.add_argument("--gl", required=True, choices=["kr", "jp", "us"]); s.add_argument("--out", required=True)
    s.add_argument("--min-base", type=float, default=10, help="늘어나는 검색어의 작년 월평균 최소값")
    s.add_argument("--rising", type=int, default=15)

    a = p.parse_args()
    if a.cmd == "detail":
        return cmd_detail(a)
    return {"collect": cmd_collect, "filter": cmd_filter, "volumes": cmd_volumes, "groups": cmd_groups,
            "concepts": cmd_concepts, "aio": cmd_aio, "aiocount": cmd_aiocount}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
