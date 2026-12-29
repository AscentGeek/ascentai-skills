#!/usr/bin/env python3
"""run_state.py · registration, the run ID, saving each serp call as it ends, resuming, and finishing a run.

A monthly run calls serp once per registered keyword, one after another (one call at a time). A long run can stop half
way (a scheduled task's time limit, a lost connection, `Too Many Requests`). So every finished call is saved at once to
partial_<run_id>.jsonl, and a later run with the same run ID calls only the keywords that are not done. A partial result
never changes the baseline or the latest snapshot.

Storage is add-only (a Drive connector can only add files): every file is new, nothing is edited or deleted.

    aio_watch.json · watchlist.csv · aio_dict.json (aio_dict_vN.json after changes)       registration
    partial_<run>.jsonl (+ partial_<run>_c010.jsonl … checkpoints to upload every 10 calls)  progress of a run
    aio_snapshot_baseline.json · aio_snapshot_<YYYY-MM>.json                              valid run results (raw bodies kept)
    aio_changes_<run>.csv · aio_keywords_<run>.csv · aio_evidence_<run>.csv · aio_owned_urls_<run>.csv · aio_domains_<run>.csv
    aio_summary_<run>.json · aio_trend_<run>.csv (all rows so far) · table_<run>.xlsx
    run_log_<YYYYMMDD-HHMM>.csv                                                           one per finish/log (same minute: _2)

Run ID: `baseline` (right after registration), then the month of the run (YYYY-MM). A month already finished (ok or
no_new_snapshot) is not run again (exit 12) unless --rerun (→ YYYY-MM_r2). A failed or partial month is resumed.

    WORK="$(python3 run_state.py workdir)"
    python3 run_state.py register --store <folder> --name "<name>" --dict aio_dict.json --keywords out/aio_keywords.csv --top 30
    python3 run_state.py start  --store <folder> [--today 2027-01-05]       # prints run_id · done · left · exit 12 = already done
    python3 run_state.py next   --store <folder> --run <id> -o params_serp.json   # exit 10 = nothing left
    python3 run_state.py save   --store <folder> --run <id> --keyword "<k>" --envelope '<response fields>' [--file serp_dl.json]
    python3 run_state.py save   --store <folder> --run <id> --keyword "<k>" --record <cached record.json>
    python3 run_state.py save   --store <folder> --run <id> --keyword "<k>" --failed "<the tool's own reason>"
    python3 run_state.py finish --store <folder> --run <id> --lang ko [--xlsx]    # exit 3 partial · 5 failed · 0 otherwise
    python3 run_state.py log    --store <folder> --run <id> --status partial --note "<reason>"

`finish` prints scope_line / summary_line / closing_line (copy verbatim) and `upload:` — the new files to put in storage.
"""
import argparse, csv, datetime as dt, json, os, pathlib, re, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from aio_parse import parse_serp, norm, read_watch, observation, VALID, SERP_UNIT_COST  # noqa: E402
import aio_check as AC  # noqa: E402
import aio_diff as AD  # noqa: E402
import domain_alias as DA  # noqa: E402
import summary as SM  # noqa: E402
import trend as TR  # noqa: E402
import aio_fulltext as FT  # noqa: E402
from aio_evidence import write_csv, owned_urls, fix_items, EV_COLS, URL_COLS  # noqa: E402

CLOUD_OUTPUTS = "/mnt/user-data/outputs"
WATCH_SCHEMA = "aio-watch/v1"
RECOMMENDED, MAX_KEYWORDS = 30, 50         # 50 is the cap until the T7 measurement says otherwise   [assumption]
CHECKPOINT = 10
LOG_COLS = ["run_id", "run_at", "status", "registered", "new_baseline", "refreshed", "same", "regressed", "no_snapshot", "error",
            "comparable", "calls", "credits", "retry_calls", "remaining", "dict_version", "note"]
WATCH_COLS = ["keyword", "variants", "group", "volume", "volume_month", "added"]


def now(a):
    return getattr(a, "now", None) or dt.datetime.now().strftime("%Y-%m-%d %H:%M")


def today(a):
    return getattr(a, "today", None) or now(a)[:10]


