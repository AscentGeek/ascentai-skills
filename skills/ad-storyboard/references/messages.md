# ad-storyboard — Messages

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

- **제품 사진** (선택) · 제품 페이지 주소를 주시면 페이지의 제품 사진을 가져와요. 다른 사진을 쓰고 싶으면 올려 주세요.

이것도 함께 알려 주세요.
- **광고할 시장**: 한국 / 일본 / 미국
- **리포트 언어**: 한국어 / 일본어 / 영어
```

## 2 제품 확인

```markdown
## STEP 1 / 6 · 제품 확인
**제품 확인**
아래 제품으로 영상을 생성합니다. 맞으면 계속 진행해 주세요.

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
## STEP 2 / 6 · 타겟 세그먼트
**타겟 세그먼트 발견**
리스닝마인드 검색 데이터에서 발견한 고객 구매 동기입니다. 영상 캠페인 방향에 가장 적합한 타겟 세그먼트를 하나 선택해 주세요.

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
## STEP 3 / 6 · 인텐트 그룹
**인텐트 그룹을 선택해 주세요**
이 타겟 세그먼트(흡입·물걸레 한 대)는 검색어 성격에 따라 인텐트 그룹 2개로 나뉘어요. 그룹마다 찾는 것이 달라서, 한 그룹씩 골라 시나리오를 만들어요.

---
**1. 바닥청소 기능** · 아직 없음 · 월 4,663
- 검색 특징: <the group's 검색 특징 from brief.md, one line>
- 대표 키워드: <3–4 top keywords of the group>

**2. 물걸레 겸용 모델 비교** · 아직 없음 · 월 422
- …
```

## 5 영상 전략

```markdown
## STEP 4 / 6 · 영상 전략
**영상 전략 방향을 선택해 주세요**
선택한 타겟 세그먼트를 기반으로 이 영상이 해야 할 일과 전략 방향을 도출했습니다.

---
### 1. <the mission shortened> (추천)
- **영상이 할 일** · <mission>
- **왜 이 전략인가?** · <insight>
- **실행 예시** · <example>

---
**영상 전략 방향을 선택해 주세요**
1. <mission shortened> (추천)
2. …
3. …
4. 전략 추가 생성
```

## 6 영상 조건

```markdown
## STEP 5 / 6 · 영상 조건
**영상 조건을 설정해 주세요**
노출 시간과 메시지 전달 방식을 정합니다. 두 조건이 씬 수와 촬영 흐름의 기준이 됩니다.

---
**영상 길이**
1. 30초
2. 1분 (추천)
3. 1분 30초
4. 2분 · 3분은 직접 입력

**컷 수**
1. 기본 컷 수 (추천) — 고른 길이에 맞춰요 · 30초 6 · 1분 8 · 1분 30초 8 · 2분 10 · 3분 12
2. 직접 입력 — 입력칸에 2~20 사이 숫자를 적어 주세요

**스토리 유형** — 영상이 어떤 구조로 이야기를 전달할지 선택해 주세요.
1. 한컷 임팩트형 — 단 한 장면으로 브랜드와 핵심 메시지를 각인시킵니다. 설득 과정 없이 강한 비주얼과 카피 한 줄로 완결됩니다.
2. 문제·해결형 — 고객이 공감할 수 있는 문제를 먼저 제기한 뒤, 제품·서비스로 해결에 이르도록 이끄는 전개입니다. 설득 흐름이 분명해 메시지가 기억에 남기 쉽습니다.
3. 비포&애프터형 — 사용 전후의 극적인 대비로 효과를 직관적으로 보여줍니다. 비교 장면이 설득의 핵심이 되는 구성입니다.
4. 제품 정보형 — 제품의 특징·이점·사용 맥락을 차례대로 전달합니다. 정보를 이해시키는 데 강하며, 신뢰를 쌓는 콘텐츠에 잘 맞습니다.
```

## 7 시나리오 생성

```markdown
## STEP 6 / 6 · 시나리오 생성
**영상 시나리오를 선택하고 편집해 주세요**
선택한 설정을 바탕으로 시나리오 초안을 생성했습니다. 마음에 드는 시나리오를 선택한 뒤 편집할 수 있습니다.

---
### 1. <title> (추천)
<one sentence joining the situation · character · setting>

| 시간 | 장면 | 내레이션 |
|---|---|---|
| 0:00–0:07 | <description> | <voiceover> |
| 0:07–0:15 | … | … |

---
**영상 시나리오를 선택하고 편집해 주세요**
1. <title> (추천)
2. <title>
3. 시나리오 추가 생성
```

## 8 다음 단계

```markdown
**다음으로 뭘 할까요? (<세그먼트 short>)**
1. 추가로 만들기 (추천) — 이 세그먼트에 시나리오를 추가해요
2. 다른 세그먼트로 만들기 — 아직 안 만든 세그먼트로 같은 페이지에 더해요
3. 장면 이미지 만들어 보기 — 지금 보는 시나리오의 참고 이미지 3장과 장면 이미지를 만들어요
4. 여기까지 할게요 — 만든 페이지를 정리하고 마쳐요
```

## Step lines in jp · us

Step names jp · en: 製品確認 · ターゲットセグメント · インテントグループ · 動画戦略 · 動画条件 · シナリオ生成 / Product · Target segment ·
Intent group · Video strategy · Video conditions · Scenario.

jp · us titles and lines — the original wording:

| Stop | jp | us |
|---|---|---|
| 1b | 製品確認 — 以下の製品で動画を生成します。合っていればそのまま進めてください。 | Product — We'll generate a video for the product below. If correct, please continue. |
| 6-2 | ターゲットセグメントを発見 — ListeningMindの検索データから見つけた消費者の購買動機です。動画キャンペーンの方向性と合うターゲットセグメントを1つ選んでください。 | Discover target segments — These are the real reasons customers search for this product, found in ListeningMind search data. Select the need that best fits your video campaign direction. |
| 7a | 動画戦略の方向性を選択してください — 選択したターゲットセグメントを基に、この動画が果たすべき役割と戦略の方向を抽出しました。 | Select your video strategy direction — Based on the selected target segment, we've derived what this video should do and its strategic direction. |
| Conditions | 動画条件を設定してください — 動画の長さとメッセージの伝え方を決めます。この2つがシーン数と撮影の流れの基準になります | Set video conditions — Set the exposure duration and message delivery style. These two conditions define the number of scenes and the overall shooting flow. |
| 7b | 動画シナリオを選択して編集してください — 設定に基づいてシナリオのドラフトを生成しました。お好みのシナリオを選択し、編集できます。 | Select and edit video scenario — Scenario drafts generated based on your settings. Select your preferred scenario and edit. |

The intent group line has no original wording — translate it. Labels inside the blocks: 영상이 할 일 · 왜 이 전략인가? · 실행 예시
(jp 動画の役割 · なぜこの戦略なのか？ · 実行例 · us What the video should do · Why this strategy? · Execution Example) ·
상황 · 인물 · 배경 · 장면 · VO (jp 状況 · 人物 · 背景 · シーン · VO · us Situation · Character · Setting · Scene · VO).
