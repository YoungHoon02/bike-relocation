# 공공자전거 대여소 재배치

출근 시간(2026-06-01 07:00~10:00, KST)에 자전거가 빠르게 빠져나가는 대여소를 찾아 재배치 점검 순서를 정하는 웹앱입니다.

- GitHub 저장소: https://github.com/YoungHoon02/bike-relocation

SYNCBOX에서 정제·집계한 `station_hourly` 결과를 Excel로 반영해 대시보드·목록·상세에 표시하고, 원본 CSV는 별도 DB에 그대로 적재해 조회합니다.

| 구성 | 기술 | 주소 |
| --- | --- | --- |
| 사용자 화면 | React + TypeScript + Vite | http://localhost:5173 |
| 관리자 화면 | 같은 Vite 앱의 별도 페이지 | http://localhost:5173/admin/ |
| API 서버 | FastAPI (Python 3.12) | http://localhost:8000 (문서 http://localhost:8000/docs) |
| DB | 로컬 MariaDB 10.11 · `bike_app`(앱 데이터) + `bike_raw`(원본 CSV) | localhost:3306 |

## 폴더 구성

```
backend/     FastAPI 소스, Alembic 마이그레이션(alembic=bike_app, alembic_raw=bike_raw), pytest
frontend/    React 소스 (index.html = 사용자, admin/index.html = 관리자)
data/sample/ 실습 원본 CSV 4개 (master, events_checkout, events_return, events_update)
syncbox/     SYNCBOX 업로드 파일, 결과 CSV·Excel(output/), Pin·REPORT 캡처(capture/)
tools/       csv_to_xlsx.py (SYNCBOX CSV → 업로드용 Excel 변환)
docs/        요구사항 정의서, API 명세서, 테이블 정의서, 아키텍처 구성도, 질문지, 화면 캡처
```

## 1. 준비물

