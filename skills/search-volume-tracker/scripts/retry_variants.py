#!/usr/bin/env python3
"""미반환 재조회 계획 — 1차 응답에 없던 키워드만 다른 표기로 한 번 더 조회한다 (SKILL.md STEP 3.5 · AR-62).

keyword_info 는 붙여 쓴 요청(`거울셀피`)에는 행을 주지 않고 띄어 쓴 요청(`거울 셀피`)에만 주는 일이 있다.
1차 응답에 없는 키워드를 «미반환»으로 끝내지 않고, 정해진 횟수 안에서 표기 후보로 다시 묻는다.

한도 (고정):
  - 재조회는 한 실행에 **1회(한 호출)** 뿐이다. 재조회에서도 없으면 «미반환» 그대로 둔다.
  - 키워드당 후보 **최대 3개** (MAX_PER).
  - 후보 전체 **최대 1,000개**(keyword_info 한 호출 상한). 넘으면 요청 순서로 앞에서 자르고 나머지는 재조회하지 않았다고 알린다.

후보 (순서대로, 원래 표기·이미 요청한 표기·서로 겹치는 것은 뺀다):
  ① 자동 — 문자 종류 경계(한글↔영문↔숫자)에 띄어쓰기  `아이돌ai프롬프트` → `아이돌 ai 프롬프트`
  ② 자동 — 띄어 쓴 요청이면 붙여 쓴 표기 · `-`·`_` 를 띄어쓰기로
  ③ --add 로 받은 후보 — 말의 경계에 띄어쓰기(`거울셀피` → `거울 셀피`), 같은 말의 흔한 표기(외래어 표기·영문 대소문자)
     **동의어·상위어·하위어·다른 대상은 후보가 아니다**(`거울사진`·`강아지 증명사진` ✗) — 그건 키워드 확장이다.

    python3 retry_variants.py plan --request request.json --matching out/matching.csv \\
        [--add '{"거울셀피": ["거울 셀피"]}'] [-o params_r1.json]

request.json 에 `retry` 를 적는다(build_table.py 가 «재조회 매칭»과 조회 표기 `retry_query` 를 붙일 때 읽는다):
  {"round": 1, "max_per_keyword": 3, "variants": {원래: [후보…]}, "batch": [후보 전체], "skipped": [...]}
그리고 캐시 키 params_r1.json 을 만든다. 재조회할 것이 없으면 아무 파일도 쓰지 않고 «재조회 없음»을 출력한다(exit 0).
"""
import argparse, csv, json, pathlib, re, sys, unicodedata

MAX_PER = 3            # 키워드당 후보 상한
MAX_BATCH = 1000       # keyword_info 한 호출 상한 — 재조회는 한 호출뿐
MCP_COST_PER_CALL = 2  # MCP 실측(2026-12-23) · parse_input.py 와 같다


def kind(ch):
    if "가" <= ch <= "힣" or "ㄱ" <= ch <= "ㆎ":
        return "ko"
    if ch.isascii() and ch.isalpha():
        return "en"
    if ch.isdigit():
        return "num"
    if "぀" <= ch <= "ヿ" or "一" <= ch <= "鿿":
        return "ja"
    return "other"


def auto_variants(kw):
    out = []
    # ① 문자 종류 경계 띄어쓰기
    parts, cur = [], ""
    for ch in kw:
        if ch.isspace():
            if cur:
                parts.append(cur); cur = ""
            continue
        if cur and kind(ch) != kind(cur[-1]) and "other" not in (kind(ch), kind(cur[-1])):
            parts.append(cur); cur = ""
        cur += ch
    if cur:
        parts.append(cur)
    spaced = " ".join(parts)
    if spaced != kw:
        out.append(spaced)
    # ② 띄어 쓴 요청 → 붙여 쓴 표기 · 하이픈·밑줄 → 띄어쓰기
    if re.search(r"\s", kw):
        out.append(re.sub(r"\s+", "", kw))
    if re.search(r"[-_]", kw):
        out.append(re.sub(r"\s+", " ", re.sub(r"[-_]+", " ", kw)).strip())
    return out


def norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", str(s))).strip().lower()


def unreturned_from(matching):
    with open(matching, encoding="utf-8-sig") as f:
        return [r["requested"] for r in csv.DictReader(f) if r.get("match_status") == "미반환" and r.get("requested")]


def plan(request, unreturned, add):
    req = json.loads(pathlib.Path(request).read_text(encoding="utf-8"))
    asked = {norm(k) for k in req.get("keywords") or []}
    variants, batch, skipped = {}, [], []
    seen = set(asked)
    for k in unreturned:
        cands = []
        for v in auto_variants(k) + [str(x) for x in (add.get(k) or [])]:
            v = norm(v)
            if not v or v in seen or v in cands:
                continue
            cands.append(v)
        cands = cands[:MAX_PER]
        if not cands:
            skipped.append({"keyword": k, "reason": "후보 없음"}); continue
        if len(batch) + len(cands) > MAX_BATCH:
            skipped.append({"keyword": k, "reason": f"후보 상한 {MAX_BATCH}개 초과"}); continue
        variants[k] = cands
        batch += cands
        seen |= set(cands)
    unknown = [k for k in add if k not in unreturned]
    return req, variants, batch, skipped, unknown


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--request", required=True)
    p.add_argument("--matching", required=True, help="1차 build_table.py 가 쓴 out/matching.csv")
    p.add_argument("--add", default="{}", help='JSON {원래 키워드: [후보…]} — 말의 경계 띄어쓰기·같은 말의 흔한 표기만')
    p.add_argument("-o", "--out", default=None, help="캐시 키 파일 (기본: request.json 옆 params_r1.json)")
    a = ap.parse_args()

    add = json.loads(a.add) if a.add.lstrip().startswith("{") else json.load(open(a.add, encoding="utf-8"))
    unret = unreturned_from(a.matching)
    req, variants, batch, skipped, unknown = plan(a.request, unret, add)
    for k in unknown:
        print(f"안내: --add 의 «{k}» 는 1차 미반환이 아니라 무시했다 (재조회는 미반환 키워드만)")
    if not batch:
        print(f"재조회 없음 — 미반환 {len(unret)}개" + (f" · 후보 없음 {len(skipped)}개" if skipped else ""))
        return 0
    req["retry"] = {"round": 1, "max_per_keyword": MAX_PER, "variants": variants, "batch": batch, "skipped": skipped,
                    "estimate": {"calls": 1, "credits_mcp": MCP_COST_PER_CALL}}
    pathlib.Path(a.request).write_text(json.dumps(req, ensure_ascii=False, indent=1), encoding="utf-8")
    out = pathlib.Path(a.out) if a.out else pathlib.Path(a.request).resolve().parent / "params_r1.json"
    body = {"keywords": batch, "gl": req.get("gl"), "data_type": req.get("data_type", "ads_info")}
    out.write_text(json.dumps(body, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    print(f"재조회 1회 · 미반환 {len(unret)}개 중 {len(variants)}개 · 후보 {len(batch)}개 · 크레딧 ≈ {MCP_COST_PER_CALL}"
          " (MCP 실측 기준, 응답 cost_detail로 확인)")
    for k, vs in variants.items():
        print(f"  {k} → {' | '.join(vs)}")
    for s in skipped:
        print(f"  {s['keyword']} — 재조회 안 함({s['reason']})")
    print(f"→ {a.request} (retry) · {out.name}")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
