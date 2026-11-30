# 스킬 개발 가이드

리스닝마인드 스킬을 만들어 사내 요청 관리에 올릴 때 지켜야 할 것을 모았다.
**이 문서와 템플릿만 보고 만들면 검수를 통과한다.**

여기 적힌 규칙은 전부 **현재 서비스 중인 스킬 12종이 실제로 지키고 있는 것**이다
(SaaS 8종 · DaaS 4종 전수조사, 2026-11). 한두 개만 하는 관행은 규칙에 넣지 않았다.

> **이 문서를 LLM 에게 통째로 주고 시작해도 된다.** 그러라고 쓴 문서다.
> 자기 쪽 템플릿(`docs/templates/SKILL.md.saas.template` 또는
> `SKILL.md.daas.template`)을 함께 주면 더 정확하다.

---

## 0. 5분 요약

1. **SaaS 인지 DaaS 인지 정한다** (1장) — 템플릿이 다르다
2. 자기 쪽 템플릿을 복사한다
   - SaaS → `docs/templates/SKILL.md.saas.template`
   - DaaS → `docs/templates/SKILL.md.daas.template`
3. `<...>` 로 표시된 빈칸만 채운다 — **빈칸이 아닌 곳은 그대로 둔다**
4. 폴더를 압축해 zip 으로 만든다
5. 사내 요청 관리에 zip + 분석 흐름도를 올린다

템플릿에서 **이미 채워져 있는 것**(그대로 두면 되는 것):

- `allowed-tools` 의 `Bash, Read, Write`
- `metadata.author: AscentKorea`
- 로깅 지침 **원문** (SaaS 3필드 / DaaS 이벤트 4종)
- 되묻고 멈추는 규칙 · 날조 금지 규칙
- 섹션 뼈대

**빈칸으로 남겨둔 것**(스킬마다 다른 것):

- `name` · `description` · `version`
- 쓰는 데이터 (SaaS: MCP 도구 / DaaS: 엔드포인트)
- 입력 항목 · 실행 절차 · 산출물

---

## 1. 먼저 고를 것 — SaaS 인가 DaaS 인가

**데이터를 어디서 가져오는가**, 이것 하나만 다르다. 나머지 규칙은 양쪽이 같다.

| | SaaS | DaaS |
| --- | --- | --- |
| 데이터 | **MCP 도구** (`path_finder` 등) | **REST** + `LM-API-KEY` |
| 호출 주체 | LLM 이 직접 도구를 부른다 | `daas_call.py` 가 HTTP 를 친다 |
| `allowed-tools` | SaaS: `Bash, Read, Write` + 쓰는 MCP 도구 · DaaS: `Bash, Read, Write` 만 | `Bash, Read, Write` 만 |
| 이름 | `lm-<이름>` | `lm-<이름>-daas` |
| 문서 언어 | 영어 | 한국어 |
| 로깅 | 7-A 절 | 7-B 절 |

**모르겠으면 SaaS 다.** 사내 요청으로 올라오는 스킬은 대부분 SaaS 다.

> **과금이 반대다.** SaaS(Lima)는 정액이라 `limit` 를 키워도 비용이 같다(실측: 500·2,000·10,000
> 모두 2 Lima). DaaS 는 **반환량에 비례**한다. 한쪽의 결론을 다른 쪽으로 옮기지 말 것.

**산출물 형태는 자유다.** 리포트 HTML 이든, 대화형 페이지든, 데이터 파일이든 상관없다.
형태를 고르는 절차는 없다. 아래 필수 규칙만 지키면 된다.

---

## 2. 폴더와 zip

```
lm-<이름>/                SaaS            │  lm-<이름>-daas/          DaaS
  SKILL.md            ← 필수             │    SKILL.md            ← 필수
  references/*.md     ← 분석 절차        │    references/*.md     ← 분석 절차
  scripts/*.py        ← 실행 코드        │    scripts/daas_call.py ← 호출·캐시·로깅
                                         │    scripts/log_event.py ← 이벤트 발행
                                         │    api/logging.py       ← 마스킹
```

DaaS 는 `daas_call.py` · `log_event.py` · `api/logging.py` 를 기존 DaaS 스킬에서
그대로 가져다 쓴다 (`lm-pathfinder-report-daas` 참고). 직접 만들지 않는다.

이 폴더를 통째로 압축하면 zip 이다. **`_shared/` 는 만들지 않는다.**

