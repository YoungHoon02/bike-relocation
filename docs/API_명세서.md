# API 명세서 · 공공자전거 대여소 재배치

- 기본 주소: `http://localhost:8000` · 모든 경로는 `/api`로 시작합니다. 실제 구현은 `/docs`, `/openapi.json`과 일치합니다.
- **모든 API는 `POST`** 입니다(조회 포함). 본문은 JSON(`Content-Type: application/json`), 파일 업로드만 `multipart/form-data`.
- 프런트엔드(`http://localhost:5173`)는 모든 요청에 `credentials: "include"`를 지정합니다. CORS: 허용 출처 `http://localhost:5173`, 메서드 `POST, OPTIONS`, 헤더 `Content-Type`, `allow_credentials=True`.

## 0. 공통 계약

### 인증 · 단일 세션 토큰

- 로그인 성공 시 `Set-Cookie: session_token=<임의 토큰>; HttpOnly; SameSite=Lax; Path=/api; Max-Age=28800` (localhost HTTP라 `Secure` 미적용, `COOKIE_SECURE=true` 시 적용). Domain 생략.
- 토큰은 `secrets.token_urlsafe(32)`로 생성하고 DB에는 SHA-256 해시만 저장합니다. 액세스/리프레시 토큰을 나누지 않고 **세션 토큰 하나**로 처리합니다(만료 8시간, 연장 없음).
- 토큰을 JSON 본문·localStorage·sessionStorage에 두지 않습니다.
- 보호 API: 쿠키가 없거나, 세션이 만료·폐기되었거나, 회원이 비활성이면 **401 `UNAUTHORIZED`**.
- 이번 과제 조건으로 **CSRF 토큰 검사는 적용하지 않습니다**.

### 권한 검사

공통 의존성 `require_permission(menu_code, action)`이 순서대로 확인합니다.
1. 로그인 세션 → 실패 401
2. 메뉴 활성(`menus.is_active`) + 역할의 `ACCESS` → 실패 403 `MENU_FORBIDDEN`
3. 역할의 기능 실행권(`VIEW` `CREATE` `UPDATE` `DOWNLOAD` `APPLY`) → 실패 403 `ACTION_FORBIDDEN`

`SUPER_ADMIN`은 모든 메뉴·기능을 통과합니다(비활성 메뉴는 최고관리자도 사용자 화면에서 숨김, 관리자 화면의 `permissions`는 비활성화 불가).

### 날짜·시간

- 입력(본문)·응답 모두 KST **`YYYY-MM-DD HH:mm:ss`** 문자열. 날짜만, `T` 구분자, 타임존 접미사, 소수 초, 존재하지 않는 날짜는 400:
  `{"code":"INVALID_DATETIME","message":"YYYY-MM-DD HH:mm:ss 형식으로 입력하세요.","field":"period_start"}`
- 범위는 **시작 이상, 종료 미만**. 시작 ≥ 종료면 400 `INVALID_RANGE` + field.
- 선택 필드의 빈값은 `null`.

### 오류 응답

```json
{ "code": "DUPLICATE_EMAIL", "message": "이미 사용 중인 이메일입니다.", "field": "email" }
```

| HTTP | code 예 | 의미 |
|---|---|---|
| 400 | `VALIDATION_ERROR`, `INVALID_DATETIME`, `INVALID_RANGE`, `PASSWORD_MISMATCH`, `WRONG_PASSWORD`, `FILE_TYPE`, `FILE_READ_ERROR`, `NO_RESULT_SHEET`, `HEADER_MISMATCH`, `NO_DATA_ROWS`, `PERIOD_MIXED`, `VALIDATION_FAILED`, `REASON_REQUIRED` | 입력 오류. `field` 또는 `row` 포함. `RequestValidationError`(기본 422)도 400으로 변환 |
| 401 | `UNAUTHORIZED`, `LOGIN_FAILED` | 미인증·세션 만료 / 로그인 실패(계정 상태를 공개하지 않는 공통 문구) |
| 403 | `MENU_FORBIDDEN`, `ACTION_FORBIDDEN`, `SCOPE_FORBIDDEN`, `FORBIDDEN` | 권한 부족·위임 범위 밖·다른 회원 데이터 |
| 404 | `NOT_FOUND` | 대상 없음(목록을 다시 조회하도록 안내) |
| 409 | `DUPLICATE_LOGIN_ID`, `DUPLICATE_EMAIL`, `VERSION_CONFLICT`, `INVALID_TRANSITION`, `LAST_SUPER_ADMIN` | 중복·동시 수정·허용되지 않는 전환 |
| 500 | `INTERNAL_ERROR` | `{"code","message","trace_id"}`. 비밀번호·토큰·SQL·스택은 제외 |

