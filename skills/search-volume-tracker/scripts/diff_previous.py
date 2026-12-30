#!/usr/bin/env python3
"""정기 모드 — 등록·기준월 확인·지난번 대비·실행 기록 (SKILL.md «정기 모드»).

스크립트는 저장 위치를 모른다. 작업 폴더(--store)의 파일만 읽고 쓴다.
**한 번 쓴 파일은 고치지 않는다 — 이름이 겹치지 않는 새 파일만 만든다** (드라이브 커넥터는 내용 덮어쓰기가
안 되므로, 드라이브(D)·로컬 폴더(B) 모두 같은 규칙):
  watchlist_YYYYMMDD-HHMM.csv   keyword,group — 바뀔 때마다 새 파일. 이름이 가장 늦은 것이 현재 목록
  snapshot_YYYY-MM[_rN].csv     그 기준월의 table.csv 사본. 같은 달 다시 돌리면 _r2, _r3 …
  changes_YYYY-MM[_rN].csv      지난번 대비 표 (접미사 규칙 같음)
  long_YYYY-MM[_rN].csv         (선택 · register --long-csv) 데이터 창고 적재용 긴 형식 — 등록 × 키워드 × 엔진 × 달 한 줄
  run_log_YYYYMMDD-HHMM[_N].csv 명령마다 그 실행 줄만 새 파일. 읽을 때는 run_log_* 전부를 이름순으로 합친다
  settings_YYYYMMDD-HHMM.csv    등록 정보(key,value) — 시장(gl)·자료형·그룹 종류·변화 임계값·실행 주기. 가장 늦은 것이 현재 설정
                                (v0.2.0 — 일본 목록이 다음 실행에서 kr로 돌아가던 문제를 막는다)
예전 이름(watchlist.csv·run_log.csv)이 있으면 가장 이른 것으로 보고 같이 읽는다(다시 쓰지 않는다).
명령마다 마지막 줄 «올릴 파일:»에 새로 만든 파일을 적는다 — 저장 위치에는 그 파일만 새로 올린다.

    python3 diff_previous.py register --store S --name 봄나물 --table out/table.csv --request request.json
    python3 diff_previous.py request  --store S -o request.json                      # 현재 목록 + 등록 설정(gl·그룹 종류)으로 request.json
    python3 diff_previous.py probe    --store S --name 봄나물 --probe probe.json      # exit 0=새 달 · 10=새 달 없음(종료)
    python3 diff_previous.py diff     --store S --name 봄나물 --table out/table.csv [--monthly out/monthly.csv]
                                      # exit 11=공통 기준월이 최신 스냅샷과 같음(저장 안 함) · --monthly 는 long_ 켰을 때
    register 에 --no-schedule(예약 없이 · 사람이 부를 때만) · --long-csv(긴 형식 CSV) 를 붙일 수 있다 (1.1.0)
    python3 diff_previous.py settings --store S --th-12m 0.15                         # 임계값 등 설정 바꾸기(새 settings 파일)
    python3 diff_previous.py fail     --store S --name 봄나물 --step "전체 조회" --note "Lima 부족"
    python3 diff_previous.py watchlist --store S --add 쑥,두릅 --remove 참두립   # 또는 --file 새목록.csv
    python3 diff_previous.py status   --store S                                   # 현재 watchlist·최신 스냅샷·이어할 단계
"""
import argparse, csv, json, math, pathlib, re, shutil, subprocess, sys
from datetime import datetime

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from series_dedup import canon  # noqa: E402

LOG_COLS = ["run_at", "name", "step", "result", "prev_ref_month", "ref_month", "calls", "credits", "note"]
CHG_COLS = ["keyword", "requested", "group", "gl", "prev_ref_month", "ref_month", "prev_vol_12m", "vol_12m",
            "delta_vol_12m", "delta_pct_vol_12m", "direction", "change_basis", "prev_yoy_3m", "yoy_3m", "delta_yoy_3m",
            "surge", "unreturned_streak", "thresholds", "label"]
