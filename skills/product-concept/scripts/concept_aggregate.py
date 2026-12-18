#!/usr/bin/env python3
"""concept_aggregate.py · 제품 컨셉 발굴 · 수치는 전부 여기서 계산한다.

LLM 은 해석(무엇을 뺄지, 어떻게 묶을지, 컨셉 문장, AI 개요 특징)만 JSON 으로 쓰고,
검색량·증감률·순위·개요 수는 이 스크립트가 원본 응답에서 계산한다.

하위 명령 (references/product-concept.md 의 단계 순서):
  collect   cluster_finder 파일들 → 수집 검색어 목록          (Step 2a)
  filter    LLM 의 제외 규칙 적용 → keyword_info 파라미터      (Step 2b)
  volumes   keyword_info 파일들 → 키워드별 구글 검색량         (Step 2c)
  reps      상황별 대표 검색어 → intent_finder 파라미터        (Step 4b)
  expand    intent_finder 결과에서 빠진 검색어를 더함          (Step 4b)
  groups    LLM 의 그룹 규칙 적용 → 그룹 지표·순위·고를 목록    (Step 4a·4c·4d)
  pickpage  상황을 고르는 페이지(HTML)                         (Step 4d)
  concepts  LLM 의 컨셉 → 근거 검색어 검증·정렬                (Step 4)
  aio       ai_overview 파일 → 개요 본문 정리(되묻는 문장 제외) (Step 5a)
  aiocount  LLM 의 특징·장면 → 개요 수 세기·거르기            (Step 5b)

검색량은 구글(gg)만 쓴다. 네이버(nv)는 한국에만 있어 나라마다 기준이 달라진다.
표준 라이브러리만 쓴다.
"""
from __future__ import annotations

import argparse
import csv
from html import escape
import io
import json
import re
import sys
from pathlib import Path

MAX_KW_PER_CALL = 1000          # keyword_info maxItems
MAX_REPS = 100                  # intent_finder maxItems
REC_MIN_AVG = 100               # 추천 · 빠르게 느는 상황의 최소 월평균 (작은 수에서 튄 증감률을 막는다)
REC_MAX_SHARE = 0.8             # 추천 · 한 검색어가 이 비율을 넘으면 일시적인 급증일 수 있어 추천에서 뺀다
FOLLOWUP = {                    # AI 개요가 사용자에게 되묻는 문장
    "kr": r"알려\s?주|말씀해\s?주|말씀해|알려\s?드릴|추천해\s?드릴\s?수",
    "jp": r"教えて|お知らせください|お聞かせ",
    "us": r"let me know|tell me|if you (?:can )?share|could you share",
}
SENT_SPLIT = r"(?<=[.!?다요。！？])\s+"


SKILL_DIR = Path(__file__).resolve().parents[1]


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
def apply_rules(keywords, rules):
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
    for k in keywords:
        for label, rx in comp:
            if rx.search(k):
                removed[label].append(k)
                break
        else:
            keep.append(k)
    return keep, removed


def cmd_filter(a):
    col = load(a.collect)
    keep, removed = apply_rules(col["keywords"], load(a.exclude))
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


# ───────────────────────── Step 4b reps · expand ─────────────────────────
def load_reps(path):
    raw = load(path)
    if not isinstance(raw, dict) or not raw:
        die("대표 검색어는 {\"<그룹 id>\": [\"검색어\", ...], ...} 형태여야 합니다")
    return {g: list(dict.fromkeys(norm(k) for k in ks if str(k).strip())) for g, ks in raw.items()}


