#!/usr/bin/env python3
"""follow_up.py · follow-up tracking: recompute the before/after table each time a new month comes in, and stop
by itself when the post window is full (SKILL.md «Follow-up tracking»).

A campaign asked about right after it started has only 1–2 post months, so the conclusion is provisional and keeps
moving (measured on a real campaign: lift +175% at 1/3 → +125% at 2/3 → +98% at 3/3). This script keeps the
campaign's state in the storage folder and never edits a file once written (a Drive connector can only add new files):

  campaign.json                 first state (written by `init`, in the first answer's work folder)
  campaign_YYYY-MM.json         state after each new ref month (the latest ref month is the current state; reruns _r2 …)
  before_after_YYYY-MM.csv      the table at that ref month (copy of out/before_after.csv)
  changes_YYYY-MM.csv           previous conclusion → this one, per keyword
  issues_YYYY-MM.csv            issues recorded in the new months only (when fetched)
  run_log_YYYYMMDD-HHMM.csv     one new file per command (same minute: _2, _3 …)

    # first answer (chat) — after before_after.py (decision proceed)
    python3 follow_up.py init   --store <work folder> --plan plan.json --outdir out --name "<campaign>" --calls 2 --credits 4
    # regular run (scheduled) — storage folder = Drive files fetched into the work folder, or a local folder
    python3 follow_up.py status --store <folder>                         # exit 12 = already complete → no call
    python3 follow_up.py probe-params --store <folder> -o params_probe.json
    python3 follow_up.py probe  --store <folder> --probe probe.json --credits 2      # exit 10 = no new month → stop
    python3 follow_up.py plan   --store <folder> --today 2026-12-28 -o plan.json      # same keywords, issue window = new months
    python3 follow_up.py update --store <folder> --outdir out --calls 3 --credits 6 [--issues out/issues.csv]
    python3 follow_up.py log    --store <folder> --step fetch --result failed --note "<the tool's own reason>"

Every value written is an English code (tracking · complete · no_new_month · big_change …); the reply translates it.
Every command ends with «upload:» — the new files to put in storage (never re-upload a file you downloaded).
"""
import argparse, csv, datetime as dt, json, pathlib, re, shutil, sys

SCHEMA = "cba-campaign/v1"
POST_WINDOW = 3
BIG_CHANGE = 0.20     # |Δ lift| ≥ 20%p (or a sign flip) → the conclusion changed  [assumption]
UNIT_COST = 2         # Lima per call, measured 2026-12-28                              [assumption]
LOG_COLS = ["run_at", "name", "step", "result", "prev_ref_month", "ref_month", "post_months", "calls", "credits", "note"]
CH_COLS = ["keyword", "role", "prev_ref_month", "ref_month", "prev_post_months", "post_months", "prev_lift", "lift",
           "delta_lift_pp", "prev_post_yoy", "post_yoy", "delta_post_yoy_pp", "change", "label"]
CONCL_KEYS = ["role", "lift", "lift_status", "post_yoy", "yoy_status", "pre_avg", "post_avg", "post_months",
              "excess_vs_category_pp", "seasonal_flag", "judge_basis"]


def shift(m, n):
    y, mo = int(m[:4]), int(m[5:7])
    t = y * 12 + mo - 1 + n
    return f"{t // 12}-{t % 12 + 1:02d}"


def now_str(a):
    return a.now or dt.datetime.now().strftime("%Y-%m-%d %H:%M")


def read_csv(p):
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(p, cols, rows):
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})


def free_name(store, stem, ext):
    """stem.ext, else stem_r2.ext, _r3 … — never overwrite."""
    p = store / f"{stem}{ext}"
    n = 2
    while p.exists():
        p = store / f"{stem}_r{n}{ext}"
        n += 1
    return p


def state_files(store):
    """campaign.json (earliest) and campaign_YYYY-MM[_rN].json, oldest first."""
    out = []
    for p in store.glob("campaign*.json"):
        m = re.fullmatch(r"campaign(?:_(\d{4}-\d{2})(?:_r(\d+))?)?\.json", p.name)
        if m:
            out.append(((m.group(1) or "", int(m.group(2) or 1)), p))
    return [p for _, p in sorted(out)]


def load_state(store):
    fs = state_files(store)
    if not fs:
        sys.exit(f"no_campaign: no campaign.json in {store} — run the before/after in chat first and save it (init)")
    return json.loads(fs[-1].read_text(encoding="utf-8")), fs[-1]


