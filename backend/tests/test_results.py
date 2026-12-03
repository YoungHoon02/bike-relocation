import os
from datetime import datetime

from sqlalchemy import func, select

from app.config import get_settings
from app.models.app import ResultCurrent, ResultUpload, StationHourlyRow
from app.services.raw_loader import FILE_SPECS, load_file
from helpers import HEADER, PERIOD_START, make_xlsx, result_rows, upload, upload_and_apply

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data", "sample")


def _row_count(db):
    db.rollback()
    return db.scalar(select(func.count(StationHourlyRow.id)))


def test_preview_then_apply(superadmin, db):
    content = make_xlsx(result_rows())
    preview = upload(superadmin, content)
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["status"] == "PREVIEWED" and body["can_apply"] is True and body["errors"] == []
    assert (body["period_start"], body["period_end"], body["total_rows"]) == ("2026-06-01 07:00:00", "2026-06-01 10:00:00", 9)
    assert body["head"][0]["station_id"] == "01167" and len(body["head"]) == 9
    assert _row_count(db) == 0, "미리보기는 현재 결과를 바꾸지 않는다"

    resp = superadmin.post("/api/admin/results/apply", json={"upload_id": body["upload_id"]})
    assert resp.status_code == 200
    assert resp.json()["status"] == "APPLIED" and resp.json()["current"]["row_count"] == 9
    assert _row_count(db) == 9
    current = superadmin.post("/api/admin/results/current", json={}).json()["items"]
    assert len(current) == 1 and current[0]["upload_id"] == body["upload_id"]
    rows = superadmin.post("/api/admin/results/rows", json={"period_start": "2026-06-01 07:00:00", "station_id": "01167"}).json()
    assert rows["total"] == 3 and rows["items"][0]["station_id"] == "01167"


def test_same_content_reapply_reuses_rows(superadmin, db):
    first = upload_and_apply(superadmin, make_xlsx(result_rows()))
    first_id = first["current"]["upload_id"]
    ids_before = set(db.scalars(select(StationHourlyRow.id)))
    shuffled = list(reversed(result_rows()))
    preview = upload(superadmin, make_xlsx(shuffled), "renamed.xlsx").json()
    assert preview["same_as_current"] is True
    resp = superadmin.post("/api/admin/results/apply", json={"upload_id": preview["upload_id"]}).json()
    assert resp["status"] == "SAME_CONTENT" and resp["message"] == "이미 반영됨"
    assert resp["current"]["file_name"] == "renamed.xlsx" and resp["current"]["upload_id"] == preview["upload_id"]
    db.rollback()
    assert set(db.scalars(select(StationHourlyRow.id))) == ids_before
    old = db.get(ResultUpload, first_id)
    assert old.file_deleted_at is not None and old.stored_path is None
    assert not (get_settings().upload_path / f"{first_id}.xlsx").exists()
    assert (get_settings().upload_path / f"{preview['upload_id']}.xlsx").exists()


def test_changed_content_replaces_scope_rows(superadmin, db):
    upload_and_apply(superadmin, make_xlsx(result_rows()))
    resp = upload_and_apply(superadmin, make_xlsx(result_rows(stations=(("01167", "마곡역", 1, 1),))))
    assert resp["status"] == "APPLIED"
    assert _row_count(db) == 3


def test_numeric_station_id_is_row_error_and_apply_refused(superadmin, db):
    upload_and_apply(superadmin, make_xlsx(result_rows()))
    rows = result_rows(stations=(("01167", "마곡역", 61, 9), ("00102", "망원역", 5, 7)))
    rows[0][4] = 1167
    body = upload(superadmin, make_xlsx(rows)).json()
    assert body["status"] == "INVALID" and body["can_apply"] is False
    assert body["errors"][0] == {"row": 2, "field": "station_id", "code": "NUMERIC_ID", "message": "대여소 ID가 숫자로 저장되었습니다. CSV를 텍스트로 다시 가져오세요."}
    resp = superadmin.post("/api/admin/results/apply", json={"upload_id": body["upload_id"]})
    assert resp.status_code == 400 and resp.json()["code"] == "VALIDATION_FAILED" and resp.json()["errors"][0]["field"] == "station_id"
    assert _row_count(db) == 9

    csv_resp = superadmin.post("/api/admin/results/errors-csv", json={"upload_id": body["upload_id"]})
    assert csv_resp.status_code == 200 and csv_resp.headers["content-type"].startswith("text/csv")
    assert csv_resp.content.startswith(b"\xef\xbb\xbf")
    lines = csv_resp.content.decode("utf-8-sig").splitlines()
    assert lines[0] == "row_no,field,code,message" and lines[1].startswith("2,station_id,NUMERIC_ID,")


