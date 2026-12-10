# lm-brand-strategy · CHANGELOG

버전은 `주.부.수(MAJOR.MINOR.PATCH)` 형식으로 관리한다. 기능이 바뀌면 부 버전, 고치기만 하면 수 버전을 올린다.

**버전을 적는 곳은 `skill.yaml` 의 `version` 한 줄뿐이다.** 나머지는 `scripts/build.sh` 가
플레이스홀더에 박아 넣는다 — `SKILL.md` frontmatter 의 `metadata.version`,
`SKILL.md` 의 `skill_desc` 예시(`__SKILL_VERSION__`), `scripts/render.py` 의
`SKILL_VERSION`(리포트 꼬리말).

배포 파일 이름은 `lm-brand-strategy.zip` 이다. 버전은 파일 이름에 붙이지 않는다.

## 1.0.0 · 2026-12-09

- **첫 배포.** 아래 개발 이력의 마지막 내부 버전(1.3.3)을 바탕으로, 배포 전에 아래를 고쳤다.
  배포 번호는 여기서 새로 시작한다 (AGENTS.md §3 — 첫 공개 배포는 1.0.0).

### 고친 것 · 동작에 영향 있음

- **파이썬 3.9~3.11 에서 리포트가 아예 안 만들어지던 문제.** `report_kit.py` 두 곳이 f-string 안에
  같은 따옴표를 겹쳐 썼다 — **파이썬 3.12+ 에서만 되는 문법(PEP 701)** 이라 그 아래 버전에서는
  `SyntaxError` 로 `render.py` 의 import 자체가 실패했다. 따옴표를 f-string 밖으로 빼
  3.9 에서도 돌게 했다 (시즌 차트 월 이름 · 추이 차트 축 글자).
- **캐시가 한 번도 적중하지 않던 문제.** 실려 온 `mcp_cache.py` 는 `_KEY_EXCLUDE` 가
  `("user_query",)` 뿐이라, SKILL.md 가 매 호출에 붙이라고 한 `is_skills` · `skill_desc` ·
  `response_format` 이 전부 캐시 키에 들어갔다. 같은 조회를 두 번 사게 된다.
  형제 standalone 스킬(`search-context` · `context-comparison`)과 **바이트 동일한 판**으로 교체했다.
  그 판은 실패 응답(`result` 가 OK·SUCCESS 가 아님)을 캐시에 넣지 않는 수정도 함께 들고 있다.
- 리포트 꼬리말에 **스킬 이름과 버전**을 찍는다 (`lm-brand-strategy v1.0.0`). 어느 판으로 만든
  리포트인지 화면에서 확인된다. 값은 빌드가 박으므로 사람이 적는 곳은 `skill.yaml` 하나다.
- **한글 시장에서 `keyword_info` 호출이 서버에 닿지 못하던 문제.** `collect.py` 가 API 상한
  (`maxItems` 1000)에 맞춰 1,000개씩 묶었는데, 한글 키워드는 도구 인자에서 `\uXXXX` 로
  이스케이프돼 1,000개가 50~59KB 가 된다. 인자 크기 한계(실측 약 54.8KB)를 넘으면
  **요청이 전송되지 않고** `InputValidationError` 로 끝난다 — 과금도 안 되고 재시도해도 같다.
  개수가 아니라 **직렬화 크기**(`BYTES=46000`)로 묶게 고쳤다. 같은 11,381개가 14묶음이 되고
  최대 46KB 다. **영어 시장(us)은 이스케이프가 없어 드러나지 않는다 — kr·jp 에서만 터진다.**
- **`render.py` 가 `judge[].plan` 에 정수를 넣으면 터지던 문제.** `html.escape` 에 int 가 가서
  `AttributeError` 가 난다. `strategy-spec.md` 는 「실행 계획 번호」라고 적어 정수를 넣는 것이
  자연스러운데, 동봉된 예시 2개가 모두 문자열이라 저자가 만나지 못했다. `str()` 로 맞췄다.
- **`mcp_cache.py` 가 `ai_overview` 를 몰라** `store` 가 거부되던 문제. 스킬이 쓰는 5개 도구 중
  하나가 캐시를 아예 못 탔다. 등록을 추가해 저장 → 적중까지 확인했다.

- **검색어가 잘린 채로 몫을 내던 문제.** `intent_finder` 가 행 상한(10,000)을 돌려주면 그 시드는
  **잘린 것**인데, 잘린 시드와 안 잘린 시드를 섞어 브랜드 몫을 내면 **큰 브랜드가 과소평가된다**
  (큰 브랜드일수록 상한에 먼저 걸린다). 실측 2026-12-09 · 미국 시장에서 나이키·아디다스가
  둘 다 10,000 으로 잘렸는데 푸마·언더아머·뉴발란스는 안 잘렸다 — 그대로 갔으면 1·2위 몫이
  틀렸을 것이다. `collect.py` 가 상한에 걸린 파일을 찾아 경고한다.