def cmd_reps(a):
    reps = load_reps(a.reps)
    ids = [g["id"] for g in load(a.groups)["groups"]]
    miss = [g for g in ids if not reps.get(g)]
    if miss:   # 일부 상황만 넓히면 넓힌 상황만 커져 순위를 비교할 수 없다
        die(f"대표 검색어가 없는 상황 · {miss} · 모든 상황에 1~2개씩 있어야 순위를 같은 기준으로 비교할 수 있습니다")
    category = norm(load(a.collect)["seeds"][0])   # 시드 1 = 카테고리 이름 · 나머지 시드는 상황이 담길 수 있다 (보온 텀블러)
    flat = list(dict.fromkeys(k for ks in reps.values() for k in ks))
    broad = [k for k in flat if k == category]
    if broad:
        die(f"카테고리 이름만 있는 대표 검색어 · {broad} · 상황을 나타내는 말이 들어가야 합니다")
    if len(flat) > MAX_REPS:
        die(f"대표 검색어가 {len(flat)}개입니다 · {MAX_REPS}개까지 · 상황마다 1~2개로 줄이세요")
    dump({"keywords": flat, "gl": a.gl, "limit": 3000, "volume_threshold": 10,
          "sort": "volume_avg", "order": "desc", "response_format": "download_url"}, a.out)
    print(f"✓ 대표 검색어 {len(flat)}개 · 상황 {len(ids)}개 · intent_finder 호출 1회 · {a.out}")
    return 0


def spread(cands, reps, cap):
    """cap 을 넘으면 검색량순으로 자르지 않고 상황마다 돌아가며 담는다 · cands 는 검색량순."""
    if len(cands) <= cap:
        return cands
    words = {g: [k.split() for k in ks] for g, ks in reps.items()}
    queues = {g: [] for g in reps}
    rest = []
    for k in cands:
        g = next((g for g, ws in words.items() if any(all(w in k for w in ww) for ww in ws)), None)
        (queues[g] if g else rest).append(k)
    picked = []
    while len(picked) < cap and any(queues.values()):
        for q in queues.values():
            if q and len(picked) < cap:
                picked.append(q.pop(0))
    chosen = set(picked + rest[:cap - len(picked)])
    return [k for k in cands if k in chosen]


def cmd_expand(a):
    W = Path(a.workdir)
    # 다시 돌려도 같은 결과가 나오게 첫 수집본을 따로 두고 늘 거기서 시작한다
    first = W / "lm_collect_first.json"
    if not first.exists():
        dump(load(W / "lm_collect.json"), first)
    col, reps = load(first), load_reps(a.reps)
    have = set(col["keywords"])
    found = list(dict.fromkeys(norm(k.get("keyword", "") if isinstance(k, dict) else k) for k in records(load(a.intent))))
    new = [k for k in found if k and k not in have]
    rules = load(a.exclude)
    keep1, rem1 = apply_rules(col["keywords"], rules)
    cand, rem2 = apply_rules(new, rules)
    added = spread(cand, reps, MAX_KW_PER_CALL)
    removed = {k: rem1[k] + rem2[k] for k in rem1}
    dump({**col, "n_coll": len(have) + len(new), "keywords": col["keywords"] + new}, W / "lm_collect.json")
    dump({"keep": keep1 + added, "removed": removed, "added": added, "cut": len(cand) - len(added)}, W / "lm_keep.json")
    (W / "lm_expand.txt").write_text(" | ".join(added), encoding="utf-8")
    params = W / "kw_params_expand.json"
    params.unlink(missing_ok=True)
    print(f"✓ 찾은 검색어 {len(found):,}개 · 이미 있던 것 {len(found) - len(new):,}개 · 규칙으로 뺀 것 "
          f"{len(new) - len(cand):,}개 · 더한 것 {len(added):,}개")
    if len(cand) > len(added):
        print(f"· {MAX_KW_PER_CALL:,}개를 넘어 상황마다 골고루 담음 · 못 담은 것 {len(cand) - len(added):,}개")
    if not added:
        print("· 더할 검색어가 없습니다 · keyword_info 를 부르지 말고 Step 4c 로 가세요")
        return 0
    dump({"keywords": added, "gl": a.gl, "data_type": "ads_info", "response_format": "download_url"}, params)
    print(f"  → {W / 'lm_expand.txt'} 를 읽고 브랜드·무관 검색어가 남았으면 lm_exclude.json 을 고쳐 다시 돌리세요 · 그다음 {params.name} 로 keyword_info 1회")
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
def top_queries(kws, kv, n=5):
    """검색량이 큰 검색어 n개 · 띄어쓰기나 낱말 순서만 다른 것은 하나로 본다 (「텀블러 세척」=「세척 텀블러」)."""
    out, seen = [], set()
    for k in sorted(kws, key=lambda k: -kv[k]["s12"]):
        key = "".join(sorted(k.replace(" ", "")))
        if kv[k]["s12"] > 0 and key not in seen:
            seen.add(key)
            out.append(k)
    return out[:n]


