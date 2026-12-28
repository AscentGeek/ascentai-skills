#!/usr/bin/env python3
"""tf_cache.py · the per-conversation cache for trend_finder pages (SKILL.md STEP 4).

`mcp_cache.py` is the skill kit's file and is kept unchanged; its command line accepts only intent_finder · keyword_info ·
cluster_finder · path_finder · serp. This wrapper reuses its lookup and store as they are (same cache folder, same key rule
sha256(tool + sorted params), same session env, same truncation check) and only adds the tool name `trend_finder`.

    python3 tf_cache.py lookup --params-file params_tf_1.json --out tf_1.json     # exit 0 hit · 2 miss
    python3 tf_cache.py store  --params-file params_tf_1.json --file tf_1.json --expect <item_count>

An empty page (0 issues) is not stored — the same rule mcp_cache.py applies to every tool.
"""
import argparse, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mcp_cache  # noqa: E402

TOOL = "trend_finder"


def main() -> int:
    ap = argparse.ArgumentParser(description="trend_finder page cache · lookup (before the call) · store (after)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("lookup", "store"):
        sp = sub.add_parser(name)
        g = sp.add_mutually_exclusive_group(required=True)
        g.add_argument("--params", help="request parameters as a JSON string")
        g.add_argument("--params-file", help="request parameters JSON file (written by issue_filter.py page)")
        if name == "lookup":
            sp.add_argument("--out", required=True)
        else:
            sp.add_argument("--file", required=True)
            sp.add_argument("--expect", type=int, default=None)
    a = ap.parse_args()
    a.tool = TOOL
    mcp_cache._MIN_RECORDS.setdefault(TOOL, 1)
    return mcp_cache.cmd_lookup(a) if a.cmd == "lookup" else mcp_cache.cmd_store(a)


if __name__ == "__main__":
    raise SystemExit(main())
