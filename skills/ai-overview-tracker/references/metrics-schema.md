# Metrics schema — columns and code values

Every file the scripts write uses English codes. Translate them in the reply with the readings below (Korean · Japanese).
Numbers: rates are 4-decimal fractions in files (0.3793) and `n/d (37.9%)` in replies.

## aio_keywords.csv (schema aio-keywords/v1) — one row per keyword

| Column | Meaning |
|---|---|
| keyword | registered keyword (first diagnosis: the returned keyword standing for its space variants) |
| variants | other queries merged into it, with their stored date (D3) |
| query | the query the stored screen belongs to |
| volume | monthly volume from ai_overview (fixed at registration for monitoring) |
| collected_at | when the stored screen was taken |
| state | `aio_present` · `snapshot_no_aio` · `no_snapshot` · `error` · `not_returned` |
| freshness | monthly only: `new_baseline` · `refreshed` · `same` · `regressed` · `no_snapshot` · `error` |
| mention:<brand> | 1/0 — a counted term in the AIO body (empty when there is no AIO) |
| emph:<brand> | 1/0 — inside a bold/emphasis phrase |
| title:<brand> | 1/0 — in a reference title (empty without a references key) |
| cite:<brand> | 1/0 — a reference url on an approved domain (empty without a references key) |
| body_link:<brand> | 1/0 — a link inside the body on an approved domain |
| cite_any:<brand> | 1/0 — either of the two |
| top_domains | first three cited hosts (display form) |
| evidence_ids | evidence rows for this keyword |
| note | `merged_space_variants` · `not_returned` · `no_references_field` · `not_refreshed` |
| dict_version | dictionary version used |
| prev_collected_at · prev_run | monthly: the previous valid observation compared with |

## aio_evidence.csv

evidence_id · keyword · collected_at · brand · party · kind (`mention` · `citation` · `body_link`) · matched_alias · context (80
characters each side) · link_type (`reference` · `snippet_link` · `same_screen`) · source_title · url · host.

## aio_owned_urls.csv

url · host · n_keywords · keywords · status (`observed` first diagnosis · `kept` · `gained` · `lost` monthly).

## aio_domains.csv

domain (display) · raw_hosts · n_keywords (one per keyword) · party: `owned` · `competitor` · `third_party` · `unclassified`
(no competitor domain approved) · `google_shopping_card` · `google_maps_card` · `unknown`.

## aio_changes_<run>.csv

keyword · change · brand · confidence · prev_value · cur_value · prev_collected_at · cur_collected_at · prev_run · freshness ·
evidence_ids · note (`reverted` · `held_since_<run>` · `vs_previous_observation(<run>:<month>)` · `dict_recomputed`).

## run_log_<YYYYMMDD-HHMM>.csv

run_id · run_at · status · registered · new_baseline · refreshed · same · regressed · no_snapshot · error · comparable · calls ·
credits · retry_calls · remaining · dict_version · note.

## aio_trend_<run>.csv

run_id · run_at · status · refreshed · registered · comparable · collected_min · collected_max · owner_mention_n/d/rate ·
owner_mention_valid_rate · owner_cite_n/d/rate · owner_mention_vw · aio_shown_n/d/rate · mention_share · sample · dict_version.

## Code readings

| Code | Korean | Japanese |
|---|---|---|
| aio_present | AI 개요 있음 | AI 概要あり |
| snapshot_no_aio | 화면은 있으나 AI 개요 없음 | 画面はあるが AI 概要なし |
| no_snapshot | 저장 화면 없음 | 保存画面なし |
| error | 조회 오류 | 取得エラー |
| not_returned | 미반환(AI 개요 없음 또는 상위 밖) | 未返却 |
| new_baseline | 신규 기준선 | 新規基準線 |
| refreshed | 갱신됨 | 更新あり |
| same | 미갱신(같은 화면) | 未更新（同じ画面） |
| regressed | 시각 역행 | 時刻逆行 |
| aio_appeared · aio_disappeared | AI 개요 생김 · 사라짐 | AI 概要が出現 · 消失 |
| mention_gained · mention_lost | 언급 획득 · 상실 | 言及の獲得 · 喪失 |
| citation_gained · citation_lost | 인용 획득 · 상실 | 引用の獲得 · 喪失 |
| not_refreshed | 미갱신 | 未更新 |
| dict_changed | 사전 변경(비교 중단) | 辞書変更（比較停止） |
| observed · confirmed | 관측 변화 · 확정 변화 | 観測された変化 · 確定した変化 |
| owned · competitor · third_party · unclassified | 자사 · 경쟁사 · 제3자 · 미분류 | 自社 · 競合 · 第三者 · 未分類 |
| google_shopping_card · google_maps_card · unknown | 구글 쇼핑 카드 · 구글 지도 장소 카드 · 유형 미상 | Google ショッピングカード · Google マップ場所カード · 種類不明 |
| reference · snippet_link · same_screen | 참조 · 본문 링크 · 같은 화면의 출처 | 参照 · 本文リンク · 同じ画面の出典 |
| held · active | 확인 전(세지 않음) · 셈 | 確認前（数えない）· 数える |
| short · duplicate · generic · stem · title_match | 짧은 별칭 · 중복 · 일반어 · 도메인 이름 유사 · 제목 일치 | 短い別名 · 重複 · 一般語 · ドメイン名類似 · タイトル一致 |
| ok · no_new_snapshot · partial · failed | 완료 · 새 화면 없음 · 중단 · 실패 | 完了 · 新しい画面なし · 中断 · 失敗 |
| review · act · collection_check | 검토 · 우선 조치 · 수집 점검 | 確認 · 優先対応 · 収集点検 |
| insufficient_sample · not_computable | 표본 부족 · 산출 불가 | 標本不足 · 算出不可 |
| ask_domain · ai_optimizer · aoo · search_console · collection · resume | (next_step codes — the closing line is already worded) | |