def free_name(store, stem, ext):
    p, n = store / f"{stem}{ext}", 2
    while p.exists():
        p, n = store / f"{stem}_r{n}{ext}", n + 1
    return p


def read_csv(p):
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ───────────────────────── registration
def watch(store):
    p = pathlib.Path(store) / "aio_watch.json"
    if not p.is_file():
        sys.exit(f"no_registration: no aio_watch.json in {store} — run the first diagnosis and register first")
    return json.loads(p.read_text(encoding="utf-8"))


def watch_rows(store):
    w = watch(store)
    return read_watch(pathlib.Path(store) / w.get("keywords_csv", "watchlist.csv"))


def current_dict(store):
    p = DA.latest_dict(store)
    if not p:
        sys.exit(f"no_dict: no aio_dict.json in {store}")
    return DA.load(p)


def run_logs(store):
    rows = []
    for p in sorted(pathlib.Path(store).glob("run_log_*.csv")):
        rows += read_csv(p)
    return rows


def completed_runs(store):
    out = []
    for r in run_logs(store):
        if r.get("status") in ("ok", "no_new_snapshot") and r["run_id"] not in out:
            out.append(r["run_id"])
    return sorted(out, key=AD.run_key)


def write_log(store, a, row):
    stamp = re.sub(r"[^0-9]", "", now(a))[:12]
    stem = f"run_log_{stamp[:8]}-{stamp[8:12]}"
    p, n = store / f"{stem}.csv", 2
    while p.exists():
        p, n = store / f"{stem}_{n}.csv", n + 1
    write_csv(p, LOG_COLS, [dict(row, run_at=now(a))])
    return p


def cmd_workdir(a):
    base = os.environ.get("WORKDIR") or (CLOUD_OUTPUTS if os.path.isdir(CLOUD_OUTPUTS) and os.access(CLOUD_OUTPUTS, os.W_OK) else os.getcwd())
    w = pathlib.Path(base) / "aio_work" / (a.stamp or dt.datetime.now().strftime("%Y%m%d-%H%M"))
    w.mkdir(parents=True, exist_ok=True)
    print(w.resolve())


