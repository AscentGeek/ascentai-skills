#!/usr/bin/env python3
"""aio_fulltext.py · the whole AI Overview of every keyword, never cut, with its reference list.

The tables count mentions and citations; this file keeps what the AI Overview actually said so a reader can check every
call against the text. Written on every first diagnosis and every monthly run (also a month with no new screen):

    aio_fulltext.csv      keyword · query · collected_at · state · body (whole text, paragraphs and list items in order,
                          [n] = the reference the sentence cites) · n_references · references (numbered list) · source_tool
    aio_references.csv    keyword · collected_at · ref_no · title · source · url · host · party · snippet (one row per reference)
    aio_fulltext.html     one page, no external file: pick a keyword → its whole AI Overview and references
    xlsx                  sheets «AIO full text» and «AIO references» (same rows)

Imported by aio_check.py (diagnose) and run_state.py (finish). Standard library only.
"""
import csv, html, json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from aio_parse import host_kind  # noqa: E402

FT_COLS = ["keyword", "query", "collected_at", "state", "body", "n_references", "references", "source_tool"]
REF_COLS = ["keyword", "collected_at", "ref_no", "title", "source", "url", "host", "party", "snippet"]
XLSX_CELL = 32000   # Excel cell limit 32,767 — a longer body continues in the next row (never cut)


def _ref_mark(b):
    idx = [i for i in b.get("reference_indexes") or [] if isinstance(i, int)]
    return (" [" + ",".join(str(i + 1) for i in idx) + "]") if idx else ""


def render_blocks(blocks, depth=0):
    """text_blocks → plain text, in page order: headings, paragraphs, list items (nested, «- »), reference marks [n]."""
    out = []
    for b in blocks or []:
        t = (b.get("snippet") or "").strip()
        if t:
            if depth:
                out.append("  " * (depth - 1) + "- " + t + _ref_mark(b))
            elif b.get("is_heading"):
                out.append("## " + t + _ref_mark(b))
            else:
                out.append(t + _ref_mark(b))
        if b.get("list"):
            out.extend(render_blocks(b["list"], depth + 1))
    return out


def body_text(o):
    if o.get("state") != "aio_present":
        return ""
    if o.get("blocks"):
        return "\n".join(render_blocks(o["blocks"]))
    # older snapshots without raw blocks: the body units in order (emphasis phrases are inside the units already)
    return "\n".join(u["text"] for u in o.get("units") or [] if not u.get("emph") and u.get("text"))


def ref_list(o):
    return "\n".join(f"[{i}] {r.get('title') or '-'} — {r.get('url') or '(no url)'} ({r.get('source') or '-'})"
                     for i, r in enumerate(o.get("refs") or [], 1))


def rows(observations, party_of=None):
    ft, refs = [], []
    for o in observations:
        ft.append({"keyword": o["keyword"], "query": o.get("query", ""), "collected_at": o.get("collected_at") or "",
                   "state": o.get("state"), "body": body_text(o), "n_references": len(o.get("refs") or []) if o.get("refs_field") else "",
                   "references": ref_list(o) if o.get("refs_field") else ("(no references field)" if o.get("state") == "aio_present" else ""),
                   "source_tool": o.get("tool", "")})
        for i, r in enumerate(o.get("refs") or [], 1):
            disp, raw, kind = host_kind(r)
            refs.append({"keyword": o["keyword"], "collected_at": o.get("collected_at") or "", "ref_no": i, "title": r.get("title", ""),
                         "source": r.get("source", ""), "url": r.get("url", ""), "host": disp,
                         "party": (party_of(raw, kind) if party_of else ""), "snippet": r.get("snippet", "")})
    return ft, refs


def write_csv(p, cols, rs):
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rs:
            w.writerow({c: r.get(c, "") for c in cols})


def xlsx_sheets(ft, refs):
    """Two sheets for xlsx_lite. A body over the Excel cell limit continues in the next row (marked «(continued)»)."""
    a = [["keyword", "collected_at", "state", "body", "n_references", "references"]]   # codes — trend.write_first_xlsx localizes them
    for r in ft:
        body, first = r["body"], True
        while True:
            a.append([r["keyword"] if first else r["keyword"] + " (continued)", r["collected_at"], r["state"], body[:XLSX_CELL],
                      r["n_references"] if first else "", r["references"][:XLSX_CELL] if first else ""])
            body, first = body[XLSX_CELL:], False
            if not body:
                break
    b = [REF_COLS] + [[x.get(c, "") for c in REF_COLS] for x in refs]
    return [("AIO full text", a), ("AIO references", b)]


