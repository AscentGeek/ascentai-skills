# search-ad — Messages

**At every ⏸ stop, show the user the message below in this format** — the same fixed sentences, labels, lines and order;
fill only the `<…>` parts and drop a line marked "only when".
Product · segment · group names, numbers and copy in the samples are examples — replace them with this run's values;
keep only the fixed parts (STEP line · title · line · item names · choices).
Write them in the **chat language** (the language of the user's latest message) — kr is shown; in jp · us keep the same
structure, with the titles and lines in **Step lines in jp · us** (end of this file). The page and the copy keep the report and market languages.
Send it as the last message of your reply, choice list included; the card with the same options only when your tool
list has AskUserQuestion or ask_user_input. No card at 1 입력 and 2 제품 확인 — the chat only.

## 1 입력 (only what is missing · drop the lines already given)

```markdown
광고를 만들 제품을 알려 주세요.
주신 정보를 바탕으로 타겟 세그먼트를 찾고 카피를 써요. 정보가 구체적일수록 카피가 제품에 더 잘 맞고 다양해져요.

아래 중 편한 방법으로 알려 주세요.
1. **제품 페이지 주소 (추천)**: 상세페이지를 바탕으로 정리해요.
2. **상세페이지나 제품 소개 자료 업로드**: 올려 주신 자료를 바탕으로 정리해요.
3. **제품명 · 브랜드 · 카테고리**: 몇 가지 질문으로 제품 정보를 함께 채워요.

이것도 함께 알려 주세요.
- **광고할 시장**: 한국 / 일본 / 미국
- **리포트 언어**: 한국어 / 일본어 / 영어
```

## 2 제품 확인

```markdown
## STEP 1 / 3 · 제품 확인
**제품 확인**
아래 제품으로 검색광고를 생성합니다. 맞으면 계속 진행해 주세요.

---
**타겟 세그먼트를 만들기 전에, 이 정보로 진행할게요.**
- **제품명**: <name>
- **브랜드**: <brand>
- **카테고리**: <category>
- **핵심 특징**: <feature>
- **마케팅 맥락**: <marketing>
- **브랜드 맥락 / 금지사항**: <brand_guideline, one line>

카피에는 핵심 특징에 있는 내용만 써요.

**위 제품 정보로 진행할까요?**
1. 이대로 진행 (추천)
2. 고칠 곳이 있어요
```

## 3 타겟 세그먼트

```markdown
## STEP 2 / 3 · 타겟 세그먼트
**타겟 세그먼트 발견**
리스닝마인드 검색 데이터에서 발견한 고객 구매 동기입니다. 캠페인에 가장 적합한 타겟 세그먼트를 하나 선택해 주세요.

---

**1. <segment name>**
- 구글 월 검색량 합계 <volume> (키워드 <n>개)
- 대표 키워드: <top 3 keywords>
- 검색 특징: <description>
- 타겟 적합 이유: <fit>

**2. …**
```

## 3-1 키워드 부족 (only when `brief` warns · fewer than 2 selected keywords)

```markdown
**이 세그먼트(<segment short>)는 고른 키워드가 <n>개라 인텐트 그룹으로 쓰기에 작아요.**
1. 다른 세그먼트 고르기 (추천)
2. 그대로 진행
```

## 4 카피 유형 · 톤

```markdown
## STEP 3 / 3 · 카피 유형 · 톤
**카피 유형과 톤을 선택해 주세요**
인텐트 그룹마다 같은 유형 · 톤으로 검색광고 카피를 써요.

---
**카피 유형**
1. 정보형 — 제품 사양·성분·효과를 명확하게 전달
2. 감성형 — 감정적 공감과 스토리로 연결
3. 문제 해결형 (추천) — 고객 고민을 직접 언급 후 해결책 제시
4. 후킹형 — 호기심과 반전으로 클릭을 유도

**톤**
1. 공식적·전문적 — 브랜드 권위와 신뢰를 강조하는 격식 있는 어조
2. 트렌디·젊음 — 세련되고 젊은 감성의 어조
3. 감성적·공감 — 공감대를 형성하는 스토리텔링 어조
4. 직접적·임팩트 (추천) — 핵심 메시지를 강렬하고 간결하게 전달
```

## 5 다음 단계

```markdown
**다음으로 뭘 할까요? (<segment short>)**
1. 추가로 만들기 (추천) — 이 세그먼트에 카피 버전을 추가해요
2. 다른 세그먼트도 만들기 — 아직 안 만든 세그먼트로 같은 페이지에 더해요
3. 여기까지 할게요 — 만든 페이지를 정리하고 마쳐요
```

## 5-1 추가로 만들기 · 인텐트 그룹 (only when the segment has 2+ intent groups)

```markdown
**어느 인텐트 그룹에 카피 버전을 추가할까요?**
1. 바닥청소 기능 · 카피 버전 1개 · 월 4,663
2. 물걸레 겸용 모델 비교 · 카피 버전 1개 · 월 422
```

## 5-2 추가로 만들기 · 유형 · 톤

```markdown
**어떤 유형·톤으로 만들어 볼까요? (<intent group>)**

**카피 유형**
1. 정보형 (추천)
2. 감성형
3. 문제 해결형
4. 후킹형

**톤**
1. 공식적·전문적 (추천)
2. 트렌디·젊음
3. 감성적·공감
4. 직접적·임팩트
```

## 6 카피 추가 (when the user asks · "<인텐트 그룹>에 카피 추가해줘")

```markdown
**카피를 추가할게요. 유형과 톤은 어떻게 할까요? (<intent group> · 헤드라인 n/15)**

**카피 유형**
1. 지금과 같게 (추천) — <current type>
2. …

**톤**
1. 지금과 같게 (추천) — <current tone>
2. …
```

## Step lines in jp · us

Step names jp · en: 製品確認 · ターゲットセグメント · コピー類型・トーン / Product · Target segment · Copy type · tone.

jp · us titles and lines (6-2 is the original wording · translate the rest the same way):

| Stop | jp | us |
|---|---|---|
| 1b | 製品確認 — 以下の製品で検索広告を生成します。合っていればそのまま進めてください。 | Product — We'll generate search ads for the product below. If correct, please continue. |
| 6-2 | ターゲットセグメントを発見 — ListeningMindの検索データから見つけた消費者の購買動機です。キャンペーンに最適なターゲットセグメントを1つ選んでください。 | Discover & select target segments — Customer purchase motivations discovered from ListeningMind search data. Please select the most suitable target segment for your campaign. |
| 7a | コピー類型とトーンを選んでください — インテントグループごとに同じ類型・トーンで検索広告コピーを作成します。 | Choose a copy type and tone — Each intent group gets search ad copy in the same type and tone. |
