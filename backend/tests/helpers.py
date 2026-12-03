import io
from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from openpyxl import Workbook

from app.services.results import HEADER

PASSWORD = "correct-horse-battery"
PERIOD_START = datetime(2026, 6, 1, 7, 0, 0)
P = "2026-06-01 07:00:00"


def result_rows(period_start: datetime = PERIOD_START, stations=(("01167", "마곡역", 61, 9), ("00102", "망원역 1번출구 앞", 5, 7), ("03756", "강남역", 12, 1))):
    rows = []
    for station_id, name, checkout, ret in stations:
        for h in range(3):
            c, r = checkout + h, ret
            rows.append(
                [
                    period_start.strftime("%Y-%m-%d %H:%M:%S"),
                    (period_start + timedelta(hours=3)).strftime("%Y-%m-%d %H:%M:%S"),
                    "강서구",
                    "강서구",
                    station_id,
                    name,
                    (period_start + timedelta(hours=h)).strftime("%Y-%m-%d %H:%M:%S"),
                    c,
                    r,
                    c - r,
                    15,
                ]
            )
    return rows


def make_xlsx(rows, header=None, sheet="result") -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet
    ws.append(header or HEADER)
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def upload(client: TestClient, content: bytes, name: str = "station_hourly.xlsx"):
    return client.post(
        "/api/admin/results/preview",
        files={"file": (name, content, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"result_type": "station_hourly", "pin_name": "station_hourly"},
    )


def upload_and_apply(client: TestClient, content: bytes, name: str = "station_hourly.xlsx") -> dict:
    preview = upload(client, content, name)
    assert preview.status_code == 200, preview.text
    resp = client.post("/api/admin/results/apply", json={"upload_id": preview.json()["upload_id"]})
    assert resp.status_code == 200, resp.text
    return resp.json()
