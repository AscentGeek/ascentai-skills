# 지표 규격 — 열과 코드값

스크립트가 쓰는 CSV 는 열 이름이 영문 코드다. xlsx 는 같은 열을 사용자 언어 이름으로 보여 주고 마지막에 «열 설명» 시트를 둔다. 둘 다 한 원천
`scripts/columns.json` 에서 나오고, 아래 절은 거기서 생성한 것이다(`python3 scripts/columns.py md --lang ko`). 생성 결과와 다르거나 출력 열이
빠지면 `tests/selftest.py` 가 실패한다. 숫자: 비율은 파일에서 소수 4자리(0.3793), 답에서는 `n/d (37.9%)`. 코드값은 아래 표대로 옮겨 쓴다.

<!-- GENERATED from scripts/columns.json by `python3 scripts/columns.py md` — do not edit by hand -->

브랜드 열 읽는 법: 언급(mention)은 본문에 이름이 나오는 것, 인용(cite)은 참조 목록 URL이 그 브랜드 도메인인 것, 본문 링크(body_link)는 본문 문장 안 링크가 그 도메인인 것, 참조 제목(title)은 참조 카드 제목에 이름만 있는 것(인용 아님). 본문에 이름 없이 출처로만 쓰이면 인용 1·언급 0이라 인용률이 언급률보다 클 수 있다.

### aio_keywords · 키워드 표 (키워드당 한 행)

| 열 코드(CSV) | 열 이름 | 뜻 | 값 예시 | 계산·세는 방법 |
|---|---|---|---|---|
| `keyword` | 키워드 | 등록 대표어(첫 진단은 반환된 키워드) | 로봇청소기 |  |
| `variants` | 띄어쓰기 변형 | 공백만 다른 검색어와 그 저장일 — 묶어서 한 행으로 셈 | 로봇 청소기 (2026-12-01) |  |
| `query` | 화면 검색어 | 저장 화면이 속한 원래 검색어 | 로봇청소기 |  |
| `volume` | 월 검색량 | ai_overview 응답의 월평균 검색량(감시는 등록 때 고정). 키워드 목록 모드는 빈칸 — 이 스킬은 검색량을 내지 않는다(lm-search-volume-tracker) | 33100 | 가중 비율의 가중치로만 씀 |
| `collected_at` | 화면 저장 시각 | 구글 화면을 저장한 시각(UTC) — 지금 화면이 아님 | 2026-12-04T10:53:07Z |  |
| `state` | 상태 | 저장 화면의 상태(코드 표 참고) | aio_present |  |
| `freshness` | 신선도 | 월간: 직전 유효 관측과 비교한 저장 시각(코드 표) | refreshed | refreshed 인 키워드만 변화 비교에 들어감 |
| `kw_type` | 검색어 종류 | brand = 등록 브랜드 이름·별칭이 들어 있음(보류 별칭 포함) · generic = 없음 · off_topic / other_company = 무관 검색어·다른 회사(비율에서 뺌) · 빈칸 = 등록 브랜드 없음 | generic | 브랜드 검색어는 그 브랜드 언급을 부풀리므로 요약 첫 비율은 generic 키워드만으로 셈(*_generic) |
| `mention:{brand}` | 언급:{brand} | 1 = 브랜드 이름이나 확인된 별칭이 AI 개요 본문(문단·목록·굵게·강조)에 있음 · 0 = 없음 · 빈칸 = AI 개요 없음 | 1 | NFKC · 공백·대소문자 무시 · 2~3자 영문은 단어 단위 · 보류 별칭은 세지 않음. 언급률 = 1인 키워드 수 / AI 개요 있는 키워드 수 |
| `emph:{brand}` | 강조:{brand} | 1 = 굵게·강조 구절 안에 브랜드가 있음(목록 제목 등). 추천을 뜻하지 않음 | 0 |  |
| `title:{brand}` | 참조 제목:{brand} | 1 = 참조 카드 제목에 브랜드가 있음(제3자 글·장소 카드 포함) — 인용이 아님 · 빈칸 = 참조 필드 없음 | 1 |  |
| `cite:{brand}` | 인용:{brand} | 1 = AI 개요 참조 목록의 URL 호스트가 그 브랜드의 승인 도메인(또는 점으로 구분된 하위 도메인) · 빈칸 = 참조 필드 없음 | 1 | 인용률 = 1인 키워드 수 / 참조 필드가 있는 AI 개요 수. 본문에 이름이 없어도 출처로 쓰이면 1이라 인용률이 언급률보다 클 수 있음 |
| `body_link:{brand}` | 본문 링크:{brand} | 1 = AI 개요 본문 안의 링크(참조 카드가 아님)가 승인 도메인 | 0 |  |
| `cite_any:{brand}` | 인용(합):{brand} | 1 = 인용 또는 본문 링크 중 하나라도 있음 — 키워드당 한 번 | 1 |  |
| `top_domains` | 상위 인용 도메인 | 참조 순서대로 처음 세 호스트(표시용, www.·m. 합침) | youtube.com \| blog.naver.com |  |
| `evidence_ids` | 근거 ID | 이 키워드의 판정을 받치는 근거 표 행 | E001 E002 |  |
| `note` | 메모 | merged_space_variants · not_returned · no_references_field · not_refreshed | no_references_field |  |
| `dict_version` | 사전 버전 | 계산에 쓴 브랜드·도메인 사전 버전 | 1 |  |
| `prev_collected_at` | 직전 저장 시각 | 월간: 비교한 직전 유효 관측의 저장 시각 | 2026-11-21T15:31:48Z |  |
| `prev_run` | 직전 실행 | 월간: 직전 관측이 나온 실행 ID(baseline = 등록 기준선) | baseline |  |

