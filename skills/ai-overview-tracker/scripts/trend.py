#!/usr/bin/env python3
"""trend.py · aio_trend.csv (one row per run) and the xlsx whose first sheet is the one-page summary.

The trend file is cumulative but storage is add-only (a Drive connector can only add files), so each run writes
aio_trend_<run_id>.csv holding every row so far; the latest one is complete. Rates of runs with different compared sets
are never added up or chained — each row stands on its own set (`comparable`, `refreshed/registered`).

One-page sheet (first sheet): scope line · 4 key numbers (owner mention · owner citation · AIO shown · mention share) ·
the last 6 runs (a line chart is worth drawing from the 3rd run) · alerts · 2 evidence examples · an empty
"owner / action" column for the agency to fill.

    python3 trend.py --store <folder>      # prints the trend rows found
"""
import argparse, csv, json, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from xlsx_lite import write_xlsx  # noqa: E402

TREND_COLS = ["run_id", "run_at", "status", "refreshed", "registered", "comparable", "collected_min", "collected_max",
              "owner_mention_n", "owner_mention_d", "owner_mention_rate", "owner_mention_valid_rate", "owner_cite_n", "owner_cite_d",
              "owner_cite_rate", "owner_mention_vw", "aio_shown_n", "aio_shown_d", "aio_shown_rate", "aio_list_n", "aio_list_d", "aio_list_rate", "mention_share", "sample",
              "dict_version"]


def trend_files(store):
    out = []
    for p in pathlib.Path(store).glob("aio_trend_*.csv"):
        m = re.fullmatch(r"aio_trend_(baseline|\d{4}-\d{2})(?:_r(\d+))?\.csv", p.name)
        if m:
            out.append(((0 if m.group(1) == "baseline" else 1, m.group(1), int(m.group(2) or 1)), p))
    return [p for _, p in sorted(out)]


def read_trend(store):
    fs = trend_files(store)
    if not fs:
        return []
    with open(fs[-1], encoding="utf-8") as f:
        return list(csv.DictReader(f))


def trend_row(s, status, run_at):
    r = s.get("result") or {}
    o = s.get("owner")
    b = (s.get("by_brand") or {}).get(o, {}) if o else {}
    m, c = b.get("mention", {}), b.get("cite", {})
    ar = s.get("aio_rate_valid", {})
    share = s.get("mention_share") or {}
    return {"run_id": s.get("run_id"), "run_at": run_at, "status": status, "refreshed": r.get("refreshed", ""),
            "registered": r.get("registered", s.get("registered", "")), "comparable": r.get("comparable", ""),
            "collected_min": (s.get("collected_min") or "")[:10], "collected_max": (s.get("collected_max") or "")[:10],
            "owner_mention_n": m.get("n", ""), "owner_mention_d": m.get("d", ""), "owner_mention_rate": m.get("rate", ""),
            "owner_mention_valid_rate": (b.get("mention_valid") or {}).get("rate", ""),
            "owner_cite_n": c.get("n", ""), "owner_cite_d": c.get("d", ""), "owner_cite_rate": c.get("rate", ""),
            "owner_mention_vw": (b.get("mention_vw") or {}).get("rate", ""), "aio_shown_n": ar.get("n", ""), "aio_shown_d": ar.get("d", ""),
            "aio_shown_rate": ar.get("rate", ""), "aio_list_n": (s.get("aio_rate_list") or {}).get("n", ""),
            "aio_list_d": (s.get("aio_rate_list") or {}).get("d", ""), "aio_list_rate": (s.get("aio_rate_list") or {}).get("rate", ""), "mention_share": " | ".join(f"{k}:{v}" for k, v in share.items() if v is not None),
            "sample": (r.get("same_set") or {}).get("sample", ""), "dict_version": s.get("dict_version", "")}


OP = {"ko": ["구글 AI 개요 월간 점검 · 한 장 요약", "핵심 지표", "값", "비율", "자사 언급(AI 개요 중)", "자사 인용(참조)", "AI 개요 있음(유효 화면 중)",
              "등록 브랜드 언급 구성비", "최근 실행(최대 6회)", "실행 ID", "실행 상태", "갱신/등록", "자사 언급률", "자사 인용률", "AI 개요 노출률",
              "경보", "근거 예시", "근거 ID", "키워드", "브랜드", "종류", "앞뒤 문장", "URL", "담당 · 조치(작성)"],
      "ja": ["Google AI 概要 月次チェック · 1枚まとめ", "主要指標", "値", "比率", "自社言及（AI 概要中）", "自社引用（参照）", "AI 概要あり（有効画面中）",
              "登録ブランド言及構成比", "最近の実行（最大6回）", "実行 ID", "実行状態", "更新/登録", "自社言及率", "自社引用率", "AI 概要表示率",
              "アラート", "根拠の例", "根拠 ID", "キーワード", "ブランド", "種類", "前後の文", "URL", "担当・対応（記入）"],
      "en": ["Google AI Overview monthly check · one page", "Key number", "Value", "Rate", "Owner mention (AIO)", "Owner citation (references)",
              "AIO shown (valid screens)", "Registered-brand mention share", "Last runs (up to 6)", "Run ID", "Status", "Refreshed/registered",
              "Owner mention", "Owner citation", "AIO shown", "Alerts", "Evidence examples", "Evidence ID", "Keyword", "Brand", "Kind", "Context",
              "URL", "Owner / action (fill in)"]}
