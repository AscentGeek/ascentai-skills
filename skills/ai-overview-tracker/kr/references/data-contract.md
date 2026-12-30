# 데이터 계약 — ai_overview · serp (2026-12-28 실측, API v1.0.41)

두 도구가 무엇을 돌려주는지, 빈 응답이 무슨 뜻인지, 이 스킬이 다루는 함정. `[가정]` 표시가 없는 문장은 모두 실제 응답(개발 전 확인 호출과
serp 30건 T7 실행)으로 확인했다.

## ai_overview — 첫 진단

- 입력: 시드 키워드(1~100), `gl`, `limit`(검색량 상위 N), `volume_threshold`(기본 10).
- 시드를 실제로 검색된 연관 키워드로 넓힌 뒤, **저장 화면에 AI 개요가 있는 키워드만** AIO 본문 전체와 참조를 돌려준다.
  `summary.aio_count` = 돌려준 항목 수. AIO가 없는 키워드는 건너뛰고 `limit`까지 AIO 있는 키워드로 채운다: serp로 AIO가 없다고 확인한 시드
  자체가 `limit 10` 응답(항목 10개)에 아예 없었다. 그래서 **이 응답으로는 AI 개요 노출률을 낼 수 없다**(D2). 시드 7개 × limit 30 모두 30개.
- 항목: `keyword` · `feature_type` "aio" · `volume`(월평균) · `collected_at`(저장 화면 시각) · `data`(AIO 블록: `text_blocks`, `references`).
- 비용: `cost_detail.total_cost` 호출당 2, `limit` 무관(2026-12-28 30·100 모두 2 · 2026-12-30 300도 2 — 시드 10개, `total_keywords` 762,
  `aio_count` 300, 파일 2.07MB · 스킬 가치 재평가 비교 S3 q3). 첫 진단은 300을 쓴다.
- 항목이 검색량 순이라 브랜드 검색어("달빛렌터카 장기렌트")가 위를 채운다: 시드 1개·`limit 30`에서 30개 중 20개가 브랜드 검색어였다
  (같은 비교). 그래서 `kw_type`과 일반 검색어 우선 비율(D18).
- `response_format: download_url` → 파일에는 **항목 배열만** 있다. `summary`·`cost_detail`은 응답 본문에 있다.
- 띄어쓰기만 다른 변형이 각자 화면을 가진 별도 항목으로 온다(예: "모델y" / "모델 y"), 검색량 같음(D3).

## serp — 기준선과 월간 점검

- 입력: `keyword` 하나, `gl`, `features: ["ai_overview"]`(최대 1개), `device` mobile(고정).
- 실시간 검색이 아니라 **마지막으로 저장된** 모바일 화면을 돌려준다. `collected_at` = 그 화면을 저장한 시각.
- 비용: 호출당 0.1 — 저장 화면이 없어도 같다.
- `download_url` → 파일에는 **블록 배열(`data`)만** 있다. `collected_at`·`cost_detail`은 응답 본문에 있다.

### 네 상태 (D13)

| 응답 | 상태 | 뜻 | 셈 |
|---|---|---|---|
| `result`가 OK/SUCCESS가 아니거나 호출 실패 | `error` | 정보 없음 | 모든 분모에서 제외, 1회 재시도 |
| `collected_at` 키가 없음(null이 아니라 생략) 또는 `null` · `data: []` | `no_snapshot` | 그 키워드의 저장 화면이 없음 | 모든 분모에서 제외, '사라짐' 아님 |
| `collected_at` + `type: ai_overview` 블록 | `aio_present` | 저장 화면에 AIO 있음 | AIO 있는 유효 화면 |
| `collected_at` + `data: []` | `snapshot_no_aio` | 저장 화면에 AIO 없음 | AIO 없는 유효 화면 — '사라짐'을 뜻할 수 있는 유일한 상태 |

확인 응답(2026-12-28): "선크림 추천" → 날짜 + 블록 1개 · "유튜브" → 날짜 2026-12-02 + `[]` · 지어낸 키워드 → `collected_at` 키 없음 + `[]`.
도구 설명문도 같다("data [] … the feature simply did not appear on the stored snapshot"; "collected_at: null if no stored data").

T7에서 30개 키워드의 serp `collected_at`이 같은 키워드의 `ai_overview` `collected_at`과 모두 같았다: 두 도구가 같은 저장 화면을 읽는다.

## 모드별 비율(분모가 무엇인가)

| 모드 | 출처 | AI 개요 비율 | 언급·인용 |
|---|---|---|---|
| 시드 첫 진단 | `ai_overview` | **내지 않음** — AI 개요 있는 키워드만 온다(D2) | n / 반환된 AIO · 인용 n / references 키 있는 AIO |
| 키워드 목록(첫 진단 = 기준선) | 목록 키워드마다 `serp` | **n / 목록 N개**(`aio_rate_list`: 저장 화면 없음·오류도 미노출로 분모에) 와 **n / 유효 화면**(`aio_rate_valid`) | n / AIO · n / 목록 N개 · 인용은 위와 같음 |
| 월간 점검(두 모드) | 등록 키워드마다 `serp` | n / 유효 화면(`aio_rate_valid`) 과 n / 등록 수(`aio_rate_list`) | n / AIO · n / 유효 화면 |