def cmd_pickpage(a):
    """상황을 고르는 페이지 · 수치는 lm_groups.json 것을 그대로 옮긴다 (추천 ★ · 가장 빠르게 느는 ▲ 3개는 리포트와 같은 기준)."""
    gdat, kvd = load(a.groups), load(a.kv)
    kv, L = kvd["kv"], load(SKILL_DIR / "labels" / f"product-concept.{a.lang}.json")
    # 한국어 조사 · 카테고리 이름의 마지막 글자에 받침이 있으면 「을」, 없으면 「를」 (한글이 아니면 「를」)
    last = a.category.strip()[-1:]
    josa = "을" if "가" <= last <= "힣" and (ord(last) - 0xAC00) % 28 else "를"
    L = {k: v.replace("{을를}", josa) if isinstance(v, str) else v for k, v in L.items()}
    fast = {g["id"] for g in sorted((g for g in gdat["groups"] if g["avg"] >= REC_MIN_AVG and (g["g12"] or 0) > 0),
                                    key=lambda g: -g["g12"])[:3]}
    groups = [{"rank": g["rank"], "id": g["id"], "name": g["name"], "avg": g["avg"], "g12": g["g12"],
               "rec": g["rec"], "fast": g["id"] in fast, "qs": top_queries(g["kws"], kv),
               "kws": [[k, kv[k]["avg"]] for k in g["kws"] if kv[k]["s12"] > 0],
               "t": [sum(v) for v in zip(*(kv[k]["t"][-24:] for k in g["kws"]))]} for g in gdat["groups"]]
    D = {"category": a.category, "country": L["countries"][a.gl], "month": kvd["last_month"], "top": a.top, "groups": groups}
    html = (SKILL_DIR / "scripts" / "templates" / "product-concept-pick.html").read_text(encoding="utf-8")
    for k, v in {"{{HTML_LANG}}": L["html_lang"], "{{TITLE}}": L["pick_title"].format(category=a.category),
                 "{{FONT_URL}}": L["font_url"], "{{FONT_FAMILY}}": L["font_family"],
                 "{{SEARCH}}": L["pick_search"].format(category=a.category, top=a.top)}.items():
        html = html.replace(k, v if k in ("{{FONT_URL}}", "{{FONT_FAMILY}}") else escape(v))
    js = lambda o: json.dumps(o, ensure_ascii=False).replace("</", "<\\/")
    html = html.replace("/*__DATA__*/null", js(D)).replace("/*__LABELS__*/null", js({k: v for k, v in L.items() if k.startswith(("pick_", "th_", "k_g"))}))
    Path(a.out).write_text(html, encoding="utf-8")
    print(f"✓ {a.out} · 상황 {len(groups)}개 · 추천 {[g['rank'] for g in groups if g['rec']]}")
    return 0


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
    dropped = []
    if not a.first:   # 1차 묶음(--first)은 검색어를 채우기 전이라 작은 상황과 0인 상황도 남긴다
        zero = [g for g in groups if not g["avg"]]
        warn += [f"{g['id']}: 검색량이 없어 목록에서 뺌 · {g['name']}" for g in zero]
        groups = [g for g in groups if g["avg"]]
        dropped, groups = groups[a.max:], groups[:a.max]
    if len(groups) < 4:
        die(f"그룹이 {len(groups)}개뿐입니다 · 4개 이상으로 다시 나누세요")
    for i, g in enumerate(groups, 1):
        g["rank"] = i
        g["share"] = round(kv[g["kws"][0]]["s12"] / g["s12"], 2) if g["s12"] else None
    # 추천 = 검색량 상위 2개 + 나머지 중 가장 빠르게 느는 상황 1개 (없으면 검색량 다음 순위)
    rec, rest = groups[:a.top - 1], groups[a.top - 1:]
    fast = [g for g in rest if (g["g12"] or 0) > 0 and g["avg"] >= REC_MIN_AVG and (g["share"] or 1) <= REC_MAX_SHARE]
    rec = [g["id"] for g in rec + [max(fast, key=lambda g: g["g12"]) if fast else rest[0]]]
    pick = rec
    if a.pick:
        ids, ranks = {g["id"] for g in groups}, {str(g["rank"]): g["id"] for g in groups}
        pick = [ranks.get(x, x) for x in (s.strip() for s in a.pick.split(",")) if x]
        bad = [x for x in pick if x not in ids]
        if bad:
            die(f"목록에 없는 상황 · {bad} · 번호나 id 로 고르세요")
        pick = list(dict.fromkeys(pick))
        if not 1 <= len(pick) <= a.top:
            die(f"상황은 1~{a.top}개여야 합니다 · 받은 것 {pick}")
    for g in groups:
        g["rec"], g["sel"] = g["id"] in rec, g["id"] in pick
    grouped = {k for g in groups for k in g["kws"]}
    ungrouped = sorted((k for k in kv if k not in grouped), key=lambda k: -kv[k]["s12"])
    dump({"groups": groups, "n_drop": len(dropped), "dropped": [g["name"] for g in dropped],
          "ungrouped_n": len(ungrouped), "warn": warn, "picked": bool(a.pick)}, a.out)
    for w_ in warn:
        print("· " + w_)
    for g in groups:
        gs = "–" if g["g12"] is None else f"{g['g12']:+.1f}%"
        print(f"{g['rank']:>2} {'★' if g['sel'] else ' '} {g['id']:<10} 월 {g['avg']:>7,} · "
              f"{gs:>8} · {g['n']}개 · {g['name']}")
    if not a.pick:
        # 사용자에게 보여줄 목록 · 수치를 옮겨 적다 틀리지 않게 코드가 만든다 (★ 추천 · ▲ 가장 빠르게 느는 추천)
        rows = []
        for g in groups:
            gs = "–" if g["g12"] is None else f"{g['g12']:+.0f}%".replace("-", "−")
            up = " ▲" if g["rec"] and fast and g["id"] == rec[-1] else ""
            rows.append(f"{g['rank']}. {'★ ' if g['rec'] else ''}{g['name']} · {g['avg']:,} · {gs}{up}")
            rows.append("    - " + " · ".join(top_queries(g["kws"], kv)))
        Path(a.out).with_name("lm_choices.txt").write_text("\n".join(rows), encoding="utf-8")
        for g in groups:
            if (g["share"] or 0) > REC_MAX_SHARE and g["n"] > 1:
                print(f"· {g['id']}: 검색량의 {g['share']:.0%} 가 '{g['kws'][0]}' 하나에서 나옴")
        print(f"  → 사용자에게 보여줄 목록: {Path(a.out).with_name('lm_choices.txt')}")
    if dropped:
        print(f"· {a.max}개를 넘어 뺀 그룹: {', '.join(g['name'] for g in dropped)}")
    print("UNGROUPED 상위 40:", " | ".join(f"{k} {kv[k]['avg']}" for k in ungrouped[:40]))
    # 고른 그룹의 검색어 목록 (컨셉 작성용)
    lines = []
    for g in groups:
        if g["sel"]:
            lines.append(f"## {g['rank']}. {g['id']} · {g['name']}")
            lines += [f"{k},{kv[k]['avg']},{'' if kv[k]['g'] is None else kv[k]['g']}" for k in g["kws"]]
    Path(a.out).with_name("lm_top_groups.csv").write_text("\n".join(lines), encoding="utf-8")
    print(f"  → {'고른' if a.pick else '추천'} {len(pick)}개 그룹 검색어: {Path(a.out).with_name('lm_top_groups.csv')}")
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
        die(f"컨셉은 고른 그룹 {sel} 마다 하나씩 있어야 합니다 · 받은 것 {list(byid)}")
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


