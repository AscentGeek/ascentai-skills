#!/usr/bin/env python3
"""tir.py · Trend Issue Report (이슈 수집 → 분류 → 이슈 지도 리포트)

서브커맨드
  merge    시드별 trend_finder 결과를 합치고 중복을 없앤다
  classify 이슈 종류·리스크·5단어 규칙을 적용해 분류 초안을 만든다
  match    ai_overview·keyword_info 결과를 이슈 키워드에 맞춘다
  brief    LLM이 쓸 입력(brief.md)을 만든다
  render   분류·해설 JSON을 검증하고 리포트 HTML을 만든다

숫자(건수·점수 비중·검색량)는 코드가 계산하고, LLM은 한 줄 설명과 해석만 쓴다.
지도·툴팁·아코디언·검색은 이 파일이 그린다 — 실행마다 달라지지 않게 하려는 것이다.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

# 빌드가 skill.yaml 의 version 으로 치환한다 · 사람이 두 곳에 적지 않는다
SKILL_NAME = "__SKILL_NAME__"
SKILL_VERSION = "__SKILL_VERSION__"

TOP_MAX = 10          # 주요 이슈 상한 (SKILL.md 3-1)
WORD_MAX = 5          # 다섯 단어를 넘는 키워드는 뺀다 (3-0)
KIND_MAX = 7          # 이슈 종류는 6~7개를 넘기지 않는다

# 리스크 후보를 거르는 그물 (SKILL.md 4-2 의 판정 단어).
#
# **이 목록은 후보를 올릴 뿐 리스크를 확정하지 않는다.** 원문 규정은 단어가 있고
# "그 단어가 브랜드·제품·카테고리에 대해 쓰였을 때" 리스크라고 적는다. 그 판단은
# 글자 검색으로 할 수 없다 — 「자연기화식」에 '연기' 가, 「유해가스 제거」에 '유해' 가
# 들어 있지만 둘 다 위험이 아니다. 그래서 코드는 후보만 세워 두고 Step 6 에서
# LLM 이 문장을 읽고 정한다 (cmd_brief 참고).
#
# 목록에 없는 말도 LLM 이 리스크로 정할 수 있다. 목록은 **놓치지 않기 위한 알림**이지
# 리스크의 정의가 아니다 — 카테고리가 바뀌면 여기 없는 말이 위험일 수 있다.
RISK_WORDS = {
    "kr": {
        "안전": ["화재", "폭발", "발화", "연기", "감전", "부상", "결함", "리콜", "회수", "유해", "부작용", "중독", "이물"],
        "법·규제": ["소송", "고발", "고소", "과징금", "제재", "판매 중단", "허위 광고", "표시 위반", "조사"],
        "평판": ["논란", "의혹", "불매", "사과", "갑질", "비하", "표절", "폭로", "뒷광고"],
        "서비스": ["고장", "먹통", "오류", "A/S 불만", "환불 거부", "해킹", "개인정보 유출", "단종"],
    },
    "jp": {
        "安全": ["火災", "発火", "爆発", "感電", "けが", "欠陥", "リコール", "有害", "副作用", "異物"],
        "法規制": ["訴訟", "告発", "課徴金", "制裁", "販売中止", "虚偽", "違反", "調査"],
        "評判": ["炎上", "疑惑", "不買", "謝罪", "盗用", "暴露", "ステマ"],
        "サービス": ["不具合", "故障", "エラー", "返金拒否", "ハッキング", "情報流出", "生産終了"],
    },
    "us": {
        "safety": ["fire", "explosion", "burn", "shock", "injury", "defect", "recall", "hazard", "toxic"],
        "legal": ["lawsuit", "sued", "fine", "penalty", "banned", "false advertising", "violation", "probe"],
        "reputation": ["controversy", "allegation", "boycott", "apology", "plagiarism", "undisclosed ad"],
        "service": ["outage", "broken", "error", "refund", "breach", "discontinued"],
    },
}


# ───────── 읽기 도우미 (sc.py 와 같은 규약) ─────────

def unwrap(p):
    if isinstance(p, list) and p and all(isinstance(b, dict) and b.get("type") == "text" and "text" in b for b in p):
        try:
            return json.loads("".join(str(b.get("text") or "") for b in p))
        except json.JSONDecodeError:
            return p
    return p


def load_json(path):
    return unwrap(json.loads(Path(path).read_text(encoding="utf-8")))


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"✓ {path}")


def items_of(d):
    """트렌드 파인더 응답에서 이슈 목록만 꺼낸다 (배열이거나 {data:[...]})."""
    return d if isinstance(d, list) else (d.get("data") or [])


def txt(v):
    """요약·핵심 구문이 문자열·배열·객체 어느 쪽으로 와도 한 문자열로 만든다."""
    if v is None:
        return ""
    if isinstance(v, list):
        return " / ".join(txt(x) for x in v)
    if isinstance(v, dict):
        return " ".join(txt(x) for x in v.values())
    return str(v)


def nospace(s):
    return re.sub(r"\s+", "", str(s))


def fmt(n):
    return f"{n:,}" if isinstance(n, (int, float)) and n else "-"


# ───────── merge ─────────

def cmd_merge(a):
    """시드별 파일을 합친다. 같은 키워드는 하나로 묶고 어느 시드에서 왔는지 남긴다."""
    merged = {}
    counts = {}
    for spec in a.seed:
        if "=" not in spec:
            sys.exit(f"❌ --seed 는 '시드이름=파일경로' 형식입니다: {spec!r}")
        name, path = spec.split("=", 1)
        its = items_of(load_json(path))
        counts[name] = len(its)
        for i in its:
            k = i.get("keyword")
            if not k:
                continue
            if k in merged:
                if name not in merged[k]["seeds"]:
                    merged[k]["seeds"].append(name)
            else:
                i = dict(i)
                i["seeds"] = [name]
                merged[k] = i
    out = sorted(merged.values(), key=lambda x: -(x.get("issue_score") or 0))
    raw = sum(counts.values())
    write_json(a.out, {"issues": out, "seed_counts": counts, "raw": raw, "dedup": raw - len(out)})
    print(f"  시드 {len(counts)}개 · 원본 {raw}건 → 고유 {len(out)}건 (중복 {raw - len(out)}건)")


# ───────── classify ─────────

def cmd_classify(a):
    """리스크 후보와 단어 수를 코드가 세고, 판정·종류·설명은 LLM 이 채울 자리로 비워 둔다."""
    d = load_json(a.merged)
    words = RISK_WORDS.get(a.lang, RISK_WORDS["kr"])
    rows = []
    over = []
    for i in d["issues"]:
        k = i["keyword"]
        if len(k.split()) > WORD_MAX:
            over.append(k)
            continue
        blob = k + " " + txt(i.get("summary")) + " " + txt(i.get("key_phrase"))
        low = blob.lower()
        # 후보를 세운다 · 확정하지 않는다 (RISK_WORDS 주석 참고)
        cand = []
        for cat, ws in words.items():
            for w in ws:
                pos = low.find(w.lower()) if a.lang == "us" else blob.find(w)
                if pos >= 0:
                    cand.append({"word": w, "cat": cat,
                                 "around": blob[max(0, pos - 45):pos + 45].strip()})
        rows.append({
            "keyword": k,
            "score": round(i.get("issue_score") or 0, 2),
            "date": (i.get("recorded_at") or "")[:10],
            "seeds": i["seeds"],
            "risk": [],            # LLM 이 Step 6 에서 정한다
            "risk_candidate": cand[:5],
            "content_type": i.get("content_type"),
            "topic": i.get("topic"),
            "summary": [s for s in (i.get("summary") or []) if s][:3] if isinstance(i.get("summary"), list)
                       else ([i["summary"]] if i.get("summary") else []),
            "phrases": (i.get("key_phrase") or [])[:10],
            "links": [s for s in (i.get("source_links") or []) if str(s).startswith("http")][:5],
            "kind": "", "desc": "", "drop": "", "risk_done": False,
        })
    write_json(a.out, {"issues": rows, "over_word_max": over,
                       "seed_counts": d.get("seed_counts", {}), "raw": d.get("raw"), "dedup": d.get("dedup")})
    nc = sum(1 for r in rows if r["risk_candidate"])
    print(f"  {len(rows)}건 · 리스크 후보 {nc}건 · {WORD_MAX}단어 초과 제외 {len(over)}건")
    print("  → kind·desc·risk 는 LLM 이 채웁니다 (brief 참고)")


# ───────── match ─────────

def cmd_match(a):
    """AI 개요 수집일과 검색량을 이슈 키워드에 붙인다. 띄어쓰기는 무시하고 맞춘다."""
    d = load_json(a.classified)
    aidx = {}
    if a.aio and Path(a.aio).exists():
        for i in items_of(load_json(a.aio)):
            aidx[nospace(i.get("keyword"))] = i
    kidx = {}
    if a.volumes and Path(a.volumes).exists():
        for i in items_of(load_json(a.volumes)):
            kidx[nospace(i.get("keyword"))] = i
    hit = miss = 0
    for r in d["issues"]:
        nk = nospace(r["keyword"])
        ai = aidx.get(nk)
        r["aio_at"] = (ai or {}).get("collected_at", "")[:10] or None
        if ai:
            hit += 1
        else:
            miss += 1
        am = (kidx.get(nk) or {}).get("ads_metrics") or {}
        r["vol_avg"] = am.get("volume_avg")
        r["vol_total"] = am.get("volume_total")
    write_json(a.out, d)
    print(f"  AI 개요 매칭 {hit}건 · 미매칭 {miss}건 · 검색량 확인 {sum(1 for r in d['issues'] if r['vol_avg'])}건")


# ───────── brief ─────────

def cmd_brief(a):
    d = load_json(a.matched)
    ks = d["issues"]
    L = []
    L.append(f"# 트렌드 이슈 리포트 입력 · {len(ks)}건\n")
    L.append("아래 이슈마다 **kind**(이슈 종류)와 **desc**(한 줄 설명)를 채우세요. "
             f"무관한 이슈는 drop 에 이유를 쓰면 리포트에서 빠집니다.\n")
    L.append(f"- 종류는 {KIND_MAX}개를 넘기지 마세요. 카테고리에 맞게 이름을 지어도 됩니다.\n"
             "- 한 줄 설명은 이 이슈가 무엇인지(사건·제품·방송 등)를 한 문장으로 적습니다.\n"
             "- 효능·성능·의혹은 출처의 주장으로 적고, 단정하지 마세요.\n")
    L.append("## 리스크 판정\n")
    L.append("아래 「리스크 후보」는 **글자가 겹쳐 올라온 것일 뿐 리스크가 아닙니다.** "
             "주변 문장을 읽고 그 말이 **브랜드·제품·카테고리의 위험**을 가리킬 때만 리스크입니다.\n")
    L.append("- 위험이면 `risk` 에 그 말을 남기고, 아니면 `risk` 를 `[]` 로 둡니다.\n"
             "- 비유(「폭발적 인기」)·제품 자랑(「유해가스 제거」)·제품명(「Fire TV」)·"
             "다른 낱말에 글자가 겹친 것(「자연기화식」의 '연기')은 리스크가 아닙니다.\n"
             "- **후보에 없어도** 문장을 읽고 위험이라고 보이면 `risk` 에 적으세요. "
             "후보 목록은 놓치지 않기 위한 알림이지 리스크의 정의가 아닙니다.\n"
             "- 판정을 마친 이슈는 `risk_done` 을 `true` 로 둡니다. 후보가 있는데 "
             "판정하지 않으면 렌더가 멈춥니다.\n")
    for r in sorted(ks, key=lambda x: -x["score"]):
        L.append(f"\n## {r['keyword']}  ({r['score']} · {r['date']} · 시드 {'/'.join(r['seeds'])})")
        for c in r.get("risk_candidate") or []:
            L.append(f"- 리스크 후보 「{c['word']}」({c['cat']})")
            L.append(f"    …{c['around']}…")
        if r["summary"]:
            L.append("- 요약: " + " / ".join(r["summary"])[:400])
        if r["phrases"]:
            L.append("- 핵심 구문: " + " · ".join(r["phrases"][:8]))
        if r.get("aio_at"):
            L.append(f"- AI 개요 수집일: {r['aio_at']}")
    Path(a.out).write_text("\n".join(L), encoding="utf-8")
    print(f"✓ {a.out} · {len(ks)}건")


# ───────── 라벨 ─────────

LABELS = {
    "kr": {"cover": "TREND ISSUE", "q0": "「", "q1": "」", "glance": "한눈에 보기", "market": "시장", "hTitleFixed": "트렌드 이슈 분석", "hPurpose": "배경과 목적",
           "hIntro": "키워드를 지나는 최근 이슈를 모아 종류별로 나누고, 어떤 주제가 새로 떠올랐는지와 그 주제가 브랜드와 어떻게 닿는지 보여 줍니다.",
           "cIssuesShort": "이슈", "hTitle": "트렌드 이슈 리포트", "meta": "조회 국가", "method": "진행 방식", "base": "기준 브랜드",
           "none": "없음 (이슈 종류로 분류)", "asof": "조회일", "period": "이슈 기록일 기준",
           "dateNote": "이슈 날짜는 이슈로 기록된 날이며 출시일이나 사건 발생일이 아니다.",
           "cIssues": "이슈 수 (중복 제거)", "rawSuffix": "건", "riskNote": "안전·법규·평판 판정 단어로 잡은 이슈", "cTop1": "1위 종류", "cTop2": "2위 종류", "cRisk": "리스크 이슈",
           "share": "점수", "expand": "모두 펼치기", "collapse": "모두 접기",
           "s1": "핵심 요약", "s2": "주요 이슈", "s3": "이슈 종류와 브랜드", "s4": "이슈 타임라인",
           "s5": "시사점과 다음 분석", "s6": "전체 이슈와 검색량", "s7": "이슈 점수는 어떻게 매겨지나",
           "map": "이슈 지도", "mapCap": "가로축은 <b>이슈 기록일</b>, 세로축은 이슈 점수다.",
           "mapHow": "지도 보는 법", "recent": "최근 14일", "reset": "처음으로",
           "thKw": "이슈 키워드", "thScore": "점수", "thKind": "종류", "thDate": "기록일", "thVol": "월평균 검색량",
           "thSeed": "시드", "thCount": "이슈 수", "thRisk": "리스크", "thRange": "기간", "thNote": "내용",
           "thTotal": "최근 12개월",
           "risk": "리스크", "search": "키워드·종류로 찾기 (띄어쓰기 무시)",
           "dSum": "이슈 요약", "dDate": "이슈 기록일", "dSrc": "이슈 당시 출처", "dSerp": "수집된 검색 결과",
           "dCollected": "수집일", "dPre": "이슈 전에 수집", "dNoAio": "AI 개요 없음",
           "dAio": "AI 개요 확인됨. 원문은 저장된 수집본이라 이슈 당시와 다를 수 있다.",
           "noSum": "요약 없음", "volNote": "참고 · 검색량",
           "scoreBody": "점수는 자동완성에 새로 나타난 검색어를 후보로 잡고, 그 검색 결과를 읽어 요약과 핵심 구문을 만든 뒤 <b>시의성·명확성·파급력</b> 세 관점으로 평가해 매긴다. 지나치게 긴 검색어는 낮추고 다른 트렌드 신호가 있으면 높이는 보정이 들어간다.",
           "scoreRead": "읽는 법", "foot": "리스닝마인드 데이터 기준"},
    "us": {"cover": "TREND ISSUE", "q0": "\u201c", "q1": "\u201d", "glance": "At a glance", "market": "Market", "hTitleFixed": "Trend Issue Analysis", "hPurpose": "Background and purpose",
           "hIntro": "Collects the recent issues around a keyword, sorts them by type, and shows which topics newly emerged and how they touch the brand.",
           "cIssuesShort": "issues", "hTitle": "Trend Issue Report", "meta": "Market", "method": "Method", "base": "Reference brand",
           "none": "none (classified by issue type)", "asof": "Retrieved", "period": "by issue record date",
           "dateNote": "Issue dates are when the issue was recorded, not a launch or incident date.",
           "cIssues": "Issues (deduplicated)", "rawSuffix": "", "riskNote": "Flagged by safety, legal or reputation words", "cTop1": "Top type", "cTop2": "2nd type", "cRisk": "Risk issues",
           "share": "score", "expand": "Expand all", "collapse": "Collapse all",
           "s1": "Summary", "s2": "Key issues", "s3": "Issue types and brands", "s4": "Timeline",
           "s5": "Implications and next analysis", "s6": "All issues and search volume", "s7": "How the issue score works",
           "map": "Issue map", "mapCap": "X axis is the <b>issue record date</b>, Y axis the issue score.",
           "mapHow": "How to read the map", "recent": "Last 14 days", "reset": "Reset",
           "thKw": "Issue keyword", "thScore": "Score", "thKind": "Type", "thDate": "Recorded", "thVol": "Monthly avg.",
           "thSeed": "Seed", "thCount": "Issues", "thRisk": "Risk", "thRange": "Period", "thNote": "Notes",
           "thTotal": "Last 12 months",
           "risk": "risk", "search": "Find by keyword or type (spaces ignored)",
           "dSum": "Issue summary", "dDate": "Recorded", "dSrc": "Sources at the time", "dSerp": "Stored search results",
           "dCollected": "collected", "dPre": "collected before the issue", "dNoAio": "No AI Overview",
           "dAio": "AI Overview found. The text is a stored snapshot and may differ from the time of the issue.",
           "noSum": "No summary", "volNote": "Reference · search volume",
           "scoreBody": "The score starts from queries newly appearing in autocomplete, reads their search results to build a summary and key phrases, then rates them on <b>timeliness, clarity and reach</b>. Overly long queries are adjusted down; other trend signals adjust up.",
           "scoreRead": "How to read it", "foot": "Based on ListeningMind data"},
    "jp": {"cover": "TREND ISSUE", "q0": "「", "q1": "」", "glance": "ひと目で見る", "market": "市場", "hTitleFixed": "トレンドイシュー分析", "hPurpose": "背景と目的",
           "hIntro": "キーワードに関する最近のイシューを集めて種別に分け、どの話題が新たに浮上し、それがブランドとどう関わるかを示します。",
           "cIssuesShort": "件", "hTitle": "トレンドイシューレポート", "meta": "調査国", "method": "進め方", "base": "基準ブランド",
           "none": "なし（イシュー種別で分類）", "asof": "調査日", "period": "イシュー記録日基準",
           "dateNote": "イシューの日付は記録された日であり、発売日や事件の発生日ではありません。",
           "cIssues": "イシュー数（重複除外）", "rawSuffix": "件", "riskNote": "安全・法規・評判の判定語で検出", "cTop1": "1位の種別", "cTop2": "2位の種別", "cRisk": "リスクイシュー",
           "share": "スコア", "expand": "すべて開く", "collapse": "すべて閉じる",
           "s1": "要約", "s2": "主なイシュー", "s3": "イシュー種別とブランド", "s4": "タイムライン",
           "s5": "示唆と次の分析", "s6": "全イシューと検索数", "s7": "イシュースコアの付き方",
           "map": "イシューマップ", "mapCap": "横軸は<b>イシュー記録日</b>、縦軸はイシュースコアです。",
           "mapHow": "マップの見方", "recent": "直近14日", "reset": "リセット",
           "thKw": "イシューキーワード", "thScore": "スコア", "thKind": "種別", "thDate": "記録日", "thVol": "月平均検索数",
           "thSeed": "シード", "thCount": "件数", "thRisk": "リスク", "thRange": "期間", "thNote": "内容",
           "thTotal": "直近12か月",
           "risk": "リスク", "search": "キーワード・種別で検索（スペース無視）",
           "dSum": "イシュー要約", "dDate": "記録日", "dSrc": "当時の出典", "dSerp": "収集された検索結果",
           "dCollected": "収集日", "dPre": "イシュー前に収集", "dNoAio": "AIによる概要なし",
           "dAio": "AIによる概要あり。保存されたスナップショットのため、当時と異なる場合があります。",
           "noSum": "要約なし", "volNote": "参考・検索数",
           "scoreBody": "スコアは、オートコンプリートに新しく現れた検索語を候補とし、その検索結果から要約と主要フレーズを作ったうえで<b>時宜性・明確さ・波及力</b>の三つの観点で評価して付けます。長すぎる検索語は下げ、他のトレンド信号があれば上げる補正が入ります。",
           "scoreRead": "読み方", "foot": "ListeningMind データ基準"},
}

# 공용 디자인 토큰 (_core/styles/design-tokens.css 와 같은 값)
#   standalone 스킬은 공용 CSS를 싣지 않고 토큰만 맞춘다 (search-context 와 같은 규약)
CSS = """
:root{--bg:#F7F8FA;--panel:#FFFFFF;--fg:#1E2A3A;--muted:#586882;--line:#E3E8F2;--chip:#F7F8FA;
--accent:#7F18FF;--hl:#FF247A;--ok:#2e8b57;--part:#8A6600;--bad:#C43D2F;
--cover-a:rgb(10,5,16);--cover-b:rgb(26,8,48);--cover-c:rgb(13,21,40);
--glow-1:rgba(127,24,255,.33);--glow-2:rgba(24,140,255,.18);
--radius:12px;--shadow-xs:0 1px 2px rgba(30,42,58,.04);--shadow-pop:0 10px 30px rgba(30,42,58,.16);
--sans:"Noto Sans KR","Pretendard","Noto Sans JP",system-ui,-apple-system,"Segoe UI",sans-serif;
--mono:ui-monospace,"SF Mono",Menlo,monospace;color-scheme:light}
:root[data-theme="dark"]{--bg:#14171c;--panel:#1c2027;--fg:#e6e9ee;--muted:#9aa3b2;--line:#2c323c;--chip:#262b34;
--accent:#7f9cff;--hl:#ff8a6b;--ok:#5cc28a;--part:#e0a84b;--bad:#ff8a7c;
--shadow-pop:0 10px 30px rgba(0,0,0,.5);color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.7 var(--sans)}
/* 스크롤바 · 공용 렌더러(_core/styles/design-tokens.css 의 Global Scrollbar)와 같은 모양.
   이 스킬은 standalone 이라 그 파일을 안 받으므로 여기 옮겨 적는다. 안 넣으면 스킬 페이지
   미리보기(iframe) 에 이 리포트만 스크롤바가 드러나 다른 스킬과 달라 보인다. */