키워드 목록에는 검색량이 없다(이 스킬은 검색량을 내지 않는다): 검색량 열은 빈칸, 검색량 가중 비율은 `not_computable`, `review` 경보의 핵심 키워드는
목록 순서의 앞 20%다.

## AIO 블록

```
text_blocks[]   paragraph · list(안에 list[] 항목) — snippet · bold[] · emphasis[] · snippet_links[{text,url}] ·
                reference_indexes[](그 단위를 받치는 참조) · is_heading · follow_up_queries
references[]    index · title · snippet · source · url · origin_url
```

- **`references` 키가 없는** AIO가 있다(미국 지역 시드 30개 중 4개) — 그 키워드의 인용은 모른다(D6).
- url이 **없고** `source: "Google"`에 주소가 스니펫에 있는 참조 — 구글 지도 장소 카드(D7).
- 참조 url이 호스트 없는 **구글 리다이렉트** `/goto?url=…`이고 `source`가 사이트 이름(Instagram, Yelp …)인 경우 — 호스트를 읽을 수 없어 `unknown`,
  인용 판정 불가(D7, 미국 시드에서 확인).
- `google.com/search?…prds=…`는 구글 쇼핑 카드(D8). 같은 사이트가 `m.`·`www.` 호스트로 온다(D9).

## 함정과 처리

| # | 함정 | 처리 |
|---|---|---|
| D1 | 키워드마다 저장일이 다름(KR 대부분 최근 1개월, US 10개월 전까지) | 범위 줄의 저장일 범위 · 90일 넘은 화면 30% 초과 경고 `[가정]` · 시각이 앞으로 간 쌍만 |
| D2 | ai_overview는 AIO 키워드만 | 첫 진단 비율은 '반환된 AIO 중'; 기준선으로 안 씀 |
| D3 | 띄어쓰기 변형 | 진단은 공백 제거로 묶음; 감시는 등록 대표어 고정 |
| D4 | 자사 도메인 여럿 | 후보(stem · title_match)를 확인 화면에서 한 번 승인; 정확한 호스트·점 구분 하위 도메인 |
| D5 | 짧은 별칭 | 확인 전까지 보류; NFKC; 3글자 이하 별칭은 따로 선 낱말일 때만(뒤에 조사는 허용); not_brands 구절 안에서는 세지 않음 |
| D6 | references 키 없음 | 인용 분모에서 제외, 수 공개 |
| D7 | url 없음·리다이렉트 | google_maps_card · unknown |
| D8 | 쇼핑 카드 | google_shopping_card · 지도 카드·알 수 없는 호스트와 함께 순위에 넣지 않음(card_sources) |
| D9 | m.·www. | 표시만 합침, 원래 호스트 보존 |
| D10 | 0% | 결과, n/d로 |
| D11 | 인용 > 언급 | 그대로 |
| D12 | 비용 | ai_overview 호출당 2(limit 무관) · serp 키워드당 0.1 |
| D13 | serp 빈 응답 | 네 상태 |
| D14 | AIO 변동 | 관측/확정 · 최소 표본 |
| D15 | 분모 함정 | 언급·인용 변화는 양쪽 AIO 쌍만 |
| D16 | 사전 변경 | 버전 관리; 원문으로 재계산 또는 중단; 경보 아님 |
| D17 | 직전보다 이른 날짜 | regressed, 비교 제외 |
| D18 | 브랜드 검색어 | kw_type brand / generic · 일반 검색어 우선 비율 · 경쟁사 자기 이름 검색어는 고칠 순서 아님 |
| D19 | 일반 검색어 적음 | limit 300 · 30개 미만이면 `generic_short` |
| D20 | 이름이 같은 다른 회사·계열사 | not_brands: 그 안에서는 언급 아님 · 키워드는 other_company, 비율에서 뺌 |
| D21 | 시드 확장에 섞인 무관 검색어 | off_topic(STEP 2b) → 비율·도메인 순위에서 뺌 |

## 라벨

- `[실제 데이터]` — 돌려받은 본문·참조·날짜와 그 고정 계산.
- `[추정]` — 스크립트가 제안하는 후보와 선택(자사 도메인 후보, 고칠 순서), 기본값으로 센 경쟁사 공식 도메인.
- `[가정]` — 기준값과 단가(90일 · 30% · 2 · 0.1 · 상한 50 · limit 300 · 일반 검색어 30). 최소 표본(10쌍 · 50%)과 경보 기준(상위 20% · −10%p · 2회 연속)은 확정(2026-12-29 owner 승인).
- `[데이터 공백]` — no_snapshot · error · not_returned · no_references_field · unknown 호스트.

## 한계

- 키워드당 저장 모바일 화면 1장. 저장 화면 갱신 주기는 문서에 없다(2026-12 KR은 대부분 1개월 안, US는 더 오래됨) `[가정]` — 2회 연속 갱신이
  없으면 `collection_check`.
- 다루지 않음: 실제 노출·클릭, AI 모드, ChatGPT, Gemini 앱, 네이버 AI 브리핑, 데스크톱 화면.
- 계정당 동시 호출 1개(넘으면 `Too Many Requests`).