### aio_evidence · 근거 표 (판정 하나당 한 행)

| 열 코드(CSV) | 열 이름 | 뜻 | 값 예시 | 계산·세는 방법 |
|---|---|---|---|---|
| `evidence_id` | 근거 ID | E001부터 키워드 순·브랜드 순 | E001 |  |
| `keyword` | 키워드 | 판정한 키워드 | 로봇청소기 |  |
| `collected_at` | 화면 저장 시각 | 그 화면의 저장 시각 | 2026-12-04T10:53:07Z |  |
| `brand` | 브랜드 | 판정 대상 브랜드 | LG전자 |  |
| `party` | 구분 | 자사·경쟁사 등(코드 표) | owned |  |
| `kind` | 종류 | mention 언급 · citation 참조 인용 · body_link 본문 링크 | mention |  |
| `matched_alias` | 맞은 이름 | 본문에서 맞은 이름·별칭(언급만) | LG |  |
| `context` | 앞뒤 문장 | 맞은 곳 앞뒤 80자(인용은 그 링크가 붙은 문장) | …LG 코드제로 오브제… |  |
| `link_type` | 연결 방식 | 문장과 출처가 어떻게 이어지는지(코드 표) | reference |  |
| `source_title` | 출처 제목 | 이어진 출처의 제목 | LG전자 공식 |  |
| `url` | URL | 출처 원래 URL | https://www.lge.co.kr/… |  |
| `host` | 호스트 | URL 호스트(표시용) | lge.co.kr |  |

### aio_owned_urls · 자사 URL 표

| 열 코드(CSV) | 열 이름 | 뜻 | 값 예시 | 계산·세는 방법 |
|---|---|---|---|---|
| `url` | 자사 URL | 인용되거나 본문 링크로 나온 자사 페이지 | https://www.lge.co.kr/… |  |
| `host` | 호스트 | 그 URL의 호스트 | lge.co.kr |  |
| `n_keywords` | 키워드 수 | 이 URL이 나온 키워드 수 | 3 |  |
| `keywords` | 키워드 목록 | 그 키워드들 | lg 로봇청소기 \| 코드제로 |  |
| `status` | 상태 | observed 첫 진단 · kept 유지 · gained 새로 생김 · lost 잃음(월간) | kept |  |

