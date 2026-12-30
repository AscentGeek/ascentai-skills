#!/usr/bin/env python3
"""summary.py · the reply's fixed lines: scope (first line), the 3–5 line summary, and the next-step closing line (last line).

The scope sentence and the closing line are fixed by this script so that a reply can never present a stored mobile
snapshot as "what users see now", and the next step is picked by rule from the result, not by mood:

    ask_domain       the owner's domain is not given → citation cannot be counted
    ai_optimizer     the owner is mentioned less than the most-mentioned competitor (or not at all) → ListeningMind AI Optimizer
                     (CEP-level AI answer strategy · 50 Lima per project · this skill never runs it)
    aoo              only when the user asked whether an AI agent can complete tasks on the site (--site-task) → AOO diagnosis
                     (50 Lima per run · never run here). Citation alone says nothing about site tasks.
    search_console   otherwise — the owner's real AI Overview impressions and clicks are in Search Console's generative AI report
    collection       a monitoring run with no refreshed screen, or every call failed

    python3 summary.py first   --summary out/summary.json --lang ko [--site-task]
    python3 summary.py monthly --summary out/summary.json --lang ko

Prints `scope_line:`, `summary_line:` (one per line), `closing_line:` — copy them verbatim into the reply.
"""
import argparse, json, pathlib, sys

GL = {"ko": {"kr": "한국", "jp": "일본", "us": "미국"}, "en": {"kr": "Korea", "jp": "Japan", "us": "US"},
      "ja": {"kr": "韓国", "jp": "日本", "us": "米国"}}