# 변화 판정 기본 임계값 [가정] — 근거: 실측 1,000개(X01, 기준월 2026-11)에서 한 달 사이 12개월 합 변화율 |Δ| 중앙값 2.3%·
# 80분위 8.9%·90분위 19.6%, 최근 3개월 전년 대비 변화 |Δ| 중앙값 5.1%p·80분위 15.8%p·90분위 27.7%p.
# 임계값이 없던 v0.1.x는 95%가 늘어남·줄어듦으로 잡혔다. 아래 값이면 각각 상위 약 2할만 «늘어남·줄어듦»이 된다.
DEFAULTS = {"th_vol_12m": 0.10,      # 12개월 합 변화율 ±10% 이상
            "th_yoy_3m": 0.20,       # 최근 3개월 전년 대비 변화 ±20%p 이상(두 번 다 기저 통과일 때만)
            "surge_yoy_3m": 0.50,    # 급등 기준: 최근 3개월 전년 대비 +50% 이상(기저 통과)
            "schedule": "주 1회", "runs_per_month": 4}
NO_SCHEDULE = "예약 없음(사람이 부를 때)"   # 1.1.0 — 예약은 선택. 등록만 하고 «등록 목록 갱신해줘»로 돌린다
SETF = re.compile(r"^settings_(\d{8}-\d{4})(?:_(\d+))?\.csv$")
STEPS = ["가져오기", "기준월 확인", "전체 조회", "계산", "저장"]
SNAP = re.compile(r"^snapshot_(\d{4}-\d{2})(?:_r(\d+))?\.csv$")
CHG = re.compile(r"^changes_(\d{4}-\d{2})(?:_r(\d+))?\.csv$")
LONG = re.compile(r"^long_(\d{4}-\d{2})(?:_r(\d+))?\.csv$")   # 1.1.0 — 데이터 창고 적재용 긴 형식(선택)
# 긴 형식 열: 한 줄 = 등록 × 키워드 × 엔진 × 달. 빅쿼리 같은 창고에 기준월마다 그대로 붙여 넣는 모양(재평가 고칠 점 5)
LONG_COLS = ["name", "gl", "ref_month", "queried_at", "keyword", "group", "engine", "month", "value", "missing_reason", "label"]
LOGF = re.compile(r"^run_log(?:_(\d{8}-\d{4}))?(?:_(?:dup)?(\d+))?\.csv$")   # _dupN = 드라이브에 같은 이름이 여러 개라 바꿔 저장한 것
WLF = re.compile(r"^watchlist(?:_(\d{8}-\d{4})(?:_(\d+))?)?\.csv$")


def read_csv(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(p, cols, rows):
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})


def stamp(now):
    """ISO 시각 → YYYYMMDD-HHMM"""
    d = datetime.fromisoformat(now)
    return d.strftime("%Y%m%d-%H%M")


def new_name(store, base, ext=".csv"):
    """base.csv 가 없으면 그 이름, 있으면 base_2.csv, base_3.csv … (기존 파일은 건드리지 않는다)"""
    p = store / f"{base}{ext}"
    n = 2
    while p.exists():
        p = store / f"{base}_{n}{ext}"; n += 1
    return p


def stamped(store, rx):
    """rx 에 맞는 파일을 (시각, 번호) 순으로. 시각 없는 예전 이름은 가장 앞."""
    out = []
    for p in store.glob("*.csv"):
        m = rx.match(p.name)
        if m:
            out.append(((m.group(1) or "", int(m.group(2) or 1)), p))
    return [p for _, p in sorted(out)]


CREATED = []


def log(store, now, name, step, result, prev="", ref="", calls="", credits="", note=""):
    p = new_name(store, f"run_log_{stamp(now)}")
    write_csv(p, LOG_COLS, [dict(zip(LOG_COLS, [now, name, step, result, prev, ref, calls, credits, note]))])
    CREATED.append(p.name)


def read_log(store):
    rows = []
    for p in stamped(store, LOGF):
        rows += read_csv(p)
    return rows


def snapshots(store, rx=SNAP):
    """[(기준월, 재실행 번호, 경로)] 오래된 것부터. 같은 달은 _rN 이 큰 것이 가장 늦다."""
    out = []
    for p in store.glob("*.csv"):
        m = rx.match(p.name)
        if m:
            out.append((m.group(1), int(m.group(2) or 1), p))
    return sorted(out)


def latest_by_month(store, rx=SNAP):
    """기준월마다 가장 늦은 파일 하나 → [(기준월, 경로)]"""
    d = {}
    for m, _, p in snapshots(store, rx):
        d[m] = p
    return sorted(d.items())