### aio_domains · 인용 도메인 순위

| 열 코드(CSV) | 열 이름 | 뜻 | 값 예시 | 계산·세는 방법 |
|---|---|---|---|---|
| `rank` | 순위 | 인용 키워드 수 순위(실제 도메인만) · 빈칸 = 순위에서 뺀 출처(쇼핑 카드·지도 카드·알 수 없음, 표 아래에 따로) | 1 |  |
| `domain` | 도메인 | 표시용 도메인(www.·m. 합침) · 순위 없는 행은 카드 종류 | blog.naver.com |  |
| `raw_hosts` | 원래 호스트 | 합치기 전 실제 호스트들 | m.blog.naver.com \| blog.naver.com |  |
| `n_keywords` | 인용 키워드 수 | 이 도메인을 참조로 인용한 키워드 수(키워드당 1회) | 19 | AI 개요 있는 키워드만 셈 |
| `n_keywords_generic` | 일반 검색어 인용 수 | 일반 검색어(kw_type generic) 중 이 도메인을 인용한 키워드 수 | 7 | 등록 브랜드가 없으면 빈칸 |
| `party` | 구분 | 자사·경쟁사·제3자·미분류·카드 종류(코드 표) | third_party |  |

### aio_changes · 변화 표 (월간)

| 열 코드(CSV) | 열 이름 | 뜻 | 값 예시 | 계산·세는 방법 |
|---|---|---|---|---|
| `keyword` | 키워드 | 변화가 있는 키워드 | 로봇청소기 |  |
| `change` | 변화 | 무엇이 바뀌었나(코드 표) | mention_gained | refreshed 쌍만 · 언급·인용 변화는 양쪽 모두 AI 개요가 있을 때만 |
| `brand` | 브랜드 | 언급·인용 변화의 브랜드(AI 개요 생김·사라짐은 빈칸) | 로보락 |  |
| `confidence` | 확실성 | observed 한 번 본 변화 · confirmed 다음 갱신에도 유지 | observed |  |
| `prev_value` | 직전 값 | 직전 관측의 1/0 | 0 |  |
| `cur_value` | 이번 값 | 이번 관측의 1/0 | 1 |  |
| `prev_collected_at` | 직전 저장 시각 | 직전 화면 저장 시각 | 2026-11-21T15:31:48Z |  |
| `cur_collected_at` | 이번 저장 시각 | 이번 화면 저장 시각 | 2026-12-22T15:31:48Z |  |
| `prev_run` | 직전 실행 | 직전 관측의 실행 ID | baseline |  |
| `freshness` | 신선도 | 이 행의 신선도(not_refreshed 행 포함) | refreshed |  |
| `evidence_ids` | 근거 ID | 이번 화면의 근거 행 | E003 |  |
| `note` | 메모 | reverted 되돌림 · held_since_<run> 유지 · vs_previous_observation 건너뛴 달 · dict_recomputed 사전 재계산 | dict_recomputed |  |

### aio_fulltext · AI 개요 전문

| 열 코드(CSV) | 열 이름 | 뜻 | 값 예시 | 계산·세는 방법 |
|---|---|---|---|---|
| `keyword` | 키워드 | 키워드 | 로봇청소기 |  |
| `query` | 화면 검색어 | 화면의 원래 검색어 | 로봇청소기 |  |
| `collected_at` | 화면 저장 시각 | 저장 시각 | 2026-12-04T10:53:07Z |  |
| `state` | 상태 | 상태(코드 표) | aio_present |  |
| `body` | AI 개요 본문 전체 | 받은 본문 전체를 화면 순서대로, 자르지 않음. ## 머리 · - 목록 · [n] = 그 문장이 가리키는 참조 번호 | 로봇청소기는 … [1,3] |  |
| `n_references` | 참조 수 | 참조 개수(참조 필드가 없으면 빈칸) | 8 |  |
| `references` | 참조 목록 | [n] 제목 — URL (출처) 번호 목록 | [1] … — https://… |  |
| `source_tool` | 받은 도구 | ai_overview(첫 진단) 또는 serp(월간) | serp |  |

