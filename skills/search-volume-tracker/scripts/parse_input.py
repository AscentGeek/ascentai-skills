#!/usr/bin/env python3
"""입력 해석 — 키워드 목록을 정리하고 1,000개씩 나누고 조회 견적을 낸다 (SKILL.md STEP 1).

받는 입력:
  --text "귤, 감귤"           문장 속 나열·붙여넣기 (쉼표·줄바꿈·탭·/·· 로 나눔)
  --file list.csv|.txt|.xlsx|.json  목록 파일. 키워드 열·그룹 열은 아래 «열 판단»으로 정한다
  --col 2 | --col 검색어            키워드 열(1부터 · 또는 머리줄 이름). 없으면 머리줄 이름으로 찾고, 없으면 첫 열
  --group-col 3 | --group-col 분류  그룹 열을 직접 지정(선택). --no-group 이면 그룹을 읽지 않는다
  --groups '{"붕어빵류": {"kind": "same", "members": [...]}}'   그룹(선택). kind: same=같은 대상의 다른 이름, distinct=서로 다른 검색

열 판단 (v0.2.0 — 둘째 열을 무조건 그룹으로 읽던 버그 수정):
  - 첫 줄에 키워드 머리 이름(keyword·키워드·검색어·키워드명·query·쿼리 등)이 있으면 머리줄로 보고 그 열을 키워드 열로 쓴다
  - 그룹 열은 머리 이름이 그룹류(group·그룹·분류·카테고리·묶음·태그·광고주 등)일 때만 읽는다. «검색량»·«비고» 같은 열은 그룹이 아니다
  - 머리줄이 없으면 둘째 열을 그룹으로 보는 것은 값이 전부 숫자가 아니고 같은 값이 되풀이될 때뿐이다(묶음 태그 모양)
  - 숫자 열(검색량 등)·되풀이 없는 글(비고 등)·애매한 경우는 그룹 없음으로 하고 안내를 찍는다 → 그룹이면 --group-col로 지정

정리 규칙:
  - 앞뒤 공백 제거, 연속 공백 하나로, 영문은 소문자 (NFKC)
  - 완전히 같은 문자열만 중복으로 지운다. 띄어쓰기만 다른 것(호떡믹스·호떡 믹스)은 둘 다 요청한다
    — 응답이 한 행으로 돌려주면 build_table.py가 한 번만 센다
  - 1,000개씩 나눈다(keyword_info 1회 상한)

견적(MCP 기준, 2026-12-23 실측): 호출 수 = ⌈키워드 수 ÷ 1,000⌉, 크레딧 ≈ 2 × 호출 수.
  키워드 수와 무관했다(3개·14개·1,000개 모두 2). 첫 응답의 cost_detail로 다시 확인한다.

    python3 parse_input.py --text "귤, 감귤" --gl kr -o request.json
    python3 parse_input.py --file watchlist.csv --gl kr --demography -o request.json
"""
import argparse, csv, json, math, pathlib, re, sys, unicodedata
from datetime import date

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

BATCH = 1000
MCP_COST_PER_CALL = 2      # [실제 데이터] 2026-12-23 MCP 실측 — 환경마다 첫 응답 cost_detail로 확인
SPLIT = re.compile(r"[,\n\t/·、;]+")


def norm(kw):
    s = unicodedata.normalize("NFKC", str(kw)).strip().strip("\"'“”‘’`")
    s = re.sub(r"\s+", " ", s)
    return s.lower()


def read_rows(path):
    p = pathlib.Path(path)
    suf = p.suffix.lower()
    if suf == ".xlsx":
        from xlsx_lite import read_xlsx
        try:   # 이 스킬이 만든 table.xlsx 를 다시 넣으면 첫 시트(«요약»)가 아니라 «장표용»(요청 키워드 열)을 읽는다
            return read_xlsx(p, sheet="장표용")
        except KeyError:
            return read_xlsx(p)
    if suf == ".json":
        o = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(o, dict):
            o = o.get("keywords") or (o.get("request_detail") or {}).get("keywords") or []
        return [[k] if isinstance(k, str) else [k.get("keyword", ""), k.get("group", "")] for k in o]
    text = p.read_text(encoding="utf-8-sig")
    if suf in (".csv", ".tsv"):
        return list(csv.reader(text.splitlines(), delimiter="\t" if suf == ".tsv" else ","))
    return [[ln] for ln in text.splitlines()]