T = {
    "ko": {
        "scope": "구글 AI 개요 · {gl} · 모바일 저장 화면 · 저장일 {d0}~{d1} · 실행일 {run} · 키워드당 저장 화면 1장 기준. "
                 "지금 보이는 화면, AI 모드, ChatGPT·Gemini 앱, 네이버 AI 브리핑과 다를 수 있음.",
        "first_owner": "{owner} 언급 {mn}/{md}({mr}) · 인용(참조) {cn}/{cd}({cr}) · 검색량 가중 언급 {vw}(검색 수요 가중 참고치 · 실제 노출률 아님) · 반환된 AI 개요 {md}개 기준 진단값",
        "first_owner_nodomain": "{owner} 언급 {mn}/{md}({mr}) · 인용은 자사 도메인 미입력으로 산출 안 함 · 검색량 가중 언급 {vw}(참고치 · 실제 노출률 아님) · 반환된 AI 개요 {md}개 기준 진단값",
        "generic": "일반 검색어(브랜드명 없는 키워드) AI 개요 {g}개 기준: {brands} · 브랜드 검색어 {b}개는 따로(표의 kw_type)",
        "generic_none": "일반 검색어 AI 개요 0개 — 반환된 {b}개가 모두 브랜드 검색어라 일반 검색어 기준 비율은 산출 불가",
        "generic_short": " · 일반 검색어가 {g}개뿐(30개 미만) — 넓은 진단은 카테고리 시드를 더 주면 같은 2크레딧으로 늘어남",
        "generic_brand": "{name} 언급 {mn}/{md}",
        "generic_cite": "·인용 {cn}/{cd}",
        "assumed": "경쟁사 인용은 공식 도메인 기본값으로 셈(확인 전 · 빼려면 알려 주세요): {doms}",
        "share": "등록 브랜드 언급 구성비(등록한 브랜드끼리, 시장 점유율 아님): {share}",
        "share_na": "등록 브랜드 언급 구성비: 산출 불가(등록 브랜드 언급 0)",
        "category": "카테고리 모드: 도메인 순위와 브랜드 후보만 봅니다(목록 확정 전에는 구성비를 내지 않음) · 반환된 AI 개요 {md}개",
        "fix_comp": "‘{kw}’ — {comps}만 언급, 인용 1위 제3자 {top} (근거 {ids})",
        "fix_comp_unclassified": "‘{kw}’ — {comps}만 언급, 인용 1위 출처 {top}(경쟁사 도메인 미승인이라 미분류) (근거 {ids})",
        "fix_comp_notop": "‘{kw}’ — {comps}만 언급 (근거 {ids})",
        "fix_url": "인용을 잃은 자사 페이지 {url} — 관련 키워드 {kws}",
        "fix_none": "고칠 순서: 경쟁사만 언급되는 키워드 없음",
        "stale": "주의: 저장 화면 {n}/{d}개가 90일보다 오래됨",
        "mon_owner": "{owner} 언급 AI 개요 중 {mn}/{md}({mr}) · 유효 화면 중 {mvn}/{mvd}({mvr}) · 인용 {cn}/{cd}({cr}) · AI 개요 있음 {an}/{ad}({ar})",
        "mon_changes": "비교 {comp}개 · 변경 키워드 {kw}개(변경 {ev}건, 확정 {cf}건) · 미갱신 {stale}개(같음 {same} · 역행 {reg} · 저장 화면 없음 {nos} · 오류 {err})",
        "mon_nochange": "비교 {comp}개, 변경 0개 · 미갱신 {stale}개",
        "mon_sample": "표본 부족(비교 {comp}개 < 10개 또는 등록 {reg}개의 50%) — 비율 비교 없이 키워드별 변화만",
        "mon_sameset": "같은 {n}개 기준 언급 {a}→{b} · 인용 {c}→{e}",
        "list_aio": "목록 {N}개 중 AI 개요 있음 {a}개({ar}) · 저장 화면 있는 {v}개 중 {a}개({vr}) · 저장 화면 없음 {nos} · 오류 {err} — 목록 모드 첫 진단 겸 기준선",
        "list_owner": "{owner} 언급 AI 개요 {md}개 중 {mn}({mr}) · 목록 {N}개 중 {mn} · 인용 {cn}/{cd}({cr})",
        "list_owner_nodomain": "{owner} 언급 AI 개요 {md}개 중 {mn}({mr}) · 목록 {N}개 중 {mn} · 인용은 자사 도메인 미입력으로 산출 안 함",
        "baseline": "기준선 저장 완료 · {n}개 중 유효 화면 {v}개(AI 개요 있음 {a}) · 다음 달부터 이 기준선과 비교",
        "alert": "경보: {items}",
        "alert_review": "검토 — 핵심 자사 URL 인용 상실({kw})",
        "alert_act": "우선 조치 — {why}({kw})",
        "alert_collection": "수집 점검 — 2회 연속 미갱신 {n}개",
        "nonew1": "실행 완료 · 갱신 0/{reg} · 변화 판단 불가",
        "nonew2": "마지막 저장일 범위 {d0}~{d1} · 기준선과 최신 스냅숏 그대로 · 다음 확인 {next}월 첫 주",
        "fail1": "실행 실패 · {reg}개 모두 오류({why})",
        "fail2": "기준선·스냅숏은 그대로 · 다음 실행에서 처음부터 다시 조회",
        "partial": "중단 · {done}/{reg}개 조회 · 남은 {left}개는 같은 실행 ID({run})로 이어서 조회 · 기준선은 바꾸지 않음",
        "next_ask_domain": "다음 단계: 자사 도메인(예: example.com)을 알려 주시면 같은 데이터로 인용률을 다시 셉니다(추가 조회 없음).",
        "next_ai_optimizer": "다음 단계: CEP별로 AI 답변에서 어떻게 언급되는지는 리스닝마인드 AI 옵티마이저(alpha)에서 보세요(프로젝트 생성 50리마 · 이 스킬은 실행하지 않음).",
        "next_aoo": "다음 단계: AI 에이전트가 사이트에서 작업을 끝낼 수 있는지는 리스닝마인드 AOO 진단에서 확인하세요(1회 50리마 · 이 스킬은 실행하지 않음).",
        "next_search_console": "다음 단계: 자사 URL의 실제 AI 개요 노출·클릭 수는 Search Console 생성형 AI 보고서에서 보세요(이 스킬은 경쟁 비교와 브랜드 언급을 봅니다).",
        "next_resume": "다음 단계: 남은 {left}개는 다음 실행에서 같은 실행 ID({run})로 이어서 조회합니다(이미 받은 {done}개는 다시 사지 않음).",
        "next_collection": "다음 단계: 다음 달 첫 주에 같은 등록으로 다시 실행합니다. 2회 연속 미갱신 키워드는 수집 점검 대상으로 표시합니다.",
        "na": "산출 불가", "why_mention_lost": "자사 언급 2회 연속 부재", "why_citation_lost": "자사 인용 2회 연속 부재",
        "why_vw": "검색량 가중 언급률 {v}%p", "why_comp": "새 경쟁사 언급 2회 연속",
    },
    "en": {
        "scope": "Google AI Overviews · {gl} · stored mobile screens · stored {d0}–{d1} · run {run} · one stored screen per keyword. "
                 "May differ from what is shown now, AI Mode, the ChatGPT/Gemini apps and Naver AI Briefing.",
        "first_owner": "{owner} mentioned {mn}/{md} ({mr}) · cited (references) {cn}/{cd} ({cr}) · volume-weighted mention {vw} (a search-demand reference, not the real exposure rate) · diagnostic values over the {md} AI Overviews returned",
        "first_owner_nodomain": "{owner} mentioned {mn}/{md} ({mr}) · citation not counted (no owner domain given) · volume-weighted mention {vw} (reference, not the real exposure rate) · diagnostic values over the {md} AI Overviews returned",
        "generic": "Over the {g} AI Overviews of generic keywords (no brand name in the keyword): {brands} · the {b} brand keywords apart (kw_type in the table)",
        "generic_none": "0 AI Overviews of generic keywords — all {b} returned are brand keywords, so generic rates are not computable",
        "generic_short": " · only {g} generic keywords (under 30) — more category seeds widen it for the same 2 credits",
        "generic_brand": "{name} mentioned {mn}/{md}",
        "generic_cite": ", cited {cn}/{cd}",
        "assumed": "Competitor citations counted on official domains by default (not yet confirmed · tell me to drop any): {doms}",
        "share": "Registered-brand mention share (among the brands you registered, not market share): {share}",
        "share_na": "Registered-brand mention share: not computable (no registered brand mentioned)",
        "category": "Category mode: domain ranking and brand candidates only (no share until the list is confirmed) · {md} AI Overviews returned",
        "fix_comp": "'{kw}' — only {comps} mentioned, top third-party source {top} (evidence {ids})",
        "fix_comp_unclassified": "'{kw}' — only {comps} mentioned, top cited source {top} (unclassified: no competitor domain approved) (evidence {ids})",
        "fix_comp_notop": "'{kw}' — only {comps} mentioned (evidence {ids})",
        "fix_url": "Owned page that lost its citation: {url} — keywords {kws}",
        "fix_none": "Fix first: no keyword where only competitors are mentioned",
        "stale": "Note: {n}/{d} stored screens are older than 90 days",
        "mon_owner": "{owner} mentioned in {mn}/{md} AI Overviews ({mr}) · in {mvn}/{mvd} valid screens ({mvr}) · cited {cn}/{cd} ({cr}) · AI Overview shown {an}/{ad} ({ar})",
        "mon_changes": "Compared {comp} · keywords changed {kw} ({ev} changes, {cf} confirmed) · not refreshed {stale} (same {same} · earlier {reg} · no stored screen {nos} · error {err})",
        "mon_nochange": "Compared {comp}, 0 changed · not refreshed {stale}",
        "mon_sample": "Sample too small (compared {comp} < 10 or under 50% of {reg} registered) — per-keyword changes only, no rate comparison",
        "mon_sameset": "Same {n} keywords: mention {a}→{b} · citation {c}→{e}",
        "list_aio": "AI Overview on {a} of the {N} listed keywords ({ar}) · {a} of {v} with a stored screen ({vr}) · no stored screen {nos} · error {err} — keyword list mode: first diagnosis and baseline",
        "list_owner": "{owner} mentioned in {mn} of {md} AI Overviews ({mr}) · {mn} of the {N} listed · cited {cn}/{cd} ({cr})",
        "list_owner_nodomain": "{owner} mentioned in {mn} of {md} AI Overviews ({mr}) · {mn} of the {N} listed · citation not counted (no owner domain given)",
        "baseline": "Baseline saved · {v} valid screens of {n} (AI Overview on {a}) · from next month compared with this baseline",
        "alert": "Alerts: {items}",
        "alert_review": "review — core owned URL lost its citation ({kw})",
        "alert_act": "act — {why} ({kw})",
        "alert_collection": "collection check — {n} keywords not refreshed twice in a row",
        "nonew1": "Run complete · refreshed 0/{reg} · change cannot be judged",
        "nonew2": "Last stored range {d0}–{d1} · baseline and latest snapshot unchanged · next check: first week of month {next}",
        "fail1": "Run failed · all {reg} calls failed ({why})",
        "fail2": "Baseline and snapshots unchanged · the next run queries again from the start",
        "partial": "Stopped · {done}/{reg} queried · the other {left} continue under the same run ID ({run}) · baseline unchanged",
        "next_ask_domain": "Next step: give the owner's domain (e.g. example.com) and the citation rate is recounted on the same data (no new call).",
        "next_ai_optimizer": "Next step: for how AI answers mention you per CEP, use ListeningMind AI Optimizer (alpha) (50 Lima per project · not run by this skill).",
        "next_aoo": "Next step: to check whether an AI agent can complete tasks on your site, use the ListeningMind AOO diagnosis (50 Lima per run · not run by this skill).",
        "next_search_console": "Next step: real AI Overview impressions and clicks of your URLs are in Search Console's generative AI report (this skill covers competitor comparison and brand mentions).",
        "next_resume": "Next step: the other {left} keywords continue in the next run under the same run ID ({run}); the {done} already fetched are not bought again.",
        "next_collection": "Next step: the same registration runs again in the first week of next month; keywords not refreshed twice in a row are flagged for a collection check.",
        "na": "not computable", "why_mention_lost": "owner mention absent twice in a row", "why_citation_lost": "owner citation absent twice in a row",
        "why_vw": "volume-weighted mention {v}%p", "why_comp": "new competitor mention twice in a row",
    },
    "ja": {
        "scope": "Google AI による概要 · {gl} · モバイル保存画面 · 保存日 {d0}〜{d1} · 実行日 {run} · キーワードごとに保存画面1枚。"
                 "いま表示される画面、AI モード、ChatGPT・Gemini アプリ、Naver AI ブリーフィングとは異なる場合があります。",
        "first_owner": "{owner} 言及 {mn}/{md}（{mr}）· 引用（参照）{cn}/{cd}（{cr}）· 検索ボリューム加重の言及 {vw}（検索需要ベースの参考値・実際の表示率ではない）· 返された AI 概要 {md} 件での診断値",
        "first_owner_nodomain": "{owner} 言及 {mn}/{md}（{mr}）· 自社ドメイン未入力のため引用は算出しない · 検索ボリューム加重の言及 {vw}（参考値・実際の表示率ではない）· 返された AI 概要 {md} 件での診断値",
        "generic": "一般キーワード（ブランド名を含まない）の AI 概要 {g} 件で: {brands} · ブランドキーワード {b} 件は別（表の kw_type）",
        "generic_none": "一般キーワードの AI 概要 0 件 — 返された {b} 件がすべてブランドキーワードのため一般キーワードの比率は算出不可",
        "generic_short": " · 一般キーワードは {g} 件のみ（30 件未満）— カテゴリのシードを足せば同じ 2 クレジットで広がる",
        "generic_brand": "{name} 言及 {mn}/{md}",
        "generic_cite": "・引用 {cn}/{cd}",
        "assumed": "競合の引用は公式ドメインを既定値として数えた（未確認・外す場合はお知らせください）: {doms}",
        "share": "登録ブランド言及構成比（登録したブランド同士・市場シェアではない）: {share}",
        "share_na": "登録ブランド言及構成比: 算出不可（登録ブランドの言及 0）",
        "category": "カテゴリモード: ドメイン順位とブランド候補のみ（リスト確定前は構成比を出さない）· 返された AI 概要 {md} 件",
        "fix_comp": "「{kw}」— {comps} のみ言及、引用1位の第三者 {top}（根拠 {ids}）",
        "fix_comp_unclassified": "「{kw}」— {comps} のみ言及、引用1位の出典 {top}（競合ドメイン未承認のため未分類）（根拠 {ids}）",
        "fix_comp_notop": "「{kw}」— {comps} のみ言及（根拠 {ids}）",
        "fix_url": "引用を失った自社ページ {url} — 関連キーワード {kws}",
        "fix_none": "直す順番: 競合だけが言及されるキーワードなし",
        "stale": "注意: 保存画面 {n}/{d} 件が90日より古い",
        "mon_owner": "{owner} 言及 AI 概要中 {mn}/{md}（{mr}）· 有効画面中 {mvn}/{mvd}（{mvr}）· 引用 {cn}/{cd}（{cr}）· AI 概要あり {an}/{ad}（{ar}）",
        "mon_changes": "比較 {comp} 件 · 変化したキーワード {kw} 件（変化 {ev} 件、確定 {cf} 件）· 未更新 {stale} 件（同じ {same} · 逆行 {reg} · 保存画面なし {nos} · エラー {err}）",
        "mon_nochange": "比較 {comp} 件、変化 0 件 · 未更新 {stale} 件",
        "mon_sample": "標本不足（比較 {comp} 件 < 10 件または登録 {reg} 件の50%未満）— 比率は比べずキーワード別の変化のみ",
        "mon_sameset": "同じ {n} 件で 言及 {a}→{b} · 引用 {c}→{e}",
        "list_aio": "リスト {N} 件中 AI 概要あり {a} 件（{ar}）· 保存画面のある {v} 件中 {a} 件（{vr}）· 保存画面なし {nos} · エラー {err} — キーワードリストモード: 初回診断かつ基準線",
        "list_owner": "{owner} 言及 AI 概要 {md} 件中 {mn}（{mr}）· リスト {N} 件中 {mn} · 引用 {cn}/{cd}（{cr}）",
        "list_owner_nodomain": "{owner} 言及 AI 概要 {md} 件中 {mn}（{mr}）· リスト {N} 件中 {mn} · 自社ドメイン未入力のため引用は算出しない",
        "baseline": "基準線を保存 · {n} 件中 有効画面 {v} 件（AI 概要あり {a}）· 来月からこの基準線と比較",
        "alert": "アラート: {items}",
        "alert_review": "確認 — 主要な自社 URL の引用喪失（{kw}）",
        "alert_act": "優先対応 — {why}（{kw}）",
        "alert_collection": "収集点検 — 2回連続未更新 {n} 件",
        "nonew1": "実行完了 · 更新 0/{reg} · 変化は判断不可",
        "nonew2": "最終保存日の範囲 {d0}〜{d1} · 基準線と最新スナップショットはそのまま · 次回確認 {next}月第1週",
        "fail1": "実行失敗 · {reg} 件すべてエラー（{why}）",
        "fail2": "基準線・スナップショットはそのまま · 次回の実行で最初から再取得",
        "partial": "中断 · {done}/{reg} 件取得 · 残り {left} 件は同じ実行 ID（{run}）で続けて取得 · 基準線は変えない",
        "next_ask_domain": "次のステップ: 自社ドメイン（例: example.com）を教えていただければ、同じデータで引用率を数え直します（追加取得なし）。",
        "next_ai_optimizer": "次のステップ: CEP ごとに AI の回答でどう言及されるかは ListeningMind AI オプティマイザー（alpha）で確認してください（プロジェクト作成 50 Lima・このスキルは実行しません）。",
        "next_aoo": "次のステップ: AI エージェントがサイトで作業を完了できるかは ListeningMind AOO 診断で確認してください（1回 50 Lima・このスキルは実行しません）。",
        "next_search_console": "次のステップ: 自社 URL の実際の AI 概要の表示・クリック数は Search Console の生成 AI レポートで確認してください（このスキルは競合比較とブランド言及を見ます）。",
        "next_resume": "次のステップ: 残り {left} 件は次回の実行で同じ実行 ID（{run}）で続けて取得します（取得済みの {done} 件は再購入しません）。",
        "next_collection": "次のステップ: 来月第1週に同じ登録で再実行します。2回連続未更新のキーワードは収集点検として表示します。",
        "na": "算出不可", "why_mention_lost": "自社言及が2回連続でない", "why_citation_lost": "自社引用が2回連続でない",
        "why_vw": "検索ボリューム加重の言及率 {v}%p", "why_comp": "新しい競合言及が2回連続",
    },
}