`VALIDATION_FAILED`(결과 파일 검증 실패)는 `errors: [{row, field, code, message}]` 배열을 함께 반환합니다.

### 공통 조회 응답 `meta`

집계 조회 응답에는 다음 `meta`를 포함합니다.

```json
"meta": {
  "period_start": "2026-06-01 07:00:00",
  "period_end": "2026-06-01 10:00:00",
  "unit": "건",
  "uploaded_at": "2026-12-03 15:10:02",
  "file_name": "station_hourly.xlsx",
  "has_any_result": true,
  "has_period_result": true
}
```

- `has_any_result=false` → 화면 "반영된 결과가 없습니다".
- `has_period_result=false` 또는 필터 결과 0행 → "조건에 맞는 데이터가 없습니다". 실제 집계 0은 0으로 표시.
- 조회 실패(5xx·네트워크) → "데이터를 불러오지 못했습니다" + 다시 시도.

### 조회 기간 규칙

조회는 KST 시작 시각 `period_start` 하나를 받고 서버가 `period_end = period_start + 3시간`을 계산합니다. 현재 결과 중 (`station_hourly`, Pin `station_hourly`, period_start, period_end)가 일치하는 범위의 집계 행을 사용합니다. 대시보드 지표는 07:00 이상 10:00 미만 시간대 행만 합산합니다.

---

## 1. 인증 `/api/auth`

| 경로 | 인증 | 요청 | 응답 200 | 오류 |
|---|---|---|---|---|
| `POST /api/auth/signup` | 없음 | `{login_id, display_name, email, phone?, password, password_confirm}` | `{id, login_id}` (USER, SELF로 생성) | 400 필드 오류, 409 `DUPLICATE_LOGIN_ID`/`DUPLICATE_EMAIL` |
| `POST /api/auth/login` | 없음 | `{login_id, password, area}` area=`USER`/`ADMIN` | `{user, menus, permissions}` + Set-Cookie | 401 `LOGIN_FAILED`(“아이디 또는 비밀번호를 확인하세요.”), 403 `MENU_FORBIDDEN`(해당 화면 메뉴 접근권 없음, 세션 미발급) |
| `POST /api/auth/logout` | 선택 | `{}` | `{ok:true}` 세션 폐기 + 같은 이름·Path로 쿠키 삭제 | — |
| `POST /api/auth/me` | 필요 | `{}` | `{user, menus, permissions}` | 401 |

입력 규칙 (가입·관리자 등록 공통)

| 필드 | 규칙 |
|---|---|
| login_id | trim 후 `^[a-z0-9_]{4,30}$` |
| display_name | trim 후 1~50자 |
| email | trim·소문자화 후 이메일 형식, 254자 이하. 대소문자 무시 중복 검사 |
| phone | 선택. 공백·하이픈 제거 후 `^\d{10,11}$`. 빈 값 → null |
| password | 12~128자(공백 포함 그대로, 조합 강제 없음) |
| password_confirm | password와 일치 → 아니면 400 `PASSWORD_MISMATCH`, field `password_confirm` |

`user` 객체: `{id, login_id, display_name, email, phone, role:{code,name,level}, is_active, signup_source, created_at}` (비밀번호 미포함)

`menus`: 접근 가능한 활성 메뉴 `[{code, area, name, path, sort_order}]`(sort_order 순)
`permissions`: `{ "<menu_code>": ["ACCESS","VIEW",...] }`

## 2. 내 정보 `/api/me`

