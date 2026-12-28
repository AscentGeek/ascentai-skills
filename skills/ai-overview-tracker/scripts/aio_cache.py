#!/usr/bin/env python3
"""aio_cache.py · the per-conversation cache for ai_overview responses (SKILL.md STEP 2).

`mcp_cache.py` is the skill kit's file and is kept unchanged; its command line accepts only intent_finder · keyword_info ·
cluster_finder · path_finder · serp. This wrapper reuses its lookup and store as they are (same cache folder, same key rule
sha256(tool + sorted params), same session env, same truncation check) and only adds the tool name `ai_overview`.
serp goes through mcp_cache.py itself.

    python3 aio_cache.py lookup --params-file params_aio.json --out part_aio.json     # exit 0 hit · 2 miss
    python3 aio_cache.py store  --params-file params_aio.json --file part_aio.json --expect <item_count>

An empty response (0 items) is not stored — the same rule mcp_cache.py applies to every tool.
"""
import argparse, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mcp_cache  # noqa: E402

TOOL = "ai_overview"


def main() -> int:
    ap = argparse.ArgumentParser(description="ai_overview cache · lookup (before the call) · store (after)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("lookup", "store"):
        sp = sub.add_parser(name)
        g = sp.add_mutually_exclusive_group(required=True)
        g.add_argument("--params", help="request parameters as a JSON string")
        g.add_argument("--params-file", help="request parameters JSON file (written by aio_parse.py params-aio)")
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
