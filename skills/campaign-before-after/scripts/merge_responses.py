#!/usr/bin/env python3
"""Merges keyword_info responses into one file (SKILL.md STEP 2, contract «response merge»).

Copied from lm-search-volume-tracker 1.0.0 (scripts/merge_responses.py); printed messages are English codes here.
This skill makes one call (plus at most one retry call), so it is used to attach the meta (cost_detail) to the downloaded
array and to put the retry part after the first one.

두 형식을 모두 받는다:
  ① 전체 봉투 JSON  {"request_detail": …, "cost_detail": …, "data": [...]}   (응답 본문을 옮긴 파일)
  ② 배열만          [...]                                                   (download_url로 받은 파일)
②에는 비용·요청 정보가 없다. 도구 응답 본문에서 옮겨 적은 meta 파일(--meta, 부분마다 하나)을 주거나,
없으면 request.json의 batches(부분 순서와 같은 순서)로 요청 목록을 채우고 비용은 «미기록»으로 남긴다.

합치는 법(계약): data는 순서대로 잇고(완전 중복 행은 build_table이 합친다 — 여기서 지우지 않는다),
request_detail.keywords는 요청 순서대로 잇고, gl·data_type이 다르면 합치지 않는다,
cost_detail은 parts에 그대로 남기고 total_cost는 parts 합.

    python3 merge_responses.py part_1.json part_2.json --request request.json [--meta meta_1.json meta_2.json] -o merged.json
"""
import argparse, hashlib, json, pathlib, sys


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("parts", nargs="+")
    ap.add_argument("--request", help="parse_input.py가 만든 request.json")
    ap.add_argument("--meta", nargs="*", default=[], help="부분별 도구 응답 meta(JSON: request_detail·cost_detail·download)")
    ap.add_argument("-o", "--out", default="merged.json")
    a = ap.parse_args()

    req = json.load(open(a.request, encoding="utf-8")) if a.request else {}
    # a retry (retry_variants.py) is the last part's request
    batches = (req.get("batches") or []) + ([req["retry"]["batch"]] if (req.get("retry") or {}).get("batch") else [])
    metas = [json.load(open(m, encoding="utf-8")) for m in a.meta]
    data, kws, parts_cost, sources = [], [], [], []
    gl, dtype = set(), set()
    for i, p in enumerate(a.parts):
        obj = json.load(open(p, encoding="utf-8"))
        meta = metas[i] if i < len(metas) else {}
        if isinstance(obj, list):
            rows, form = obj, "array(download)"
            rd = meta.get("request_detail") or {}
            cd = meta.get("cost_detail")
        elif isinstance(obj, dict) and isinstance(obj.get("data"), list):
            rows, form = obj["data"], "envelope"
            rd = obj.get("request_detail") or meta.get("request_detail") or {}
            cd = obj.get("cost_detail") or meta.get("cost_detail")
        else:
            sys.exit(f"{p}: not a keyword_info response (no data array)")
        part_kws = rd.get("keywords") or (batches[i] if i < len(batches) else [])
        if not part_kws:
            print(f"⚠️ {p}: request keywords unknown — pass --request or --meta (unreturned cannot be judged)")
        kws += list(part_kws)
        if rd.get("gl") or req.get("gl"):
            gl.add(rd.get("gl") or req.get("gl"))
        if rd.get("data_type") or req.get("data_type"):
            dtype.add(rd.get("data_type") or req.get("data_type"))
        parts_cost.append(cd if cd is not None else {"total_cost": None, "note": "unrecorded — write the response cost_detail into meta"})
        dl = meta.get("download") or {}
        s = sha(p)
        if dl.get("sha256") and dl["sha256"].lower() != s:
            sys.exit(f"✗ {p}: sha256_mismatch {s[:16]} ≠ {dl['sha256'][:16]} — download again")
        sources.append({"file": pathlib.Path(p).name, "form": form, "rows": len(rows), "sha256": s,
                        "size_bytes": pathlib.Path(p).stat().st_size,
                        "sha256_checked": bool(dl.get("sha256")), "request_at": (obj.get("request_at") if isinstance(obj, dict) else meta.get("request_at"))})
        data += rows
    if len(gl) > 1 or len(dtype) > 1:
        sys.exit(f"gl or data_type differs between parts ({sorted(gl)} · {sorted(dtype)}) — not merged")
    known = [c.get("total_cost") for c in parts_cost if c.get("total_cost") is not None]
    merged = {
        "_merged_from": sources,
        "request_detail": {"keywords": kws, "gl": next(iter(gl), None), "data_type": next(iter(dtype), None)},
        "cost_detail": {"total_cost": sum(known) if len(known) == len(parts_cost) else None,
                        "total_cost_known": sum(known), "parts": parts_cost},
        "data": data,
    }
    pathlib.Path(a.out).write_text(json.dumps(merged, ensure_ascii=False), encoding="utf-8")
    tc = merged["cost_detail"]["total_cost"]
    print(f"parts {len(a.parts)} → response rows {len(data)} · requested {len(kws)} · cost {tc if tc is not None else f'{sum(known)} + unrecorded'}")
    print(f"→ {a.out}")


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    main()