def pct(x, lang):
    return T[lang]["na"] if x is None else f"{x * 100:.1f}%"


def scope_line(s, lang):
    t = T[lang]
    d0 = (s.get("collected_min") or "")[:10] or "-"
    d1 = (s.get("collected_max") or "")[:10] or "-"
    return t["scope"].format(gl=GL[lang].get(s.get("gl"), s.get("gl")), d0=d0, d1=d1, run=s.get("run_date"))


def generic_line(s, lang):
    """The lead line of a diagnosis: every registered brand's mention (and citation) over the generic keywords only — brand
    keywords ("달빛렌터카 장기렌트") name their brand by definition and would inflate it."""
    t = T[lang]
    kt = s.get("kw_types") or {}
    if kt.get("status") != "ok":
        return None
    if not kt.get("brand") and s.get("mode") != "diagnose":   # a list with no brand keyword: the owner line already says it
        return None
    if not kt.get("generic"):
        return t["generic_none"].format(b=kt.get("brand", 0))
    parts = []
    for n in s["brands"]:
        b = s["by_brand"][n]
        m = b.get("mention_generic") or {}
        x = t["generic_brand"].format(name=n, mn=m.get("n"), md=m.get("d"))
        c = b.get("cite_generic")
        if c:
            x += t["generic_cite"].format(cn=c.get("n"), cd=c.get("d"))
        parts.append(x)
    line = t["generic"].format(g=kt["generic"], b=kt.get("brand", 0), brands=" · ".join(parts))
    if s.get("mode") == "diagnose" and kt["generic"] < 30:
        line += t["generic_short"].format(g=kt["generic"])
    return line