def test_row_level_rules(superadmin):
    rows = result_rows()
    rows[1][9] = 999
    rows[2][6] = "2026-06-01 11:00:00"
    rows[3][6] = rows[4][6]
    rows[5][10] = 0
    body = upload(superadmin, make_xlsx(rows)).json()
    codes = {(e["row"], e["code"]) for e in body["errors"]}
    assert {(3, "NET_MISMATCH"), (4, "OUT_OF_PERIOD"), (6, "DUPLICATE_KEY"), (7, "INVALID_NUMBER")} <= codes


def test_mixed_period_is_400(superadmin, db):
    rows = result_rows()
    rows[4][0] = "2026-06-01 08:00:00"
    resp = upload(superadmin, make_xlsx(rows))
    assert resp.status_code == 400
    assert resp.json()["code"] == "PERIOD_MIXED" and resp.json()["row"] == 6 and resp.json()["field"] == "period_start"
    db.rollback()
    assert db.get(ResultUpload, resp.json()["upload_id"]).status == "INVALID"


def test_file_level_errors(superadmin):
    rows = result_rows()
    rows[0][1] = "2026-06-01T10:00:00"
    resp = upload(superadmin, make_xlsx(rows))
    assert resp.status_code == 400 and resp.json()["code"] == "INVALID_DATETIME" and resp.json()["field"] == "period_end" and resp.json()["row"] == 2
    assert upload(superadmin, make_xlsx([])).json()["field"] == "file"
    assert upload(superadmin, make_xlsx([])).json()["code"] == "NO_DATA_ROWS"
    assert upload(superadmin, make_xlsx(result_rows(), header=HEADER[::-1])).json()["code"] == "HEADER_MISMATCH"
    assert upload(superadmin, make_xlsx(result_rows(), sheet="Sheet1")).json()["code"] == "NO_RESULT_SHEET"
    assert upload(superadmin, b"not a zip", "broken.xlsx").json()["code"] == "FILE_READ_ERROR"
    assert upload(superadmin, b"a,b", "result.csv").json()["code"] == "FILE_TYPE"


def test_datetime_cells_are_accepted(superadmin):
    rows = result_rows()
    for row in rows:
        row[0], row[1], row[6] = datetime.strptime(row[0], "%Y-%m-%d %H:%M:%S"), datetime.strptime(row[1], "%Y-%m-%d %H:%M:%S"), datetime.strptime(row[6], "%Y-%m-%d %H:%M:%S")
    body = upload(superadmin, make_xlsx(rows)).json()
    assert body["can_apply"] is True and body["period_start"] == "2026-06-01 07:00:00"


def test_failed_apply_keeps_previous_current(superadmin, db):
    first = upload_and_apply(superadmin, make_xlsx(result_rows()))
    preview = upload(superadmin, make_xlsx(result_rows(stations=(("01167", "마곡역", 1, 1),)))).json()
    path = get_settings().upload_path / f"{preview['upload_id']}.xlsx"
    path.write_bytes(b"corrupted after preview")
    resp = superadmin.post("/api/admin/results/apply", json={"upload_id": preview["upload_id"]})
    assert resp.status_code == 400 and resp.json()["code"] == "VALIDATION_FAILED"
    db.rollback()
    current = db.scalar(select(ResultCurrent))
    assert current.current_upload_id == first["current"]["upload_id"] and _row_count(db) == 9


def test_stale_upload_does_not_replace_newer(superadmin, db):
    older = upload(superadmin, make_xlsx(result_rows())).json()
    newer = upload(superadmin, make_xlsx(result_rows(stations=(("01167", "마곡역", 1, 1),)))).json()
    assert superadmin.post("/api/admin/results/apply", json={"upload_id": newer["upload_id"]}).json()["status"] == "APPLIED"
    resp = superadmin.post("/api/admin/results/apply", json={"upload_id": older["upload_id"]}).json()
    assert resp["status"] == "STALE" and resp["current"]["upload_id"] == newer["upload_id"]
    assert _row_count(db) == 3


def test_unknown_station_when_raw_loaded(superadmin, raw_db):
    spec = next(s for s in FILE_SPECS if s.kind == "stations")
    load_file(raw_db, __import__("pathlib").Path(DATA_DIR) / spec.file_name, spec)
    rows = result_rows(stations=(("01167", "마곡역", 61, 9), ("99999", "없는 대여소", 1, 0)))
    body = upload(superadmin, make_xlsx(rows)).json()
    unknown = [e for e in body["errors"] if e["code"] == "UNKNOWN_STATION"]
    assert len(unknown) == 3 and unknown[0]["message"] == "기준 대여소 목록에 없는 ID입니다."


def test_results_permissions(make_user, login):
    make_user("admin1", "ADMIN")
    admin = login("admin1", "ADMIN")
    assert admin.post("/api/admin/results/current", json={}).status_code == 200
    resp = upload(admin, make_xlsx(result_rows()))
    assert resp.status_code == 403 and resp.json()["code"] == "ACTION_FORBIDDEN"
    assert PERIOD_START.hour == 7
