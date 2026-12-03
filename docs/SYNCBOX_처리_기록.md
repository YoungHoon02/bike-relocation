# SYNCBOX 처리 기록 · station_hourly

- PROJECT: `공공자전거_대여소_재배치_최영훈`
- 출력 Pin: `station_hourly` (AnswerSet `공공자전거_대여소_재배치_최영훈 (station_hourly)`, v1·v2)
- REPORT: `공공자전거_대여소_재배치_최영훈` (Publish 완료)

## 1. LIBRARY 등록

| 파일 | 행 수 | 가져오기 설정 |
| --- | --- | --- |
| `공공자전거_최영훈_master.csv` | 2,789 | 첫 행 헤더, Parse Cells 끔 → 모든 열 Text (`station_id` 앞자리 0 보존) |
| `공공자전거_최영훈_events_checkout.csv` | 25,000 | 같음 |
| `공공자전거_최영훈_events_return.csv` | 25,000 | 같음 |
| `공공자전거_최영훈_events_update.csv` | 2 | 같음 (정정 실습용) |

## 2. PROJECT 스텝

| 순서 | 스텝 | 설정 |
| --- | --- | --- |
| 1 | Start | events_checkout |
| 2 | Append | events_return (5열 일치) |
| 3 | Append | events_update (정정 v2에서 추가) |
| 4~5 | Change type | `event_at`, `updated_at` → 날짜(`yyyy-MM-dd HH:mm:ss`) |
| 6 | Shape · Deduplicate | 5열 완전 중복 제거 |
| 7 | Rank | `event_id`별 `updated_at` 내림차순 → `latest_rank` |
| 8 | Remove | `latest_rank` 2 이상 제거(최신 행만 유지) |
| 9 | Aggregate | `top_count` = `event_id`별 남은 행 수(같은 최신 시각 충돌 탐지) |
| 10 | Lookup (Left) | master와 `station_id` 연결 → 대여소명·권역·용량 |
| 11 | Compute `error_reason` | `SAME_LATEST_CONFLICT` / `INVALID_EVENT_TYPE` / `MISSING_STATION_ID` / `INVALID_EVENT_AT` / `UNMATCHED_STATION` |
| 12 | Compute `error_flag` | 오류 사유가 있으면 1 |
| 13 | Compute `hour_start` | `DATEFORMAT(DATETRUNC(event_at,"hours"),"yyyy-MM-dd HH:mm:ss")` |
| 14 | Compute `in_window` | 2026-06-01, 7 ≤ HOUR < 10 이면 1 |
| 15 | Compute `checkout_flag`, `return_flag` | 이벤트 유형별 1/0 |
| — | **Pin `events_checked`** | 오류 흐름 확인용 (원본 기준 오류 0행) |
| 16 | Remove | `error_flag` = 1 제거 |
| 17 | Remove | `in_window` = 0 제거 (48,694행 남음) |
| 18 | Shape · Group By | 권역·대여소·용량·`hour_start`별 `checkout_count`, `return_count` 합계 (6,998행) |
| 19 | Compute | `net_outflow_count` = `checkout_count` − `return_count` |
| 20~21 | Compute | `period_start` = "2026-06-01 07:00:00", `period_end` = "2026-06-01 10:00:00" |
| 22 | Columns | 헤더 순서 정리, `$$_Sources` 제거 |
| — | **Pin `station_hourly`** | Publish → CSV 내보내기 |

## 3. 결과 검증 (로컬 Python 계산과 행 단위 대조)

| 항목 | v1 (원본 3개) | v2 (정정 반영) |
| --- | --- | --- |
| 행 수 | 6,998 | 6,998 |
| 대여 합계 / 반납 합계 / 순유출 | 25,000 / 23,694 / +1,306 | 25,000 / 23,694 / +1,306 |
| 07시 대여·반납 | 8,661 · 6,799 | 8,661 · 6,799 |
| 08시 대여·반납 | 11,125 · 11,408 | 11,125 · 11,408 |
| 09시 대여·반납 | 5,214 · 5,487 | 5,214 · 5,487 |
| 01167 07시 대여·반납 | 35 · 1 | 34 · 2 |
| 01167 기간 순유출 | +52 | +50 |
| 로컬 기대값과 다른 행 | 0 | 0 |

`events_update.csv`의 정정 2건은 `SEOUL-2606-0011604-R`(01167 반납)과 `SEOUL-2606-0011949-C`(01173 대여)입니다.
최신 `updated_at` 기준으로 대여 1건이 01167 → 01173, 반납 1건이 01173 → 01167로 정정되어 01167 순유출이 +52에서 +50으로, 01173은 +18에서 +20으로 바뀝니다.

## 4. REPORT 구성

| 시트 | 종류 | 내용 |
| --- | --- | --- |
| 1 | 막대(이중 축) | 시간대별 대여·반납 건수 (2026-06-01 07~10시) |
| 2 | 막대 | 자치구별 순유출 합계 |
| 3~5 | Summary Card | KPI · 총 순유출 1,306 / 총 대여 25,000 / 총 반납 23,694 |

기간(2026-06-01 07~10시)과 대상(전체 대여소)은 각 차트·KPI 제목에 표시했습니다. REPORT 편집기의 Chart Filter 영역은 끌어다 놓기로만 열을 추가할 수 있는데, 자동화 도구로는 드롭이 동작하지 않아 필터 칩은 넣지 못했습니다(데이터가 단일 기간·전체 대여소라 값은 같습니다).

## 5. 캡처

| 파일 | 내용 |
| --- | --- |
| `syncbox/capture/01_pin_station_hourly.jpg` | PROJECT에서 `station_hourly` Pin 선택, 11개 컬럼과 샘플 행 |
| `syncbox/capture/02_report_hourly_checkout_return.jpg` | REPORT 차트 1 |
| `syncbox/capture/03_report_region_net_outflow.jpg` | REPORT 차트 2 |
| `syncbox/capture/04~06_report_kpi_*.jpg` | REPORT KPI 카드 3개 |