def month_file(store, kind, ref):
    """snapshot_/changes_ 새 이름: 그 달 파일이 이미 있으면 _r2, _r3 …"""
    rx = {"snapshot": SNAP, "changes": CHG, "long": LONG}[kind]
    n = max([r for m, r, _ in snapshots(store, rx) if m == ref], default=0)
    p = store / (f"{kind}_{ref}.csv" if n == 0 else f"{kind}_{ref}_r{n + 1}.csv")
    CREATED.append(p.name)
    return p


def cost(n, runs=4, schedule=None):
    """크레딧 견적(MCP 실측 호출당 2). 실행당: 새 달 없음 2 / 새 달 2 + 2×⌈n/1000⌉. 월간: 기준월 확인 runs회 + 새 달 1회 전체 조회."""
    full = 2 * math.ceil(max(n, 1) / 1000)
    sch = schedule or DEFAULTS["schedule"]
    return {"keywords": n, "per_run_no_new_month": 2, "per_run_new_month": 2 + full,
            "runs_per_month": runs, "per_month": 2 * runs + full,
            "text": f"실행당 새 달 없음 2 · 새 달 {2 + full}(기준월 확인 2 + 전체 조회 {full}) / 월간({sch} = 월 {runs}회 확인, 그중 새 달 1회) 약 {2 * runs + full}"}


def st_cost(n, st):
    return cost(n, int(st.get("runs_per_month") or DEFAULTS["runs_per_month"]), st.get("schedule"))


def read_settings(store):
    ps = stamped(store, SETF)
    if not ps:
        return {}, None
    d = {r["key"]: r["value"] for r in read_csv(ps[-1])}
    return d, ps[-1]


def write_settings(store, now, d):
    p = new_name(store, f"settings_{stamp(now)}")
    write_csv(p, ["key", "value"], [{"key": k, "value": v} for k, v in d.items()])
    CREATED.append(p.name)
    return p


def threshold(a, st, key):
    v = getattr(a, key, None)
    return float(v) if v not in (None, "") else float(st.get(key) or DEFAULTS[key])


def current_watchlist(store):
    wl = stamped(store, WLF)
    return wl[-1] if wl else None


def write_watchlist(store, now, rows):
    p = new_name(store, f"watchlist_{stamp(now)}")
    write_csv(p, ["keyword", "group"], rows)
    CREATED.append(p.name)
    return p


def num(v):
    if v in ("", None):
        return None
    try:
        return int(v)
    except ValueError:
        return float(v)


def index(rows):
    """canonical → 행. 미반환 행도 넣는다(requested_as 기준)."""
    out = {}
    for r in rows:
        keys = [canon(x) for x in (r.get("requested_as") or "").split("|") if x] or [canon(r["keyword"])]
        for k in keys:
            if k not in out or out[k].get("match_status") == "미반환":
                out[k] = r
    return out


def cmd_register(a, store, now):
    rows = read_csv(a.table)
    ref = rows[0]["ref_month"]
    snap = month_file(store, "snapshot", ref)
    shutil.copyfile(a.table, snap)
    req = json.load(open(a.request, encoding="utf-8")) if a.request else {}
    if req:
        write_watchlist(store, now, [{"keyword": k, "group": req.get("groups", {}).get(k, "")} for k in req["keywords"]])
    gl = req.get("gl") or rows[0].get("gl") or ""
    if not gl:
        print("등록 실패: 시장(gl)을 알 수 없다 — --request를 주거나 v0.2.0 표(gl 열)로 등록할 것"); return 2
    st = {"name": a.name, "gl": gl, "data_type": req.get("data_type", "ads_info"),
          "schedule": a.schedule or (NO_SCHEDULE if a.no_schedule else DEFAULTS["schedule"]),
          "runs_per_month": a.runs_per_month or (1 if a.no_schedule else DEFAULTS["runs_per_month"]),
          "long_csv": "1" if a.long_csv else "0",
          "th_vol_12m": threshold(a, {}, "th_vol_12m"), "th_yoy_3m": threshold(a, {}, "th_yoy_3m"),
          "surge_yoy_3m": threshold(a, {}, "surge_yoy_3m"), "table_schema": rows[0].get("table_schema", "")}
    for g, k in (req.get("group_kinds") or {}).items():
        st[f"group_kind:{g}"] = k
    write_settings(store, now, st)
    n = len(req.get("keywords") or rows)
    c = st_cost(n, st)
    log(store, now, a.name, "등록", "ok", "", ref, a.calls, a.credits, f"첫 스냅샷 {ref} · {len(rows)}행 · gl {gl}")
    print(f"등록: {snap.name} → {store} · 시장 {gl} · 키워드 {n}개 · {st['schedule']}"
          + (" · 긴 형식 CSV(long_) 켬" if st["long_csv"] == "1" else ""))
    print(f"견적: {c['text']}")
    return 0


