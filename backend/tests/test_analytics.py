from app.services.raw_loader import load_directory
from helpers import P, make_xlsx, result_rows, upload_and_apply
from test_results import DATA_DIR


def test_invalid_datetime_returns_400_with_field(superadmin):
    for bad in ("2026-06-01", "2026-06-01T07:00:00", "2026-06-01 07:00:00+09:00", "2026-06-01 07:00:00.5", "2026-02-30 07:00:00", 20260601):
        resp = superadmin.post("/api/dashboard/summary", json={"period_start": bad})
        assert resp.status_code == 400, bad
        assert resp.json()["code"] == "INVALID_DATETIME" and resp.json()["field"] == "period_start"
        assert resp.json()["message"] == "YYYY-MM-DD HH:mm:ss 형식으로 입력하세요."


def test_dashboard_without_result(superadmin):
    body = superadmin.post("/api/dashboard/summary", json={"period_start": P}).json()
    assert body["meta"]["has_any_result"] is False and body["kpi"]["checkout_count"] is None and body["ranking"] == []


def test_dashboard_summary_and_compare(superadmin):
    upload_and_apply(superadmin, make_xlsx(result_rows()))
    body = superadmin.post("/api/dashboard/summary", json={"period_start": P}).json()
    assert body["meta"]["has_period_result"] is True and body["meta"]["unit"] == "건" and body["meta"]["file_name"] == "station_hourly.xlsx"
    assert body["kpi"] == {"checkout_count": 243, "return_count": 51, "net_outflow_count": 192}
    assert [h["hour_start"] for h in body["hourly"]] == ["2026-06-01 07:00:00", "2026-06-01 08:00:00", "2026-06-01 09:00:00"]
    assert [(r["rank"], r["station_id"], r["net_outflow_count"], r["is_candidate"]) for r in body["ranking"]] == [
        (1, "01167", 159, True),
        (2, "03756", 36, True),
        (3, "00102", -3, False),
    ]
    only = superadmin.post("/api/dashboard/summary", json={"period_start": P, "candidate_only": True}).json()
    assert len(only["ranking"]) == 2
    other = superadmin.post("/api/dashboard/summary", json={"period_start": "2026-06-02 07:00:00"}).json()
    assert other["meta"]["has_any_result"] is True and other["meta"]["has_period_result"] is False

    cmp = superadmin.post("/api/dashboard/compare", json={"base_start": P, "compare_start": "2026-06-01 08:00:00", "hours": 1, "station_id": "01167"}).json()
    assert (cmp["base"]["value"], cmp["compare"]["value"], cmp["diff"]) == (52, 53, 1)
    missing = superadmin.post("/api/dashboard/compare", json={"base_start": P, "compare_start": "2026-06-05 08:00:00", "hours": 1}).json()
    assert missing["compare"]["available"] is False and missing["diff"] is None
    assert superadmin.post("/api/dashboard/compare", json={"base_start": P, "compare_start": P, "hours": 4}).status_code == 400


def test_stations_list_detail_and_favorites(superadmin, make_user, login):
    upload_and_apply(superadmin, make_xlsx(result_rows()))
    make_user("alice")
    alice = login("alice")
    listed = alice.post("/api/stations/list", json={"period_start": P, "sort": "station_id", "order": "asc", "size": 2}).json()
    assert listed["total"] == 3 and [i["station_id"] for i in listed["items"]] == ["00102", "01167"]
    assert alice.post("/api/stations/list", json={"period_start": P, "q": "망원"}).json()["total"] == 1
    assert alice.post("/api/stations/list", json={"period_start": P, "sort": "bogus"}).json()["field"] == "sort"
    detail = alice.post("/api/stations/detail", json={"period_start": P, "station_id": "01167"}).json()
    assert detail["found"] is True and detail["candidate_reason"] == "선택 기간 순유출 합계 +159건이 기준 +10건 이상입니다."
    assert alice.post("/api/stations/detail", json={"period_start": P, "station_id": "77777"}).json()["found"] is False

    assert alice.post("/api/favorites/add", json={"station_id": "01167"}).json() == {"ok": True}
    assert alice.post("/api/favorites/add", json={"station_id": "01167"}).json() == {"ok": True}
    favs = alice.post("/api/favorites/list", json={"period_start": "2026-06-02 07:00:00"}).json()
    assert favs["items"][0]["found"] is False and favs["items"][0]["net_outflow_count"] is None
    assert alice.post("/api/favorites/list", json={"period_start": P}).json()["items"][0]["net_outflow_count"] == 159
    assert alice.post("/api/favorites/remove", json={"station_id": "01167"}).json() == {"ok": True}

    saved = alice.post("/api/saved-filters/save", json={"name": "마곡", "filter": {"period_start": P, "q": "마곡"}}).json()
    again = alice.post("/api/saved-filters/save", json={"name": "마곡", "filter": {"period_start": P, "q": "마곡역"}}).json()
    assert saved["id"] == again["id"]
    assert alice.post("/api/saved-filters/list", json={}).json()["items"][0]["filter"]["q"] == "마곡역"
    assert superadmin.post("/api/saved-filters/delete", json={"id": saved["id"]}).status_code == 404