*{scrollbar-width:thin;scrollbar-color:transparent transparent}
.is-scrolling{scrollbar-color:var(--line) transparent}
::-webkit-scrollbar{width:5px;height:5px}
::-webkit-scrollbar-track{background:transparent}
::-webkit-scrollbar-thumb{background:transparent;border-radius:4px}
.is-scrolling::-webkit-scrollbar-thumb{background:var(--line)}
.w{max-width:1180px;margin:0 auto;padding:28px 20px 72px}
h1{font-size:24px;margin:0 0 10px;letter-spacing:-.02em;line-height:1.45;text-wrap:balance}
.lead{color:var(--fg);opacity:.86;max-width:860px;margin:0 0 20px}
.meta{color:var(--muted);font-size:12.5px;border-bottom:1px solid var(--line);padding-bottom:16px;margin-bottom:22px}
.dash-card{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);box-shadow:var(--shadow-xs);overflow:hidden;margin-bottom:22px}
.dash-cover{background:linear-gradient(135deg,var(--cover-a) 0%,var(--cover-b) 50%,var(--cover-c) 100%);padding:22px 28px;position:relative;overflow:hidden}
.dash-cover::before{content:"";position:absolute;top:-50px;right:-30px;width:200px;height:200px;background:radial-gradient(circle,var(--glow-1) 0%,transparent 70%);pointer-events:none}
.dash-cover::after{content:"";position:absolute;bottom:-30px;left:35%;width:160px;height:160px;background:radial-gradient(circle,var(--glow-2) 0%,transparent 70%);pointer-events:none}
.dash-eyebrow{font-size:11px;font-weight:600;color:rgba(255,255,255,.4);letter-spacing:.06em;text-transform:uppercase;margin-bottom:6px;position:relative}
.dash-title{font-size:20px;font-weight:700;color:#fff;line-height:1.35;margin:0 0 8px;position:relative;text-wrap:balance}
.dash-seed{font-size:13px;color:rgba(255,255,255,.55);position:relative}
.dash-meta{font-size:11px;color:rgba(255,255,255,.35);margin-top:12px;position:relative;font-variant-numeric:tabular-nums}
.dash-purpose{padding:20px 24px;background:var(--bg);border-top:1px solid var(--line)}
.dash-purpose>b{display:block;font-size:11px;font-weight:700;color:var(--fg);letter-spacing:.08em;margin-bottom:4px}
.dash-purpose p b{color:var(--fg)}
.dash-purpose p{font-size:14px;line-height:1.7;margin:0;color:var(--muted)}
.dash-purpose h1.find{font-size:18px;font-weight:700;line-height:1.5;margin:16px 0 8px;color:var(--fg);
letter-spacing:-.01em;text-wrap:balance}
.dash-purpose p.lead{font-size:14px;line-height:1.75;color:var(--fg);margin:0}
.dash-purpose p.dnote{font-size:11.5px;color:var(--muted);margin:14px 0 0;padding-top:12px;
border-top:1px solid var(--line)}
.dash-card__head{font-size:14px;font-weight:700;padding:16px 20px;color:var(--fg)}
.dash-card__body{padding:0 20px 18px}
.glance-find{font-size:17px;font-weight:700;line-height:1.5;margin:0 0 8px;color:var(--fg);letter-spacing:-.01em;text-wrap:balance}
.glance-lead{font-size:14px;line-height:1.75;color:var(--fg);margin:0 0 16px}
.ds-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:8px}
.ds-kpi{background:var(--chip);border:1px solid var(--line);border-radius:8px;padding:12px 14px}
.ds-kpi__l{font-size:11px;font-weight:700;color:var(--muted);margin:0}
.ds-kpi__v{font-size:20px;font-weight:900;margin:2px 0 0;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
.ds-kpi__s{font-size:11px;color:var(--muted);margin:2px 0 0;line-height:1.6}
.card{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);padding:14px 16px;box-shadow:var(--shadow-xs)}
.card .v{font-size:25px;font-weight:700;font-variant-numeric:tabular-nums;letter-spacing:-.02em}
.card .l{color:var(--muted);font-size:12px;margin-top:3px}
details{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);margin:12px 0;box-shadow:var(--shadow-xs)}
summary{cursor:pointer;padding:13px 16px;font-size:15px;font-weight:700;list-style:none}
summary::-webkit-details-marker{display:none}
summary::before{content:"\\25B8";color:var(--accent);margin-right:9px;display:inline-block;transition:transform .15s}
details[open]>summary::before{transform:rotate(90deg)}
@media (prefers-reduced-motion:reduce){summary::before{transition:none}}
.body{padding:4px 16px 18px;border-top:1px solid var(--line)}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{text-align:left;padding:9px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-weight:600;font-size:12px;white-space:nowrap}
td.n{font-variant-numeric:tabular-nums;white-space:nowrap;font-family:var(--mono);font-size:12.5px}
.scroll{overflow-x:auto}
.kd{display:inline-block;padding:1px 8px;border-radius:999px;font-size:11.5px;
background:color-mix(in srgb,var(--c) 14%,transparent);color:var(--c);
border:1px solid color-mix(in srgb,var(--c) 38%,transparent);white-space:nowrap}
.rk{display:inline-block;padding:1px 6px;border-radius:4px;font-size:10.5px;
background:color-mix(in srgb,var(--bad) 12%,transparent);color:var(--bad);
border:1px solid color-mix(in srgb,var(--bad) 38%,transparent);margin-left:5px}
tr.kw{cursor:pointer} tr.kw:hover{background:var(--chip)}
tr.kw:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}
tr.kw td.k{font-weight:600}
.d1{font-weight:400;color:var(--muted);font-size:12px;margin-top:3px;max-width:430px}
tr.dtr{display:none} tr.dtr.on{display:table-row}
tr.dtr td{background:var(--chip)}
.dt{display:grid;grid-template-columns:1fr 1fr;gap:18px}
.dt b{font-size:12px}
.dt ul{margin:6px 0;padding-left:17px} .dt li{margin:3px 0;font-size:12.5px}
.muted{color:var(--muted);font-size:12px;margin:5px 0}
.src{font-size:11.5px;color:var(--muted);margin-top:7px}
.src a{color:var(--accent);text-decoration:none} .src a:hover{text-decoration:underline}
.ph{font-size:11.5px;color:var(--muted);margin-top:7px;line-height:1.8}
.pre{font-size:10.5px;background:color-mix(in srgb,var(--part) 14%,transparent);color:var(--part);
padding:1px 6px;border-radius:4px;border:1px solid color-mix(in srgb,var(--part) 38%,transparent)}
.note{background:var(--chip);border:1px solid var(--line);border-radius:8px;margin:14px 0 0;box-shadow:none}
.note summary{font-size:12px;font-weight:500;color:var(--muted);padding:9px 13px}
.note .body{padding:2px 13px 13px;font-size:12px;color:var(--muted)}
.note li{margin:4px 0}
#map{width:100%;height:430px;display:block}
.legend{display:flex;flex-wrap:wrap;gap:7px;margin:12px 0 6px;align-items:center}
.lg{cursor:pointer;padding:3px 11px;border-radius:999px;font-size:12px;background:var(--chip);
border:1px solid var(--line);color:var(--muted);user-select:none;font-family:inherit}
.lg.on{color:var(--fg);border-color:currentColor;background:var(--panel)}
.lg:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.lg i{font-style:normal;opacity:.75;margin-left:5px;font-size:11px}
#tip{position:fixed;z-index:50;pointer-events:none;opacity:0;transition:opacity .12s;
background:var(--panel);border:1px solid var(--line);border-radius:9px;padding:11px 13px;max-width:330px;
box-shadow:var(--shadow-pop)}
@media (prefers-reduced-motion:reduce){#tip{transition:none}}
#tip.on{opacity:1}
#tip .tk{font-weight:700;font-size:13px;margin-bottom:4px}
#tip .td{font-size:12px;line-height:1.6}
#tip .tm{font-size:11.5px;color:var(--muted);margin-top:7px;border-top:1px solid var(--line);padding-top:6px;
font-variant-numeric:tabular-nums}
#hl{font-size:12px;color:var(--muted);margin:8px 0 0;line-height:1.9}
#hl b{color:var(--fg);font-weight:600}
.cap{color:var(--muted);font-size:11.5px;margin-top:9px}
.srch{width:100%;max-width:330px;padding:7px 11px;background:var(--panel);border:1px solid var(--line);
border-radius:7px;color:var(--fg);font-size:13px;margin-bottom:11px;font-family:inherit}
.srch:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.foot{color:var(--muted);font-size:11.5px;margin-top:34px;border-top:1px solid var(--line);padding-top:15px}
.toc{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0 4px;align-items:center}
.toc a{color:var(--muted);font-size:12.5px;text-decoration:none;border:1px solid var(--line);
padding:4px 11px;border-radius:999px}
.toc a:hover{color:var(--fg);border-color:var(--muted)}
.toc a:focus-visible,#exp:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
#exp{background:var(--chip);border:1px solid var(--line);color:var(--muted);border-radius:7px;
padding:5px 13px;cursor:pointer;font-size:12.5px;font-family:inherit}
.tl{border-left:2px solid var(--c);padding:9px 0 9px 15px;margin:11px 0}
@media(max-width:720px){.dt{grid-template-columns:1fr} .d1{max-width:none}}
"""

# 종류별 색 · 리스크가 몰린 종류에 눈에 띄는 색(빨강)을 준다 (SKILL.md 6)
PALETTE = ["var(--accent)", "#3b82c4", "#2f9e7e", "#c9922c", "#8a6ff0", "#8a8f9a", "#5a7d9a"]
RISK_COLOR = "var(--bad)"


def cmd_render(a):
    d = load_json(a.data)
    ks = [r for r in d["issues"] if not r.get("drop")]
    dropped = {r["keyword"]: r["drop"] for r in d["issues"] if r.get("drop")}
    if not ks:
        sys.exit("❌ 남은 이슈가 없습니다. drop 을 확인하세요.")
    missing = [r["keyword"] for r in ks if not r.get("kind") or not r.get("desc")]
    if missing:
        sys.exit(f"❌ kind·desc 가 비어 있습니다 ({len(missing)}건): {', '.join(missing[:5])} …\n"
                 f"   brief.md 를 보고 채운 뒤 다시 실행하세요.")
    # 리스크 후보가 올라왔는데 판정하지 않은 이슈 · 그대로 두면 코드가 세운 후보가
    # 사람 판단 없이 리포트에 빨간 딱지로 나간다.
    unjudged = [r["keyword"] for r in ks if r.get("risk_candidate") and not r.get("risk_done")]
    if unjudged:
        sys.exit(f"❌ 리스크 판정이 안 된 이슈가 있습니다 ({len(unjudged)}건): "
                 f"{', '.join(unjudged[:5])} …\n"
                 f"   brief.md 의 「리스크 판정」을 보고 risk 를 정한 뒤 risk_done 을 true 로 두세요.")
    T = LABELS.get(a.lang, LABELS["kr"])
    e = html.escape
    meta = json.loads(Path(a.meta).read_text(encoding="utf-8")) if a.meta else {}

    TOT = sum(r["score"] for r in ks) or 1
    kinds = [k for k, _ in Counter(r["kind"] for r in ks).most_common()]
    if len(kinds) > KIND_MAX:
        sys.exit(f"❌ 이슈 종류가 {len(kinds)}개입니다 · {KIND_MAX}개를 넘기지 마세요: {', '.join(kinds)}")
    # 리스크가 **몰린** 종류에 빨강을 준다 (SKILL.md 6).
    # 건수가 아니라 비율로 고른다 — 큰 종류가 리스크 1~2건만 품어도 빨강을 가져가면
    # 정작 전부 리스크인 작은 종류(안전 등)가 눈에 띄지 않는다.
    def risk_ratio(k):
        g = [r for r in ks if r["kind"] == k]
        return (sum(1 for r in g if r["risk"]) / len(g)) if g else 0
    risky = max(kinds, key=risk_ratio, default=None)
    has_risk = risky is not None and risk_ratio(risky) >= 0.5
    COLOR = {}
    pi = 0
    for k in kinds:
        if k == risky and has_risk:
            COLOR[k] = RISK_COLOR
        else:
            COLOR[k] = PALETTE[pi % len(PALETTE)]
            pi += 1

    risk_n = sum(1 for r in ks if r["risk"])
    by_score = sorted(ks, key=lambda x: -x["score"])
    top = [r for r in by_score if r.get("top")][:TOP_MAX] or by_score[:TOP_MAX]

    def kstat(k):
        g = [r for r in ks if r["kind"] == k]
        return len(g), sum(r["score"] for r in g), sum(1 for r in g if r["risk"]), \
               (min(r["date"] for r in g), max(r["date"] for r in g))

    def chips(r):
        return f'<span class="rk">{e(T["risk"])}</span>' if r["risk"] else ""

    def detail(r):
        s = f'<div class="dt"><div class="dl"><b>{e(T["dSum"])}</b>'
        s += ("<ul>" + "".join(f"<li>{e(t)}</li>" for t in r["summary"]) + "</ul>") if r["summary"] \
             else f'<p class="muted">{e(T["noSum"])}</p>'
        s += f'<p class="muted">{e(T["dDate"])} {e(r["date"])}</p>'
        if r["links"]:
            doms = "".join(
                f'<a href="{e(u)}" target="_blank" rel="noopener">{e(u.split("/")[2] if "://" in u else u)}</a> '
                for u in r["links"])
            s += f'<p class="src">{e(T["dSrc"])} · {doms}</p>'
        s += '</div><div class="dr">'
        if r.get("aio_at"):
            s += f'<b>{e(T["dSerp"])} ({e(T["dCollected"])} {e(r["aio_at"])})</b>'
            if r["aio_at"] < r["date"]:
                s += f' <span class="pre">{e(T["dPre"])}</span>'
            s += f'<p class="muted">{e(T["dAio"])}</p>'
        else:
            s += f'<b>{e(T["dSerp"])}</b><p class="muted">{e(T["dNoAio"])}</p>'
        if r["phrases"]:
            s += '<p class="ph">' + " · ".join(e(p) for p in r["phrases"][:8]) + "</p>"
        return s + "</div></div>"

    def row(r, seed=False):
        c = COLOR[r["kind"]]
        tds = (f'<td class="k">{e(r["keyword"])} {chips(r)}<div class="d1">{e(r["desc"])}</div></td>'
               f'<td class="n">{r["score"]:.2f}</td>'
               f'<td><span class="kd" style="--c:{c}">{e(r["kind"])}</span></td>'
               f'<td class="n">{e(r["date"])}</td><td class="n">{fmt(r.get("vol_avg"))}</td>')
        if seed:
            tds += f'<td class="n">{e("·".join(r["seeds"][:2]))}</td>'
        ds = f' data-s="{e(nospace(r["keyword"] + r["kind"] + r["desc"]))}"' if seed else ""
        span = 6 if seed else 5
        return (f'<tr class="kw" tabindex="0"{ds}>{tds}</tr>'
                f'<tr class="dtr"><td colspan="{span}">{detail(r)}</td></tr>')

    krows = ""
    for k in kinds:
        n, sc, rk, (d0, d1) = kstat(k)
        g = sorted([r for r in ks if r["kind"] == k], key=lambda y: -y["score"])
        krows += (f'<tr><td><span class="kd" style="--c:{COLOR[k]}">{e(k)}</span></td><td class="n">{n}</td>'
                  f'<td class="n">{sc / TOT * 100:.1f}%</td><td class="n">{rk}</td>'
                  f'<td class="n">{e(d0)}~{e(d1)}</td><td>{e(g[0]["keyword"])}</td></tr>')

    seeds = d.get("seed_counts", {})
    brows = "".join(
        f'<tr><td>{e(s)}</td><td class="n">{c}</td>'
        f'<td class="n">{max([r["score"] for r in ks if s in r["seeds"]] + [0]):.2f}</td>'
        f'<td class="n">{sum(1 for r in ks if s in r["seeds"])}</td></tr>'
        for s, c in seeds.items())

    vol = sorted([r for r in ks if r.get("vol_avg")], key=lambda y: -(y["vol_avg"] or 0))
    vrows = "".join(
        f'<tr><td>{e(r["keyword"])}</td><td><span class="kd" style="--c:{COLOR[r["kind"]]}">{e(r["kind"])}</span></td>'
        f'<td class="n">{r["score"]:.2f}</td><td class="n">{fmt(r["vol_avg"])}</td>'
        f'<td class="n">{fmt(r.get("vol_total"))}</td><td class="n">{e(r["date"])}</td></tr>' for r in vol)

    tl = "".join(
        f'<div class="tl" style="--c:{COLOR[r["kind"]]}">'
        f'<div style="font-size:12px;color:var(--muted)">{e(r["date"])} · {r["score"]:.2f} · '
        f'<span class="kd" style="--c:{COLOR[r["kind"]]}">{e(r["kind"])}</span> {chips(r)}</div>'
        f'<div style="font-weight:600;margin:3px 0">{e(r["keyword"])}</div>'
        f'<div style="font-size:12.5px">{e(r["desc"])}</div>'
        + (f'<div class="muted">{e(T["dSerp"])} ({e(T["dCollected"])} {e(r["aio_at"])})'
           + (f' · {e(T["dPre"])}' if r["aio_at"] < r["date"] else "") + "</div>"
           if r.get("aio_at") else f'<div class="muted">{e(T["dNoAio"])}</div>')
        + "</div>" for r in sorted(top, key=lambda y: y["date"]))

    pts = json.dumps([{"k": r["keyword"], "s": r["score"], "d": r["date"], "c": r["kind"],
                       "r": bool(r["risk"]), "t": r["desc"]} for r in ks], ensure_ascii=False)
    note = (f'{e(T["dateNote"])}<br>{meta.get("note", "")}')
    seedline = " · ".join(f"{e(s)} {c}" for s, c in seeds.items())

    html_out = f"""<!doctype html><html lang="{ {'kr':'ko','jp':'ja','us':'en'}[a.lang] }"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(meta.get('title') or T['hTitle'])}</title>