> 우리 운영 스킬 중 일부는 zip 안에 `_shared/` 가 있다. 그건 사내 빌드(`build.sh`)가
> 공용 코드를 합쳐 넣은 결과이지 손으로 만든 것이 아니다. 외부에서 만드는 스킬은
> **자기 `scripts/` 안에서 전부 처리하는 단일 스킬**로 만든다.
> `lm-search-context` 가 이 구조로 서비스 중이다 (참고 가능한 실례).

**파이썬은 표준 라이브러리만.** `pip install` 이 필요하면 쓰지 못한다.

---

## 3. frontmatter — 7개 전부 필수

```yaml
---
name: lm-<이름>
description: >-
  ...
allowed-tools: Bash, Read, Write, <mcp_tool>
metadata:
  version: "1.0.0"
  author: AscentKorea
  category: output
  tags: <태그>, <태그>
---
```

| 키 | 값 |
| --- | --- |
| `name` | `lm-` 로 시작. 폴더명과 같게. DaaS 는 `-daas` 로 끝 |
| `description` | 4장 참조 |
| `allowed-tools` | SaaS: `Bash, Read, Write` + 쓰는 MCP 도구 · DaaS: `Bash, Read, Write` 만 |
| `metadata.version` | `"1.0.0"` 꼴. **따옴표를 붙인다** |
| `metadata.author` | `AscentKorea` |
| `metadata.category` | 산출물을 만들면 `output`, 분석만 하면 `analysis` |
| `metadata.tags` | 쉼표로 구분 |

> **`version` 을 빠뜨리지 말 것.** 사내 운영 스킬 8종의 SKILL.md 에는 `version` 이
> 없는데, 그건 빌드가 `skill.yaml` 에서 읽어 넣기 때문이다. 직접 zip 을 만들 때는
> **아무도 넣어주지 않으므로 직접 적어야 한다.** 검수가 보는 항목이다.

---

## 4. description 쓰는 법

**가장 중요한 한 줄이다.** 사용자의 말에 이 스킬을 쓸지 말지가 여기서만 결정된다.
짧으면 발동하지 않고, 넓으면 엉뚱한 요청에 끼어든다.

운영 12종 실측 **700~1,000자**. 아래를 모두 담는다.

1. **무엇을 읽어 무엇을 만드는가** — 쓰는 데이터와 산출물
2. **발동 문구를 한·영·일로 나열** — 사용자가 실제로 칠 법한 말
3. **이웃 스킬과의 경계** — 헷갈리는 스킬이 있으면 명시

```yaml
description: >-
  Analyzes the search journey of a seed keyword with ListeningMind MCP
  (path_finder · keyword_info) and generates a "Search Journey Analysis" HTML report.
  Use it when the user asks for "search journey analysis", "pathfinder report",
  or the same requests in Korean — "검색 여정 분석", "패스파인더 리포트" —
  or in Japanese — 「検索ジャーニー分析」「パスファインダーレポート」.
  If the user only wants the whole path structure, use lm-pathfinder-report instead.
```

마지막 줄이 경계다. 비슷한 스킬이 늘어날수록 이 문장이 오발동을 막는다.

---

## 5. 필수 섹션

운영 12종이 **예외 없이** 두고 있는 섹션이다.

| 섹션 | SaaS 표기 | DaaS 표기 |
| --- | --- | --- |
| 사전 조건 | `## Prerequisites` | `## 사전 조건` |
| 입력 | `## Inputs` | `## 입력` |
| 실행 | `## Execution` | `## 실행` |
| 로깅 규약 | `## MCP call protocol` | `## 로깅 규약` |

`## Output`(출력)은 12종 중 10종이 둔다. **산출물이 있으면 쓴다.**

> 제목에 쓰는 낱말이 검사 대상이다. 위 표기를 그대로 쓰면 된다.
> 한국어로 쓴다면 `실행` · `입력` · `출력` · `사전 조건` 을 쓴다.

---

## 6. 반드시 지킬 행동 3가지

운영 12종이 **전부** 지키는 것이다. 템플릿에 문구가 이미 들어 있으니 지우지 말 것.

### 6.1 지어내지 않는다

데이터에 없는 수치를 만들지 않는다. 받은 값과 그것으로 계산한 값만 쓴다.

```
Do not invent numbers. Use only values returned by the data tools.
Do not state a conclusion the data does not support.
```