### aio_references · 참조 목록 (참조 하나당 한 행)

| 열 코드(CSV) | 열 이름 | 뜻 | 값 예시 | 계산·세는 방법 |
|---|---|---|---|---|
| `keyword` | 키워드 | 키워드 | 로봇청소기 |  |
| `collected_at` | 화면 저장 시각 | 저장 시각 | 2026-12-04T10:53:07Z |  |
| `ref_no` | 참조 번호 | 본문의 [n]과 같은 번호 | 1 |  |
| `title` | 제목 | 참조 카드 제목 | … |  |
| `source` | 출처 표기 | 구글이 붙인 출처 이름(YouTube·채널명 등) | YouTube |  |
| `url` | URL | 참조 URL(없으면 빈칸 — 장소 카드 등) | https://… |  |
| `host` | 호스트 | 표시용 호스트 또는 카드 종류 | youtube.com |  |
| `party` | 구분 | 코드 표 | third_party |  |
| `snippet` | 요약문 | 참조 카드의 요약문 | … |  |

### aio_trend · 추세 (실행당 한 행)

| 열 코드(CSV) | 열 이름 | 뜻 | 값 예시 | 계산·세는 방법 |
|---|---|---|---|---|
| `run_id` | 실행 ID | baseline 또는 YYYY-MM |  |  |
| `run_at` | 실행 시각 | 실행한 시각 |  |  |
| `status` | 실행 상태 | 코드 표(실행 상태) |  |  |
| `refreshed` | 갱신 수 | 새 저장 화면이 있는 키워드 수 |  |  |
| `registered` | 등록 수 | 감시 키워드 수 |  |  |
| `comparable` | 비교 가능 수 | 비교한 쌍(양쪽 유효 화면) |  |  |
| `collected_min` | 저장일 시작 | 유효 화면 저장일 범위의 처음 |  |  |
| `collected_max` | 저장일 끝 | 유효 화면 저장일 범위의 끝 |  |  |
| `owner_mention_n` | 자사 언급 수 | 자사가 언급된 키워드 수(분자) |  |  |
| `owner_mention_d` | AI 개요 수 | AI 개요가 있는 키워드 수(분모) |  |  |
| `owner_mention_rate` | 자사 언급률 | 분자 / 분모 |  |  |
| `owner_mention_valid_rate` | 유효 화면 중 언급률 | 언급 수 / 유효 화면 수(AI 개요 없음 = 미노출) |  |  |
| `owner_cite_n` | 자사 인용 수 | 자사 도메인이 인용된 키워드 수 |  |  |
| `owner_cite_d` | 참조 있는 AI 개요 수 | 인용 분모 |  |  |
| `owner_cite_rate` | 자사 인용률 | 분자 / 분모 |  |  |
| `owner_mention_vw` | 검색량 가중 언급률 | Σ(검색량×언급)/Σ검색량 — 검색 수요 기준 참고치, 도달률 아님 |  |  |
| `aio_shown_n` | AI 개요 있음 수 | AI 개요가 있는 유효 화면 수 |  |  |
| `aio_shown_d` | 유효 화면 수 | aio_present + snapshot_no_aio |  |  |
| `aio_shown_rate` | AI 개요 노출률 | 분자 / 분모(월간만) |  |  |
| `aio_list_n` | 목록 중 AI 개요 수 | AI 개요가 있는 등록(목록) 키워드 수(분자) | 7 |  |
| `aio_list_d` | 목록 키워드 수 | 등록(목록) 키워드 전체 — 저장 화면 없음·오류도 포함(분모) | 10 |  |
| `aio_list_rate` | 목록 중 AI 개요 비율 | 분자 / 분모 — 목록 모드 첫 진단과 월간에서 냄(시드 첫 진단에는 없음: ai_overview 는 AI 개요 있는 키워드만 돌려줌) | 0.7 | aio_shown_rate(유효 화면 중)와 달리 저장 화면 없음·오류도 분모에 넣는다 |
| `mention_share` | 등록 브랜드 언급 구성비 | 브랜드별 언급 키워드 수 / 등록 브랜드 합 — 시장 점유율 아님 |  |  |
| `sample` | 표본 | ok 또는 insufficient_sample(비교 쌍 10개 미만 또는 등록 수 50% 미만) |  |  |
| `dict_version` | 사전 버전 | 사전 버전 |  |  |