def log_rows(store):
    rows = []
    for p in sorted(store.glob("run_log*.csv")):
        rows += read_csv(p)
    return rows


def write_log(store, a, step, result, prev="", ref="", post="", calls=0, credits=0, note="", name=""):
    stamp = re.sub(r"[^0-9]", "", now_str(a))[:12]
    stem = f"run_log_{stamp[:8]}-{stamp[8:12]}"
    p, n = store / f"{stem}.csv", 2
    while p.exists():
        p = store / f"{stem}_{n}.csv"
        n += 1
    write_csv(p, LOG_COLS, [dict(run_at=now_str(a), name=name, step=step, result=result, prev_ref_month=prev, ref_month=ref,
                                 post_months=post, calls=calls, credits=credits, note=note)])
    return p


def conclusion_of(ba_rows):
    out = {}
    for r in ba_rows:
        if r.get("match_status") == "unreturned" or r.get("role") == "extra_return" or r.get("dup_of"):
            continue
        out[r["keyword"]] = {k: r.get(k, "") for k in CONCL_KEYS}
    return out


def pct(v):
    return "" if v in ("", None) else f"{float(v) * 100:+.1f}%"


def months_filled(summary):
    s = summary.get("post_status") or ""
    if s == "complete":
        return POST_WINDOW
    m = re.match(r"provisional_(\d)of3", s)
    return int(m.group(1)) if m else 0


def probe_keyword(plan):
    kws = plan.get("keywords") or []
    for role in ("brand", "keyword", "product", "combo"):
        for k in kws:
            if k["role"] == role:
                return k["keyword"]
    return kws[0]["keyword"] if kws else ""


CLOSING = {
    "ko": "후 구간 3개월 중 {n}개월만 차서 결론이 더 바뀔 수 있어요. 새 달이 들어올 때마다 이 표를 다시 계산하고 3/3이 되면 스스로 끝나는 월 1회 예약을 만들어 드릴까요?",
    "en": "Only {n} of the 3 post months are in, so this may still move. Want a monthly scheduled run that redoes this table as each month arrives and stops by itself at 3/3?",
    "ja": "事後3か月のうち{n}か月分しかないため、結論はまだ変わる可能性があります。新しい月が入るたびにこの表を再計算し、3/3で自動的に終わる月1回の予約を作成しましょうか？",
}
HEADER_MARK = {"ko": "잠정 ({n}/3개월)", "en": "provisional ({n}/3 months)", "ja": "暫定（{n}/3か月）"}
REPLY_FILES = ["table.xlsx", "before_after.csv", "monthly.csv", "issues.csv", "spikes.csv", "month_check.csv", "candidates.csv"]


def uploads(paths):
    print("upload: " + " · ".join(p.name for p in paths))


# ── commands ──────────────────────────────────────────────────────────────────────────────────────
def cmd_init(a):
    store = pathlib.Path(a.store)
    store.mkdir(parents=True, exist_ok=True)
    out = pathlib.Path(a.outdir)
    plan = json.loads(pathlib.Path(a.plan).read_text(encoding="utf-8"))
    summ = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    if summ.get("decision") not in ("proceed",) or not summ.get("base_month"):
        print(f"not_tracked · decision {summ.get('decision')} — follow-up tracking needs a before/after with a base month")
        return 3
    ba = read_csv(out / "before_after.csv")
    ref, n = summ["ref_month"], months_filled(summ)
    state = {
        "schema": SCHEMA, "name": a.name, "created_at": now_str(a), "gl": summ.get("gl") or plan.get("gl"),
        "base_month": summ["base_month"], "base_basis": summ.get("base_basis") or "",
        "campaign_end": plan.get("campaign_end") or "", "brand": plan.get("brand") or "",
        "aliases": plan.get("aliases") or [], "events": plan.get("events") or [], "products": plan.get("products") or [],
        "categories": plan.get("categories") or [], "competitors": plan.get("competitors") or [],
        "keywords": plan.get("keywords") or [], "probe_keyword": probe_keyword(plan),
        "issue_seed": (plan.get("issue") or {}).get("seed") or "",
        "post_window": POST_WINDOW, "last_ref_month": ref, "post_months_filled": n,
        "status": "complete" if n >= POST_WINDOW else "tracking",
        "issues_through": ref, "conclusion": conclusion_of(ba), "label": "actual_data",
    }
    p = store / "campaign.json"
    if p.exists():
        sys.exit(f"exists: {p} — a campaign is already saved in this folder; use a new work folder")
    p.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    t = free_name(store, f"before_after_{ref}", ".csv")
    shutil.copyfile(out / "before_after.csv", t)
    lg = write_log(store, a, "init", state["status"], "", ref, n, a.calls, a.credits, name=a.name)
    print(f"campaign '{a.name}' · base_month {state['base_month']} · ref_month {ref} · post {n}/{POST_WINDOW} · status {state['status']}")
    # What the reply must carry — printed here so the reply does not depend on the model remembering STEP 5.
    files = [out.resolve() / f for f in REPLY_FILES if (out / f).exists()] + [p.resolve()]
    print("reply_files: " + " | ".join(str(f) for f in files))
    if state["status"] == "tracking":
        mark = HEADER_MARK[a.lang].format(n=n)
        line = CLOSING[a.lang].format(n=n)
        print(f"table_header_mark: {mark}")
        print(f"closing_line: {line}")
        (store / "closing_line.txt").write_text(line + "\n", encoding="utf-8")
        print("→ put table_header_mark in the core table's header, and closing_line as the very last line of the reply, verbatim")
    else:
        print("closing_line: (none — post window complete, no offer)")
    uploads([p, t, lg])
    return 0