<style>{CSS}</style></head><body><div class="w">
<div class="dash-card"><div class="dash-cover">
<div class="dash-eyebrow">{e(T['cover'])} · {e(T['market'])} {e(meta.get('gl','kr').upper())}</div>
<div class="dash-title">{e(T['hTitleFixed'])}</div>
<div class="dash-seed">{e(T['q0'])}{e(meta.get('seed') or '')}{e(T['q1'])}</div>
<div class="dash-meta">{e(T['asof'])}: {e(meta.get('asof',''))} · {e(T['period'])} {e(str(meta.get('period_days','90')))} ·
{e(T['cIssuesShort'])} {len(ks)} · {e(T['cRisk'])} {risk_n} · {e(T['method'])} {e(meta.get('method',''))} ·
{e(T['base'])} {e(meta.get('brand') or T['none'])}</div>
</div><div class="dash-purpose"><b>{e(T['hPurpose'])}</b><p>{e(T['hIntro'])}</p></div></div>

<div class="dash-card"><div class="dash-card__head">{e(T['glance'])}</div><div class="dash-card__body">
<h1 class="glance-find">{meta.get('headline') or ''}</h1>
<p class="glance-lead">{meta.get('lead','')}</p>
<div class="ds-kpis">
<div class="ds-kpi"><p class="ds-kpi__l">{e(T['cIssues'])}</p><p class="ds-kpi__v">{len(ks)}</p>
<p class="ds-kpi__s">{e(T['thSeed'])} {len(seeds)} · {d.get('raw', 0)}{e(T['rawSuffix'])}</p></div>
<div class="ds-kpi"><p class="ds-kpi__l">{e(T['cTop1'])}</p><p class="ds-kpi__v" style="color:{COLOR[kinds[0]]}">{kstat(kinds[0])[1]/TOT*100:.1f}%</p>
<p class="ds-kpi__s">{e(kinds[0])} · {kstat(kinds[0])[0]}{e(T['rawSuffix'])}</p></div>
<div class="ds-kpi"><p class="ds-kpi__l">{e(T['cTop2'])}</p><p class="ds-kpi__v" style="color:{COLOR[kinds[1]] if len(kinds)>1 else 'var(--fg)'}">{(kstat(kinds[1])[1]/TOT*100 if len(kinds)>1 else 0):.1f}%</p>
<p class="ds-kpi__s">{e(kinds[1]) if len(kinds)>1 else '-'}{f" · {kstat(kinds[1])[0]}{T['rawSuffix']}" if len(kinds)>1 else ''}</p></div>
<div class="ds-kpi"><p class="ds-kpi__l">{e(T['cRisk'])}</p><p class="ds-kpi__v" style="color:var(--bad)">{risk_n}</p>
<p class="ds-kpi__s">{e(T['riskNote'])}</p></div>
</div>
<p class="dnote">{note}</p></div></div>
<div class="toc"><a href="#s1">{e(T['s1'])}</a><a href="#s2">{e(T['s2'])}</a><a href="#s3">{e(T['s3'])}</a>
<a href="#s4">{e(T['s4'])}</a><a href="#s5">{e(T['s5'])}</a><a href="#s6">{e(T['s6'])}</a><a href="#s7">{e(T['s7'])}</a>
<button id="exp" type="button">{e(T['expand'])}</button></div>
<div style="background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);padding:16px;margin:14px 0;box-shadow:var(--shadow-xs)">
<div class="legend" id="lg"><button class="lg" id="rst" type="button" disabled>&#8634; {e(T['reset'])}</button></div>
<canvas id="map" role="img" aria-label="{e(T['map'])}"></canvas><div id="hl"></div><div id="tip"></div>
<p class="cap">{e(T['map'])} · {T['mapCap']}</p>
<details class="note"><summary>+ {e(T['mapHow'])}</summary><div class="body">{meta.get('map_how','')}<br>
{e(T['meta'])} {e(meta.get('gl','kr'))} · {seedline} · {e(T['asof'])} {e(meta.get('asof',''))}</div></details>
</div>
<details id="s1" open><summary>1. {e(T['s1'])}</summary><div class="body">{meta.get('summary_html','')}
<details class="note"><summary>+ {e(meta.get('note_label','조회 기준과 제외한 이슈'))}</summary><div class="body">
{meta.get('method_note','')}<br>
<b>제외</b> · {' / '.join(f'{e(k)}({e(v)})' for k,v in dropped.items()) if dropped else '없음'}
{f"<br><b>{WORD_MAX}단어 초과 제외</b> · {len(d.get('over_word_max') or [])}건" if d.get('over_word_max') else ''}
</div></details></div></details>
<details id="s2"><summary>2. {e(T['s2'])} ({len(top)})</summary><div class="body"><div class="scroll">
<table><thead><tr><th>{e(T['thKw'])}</th><th>{e(T['thScore'])}</th><th>{e(T['thKind'])}</th><th>{e(T['thDate'])}</th><th>{e(T['thVol'])}</th></tr></thead>
<tbody>{''.join(row(r) for r in top)}</tbody></table></div></div></details>
<details id="s3"><summary>3. {e(T['s3'])}</summary><div class="body"><div class="scroll">
<table><thead><tr><th>{e(T['thKind'])}</th><th>{e(T['thCount'])}</th><th>{e(T['share'])}</th><th>{e(T['thRisk'])}</th><th>{e(T['thRange'])}</th><th>{e(T['thNote'])}</th></tr></thead><tbody>{krows}</tbody></table></div>
<div class="scroll" style="margin-top:18px"><table><thead><tr><th>{e(T['thSeed'])}</th><th>{e(T['thCount'])}</th><th>{e(T['thScore'])}</th><th>{e(T['thNote'])}</th></tr></thead><tbody>{brows}</tbody></table></div></div></details>
<details id="s4"><summary>4. {e(T['s4'])}</summary><div class="body">{tl}</div></details>
<details id="s5"><summary>5. {e(T['s5'])}</summary><div class="body">{meta.get('implications_html','')}</div></details>
<details id="s6"><summary>6. {e(T['s6'])}</summary><div class="body">
<input class="srch" id="q" placeholder="{e(T['search'])}" aria-label="{e(T['search'])}">
<div class="scroll"><table id="allt"><thead><tr><th>{e(T['thKw'])}</th><th>{e(T['thScore'])}</th><th>{e(T['thKind'])}</th><th>{e(T['thDate'])}</th><th>{e(T['thVol'])}</th><th>{e(T['thSeed'])}</th></tr></thead>
<tbody>{''.join(row(r, seed=True) for r in by_score)}</tbody></table></div>
<h4 style="font-size:13px;margin:22px 0 7px">{e(T['volNote'])} ({len(vol)}/{len(ks)})</h4>
<div class="scroll"><table><thead><tr><th>{e(T['thKw'])}</th><th>{e(T['thKind'])}</th><th>{e(T['thScore'])}</th><th>{e(T['thVol'])}</th><th>{e(T['thTotal'])}</th><th>{e(T['thDate'])}</th></tr></thead><tbody>{vrows}</tbody></table></div>
<details class="note"><summary>+ {e(T['volNote'])}</summary><div class="body">{meta.get('volume_note','')}</div></details>
</div></details>
<details id="s7"><summary>7. {e(T['s7'])}</summary><div class="body"><p>{T['scoreBody']}</p>
<p><b>{e(T['scoreRead'])}.</b> {meta.get('score_read','')}</p></div></details>
<div class="foot">{SKILL_NAME} v{SKILL_VERSION} · {e(T['foot'])} {e(meta.get('asof',''))}</div>
</div>
<script>
const PTS={pts},COLOR={json.dumps(COLOR, ensure_ascii=False)},RECENT={json.dumps(T['recent'])};
const EXP={json.dumps(T['expand'])},CLP={json.dumps(T['collapse'])};
let sel=null;
const cv=document.getElementById('map'),cx=cv.getContext('2d'),lg=document.getElementById('lg'),
      hl=document.getElementById('hl'),tip=document.getElementById('tip'),rst=document.getElementById('rst');