def assumed_line(s, lang):
    a = s.get("competitor_domains_assumed") or {}
    if not a:
        return None
    return T[lang]["assumed"].format(doms=" · ".join(f"{n} {', '.join(ds)}" for n, ds in a.items()))


def lead_rate(s, n):
    """Mention rate used to pick the next step: over generic keywords when there are any, else over every AIO."""
    b = s["by_brand"][n]
    g = b.get("mention_generic") or {}
    if (s.get("kw_types") or {}).get("status") == "ok" and g.get("d"):
        return g.get("rate") or 0
    return b["mention"]["rate"] or 0


def next_step(s, lang, site_task=False, monitoring_state=None):
    t = T[lang]
    if monitoring_state in ("no_new_snapshot", "failed", "partial"):
        return t["next_collection"], "collection"
    if site_task:
        return t["next_aoo"], "aoo"
    o = s.get("owner")
    if not o:
        return t["next_ai_optimizer"], "ai_optimizer"
    b = s["by_brand"][o]
    if b.get("cite", {}).get("status") == "domain_not_given":
        return t["next_ask_domain"], "ask_domain"
    om = lead_rate(s, o)
    top = max([lead_rate(s, n) for n in s["brands"] if n != o] or [0])
    if om == 0 or om < top:
        return t["next_ai_optimizer"], "ai_optimizer"
    return t["next_search_console"], "search_console"