| 경로 | 요청 | 응답 | 오류 |
|---|---|---|---|
| `POST /api/me/detail` | `{}` | `user` | 401 |
| `POST /api/me/update` | `{display_name, email, phone?}` (그 외 필드는 무시하지 않고 400 `VALIDATION_ERROR`) | 갱신된 `user` | 400, 409 `DUPLICATE_EMAIL`(본인 기존 주소 제외) |
| `POST /api/me/password` | `{current_password, new_password, new_password_confirm}` | `{ok:true}` | 400 `WRONG_PASSWORD`(field current_password), 400 `PASSWORD_MISMATCH` |

다른 회원 정보 조회·수정 경로는 사용자 API에 없습니다(본인 식별은 세션). 관리자 API로 다른 회원에 접근하려면 `members` 권한이 필요합니다.

## 3. 사용자 분석 (메뉴 `dashboard`, `stations`, `favorites`, `my_requests`, `faq`)

### `POST /api/periods/list` · `dashboard:VIEW` 또는 `stations:VIEW`
요청 `{}` → `{has_any_result, items:[{period_start, period_end, uploaded_at, file_name}]}` (현재 결과 기간, 최신 순)

### `POST /api/regions/list` · `stations:VIEW`
요청 `{period_start}` → `{items:[{region_id, region_name, station_count}]}`

### `POST /api/dashboard/summary` · `dashboard:VIEW`
요청
```json
{ "period_start":"2026-06-01 07:00:00", "region_id":null, "station_id":null, "candidate_only":false, "ranking_limit":10 }
```
응답
```json
{
  "meta": {...},
  "kpi": { "net_outflow_count": 1306, "checkout_count": 25000, "return_count": 23694 },
  "hourly": [ {"hour_start":"2026-06-01 07:00:00","checkout_count":8661,"return_count":6799,"net_outflow_count":1862}, ... ],
  "ranking": [ {"rank":1,"station_id":"01167","station_name":"…","region_id":"강서구","region_name":"강서구","capacity":15,"checkout_count":61,"return_count":9,"net_outflow_count":52,"is_candidate":true}, ... ],
  "candidate_threshold": 10
}
```
- `hourly`는 기간 안의 07·08·09시 행(집계 행이 없으면 0으로 채우지 않고 결과가 있는 시간대만, 필터 결과 0행이면 빈 배열).
- `ranking`은 대여소별 순유출 합계 내림차순, 동률이면 `station_id` 오름차순. `candidate_only=true`면 합계 ≥ +10만.

### `POST /api/dashboard/compare` · `dashboard:VIEW`
같은 그룹·같은 지표(순유출)로 길이가 같은 두 구간을 비교합니다.
요청 `{ "base_start":"2026-06-01 07:00:00", "compare_start":"2026-06-01 08:00:00", "hours":1, "region_id":null, "station_id":null }` (`hours` 1~3)
- 각 구간 [start, start+hours)를 포함하는 현재 결과 범위를 찾아 `hour_start`로 골라 합산합니다.
응답
```json
{ "metric":"net_outflow_count", "unit":"건", "hours":1,
  "base": {"start":"2026-06-01 07:00:00","end":"2026-06-01 08:00:00","value":1862,"available":true},
  "compare": {"start":"2026-06-01 08:00:00","end":"2026-06-01 09:00:00","value":-283,"available":true},
  "diff": -2145, "uploaded_at":"…" }
```
한쪽 결과가 없으면 `available:false`, `value:null`, `diff:null`(화면 “비교 기간 데이터 없음”).

### `POST /api/stations/list` · `stations:VIEW`
요청
```json
{ "period_start":"2026-06-01 07:00:00", "region_id":null, "station_id":null, "q":"마곡",
  "candidate_only":false, "sort":"net_outflow_count", "order":"desc", "page":1, "size":20 }
```
- `sort`: `net_outflow_count` `checkout_count` `return_count` `capacity` `station_id` `station_name`. 동률은 `station_id` 오름차순.
- `q`: 대여소 ID 또는 이름 부분 일치.
- 전체 필터·정렬 후 페이지를 나눕니다.

