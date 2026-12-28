#!/usr/bin/env python3
"""schedule_prompt.py · fills the scheduled-run prompt (references/schedule-prompt-template.md) from a registration.

The prompt must run on its own where the skill is not installed (a ChatGPT web schedule, a Claude schedule without the
skill), so every slot is filled from the registration files — never by hand — and the length is checked (kr 2,400 · en 3,600).

    python3 schedule_prompt.py --store <folder> --folder-url "<Drive folder URL>" --folder-id <ID> --lang ko [-o prompt.txt]
    python3 schedule_prompt.py --store <folder> --local-path "/Users/me/ListeningMind AI개요점검/<name>" --lang ko

Prints the filled prompt and `length: N / cap`. Exit 3 if over the cap.
"""
import argparse, json, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import domain_alias as DA  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
TPL = {"ko": (HERE.parent / "references" / "schedule-prompt-template.md", ("<!-- 틀 시작 -->", "<!-- 틀 끝 -->"), 2400),
       "en": (HERE.parent / "references" / "schedule-prompt-template.md", ("<!-- template start -->", "<!-- template end -->"), 3600)}
MARKET = {"ko": {"kr": "한국", "jp": "일본", "us": "미국"}, "en": {"kr": "Korea", "jp": "Japan", "us": "US"}}


def body(path, markers):
    txt = path.read_text(encoding="utf-8")
    m = re.search(re.escape(markers[0]) + r"\n(.*?)\n" + re.escape(markers[1]), txt, re.S)
    return m.group(1) if m else None


def fill(tpl, values):
    return re.sub(r"\{\{([^{}]+)\}\}", lambda m: str(values.get(m.group(1), m.group(0))), tpl)


def values_for(store, lang, url, fid, local):
    w = json.loads((store / "aio_watch.json").read_text(encoding="utf-8"))
    n = sum(1 for ln in (store / w.get("keywords_csv", "watchlist.csv")).read_text(encoding="utf-8").splitlines()[1:] if ln.strip())
    d = DA.load(DA.latest_dict(store))
    doms = ", ".join(DA.owned_domains(d)) or ("(없음)" if lang == "ko" else "(none)")
    loc = local or url
    if lang == "ko":
        return {"이름": w["name"], "시장": MARKET["ko"][w["gl"]], "gl": w["gl"], "저장 위치": loc, "폴더 ID": fid or loc,
                "키워드 수": n, "예상 비용": f"{n * 0.1:.1f}", "자사": w.get("owner") or "-", "자사 도메인": doms}
    return {"name": w["name"], "market": MARKET["en"][w["gl"]], "gl": w["gl"], "folder URL": loc, "folder ID": fid or loc,
            "keyword count": n, "estimate": f"{n * 0.1:.1f}", "owner": w.get("owner") or "-", "owner domains": doms}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", required=True)
    ap.add_argument("--folder-url")
    ap.add_argument("--folder-id")
    ap.add_argument("--local-path")
    ap.add_argument("--lang", choices=["ko", "en"], default="ko")
    ap.add_argument("--template", help="template file (default: references/schedule-prompt-template.md — it holds the English and the Korean template)")
    ap.add_argument("-o", "--out")
    a = ap.parse_args()
    store = pathlib.Path(a.store)
    path, markers, cap = TPL[a.lang]
    if a.template:
        path = pathlib.Path(a.template)
    tpl = body(path, markers)
    if tpl is None:
        sys.exit(f"template_missing: {markers[0]} not found in {path} — the Korean zip carries the Korean template, use --lang ko")
    if not (a.folder_url or a.local_path):
        sys.exit("missing_input: --folder-url/--folder-id (Drive) or --local-path (local folder)")
    out = fill(tpl, values_for(store, a.lang, a.folder_url, a.folder_id, a.local_path))
    if a.local_path:
        out = out.replace("(create_file, parentId=" + a.local_path + ", disableConversionToGoogleType true)", "")
        out = out.replace(f" (ID {a.local_path})", "")
    left = re.findall(r"\{\{[^{}]+\}\}", out)
    if left:
        sys.exit(f"slots_left: {left}")
    print(out)
    print(f"length: {len(out)} / {cap}")
    if a.out:
        pathlib.Path(a.out).write_text(out, encoding="utf-8")
    return 3 if len(out) > cap else 0


if __name__ == "__main__":
    sys.exit(main())
