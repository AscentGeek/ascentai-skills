# ad-banner — Messages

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

- **제품 사진** · 제품 페이지 주소를 주시면 페이지의 제품 사진을 가져와요. 다른 사진을 쓰고 싶거나 주소가 없으면 올려 주세요.
- 원하는 분위기의 **레퍼런스 이미지**가 있으면 함께 올려 주세요 (선택 · 여러 장 가능).

이것도 함께 알려 주세요.
- **광고할 시장**: 한국 / 일본 / 미국
- **리포트 언어**: 한국어 / 일본어 / 영어
```

## 2 제품 확인

```markdown
## STEP 1 / 5 · 제품 확인
**제품 확인**
아래 제품으로 광고 배너를 생성합니다. 맞으면 계속 진행해 주세요.

---
**타겟 세그먼트를 만들기 전에, 이 정보로 진행할게요.**

- **제품명**: <name>
- **브랜드**: <brand>
- **카테고리**: <category>
- **핵심 특징**: <feature>
- **마케팅 맥락**: <marketing>
- **브랜드 맥락 / 금지사항**: <brand_guideline, one line>

카피에는 핵심 특징에 있는 내용만 써요.
<the photo line from Step 1a — 📷 제품 사진: …>

**위 제품 정보로 진행할까요?**
1. 이대로 진행 (추천)
2. 고칠 곳이 있어요
```

## 3 타겟 세그먼트

```markdown
## STEP 2 / 5 · 타겟 세그먼트
**타겟 세그먼트 발견**
리스닝마인드 검색 데이터에서 발견한 고객 구매 동기입니다. 배너 캠페인 방향에 가장 적합한 타겟 세그먼트를 하나 선택해 주세요.

---

**1. <segment name>**
- 구글 월 검색량 합계 <volume> (키워드 <n>개)
- 대표 키워드: <top 3 keywords>
- 검색 특징: <description>
- 타겟 적합 이유: <fit>

**2. …**
```

## 4 인텐트 그룹

```markdown
## STEP 3 / 5 · 인텐트 그룹
**인텐트 그룹을 선택해 주세요**
이 타겟 세그먼트(흡입·물걸레 한 대)는 검색어 성격에 따라 인텐트 그룹 2개로 나뉘어요. 그룹마다 찾는 것이 달라서, 한 그룹씩 골라 시안을 만들어요.

---
**1. 바닥청소 기능** · 아직 없음 · 월 4,663
- 검색 특징: <the group's 검색 특징 from brief.md, one line>
- 대표 키워드: <3–4 top keywords of the group>

**2. 물걸레 겸용 모델 비교** · 아직 없음 · 월 422
- …
```

## 5 카피 생성

```markdown
## STEP 4 / 5 · 카피 생성
**카피 생성**
광고 배너에 사용할 카피를 선택하세요.

---
### 1. 문제 해결형 · 직접적·임팩트 (추천)
> **물걸레, 아직 따로 돌리세요?**
> 흡입하며 바로 닦는 원스톱 청소
> `제품 보기 →`

**비주얼 포인트**
1. …
2. …
3. …

---
### 2. 후킹형 · 트렌디·젊음
> **…**

---
**광고 배너에 사용할 카피를 선택하세요.**
1. 물걸레, 아직 따로 돌리세요? (추천) — 문제 해결형 · 직접적·임팩트
2. <main copy> — 후킹형 · 트렌디·젊음
3. 추가 생성하기 — 카피 유형과 톤을 골라 1개 더 만들어요
```

## 5-1 추가 생성하기 · 유형 · 톤

```markdown
**카피를 1개 더 만들게요. 유형과 톤을 골라 주세요.**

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

## 6 배너 설정

```markdown
## STEP 5 / 5 · 배너 설정
**어디에 쓸 배너인가요?**
고른 카피로 만들 배너의 크기를 정해요. 비율마다 크기가 정해져 있어요.

---
1. 1:1 · 1080×1080 — 인스타·페이스북 피드 (추천)
2. 4:5 · 1080×1350 — 인스타 세로 피드
3. 9:16 · 1080×1920 — 스토리·릴스·틱톡
4. 1.91:1 · 1200×628 — 카카오·네이버 링크 이미지
```

## 7 다음 단계

```markdown
**다음으로 뭘 할까요? (<세그먼트 short>)**
1. 추가로 만들기 (추천) — 이 세그먼트에 시안을 추가해요
2. 다른 세그먼트로 만들기 — 아직 안 만든 세그먼트로 같은 페이지에 더해요
3. 이미지 만들어 보기 — 지금 보는 시안을 이미지 3장으로 만들어요
4. 여기까지 할게요 — 만든 페이지를 정리하고 마쳐요
```

## 8 이미지 만들기 전 · 제품 사진 (only when there is no product photo)

```markdown
**제품 사진을 올리면 모양이 정확해져요. 올릴까요, 이대로 만들까요?**
1. 사진 올리기 (추천)
2. 이대로 만들기
```

## Step lines in jp · us

Step names jp · en: 製品確認 · ターゲットセグメント · インテントグループ · コピー生成 · バナー設定 / Product · Target segment ·
Intent group · Copy generation · Banner settings.

jp · us titles and lines (7a is the original wording · translate the rest the same way):

| Stop | jp | us |
|---|---|---|
| 1b | 製品確認 — 以下の製品で広告バナーを生成します。合っていればそのまま進めてください。 | Product — We'll generate an ad banner for the product below. If correct, please continue. |
| 6-2 | ターゲットセグメントを発見 — ListeningMindの検索データから見つけた消費者の購買動機です。バナーキャンペーンの方向性と合うターゲットセグメントを1つ選んでください。 | Discover target segments — These are the real reasons customers search for this product, found in ListeningMind search data. Select the need that best fits your banner campaign direction. |
| 7a | コピー生成 — 広告バナーに使用するコピーを選択してください。 | Copy Generation — Select the copy to use in your ad banner. |
| Banner setting | どこで使うバナーですか？ — 選んだコピーで作るバナーのサイズを決めます。比率ごとにサイズが決まっています。 | Where will this banner run? — Set the size of the banner for the chosen copy. Each ratio has a fixed size. |