응답 `{meta, total, page, size, items:[ranking 항목과 같은 구조(rank 제외)]}`

### `POST /api/stations/detail` · `stations:VIEW`
요청 `{period_start, station_id}` → 
```json
{ "meta":{...}, "found":true,
  "station":{"station_id":"01167","station_name":"…","region_id":"…","region_name":"…","capacity":15},
  "totals":{"checkout_count":61,"return_count":9,"net_outflow_count":52},
  "hourly":[{hour_start, checkout_count, return_count, net_outflow_count}],
  "is_candidate":true,
  "candidate_reason":"선택 기간 순유출 합계 +52건이 기준 +10건 이상입니다.",
  "is_favorite":false,
  "my_requests":[ 요청 항목 ] }
```
집계 행이 없으면 `found:false`(이름·용량을 추정하지 않음).

### 관심 대여소 · `favorites`
| 경로 | 권한 | 요청 | 응답 |
|---|---|---|---|
| `POST /api/favorites/list` | VIEW | `{period_start}` | `{meta, items:[{station_id, station_name, region_name, capacity, checkout_count, return_count, net_outflow_count, found}]}` (선택 기간 결과에 없으면 found=false, 수치 null) |
| `POST /api/favorites/add` | CREATE | `{station_id}` | `{ok:true}` (이미 있으면 그대로 성공) |
| `POST /api/favorites/remove` | UPDATE | `{station_id}` | `{ok:true}` |

### 조회 조건 저장 · `stations`
| 경로 | 권한 | 요청 | 응답 |
|---|---|---|---|
| `POST /api/saved-filters/list` | VIEW | `{}` | `{items:[{id, name, filter, created_at}]}` (본인 것만) |
| `POST /api/saved-filters/save` | VIEW | `{name, filter}` | `{id}` (같은 이름이면 덮어씀) |
| `POST /api/saved-filters/delete` | VIEW | `{id}` | `{ok:true}` (타인 것 404) |

### 점검 요청 (사용자) · `my_requests`, `stations`
| 경로 | 권한 | 요청 | 응답 | 오류 |
|---|---|---|---|---|
| `POST /api/inspections/create` | `stations:VIEW` + `my_requests:CREATE` | `{station_id, period_start, reason}` | 요청 항목 | 400 `REASON_REQUIRED`(field reason), 404 기간 결과에 대여소 없음 |
| `POST /api/inspections/my-list` | `my_requests:VIEW` | `{status?, page, size}` | `{total, items}` 본인 요청만 | |
| `POST /api/inspections/my-detail` | `my_requests:VIEW` | `{id}` | 요청 항목 + `logs` | 403 `FORBIDDEN`(타인 요청) |

요청 항목: `{id, station_id, station_name, period_start, period_end, net_outflow_count, reason, status, status_name, relocation_qty, result_note, handled_by_name, handled_at, version, created_at, requester:{id, login_id, display_name}}`

### FAQ 챗봇 (규칙 기반, LLM 미사용) · `faq:VIEW`
| 경로 | 요청 | 응답 |
|---|---|---|
| `POST /api/faq/questions` | `{}` | `{items:[{intent, question}]}` 지원 질문 목록 |
| `POST /api/faq/ask` | `{message, intent?, filters:{period_start, region_id, station_id}}` | `{intent, answer, matched, supported_questions?, data?}` |

키워드 규칙으로 의도를 찾고, 수치 질문(출근 시간 대여 건수, 순유출, 후보 수, 순유출 1위)은 현재 결과·현재 필터로 조회해 단위와 기준 기간을 답에 넣습니다. 매칭 실패 시 `matched:false`와 지원 질문 목록. 결과 없음·조회 실패는 각각 안내하고 추정 수치를 만들지 않습니다.

---

## 4. 관리자 · 회원 관리 (메뉴 `members`)