def share_text(s, lang):
    t = T[lang]
    if s.get("mention_share_status") != "ok":
        return t["share_na"]
    parts = sorted(s["mention_share"].items(), key=lambda x: -(x[1] or 0))
    return t["share"].format(share=" · ".join(f"{n} {pct(v, lang)}" for n, v in parts))


def fix_lines(s, lang):
    t = T[lang]
    out = []
    for it in s.get("fix_items") or []:
        if it["type"] == "owned_url_lost":
            out.append(t["fix_url"].format(url=it["url"], kws=it["keywords"]))
        elif it.get("top_third_party") and it.get("top_party") == "unclassified":
            out.append(t["fix_comp_unclassified"].format(kw=it["keyword"], comps="·".join(it["competitors"]), top=it["top_third_party"],
                                                         ids=it["evidence_ids"] or "-"))
        elif it.get("top_third_party"):
            out.append(t["fix_comp"].format(kw=it["keyword"], comps="·".join(it["competitors"]), top=it["top_third_party"],
                                            ids=it["evidence_ids"] or "-"))
        else:
            out.append(t["fix_comp_notop"].format(kw=it["keyword"], comps="·".join(it["competitors"]), ids=it["evidence_ids"] or "-"))
    return out


def owner_parts(s, lang):
    o = s["owner"]
    b = s["by_brand"][o]
    m, c = b["mention"], b.get("cite", {})
    vw = b["mention_vw"]
    return o, b, m, c, (pct(vw["rate"], lang) if vw["status"] == "ok" else T[lang]["na"])