def _refs(o, acc, key="references", name="title"):
    """인용 출처 · 제목과 주소만 (같은 주소는 한 번)."""
    if isinstance(o, dict):
        for k, v in o.items():
            if k == key and isinstance(v, list):
                for r in v:
                    u, t = str(r.get("url") or ""), str(r.get(name) or "").strip()
                    if u.startswith(("http://", "https://")) and t and u not in [x[1] for x in acc]:
                        acc.append([t, u])
            else:
                _refs(v, acc, key, name)
    elif isinstance(o, list):
        for v in o:
            _refs(v, acc, key, name)


def find_hits(rx, items, same):
    """걸린 개요 목록 · 같은 제품을 말한 개요는 하나로 묶는다 (화면의 개수와 줄 수가 같아진다).
    {"k": 대표 검색어, "also": [묶인 검색어], "m": [본문에서 걸린 표현], "l": 그 표현이 나온 줄 번호}"""
    hits, at = [], {}
    for it in items:
        if not rx.search(it["text"]):
            continue
        k = it["keyword"]
        gk = same.get(k, k)
        if gk in at:
            hits[at[gk]]["also"].append(k)
            continue
        # 되묻는 문장이 없는 줄을 먼저 본다
        lines = it.get("lines", [])
        order = sorted(range(len(lines)), key=lambda i: (i in it.get("ask", []), i))
        line = next((i for i in order if rx.search(lines[i])), None)
        m = []
        for s in lines:
            for x in rx.finditer(s):
                if x.group(0).strip() and x.group(0) not in m:
                    m.append(x.group(0))
        if line is None:
            print(f"⚠ '{k}' 개요에서 '{rx.pattern[:30]}' 가 한 줄 안에 있지 않아 강조하지 못합니다")
        at[gk] = len(hits)
        hits.append({"k": k, "also": [], "m": m, "l": line})
    return hits


