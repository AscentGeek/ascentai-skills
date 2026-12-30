#!/usr/bin/env python3
"""workdir.py · prints a new work folder for one question (SKILL.md «Work folder»).

Under $WORKDIR if set, else the cloud host's outputs folder when it exists and is writable (claude.ai), else the current
folder — never a system temp folder or a session scratchpad (the user keeps table.xlsx and the CSVs, and those are cleared).

    WORK="$(python3 workdir.py)" && cd "$WORK"
    python3 workdir.py --stamp 20261230-0900      # tests pass a fixed name
"""
import argparse, datetime as dt, os, pathlib, sys

CLOUD_OUTPUTS = "/mnt/user-data/outputs"   # claude.ai and similar cloud hosts: the folder the user can download from


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stamp", help="YYYYMMDD-HHMM (default: now)")
    a = ap.parse_args()
    base = os.environ.get("WORKDIR") or (CLOUD_OUTPUTS if os.path.isdir(CLOUD_OUTPUTS) and os.access(CLOUD_OUTPUTS, os.W_OK)
                                         else os.getcwd())
    w = pathlib.Path(base) / "cba_work" / (a.stamp or dt.datetime.now().strftime("%Y%m%d-%H%M"))
    w.mkdir(parents=True, exist_ok=True)
    print(w.resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())