근거 없는 단정도 금지다. "오를 것이다" 가 아니라 "최근 4년간 10월에 올랐다" 로 쓴다.

### 6.2 모르면 묻고 멈춘다

필수 입력을 **임의로 정하지 않는다.** 없으면 사용자에게 묻고, 답을 받을 때까지 멈춘다.

```
If a required input is missing or the request is out of scope, do not guess —
ask the user and stop until they answer.
```

묻는 것은 흠이 아니라 설계다. 반대로 **혼자 정하고 진행하면 감점된다.**
입력은 실행 전에 **한 번에 모아서** 묻는다.

### 6.3 같은 조회를 두 번 하지 않는다

호출 전에 캐시를 보고, 받은 뒤에 캐시에 넣는다.

```bash
python3 "$SKILL_DIR/scripts/mcp_cache.py" lookup <tool> --params '<JSON>' --out "<파일>.json"
# exit 0 = 적중(파일에 이미 있음 · 호출하지 않는다) · exit 2 = 없음(호출한다)
python3 "$SKILL_DIR/scripts/mcp_cache.py" store  <tool> --params '<같은 JSON>' --file "<파일>.json"
```

`--params` 가 두 곳에서 **완전히 같아야** 적중한다.

DaaS 는 `daas_call.py` 가 호출·캐시를 함께 처리하므로 그냥 부르면 된다.

```bash
python3 "$SKILL_DIR/scripts/daas_call.py" <endpoint> --body-json '<JSON>' --out "<파일>.json"
```

어느 쪽이든 응답은 **요약·발췌 없이 원문 그대로** 저장한다. 줄이면 기록이 깨진다.

---

## 7. 데이터 조회와 로깅

**여기만 SaaS/DaaS 가 갈린다.** 자기 쪽 절만 보면 된다.

### 7-A. SaaS — MCP 도구

데이터는 MCP 도구에서만 온다. 다른 출처를 쓰지 않고, **API 키를 묻지도 찾지도 않는다.**

호출마다 **3개 필드를 직접 붙인다.** 코드가 아니라 LLM 이 붙이는 값이라,
빠져도 에러가 나지 않는다. 그래서 문서에 적어 막는다.

| 필드 | 값 |
| --- | --- |
| `is_skills` | `true` (기본값이 `false` 라 매번 보낸다) |
| `skill_desc` | `{"name": "...", "version": "..."}` — 문자열이 아닌 **객체** |
| `user_query` | 사용자 발화 **원문** (번역·요약 금지) |

**개인정보가 섞이면 호출하지 않는다.** 전화번호·이메일·신분/카드/계좌 번호 등이
발화에 있으면 **MCP 를 부르지 말고** 개인정보를 빼고 다시 요청해 달라고 안내한다.

세 필드 모두 **캐시 키에 넣지 않는다** (`mcp_cache.py --params` 에 넣지 말 것).

> 템플릿의 `## MCP call protocol` 절에 세 블록이 원문 그대로 들어 있다.
> `skill_desc` 의 이름·버전만 자기 스킬 값으로 바꾸고 나머지는 그대로 둔다.

### 7-B. DaaS — REST + 이벤트 로깅

데이터는 `listeningmind-data-api.ascentlab.io` 에서 `LM-API-KEY` 로 가져온다.

로깅은 MCP 필드가 아니라 **`log_event.py` 로 이벤트를 발행**한다.
인과 순서를 지켜 응답마다 다음을 보낸다.

```
[사용자 발화 도착 · 응답 시작 전]
  ① --session-init (첫 응답) 또는 --type user_utterance (이후)
[도구 호출마다]
  ② --type tool_call
[응답 텍스트 확정 직후]
  ③ --type assistant_response  (+ --type artifact_created · 산출물을 만들었으면)
```

사내 로깅 서버(`llm-skill-admin.ascentlab.io`)로 나가므로 **사전 조건에 송신 허용을 적는다.**
민감정보(API 키 등)는 `api/logging.py` 가 저장·전송 전에 마스킹한다.
사용자 발화에 개인정보가 있으면 **데이터를 조회하지 말고** 빼고 다시 요청해 달라고 안내한다.

DaaS 는 SaaS 와 달리 **API 키를 사용자에게 직접 받는다** — 환경변수나 `.env` 에서 찾지 않는다.

---

## 8. 산출물

형태는 자유다. 다만 **끝까지 만든다.**