def cmd_status(a):
    store = pathlib.Path(a.store)
    st, p = load_state(store)
    logs = log_rows(store)
    last = logs[-1] if logs else {}
    print(f"campaign '{st['name']}' · state {p.name} · base_month {st['base_month']} · last_ref_month {st['last_ref_month']} · "
          f"post {st['post_months_filled']}/{st['post_window']} · status {st['status']} · probe '{st['probe_keyword']}'")
    if last:
        print(f"last run {last.get('run_at')} · {last.get('step')} · {last.get('result')}" +
              (f" · {last.get('note')}" if last.get("note") else ""))
    if last.get("result") == "failed":
        print("resume_from: probe — the last run failed and changed nothing; this run starts again from the ref-month check")
    if st["status"] == "complete":
        print("complete — no call. Tell the user the tracking is finished and the scheduled task can be turned off")
        lg = write_log(store, a, "status", "already_complete", st["last_ref_month"], st["last_ref_month"],
                       st["post_months_filled"], name=st["name"]) if a.log else None
        if lg:
            uploads([lg])
        return 12
    return 0


def cmd_probe_params(a):
    st, _ = load_state(pathlib.Path(a.store))
    params = {"keywords": [st["probe_keyword"]], "gl": st["gl"], "data_type": "ads_info"}
    pathlib.Path(a.out).write_text(json.dumps(params, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    print(f"probe '{st['probe_keyword']}' · gl {st['gl']} · 1 call ≈ {UNIT_COST} Lima → {a.out}")
    return 0


def last_month_of(path):
    obj = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    rows = obj if isinstance(obj, list) else (obj.get("data") or [])
    ms = [r["month"][:7] for d in rows if isinstance(d, dict) for r in (d.get("monthly_volume") or [])
          if r.get("month") and r.get("total") is not None]
    return max(ms) if ms else ""


def cmd_probe(a):
    store = pathlib.Path(a.store)
    st, _ = load_state(store)
    ref, prev = last_month_of(a.probe), st["last_ref_month"]
    if not ref:
        lg = write_log(store, a, "probe", "failed", prev, "", st["post_months_filled"], 1, a.credits,
                       "probe returned no monthly value", name=st["name"])
        print("failed · the probe keyword returned no monthly value — logged, nothing changed")
        uploads([lg])
        return 4
    if ref <= prev:
        lg = write_log(store, a, "probe", "no_new_month", prev, ref, st["post_months_filled"], 1, a.credits, name=st["name"])
        print(f"no_new_month · ref_month {ref} = last {prev} — stop here (no full query, no notice)")
        uploads([lg])
        return 10
    print(f"new_month · {prev} → {ref} — next: plan → keyword_info (all keywords) → before_after.py → issues → update")
    return 0


def cmd_plan(a):
    """plan.json for the regular run: the saved keywords and base month; issue window = the months after last_ref_month."""
    st, _ = load_state(pathlib.Path(a.store))
    today = a.today or dt.date.today().isoformat()
    frm = shift(st["issues_through"] or st["last_ref_month"], 1)
    out = pathlib.Path(a.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    kws = st["keywords"]
    plan = {
        "schema": "cba-plan/v1", "mode": "base", "gl": st["gl"], "today": today,
        "brand": st.get("brand"), "aliases": st.get("aliases", []), "events": st.get("events", []),
        "products": st.get("products", []), "launch": False, "categories": st.get("categories", []),
        "category_suggested": False, "competitors": st.get("competitors", []),
        "base_month": st["base_month"], "base_day": None, "base_straddle": False,
        "campaign_end": st.get("campaign_end") or None, "month": None, "keywords": kws,
        "batches": [[k["keyword"] for k in kws]], "data_type": "ads_info",
        "issue": {"seed": st.get("issue_seed"), "target_month": st["base_month"], "window_from": frm, "status": "follow_up",
                  "sort": "date", "order": "asc", "limit": 100, "pages_max": 1},
        "estimate": {"keyword_info_calls": 1, "trend_finder_calls": [0, 1], "lima": [UNIT_COST, 2 * UNIT_COST],
                     "unit_cost": UNIT_COST},
        "follow_up": {"name": st["name"], "last_ref_month": st["last_ref_month"]},
    }
    out.write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    params = {"keywords": [k["keyword"] for k in kws], "gl": st["gl"], "data_type": "ads_info"}
    (out.parent / "params_kw.json").write_text(json.dumps(params, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    print(f"plan · {len(kws)} keywords · base_month {st['base_month']} · issues from {frm}-01 (new months only, 1 page)")
    print(f"estimate: keyword_info 1 call + trend_finder 0-1 call = about {UNIT_COST}-{2 * UNIT_COST} Lima → {out} · params_kw.json")
    return 0


def change_code(prev, cur):
    pl, cl = prev.get("lift", ""), cur.get("lift", "")
    if pl == "" and cl == "":
        return "not_computable"
    if pl == "":
        return "now_computable"
    if cl == "":
        return "no_longer_computable"
    pl, cl = float(pl), float(cl)
    if (pl > 0) != (cl > 0) and pl != 0 and cl != 0:
        return "sign_flip"
    return "big_change" if abs(cl - pl) >= BIG_CHANGE else "small_change"


def cmd_update(a):
    store = pathlib.Path(a.store)
    st, _ = load_state(store)
    out = pathlib.Path(a.outdir)
    summ = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    ref, prev = summ.get("ref_month") or "", st["last_ref_month"]
    if summ.get("decision") == "empty_data" or not ref:
        lg = write_log(store, a, "compute", "failed", prev, "", st["post_months_filled"], a.calls, a.credits,
                       "empty_data", name=st["name"])
        print("failed · empty response — campaign state unchanged")
        uploads([lg])
        return 4
    if ref <= prev:
        lg = write_log(store, a, "compute", "not_new_month", prev, ref, st["post_months_filled"], a.calls, a.credits,
                       "only the probe keyword had the new month", name=st["name"])
        print(f"not_new_month · the table's common ref month {ref} = last {prev} — no new state; check again next run")
        uploads([lg])
        return 11
    if summ.get("base_month") != st["base_month"]:
        sys.exit(f"base_mismatch: table base {summ.get('base_month')} ≠ campaign base {st['base_month']} — use follow_up.py plan")
    ba = read_csv(out / "before_after.csv")
    cur = conclusion_of(ba)
    n = months_filled(summ)
    ch_rows = []
    for kw, c in cur.items():
        p = st["conclusion"].get(kw, {})
        code = change_code(p, c) if p else "new_row"
        d = lambda x, y: round((float(y) - float(x)) * 100, 1) if x not in ("", None) and y not in ("", None) else ""
        ch_rows.append(dict(keyword=kw, role=c.get("role"), prev_ref_month=prev, ref_month=ref,
                            prev_post_months=st["post_months_filled"], post_months=c.get("post_months"),
                            prev_lift=p.get("lift", ""), lift=c.get("lift"), delta_lift_pp=d(p.get("lift", ""), c.get("lift")),
                            prev_post_yoy=p.get("post_yoy", ""), post_yoy=c.get("post_yoy"),
                            delta_post_yoy_pp=d(p.get("post_yoy", ""), c.get("post_yoy")), change=code, label="actual_data"))
    new = dict(st, last_ref_month=ref, post_months_filled=n, status="complete" if n >= POST_WINDOW else "tracking",
               conclusion=cur, updated_at=now_str(a), previous_ref_month=prev)
    if a.issues:
        new["issues_through"] = ref
    files = []
    sp = free_name(store, f"campaign_{ref}", ".json")
    sp.write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding="utf-8")
    files.append(sp)
    t = free_name(store, f"before_after_{ref}", ".csv")
    shutil.copyfile(out / "before_after.csv", t)
    files.append(t)
    c = free_name(store, f"changes_{ref}", ".csv")
    write_csv(c, CH_COLS, ch_rows)
    files.append(c)
    if a.issues and pathlib.Path(a.issues).exists():
        i = free_name(store, f"issues_{ref}", ".csv")
        shutil.copyfile(a.issues, i)
        files.append(i)
    files.append(write_log(store, a, "update", new["status"], prev, ref, n, a.calls, a.credits, name=st["name"]))
    print(f"updated · ref_month {prev} → {ref} · post {n}/{POST_WINDOW} · status {new['status']}")
    for r in ch_rows:
        print(f"  {r['keyword']} ({r['role']}) lift {pct(r['prev_lift']) or '—'} → {pct(r['lift']) or '—'}"
              f" · post_yoy {pct(r['prev_post_yoy']) or '—'} → {pct(r['post_yoy']) or '—'} · {r['change']}")
    if new["status"] == "complete":
        print("complete — give the final report and tell the user to turn the scheduled task off")
    else:
        print(f"provisional_{n}of3 — the table stays provisional until 3/3")
    uploads(files)
    return 0


def cmd_log(a):
    store = pathlib.Path(a.store)
    st, _ = load_state(store)
    lg = write_log(store, a, a.step, a.result, st["last_ref_month"], "", st["post_months_filled"], a.calls, a.credits,
                   a.note or "", name=st["name"])
    print(f"logged · {a.step} {a.result} — campaign state unchanged; the next run starts again from the ref-month check")
    uploads([lg])
    return 0


CLOUD_OUTPUTS = "/mnt/user-data/outputs"   # claude.ai and similar cloud hosts: the folder the user can download from


def cmd_workdir(a):
    """Print a new work folder: under $WORKDIR if set, else the cloud host's outputs folder if writable, else the current folder."""
    import os
    base = os.environ.get("WORKDIR") or (CLOUD_OUTPUTS if os.path.isdir(CLOUD_OUTPUTS) and os.access(CLOUD_OUTPUTS, os.W_OK) else os.getcwd())
    w = pathlib.Path(base) / "cba_work" / (a.stamp or dt.datetime.now().strftime("%Y%m%d-%H%M"))
    w.mkdir(parents=True, exist_ok=True)
    print(w.resolve())
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--store", required=True, help="the folder that holds campaign.json (work folder, local or fetched Drive files)")
    common.add_argument("--now", help="YYYY-MM-DD HH:MM (default: now) · tests pass a fixed time")
    w = sub.add_parser("workdir")
    w.add_argument("--stamp", help="YYYYMMDD-HHMM (default: now)")
    p = sub.add_parser("init", parents=[common])
    p.add_argument("--plan", required=True)
    p.add_argument("--outdir", default="out")
    p.add_argument("--name", required=True)
    p.add_argument("--lang", choices=("ko", "en", "ja"), default="ko", help="the user's language (closing_line · table_header_mark)")
    p.add_argument("--calls", type=int, default=0)
    p.add_argument("--credits", type=int, default=0)
    p = sub.add_parser("status", parents=[common])
    p.add_argument("--log", action="store_true", help="write a run_log line when already complete (scheduled run)")
    p = sub.add_parser("probe-params", parents=[common])
    p.add_argument("-o", "--out", default="params_probe.json")
    p = sub.add_parser("probe", parents=[common])
    p.add_argument("--probe", required=True)
    p.add_argument("--credits", type=int, default=UNIT_COST)
    p = sub.add_parser("plan", parents=[common])
    p.add_argument("--today")
    p.add_argument("-o", "--out", default="plan.json")
    p = sub.add_parser("update", parents=[common])
    p.add_argument("--outdir", default="out")
    p.add_argument("--issues")
    p.add_argument("--calls", type=int, default=0)
    p.add_argument("--credits", type=int, default=0)
    p = sub.add_parser("log", parents=[common])
    p.add_argument("--step", required=True)
    p.add_argument("--result", default="failed")
    p.add_argument("--note")
    p.add_argument("--calls", type=int, default=0)
    p.add_argument("--credits", type=int, default=0)
    a = ap.parse_args()
    return {"workdir": cmd_workdir, "init": cmd_init, "status": cmd_status, "probe-params": cmd_probe_params, "probe": cmd_probe,
            "plan": cmd_plan, "update": cmd_update, "log": cmd_log}[a.cmd](a)


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