| 경로 | 권한 | 요청 | 응답 | 오류 |
|---|---|---|---|---|
| `POST /api/admin/members/list` | VIEW | `{q?, role_code?, is_active?, page, size}` q=아이디·표시 이름 부분 일치 | `{total, items:[user]}` | |
| `POST /api/admin/members/detail` | VIEW | `{id}` | `user` + `logs`(최근 등록·상태 변경 기록) | 404 |
| `POST /api/admin/members/create` | CREATE + 위임 범위(USER) | 가입과 같은 필드 | `user` (USER, signup_source=ADMIN) | 400, 409 |
| `POST /api/admin/members/update` | UPDATE + 대상 역할이 하위 + 위임 | `{id, display_name, email, phone?}` | `user` | 403 `SCOPE_FORBIDDEN`, 409 |
| `POST /api/admin/members/status` | UPDATE + 하위 + 위임 | `{id, is_active}` | `user` (비활성화 시 대상 세션 전부 폐기) | 403, 409 `LAST_SUPER_ADMIN` |
| `POST /api/admin/members/role` | `permissions:UPDATE` + 하위 | `{id, role_code}` 새 역할도 행위자보다 하위 | `user` | 403, 409 `LAST_SUPER_ADMIN` |

위임 범위: 최고관리자는 제한 없음. 그 밖의 관리자는 대상 회원 역할이 자신보다 하위이고 `delegations`에 (본인, 대상 역할, `members`, FUNCTION, 해당 기능 또는 NULL, 유효)가 있어야 합니다.
마지막 활성 최고관리자의 비활성화·역할 변경은 같은 트랜잭션에서 최고관리자 행을 잠그고 활성 인원을 확인해 409로 막습니다.

## 5. 관리자 · 권한·메뉴 관리 (메뉴 `permissions`)

| 경로 | 권한 | 요청 | 응답 |
|---|---|---|---|
| `POST /api/admin/roles/list` | VIEW | `{}` | `{items:[{id, code, name, level, manageable}]}` manageable=행위자가 관리 가능한 역할 |
| `POST /api/admin/permissions/matrix` | VIEW | `{role_code}` | `{role, actions:[...], rows:[{menu:{id,code,name,area,is_active}, grants:{ACCESS:true,...}, editable:{ACCESS:true,...}}]}` |
| `POST /api/admin/permissions/set` | UPDATE | `{role_code, menu_code, action, granted}` | `{ok:true}` 이력 기록. 다음 요청부터 적용 |
| `POST /api/admin/menus/list` | VIEW | `{}` | `{items:[menu]}` |
| `POST /api/admin/menus/update` | UPDATE (최고관리자만) | `{menu_code, name?, sort_order?, is_active?}` | `menu` |
| `POST /api/admin/delegations/list` | VIEW | `{delegate_user_id?}` | `{items:[{id, delegate:{id,login_id,display_name,role}, target_role, menu, scope_type, action, is_active, created_by, created_at}]}` |
| `POST /api/admin/delegations/create` | UPDATE | `{delegate_user_id, target_role_code, menu_code, scope_type, action?}` | delegation |
| `POST /api/admin/delegations/deactivate` | UPDATE | `{id}` | `{ok:true}` |
| `POST /api/admin/permission-logs/list` | VIEW | `{log_type?, role_code?, page, size}` | `{total, items:[{id, actor, log_type, target_role, menu, action, change_type, detail, created_at}]}` |

변경 규칙
- 대상 역할은 행위자보다 하위여야 합니다(최고관리자 → 중간·일반·사용자, 중간 → 일반·사용자, 일반 → 사용자). 동급·상위는 403 `SCOPE_FORBIDDEN`.
- 최고관리자가 아니면 `delegations`에 (본인, 대상 역할, 메뉴, scope)가 있어야 합니다. `ACCESS` 변경은 scope `MENU`, 기능 변경은 scope `FUNCTION`(action 일치 또는 NULL).
- 위임 생성: 위임받는 관리자의 역할은 행위자보다 하위, 대상 역할은 위임받는 관리자보다 하위. 최고관리자가 아니면 행위자 자신이 같은 범위를 위임받아 있어야 합니다.
- 메뉴 설정(이름·순서·활성) 변경은 최고관리자 전용입니다.

## 6. 관리자 · 전처리 결과 관리 (메뉴 `results`)