### run_log · 실행 기록 (실행당 한 행)

| 열 코드(CSV) | 열 이름 | 뜻 | 값 예시 | 계산·세는 방법 |
|---|---|---|---|---|
| `run_id` | 실행 ID | baseline 또는 YYYY-MM |  |  |
| `run_at` | 실행 시각 | 실행한 시각 |  |  |
| `status` | 실행 상태 | 코드 표(실행 상태) |  |  |
| `registered` | 등록 수 | 감시 키워드 수 |  |  |
| `new_baseline` | 신규 기준선 수 | 처음 관측한 키워드 수 |  |  |
| `refreshed` | 갱신 수 | 새 저장 화면이 있는 키워드 수 |  |  |
| `same` | 같은 화면 수 | 저장 시각이 같아 비교하지 않은 수 |  |  |
| `regressed` | 시각 역행 수 | 직전보다 이른 저장 시각(비교 제외) |  |  |
| `no_snapshot` | 저장 화면 없음 수 | 저장 화면이 없는 키워드 수 |  |  |
| `error` | 오류 수 | 호출 실패 키워드 수 |  |  |
| `comparable` | 비교 가능 수 | 비교한 쌍(양쪽 유효 화면) |  |  |
| `calls` | 호출 수 | 이 실행의 serp 호출 수(재시도 포함) |  |  |
| `credits` | 크레딧 | cost_detail 합 |  |  |
| `retry_calls` | 재시도 수 | 같은 키워드를 다시 부른 수 |  |  |
| `remaining` | 남은 수 | partial 이면 다음 실행에서 이어서 부를 수 |  |  |
| `dict_version` | 사전 버전 | 사전 버전 |  |  |
| `note` | 메모 | 사유 |  |  |

### dict_history · 사전 변경 이력

| 열 코드(CSV) | 열 이름 | 뜻 | 값 예시 | 계산·세는 방법 |
|---|---|---|---|---|
| `version` | 사전 버전 | 바뀐 뒤 버전 | 2 |  |
| `date` | 날짜 | 바꾼 날 | 2027-06-01 |  |
| `change` | 바뀐 것 | created · owned_domain_added:<도메인> · alias_confirmed:<브랜드>:<별칭> 등 | owned_domain_added:example.com |  |
| `reason` | 이유 | 바꾼 이유 | 사용자 확인 |  |

### state

| 코드 | 표시 | 뜻 |
|---|---|---|
| `aio_present` | AI 개요 있음 | 저장 화면에 AI 개요가 있음 |
| `snapshot_no_aio` | AI 개요 없음 | 저장 화면은 있으나 AI 개요가 없음 — 'AI 개요 사라짐'은 이 상태에서만 셈 |
| `no_snapshot` | 저장 화면 없음 | 그 키워드의 저장 화면이 없음(분모 제외, 사라짐 아님) |
| `error` | 오류 | 호출 실패(분모 제외, 1회 재시도) |
| `not_returned` | 반환 안 됨 | 첫 진단 감시 목록에서 ai_overview 가 돌려주지 않음(AI 개요 없음이거나 상위 밖) |

### freshness