KEYWORD_HEADERS = {"keyword", "keywords", "키워드", "검색어", "키워드명", "검색 키워드", "검색키워드", "query", "쿼리",
                   "kw", "term", "search term", "キーワード", "検索キーワード"}
GROUP_HEADERS = {"group", "groups", "그룹", "분류", "카테고리", "category", "묶음", "태그", "tag", "구분", "광고주", "브랜드",
                 "brand", "グループ", "分類", "カテゴリ"}
NUMERIC = re.compile(r"^[+-]?[\d,]*\.?\d+%?$")


def is_num(v):
    return bool(NUMERIC.match(str(v).strip().replace(" ", ""))) if str(v).strip() else False


def pick_columns(rows, col=None, group_col=None, no_group=False):
    """(데이터 행, 키워드 열 번호, 그룹 열 번호 또는 None, 안내 목록). 열 번호는 0부터."""
    notes = []
    head = [norm(c) for c in rows[0]] if rows else []
    has_header = any(h in KEYWORD_HEADERS for h in head) or any(h in GROUP_HEADERS for h in head)

    def resolve(spec, what):
        if spec is None:
            return None
        s = str(spec).strip()
        if s.isdigit():
            return int(s) - 1
        if norm(s) in head:
            return head.index(norm(s))
        sys.exit(f"{what} '{spec}'를 머리줄에서 찾지 못했다 — 머리줄: {rows[0] if rows else []}")
    kc = resolve(col, "키워드 열")
    if kc is None:
        kc = next((i for i, h in enumerate(head) if h in KEYWORD_HEADERS), 0)
    data = rows[1:] if has_header else rows
    gc = None if no_group else resolve(group_col, "그룹 열")
    if gc is None and not no_group and group_col is None:
        if has_header:
            gc = next((i for i, h in enumerate(head) if h in GROUP_HEADERS and i != kc), None)
            others = [rows[0][i] for i in range(len(head)) if i not in (kc, gc) and str(rows[0][i]).strip()]
            if others:
                notes.append(f"그룹으로 읽지 않은 열: {', '.join(map(str, others))} — 그룹이면 --group-col <이름>")
        else:
            cand = 1 if kc == 0 else 0
            vals = [str(r[cand]).strip() for r in data if len(r) > cand and str(r[cand]).strip()]
            if vals:
                numeric = sum(is_num(v) for v in vals)
                repeats = len(set(vals)) < len(vals)
                if numeric == 0 and repeats:
                    gc = cand
                    notes.append(f"{cand + 1}번째 열을 그룹으로 읽었다(숫자 아님 · 같은 값 되풀이). 아니면 --no-group")
                elif numeric:
                    notes.append(f"{cand + 1}번째 열은 숫자({numeric}/{len(vals)}칸)라 그룹으로 읽지 않았다(검색량·순위 등으로 봄)")
                else:
                    notes.append(f"{cand + 1}번째 열은 그룹인지 애매해(값이 되풀이되지 않음) 그룹 없음으로 했다 — 그룹이면 --group-col {cand + 1}")
    return data, kc, gc, notes