| 경로 | 권한 | 요청 | 응답 |
|---|---|---|---|
| `POST /api/admin/results/options` | VIEW | `{}` | `{result_types:[{code:"station_hourly", name:"대여소·시간대 집계", pins:["station_hourly"]}]}` |
| `POST /api/admin/results/preview` | APPLY | multipart `file`, `result_type`, `pin_name` | 아래 |
| `POST /api/admin/results/apply` | APPLY | `{upload_id}` | `{status:"APPLIED"|"SAME_CONTENT"|"STALE", message, current}` |
| `POST /api/admin/results/current` | VIEW | `{result_type?}` | `{items:[{result_type, pin_name, period_start, period_end, file_name, uploaded_at, row_count, upload_id}]}` 현재 파일만 |
| `POST /api/admin/results/rows` | VIEW | `{period_start, region_id?, station_id?, q?, hour_start?, sort?, order?, page, size}` | `{meta, total, items:[{region_id, region_name, station_id, station_name, hour_start, checkout_count, return_count, net_outflow_count, capacity}]}` |
| `POST /api/admin/results/errors-csv` | DOWNLOAD | `{upload_id}` | `text/csv; charset=utf-8` (BOM) `row_no,field,code,message` |

미리보기 응답 200
```json
{ "upload_id": 12, "status":"PREVIEWED", "file_name":"station_hourly.xlsx", "uploaded_at":"…",
  "period_start":"2026-06-01 07:00:00", "period_end":"2026-06-01 10:00:00",
  "total_rows": 6998, "head":[ 처음 10행 ], "errors":[], "can_apply": true,
  "same_as_current": false }
```
- 파일 수준 오류는 400: `FILE_TYPE`(xlsx 아님), `FILE_READ_ERROR`(깨진 파일), `NO_RESULT_SHEET`, `HEADER_MISMATCH`(field `header`), `NO_DATA_ROWS`(field `file`), `PERIOD_MIXED`/`INVALID_DATETIME`(row + field `period_start`|`period_end`). 업로드 기록은 `INVALID`로 남고 현재 결과는 그대로.
- 행 오류(숫자형 ID, 기준 미연결 대여소, 잘못된 숫자·시각, 필수 공백, 결과 키 중복, 순유출 ≠ 대여−반납, 기간 밖 hour_start)는 200 + `errors`, `can_apply:false`, status `INVALID`.
- 숫자형 ID 오류 메시지: “대여소 ID가 숫자로 저장되었습니다. CSV를 텍스트로 다시 가져오세요.”
- 미리보기는 활성 결과를 바꾸지 않습니다.

반영 처리(같은 범위 직렬화, 한 트랜잭션)
1. 파일을 다시 검증(실패 시 400 `VALIDATION_FAILED`).
2. `result_current` 범위 행을 잠그고 현재 업로드의 (uploaded_at, id)가 이 업로드보다 최신이면 `STALE`(현재 결과 유지, 임시 파일 삭제).
3. 내용 해시가 같으면 집계 행 재사용, `current_upload_id`만 교체 → `SAME_CONTENT`(“이미 반영됨”).
4. 다르면 범위 행 삭제 → 새 행 일괄 저장 → 현재 정보 갱신 → `APPLIED`. 중간 실패 시 롤백.
5. 커밋 후 이전 현재 업로드의 Excel 파일 삭제(`file_deleted_at`), 실패 시 기록만 남기고 다음 반영 때 재시도.

## 7. 관리자 · 별도 데이터 관리 (메뉴 `raw_data`, DB `bike_raw`)

| 경로 | 권한 | 요청 | 응답 |
|---|---|---|---|
| `POST /api/admin/raw/files` | VIEW | `{}` | `{items:[{file_kind, file_name, row_count, error_count, loaded_at, date_field, filters:[{field, label, type:"exact"|"partial"|"range"}]}]}` |
| `POST /api/admin/raw/query` | VIEW | 아래 | `{file_kind, total, page, size, columns:[...], items:[{row_no, ...CSV 헤더 값}]}` |