- Python 3.12 이상, [uv](https://docs.astral.sh/uv/) (uv가 없으면 `pip install -r backend/requirements.txt`)
- Node.js 20 이상
- MariaDB 10 이상 (개발·검증은 10.11.20 LTS 포터블 버전)

## 2. 로컬 MariaDB 설정

DB 두 개와 앱 전용 계정을 만듭니다. 원본 DB(`bike_raw`)는 적재 후 수정하지 않습니다.

```sql
CREATE DATABASE bike_app CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE bike_raw CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE bike_app_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;  -- pytest용
CREATE DATABASE bike_raw_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;  -- pytest용
CREATE USER 'bike_app'@'localhost' IDENTIFIED BY '<앱 DB 비밀번호>';
GRANT ALL PRIVILEGES ON bike_app.* TO 'bike_app'@'localhost';
GRANT ALL PRIVILEGES ON bike_raw.* TO 'bike_app'@'localhost';
GRANT ALL PRIVILEGES ON bike_app_test.* TO 'bike_app'@'localhost';
GRANT ALL PRIVILEGES ON bike_raw_test.* TO 'bike_app'@'localhost';
```

## 3. 환경 변수 (`backend/.env`)

저장소에는 `.env`를 넣지 않습니다. `backend/.env`를 직접 만들거나 같은 이름의 환경 변수를 셸에서 지정합니다.

```dotenv
APP_DB_URL=mysql+pymysql://bike_app:<비밀번호>@localhost:3306/bike_app?charset=utf8mb4
RAW_DB_URL=mysql+pymysql://bike_app:<비밀번호>@localhost:3306/bike_raw?charset=utf8mb4
TEST_APP_DB_URL=mysql+pymysql://bike_app:<비밀번호>@localhost:3306/bike_app_test?charset=utf8mb4
TEST_RAW_DB_URL=mysql+pymysql://bike_app:<비밀번호>@localhost:3306/bike_raw_test?charset=utf8mb4
FRONTEND_ORIGIN=http://localhost:5173
COOKIE_SECURE=false
UPLOAD_DIR=storage/uploads
SUPERADMIN_LOGIN_ID=superadmin
SUPERADMIN_EMAIL=superadmin@example.com
SUPERADMIN_PASSWORD=<12자 이상 초기 비밀번호>
```

프런트엔드는 `VITE_API_BASE`(기본값 `http://localhost:8000`)로 API 주소를 바꿀 수 있습니다.

## 4. FastAPI 설치·실행

```bash
cd backend
uv sync
uv run alembic upgrade head               # bike_app 테이블
uv run alembic --name raw upgrade head    # bike_raw 테이블
uv run python -m app.cli seed             # 역할 4개, 메뉴 10개, 기본 권한
uv run python -m app.cli create-superadmin   # 최초 최고관리자 (SUPERADMIN_* 값 사용, 없으면 입력 요청)
uv run python -m app.cli load-raw --dir ../data/sample   # 원본 CSV 4개 → bike_raw
uv run python -m uvicorn main:app --host localhost --port 8000
```

- 모든 명령은 다시 실행해도 기존 데이터를 바꾸지 않습니다(없는 행만 추가, 같은 파일은 다시 적재하지 않음).
- 원본 적재 결과: `raw_stations` 2,789행, `raw_bike_checkouts` 25,000행, `raw_bike_returns` 25,000행, `raw_bike_updates` 2행, 오류 0행.
- 테스트: `uv run pytest -q` (DB 이름에 `test`가 없으면 실행하지 않습니다).

## 5. 프런트엔드 설치·실행

```bash
cd frontend
npm install
npm run dev -- --host localhost --port 5173 --strictPort
```

- 사용자: http://localhost:5173 (회원가입 → 대시보드)
- 관리자: http://localhost:5173/admin/ (관리자 메뉴 권한이 있는 계정만 로그인)

## 6. SYNCBOX 결과 반영 순서

1. SYNCBOX PROJECT의 `station_hourly` Pin을 CSV로 내보냅니다 → `syncbox/output/station_hourly.csv`
2. Excel로 변환합니다(ID·날짜를 텍스트로 보존, 시트 이름 `result`).
   ```bash
   uv run --project backend python tools/csv_to_xlsx.py syncbox/output/station_hourly.csv syncbox/output/station_hourly.xlsx
   ```
3. 관리자 → **전처리 결과 관리**에서 파일을 선택해 **미리보기**로 검증한 뒤 **반영**합니다.
4. 정정 실습: `events_update.csv`를 Append한 v2 결과(`station_hourly_v2_update.xlsx`)를 같은 방법으로 반영하면 같은 기간 결과만 교체됩니다.

SYNCBOX 처리 단계와 검증값은 [docs/SYNCBOX_처리_기록.md](docs/SYNCBOX_처리_기록.md)에 있습니다.

## 7. 제출물

| 제출물 | 위치 |
| --- | --- |
| 소스 | `backend/`, `frontend/`, `tools/` (DB 마이그레이션: `backend/alembic*/versions`) |
| SYNCBOX 결과 CSV | `syncbox/output/station_hourly.csv` (정정본 `station_hourly_v2_update.csv`) |
| Pin·REPORT 캡처 | `syncbox/capture/` |
| 요구사항 정의서 | [docs/요구사항_정의서.md](docs/요구사항_정의서.md) |
| API 명세서 | [docs/API_명세서.md](docs/API_명세서.md) |
| 테이블 정의서 | [docs/테이블_정의서.md](docs/테이블_정의서.md) |
| 아키텍처 구성도 | [docs/아키텍처_구성도.md](docs/아키텍처_구성도.md) |
| 고객 확인 질문지 | [docs/질문지.md](docs/질문지.md) |
| 웹앱 화면 캡처 | `docs/screens/` |

## 8. 이번 구현에서 요구사항과 다르게 정한 점

고객과 합의한 범위입니다. 자세한 내용은 질문지에 있습니다.

- 회원 비밀번호는 이번 버전에서 해시하지 않고 저장합니다(요구사항은 Argon2id). 세션 토큰은 SHA-256 해시만 DB에 저장합니다.
- 액세스·리프레시 토큰을 나누지 않고 세션 토큰 하나(HttpOnly 쿠키, 8시간)로 처리합니다.
- CSRF 토큰 검사는 이번 범위에서 제외했습니다. 쿠키는 `SameSite=Lax`, CORS는 `http://localhost:5173`만 허용합니다.
- 조회 API도 모두 `POST`입니다.
- 지도는 사용하지 않습니다.
