#!/usr/bin/env python3
"""columns.py · the one source of column names and meanings (columns.json) for every output file.

Used for: the localized headers of the xlsx sheets (ko · ja · en — CSV files keep the code names), the «column guide» sheet
(file · code · name · meaning · example · how it is counted, and every code value with its meaning), and the column section of
references/metrics-schema.md (`python3 columns.py md --lang ko`). tests/selftest.py checks that every column the scripts
write is in columns.json and that metrics-schema.md carries the generated section unchanged — so the guide, the headers and the
document cannot drift apart.

    python3 columns.py md --lang ko      # prints the metrics-schema column section (between the GENERATED markers)
"""
import argparse, json, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
COL = json.loads((HERE / "columns.json").read_text(encoding="utf-8"))
LANG = {"ko": "ko", "kr": "ko", "ja": "ja", "jp": "ja", "en": "en", "us": "en"}
SHEETS = {"keywords": "aio_keywords", "evidence": "aio_evidence", "owned urls": "aio_owned_urls", "domains": "aio_domains",
          "changes": "aio_changes", "trend": "aio_trend", "AIO full text": "aio_fulltext", "AIO references": "aio_references"}
SHEET_LABEL = {"one page": {"ko": "요약", "ja": "要約", "en": "Summary"},
               "keywords": {"ko": "키워드", "ja": "キーワード", "en": "Keywords"}, "evidence": {"ko": "근거", "ja": "根拠", "en": "Evidence"},
               "owned urls": {"ko": "자사 URL", "ja": "自社URL", "en": "Owned URLs"}, "domains": {"ko": "인용 도메인", "ja": "引用ドメイン", "en": "Domains"},
               "changes": {"ko": "변화", "ja": "変化", "en": "Changes"}, "trend": {"ko": "추세", "ja": "推移", "en": "Trend"},
               "AIO full text": {"ko": "AI 개요 전문(표)", "ja": "AI概要 全文(表)", "en": "AIO full text (table)"},
               "AIO references": {"ko": "AI 개요 참조", "ja": "AI概要 参照", "en": "AIO references"}}
CODE_HEAD = {"ko": ("코드", "표시", "뜻"), "ja": ("コード", "表示", "意味"), "en": ("Code", "Shown as", "Meaning")}
# columns whose values are codes: the xlsx shows the code's short label in the user's language (CSV files keep the codes)
CODE_COLS = {"state": "state", "freshness": "freshness", "party": "party", "kind": "kind", "link_type": "link_type",
             "change": "change", "confidence": "confidence", "kw_type": "kw_type", "status": "run_status"}
GUIDE_HEAD = {"ko": ["파일·시트", "열 코드(CSV)", "열 이름", "뜻", "값 예시", "계산·세는 방법"],
              "ja": ["ファイル・シート", "列コード(CSV)", "列名", "意味", "値の例", "計算・数え方"],
              "en": ["File · sheet", "Column code (CSV)", "Column name", "Meaning", "Example", "How it is counted"]}
CODE_TITLE = {"state": "state", "freshness": "freshness", "party": "party", "kind": "kind", "link_type": "link_type", "change": "change",
              "confidence": "confidence", "run_status": "status (run_log · aio_trend)"}


def lg(lang):
    return LANG.get(lang or "ko", "en")


def entry(file, code):
    cols = COL["files"][file]["columns"]
    for c in cols:
        if c["code"] == code:
            return c, ""
    if ":" in code:
        pre, brand = code.split(":", 1)
        for c in cols:
            if c["code"] == pre + ":{brand}":
                return c, brand
    return None, ""


def label(file, code, lang):
    c, brand = entry(file, code)
    if not c:
        return code
    return c["label"][lg(lang)].replace("{brand}", brand)


def header(file, codes, lang):
    return [label(file, x, lang) for x in codes]


def code_label(group, value, lang):
    for v in COL["codes"].get(group, []):
        if v["value"] == value:
            return (v.get("label") or {}).get(lg(lang), value)
    return value


def localize_rows(codes, rows, lang):
    """Data rows of a sheet whose header row is `codes`: code values → short labels in the user's language."""
    idx = [(i, CODE_COLS[c]) for i, c in enumerate(codes) if c in CODE_COLS]
    if not idx:
        return rows
    out = []
    for r in rows:
        r = list(r)
        for i, g in idx:
            if i < len(r) and isinstance(r[i], str) and r[i]:
                r[i] = code_label(g, r[i], lang)
        out.append(r)
    return out


def sheet_name(name, lang):
    return SHEET_LABEL.get(name, {}).get(lg(lang), name)


def guide_rows(lang):
    l = lg(lang)
    rows = [[COL["sheet_name"][l]], [COL["notes"]["brand_columns"][l]], [], GUIDE_HEAD[l]]
    for f, spec in COL["files"].items():
        for c in spec["columns"]:
            rows.append([f"{f} — {spec['title'][l]}", c["code"], c["label"][l], c["meaning"][l], c.get("example", ""),
                         (c.get("how") or {}).get(l, "")])
    for k, vals in COL["codes"].items():
        rows += [[], [CODE_TITLE.get(k, k)], list(CODE_HEAD[l])]
        rows += [[v["value"], (v.get("label") or {}).get(l, ""), v["meaning"][l]] for v in vals]
    return rows


def md(lang):
    l = lg(lang)
    out = ["<!-- GENERATED from scripts/columns.json by `python3 scripts/columns.py md` — do not edit by hand -->", "",
           COL["notes"]["brand_columns"][l], ""]
    h = GUIDE_HEAD[l]
    for f, spec in COL["files"].items():
        out += [f"### {f} · {spec['title'][l]}", "", f"| {h[1]} | {h[2]} | {h[3]} | {h[4]} | {h[5]} |", "|---|---|---|---|---|"]
        for c in spec["columns"]:
            cell = lambda s: str(s).replace("|", "\\|")
            out.append(f"| `{c['code']}` | {cell(c['label'][l])} | {cell(c['meaning'][l])} | {cell(c.get('example', ''))} | {cell((c.get('how') or {}).get(l, ''))} |")
        out.append("")
    for k, vals in COL["codes"].items():
        out += [f"### {CODE_TITLE.get(k, k)}", "", f"| {CODE_HEAD[l][0]} | {CODE_HEAD[l][1]} | {CODE_HEAD[l][2]} |", "|---|---|---|"]
        out += [f"| `{v['value']}` | {(v.get('label') or {}).get(l, '')} | {v['meaning'][l]} |" for v in vals]
        out.append("")
    out.append("<!-- END GENERATED -->")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["md"])
    ap.add_argument("--lang", default="ko")
    a = ap.parse_args()
    print(md(a.lang))


if __name__ == "__main__":
    sys.exit(main())