const esc=s=>String(s).replace(/[&<>"]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}})[c]);
const TOTS=PTS.reduce((a,p)=>a+p.s,0);
function setSel(k){{
  sel=k;
  [...lg.querySelectorAll('.lg[data-k]')].forEach(c=>c.classList.toggle('on',c.dataset.k===sel));
  hl.innerHTML=sel?'<b>'+esc(sel)+'</b> · '+PTS.filter(p=>p.c===sel).sort((a,b)=>b.s-a.s)
      .map(p=>esc(p.k)+' '+p.s.toFixed(2)).join(' · '):'';
  rst.disabled=!sel; draw();
}}
Object.keys(COLOR).forEach(k=>{{
  const g=PTS.filter(p=>p.c===k); if(!g.length)return;
  const sc=g.reduce((a,p)=>a+p.s,0);
  const b=document.createElement('button');b.type='button';b.className='lg';b.dataset.k=k;b.style.color=COLOR[k];
  b.innerHTML='<span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:'
    +COLOR[k]+';margin-right:6px"></span>'+esc(k)+'<i>'+g.length+' · '+Math.round(sc/TOTS*100)+'%</i>';
  b.onclick=()=>setSel(sel===k?null:k);
  lg.appendChild(b);
}});
rst.onclick=()=>setSel(null);
const ds=PTS.map(p=>new Date(p.d)),d0=Math.min(...ds),d1=Math.max(...ds),smax=Math.max(...PTS.map(p=>p.s));
const P={{l:46,r:18,t:16,b:30}};
const css=n=>getComputedStyle(document.body).getPropertyValue(n).trim();
function pos(p,W,H){{return[P.l+(new Date(p.d)-d0)/((d1-d0)||1)*(W-P.l-P.r),
  H-P.b-(Math.sqrt(p.s)/Math.sqrt(smax))*(H-P.t-P.b)];}}
function draw(){{
  const R=devicePixelRatio||1,W=cv.clientWidth,H=430;
  cv.width=W*R;cv.height=H*R;cx.setTransform(R,0,0,R,0,0);cx.clearRect(0,0,W,H);
  const line=css('--line'),mu=css('--muted'),fg=css('--fg'),panel=css('--panel');
  const d14=d1-14*864e5;
  if(d14>d0){{const x14=P.l+(d14-d0)/((d1-d0)||1)*(W-P.l-P.r);
    cx.fillStyle=css('--chip');cx.fillRect(x14,P.t,W-P.r-x14,H-P.t-P.b);
    cx.fillStyle=mu;cx.font='10.5px system-ui';cx.textAlign='right';
    cx.fillText(RECENT+' · '+PTS.filter(p=>new Date(p.d)>=d14).length,W-P.r-4,P.t+12);}}
  cx.strokeStyle=line;cx.fillStyle=mu;cx.font='11px system-ui';cx.lineWidth=1;
  [0,1,4,9,16,25,36].filter(v=>v<=smax).forEach(v=>{{
    const y=H-P.b-(Math.sqrt(v)/Math.sqrt(smax))*(H-P.t-P.b);
    cx.beginPath();cx.moveTo(P.l,y);cx.lineTo(W-P.r,y);cx.stroke();
    cx.textAlign='right';cx.fillText(v,P.l-7,y+4);}});
  for(let m=0;m<=3;m++){{const t=d0+(d1-d0)*m/3,x=P.l+(W-P.l-P.r)*m/3;
    cx.textAlign='center';cx.fillText(new Date(t).toISOString().slice(5,10),x,H-9);}}
  PTS.forEach(p=>{{const[x,y]=pos(p,W,H),act=!sel||p.c===sel;
    cx.globalAlpha=act?1:.15;cx.beginPath();cx.arc(x,y,act&&sel?7:5,0,7);
    cx.fillStyle=COLOR[p.c];cx.fill();
    if(p.r){{cx.strokeStyle=css('--bad');cx.lineWidth=1.6;cx.stroke();}}
    if(act&&sel){{cx.strokeStyle=panel;cx.lineWidth=1.8;cx.stroke();}}}});
  cx.globalAlpha=1;
  if(sel){{const used=[];
    cx.fillStyle=fg;cx.font='11px system-ui';cx.textAlign='left';
    PTS.filter(p=>p.c===sel).sort((a,b)=>b.s-a.s).forEach(p=>{{
      const[x,y]=pos(p,W,H),t=p.k.length>14?p.k.slice(0,14)+'\\u2026':p.k,
            tw=cx.measureText(t).width,tx=Math.min(x+10,W-P.r-tw-2),ty=y-9;
      if(used.some(u=>Math.abs(u[0]-tx)<tw+8&&Math.abs(u[1]-ty)<13))return;
      used.push([tx,ty]);cx.fillText(t,tx,ty);}});}}
}}
cv.onmousemove=ev=>{{const r=cv.getBoundingClientRect(),mx=ev.clientX-r.left,my=ev.clientY-r.top;
  const W=cv.clientWidth,H=430;let hit=null,hd=1e9;
  PTS.forEach(p=>{{const[x,y]=pos(p,W,H),dd=(mx-x)**2+(my-y)**2;if(dd<81&&dd<hd){{hd=dd;hit=p;}}}});
  if(!hit){{tip.classList.remove('on');cv.style.cursor='default';return;}}
  cv.style.cursor='pointer';
  tip.innerHTML='<div class="tk" style="color:'+COLOR[hit.c]+'">'+esc(hit.k)+'</div>'
    +'<div class="td">'+esc(hit.t)+'</div><div class="tm">'+esc(hit.d)+' · '+esc(hit.c)
    +(hit.r?' · <span style="color:'+css('--bad')+'">'+{json.dumps(T['risk'])}+'</span>':'')
    +'<br>'+{json.dumps(T['thScore'])}+' '+hit.s.toFixed(2)+'</div>';
  tip.classList.add('on');
  const tw=tip.offsetWidth,th=tip.offsetHeight;
  let lx=ev.clientX+14;if(lx+tw>innerWidth-8)lx=ev.clientX-tw-14;
  tip.style.left=lx+'px';tip.style.top=Math.max(8,Math.min(ev.clientY-th/2,innerHeight-th-8))+'px';}};
cv.onmouseleave=()=>tip.classList.remove('on');
addEventListener('resize',draw);
matchMedia('(prefers-color-scheme:dark)').addEventListener('change',draw);
draw();
function toggle(r){{const n=r.nextElementSibling;if(n&&n.classList.contains('dtr'))n.classList.toggle('on');}}
document.querySelectorAll('tr.kw').forEach(r=>{{
  r.onclick=()=>toggle(r);
  r.onkeydown=ev=>{{if(ev.key==='Enter'||ev.key===' '){{ev.preventDefault();toggle(r);}}}};}});
document.getElementById('q').oninput=ev=>{{
  const q=ev.target.value.replace(/\\s/g,'');
  document.querySelectorAll('#allt tr.kw').forEach(r=>{{
    const ok=!q||r.dataset.s.includes(q);r.style.display=ok?'':'none';
    const n=r.nextElementSibling;if(n){{n.style.display=ok?'':'none';n.classList.remove('on');}}}});}};
document.getElementById('exp').onclick=()=>{{
  const all=[...document.querySelectorAll('details:not(.note)')],any=all.some(x=>!x.open);
  all.forEach(x=>x.open=any);document.getElementById('exp').textContent=any?CLP:EXP;}};
document.querySelectorAll('.toc a').forEach(x=>x.onclick=()=>{{
  const t=document.querySelector(x.getAttribute('href'));if(t)t.open=true;}});
</script></body></html>"""
    Path(a.out).write_text(html_out, encoding="utf-8")
    print(f"✓ {a.out} · 이슈 {len(ks)}건 · 주요 {len(top)}건 · 리스크 {risk_n}건 · 종류 {len(kinds)}개")
    if dropped:
        print(f"  제외 {len(dropped)}건")


def main():
    p = argparse.ArgumentParser(description="Trend Issue Report")
    s = p.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("merge")
    x.add_argument("--seed", action="append", required=True, help="시드이름=파일경로 (여러 번)")
    x.add_argument("--out", required=True)
    x = s.add_parser("classify")
    x.add_argument("--merged", required=True); x.add_argument("--lang", default="kr", choices=["kr", "us", "jp"])
    x.add_argument("--out", required=True)
    x = s.add_parser("match")
    x.add_argument("--classified", required=True); x.add_argument("--aio"); x.add_argument("--volumes")
    x.add_argument("--out", required=True)
    x = s.add_parser("brief"); x.add_argument("--matched", required=True); x.add_argument("--out", required=True)
    x = s.add_parser("render")
    x.add_argument("--data", required=True); x.add_argument("--meta")
    x.add_argument("--lang", default="kr", choices=["kr", "us", "jp"]); x.add_argument("--out", required=True)
    a = p.parse_args()
    {"merge": cmd_merge, "classify": cmd_classify, "match": cmd_match,
     "brief": cmd_brief, "render": cmd_render}[a.cmd](a)


if __name__ == "__main__":
    main()