def cmd_probe(a, store, now):
    snaps = latest_by_month(store)
    prev = snaps[-1][0] if snaps else ""
    r = subprocess.run([sys.executable, str(HERE / "check_refmonth.py"), a.probe, "--json"], capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        log(store, now, a.name, "기준월 확인", "failed", prev, "", 1, a.credits, (r.stderr or r.stdout).strip()[:200])
        print("기준월 확인 실패 — 다음 실행은 «기준월 확인»부터"); return 2
    ref = json.loads(r.stdout)["data_ref_month"]
    if prev and ref <= prev:
        log(store, now, a.name, "기준월 확인", "새 달 없음", prev, ref, 1, a.credits, "전체 조회 없이 종료 · 저장·알림 없음")
        print(f"새 데이터 없음 — 기준월 {ref} = 최신 스냅샷 {prev}. 전체 조회 없이 끝낸다"
              " (사람이 부른 실행이면 답 첫 줄에 이 문장을 쓴다 · 예약 실행은 알림 없음)")
        return 10
    log(store, now, a.name, "기준월 확인", "새 달", prev, ref, 1, a.credits, "전체 조회 진행")
    print(f"새 달 — 기준월 {ref} ≠ 최신 스냅샷 {prev or '없음'}. 전체 조회를 진행한다")
    return 0


def streak(hist, k, now_unreturned):
    """이번 표를 포함해 연속 미반환 횟수. hist = 이전 기준월 스냅샷 색인(최신부터)."""
    if not now_unreturned:
        return 0
    n = 1
    for idx in hist:
        r = idx.get(k)
        if r is None or r.get("match_status") != "미반환":
            break
        n += 1
    return n


def cmd_diff(a, store, now):
    new = read_csv(a.table)
    ref = new[0]["ref_month"]
    snaps = latest_by_month(store)
    latest = snaps[-1][0] if snaps else ""
    if latest and ref < latest:
        print(f"이번 표 기준월 {ref}이 최신 스냅샷 {latest}보다 이르다 — 저장하지 않는다"); return 2
    if latest and ref == latest and not a.allow_same_month:
        log(store, now, a.name, "계산", "새 달 아님", latest, ref, a.calls, a.credits,
            "공통 기준월이 최신 스냅샷과 같음(기준월 확인 키워드만 앞섰을 수 있음) · snapshot·changes 저장 안 함")
        print(f"새 달 아님 — 전체 표의 공통 기준월 {ref} = 최신 스냅샷 {latest}. snapshot·changes를 만들지 않는다"
              " (같은 달을 일부러 다시 돌릴 때만 --allow-same-month)")
        return 11
    older = [(m, p) for m, p in snaps if m < ref]
    if not older:
        print("지난 스냅샷이 없다 — register부터"); return 2
    st, _ = read_settings(store)
    T12, TY, SURGE = threshold(a, st, "th_vol_12m"), threshold(a, st, "th_yoy_3m"), threshold(a, st, "surge_yoy_3m")
    th_note = f"12개월 합 ±{T12:.0%} · 3개월 전년 대비 ±{TY * 100:.0f}%p · 급등 +{SURGE:.0%}"
    gl = st.get("gl") or new[0].get("gl", "")
    prev_ref, prev_p = older[-1]
    prev = read_csv(prev_p)
    wl_p = current_watchlist(store)
    wl = read_csv(wl_p) if wl_p else [{"keyword": k} for k in dict.fromkeys(
        x for r in new for x in (r.get("requested_as") or "").split("|") if x)]
    ni, pi = index(new), index(prev)
    hist = [pi] + [index(read_csv(p_)) for _, p_ in reversed(older[:-1])]
    out = []
    for w in wl:
        k = canon(w["keyword"])
        n, p = ni.get(k), pi.get(k)
        nret = n is not None and n.get("match_status") != "미반환"
        pret = p is not None and p.get("match_status") != "미반환"
        nv, pv = (num(n.get("vol_12m")) if nret else None), (num(p.get("vol_12m")) if pret else None)
        if p is None:
            d = "새로 등록"
        elif not nret and not pret:
            d = "미반환 지속"
        elif nret and not pret:
            d = "새로 생김"
        elif pret and not nret:
            d = "사라짐"
        ny, py = (num(n.get("yoy_3m")) if nret else None), (num(p.get("yoy_3m")) if pret else None)
        basis = []
        if p is not None and nret and pret:
            dp_ = (nv / pv - 1) if (nv is not None and pv) else None
            dy_ = (ny - py) if (ny is not None and py is not None) else None
            up = (dp_ is not None and dp_ >= T12) or (dy_ is not None and dy_ >= TY)
            down = (dp_ is not None and dp_ <= -T12) or (dy_ is not None and dy_ <= -TY)
            if dp_ is not None and abs(dp_) >= T12:
                basis.append(f"12개월 합 {dp_:+.1%}")
            if dy_ is not None and abs(dy_) >= TY:
                basis.append(f"3개월 전년 대비 {dy_ * 100:+.1f}%p")
            if nv is None or pv is None:
                d = "비교 불가(결측)" if not (up or down) else ("늘어남" if up else "줄어듦")
            elif up and down:
                d = "엇갈림"
            elif up:
                d = "늘어남"
            elif down:
                d = "줄어듦"
            elif nv == pv and (dy_ in (None, 0)):
                d = "변화 없음"
            else:
                d = "변화 작음"
        surge = ""
        if nret and ny is not None and ny >= SURGE:
            surge = "급등 지속" if (pret and py is not None and py >= SURGE) else "새 급등" if p is not None else ""
        shown = n if nret else p if pret else None
        out.append({"keyword": shown["keyword"] if shown else w["keyword"],
                    "requested": w["keyword"], "group": w.get("group", ""),
                    "prev_ref_month": prev_ref, "ref_month": ref,
                    "prev_vol_12m": "" if pv is None else pv, "vol_12m": "" if nv is None else nv,
                    "delta_vol_12m": "" if None in (nv, pv) else nv - pv,
                    "delta_pct_vol_12m": "" if None in (nv, pv) or not pv else round(nv / pv - 1, 4),
                    "direction": d, "change_basis": " · ".join(basis), "gl": gl, "thresholds": th_note,
                    "surge": surge, "unreturned_streak": streak(hist, k, not nret) if n is not None or p is not None else "",
                    "prev_yoy_3m": "" if py is None else py, "yoy_3m": "" if ny is None else ny,
                    "delta_yoy_3m": "" if None in (ny, py) else round(ny - py, 4),
                    "label": "[데이터 공백] 미반환" if d in ("미반환 지속", "사라짐") else "[실제 데이터]"})
    chg_p = month_file(store, "changes", ref)
    write_csv(chg_p, CHG_COLS, out)
    snap_p = month_file(store, "snapshot", ref)
    shutil.copyfile(a.table, snap_p)
    long_p = None
    if st.get("long_csv") == "1":
        if not a.monthly:
            print("⚠️ 긴 형식 CSV가 켜져 있는데 --monthly(out/monthly.csv)를 주지 않았다 — long_ 파일을 만들지 않았다")
        else:
            mrows = read_csv(a.monthly)
            long_p = month_file(store, "long", ref)
            write_csv(long_p, LONG_COLS, [{**r, "name": a.name or st.get("name", "")} for r in mrows])
    cnt = {}
    for r in out:
        cnt[r["direction"]] = cnt.get(r["direction"], 0) + 1
    keep = sum(1 for r in out if r["direction"] == "미반환 지속")
    surge_n = sum(1 for r in out if r["surge"] == "새 급등")
    note = " · ".join(f"{k} {v}" for k, v in cnt.items()) + (f" · 새 급등 {surge_n}" if surge_n else "") + f" · 기준 {th_note}"
    log(store, now, a.name, "저장", "ok", prev_ref, ref, a.calls, a.credits, note)
    if keep:
        print(f"미반환 지속(2회 이상 연속) {keep}개: " + ", ".join(r["requested"] for r in out if r["direction"] == "미반환 지속")[:300])
    print(f"지난번 {prev_ref}({prev_p.name}) → 이번 {ref} · {note}")
    print(f"→ {chg_p.name} · {snap_p.name}" + (f" · {long_p.name}" if long_p else ""))
    return 0


def cmd_fail(a, store, now):
    snaps = latest_by_month(store)
    log(store, now, a.name, a.step, "failed", snaps[-1][0] if snaps else "", "", a.calls, a.credits, a.note or "")
    print(f"실패 기록: {a.step} — 스냅샷은 바꾸지 않았다. 다음 실행은 «{a.step}»부터")
    return 0


def cmd_request(a, store, now):
    """현재 목록 + 등록 설정으로 request.json — 시장(gl)·자료형·그룹 종류를 등록 때 값으로 유지한다."""
    from parse_input import build
    wl = current_watchlist(store)
    st, sp = read_settings(store)
    if not wl:
        print("현재 watchlist가 없다 — register부터"); return 2
    if not st.get("gl"):
        print("등록 설정(settings_*.csv)에 시장(gl)이 없다 — v0.1.x 등록이면 `settings --gl <kr|jp|us>`로 먼저 적을 것"); return 2
    rows = read_csv(wl)
    kinds = {k.split(":", 1)[1]: v for k, v in st.items() if k.startswith("group_kind:")}
    groups_in = {g: {"kind": kd, "members": [r["keyword"] for r in rows if r.get("group") == g]} for g, kd in kinds.items()}
    req = build([(r["keyword"], r.get("group", "")) for r in rows], groups_in, st["gl"], st.get("data_type") == "all",
                {}, now[:10])
    pathlib.Path(a.out).write_text(json.dumps(req, ensure_ascii=False, indent=1), encoding="utf-8")
    c = st_cost(len(req["keywords"]), st)
    print(f"request: {wl.name} · 설정 {sp.name} · 시장 {st['gl']} · 키워드 {len(req['keywords'])}개 · "
          f"그룹 {len(set(req['groups'].values()))}개 · 호출 {req['estimate']['calls']}회")
    print(f"견적: {c['text']}")
    print(f"→ {a.out}")
    return 0


def cmd_settings(a, store, now):
    st, sp = read_settings(store)
    st = dict(st)
    if a.no_schedule:
        st["schedule"], st["runs_per_month"] = NO_SCHEDULE, 1
    for k in ("gl", "schedule", "runs_per_month", "th_vol_12m", "th_yoy_3m", "surge_yoy_3m", "long_csv"):
        v = getattr(a, k, None)
        if v not in (None, ""):
            st[k] = v
    if not st.get("gl"):
        print("시장(gl)이 없다 — --gl kr|jp|us"); return 2
    p = write_settings(store, now, st)
    print(f"새 설정 {p.name} (이전: {sp.name if sp else '없음'} — 고치지 않음): " + " · ".join(f"{k}={v}" for k, v in st.items()))
    return 0


def cmd_status(a, store, now):
    rows = read_log(store)
    snaps = latest_by_month(store)
    wl = current_watchlist(store)
    last = rows[-1] if rows else {}
    resume = last.get("step") if last.get("result") == "failed" else "가져오기"
    print(json.dumps({"watchlist": wl.name if wl else None,
                      "latest_snapshot": snaps[-1][0] if snaps else None,
                      "latest_snapshot_file": snaps[-1][1].name if snaps else None,
                      "run_log_files": [p.name for p in stamped(store, LOGF)],
                      "settings": read_settings(store)[0],
                      "cost": st_cost(len(read_csv(wl)) if wl else 0, read_settings(store)[0])["text"],
                      "runs": len(rows), "last": last, "resume_from": resume}, ensure_ascii=False, indent=1))
    return 0


def cmd_watchlist(a, store, now):
    cur = current_watchlist(store)
    if a.file:
        rows = [{"keyword": r.get("keyword", "").strip(), "group": r.get("group", "").strip()}
                for r in read_csv(a.file) if r.get("keyword", "").strip()]
    else:
        if not cur:
            print("현재 watchlist가 없다 — register부터"); return 2
        rows = [{"keyword": r["keyword"], "group": r.get("group", "")} for r in read_csv(cur)]
        drop = {canon(x) for x in (a.remove or "").split(",") if x.strip()}
        rows = [r for r in rows if canon(r["keyword"]) not in drop]
        have = {canon(r["keyword"]) for r in rows}
        for x in (a.add or "").split(","):
            if x.strip() and canon(x) not in have:
                rows.append({"keyword": x.strip(), "group": a.group or ""}); have.add(canon(x))
    p = write_watchlist(store, now, rows)
    print(f"새 목록 {p.name} · {len(rows)}개 (이전: {cur.name if cur else '없음'} — 고치지 않음)")
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("register", "probe", "diff", "fail", "status", "watchlist", "request", "settings"):
        s = sub.add_parser(name)
        s.add_argument("--store", required=True, help="작업 폴더 (저장 위치에서 가져온 파일이 있는 곳)")
        s.add_argument("--name", default="", help="등록 이름")
        s.add_argument("--now", help="실행 시각 (기본: 지금)")
        s.add_argument("--calls", default=""); s.add_argument("--credits", default="")
        if name in ("register", "diff"):
            s.add_argument("--table", required=True)
        if name in ("register", "diff", "settings"):
            s.add_argument("--th-12m", dest="th_vol_12m", help=f"12개월 합 변화율 임계값(기본 {DEFAULTS['th_vol_12m']})")
            s.add_argument("--th-yoy", dest="th_yoy_3m", help=f"3개월 전년 대비 변화 임계값(기본 {DEFAULTS['th_yoy_3m']} = 20%%p)")
            s.add_argument("--surge", dest="surge_yoy_3m", help=f"급등 기준 3개월 전년 대비(기본 {DEFAULTS['surge_yoy_3m']})")
        if name in ("register", "settings"):
            s.add_argument("--schedule", help="실행 주기 설명(기본 주 1회)")
            s.add_argument("--runs-per-month", dest="runs_per_month", type=int, help="한 달 실행 횟수(견적용, 기본 4)")
            s.add_argument("--no-schedule", dest="no_schedule", action="store_true",
                           help="예약 없이 등록 — 사람이 «등록 목록 갱신»을 부를 때만 돈다(견적은 월 1회)")
        if name == "register":
            s.add_argument("--long-csv", dest="long_csv", action="store_true",
                           help="새 달마다 데이터 창고 적재용 긴 형식 long_YYYY-MM.csv 도 만든다(diff --monthly 필요)")
        if name == "settings":
            s.add_argument("--long-csv", dest="long_csv", choices=("0", "1"), help="긴 형식 CSV 끄기·켜기")
        if name == "settings":
            s.add_argument("--gl", choices=("kr", "jp", "us"))
        if name == "diff":
            s.add_argument("--allow-same-month", action="store_true", help="같은 기준월을 일부러 다시 돌릴 때(_r2로 저장)")
            s.add_argument("--monthly", help="build_table.py 의 out/monthly.csv — 긴 형식 CSV(long_)가 켜져 있으면 이것으로 만든다")
        if name == "request":
            s.add_argument("-o", "--out", default="request.json")
        if name == "register":
            s.add_argument("--request")
        if name == "probe":
            s.add_argument("--probe", required=True, help="대표 키워드 1개 응답")
        if name == "fail":
            s.add_argument("--step", required=True, choices=STEPS); s.add_argument("--note")
        if name == "watchlist":
            s.add_argument("--add", help="쉼표로 구분한 추가 키워드"); s.add_argument("--remove", help="쉼표로 구분한 삭제 키워드")
            s.add_argument("--group", help="추가 키워드의 그룹"); s.add_argument("--file", help="새 목록 CSV(keyword,group) 통째로")
    a = ap.parse_args()
    store = pathlib.Path(a.store); store.mkdir(parents=True, exist_ok=True)
    now = a.now or datetime.now().isoformat(timespec="seconds")
    rc = {"register": cmd_register, "probe": cmd_probe, "diff": cmd_diff, "fail": cmd_fail, "status": cmd_status,
          "watchlist": cmd_watchlist, "request": cmd_request, "settings": cmd_settings}[a.cmd](a, store, now)
    if CREATED:
        print("올릴 파일: " + " · ".join(CREATED) + "  (새 파일로 만든다 — 기존 파일 덮어쓰기 없음)")
    return rc


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