| 코드 | 표시 | 뜻 |
|---|---|---|
| `new_baseline` | 첫 관측 | 처음 관측(비교 없음) |
| `refreshed` | 갱신 | 직전보다 나중에 저장된 새 화면 — 비교함 |
| `same` | 같은 화면 | 같은 저장 화면 — 비교 안 함(미갱신) |
| `regressed` | 역행 | 직전보다 이른 저장 시각 — 비교 안 함 |
| `no_snapshot` | 저장 화면 없음 | 이번에 저장 화면 없음 |
| `error` | 오류 | 이번 호출 실패 |

### party

| 코드 | 표시 | 뜻 |
|---|---|---|
| `owned` | 자사 | 자사 승인 도메인 |
| `competitor` | 경쟁사 | 경쟁사 승인 도메인 |
| `third_party` | 제3자 | 그 밖의 사이트(경쟁사 도메인을 승인한 경우) |
| `unclassified` | 미분류 | 경쟁사 도메인을 승인하지 않아 구분하지 않음 |
| `google_shopping_card` | 구글 쇼핑 카드 | 구글 쇼핑 카드(google.com prds) |
| `google_maps_card` | 구글 지도 카드 | 구글 지도 장소 카드(URL 없음, 출처 Google) |
| `unknown` | 알 수 없음 | 호스트를 알 수 없음(URL 없음 · 구글 리다이렉트) |

### kind

| 코드 | 표시 | 뜻 |
|---|---|---|
| `mention` | 언급 | 본문에 이름이 나옴 |
| `citation` | 인용 | 참조 목록의 URL이 승인 도메인 |
| `body_link` | 본문 링크 | 본문 안 링크가 승인 도메인 |

### link_type

| 코드 | 표시 | 뜻 |
|---|---|---|
| `reference` | 참조 카드 | 그 문장이 참조 카드를 가리킴(reference_indexes) |
| `snippet_link` | 문장 속 링크 | 그 문장 안의 링크 |
| `same_screen` | 같은 화면 출처 | 응답이 문장과 출처를 잇지 않음 — 같은 화면의 출처 |

### change

| 코드 | 표시 | 뜻 |
|---|---|---|
| `aio_appeared` | AI 개요 생김 | AI 개요가 생김 |
| `aio_disappeared` | AI 개요 사라짐 | AI 개요가 사라짐(snapshot_no_aio 에서만) |
| `mention_gained` | 언급 생김 | 언급 생김 |
| `mention_lost` | 언급 사라짐 | 언급 사라짐 |
| `citation_gained` | 인용 생김 | 인용 생김 |
| `citation_lost` | 인용 사라짐 | 인용 사라짐 |
| `not_refreshed` | 미갱신 | 새 화면이 없어 비교하지 않음(부재로 세지 않음) |
| `dict_changed` | 사전 변경 | 사전이 바뀌어 직전 쪽을 다시 계산할 수 없어 비교 중단 |

### confidence

| 코드 | 표시 | 뜻 |
|---|---|---|
| `observed` | 관측 | 한 번 본 변화 |
| `confirmed` | 확정 | 다음 갱신에서도 유지된 변화 |

### status (run_log · aio_trend)

| 코드 | 표시 | 뜻 |
|---|---|---|
| `ok` | 완료 | 완료 |
| `no_new_snapshot` | 새 화면 없음 | 새 저장 화면 없음 — 스냅숏 안 만듦 |
| `partial` | 중단 | 중단 — 같은 실행 ID로 이어서 |
| `failed` | 실패 | 모든 호출 실패 |

### kw_type

| 코드 | 표시 | 뜻 |
|---|---|---|
| `generic` | 일반 검색어 | 일반 검색어(등록 브랜드 이름 없음) |
| `brand` | 브랜드 검색어 | 브랜드 검색어(등록 브랜드 이름·별칭 포함) |
| `off_topic` | 무관 검색어(제외) | 질문과 무관한 검색어(사전 off_topic — 장난감·요리명·식당명 등) · 모든 비율과 순위에서 뺌 |
| `other_company` | 다른 회사(제외) | 이름이 같은 다른 회사·계열사 검색어(사전 not_brands 포함) · 모든 비율과 순위에서 뺌 |

<!-- END GENERATED -->