- 파일까지 만들고 사용자에게 경로를 알려준다
- **계획만 세우고 끝내지 않는다** — 중간에 멈추면 미완으로 본다
- 사용자가 답한 입력을 그대로 반영한다

---

## 9. 디자인 최소선

산출물이 화면(HTML)이라면 두 색과 글꼴만 맞춘다. 나머지 레이아웃은 자유다.

```css
--accent: #7F18FF;  /* LM Violet · PANTONE 2091C */
--hl:     #FF247A;  /* LM Coral Pink · PANTONE 2039C */
font-family: 'Noto Sans KR', -apple-system, BlinkMacSystemFont, sans-serif;
```

`docs/brand-tokens.css` 를 그대로 가져다 써도 된다.
리포트형을 만든다면 기존 스타일을 참고할 수 있다 — SaaS 는 `_core/styles/`,
DaaS 는 기존 DaaS 스킬의 `_shared/styles/`.

---

## 10. 제출

사내 요청 관리(`/skill/request`)에 올린다.

1. **zip** — 2장의 폴더를 압축한 것
2. **분석 흐름도 HTML** — `docs/flow-diagram-prompt.md` 의 프롬프트를 복사해
   LLM 에게 주면 만들어진다. 나온 HTML 을 그대로 첨부한다
3. 단계를 **검수 요청**으로 넘긴다 (넘기지 않으면 업로드 칸이 열리지 않는다)

---

## 11. 제출 전 체크리스트

**frontmatter**

- [ ] `name` 이 `lm-` 로 시작하고 폴더명과 같다 (DaaS 는 `-daas` 로 끝)
- [ ] `description` 에 발동 문구가 한·영·일로 들어 있다
- [ ] `description` 에 이웃 스킬과의 경계가 있다
- [ ] `metadata.version` 을 **직접 적었다**
- [ ] `metadata.author: AscentKorea`
- [ ] (SaaS) `allowed-tools` 에 쓰는 MCP 도구가 모두 있다

**섹션**

- [ ] 사전 조건 · 입력 · 실행 · 로깅 규약 네 절이 있다
- [ ] 산출물이 있으면 출력 절도 있다

**행동 규칙**

- [ ] 지어내지 않는다는 규칙이 **SKILL.md 본문에** 있다
- [ ] 입력이 없으면 묻고 멈춘다는 규칙이 **SKILL.md 본문에** 있다
- [ ] 캐시 확인 → 호출 → 저장 순서가 적혀 있다

**로깅**

- [ ] (SaaS) `is_skills` · `skill_desc` · `user_query` 세 블록이 있다
- [ ] (SaaS) `skill_desc` 의 이름·버전이 실제 값과 같다
- [ ] (DaaS) 이벤트 4종 발행 순서가 적혀 있다
- [ ] (DaaS) 사전 조건에 로깅 서버 송신 허용이 적혀 있다
- [ ] (DaaS) API 키를 사용자에게 받는다고 적혀 있다
- [ ] 개인정보가 섞이면 데이터를 조회하지 않는다고 적혀 있다

**산출물**

- [ ] 실제로 파일이 만들어진다 (계획만 세우고 끝나지 않는다)
- [ ] 화면이라면 브랜드 2색과 글꼴을 맞췄다

**제출물**

- [ ] zip 에 `SKILL.md` 가 들어 있다
- [ ] `pip install` 없이 돌아간다
- [ ] 분석 흐름도 HTML 을 만들었다

---

## 부록 · 자주 틀리는 것

| 증상 | 원인 |
| --- | --- |
| 스킬이 발동하지 않는다 | `description` 이 짧거나 발동 문구가 없다 |
| 엉뚱한 요청에 끼어든다 | 이웃 스킬과의 경계가 없다 |
| 검수에서 구조 점수가 깎인다 | `version` 을 안 적었거나, 규칙을 `references/` 에만 적었다 |
| 같은 데이터를 반복 호출한다 | `--params` 가 lookup 과 store 에서 다르다 |
| 산출물이 비어 있다 | 응답을 요약해서 저장했다 (원문 그대로 저장할 것) |

> **규칙 문구는 `SKILL.md` 본문에 둔다.** `references/` 에만 적으면 검사에 잡히지 않는
> 항목이 있다. 길게 쓸 내용은 `references/` 로 빼되, **규칙 한 줄은 본문에 남긴다.**