def cmd_register(a):
    store = pathlib.Path(a.store)
    store.mkdir(parents=True, exist_ok=True)
    d = DA.load(a.dict)
    rows = read_csv(a.keywords) if a.keywords else []
    mode = "list" if a.list else "seed"
    if a.list:   # keyword list mode: the user's own list, in its order, no volume (this skill never gives volumes)
        a.add = [r["keyword"] for r in read_csv(a.list) if r.get("keyword")] + list(a.add)
    terms = [norm(t) for _, p, ts in DA.brand_terms(d) if p != "none" for t in ts]

    def vol(r):
        try:
            return int(float(r.get("volume") or 0))
        except ValueError:
            return 0
    pool = [r for r in rows if r.get("state") == "aio_present"]
    if a.pick:
        want = {norm(k) for k in a.pick}
        chosen = [r for r in rows if norm(r["keyword"]) in want]
    else:
        chosen = sorted(pool, key=lambda r: -vol(r))[:a.top]
    out, seen = [], set()
    for r in chosen:
        if norm(r["keyword"]) in seen:
            continue
        seen.add(norm(r["keyword"]))
        out.append({"keyword": r["keyword"], "variants": "|".join(x.split(" (")[0] for x in (r.get("variants") or "").split(" | ") if x),
                    "group": "brand" if any(t in norm(r["keyword"]) for t in terms) else "generic",
                    "volume": vol(r) or "", "volume_month": a.volume_month or today(a)[:7], "added": today(a)})
    for k in a.add:
        if norm(k) not in seen:
            seen.add(norm(k))
            out.append({"keyword": k, "variants": "", "group": "brand" if any(t in norm(k) for t in terms) else "generic",
                        "volume": "", "volume_month": "", "added": today(a)})
    if not out:
        sys.exit("empty_watch: no keyword to register")
    if len(out) > MAX_KEYWORDS and mode == "list":
        print(f"over_cap: {len(out) - MAX_KEYWORDS} keywords after the first {MAX_KEYWORDS} are not registered (list order kept)")
        out = out[:MAX_KEYWORDS]
    if len(out) > MAX_KEYWORDS:
        sys.exit(f"too_many: {len(out)} keywords > {MAX_KEYWORDS} — keep {RECOMMENDED} (recommended) and register the rest separately")
    write_csv(store / "watchlist.csv", WATCH_COLS, out)
    dp = store / "aio_dict.json"
    if pathlib.Path(a.dict).resolve() != dp.resolve():
        shutil.copyfile(a.dict, dp)
    w = {"schema": WATCH_SCHEMA, "name": a.name, "gl": a.gl or (json.loads(pathlib.Path(a.obs).read_text())["gl"] if a.obs else "kr"),
         "device": "mobile", "owner": AC.owner_name(d), "dict": "aio_dict.json", "dict_version": d["version"],
         "keywords_csv": "watchlist.csv", "volume_basis": {"month": a.volume_month or today(a)[:7], "source": "ai_overview"},
         "baseline": "aio_snapshot_baseline.json", "created": today(a), "storage": a.storage, "mode": mode}
    if mode == "list":
        w["volume_basis"] = {"month": "", "source": "none — keyword list mode (no volume; see lm-search-volume-tracker)"}
    (store / "aio_watch.json").write_text(json.dumps(w, ensure_ascii=False, indent=1), encoding="utf-8")
    n = len(out)
    print(f"registered {n} keywords ({'recommended' if n <= RECOMMENDED else 'over the recommended 30'}) · gl {w['gl']} · dict v{d['version']}")
    if mode == "list":
        print(f"estimate: keyword list mode · serp {n} × {SERP_UNIT_COST} = {n * SERP_UNIT_COST:.1f} credits now — this run is the first "
              f"diagnosis and the baseline (no ai_overview) · then each month {n * SERP_UNIT_COST:.1f} (retries counted apart)")
    else:
        print(f"estimate: baseline now serp {n} × {SERP_UNIT_COST} = {n * SERP_UNIT_COST:.1f} credits · then each month {n * SERP_UNIT_COST:.1f} "
              f"(retries counted apart) · first diagnosis + baseline = {2 + n * SERP_UNIT_COST:.1f}")
    print("run_id: baseline")
    print(f"upload: {store / 'aio_watch.json'} {store / 'watchlist.csv'} {dp}")


# ───────────────────────── progress of a run
def partial_lines(store, run):
    lines = []
    for p in sorted(pathlib.Path(store).glob(f"partial_{run}*.jsonl")):
        if not re.fullmatch(rf"partial_{re.escape(run)}(?:_c\d+)?\.jsonl", p.name):
            continue
        for ln in p.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                try:
                    lines.append(json.loads(ln))
                except json.JSONDecodeError:
                    pass
    return lines


def progress(store, run, rows):
    """done (keyword → last ok line, else last error line) · left (no ok line) · pending (to call now) · calls · credits · retries.
    A keyword whose call failed is retried once in the same attempt; errors written before this run's last run_log
    (an earlier, stopped attempt) do not count against that retry."""
    lines = partial_lines(store, run)
    uniq, by_kw = {}, {}
    for x in lines:
        key = (x["keyword"], x.get("call_at"))
        if key in uniq:
            continue
        uniq[key] = x
        by_kw.setdefault(x["keyword"], []).append(x)
    last_log = max([r["run_at"] for r in run_logs(store) if r.get("run_id") == run] or [""])
    done, left, pending = {}, [], []
    for w in rows:
        xs = by_kw.get(w["keyword"], [])
        ok = [x for x in xs if x["obs"]["state"] != "error"]
        if xs:
            done[w["keyword"]] = (ok or xs)[-1]
        if ok:
            continue
        left.append(w["keyword"])
        recent_err = [x for x in xs if (x.get("call_at") or "") > last_log]
        if len(recent_err) < 2:
            pending.append(w["keyword"])
    credits = sum(float(x.get("credits") or 0) for x in uniq.values())
    retry = sum(max(0, len(xs) - 1) for xs in by_kw.values())
    return done, left, pending, len(uniq), credits, retry