def first_lines(s, lang, site_task=False):
    t = T[lang]
    lines = [scope_line(s, lang)]
    gl = generic_line(s, lang)
    if gl:
        lines.append(gl)
    if not s.get("owner"):
        lines.append(t["category"].format(md=s["aio_present"]))
    else:
        o, b, m, c, vw = owner_parts(s, lang)
        if c.get("status") in ("domain_not_given",):
            lines.append(t["first_owner_nodomain"].format(owner=o, mn=m["n"], md=m["d"], mr=pct(m["rate"], lang), vw=vw))
        else:
            lines.append(t["first_owner"].format(owner=o, mn=m["n"], md=m["d"], mr=pct(m["rate"], lang), cn=c.get("n"), cd=c.get("d"),
                                                 cr=pct(c.get("rate"), lang), vw=vw))
        lines.append(share_text(s, lang))
    al = assumed_line(s, lang)
    if al:
        lines.append(al)
    fx = fix_lines(s, lang)
    lines += fx[:2] if fx else ([t["fix_none"]] if s.get("owner") else [])
    if s.get("stale_warning"):
        lines.append(t["stale"].format(n=s["stale_over_90d"], d=s["aio_present"]))
    closing, code = next_step(s, lang, site_task)
    return lines[:8], closing, code


def alert_text(alerts, lang):
    t = T[lang]
    items = []
    for a in alerts:
        if a["alert"] == "review":
            items.append(t["alert_review"].format(kw=a["keyword"]))
        elif a["alert"] == "act":
            why = {"mention_lost_confirmed": t["why_mention_lost"], "citation_lost_confirmed": t["why_citation_lost"],
                   "new_competitor_mention_confirmed": t["why_comp"]}.get(a["reason"])
            if a["reason"] == "owner_mention_vw_drop":
                why = t["why_vw"].format(v=f"{a.get('value', 0) * 100:+.1f}")
            items.append(t["alert_act"].format(why=why, kw=a.get("keyword") or "-"))
    n = sum(1 for a in alerts if a["alert"] == "collection_check")
    if n:
        items.append(t["alert_collection"].format(n=n))
    return t["alert"].format(items=" · ".join(items)) if items else ""


