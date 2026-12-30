#!/usr/bin/env python3
"""report_sheet.py · the first xlsx sheet of a diagnosis («요약» · «要約» · «Summary»), written in the user's language.

A reader who opens only this sheet gets: the scope (stored date range first), a 3-sentence conclusion, the key-number
table (every registered brand on generic keywords, then brand keywords and all), and the implications as a ranked to-do
list — each item tied to keywords, domains or evidence ids in the other sheets. Everything is counted from the same rows
the other sheets hold; nothing here is typed by the LLM. The to-do picks are rules ([estimate]), said on the sheet.

Used by trend.write_first_xlsx for a first diagnosis and for a keyword-list diagnosis.
"""
import columns as CL

T = {
    "ko": {
        "title": "구글 AI 개요 첫 진단 · 요약",
        "h_conclusion": "1. 결론",
        "c_owner": "일반 검색어(브랜드명 없는 검색어) AI 개요 {g}개 중 {owner}{eun} {mn}개({mr})에 언급되고, {cite}{rk}.",
        "c_rank": " — 등록 브랜드 {nb}곳 중 언급 {rank}위(1위 {top} {tr})",
        "c_cite": "{cn}개({cr})에서 자사 사이트가 인용됩니다",
        "c_cite_na": "자사 도메인을 받지 않아 인용은 세지 않았습니다",
        "c_owner_all": "AI 개요 {g}개 중 {owner}{eun} {mn}개({mr})에 언급되고, {cite}.",
        "c_gap": "{owner}{eun} 빠지고 경쟁사만 언급되는 일반 검색어가 {k}개(월 검색량 합 {v})입니다 — 가장 큰 곳은 「{kw}」({kv}).",
        "c_gap_none": "경쟁사만 언급되고 {owner}{ga} 빠진 일반 검색어는 없습니다.",
        "c_src": "AI 개요가 가장 많이 인용한 출처는 {tops}입니다 — {own}.",
        "c_own_rank": "자사 도메인 {dom}은 {r}위({n}개 검색어)",
        "c_own_none": "자사 도메인은 인용되지 않았습니다",
        "c_own_na": "자사 도메인은 받지 않았습니다",
        "c_category": "카테고리 모드(자사 브랜드 없음): AI 개요 {g}개에서 가장 많이 인용된 출처는 {tops}입니다.",
        "h_kpi": "2. 핵심 지표",
        "kpi_head": ["브랜드", "구분", "일반 검색어 언급", "언급률", "일반 검색어 인용", "인용률", "브랜드 검색어 언급", "전체 언급"],
        "party": {"owned": "자사", "competitor": "경쟁사"},
        "k_aio": "AI 개요가 있는 검색어", "k_aio_v": "{n}개 (일반 {g} · 브랜드 {b}{ex})", "k_ex": " · 질문과 무관·다른 회사로 뺀 {x}",
        "k_dates": "저장일 범위", "k_vw": "검색량 가중 자사 언급(검색 수요 참고치 · 실제 노출률 아님)",
        "k_cost": "이번 조회 비용", "na": "산출 불가", "nd_na": "도메인 없음",
        "h_todo": "3. 시사점 · 실행 우선순위 (규칙으로 고른 제안 · [추정])",
        "todo_head": ["순위", "할 일", "대상", "근거"],
        "t_gap": "경쟁사만 언급되는 큰 일반 검색어부터 그 질문에 답하는 콘텐츠를 보강",
        "t_src": "AI 개요가 자주 인용하는 제3자 출처에 자사 정보가 실리게(리뷰·비교·기고·제휴)",
        "t_cite": "언급은 되지만 자사 사이트가 인용되지 않는 검색어 — 그 주제의 자사 페이지를 출처로 쓰일 형태(질문형 제목·요약·표)로",
        "t_own": "가장 많이 인용된 자사 페이지를 다른 주제 페이지의 본보기로",
        "t_next": "다음 단계",
        "src_n": "{d} {n}개",
        "h_read": "4. 읽는 법",
        "r1": "비율은 모두 분자/분모(해당 검색어 수)입니다. 저장된 모바일 화면 1장 기준이며 지금 보이는 화면과 다를 수 있습니다.",
        "r2": "일반 검색어 = 키워드에 등록 브랜드 이름이 없는 것. 브랜드 검색어는 그 브랜드 언급을 부풀려서 따로 셉니다('키워드' 시트 «검색어 종류»).",
        "r3": "질문과 무관하거나 이름이 같은 다른 회사 검색어 {x}개는 모든 비율에서 뺐습니다(«검색어 종류» 열에 표시).",
        "r4": "판정마다 근거 문장과 URL은 '근거' 시트, AI 개요 전문은 'AI 개요 전문(표)' 시트, 열 뜻은 '열 설명' 시트에 있습니다.",
        "h_lines": "5. 요약 줄 (답과 같은 문장)",
        "h_ev": "6. 근거 예시", "ev_head": ["근거 ID", "키워드", "브랜드", "종류", "앞뒤 문장", "URL"],
    },
    "ja": {
        "title": "Google AI 概要 初回診断 · 要約",
        "h_conclusion": "1. 結論",
        "c_owner": "一般キーワード（ブランド名なし）の AI 概要 {g} 件中、{owner} は {mn} 件（{mr}）で言及され、{cite} {rk}。",
        "c_rank": " — 登録ブランド {nb} 社中 言及 {rank} 位（1位 {top} {tr}）",
        "c_cite": "{cn} 件（{cr}）で自社サイトが引用されています",
        "c_cite_na": "自社ドメイン未入力のため引用は数えていません",
        "c_owner_all": "AI 概要 {g} 件中、{owner} は {mn} 件（{mr}）で言及され、{cite}。",
        "c_gap": "{owner} が出ず競合だけが言及される一般キーワードが {k} 件（月間検索数合計 {v}）— 最大は「{kw}」（{kv}）。",
        "c_gap_none": "競合だけが言及され {owner} が出ない一般キーワードはありません。",
        "c_src": "AI 概要が最も多く引用した出典は {tops} — {own}。",
        "c_own_rank": "自社ドメイン {dom} は {r} 位（{n} キーワード）",
        "c_own_none": "自社ドメインは引用されていません",
        "c_own_na": "自社ドメインは未入力です",
        "c_category": "カテゴリモード（自社ブランドなし）: AI 概要 {g} 件で最も多く引用された出典は {tops}。",
        "h_kpi": "2. 主要指標",
        "kpi_head": ["ブランド", "区分", "一般キーワード言及", "言及率", "一般キーワード引用", "引用率", "ブランドキーワード言及", "全体言及"],
        "party": {"owned": "自社", "competitor": "競合"},
        "k_aio": "AI 概要があるキーワード", "k_aio_v": "{n} 件（一般 {g} · ブランド {b}{ex}）", "k_ex": " · 無関係・別会社として除外 {x}",
        "k_dates": "保存日の範囲", "k_vw": "検索ボリューム加重の自社言及（検索需要の参考値・実際の表示率ではない）",
        "k_cost": "今回の取得コスト", "na": "算出不可", "nd_na": "ドメインなし",
        "h_todo": "3. 示唆 · 実行の優先順位（ルールで選んだ提案 · [推定]）",
        "todo_head": ["順位", "やること", "対象", "根拠"],
        "t_gap": "競合だけが言及される大きな一般キーワードから、その質問に答えるコンテンツを補強",
        "t_src": "AI 概要がよく引用する第三者の出典に自社情報が載るように（レビュー・比較・寄稿・提携）",
        "t_cite": "言及はあるが自社サイトが引用されないキーワード — その主題の自社ページを出典になりやすい形（質問形の見出し・要約・表）に",
        "t_own": "最も多く引用された自社ページを他の主題ページの手本に",
        "t_next": "次のステップ",
        "src_n": "{d} {n} 件",
        "h_read": "4. 読み方",
        "r1": "比率はすべて分子/分母（該当キーワード数）。保存されたモバイル画面1枚が基準で、いま表示される画面と異なる場合があります。",
        "r2": "一般キーワード = 登録ブランド名を含まないもの。ブランドキーワードはそのブランドの言及を押し上げるため別に数えます（「キーワード」シートの「キーワード種類」）。",
        "r3": "質問と無関係、または同名の別会社のキーワード {x} 件はすべての比率から除きました（「キーワード種類」列に表示）。",
        "r4": "判定ごとの根拠文と URL は「根拠」シート、AI 概要の全文は「AI概要 全文(表)」シート、列の意味は「列の説明」シートにあります。",
        "h_lines": "5. 要約行（回答と同じ文）",
        "h_ev": "6. 根拠の例", "ev_head": ["根拠 ID", "キーワード", "ブランド", "種類", "前後の文", "URL"],
    },
    "en": {
        "title": "Google AI Overview first diagnosis · summary",
        "h_conclusion": "1. Conclusion",
        "c_owner": "Of {g} AI Overviews on generic keywords (no brand name), {owner} is mentioned in {mn} ({mr}) and {cite}{rk}.",
        "c_rank": " — rank {rank} of {nb} registered brands by mention (first: {top} {tr})",
        "c_cite": "its site is cited in {cn} ({cr})",
        "c_cite_na": "citation is not counted (no owner domain given)",
        "c_owner_all": "Of {g} AI Overviews, {owner} is mentioned in {mn} ({mr}) and {cite}.",
        "c_gap": "{k} generic keywords mention only competitors, not {owner} (monthly volume {v}) — the largest is '{kw}' ({kv}).",
        "c_gap_none": "No generic keyword mentions only competitors without {owner}.",
        "c_src": "The sources AI Overviews cite most are {tops} — {own}.",
        "c_own_rank": "the owner domain {dom} ranks {r} ({n} keywords)",
        "c_own_none": "the owner domain is not cited",
        "c_own_na": "no owner domain was given",
        "c_category": "Category mode (no owner brand): the sources cited most in {g} AI Overviews are {tops}.",
        "h_kpi": "2. Key numbers",
        "kpi_head": ["Brand", "Party", "Generic mention", "Rate", "Generic citation", "Rate", "Brand-keyword mention", "All mention"],
        "party": {"owned": "Owned", "competitor": "Competitor"},
        "k_aio": "Keywords with an AI Overview", "k_aio_v": "{n} (generic {g} · brand {b}{ex})", "k_ex": " · left out as off-topic / other company {x}",
        "k_dates": "Stored date range", "k_vw": "Volume-weighted owner mention (search-demand reference, not the real exposure rate)",
        "k_cost": "Cost of this lookup", "na": "not computable", "nd_na": "no domain",
        "h_todo": "3. Implications · priorities (picked by rule · [estimate])",
        "todo_head": ["Priority", "Action", "Target", "Evidence"],
        "t_gap": "Start with the largest generic keywords that mention only competitors: content that answers that question",
        "t_src": "Get your information onto the third-party sources AI Overviews cite most (reviews, comparisons, articles, partnerships)",
        "t_cite": "Keywords where you are mentioned but your site is not cited — shape those topic pages to be cited (question headings, summaries, tables)",
        "t_own": "Use your most-cited page as the model for other topic pages",
        "t_next": "Next step",
        "src_n": "{d} {n}",
        "h_read": "4. How to read",
        "r1": "Every rate is numerator/denominator (keywords). One stored mobile screen per keyword; may differ from what is shown now.",
        "r2": "Generic keyword = no registered brand name in it. Brand keywords inflate their brand, so they are counted apart (sheet Keywords, «Keyword type»).",
        "r3": "{x} keywords unrelated to the question or of a same-name other company are left out of every rate («Keyword type» column).",
        "r4": "Evidence sentences and URLs: sheet Evidence · whole AI Overviews: AIO full text · column meanings: Column guide.",
        "h_lines": "5. Summary lines (as in the reply)",
        "h_ev": "6. Evidence examples", "ev_head": ["Evidence ID", "Keyword", "Brand", "Kind", "Context", "URL"],
    },
}