def run_id_for(store, a):
    snaps = [p.name for p in pathlib.Path(store).glob("aio_snapshot_baseline*.json")]
    if not snaps:
        return "baseline"
    month = today(a)[:7]
    done = completed_runs(store)
    rid = month
    w = watch(store)
    if w.get("mode") == "list" and "baseline" in done and not a.rerun:
        # keyword list mode: the baseline is the first diagnosis — its month counts as checked (no second call the same month)
        base_month = next((r["run_at"][:7] for r in run_logs(store) if r.get("run_id") == "baseline" and r.get("status") == "ok"), "")
        if base_month == month:
            return None
    if rid in done:
        if not a.rerun:
            return None
        n = 2
        while f"{month}_r{n}" in done:
            n += 1
        rid = f"{month}_r{n}"
    return rid


def cmd_start(a):
    store = pathlib.Path(a.store)
    rows = watch_rows(store)
    rid = a.run or run_id_for(store, a)
    if rid is None:
        print(f"already_done: {today(a)[:7]} finished — no call (use --rerun only when the user asks)")
        return 12
    done, left, pending, calls, credits, retry = progress(store, rid, rows)
    print(f"run_id: {rid}")
    print(f"registered {len(rows)} · done {len(rows) - len(left)} · left {len(left)} · calls so far {calls} · credits so far {credits:.1f}")
    print(f"estimate: serp {len(pending)} × {SERP_UNIT_COST} = {len(pending) * SERP_UNIT_COST:.1f} credits · one call at a time")
    if pending:
        print(f"next: {pending[0]}")
    else:
        print("done: nothing to call — run finish")
    return 0


def cmd_next(a):
    store = pathlib.Path(a.store)
    w = watch(store)
    rows = watch_rows(store)
    done, left, pending, *_ = progress(store, a.run, rows)
    if not pending:
        print("done: nothing left to call — run finish")
        return 10
    k = pending[0]
    p = {"keyword": k.lower() if re.fullmatch(r"[\x00-\x7f]+", k) else k, "gl": w["gl"], "features": ["ai_overview"]}
    pathlib.Path(a.out).write_text(json.dumps(p, ensure_ascii=False), encoding="utf-8")
    dl = pathlib.Path("dl")
    dl.mkdir(exist_ok=True)
    _, _, _, calls, _, _ = progress(store, a.run, rows)
    print(f"next: {k} ({len(rows) - len(left) + 1}/{len(rows)}) → {a.out}")
    print(f"download_to: dl/serp_{a.run}_{calls + 1:03d}.json   (one file per call — keeps every sha256 checkable)")
    return 0


def cmd_save(a):
    store = pathlib.Path(a.store)
    w = watch(store)
    rows = watch_rows(store)
    keys = {norm(r["keyword"]): r["keyword"] for r in rows}
    k = keys.get(norm(a.keyword))
    if not k:
        sys.exit(f"not_registered: «{a.keyword}» is not in watchlist.csv")
    if a.failed:
        env = {"result": "FAILED", "reason": a.failed, "_call_failed": True}
        o = parse_serp(k, w["gl"], env, [])
        credits = 0.0
        record = None
    else:
        if a.record:
            env = json.loads(pathlib.Path(a.record).read_text(encoding="utf-8"))
            blocks = env.get("data") or []
        else:
            env = json.loads(a.envelope) if a.envelope else {}
            if a.envelope_file:
                env = json.loads(pathlib.Path(a.envelope_file).read_text(encoding="utf-8"))
            blocks = None
            if a.file:
                blocks = json.loads(pathlib.Path(a.file).read_text(encoding="utf-8"))
                if isinstance(blocks, dict):
                    env = env or blocks
                    blocks = blocks.get("data") or []
            elif "data" in env:
                blocks = env.get("data") or []
            else:
                blocks = []
        env.pop("download", None)
        o = parse_serp(k, w["gl"], env, blocks)
        credits = float(((env.get("cost_detail") or {}).get("total_cost")) or 0) if not a.record else 0.0
        record = dict(env, data=blocks)
    line = {"keyword": k, "call_at": now(a) + f":{len(partial_lines(store, a.run))}", "credits": credits, "obs": o}
    p = store / f"partial_{a.run}.jsonl"
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    if record is not None and a.record_out:
        pathlib.Path(a.record_out).write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
    done, left, pending, calls, cr, retry = progress(store, a.run, rows)
    print(f"saved {k}: {o['state']} · collected_at {o['collected_at']} · {len(rows) - len(left)}/{len(rows)} done · credits {cr:.1f}")
    if calls % CHECKPOINT == 0 or not pending:
        cp = store / f"partial_{a.run}_c{calls:03d}.jsonl"
        if not cp.exists():
            shutil.copyfile(p, cp)
        print(f"upload: {cp}")
    if pending:
        print(f"next: {pending[0]}")
    else:
        print("done: nothing left to call — run finish")
    return 0