질의 요청
```json
{ "file_kind":"checkouts", "date_field":"event_at",
  "date_from":"2026-06-01 07:00:00", "date_to":"2026-06-01 08:00:00",
  "filters": { "station_id":"01167", "event_type":"CHECKOUT", "event_id":null },
  "page":1, "size":50 }
```

| 파일 | 날짜 필드 | 헤더 조건 |
|---|---|---|
| `stations` (master.csv) | `loaded_at`(적재일) | station_id·region_id 일치, station_name·region_name 부분 일치, capacity·latitude·longitude 범위(`{"min":..,"max":..}`) |
| `checkouts` | `event_at` 또는 `updated_at` | event_id·station_id·event_type 일치 |
| `returns` | `event_at` 또는 `updated_at` | event_id·station_id·event_type 일치 |

날짜 범위는 시작 이상·종료 미만, 헤더 조건과 함께 적용합니다. 정렬은 `row_no` 오름차순.

## 8. 관리자 · 조치 요청 관리 (메뉴 `inspections`)

| 경로 | 권한 | 요청 | 응답 | 오류 |
|---|---|---|---|---|
| `POST /api/admin/inspections/list` | VIEW | `{status?, station_id?, q?, page, size}` | `{total, items}` | |
| `POST /api/admin/inspections/detail` | VIEW | `{id}` | 요청 항목 + `logs` + `allowed_transitions` | 404 |
| `POST /api/admin/inspections/transition` | UPDATE | `{id, version, to_status, reason?, relocation_qty?}` | 요청 항목 | 400 `REASON_REQUIRED`(DONE·ON_HOLD), 409 `VERSION_CONFLICT`/`INVALID_TRANSITION` + `current` |

상태 전환: `RECEIVED → REVIEWING`, `REVIEWING → DONE | ON_HOLD`, `ON_HOLD → REVIEWING`. `UPDATE … WHERE id=? AND version=?` 성공 시 version+1, 처리자·시각·사유를 요청과 이력에 기록합니다. 요청 상태 변경은 집계에 영향을 주지 않습니다.

---

## 9. 시드·운영 명령 (서버 콘솔)

| 명령 | 내용 |
|---|---|
| `python -m app.cli seed` | 역할·메뉴·기본 권한 시드(멱등) |
| `python -m app.cli create-superadmin` | 환경 변수 `SUPERADMIN_LOGIN_ID`, `SUPERADMIN_PASSWORD`, `SUPERADMIN_EMAIL` 또는 콘솔 입력. 같은 아이디가 있으면 생성·덮어쓰기 없이 종료 |
| `python -m app.cli load-raw --dir ../data/sample` | 원본 CSV를 `bike_raw`에 적재(같은 sha256 파일은 건너뜀) |

## 부록 · 구현 메모 (2026-12-03)

| 항목 | 구현 |
| --- | --- |
| 이미 처리된 업로드(APPLIED·SAME_CONTENT·STALE) 재반영 | 409 `INVALID_TRANSITION`. 반영 가능한 상태는 PREVIEWED·FAILED |
| 반영 시 재검증 결과가 미리보기와 다름 | 400 `VALIDATION_FAILED`, `errors[].code = FILE_CHANGED` |
| INVALID·STALE 업로드 파일 | 즉시 삭제(`file_deleted_at` 기록) |
| 요청 검증 400 | `{code, message, field, errors:[{code, field, message}]}` |
| 로그인·`/me`의 `menus` | USER·ADMIN 두 영역 모두 포함, 프런트가 `area`로 구분 |
| `dashboard/summary` | 집계 행 0개면 `kpi` 값이 null('데이터 없음'과 0 구분) |
| `faq/ask` | `status`: OK / NO_RESULT / NO_DATA / ERROR / UNMATCHED |
| 없는 경로 / GET 요청 | 404 `NOT_FOUND` / 405 `METHOD_NOT_ALLOWED` |
| 200 응답 스키마 | 날짜를 `YYYY-MM-DD HH:mm:ss`로 맞추려고 dict로 반환하므로 `/docs`의 200 스키마는 비어 있음. 요청 스키마와 오류 응답은 OpenAPI에 반영 |