# first diagnosis: its own title, the stored date range under it, generic-keyword rows, the volume-weighted row marked "not reach"
OP_FIRST = {"ko": ["구글 AI 개요 첫 진단 · 한 장 요약", "자사 언급(일반 검색어 AI 개요 중)", "자사 인용(일반 검색어)",
                   "검색량 가중 자사 언급 — 검색 수요 기준 참고치, 실제 노출률 아님", "일반 검색어 / 브랜드 검색어(AI 개요 있음)"],
            "ja": ["Google AI 概要 初回診断 · 1枚まとめ", "自社言及（一般キーワードの AI 概要中）", "自社引用（一般キーワード）",
                   "検索ボリューム加重の自社言及 — 検索需要ベースの参考値、実際の表示率ではない", "一般キーワード / ブランドキーワード（AI 概要あり）"],
            "en": ["Google AI Overview first diagnosis · one page", "Owner mention (generic-keyword AIOs)", "Owner citation (generic keywords)",
                   "Volume-weighted owner mention — a search-demand reference, not the real exposure rate", "Generic / brand keywords (with an AIO)"]}


def one_page(s, trend_rows, evidence, lines=None, lang="ko"):
    import columns as CL
    w = OP[CL.lg(lang)]
    o = s.get("owner") or "-"
    b = (s.get("by_brand") or {}).get(o, {})

    def nd(x):
        return f"{x.get('n')}/{x.get('d')}" if x and "n" in x else x.get("status", "") if x else ""
    if s.get("mode") == "diagnose":
        f = OP_FIRST[CL.lg(lang)]
        kt = s.get("kw_types") or {}
        vw = b.get("mention_vw") or {}
        rows = [[f[0]], [lines[0] if lines else ""], [],
                [w[1], w[2], w[3]],
                [w[4], nd(b.get("mention", {})), (b.get("mention") or {}).get("rate")],
                [f[1], nd(b.get("mention_generic", {})), (b.get("mention_generic") or {}).get("rate")],
                [w[5], nd(b.get("cite", {})), (b.get("cite") or {}).get("rate")],
                [f[2], nd(b.get("cite_generic", {})), (b.get("cite_generic") or {}).get("rate")],
                [f[3], vw.get("rate") if vw.get("status") == "ok" else vw.get("status", ""), ""],
                [f[4], f"{kt.get('generic', '')} / {kt.get('brand', '')}" if kt.get("status") == "ok" else kt.get("status", ""), ""],
                [w[7], " | ".join(f"{k}:{v}" for k, v in (s.get("mention_share") or {}).items()), ""]]
        rows += [[], [w[16]], [w[17], w[18], w[19], w[20], w[21], w[22], w[23]]]
        for e in evidence[:2]:
            rows.append([e["evidence_id"], e["keyword"], e["brand"], e["kind"], e["context"], e["url"], ""])
        for ln in (lines or [])[1:]:
            rows.append([ln])
        return rows
    rows = [[w[0]], [lines[0] if lines else ""], [],
            [w[1], w[2], w[3]],
            [w[4], nd(b.get("mention", {})), (b.get("mention") or {}).get("rate")],
            [w[5], nd(b.get("cite", {})), (b.get("cite") or {}).get("rate")],
            [w[6], nd(s.get("aio_rate_valid", {})), (s.get("aio_rate_valid") or {}).get("rate")],
            [w[7], " | ".join(f"{k}:{v}" for k, v in (s.get("mention_share") or {}).items()), ""],
            [], [w[8]], [w[9], w[10], w[11], w[12], w[13], w[14]]]
    for t in trend_rows[-6:]:
        rows.append([t["run_id"], t["status"], f"{t['refreshed']}/{t['registered']}", t["owner_mention_rate"], t["owner_cite_rate"],
                     t["aio_shown_rate"]])
    rows += [[], [w[15]]]
    for a in (s.get("result") or {}).get("alerts") or []:
        rows.append([a["alert"], a["reason"], a.get("keyword", ""), a.get("url", "")])
    rows += [[], [w[16]], [w[17], w[18], w[19], w[20], w[21], w[22], w[23]]]
    for e in evidence[:2]:
        rows.append([e["evidence_id"], e["keyword"], e["brand"], e["kind"], e["context"], e["url"], ""])
    for ln in (lines or [])[1:]:
        rows.append([ln])
    return rows


def table_rows(cols, rows):
    return [cols] + [[r.get(c, "") for c in cols] for r in rows]


def write_first_xlsx(path, s, kw_rows, kw_cols, evidence, urls, domains, trend_rows=None, changes=None, lines=None, extra=(), lang="ko"):
    """xlsx for people: headers and sheet names in the user's language (columns.json), a «column guide» sheet last.
    The CSV files keep the code names; the guide maps each code to its name and meaning."""
    from aio_evidence import EV_COLS, URL_COLS
    from aio_check import DOM_COLS
    import columns as CL
    sheets = [("one page", one_page(s, trend_rows or [], evidence, lines, lang)),
              ("keywords", table_rows(kw_cols, kw_rows)), ("evidence", table_rows(EV_COLS, evidence)),
              ("owned urls", table_rows(URL_COLS, urls)), ("domains", table_rows(DOM_COLS, domains))]
    if changes is not None:
        from aio_diff import CH_COLS
        sheets.append(("changes", table_rows(CH_COLS, changes)))
    if trend_rows:
        sheets.append(("trend", table_rows(TREND_COLS, trend_rows)))
    sheets += list(extra)   # «AIO full text» · «AIO references» (aio_fulltext.xlsx_sheets)
    out = []
    for name, rows in sheets:
        f = CL.SHEETS.get(name)
        if f and rows:
            rows = [CL.header(f, rows[0], lang)] + rows[1:]
        out.append((CL.sheet_name(name, lang), rows))
    out.append((CL.COL["sheet_name"][CL.lg(lang)], CL.guide_rows(lang)))
    write_xlsx(str(path), out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", required=True)
    a = ap.parse_args()
    for r in read_trend(a.store):
        print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