def checkpoint(store, run, calls):
    """A new checkpoint file holding every line so far (storage is add-only) — uploaded when a run stops."""
    p = store / f"partial_{run}.jsonl"
    if not p.is_file() or not calls:
        return None
    cp = store / f"partial_{run}_c{calls:03d}.jsonl"
    if not cp.exists():
        shutil.copyfile(p, cp)
    return cp


# ───────────────────────── finish
def summary_of(store, a, rid, cur_obs, d, rows):
    records, changes, result = AD.compare(store, rid, cur_obs, d, rows, completed_runs(store), run_month=today(a)[:7])
    for o in cur_obs:
        o["volume"] = next((w.get("volume") for w in rows if w["keyword"] == o["keyword"]), o.get("volume"))
    s = AC.summarize(records, d, "monitor", today(a))
    s.update({"run_id": rid, "result": result, "owner": AC.owner_name(d), "list_mode": watch(store).get("mode") == "list"})
    return records, changes, s


def cmd_finish(a):
    store = pathlib.Path(a.store)
    w = watch(store)
    rows = watch_rows(store)
    d = current_dict(store)
    rid = a.run
    done, left, pending, calls, credits, retry = progress(store, rid, rows)
    missing = [r["keyword"] for r in rows if r["keyword"] not in done]
    base = {"run_id": rid, "registered": len(rows), "calls": calls, "credits": f"{credits:.1f}", "retry_calls": retry,
            "dict_version": d["version"]}
    uploads = []
    if missing:
        left = missing
        lp = write_log(store, a, dict(base, status="partial", remaining=len(left), note="resume with the same run_id"))
        got = sorted(x["obs"]["collected_at"] for x in done.values() if x["obs"].get("collected_at"))
        s = {"status": "partial", "run_id": rid, "done": len(rows) - len(left), "left": len(left), "gl": w["gl"], "run_date": today(a),
             "result": {"registered": len(rows)}, "collected_min": got[0] if got else None, "collected_max": got[-1] if got else None}
        lines, closing, code = SM.monthly_lines(s, a.lang)
        SM.emit(lines, closing, code)
        cp = checkpoint(store, rid, calls)
        print(f"upload: {lp}" + (f" {cp}" if cp else ""))
        print(f"status: partial · left {len(left)} — the next run with run_id {rid} calls only those")
        return 3
    cur = [done[r["keyword"]]["obs"] for r in rows if r["keyword"] in done]
    if not cur or all(o["state"] == "error" for o in cur):
        why = next((o.get("error") for o in cur if o.get("error")), "no result")
        lp = write_log(store, a, dict(base, status="failed", error=len(cur), remaining=0, note=why))
        s = {"status": "failed", "run_id": rid, "gl": w["gl"], "run_date": today(a), "result": {"registered": len(rows)},
             "error_reason": why, "collected_min": None, "collected_max": None}
        SM.emit(*SM.monthly_lines(s, a.lang))
        print(f"upload: {lp}")
        print("status: failed — tell the user now; baseline and snapshots unchanged")
        return 5
    records, changes, s = summary_of(store, a, rid, cur, d, rows)
    r = s["result"]
    status = "ok"
    if rid != "baseline" and r["refreshed"] == 0 and r["new_baseline"] == 0:
        status = "no_new_snapshot"
    s["status"] = status
    s["next_month"] = AD_next_month(today(a))
    s["dict_version"] = d["version"]
    trow = TR.trend_row(s, status, now(a))
    trend = TR.read_trend(store) + [{k: str(v) for k, v in trow.items()}]
    tp = free_name(store, f"aio_trend_{rid}", ".csv")
    write_csv(tp, TR.TREND_COLS, trend)
    uploads.append(tp)
    logrow = dict(base, status=status, remaining=0, **{k: r[k] for k in ("new_baseline", "refreshed", "same", "regressed",
                                                                          "no_snapshot", "error", "comparable")})
    if status == "no_new_snapshot":
        # proof of the run for the quiet month (state · freshness · stored date per keyword, with the evidence rows behind
        # its flags) — not a snapshot: the baseline and the latest snapshot stay as they are
        ev = AC.evidence_rows(records, cur, d)
        kw = AC.keyword_rows(records, d, extra_cols=("prev_collected_at", "prev_run"))
        kp = free_name(store, f"aio_keywords_{rid}", ".csv")
        write_csv(kp, AC.kw_cols(d, extra=("prev_collected_at", "prev_run")), kw)
        ep = free_name(store, f"aio_evidence_{rid}", ".csv")
        write_csv(ep, EV_COLS, ev)
        nl = SM.monthly_lines(s, a.lang)
        ftps, _, _ = FT.write_all(store, cur, AC.party_fn(d), suffix=f"_{rid}", lang=a.lang, scope=nl[0][0])
        lp = write_log(store, a, dict(logrow, note="no refreshed screen — snapshot not written"))
        SM.emit(*nl)
        print(f"upload: {lp} {tp} {kp} {ep} " + " ".join(str(x) for x in ftps))
        print("status: no_new_snapshot — baseline and latest snapshot unchanged")
        return 0
    # ok · write the snapshot and the tables
    snap = {"schema": "aio-snapshot/v1", "run_id": rid, "run_at": now(a), "gl": w["gl"], "device": "mobile",
            "dict_version": d["version"], "observations": cur}
    sp = store / ("aio_snapshot_baseline.json" if rid == "baseline" else f"aio_snapshot_{rid}.json")
    sp = free_name(store, sp.stem, ".json") if sp.exists() else sp
    sp.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
    uploads.append(sp)
    ev = AC.evidence_rows(records, cur, d)
    prev_urls = r["owned_urls"]["prev"] if rid != "baseline" else None
    urls = owned_urls(ev, prev_urls)
    for u in urls:
        if u["status"] == "lost":
            for it in r["owned_urls"]["lost"]:
                if it["url"] == u["url"]:
                    it["evidence_ids"] = ""
    s["fix_items"] = fix_items(records, ev, s["owner"], AC.comp_names(d), lost_urls=r["owned_urls"]["lost"])
    ev_by = {}
    for e in ev:
        ev_by.setdefault(e["keyword"], []).append(e["evidence_id"])
    for c in changes:
        c["evidence_ids"] = " ".join(ev_by.get(c["keyword"], []))
    kw = AC.keyword_rows(records, d, extra_cols=("prev_collected_at", "prev_run"))
    cols = AC.kw_cols(d, extra=("prev_collected_at", "prev_run"))
    files = {"aio_keywords": (cols, kw), "aio_evidence": (EV_COLS, ev), "aio_owned_urls": (URL_COLS, urls),
             "aio_domains": (["domain", "raw_hosts", "n_keywords", "party"], AC.domain_rows(s)), "aio_changes": (AD.CH_COLS, changes)}
    for stem, (c, rr) in files.items():
        p = free_name(store, f"{stem}_{rid}", ".csv")
        write_csv(p, c, rr)
        uploads.append(p)
    lines, closing, code = SM.monthly_lines(s, a.lang)
    ftps, ft, refs = FT.write_all(store, cur, AC.party_fn(d), suffix=f"_{rid}", lang=a.lang, scope=lines[0])
    uploads += ftps
    s["reply_lines"] = {"scope_line": lines[0], "summary_lines": lines[1:], "closing_line": closing, "next_step": code}
    smp = free_name(store, f"aio_summary_{rid}", ".json")
    smp.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    uploads.append(smp)
    if a.xlsx:
        xp = free_name(store, f"table_{rid}", ".xlsx")
        TR.write_first_xlsx(xp, s, kw, cols, ev, urls, AC.domain_rows(s), trend, changes, lines, extra=FT.xlsx_sheets(ft, refs), lang=a.lang)
        uploads.append(xp)
    lp = write_log(store, a, logrow)
    uploads.append(lp)
    SM.emit(lines, closing, code)
    print("upload: " + " ".join(str(p) for p in uploads))
    print(f"status: ok · refreshed {r['refreshed']}/{r['registered']} · comparable {r['comparable']} · changes {r['change_events']} "
          f"({r['changed_keywords']} keywords) · alerts {len(r['alerts'])}")
    return 0