def monthly_lines(s, lang):
    """s = the monthly summary.json written by run_state.py finish (summary + result)."""
    t = T[lang]
    r = s["result"]
    status = s["status"]
    if status == "no_new_snapshot":
        nxt = s.get("next_month") or ""
        return [scope_line(s, lang), t["nonew1"].format(reg=r["registered"]),
                t["nonew2"].format(d0=(s.get("collected_min") or "-")[:10], d1=(s.get("collected_max") or "-")[:10], next=nxt)], \
            t["next_collection"], "collection"
    if status == "failed":
        return [scope_line(s, lang), t["fail1"].format(reg=r["registered"], why=s.get("error_reason") or "-"), t["fail2"]], \
            t["next_collection"], "collection"
    if status == "partial":
        return [scope_line(s, lang), t["partial"].format(done=s["done"], reg=r["registered"], left=s["left"], run=s["run_id"])], \
            t["next_resume"].format(left=s["left"], run=s["run_id"], done=s["done"]), "resume"
    lines = [scope_line(s, lang)]
    if s["run_id"] == "baseline" and s.get("list_mode"):
        return list_lines(s, lang, lines)
    if s["run_id"] == "baseline":
        lines.append(t["baseline"].format(n=r["registered"], v=s["aio_present"] + s["snapshot_no_aio"], a=s["aio_present"]))
        closing, code = next_step(s, lang)
        return lines, closing, code
    if s.get("owner"):
        o, b, m, c, vw = owner_parts(s, lang)
        mv = b.get("mention_valid", {})
        ar = s.get("aio_rate_valid", {})
        lines.append(t["mon_owner"].format(owner=o, mn=m["n"], md=m["d"], mr=pct(m["rate"], lang), mvn=mv.get("n"), mvd=mv.get("d"),
                                           mvr=pct(mv.get("rate"), lang), cn=c.get("n", "-"), cd=c.get("d", "-"),
                                           cr=pct(c.get("rate"), lang) if "rate" in c else t["na"],
                                           an=ar.get("n"), ad=ar.get("d"), ar=pct(ar.get("rate"), lang)) + " · " + share_text(s, lang))
    stale = r["same"] + r["regressed"] + r["no_snapshot"] + r["error"]
    al = alert_text(r.get("alerts") or [], lang)
    if al:
        lines.append(al)
    if r["changed_keywords"]:
        lines.append(t["mon_changes"].format(comp=r["comparable"], kw=r["changed_keywords"], ev=r["change_events"],
                                             cf=r["confirmed_events"], stale=stale, same=r["same"], reg=r["regressed"],
                                             nos=r["no_snapshot"], err=r["error"]))
    else:
        lines.append(t["mon_nochange"].format(comp=r["comparable"], stale=stale))
    ss = r["same_set"]
    if ss.get("sample") != "ok":
        lines.append(t["mon_sample"].format(comp=r["comparable"], reg=r["registered"]))
    elif ss.get("owner_mention"):
        oc = ss.get("owner_citation") or [None, None]
        lines.append(t["mon_sameset"].format(n=ss["pairs_both_aio"], a=pct(ss["owner_mention"][0], lang), b=pct(ss["owner_mention"][1], lang),
                                             c=pct(oc[0], lang), e=pct(oc[1], lang)))
    fx = fix_lines(s, lang)
    lines += fx[:1]
    closing, code = next_step(s, lang)
    return lines[:5], closing, code


