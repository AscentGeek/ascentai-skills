#!/usr/bin/env python3
"""check_report.py · Search Cluster 리포트에 필수 기능이 빠지지 않았는지 정적으로 확인한다.

  python3 scripts/check_report.py "{WORKDIR}/report.html"

기능 목록은 references/report-features.md 와 같게 유지한다. 하나라도 빠지면 exit 1.
"""
import json
import re
import sys
from pathlib import Path

CHECKS = [
    ("요약", '<h2>요약</h2>', '<h2>Summary</h2>', '<h2>要約</h2>'),
    ("마케팅 할 일(M1…)", '<span class="no">M1</span>'),
    ("클러스터 맵 · 캔버스 · 데이터", 'id="cv"', 'id="sc-data"'),
    ("2단계 배치 (클러스터 안 ForceAtlas2 → 면적 고르게 펴기 → 덩어리 촘촘히 배치)", "function layout(", "function fa2(", "computeHulls()", "Math.sqrt((rk[j]+0.5)/n)"),
    ("맵 · 확대/축소/맞춤", 'data-z="in"', 'data-z="out"', 'data-z="fit"'),
    ("맵 · 연결선/경계/사이 선 흐리게/이름/자동 맞춤 켜고 끄기", 'id="o-edge"', 'id="o-hull"', 'id="o-fade"', 'id="o-lab"', 'id="o-fit"'),
    ("맵 · 클러스터 크기 기준(키워드 수 / 검색량) · 덩어리 크기와 목록 순서", 'id="o-basis"', "function radii(", "function pack(", "sizeOf(y,b)-sizeOf(x,b)"),
    ("FA2 gravity 0.65", "grav=0.65"),
    ("빠른 답 · 질문 중 SERP 조회 도구 (질문당 최대 3번)", "name:'serp_lookup'", "SERPMAX=3", "function serpNote("),
    ("깊은 답 · 대화창 웹검색 요청문 복사 → 저장소로 답 돌려받기", 'id="deep"', "function deepAsk(", "'deepAsk/'+id", "onSnapshot"),
    ("클러스터 이름 바꾸기 (목록 ✎ · 선택 막대 · 저장 · 원래 이름)", "function cn(", "function renEd(", "function setName(", "clusterNames/", "data-ren-reset"),
    ("키워드 상세 표 (월 평균 · 연간 · 증감률 · 트렌드 · CPC · 광고 경쟁도 · 인텐트 · 정렬 · 클러스터 필터)", 'id="kwt"', 'data-s="g"', 'data-s="m"', "function spark(", "function drawKw(", "function kwFollow(", 'id="kwpg"', "function drawPg(", 'id="kwsort"', '<option value="t">', 'class="kwi"', "KW.it[x]=!KW.it[x]", "function itKey("),
    ("섹션 접기 (섹션별 버튼 · 섹션 막대 · 모두 접기 · 상태 기억)", 'class="secbar"', 'class="ctog"', "function setSec(", "localStorage.setItem(SECK"),
    ("선택한 클러스터만 크게 (밖으로 나가는 선 제외)", 'id="o-only"', "function ISO(", "if(iso&&(CL[a]!==foc||CL[b]!==foc))continue;", "if(!iso)pass(false);"),
    ("근거 번호를 읽을 수 있는 출처로 표시 (페이지 안 분석)", "function evText(", "esc(E(a))"),
    ("클러스터 목록(범례) · 누르면 선택", 'id="legend"', "selectCluster("),
    ("키워드 호버 카드 · 이웃 강조", 'id="tip"', "NB[hov]"),
    ("키워드 찾기", 'id="fq"', 'id="flist"'),
    ("빈 곳 클릭 · 선택 해제", "else if(st.sel>=0&&!busyAna())unselect()"),
    ("질문·클러스터 분석 채팅", 'id="chat"', 'id="selbar"', 'id="thread"', 'id="sug"', 'id="q"'),
    ("채팅 근거 (클러스터 데이터 · 키워드 칩)", "chatContext()", "data-kw2"),
    ("선택한 클러스터 · 이어진 클러스터 칩", "data-cl="),
    ("리포트 SERP 재사용", "D.pre&&D.pre[k]"),
    ("클러스터 분석 SERP 키워드(허브 + 검색량 상위)", "function serpKeys("),
    ("대화는 지금 것만 (지난 대화 복원 안 함 · 새 분석/다른 클러스터면 비움 · 대화 비우기)", "function resetThread(", "function threadCid(", 'data-clear="1"', "resetThread();st.sel=ci;"),
    ("페이지 안 클러스터 분석 (Claude · ListeningMind serp)", "use('sample')", "callTool(D.lm,'serp'"),
    ("연결 요청 (Claude/커넥터 없음 · 권한 설정)", "noSample", "noMcp", "permissions"),
    ("분석 저장·다시 보기", "clusterAna/", 'id="savedlist"'),
    ("저장된 분석 카드 · 하나만 펼침", 'details class="svc"', "details.svc[open]"),
]
CLAUDE_ONLY = {"채팅 기록 저장 (보는 사람별 · user.id)", "페이지 안 클러스터 분석 (Claude · ListeningMind serp)",
               "연결 요청 (Claude/커넥터 없음 · 권한 설정)", "분석 저장·다시 보기", "저장된 분석 카드 · 하나만 펼침",
               "빠른 답 · 질문 중 SERP 조회 도구 (질문당 최대 3번)", "깊은 답 · 대화창 웹검색 요청문 복사 → 저장소로 답 돌려받기"}
