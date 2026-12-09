# strategy.json — 해석과 실행 계획

`runs/<회차>/work/strategy.json`. 숫자·표·차트는 `render.py` 가 데이터에서 만든다. 이 파일은 **문장**만 담는다.
예시: `examples/strategy.cleansing.json`.

**규칙: 문장 속 숫자는 모두 `analyze.py` 의 digest 또는 `work/analysis.json` 에 있는 값이어야 한다.** 손으로 계산한 비율을 새로 만들지 않는다. 필요하면 analyze 에 계산을 더한다.
문장은 짧게, 무엇을 할지 중심으로. `<b>` 만 써도 된다.

| 키 | 뜻 |
| :-- | :-- |
| `title` | 리포트 제목 |
| `lede` | 표지 문단 2~4문장: 시장 한 줄 → 주체의 위치 → 무엇을 할지 |
| `kpis` | 선택. `[{value, label}]` 4개. 비우면 시장·주체 몫·상대 몫·판정 수 |
| `summary.market` | 시장 요약 3~4줄 |
| `summary.subject` | 주체 요약 4~5줄: 몫과 추세 / 지킬 자리 / 새는 곳 / 안 보이는 곳 / 빈자리 |
| `summary.plan` | 실행 순서 한 줄 (방어 → 극복 → 기회 → 장기, 사용자 목표가 있으면 그 자리를 앞에) |
| `sections.s1~s7.title` | 절 제목. 「주제: 한 줄 결론」 꼴 |
| `sections.s2.read` 등 | 표 아래 해석. 문자열 하나 또는 목록 |
| `sections.s4.cep_read` · `aio_read` · `category_read` | 상황·AI 개요·카테고리 검색어 비교 해석 |
| `sections.s5.read` · `category_read` | 경로 해석. **길 수가 큰 순서대로** 쓴다(넘어가는 지점이 눈에 띄어도 길 수가 적으면 그렇게 밝힌다) |
| `sections.s6.read` | 판정 수 다음에 붙는 한 줄: 우위·열위가 어떤 성격의 자리인지 |
| `judge` | `[{id, plan, note?, seat?}]` 보여 줄 판정 행과 순서. id 는 digest 「■ 판정」의 `[id]`. 비우면 전부 |
| `plan` | `[{kind: 방어/극복/기회/장기(리포트 언어 이름도 됨), title, body, basis, kpi}]`. basis 에 판정 근거 숫자, kpi 에 지금 → 목표 |
| `ad_groups` | `[{kind, title, filter, n}]` 검색광고 묶음. filter: `brand`(`subject`/`none`/`any`/브랜드명), `need`[], `cep`[], `channel`(true), `contains`[], `any_of`[필터…]. 키끼리는 AND |
| `roadmap` | `[{when, text}]` 시즌 지수에 맞춘 4단계 |
| `kpi_table` | `[{metric, now, target, how}]` 다시 잴 수 있는 지표만(몫·길 수·AI 개요 언급·결합 검색) |
| `qa_suggestions` | 질문하기 영역의 예시 질문 4~6개 |
| `limits` | 이 회차만의 한계. 공통 한계 3줄은 자동으로 붙는다 |

## 실행 계획 성격

- **방어**: 우위 자리. 지금 1위인 구매·상황·AI 개요 자리를 지킨다.
- **극복**: 열위·경합 자리 중 검색이 크거나 경로로 빠져나가는 곳.
- **기회**: 빈자리(digest 「■ 빈자리」: 브랜드 결합 검색이 5% 미만인 큰 니즈·상황) 중 AI 개요나 경로가 주체 쪽인 곳.
- **장기**: 지금은 멀지만 주체 라인과 맞는 자리.

사용자가 목표를 줬으면(예: 「점유 확대」, 「남성 시장」) 판정은 그대로 두고, 그 목표와 관련된 자리를 계획 앞쪽에 둔다. 「데이터 순서대로」면 위 순서.


`judge` 는 넣을 행을 고르는 목록이다. 화면 순서는 render 가 묶음(시장 몫·검색 목적·상황·AI 개요·경로)별 검색량 순으로 다시 정한다.

모든 문장은 config 의 `lang`(리포트 언어)으로 쓴다. 예시: `examples/strategy.nike_jp.json`(일본 시장 · 일본어).