def list_lines(s, lang, lines):
    """Keyword list mode: the serp baseline is the first diagnosis. Screens without an AI Overview are results too, so the
    first rate is over the whole list (n / N), then over the keywords with a stored screen (n / valid)."""
    t = T[lang]
    r = s["result"]
    al, av = s.get("aio_rate_list", {}), s.get("aio_rate_valid", {})
    lines.append(t["list_aio"].format(N=al.get("d"), a=al.get("n"), ar=pct(al.get("rate"), lang), v=av.get("d"), vr=pct(av.get("rate"), lang),
                                      nos=s.get("no_snapshot", 0), err=s.get("error", 0)))
    gl = generic_line(s, lang)
    if gl:
        lines.append(gl)
    if s.get("owner"):
        o, b, m, c, vw = owner_parts(s, lang)
        if c.get("status") == "domain_not_given":
            lines.append(t["list_owner_nodomain"].format(owner=o, mn=m["n"], md=m["d"], mr=pct(m["rate"], lang), N=al.get("d")))
        else:
            lines.append(t["list_owner"].format(owner=o, mn=m["n"], md=m["d"], mr=pct(m["rate"], lang), N=al.get("d"), cn=c.get("n"),
                                                cd=c.get("d"), cr=pct(c.get("rate"), lang)) + " · " + share_text(s, lang))
    al = assumed_line(s, lang)
    if al:
        lines.append(al)
    lines += fix_lines(s, lang)[:2]
    closing, code = next_step(s, lang)
    return lines[:7], closing, code


def emit(lines, closing, code):
    print(f"scope_line: {lines[0]}")
    for ln in lines[1:]:
        print(f"summary_line: {ln}")
    print(f"closing_line: {closing}")
    print(f"next_step: {code}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode", choices=["first", "monthly"])
    ap.add_argument("--summary", required=True)
    ap.add_argument("--lang", choices=["ko", "en", "ja"], default="ko")
    ap.add_argument("--site-task", action="store_true")
    a = ap.parse_args()
    s = json.loads(pathlib.Path(a.summary).read_text(encoding="utf-8"))
    if a.mode == "first":
        emit(*first_lines(s, a.lang, a.site_task))
    else:
        emit(*monthly_lines(s, a.lang))


if __name__ == "__main__":
    sys.exit(main())
