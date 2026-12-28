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
              "owner_cite_rate", "owner_mention_vw", "aio_shown_n", "aio_shown_d", "aio_shown_rate", "mention_share", "sample",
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
            "aio_shown_rate": ar.get("rate", ""), "mention_share": " | ".join(f"{k}:{v}" for k, v in share.items() if v is not None),
            "sample": (r.get("same_set") or {}).get("sample", ""), "dict_version": s.get("dict_version", "")}


def one_page(s, trend_rows, evidence, lines=None):
    o = s.get("owner") or "-"
    b = (s.get("by_brand") or {}).get(o, {})

    def nd(x):
        return f"{x.get('n')}/{x.get('d')}" if x and "n" in x else x.get("status", "") if x else ""
    rows = [["Google AI Overview monthly check · one page"], [lines[0] if lines else ""], [],
            ["key number", "value", "rate"],
            ["owner mention (AIO)", nd(b.get("mention", {})), (b.get("mention") or {}).get("rate")],
            ["owner citation (references)", nd(b.get("cite", {})), (b.get("cite") or {}).get("rate")],
            ["AIO shown (valid screens)", nd(s.get("aio_rate_valid", {})), (s.get("aio_rate_valid") or {}).get("rate")],
            ["registered-brand mention share", " | ".join(f"{k}:{v}" for k, v in (s.get("mention_share") or {}).items()), ""],
            [], ["last runs (up to 6)"], ["run_id", "status", "refreshed/registered", "owner mention", "owner citation", "AIO shown"]]
    for t in trend_rows[-6:]:
        rows.append([t["run_id"], t["status"], f"{t['refreshed']}/{t['registered']}", t["owner_mention_rate"], t["owner_cite_rate"],
                     t["aio_shown_rate"]])
    rows += [[], ["alerts"]]
    for a in (s.get("result") or {}).get("alerts") or []:
        rows.append([a["alert"], a["reason"], a.get("keyword", ""), a.get("url", "")])
    rows += [[], ["evidence examples"], ["evidence_id", "keyword", "brand", "kind", "context", "url", "owner / action (fill in)"]]
    for e in evidence[:2]:
        rows.append([e["evidence_id"], e["keyword"], e["brand"], e["kind"], e["context"], e["url"], ""])
    for ln in (lines or [])[1:]:
        rows.append([ln])
    return rows


def table_rows(cols, rows):
    return [cols] + [[r.get(c, "") for c in cols] for r in rows]


def write_first_xlsx(path, s, kw_rows, kw_cols, evidence, urls, domains, trend_rows=None, changes=None, lines=None):
    from aio_evidence import EV_COLS, URL_COLS
    sheets = [("one page", one_page(s, trend_rows or [], evidence, lines)),
              ("keywords", table_rows(kw_cols, kw_rows)), ("evidence", table_rows(EV_COLS, evidence)),
              ("owned urls", table_rows(URL_COLS, urls)), ("domains", table_rows(["domain", "raw_hosts", "n_keywords", "party"], domains))]
    if changes is not None:
        from aio_diff import CH_COLS
        sheets.append(("changes", table_rows(CH_COLS, changes)))
    if trend_rows:
        sheets.append(("trend", table_rows(TREND_COLS, trend_rows)))
    write_xlsx(str(path), sheets)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", required=True)
    a = ap.parse_args()
    for r in read_trend(a.store):
        print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
