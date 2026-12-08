#!/usr/bin/env python3
"""check_report.py · 비교 리포트에 필수 기능이 빠지지 않았는지 정적으로 확인한다.

  python3 scripts/check_report.py "{WORKDIR}/report.html"

기능 목록은 references/report-features.md 와 같게 유지한다. 하나라도 빠지면 exit 1.
"""
import json
import re
import sys
from pathlib import Path

CHECKS = [
    ("헤더 · 비교 모드와 A/B", 'class="modechip"', 'class="vs"'),
    ("요약", 'id="cc-data"', "<h2>요약</h2>|<h2>Summary</h2>|<h2>要約</h2>"),
    ("유사점 S1… · 차이점 D1…", '<span class="no">S1</span>', '<span class="no">D1</span>', '<span class="no">D3</span>'),
    ("차이점마다 경로 변화 비교 (과거·A 경로 vs 현재·B 경로)", 'class="pcmp"', 'class="pr '),
    ("마케팅 할 일 (M1…)", '<span class="no">M1</span>'),
    ("할 일의 SERP 근거 (AI 개요 · 검색 결과 1~3위)", 'class="evs"', 'class="evi"'),
    ("모바일 폭 넘침 방지 (할 일 카드 열 최소폭 · 줄바꿈)", "minmax(min(380px,100%),1fr)", "overflow-wrap:anywhere"),
    ("키워드 칩 · 두 쪽 월 검색량", 'class="sh"'),
    ("경로 맵 두 개", 'id="map-A"', 'id="map-B"', "MapView('A')", "MapView('B')"),
    ("키워드 비교 색 · 기준 파란색 / 비교 대상 주황색", "body.mode-keyword{--ca:#1D63ED;--cx:#F08A00}"),
    ("맵 범례 · 검은색/초록색/빨간색", 'class="lgd"', '<i class="cb">', '<i class="ca">', '<i class="cx">'),
    ("좌우 배치 · 경로 색 (두 쪽/A만/B만)", "grid-template-columns:minmax(0,1fr) minmax(0,1fr)", "inTree(OTHER,id,side)", "--cb:#111111", "--ca:#1E9E4F", "--cx:#E0352B"),
    ("확대/축소/맞춤", 'data-z="in"', 'data-z="out"', 'data-z="fit"'),
    ("상위 3개 + 더보기/접기", '"keep": [3, 3, 3]', "act==='more'"),
    ("두 맵 동시 강조 · 없는 쪽 표시", "hlAll(", 'class="abs"'),
    ("호버 카드 · 두 쪽 비중", 'id="pop"', "shareHtml("),
    ("키워드 검색 · 맵 하이라이트 · 확대", 'id="fq"', 'id="flist"', 'id="fgo"', "findGo(", "focus("),
    ("검색량으로 본 유사점과 차이점 (시드 검색량 · 두 표 나란히)", 'class="svs"', 'class="sdgrid"', 'class="ctb imp"'),
    ("경로 분석 버튼 · 쪽마다 시드→키워드 경로", 'id="mapsel"', "pathFor(", "data-go="),
    ("섹션 접기", 'id="secbar"'),
    ("한쪽 맵만 크게 보기", 'id="vsw"', "data-solo=", "setView("),
    ("맵 전체 펼치기 · 전체 접기", 'data-z="all"', 'data-z="none"', "expandAll("),
    ("분기 비중 비교 표", 'class="ctb"', "tr data-kw="),
    ("질문 채팅 (선택 바 · 대화 · 추천 · 입력)", 'id="chat"', 'id="selbar"', 'id="thread"', 'id="sug"', 'id="q"'),
    ("채팅 근거 · 두 경로 데이터와 차이", "chatContext()", "data-kw2"),
]
CLAUDE_ONLY = [
    ("사용자 Claude로 답변", "use('sample')"),
    ("대화 저장 (보는 사람별)", "data/users/me/chat/"),
    ("연결 · 권한 안내", "noSample", "permissions"),
    ("페이지 안 경로 분석 (Claude · ListeningMind serp · 미리 받은 SERP)", "sample.json(", "callTool(D.lm,'serp'", "D.pre"),
    ("저장된 경로 분석 카드", 'id="savedlist"', "pathAna/"),
    ("게시 전 파일 미리보기 · 분석 요청 복사", "offCopiedP", "D.hprompt"),
]
GPT_ONLY = [
    ("ChatGPT · 요청문 복사", "handoff({role:'a'", "copyText(", "recopy"),
]


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    html = Path(sys.argv[1]).read_text(encoding="utf-8")
    m = re.search(r'<script type="application/json" id="cc-data">(.*?)</script>', html, re.S)
    data = json.loads(m.group(1).replace("<\\/", "</")) if m else {}
    host = data.get("host", "claude")
    print(f"· 대상 도구 {host} · 모드 {data.get('mode')}")
    checks = CHECKS + (CLAUDE_ONLY if host == "claude" else GPT_ONLY)
    miss = []
    if host == "chatgpt":
        texts = json.dumps(data.get("t", {}), ensure_ascii=False)
        body = re.sub(r"<script.*?</script>|<style.*?</style>", "", html, flags=re.S)
        ok = "Claude" not in texts and "Claude" not in body
        print(("✓ " if ok else "✗ ") + "ChatGPT · 보이는 문구에 Claude 안내 없음")
        if not ok:
            miss.append("ChatGPT · Claude 안내")
    for name, *need in checks:
        ok = all(any(alt in html for alt in n.split("|")) for n in need)
        print(("✓ " if ok else "✗ ") + name)
        if not ok:
            miss.append(name)
    nd = len(re.findall(r'<span class="no">D\d</span>', html))
    if html.count('<div class="pcmp"') < nd:
        print("✗ 경로 변화 비교가 없는 차이점이 있음")
        miss.append("차이점 경로 변화")
    if not 3 <= nd <= 5:
        print(f"✗ 차이점 개수 {nd} (3~5개여야 함)")
        miss.append("차이점 개수")
    na = len(re.findall(r'<span class="no">M\d</span>', html))
    ne = html.count('<div class="evs">')
    if ne < na:
        print(f"✗ SERP 근거가 없는 할 일 {na - ne}개")
        miss.append("할 일 SERP 근거")
    if miss:
        print(f"❌ 빠진 기능 {len(miss)}개 · 렌더러(cc.py)를 확인하세요. 리포트를 넘기지 마세요.")
        return 1
    print("✓ 필수 기능 모두 확인")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