def test_periods_and_regions(superadmin):
    upload_and_apply(superadmin, make_xlsx(result_rows()))
    periods = superadmin.post("/api/periods/list", json={}).json()
    assert periods["has_any_result"] is True and periods["items"][0]["period_end"] == "2026-06-01 10:00:00"
    regions = superadmin.post("/api/regions/list", json={"period_start": P}).json()
    assert regions["items"] == [{"region_id": "강서구", "region_name": "강서구", "station_count": 3}]


def test_faq(superadmin):
    assert superadmin.post("/api/faq/ask", json={"message": "날씨 어때?"}).json()["matched"] is False
    no_result = superadmin.post("/api/faq/ask", json={"message": "출근 시간 대여 건수는?"}).json()
    assert no_result["intent"] == "checkout_count" and no_result["status"] == "NO_RESULT"
    upload_and_apply(superadmin, make_xlsx(result_rows()))
    ans = superadmin.post("/api/faq/ask", json={"message": "출근 시간 대여 건수 알려줘", "filters": {"period_start": P}}).json()
    assert ans["data"]["value"] == 243 and "243건" in ans["answer"] and P in ans["answer"]
    top = superadmin.post("/api/faq/ask", json={"message": "순유출 1위 대여소는?"}).json()
    assert top["intent"] == "top_station" and top["data"]["station"]["station_id"] == "01167"
    assert superadmin.post("/api/faq/ask", json={"message": "후보는 몇 곳?"}).json()["data"]["value"] == 2
    assert superadmin.post("/api/faq/ask", json={"message": "후보 기준이 뭐야"}).json()["intent"] == "candidate_rule"


def test_raw_loader_and_query(superadmin, raw_db):
    messages = load_directory(raw_db, __import__("pathlib").Path(DATA_DIR))
    assert any("2789행" in m for m in messages)
    assert all("건너뜀" in m for m in load_directory(raw_db, __import__("pathlib").Path(DATA_DIR)))
    files = {f["file_kind"]: f for f in superadmin.post("/api/admin/raw/files", json={}).json()["items"]}
    assert files["checkouts"]["row_count"] == 25000 and files["stations"]["date_field"] == "loaded_at"
    resp = superadmin.post(
        "/api/admin/raw/query",
        json={"file_kind": "checkouts", "date_field": "event_at", "date_from": "2026-06-01 07:00:00", "date_to": "2026-06-01 08:00:00", "filters": {"station_id": "01173"}, "size": 5},
    ).json()
    assert resp["total"] > 0 and all(i["station_id"] == "01173" for i in resp["items"])
    stations = superadmin.post("/api/admin/raw/query", json={"file_kind": "stations", "filters": {"station_name": "망원", "capacity": {"min": 14}}}).json()
    assert stations["total"] >= 1 and stations["items"][0]["station_id"].startswith("0")
    bad = superadmin.post("/api/admin/raw/query", json={"file_kind": "stations", "filters": {"nope": 1}})
    assert bad.status_code == 400 and bad.json()["field"] == "filters.nope"