def batchim(word):
    """True when the last Hangul syllable has a final consonant (KB손해보험 → 은 · 삼성화재 → 는). Non-Hangul: False."""
    w = (word or "").strip()
    if not w:
        return False
    c = ord(w[-1])
    return 0xAC00 <= c <= 0xD7A3 and (c - 0xAC00) % 28 != 0


def pct(x):
    return "" if x is None else f"{x * 100:.1f}%"


def nd(x):
    return f"{x.get('n')}/{x.get('d')}" if x and "n" in x else ""


def vol(r):
    try:
        return float(r.get("volume") or 0)
    except (TypeError, ValueError):
        return 0.0


def fmt_vol(v):
    return f"{int(v):,}"


def summary_rows(s, kw_rows, evidence, domains, urls, lines=None, closing="", lang="ko"):
    t = T[CL.lg(lang)]
    o = s.get("owner")
    jo = {"eun": "은" if batchim(o) else "는", "ga": "이" if batchim(o) else "가"}
    bb = s.get("by_brand") or {}
    brands = s.get("brands") or []
    kt = s.get("kw_types") or {}
    ex_n = sum((s.get("excluded") or {}).values())
    rows = [[t["title"]], [lines[0] if lines else ""], []]

    # ── 1. conclusion
    rows.append([t["h_conclusion"]])
    gen_ok = kt.get("status") == "ok" and kt.get("generic")
    key = "mention_generic" if gen_ok else "mention"
    ckey = "cite_generic" if gen_ok else "cite"
    site_doms = [x for x in domains if x.get("rank") != ""]
    tops = " · ".join(t["src_n"].format(d=x["domain"], n=x["n_keywords"]) for x in site_doms[:3]) or "-"
    if o and o in bb:
        b = bb[o]
        m = b.get(key) or {}
        c = b.get(ckey) or {}
        cite = (t["c_cite"].format(cn=c.get("n"), cr=pct(c.get("rate"))) if c.get("status") == "ok"
                else t["c_cite_na"])
        order = sorted(brands, key=lambda n: -((bb[n].get(key) or {}).get("rate") or 0))
        top = order[0] if order else o
        if gen_ok:
            rk = (t["c_rank"].format(nb=len(brands), rank=order.index(o) + 1, top=top, tr=pct((bb[top].get(key) or {}).get("rate")))
                  if len(brands) > 1 else "")
            rows.append([t["c_owner"].format(**jo, g=kt["generic"], owner=o, mn=m.get("n"), mr=pct(m.get("rate")), cite=cite, rk=rk)])
        else:
            rows.append([t["c_owner_all"].format(**jo, g=m.get("d"), owner=o, mn=m.get("n"), mr=pct(m.get("rate")), cite=cite)])
        gap = [r for r in kw_rows if r.get("state") == "aio_present" and r.get("kw_type") in ("generic", "")
               and str(r.get(f"mention:{o}")) == "0"
               and any(str(r.get(f"mention:{n}")) == "1" for n in brands if n != o)]
        gap.sort(key=lambda r: -vol(r))
        if gap:
            rows.append([t["c_gap"].format(**jo, owner=o, k=len(gap), v=fmt_vol(sum(vol(r) for r in gap)), kw=gap[0]["keyword"],
                                           kv=fmt_vol(vol(gap[0])))])
        else:
            rows.append([t["c_gap_none"].format(**jo, owner=o)])
        own = [x for x in site_doms if x.get("party") == "owned"]
        if (b.get("cite") or {}).get("status") in ("domain_not_given",):
            own_txt = t["c_own_na"]
        elif own:
            own_txt = t["c_own_rank"].format(dom=own[0]["domain"], r=own[0]["rank"], n=own[0]["n_keywords"])
        else:
            own_txt = t["c_own_none"]
        rows.append([t["c_src"].format(tops=tops, own=own_txt)])
    else:
        gap = []
        rows.append([t["c_category"].format(g=s.get("aio_present"), tops=tops)])
    rows.append([])

    # ── 2. key numbers
    rows.append([t["h_kpi"]])
    rows.append(list(t["kpi_head"]))
    for n in sorted(brands, key=lambda n: (n != o, -((bb[n].get(key) or {}).get("rate") or 0))):
        b = bb[n]
        mg, cg = b.get("mention_generic") or {}, b.get("cite_generic") or {}
        brand_kw = [r for r in kw_rows if r.get("state") == "aio_present" and r.get("kw_type") == "brand"]
        bm = sum(1 for r in brand_kw if str(r.get(f"mention:{n}")) == "1")
        party = "owned" if n == o else "competitor"
        rows.append([n, t["party"][party], nd(mg), pct(mg.get("rate")), nd(cg) if cg else t["nd_na"], pct(cg.get("rate")) if cg else "",
                     f"{bm}/{len(brand_kw)}" if brand_kw else "", nd(b.get("mention"))])
    rows.append([])
    exs = t["k_ex"].format(x=ex_n) if ex_n else ""
    rows.append([t["k_aio"], t["k_aio_v"].format(n=s.get("aio_present"), g=kt.get("generic", "-"), b=kt.get("brand", "-"), ex=exs)])
    rows.append([t["k_dates"], f"{(s.get('collected_min') or '-')[:10]} ~ {(s.get('collected_max') or '-')[:10]}"])
    if o and o in bb:
        vw = bb[o].get("mention_vw") or {}
        rows.append([t["k_vw"], pct(vw.get("rate")) if vw.get("status") == "ok" else t["na"]])
    cr = (s.get("credits") or {})
    if isinstance(cr, dict) and cr.get("total") is not None:
        rows.append([t["k_cost"], cr.get("total")])
    rows.append([])

    # ── 3. implications · priorities (rules)
    rows.append([t["h_todo"]])
    rows.append(list(t["todo_head"]))
    todo = []
    ev_by = {}
    for e in evidence:
        ev_by.setdefault(e["keyword"], []).append(e["evidence_id"])
    if gap:
        todo.append([t["t_gap"], " · ".join(f"{r['keyword']}({fmt_vol(vol(r))})" for r in gap[:5]),
                     " ".join(i for r in gap[:3] for i in ev_by.get(r["keyword"], [])[:2])])
    third = [x for x in site_doms if x.get("party") in ("third_party", "unclassified")]
    third.sort(key=lambda x: (-(x["n_keywords_generic"] if isinstance(x.get("n_keywords_generic"), int) else x["n_keywords"]), x["rank"]))
    if third:
        todo.append([t["t_src"], " · ".join(f"{x['domain']}({x['n_keywords']})" for x in third[:5]), ""])
    if o and o in bb and (bb[o].get("cite") or {}).get("status") == "ok":
        nocite = [r for r in kw_rows if r.get("state") == "aio_present" and r.get("kw_type") not in ("off_topic", "other_company")
                  and str(r.get(f"mention:{o}")) == "1" and str(r.get(f"cite:{o}")) == "0"]
        nocite.sort(key=lambda r: -vol(r))
        if nocite:
            todo.append([t["t_cite"], " · ".join(r["keyword"] for r in nocite[:5]) + f" ({len(nocite)})",
                         " ".join(i for r in nocite[:2] for i in ev_by.get(r["keyword"], [])[:1])])
        if urls:
            u = sorted(urls, key=lambda x: -int(x.get("n_keywords") or 0))[0]
            todo.append([t["t_own"], f"{u['url']} ({u.get('n_keywords')})", ""])
    if closing:
        todo.append([t["t_next"], closing.split(":", 1)[-1].strip(), ""])
    for i, x in enumerate(todo, 1):
        rows.append([f"P{i}"] + x)
    rows.append([])

    # ── 4. how to read · 5. lines · 6. evidence
    rows.append([t["h_read"]])
    rows += [[t["r1"]], [t["r2"]]]
    if ex_n:
        rows.append([t["r3"].format(x=ex_n)])
    rows += [[t["r4"]], []]
    if lines and len(lines) > 1:
        rows.append([t["h_lines"]])
        rows += [[ln] for ln in lines[1:]]
        rows.append([])
    rows.append([t["h_ev"]])
    rows.append(list(t["ev_head"]))
    for e in evidence[:3]:
        rows.append([e["evidence_id"], e["keyword"], e["brand"], CL.code_label("kind", e["kind"], lang), e.get("context", ""), e.get("url", "")])
    return rows