- **3,000개 상한의 임계값 사다리가 너무 낮았다.** `10→20→50→100` 에서 끝나는데, 한국은 100 에서도
  11,381개였고 미국은 30,159개였다. `→500→1000` 까지 늘렸다.

- **데이터 호출 비용 안내를 실측값으로 바꿨다.** 「한 회차 20~60 Lima」로 적혀 있었지만
  실제는 **kr 74 · us 48 Lima** 였다. 50~90 으로 고치고, 비용을 좌우하는 것이 키워드 수가 아니라
  **묶음 수**라는 점과 `volume_threshold` 를 올리는 것이 유일한 지렛대라는 점을 적었다
  (미국 회차 실측 · 100 → 1000 으로 올려 31묶음 → 8묶음 · ~62 → 16 Lima, 분석 내용은 그대로).

- **공용 스크롤바 규칙이 빠져 있었다.** 이 스킬은 standalone 이라 `_core/styles/design-tokens.css`
  의 Global Scrollbar 를 안 받는데, 형제 standalone 스킬들처럼 `assets/report.css` 에 옮겨 적는 것을
  빠뜨렸다. 스킬 페이지 미리보기(iframe)에서 이 리포트만 스크롤바가 드러나 다른 스킬과 달라 보였다.
- **목차가 넘쳐 가로 스크롤이 생겼다.** 절 제목이 길어 11개 링크가 1,173px 가 되는데 본문은
  1,024px 라, `.nav .wrap` 의 `overflow-x:auto` 가 가로 스크롤바를 만들었다. `flex-wrap:wrap` 으로
  바꿔 두 줄로 내린다. 1280·390 양쪽에서 넘침 0 을 확인했다.

### 고친 것 · 규약 맞추기 (동작 그대로)

- `SKILL.md` 를 **영어**로 다시 쓰고 규약이 요구하는 절을 갖췄다 — `Prerequisites` · `Inputs` ·
  `Execution` · `Output` · `MCP call protocol` · `Don'ts`. 받은 판에는 이 다섯 절이 하나도 없었다.
- **frontmatter** · `allowed-tools`(쓰는 MCP 5종) · `metadata.tags` 를 넣고, `metadata.version` 은
  뺐다 (출처는 `skill.yaml` · AGENTS.md §7). `license` 줄은 `LICENSE.txt` 로 대신한다.
- **description** 에 한·영·일 트리거와 **이웃 스킬 경계**를 넣었다 (`lm-brand-competition` ·
  `lm-search-demand-report`). 받은 판은 한국어 트리거만 있었다.
- **행동 규칙 세 가지를 본문에** 적었다 — 지어내지 않기 · 입력이 없으면 묻고 멈추기 ·
  캐시 확인 → 호출 → 저장. 받은 판에는 본문에 한 줄도 없었다.
- **`user_query` · `is_skills` · `skill_desc`** 세 절을 템플릿 표준 문장 그대로 넣었다.
  받은 판은 `is_skills` · `skill_desc` 를 한 줄로만 적었고 `user_query` 와 개인정보 규칙이 없었다.
- **개인정보가 섞인 요청은 MCP 호출 전에 멈춘다**는 규칙을 Prerequisites 와 `user_query` 절에 넣었다.
- `SKILL_DIR` 동적 탐색 절(AGENTS.md §8-4)과 실패 응답 처리(`Too Many Requests` 등) 추가.
- 데이터 호출 비용을 미리 알리는 줄 추가.
- 이 저장소 소스 레이아웃으로 옮기고 `skill.yaml` 을 두었다 (`standalone: true` — 공용 렌더러를
  쓰지 않는다). 빌드는 `assets/` · `examples/` 를 폴더째 싣고, 라벨 이름 `<언어>.json` 도 받는다.

## 배포 전 개발 이력 (내부 버전 · 배포 번호와 무관)

받은 zip 의 버전은 **1.3.3** 이다. 1.3.x 까지의 상세 이력은 전달받지 못해 여기 옮기지 못했다.

> **참고 · 평가보고서와 첨부본의 버전이 다르다.** 함께 받은 「스킬 평가 · 2회차」 보고서는
> **v1.3.4** 를 10/10 통과로 채점했는데, 첨부된 스킬은 **v1.3.3** 이고 그 보고서가 "v1.3.4 에서
> 고쳤다" 고 적은 것들(`render.py` 꼬리말 버전 · `calllog.py` · `analyze.py` 의
> `variants.inflation` · `with_brand_pct`)이 첨부본에 없다. 즉 **그 보고서는 이 파일을 채점한 것이
> 아니다.** 1.0.0 은 받은 v1.3.3 을 기준으로 만들었다.