def build(keywords_raw, groups_in=None, gl="kr", demography=False, period=None, today=None):
    seen, kws, dropped, changed = set(), [], [], []
    for raw, grp in keywords_raw:
        k = norm(raw)
        if not k:
            continue
        if k != str(raw).strip():
            changed.append([str(raw), k])
        if k in seen:
            dropped.append(k); continue
        seen.add(k); kws.append((k, grp))
    groups, kinds = {}, {}
    for k, g in kws:
        if g:
            groups[k] = g; kinds.setdefault(g, "distinct")
    for g, spec in (groups_in or {}).items():
        members = spec.get("members", []) if isinstance(spec, dict) else spec
        kinds[g] = (spec.get("kind") if isinstance(spec, dict) else None) or kinds.get(g, "distinct")
        for m in members:
            m = norm(m)
            if m in seen:
                groups[m] = g
    words = [k for k, _ in kws]
    batches = [words[i:i + BATCH] for i in range(0, len(words), BATCH)]
    calls = len(batches)
    return {
        "schema": "lm-search-volume-tracker/request/v1",
        "made_at": (today or date.today().isoformat()),
        "gl": gl,
        "data_type": "all" if demography else "ads_info",
        "keywords": words,
        "groups": groups,
        "group_kinds": kinds,
        "period": period or {},
        "batches": batches,
        "estimate": {
            "keywords": len(words), "calls": calls,
            "credits_mcp": MCP_COST_PER_CALL * calls,
            "formula": f"호출 수 ⌈{len(words)} ÷ {BATCH}⌉ = {calls} · 크레딧 ≈ {MCP_COST_PER_CALL} × {calls} = {MCP_COST_PER_CALL * calls}"
                       f" · 미반환이 있으면 다른 표기 재조회 1회 +{MCP_COST_PER_CALL} → 최대 {MCP_COST_PER_CALL * (calls + 1)}"
                       " (MCP 실측 기준, 첫 응답 cost_detail로 확인)",
            "retry_max_calls": 1, "credits_mcp_max": MCP_COST_PER_CALL * (calls + 1),
            "demography_note": "성·연령(all)은 한국만 값이 온다. 응답 파일이 커진다" if demography else "",
        },
        "normalized": {"duplicates_dropped": dropped, "changed": changed},
    }


def main():
    ap = argparse.ArgumentParser()
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--text"); src.add_argument("--file")
    ap.add_argument("--col", help="키워드 열 — 1부터 번호 또는 머리줄 이름 (--file)")
    ap.add_argument("--group-col", help="그룹 열 — 1부터 번호 또는 머리줄 이름 (--file). 없으면 열 판단 규칙")
    ap.add_argument("--no-group", action="store_true", help="파일의 그룹 열을 읽지 않는다")
    ap.add_argument("--groups", help="JSON 문자열 또는 파일")
    ap.add_argument("--gl", default="kr", choices=("kr", "jp", "us"))
    ap.add_argument("--demography", action="store_true", help="성·연령 필요 → data_type all")
    ap.add_argument("--from", dest="pfrom"); ap.add_argument("--to", dest="pto")
    ap.add_argument("--months", type=int); ap.add_argument("--same-period-years", type=int)
    ap.add_argument("--engine-split", action="store_true")
    ap.add_argument("--today")
    ap.add_argument("-o", "--out", default="request.json")
    a = ap.parse_args()

    if a.text is not None:
        pairs = [(x, "") for x in SPLIT.split(a.text)]
    else:
        rows = [[str(c) for c in r] for r in read_rows(a.file) if r]
        if a.file.lower().endswith(".json"):   # JSON은 [키워드] 또는 {keyword, group} — 그룹이 명시돼 있다
            pairs = [(r[0], (r[1].strip() if len(r) > 1 and not a.no_group else "")) for r in rows]
        else:
            data, kc, gc, notes = pick_columns(rows, a.col, a.group_col, a.no_group)
            pairs = [(r[kc] if len(r) > kc else "", (r[gc].strip() if gc is not None and len(r) > gc else "")) for r in data]
            for n in notes:
                print(f"안내: {n}")
    groups = None
    if a.groups:
        groups = json.loads(a.groups) if a.groups.lstrip().startswith("{") else json.load(open(a.groups, encoding="utf-8"))
    if a.gl != "kr" and a.demography:
        print("⚠️ 성·연령은 한국만 값이 온다 — 이 시장에서는 빈칸이 된다")
    period = {k: v for k, v in (("from", a.pfrom), ("to", a.pto), ("months", a.months),
                                ("same_period_years", a.same_period_years),
                                ("engine_split", a.engine_split or None)) if v}
    req = build(pairs, groups, a.gl, a.demography, period, a.today)
    pathlib.Path(a.out).write_text(json.dumps(req, ensure_ascii=False, indent=1), encoding="utf-8")
    e = req["estimate"]
    print(f"키워드 {e['keywords']}개 · 중복 제거 {len(req['normalized']['duplicates_dropped'])}개 · 그룹 {len(set(req['groups'].values()))}개")
    print(f"조회: keyword_info data_type={req['data_type']} · {e['formula']}")
    if e["demography_note"]:
        print(f"  {e['demography_note']}")
    print(f"→ {a.out}")


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    main()