def AD_next_month(day):
    y, m = int(day[:4]), int(day[5:7])
    return f"{m % 12 + 1}"


def cmd_log(a):
    store = pathlib.Path(a.store)
    rows = watch_rows(store)
    d = current_dict(store)
    done, left, pending, calls, credits, retry = progress(store, a.run, rows)
    p = write_log(store, a, {"run_id": a.run, "status": a.status, "registered": len(rows), "calls": calls,
                             "credits": f"{credits:.1f}", "retry_calls": retry, "remaining": len(left),
                             "dict_version": d["version"], "note": a.note or ""})
    cp = checkpoint(store, a.run, calls)
    print(f"upload: {p}" + (f" {cp}" if cp else ""))


def cmd_status(a):
    store = pathlib.Path(a.store)
    w = watch(store)
    rows = watch_rows(store)
    logs = run_logs(store)
    print(f"registration {w['name']} · gl {w['gl']} · keywords {len(rows)} · dict v{current_dict(store)['version']}")
    print(f"completed runs: {', '.join(completed_runs(store)) or '-'}")
    if logs:
        l = logs[-1]
        print(f"last run_log: {l['run_id']} {l['status']} {l['run_at']} remaining {l.get('remaining', '')}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--store", required=True)
    common.add_argument("--now", help="YYYY-MM-DD HH:MM (tests)")
    common.add_argument("--today", help="YYYY-MM-DD (tests)")
    s = sub.add_parser("workdir")
    s.add_argument("--stamp")
    s = sub.add_parser("register", parents=[common])
    s.add_argument("--name", required=True)
    s.add_argument("--gl")
    s.add_argument("--dict", required=True)
    s.add_argument("--keywords")
    s.add_argument("--obs")
    s.add_argument("--pick", action="append", default=[])
    s.add_argument("--add", action="append", default=[])
    s.add_argument("--top", type=int, default=RECOMMENDED)
    s.add_argument("--list", help="keyword list mode: list.csv from aio_parse.py list-input (no first-diagnosis call)")
    s.add_argument("--volume-month")
    s.add_argument("--storage", default="", help="D (Drive) · B (local folder) · C (this conversation only)")
    s = sub.add_parser("start", parents=[common])
    s.add_argument("--run")
    s.add_argument("--rerun", action="store_true")
    s = sub.add_parser("next", parents=[common])
    s.add_argument("--run", required=True)
    s.add_argument("-o", "--out", default="params_serp.json")
    s = sub.add_parser("save", parents=[common])
    s.add_argument("--run", required=True)
    s.add_argument("--keyword", required=True)
    s.add_argument("--envelope")
    s.add_argument("--envelope-file")
    s.add_argument("--file")
    s.add_argument("--record")
    s.add_argument("--record-out", help="write the full record (envelope + data) here — the file to store in the cache")
    s.add_argument("--failed")
    s = sub.add_parser("finish", parents=[common])
    s.add_argument("--run", required=True)
    s.add_argument("--lang", choices=["ko", "en", "ja"], default="ko")
    s.add_argument("--xlsx", action="store_true")
    s = sub.add_parser("log", parents=[common])
    s.add_argument("--run", required=True)
    s.add_argument("--status", choices=["partial", "failed"], required=True)
    s.add_argument("--note")
    s = sub.add_parser("status", parents=[common])
    a = ap.parse_args()
    return {"workdir": cmd_workdir, "register": cmd_register, "start": cmd_start, "next": cmd_next, "save": cmd_save,
            "finish": cmd_finish, "log": cmd_log, "status": cmd_status}[a.cmd](a) or 0


if __name__ == "__main__":
    sys.exit(main())