GPT_CHECKS = [("ChatGPT · 질문·클러스터 분석 요청문 복사", "handoff({role:'a'", "handoff({role:'ana'", "copyText(", "recopy")]


REMOVED_FUNCS = ("saveChat", "loadChat", "chatDoc")  # v1.7.1에서 지운 함수 · 부르는 곳이 남으면 질문 답이 실패한다


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    html = Path(sys.argv[1]).read_text(encoding="utf-8")
    m = re.search(r'<script type="application/json" id="sc-data">(.*?)</script>', html, re.S)
    data = json.loads(m.group(1).replace("<\\/", "</")) if m else {}
    host = data.get("host", "claude")
    print(f"· 대상 도구 {host} · 키워드 {len(data.get('K', [])):,} · 클러스터 {len(data.get('clusters', []))}")
    checks = CHECKS if host == "claude" else [c for c in CHECKS if c[0] not in CLAUDE_ONLY] + GPT_CHECKS
    miss = []
    if not data.get("K") or not data.get("clusters") or len(data.get("CL", [])) != len(data.get("K", [])):
        miss.append("맵 데이터")
        print("✗ 맵 데이터 (키워드·클러스터 배열)")
    if host == "chatgpt":
        texts = json.dumps(data.get("t", {}), ensure_ascii=False)
        body = re.sub(r"<script.*?</script>|<style.*?</style>", "", html, flags=re.S)
        ok = "Claude" not in texts and "Claude" not in re.sub(r"lm-search-cluster v[0-9.]+", "", body)
        print(("✓ " if ok else "✗ ") + "ChatGPT · 보이는 문구에 Claude 안내 없음")
        if not ok:
            miss.append("ChatGPT · 보이는 문구에 Claude 안내 없음")
    for name, *need in checks:
        ok = any(n in html for n in need) if name == "요약" else all(n in html for n in need)
        print(("✓ " if ok else "✗ ") + name)
        if not ok:
            miss.append(name)
    gone = [f for f in REMOVED_FUNCS if re.search(r"\b" + f + r"\(", html)]
    print(("✗ " if gone else "✓ ") + "지운 함수를 부르는 곳 없음" + (f" · {', '.join(gone)}" if gone else ""))
    if gone:
        miss.append("지운 함수 호출")
    if miss:
        print(f"❌ 빠진 기능 {len(miss)}개 · 렌더러(scl.py · page.js)를 확인하세요. 리포트를 넘기지 마세요.")
        return 1
    print("✓ 필수 기능 모두 확인")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