def same_map(spec):
    return {norm(k): f"same{i}" for i, grp in enumerate(spec.get("same_product", [])) for k in grp}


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
            refs = []
            _refs(x.get("data"), refs)
            if not refs:                        # 출처 목록이 없는 개요는 본문에 걸린 링크를 쓴다
                _refs(x.get("data"), refs, "snippet_links", "text")
            lines = [s.strip() for s in acc if s.strip()]
            items.append({"keyword": k, "volume": x.get("volume"), "collected_at": str(x.get("collected_at", ""))[:10],
                          "text": " ".join(s for s in sents if not fu.search(s)), "followup_dropped": len(dropped),
                          "lines": lines, "ask": [i for i, s in enumerate(lines) if fu.search(s)], "refs": refs})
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
        if items and "lines" not in items[0]:
            die(f"{gid}: 본문 줄 정보가 없는 예전 파일입니다 · aio 를 다시 돌리세요")
        same = same_map(spec)

        def count(pattern):
            hits = find_hits(re.compile(pattern, re.I), items, same)
            return len(hits), hits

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
                ks = [h["k"] for h in hit]
                print(f"   {mark} {n} · {t}  ← {', '.join(ks[:6])}{' …' if len(ks) > 6 else ''}")
            return [{"t": s[2], "hits": s[3]} for s in keep]

        print(f"■ {gid} · AI 개요 {len(items)}개")
        print("  제품 특징")
        pts = pick(spec.get("features", []), a.max_features)
        print("  사용 상황")
        scenes = pick(spec.get("scenes", []), 6)
        if len(pts) < 2:
            print(f"⚠ {gid}: 2개 이상 개요에 나온 특징이 {len(pts)}개뿐입니다")
        out[gid] = {"n": len(items), "pts": pts, "scenes": scenes, "same_product": spec.get("same_product", []),
                    "items": {i["keyword"]: {"lines": i["lines"], "refs": i["refs"]} for i in items},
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
    aio = load(a.aio)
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
        prods, same = [], same_map(aio.get(gid) or {})
        for pr in spec.get("products", []):
            hits = find_hits(re.compile(pr["pattern"], re.I), items, same)
            if len(hits) >= 2:
                prods.append({"t": pr["name"], "hits": hits})
        prods.sort(key=lambda x: -len(x["hits"]))
        out[gid] = {"rising": rising, "needs": needs[:3], "season": sidx, "years": years,
                    "peak": [p + 1 for p in peak], "ci": ci, "ci_n": len(evk), "products": prods[:6]}
        print(f"■ {gid}")
        print("  늘어나는 검색어:", "; ".join(f"{k} {b}→{v} ({gg:+.0f}%)" for k, b, v, gg in rising) or "없음")
        print("  세부 니즈:", "; ".join(f"{x['name']} 월 {x['avg']} ({x['n']}개)" for x in needs[:3]) or "없음")
        print(f"  많이 찾는 달: {[p + 1 for p in peak]} · 지수 {sidx} ({years}년)")
        print(f"  광고 경쟁도: {ci} (근거 검색어 {len(evk)}개)")
        print("  AI 개요 제품:", ", ".join(f"{x['t']} {len(x['hits'])}" for x in prods[:6]) or "없음")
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
    s.add_argument("--top", type=int, default=3); s.add_argument("--max", type=int, default=20)
    s.add_argument("--first", action="store_true", help="1차 묶음 · 개수를 자르지 않고 검색량 0인 상황도 남긴다")
    s.add_argument("--pick", help="사용자가 고른 상황 1~3개 · 번호나 id 를 쉼표로")

    s = sub.add_parser("pickpage"); s.add_argument("--groups", required=True); s.add_argument("--kv", required=True)
    s.add_argument("--category", required=True); s.add_argument("--gl", required=True, choices=["kr", "jp", "us"])
    s.add_argument("--lang", required=True, choices=["kr", "jp", "us"]); s.add_argument("--out", required=True)
    s.add_argument("--top", type=int, default=3)

    s = sub.add_parser("reps"); s.add_argument("--reps", required=True); s.add_argument("--groups", required=True)
    s.add_argument("--collect", required=True); s.add_argument("--out", required=True)
    s.add_argument("--gl", required=True, choices=["kr", "jp", "us"])

    s = sub.add_parser("expand"); s.add_argument("--intent", required=True); s.add_argument("--reps", required=True)
    s.add_argument("--exclude", required=True); s.add_argument("--workdir", required=True)
    s.add_argument("--gl", required=True, choices=["kr", "jp", "us"])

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
    s.add_argument("--aio", required=True, help="lm_aio.json · 같은 제품을 말한 개요 묶음을 함께 쓴다")
    s.add_argument("--gl", required=True, choices=["kr", "jp", "us"]); s.add_argument("--out", required=True)
    s.add_argument("--min-base", type=float, default=10, help="늘어나는 검색어의 작년 월평균 최소값")
    s.add_argument("--rising", type=int, default=15)

    a = p.parse_args()
    if a.cmd == "detail":
        return cmd_detail(a)
    return {"collect": cmd_collect, "filter": cmd_filter, "volumes": cmd_volumes, "groups": cmd_groups,
            "reps": cmd_reps, "expand": cmd_expand, "pickpage": cmd_pickpage,
            "concepts": cmd_concepts, "aio": cmd_aio, "aiocount": cmd_aiocount}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