PAGE = """<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>
body{{font:14px/1.65 -apple-system,BlinkMacSystemFont,'Noto Sans KR','Hiragino Sans',sans-serif;color:#1E2A3A;margin:0;background:#fff}}
main{{max-width:980px;margin:0 auto;padding:18px 18px 40px}} h1{{font-size:18px;margin:0 0 4px}} .scope{{color:#586882;font-size:12.5px;margin-bottom:12px}}
select{{font:14px inherit;padding:5px 8px;max-width:100%}} .meta{{color:#586882;font-size:12.5px;margin:8px 0}}
.body{{white-space:pre-wrap;background:#F7F8FA;border:1px solid #E3E8F2;border-radius:6px;padding:12px 14px}}
ol{{padding-left:22px}} li{{margin:4px 0}} .src{{color:#586882;font-size:12px}} .sn{{color:#586882;font-size:12px;display:block}}
</style></head><body><main><h1>{title}</h1><div class="scope">{scope}</div>
<label>{pick} <select id="k"></select></label><div class="meta" id="m"></div><div class="body" id="b"></div><h3>{refs}</h3><ol id="r"></ol>
<script>const D={data};const k=document.getElementById('k');
D.forEach((x,i)=>{{const o=document.createElement('option');o.value=i;o.textContent=x.keyword+(x.state!=='aio_present'?' ('+x.state+')':'');k.appendChild(o);}});
function esc(s){{return (s||'').replace(/[&<>]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;'}}[c]));}}
function show(i){{const x=D[i];document.getElementById('m').textContent=x.collected_at+' · '+x.state;
document.getElementById('b').textContent=x.body||'—';
document.getElementById('r').innerHTML=x.refs.map(r=>'<li>'+esc(r.title)+' <span class="src">'+esc(r.host)+(r.party?' · '+esc(r.party):'')+'</span>'+(r.url?'<br><a href="'+esc(r.url)+'" target="_blank" rel="noopener">'+esc(r.url)+'</a>':'')+'<span class="sn">'+esc(r.snippet)+'</span></li>').join('');}}
k.onchange=()=>show(k.value);show(0);</script></main></body></html>"""

WORDS = {"ko": ("구글 AI 개요 전문", "키워드", "참조"), "en": ("Google AI Overview full text", "Keyword", "References"),
         "ja": ("Google AI による概要 全文", "キーワード", "参照")}


def write_html(p, ft, refs, lang="ko", scope=""):
    t, pick, rlab = WORDS.get(lang, WORDS["en"])
    by = {}
    for r in refs:
        by.setdefault(r["keyword"], []).append(r)
    data = [{"keyword": r["keyword"], "collected_at": r["collected_at"], "state": r["state"], "body": r["body"],
             "refs": [{k: x[k] for k in ("title", "host", "party", "url", "snippet")} for x in by.get(r["keyword"], [])]} for r in ft]
    js = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    pathlib.Path(p).write_text(PAGE.format(lang={"ko": "ko", "ja": "ja"}.get(lang, "en"), title=html.escape(t), scope=html.escape(scope),
                                           pick=html.escape(pick), refs=html.escape(rlab), data=js), encoding="utf-8")


def write_all(outdir, observations, party_of=None, suffix="", lang="ko", scope=""):
    """Write the three files; returns (paths, ft rows, ref rows)."""
    out = pathlib.Path(outdir)
    ft, refs = rows(observations, party_of)
    names = [f"aio_fulltext{suffix}.csv", f"aio_references{suffix}.csv", f"aio_fulltext{suffix}.html"]
    paths = []
    for n in names:
        q, k = out / n, 2
        while q.exists() and suffix:   # add-only storage: never overwrite in a store
            q = out / n.replace(suffix, f"{suffix}_r{k}"); k += 1
        paths.append(q)
    write_csv(paths[0], FT_COLS, ft)
    write_csv(paths[1], REF_COLS, refs)
    write_html(paths[2], ft, refs, lang, scope)
    return paths, ft, refs


if __name__ == "__main__":
    print(__doc__)
